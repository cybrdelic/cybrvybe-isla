#pragma once

#include "gpu/vk_context.hpp"
#include "gpu/vk_resources.hpp"
#include "scene/scene.hpp"

#include <array>
#include <vector>
#include <cstring>
#include <algorithm>

namespace aether {

struct GpuMeshBLAS {
    // Additional ray tracing pieces share one ECS entity and material.
    // The original mesh remains intact for collision, editing and picking.
    std::vector<GpuMeshBLAS> parts;
    GpuBuffer vertexBuffer{};
    GpuBuffer deformFixed{};
    std::array<GpuBuffer, 2> deformFrame{};
    u32 deformRevision=0;
    u32 deformKind=0;
    GpuBuffer prevVertexBuffer{};  // slot 1 of 3-slot dynamic VB ring (2-in-flight safe per-vertex MVs)
    GpuBuffer thirdVertexBuffer{}; // slot 2 of 3-slot dynamic VB ring (2-in-flight safe per-vertex MVs)
    GpuBuffer indexBuffer{};
    GpuBuffer blasBuffer{};
    GpuBuffer scratchBuffer{};
    GpuBuffer ommBuffer{};
    VkAccelerationStructureKHR blas = VK_NULL_HANDLE;
    VkMicromapEXT omm = VK_NULL_HANDLE;
    VkDeviceAddress blasAddress = 0;
    u32 vertexCount = 0;
    u32 indexCount = 0;
    u32 currVbIdx = 0;
    std::array<u32,3> uploadedPrefix{};
    bool dynamic = false;
    bool hasPrevVb = false;
    bool refitThisFrame = false;
    bool packedVertices = false;

    u32 ringSize() const { return (dynamic && thirdVertexBuffer.address != 0ull) ? 3u : 2u; }
    const GpuBuffer& vbSlot(u32 idx) const {
        return (idx == 0u) ? vertexBuffer : ((idx == 1u) ? prevVertexBuffer : thirdVertexBuffer);
    }
    GpuBuffer& vbSlot(u32 idx) {
        return (idx == 0u) ? vertexBuffer : ((idx == 1u) ? prevVertexBuffer : thirdVertexBuffer);
    }
    const GpuBuffer& currVB() const { return dynamic ? vbSlot(currVbIdx % ringSize()) : vertexBuffer; }
    GpuBuffer& currVB() { return dynamic ? vbSlot(currVbIdx % ringSize()) : vertexBuffer; }
    const GpuBuffer& prevVB() const {
        if (!dynamic) return prevVertexBuffer;
        const u32 n = ringSize();
        return vbSlot((currVbIdx + n - 1u) % n);
    }
    GpuBuffer& prevVB() {
        if (!dynamic) return prevVertexBuffer;
        const u32 n = ringSize();
        return vbSlot((currVbIdx + n - 1u) % n);
    }
};

class VkAccelManager {
public:
    void syncSceneMeshes(const VkContext& ctx, Scene& scene);
    struct InstanceBatch {
        std::vector<VkAccelerationStructureInstanceKHR> vk;
        std::vector<InstanceGPU> metadata;
        std::vector<std::pair<u32,u32>> dynamicSlots;
        std::vector<u8> masks;
        // One persistent renderer snapshot per ordered partition. Shapes
        // and addresses are immutable until the next acceleration sync.
        std::vector<MeshRenderer> layout;
        std::array<std::vector<Entity>,6> membership;
        std::array<u32,16> counts{};
        std::vector<u8> glass;
        u32 stormKey=~0u;
        u64 layoutTopology=0;
        std::array<std::vector<std::pair<u32,u32>>,16> localDynamic;
        // One byte per retained output record. Unlike vector<bool>, two workers
        // writing adjacent slots cannot race on a packed word.
        std::vector<u8> changed;
        std::vector<u8> prevChanged;
        bool prevAnyChanged=true;
        void commitSlotChanges() {
            prevAnyChanged = !allStaticUnchanged;
            prevChanged = changed;
        }
        template<class T>
        size_t upload(void* mapped,const std::vector<T>& data,bool resized=false,bool dualSlot=false) const {
            if(data.empty())return 0;
            if(resized || !valid || changed.size()!=data.size() || (dualSlot && prevChanged.size()!=data.size())){
                std::memcpy(mapped,data.data(),data.size()*sizeof(T));
                return data.size()*sizeof(T);
            }
            // Coalesce adjacent dirty blocks into sequential mapped writes. The
            // two consumers have identical slot order and different strides.
            constexpr size_t block=32;
            constexpr u8 zero[block]{};
            size_t start=0,bytes=0;
            auto copy=[&](size_t end){
                if(start==end)return;
                const size_t size=(end-start)*sizeof(T);
                std::memcpy(static_cast<u8*>(mapped)+start*sizeof(T),data.data()+start,size);
                bytes+=size;
            };
            for(size_t i=0;i<data.size();i+=block){
                const auto n=std::min(block,data.size()-i);
                bool clean = !std::memcmp(changed.data()+i,zero,n);
                if(clean && dualSlot) clean = !std::memcmp(prevChanged.data()+i,zero,n);
                if(clean){
                    copy(i);
                    start=i+n;
                }
            }
            copy(data.size());
            return bytes;
        }
        // The converted records already live in vk and metadata. Store only
        // their missing source data, never a pointer into an ECS pool.
        struct StaticInput {
            Transform transform{};
            u32 meshId=INVALID_ENTITY;
        };
        std::vector<StaticInput> staticInputs;
        bool allStaticUnchanged=false;
        bool dynamic=false, motion=false, valid=false;
        u32 clearVersion=0, topology=0, transforms=0;
        u64 topoHash=0;
    };
    // One producer owns both CPU arrays until it has copied the resulting metadata to the SSBO.
    InstanceBatch& interactiveBatch() { return m_interactiveBatch; }
    std::vector<InstanceGPU>& interactiveMetadata() { return m_interactiveBatch.metadata; }
    // CPU staging only. No device access while the previous frame owns the buffers.
    void collectInstances(const Scene& scene, InstanceBatch& batch) const;
    void updateDynamicMeshesAndBuildTLAS(const VkContext& ctx, VkCommandBuffer cmd, Scene& scene,
                                         std::vector<InstanceGPU>& outInstances, InstanceBatch* prepared=nullptr,
                                         u32 frameSlot=0u, bool dualSlot=false);
    void streamGeometry(const VkContext& ctx,VkCommandBuffer cmd,glm::vec3 eye,u32 slot,bool pressure);
    void setStreamEye(const glm::vec3& eye) { m_streamEye = eye; m_hasStreamEye = true; }
    void shutdown(const VkContext& ctx);

    VkAccelerationStructureKHR tlas() const { return m_tlas; }
    u64 tlasGeneration() const { return m_tlasGeneration; }
    const std::vector<GpuMeshBLAS>& meshes() const { return m_meshes; }

private:
    void buildSingleBLAS(const VkContext& ctx, const Scene& scene, const MeshData& meshData, i32 singleMatId, GpuMeshBLAS& gpuMesh);

    VkPipeline m_deformPipeline=VK_NULL_HANDLE;
    VkPipelineLayout m_deformLayout=VK_NULL_HANDLE;
    bool m_deformTried=false;
    struct StreetPage {
        u32 mesh,part;
        glm::vec3 center;
        float radius;
        bool remote=false;
        bool coast=false;
    };
    std::vector<StreetPage> m_pages;
    std::array<std::vector<GpuBuffer>,2> m_retiredPages;
    size_t m_pageCursor=0;
    VkDeviceSize m_remoteBytes=0;
    glm::vec3 m_streamEye{88.f, 2.f, 30.f};
    bool m_hasStreamEye = false;
    InstanceBatch m_interactiveBatch;
    std::vector<GpuMeshBLAS> m_meshes;
    std::vector<f32> m_meshMaxDist;
    u32 m_syncedClearVersion = 0;
    u32 m_syncedTopologyVersion = 0;

    std::array<GpuBuffer, 2> m_instanceBuffer{};
    GpuBuffer m_tlasBuffer{};
    GpuBuffer m_tlasScratch{};
    VkAccelerationStructureKHR m_tlas = VK_NULL_HANDLE;
    u64 m_tlasGeneration = 0;
    std::array<u32, 2> m_tlasCapacity{0u, 0u};
    std::array<bool, 2> m_tlasSlotSynced{false, false};
    u32 m_tlasBuiltCount = 0;
    u32 m_tlasRefitsSinceBuild = 0;
    bool m_tlasAllowsUpdate = false;
    bool m_tlasHasDynamic = true;
    bool m_hadMotionLastFrame = false;
    std::size_t m_lastMeshRendererCount = 0;
    u32 m_lastTransformVersion = 0;
    u64 m_lastTlasHash = 0;
    u64 m_lastTlasTopoHash = 0;
    u64 m_tlasRefitTotal = 0;
    u64 m_tlasRebuildTotal = 0;
    u64 m_tlasSkipTotal = 0;
    u64 m_blasRefitTotal = 0;
    u64 m_blasRefitOcean = 0;
    u64 m_blasRefitResident = 0;
    u64 m_blasRefitPlayer = 0;
    u64 m_blasRefitFoliage = 0;
    u64 m_blasRefitVehicle = 0;
    u64 m_blasRefitOther = 0;
};

} // namespace aether
