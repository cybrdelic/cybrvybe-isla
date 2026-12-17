#include "core/street_perf.hpp"
#include "renderer/frame_work.hpp"
#include "gpu/vk_accel.hpp"
#include "gpu/vk_deform.hpp"
#include "gpu/street_clusters.hpp"
#include "scene/isla_vista/breeze.hpp"
#include "core/log.hpp"

#include <algorithm>
#include <array>
#include <execution>
#include <atomic>
#include <cmath>
#include <cstring>
#include <deque>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <thread>

namespace aether {

namespace {

// Official Vulkan VK_EXT_opacity_micromap bird-curve space-filling barycentric mapping
u32 barycentricsToOmmCurveIndex(f32 u, f32 v, u32 level) {
    u = std::clamp(u, 0.0f, 1.0f);
    v = std::clamp(v, 0.0f, 1.0f);
    const u32 N = 1u << level;
    f32 fu = u * static_cast<f32>(N);
    f32 fv = v * static_cast<f32>(N);
    u32 iu = static_cast<u32>(fu);
    u32 iv = static_cast<u32>(fv);
    f32 uf = fu - static_cast<f32>(iu);
    f32 vf = fv - static_cast<f32>(iv);
    if (iu >= N) iu = N - 1u;
    if (iv >= N) iv = N - 1u;
    u32 iuv = iu + iv;
    if (iuv >= N) iu -= (iuv - N + 1u);
    u32 iw = ~(iu + iv);
    if (uf + vf >= 1.0f && iuv < N - 1u) --iw;

    u32 b0 = ~(iu ^ iw);
    b0 &= (N - 1u);
    u32 t = (iu ^ iv) & b0;
    u32 f = t;
    f ^= f >> 1u;
    f ^= f >> 2u;
    f ^= f >> 4u;
    f ^= f >> 8u;
    u32 b1 = ((f ^ iu) & ~b0) | t;

    b0 = (b0 | (b0 << 8u)) & 0x00ff00ffu;
    b0 = (b0 | (b0 << 4u)) & 0x0f0f0f0fu;
    b0 = (b0 | (b0 << 2u)) & 0x33333333u;
    b0 = (b0 | (b0 << 1u)) & 0x55555555u;

    b1 = (b1 | (b1 << 8u)) & 0x00ff00ffu;
    b1 = (b1 | (b1 << 4u)) & 0x0f0f0f0fu;
    b1 = (b1 | (b1 << 2u)) & 0x33333333u;
    b1 = (b1 | (b1 << 1u)) & 0x55555555u;

    return b0 | (b1 << 1u);
}

struct OmmMicroTriBary {
    u32 curveIdx;
    f32 u0, v0, u1, v1, u2, v2;
};

const std::vector<OmmMicroTriBary>& getOmmMicroTriTable(u32 level) {
    static std::vector<OmmMicroTriBary> tables[6];
    if (tables[level].empty()) {
        const u32 N = 1u << level;
        const f32 invN = 1.0f / static_cast<f32>(N);
        auto& tbl = tables[level];
        tbl.reserve(std::size_t(1) << (2u * level));
        for (u32 iu = 0; iu < N; ++iu) {
            for (u32 iv = 0; iv < N - iu; ++iv) {
                f32 u0 = static_cast<f32>(iu) * invN;
                f32 v0 = static_cast<f32>(iv) * invN;
                f32 u1 = static_cast<f32>(iu + 1u) * invN;
                f32 v1 = static_cast<f32>(iv + 1u) * invN;
                f32 cu = (static_cast<f32>(iu) + 1.0f / 3.0f) * invN;
                f32 cv = (static_cast<f32>(iv) + 1.0f / 3.0f) * invN;
                tbl.push_back({barycentricsToOmmCurveIndex(cu, cv, level), u0, v0, u1, v0, u0, v1});
                if (iu + iv + 1u < N) {
                    f32 cu2 = (static_cast<f32>(iu) + 2.0f / 3.0f) * invN;
                    f32 cv2 = (static_cast<f32>(iv) + 2.0f / 3.0f) * invN;
                    tbl.push_back({barycentricsToOmmCurveIndex(cu2, cv2, level), u1, v1, u1, v0, u0, v1});
                }
            }
        }
    }
    return tables[level];
}

inline f32 sampleTexAlpha01(const TextureData& tex, i32 tx, i32 ty) {
    const i32 W = static_cast<i32>(tex.width);
    const i32 H = static_cast<i32>(tex.height);
    if (W <= 0 || H <= 0 || tex.pixels.empty()) return 1.0f;
    i32 x = tx % W; if (x < 0) x += W;
    i32 y = ty % H; if (y < 0) y += H;

    if (tex.format == TextureFormat::RGBA8) {
        std::size_t idx = (static_cast<std::size_t>(y) * static_cast<std::size_t>(W) + static_cast<std::size_t>(x)) * 4u + 3u;
        return (idx < tex.pixels.size()) ? (static_cast<f32>(tex.pixels[idx]) * (1.0f / 255.0f)) : 1.0f;
    }
    if (tex.format == TextureFormat::BC3) {
        const u32 blocksX = (tex.width + 3u) >> 2u;
        const u32 bx = static_cast<u32>(x) >> 2u;
        const u32 by = static_cast<u32>(y) >> 2u;
        const u32 lx = static_cast<u32>(x) & 3u;
        const u32 ly = static_cast<u32>(y) & 3u;
        const std::size_t off = (static_cast<std::size_t>(by) * blocksX + bx) * 16u;
        if (off + 8u > tex.pixels.size()) return 1.0f;
        const u8* blk = tex.pixels.data() + off;
        const u32 a0 = blk[0];
        const u32 a1 = blk[1];
        u64 bits = 0;
        for (int k = 0; k < 6; ++k) bits |= (static_cast<u64>(blk[2 + k]) << (8 * k));
        const u32 code = static_cast<u32>((bits >> (3u * (ly * 4u + lx))) & 7u);
        u32 a = a0;
        if (code == 0u) a = a0;
        else if (code == 1u) a = a1;
        else if (a0 > a1) a = ((8u - code) * a0 + (code - 1u) * a1) / 7u;
        else if (code == 6u) a = 0u;
        else if (code == 7u) a = 255u;
        else a = ((6u - code) * a0 + (code - 1u) * a1) / 5u;
        return static_cast<f32>(a) * (1.0f / 255.0f);
    }
    return 1.0f; // BC1 has no alpha
}

// O(1) 2D Summed-Area Table (Integral Image) for alpha-pass / alpha-fail queries on RGBA8 or BC3 textures
struct OmmAlphaSAT {
    i32 W = 0;
    i32 H = 0;
    std::vector<u32> passSat; // (W+1) x (H+1) prefix sum of texels passing cutoff
    std::vector<u32> failSat; // (W+1) x (H+1) prefix sum of texels failing cutoff

    void build(const TextureData& tex, f32 alphaFactor, f32 cutoff) {
        W = static_cast<i32>(tex.width);
        H = static_cast<i32>(tex.height);
        const std::size_t stride = static_cast<std::size_t>(W) + 1u;
        passSat.assign(stride * (static_cast<std::size_t>(H) + 1u), 0u);
        failSat.assign(stride * (static_cast<std::size_t>(H) + 1u), 0u);
        for (i32 y = 0; y < H; ++y) {
            u32 rowP = 0, rowF = 0;
            const std::size_t rowOff = static_cast<std::size_t>(y + 1) * stride;
            const std::size_t prevOff = static_cast<std::size_t>(y) * stride;
            for (i32 x = 0; x < W; ++x) {
                f32 a = sampleTexAlpha01(tex, x, y) * alphaFactor;
                if (a >= cutoff) ++rowP;
                else ++rowF;
                passSat[rowOff + x + 1] = passSat[prevOff + x + 1] + rowP;
                failSat[rowOff + x + 1] = failSat[prevOff + x + 1] + rowF;
            }
        }
    }

    inline u32 queryRect(const std::vector<u32>& sat, i32 x0, i32 y0, i32 x1, i32 y1) const {
        const std::size_t stride = static_cast<std::size_t>(W) + 1u;
        return sat[static_cast<std::size_t>(y1 + 1) * stride + static_cast<std::size_t>(x1 + 1)]
             - sat[static_cast<std::size_t>(y0)     * stride + static_cast<std::size_t>(x1 + 1)]
             - sat[static_cast<std::size_t>(y1 + 1) * stride + static_cast<std::size_t>(x0)]
             + sat[static_cast<std::size_t>(y0)     * stride + static_cast<std::size_t>(x0)];
    }

    // O(1) exact conservative query over any wrapped integer texel box [minX..maxX] x [minY..maxY]
    inline void queryWrapped(i32 minX, i32 maxX, i32 minY, i32 maxY, bool& anyPass, bool& anyFail) const {
        if (W <= 0 || H <= 0 || minX > maxX || minY > maxY) {
            anyPass = true;
            anyFail = true;
            return;
        }
        const i64 spanX = static_cast<i64>(maxX) - static_cast<i64>(minX) + 1;
        const i64 spanY = static_cast<i64>(maxY) - static_cast<i64>(minY) + 1;
        i32 xs0[2], xs1[2], nX = 0;
        if (spanX >= W) {
            xs0[0] = 0; xs1[0] = W - 1; nX = 1;
        } else {
            i32 a = minX % W; if (a < 0) a += W;
            i32 b = maxX % W; if (b < 0) b += W;
            if (a <= b) { xs0[0] = a; xs1[0] = b; nX = 1; }
            else        { xs0[0] = a; xs1[0] = W - 1; xs0[1] = 0; xs1[1] = b; nX = 2; }
        }
        i32 ys0[2], ys1[2], nY = 0;
        if (spanY >= H) {
            ys0[0] = 0; ys1[0] = H - 1; nY = 1;
        } else {
            i32 a = minY % H; if (a < 0) a += H;
            i32 b = maxY % H; if (b < 0) b += H;
            if (a <= b) { ys0[0] = a; ys1[0] = b; nY = 1; }
            else        { ys0[0] = a; ys1[0] = H - 1; ys0[1] = 0; ys1[1] = b; nY = 2; }
        }
        u32 pSum = 0, fSum = 0;
        for (i32 iy = 0; iy < nY; ++iy) {
            for (i32 ix = 0; ix < nX; ++ix) {
                pSum += queryRect(passSat, xs0[ix], ys0[iy], xs1[ix], ys1[iy]);
                fSum += queryRect(failSat, xs0[ix], ys0[iy], xs1[ix], ys1[iy]);
            }
        }
        anyPass = (pSum > 0u);
        anyFail = (fSum > 0u);
    }
};

bool canBuildOmmForMaterial(const MaterialGPU& mat, f32& outCutoff, f32& outFactor, bool& outUseVertAlpha) {
    if (mat.transmission > 0.5f) return false;
    if (mat.albedoTex < 0) return false;
    if (mat.gltfAlphaMode == 2u) {
        outCutoff = mat.gltfAlphaCutoff;
        outFactor = mat.gltfAlphaFactor;
        outUseVertAlpha = true;
        return true;
    }
    if (mat.gltfAlphaMode == 0u && mat.baseColor.a > 0.001f) {
        outCutoff = mat.baseColor.a;
        outFactor = 1.0f;
        outUseVertAlpha = false;
        return true;
    }
    return false;
}

} // namespace

static void releaseMesh(const VkContext& ctx, GpuMeshBLAS& m) {
    for(auto& part:m.parts) releaseMesh(ctx,part);
    if (m.blas) vkDestroyAccelerationStructureKHR(ctx.device(), m.blas, nullptr);
    if (m.omm && vkDestroyMicromapEXT) vkDestroyMicromapEXT(ctx.device(), m.omm, nullptr);
    destroyBuffer(ctx, m.vertexBuffer);
    destroyBuffer(ctx, m.prevVertexBuffer);
    destroyBuffer(ctx, m.thirdVertexBuffer);
    destroyBuffer(ctx, m.indexBuffer);
    destroyBuffer(ctx, m.blasBuffer);
    destroyBuffer(ctx, m.scratchBuffer);
    destroyBuffer(ctx, m.ommBuffer);
    deformation::release(ctx,m);
}

void VkAccelManager::shutdown(const VkContext& ctx) {
    m_pages.clear();m_remoteBytes=0;
    for(auto& list:m_retiredPages){
        for(auto& buf:list) destroyBuffer(ctx,buf);
        list.clear();
    }
    deformation::checks.clear();
    if(m_deformPipeline) vkDestroyPipeline(ctx.device(),m_deformPipeline,nullptr);
    if(m_deformLayout) vkDestroyPipelineLayout(ctx.device(),m_deformLayout,nullptr);
    m_deformPipeline=VK_NULL_HANDLE;
    m_deformLayout=VK_NULL_HANDLE;
    m_deformTried=false;
    m_interactiveBatch={};
    if (m_tlasRebuildTotal + m_tlasRefitTotal + m_tlasSkipTotal > 0 || m_blasRefitTotal > 0) {
        AETHER_INFO("Accel", "TLAS summary: builds=%llu, in-place refits=%llu, static skips=%llu | BLAS in-place refits=%llu (ocean=%llu, resident=%llu, player=%llu, foliage=%llu, vehicle=%llu, other=%llu)",
            static_cast<unsigned long long>(m_tlasRebuildTotal),
            static_cast<unsigned long long>(m_tlasRefitTotal),
            static_cast<unsigned long long>(m_tlasSkipTotal),
            static_cast<unsigned long long>(m_blasRefitTotal),
            static_cast<unsigned long long>(m_blasRefitOcean),
            static_cast<unsigned long long>(m_blasRefitResident),
            static_cast<unsigned long long>(m_blasRefitPlayer),
            static_cast<unsigned long long>(m_blasRefitFoliage),
            static_cast<unsigned long long>(m_blasRefitVehicle),
            static_cast<unsigned long long>(m_blasRefitOther));
    }
    {
        VmaBudget budgets[VK_MAX_MEMORY_HEAPS]{};
        vmaGetHeapBudgets(ctx.allocator(), budgets);
        VkPhysicalDeviceMemoryProperties mp{};
        vkGetPhysicalDeviceMemoryProperties(ctx.physicalDevice(), &mp);
        u64 devUsage = 0, devBudget = 0;
        for (u32 hi = 0; hi < mp.memoryHeapCount; ++hi) {
            if (mp.memoryHeaps[hi].flags & VK_MEMORY_HEAP_DEVICE_LOCAL_BIT) {
                devUsage += budgets[hi].usage;
                devBudget += budgets[hi].budget;
            }
        }
        AETHER_INFO("VRAM", "Shutdown device-local heap: usage=%.1f MiB / budget=%.1f MiB",
            static_cast<f64>(devUsage) / (1024.0 * 1024.0),
            static_cast<f64>(devBudget) / (1024.0 * 1024.0));
    }
    if (m_tlas) {
        vkDestroyAccelerationStructureKHR(ctx.device(), m_tlas, nullptr);
        m_tlas = VK_NULL_HANDLE;
    }
    destroyBuffer(ctx, m_instanceBuffer[0]);
    destroyBuffer(ctx, m_instanceBuffer[1]);
    destroyBuffer(ctx, m_tlasBuffer);
    destroyBuffer(ctx, m_tlasScratch);
    m_tlasCapacity = {0u, 0u};
    m_tlasSlotSynced = {false, false};
    m_tlasBuiltCount = 0;
    m_tlasRefitsSinceBuild = 0;
    m_tlasAllowsUpdate = false;
    m_tlasHasDynamic = true;
    m_lastMeshRendererCount = 0;
    m_lastTlasHash = 0;
    m_lastTlasTopoHash = 0;

    for(auto& m:m_meshes) releaseMesh(ctx,m);
    m_meshes.clear();
    m_syncedClearVersion = 0;
    m_syncedTopologyVersion = 0;
}

namespace {

struct PendingCopyOp {
    GpuBuffer staging{};
    VkBuffer dst = VK_NULL_HANDLE;
    VkDeviceSize size = 0;
};

struct PendingBlasWork {
    std::size_t meshIdx = 0;
    bool dynamic = false;
    bool hasOmmBuild = false;
    bool attachOmm = false;
    bool ommFromCache = false;
    bool wantCompact = false;
    u32 compactQueryIdx = 0;
    VkDeviceSize origBlasSize = 0;

    std::vector<PendingCopyOp> copies;
    GpuBuffer ommDataBuf{};
    GpuBuffer ommTriDescBuf{};
    GpuBuffer ommScratch{};
    GpuBuffer ommIndexBuf{};
    GpuBuffer blasScratch{};

    VkMicromapUsageEXT ommUsage{};
    VkMicromapBuildInfoEXT mmBuild{VK_STRUCTURE_TYPE_MICROMAP_BUILD_INFO_EXT};
    VkAccelerationStructureTrianglesOpacityMicromapEXT triOmm{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_TRIANGLES_OPACITY_MICROMAP_EXT};
    VkAccelerationStructureGeometryKHR geom{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
    VkAccelerationStructureBuildGeometryInfoKHR buildInfo{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR};
    VkAccelerationStructureBuildRangeInfoKHR range{};
};

void enqueueStagedCopy(const VkContext& ctx, std::vector<PendingCopyOp>& copies, VkDeviceSize& accumStagingBytes,
                       const GpuBuffer& dst, const void* data, VkDeviceSize size) {
    if (size == 0 || !data) return;
    GpuBuffer stg = createBuffer(ctx, size, VK_BUFFER_USAGE_TRANSFER_SRC_BIT, VMA_MEMORY_USAGE_AUTO, true);
    std::memcpy(stg.mapped, data, static_cast<std::size_t>(size));
    vmaFlushAllocation(ctx.allocator(), stg.allocation, 0, size);
    copies.push_back(PendingCopyOp{stg, dst.buffer, size});
    accumStagingBytes += size;
}

struct OmmCacheHeader {
    char magic[8]; // "AETHOMM1"
    u64 keyHash;
    u32 primitiveCount;
    u32 subdiv;
    u32 numIndexed;
    u32 rawDataBytes;
    u32 triDescCount;
    u32 status; // 0 = skipped, 1 = promotedFullyOpaque, 2 = ommBuilt
    u64 cntOpaque;
    u64 cntTrans;
    u64 cntUnk;
};

u64 hashOmmInputs(const MeshData& meshData, const TextureData& tex, u32 subdiv, f32 alphaFactor, f32 alphaCutoff, bool useVertAlpha) {
    auto fnv = [](u64 h, const void* p, std::size_t n) -> u64 {
        const auto* b = static_cast<const u8*>(p);
        for (std::size_t i = 0; i < n; ++i) {
            h ^= static_cast<u64>(b[i]);
            h *= 1099511628211ull;
        }
        return h;
    };
    u64 h = 14695981039346656037ull;
    const u32 meta[7] = {
        subdiv, tex.width, tex.height, static_cast<u32>(tex.format),
        static_cast<u32>(useVertAlpha ? 1u : 0u),
        static_cast<u32>(meshData.indices.size()),
        static_cast<u32>(meshData.vertices.size())
    };
    h = fnv(h, meta, sizeof(meta));
    h = fnv(h, &meshData.aabbMin, sizeof(meshData.aabbMin));
    h = fnv(h, &meshData.aabbMax, sizeof(meshData.aabbMax));
    h = fnv(h, &alphaFactor, sizeof(alphaFactor));
    h = fnv(h, &alphaCutoff, sizeof(alphaCutoff));
    if (!tex.pixels.empty()) {
        const std::size_t step = (tex.pixels.size() > (256u << 10)) ? 64u : 16u;
        for (std::size_t i = 0; i < tex.pixels.size(); i += step) {
            h = fnv(h, &tex.pixels[i], std::min<std::size_t>(16u, tex.pixels.size() - i));
        }
        const std::size_t tail = std::min<std::size_t>(16u, tex.pixels.size());
        h = fnv(h, tex.pixels.data() + (tex.pixels.size() - tail), tail);
    }
    if (!meshData.indices.empty()) {
        const std::size_t nIdx = meshData.indices.size();
        const std::size_t idxStep = std::max<std::size_t>(1u, nIdx / 4096u);
        for (std::size_t i = 0; i < nIdx; i += idxStep) {
            h = fnv(h, &meshData.indices[i], sizeof(u32));
        }
        h = fnv(h, &meshData.indices[nIdx - 1u], sizeof(u32));
    }
    if (!meshData.vertices.empty()) {
        const std::size_t nVert = meshData.vertices.size();
        const std::size_t vertStep = std::max<std::size_t>(1u, nVert / 4096u);
        for (std::size_t i = 0; i < nVert; i += vertStep) {
            const auto& v = meshData.vertices[i];
            const f32 uva[3] = {v.u, v.v, v.color.a};
            h = fnv(h, uva, sizeof(uva));
        }
        const auto& vl = meshData.vertices[nVert - 1u];
        const f32 uval[3] = {vl.u, vl.v, vl.color.a};
        h = fnv(h, uval, sizeof(uval));
    }
    return h;
}

std::filesystem::path ommCachePathFor(u64 keyHash) {
    std::error_code ec;
    std::filesystem::path dir = std::filesystem::temp_directory_path(ec) / "aether_omm";
    if (ec) dir = std::filesystem::current_path() / ".omm_cache";
    std::filesystem::create_directories(dir, ec);
    std::ostringstream ss;
    ss << std::hex << std::setfill('0') << std::setw(16) << keyHash << ".omm";
    return dir / ss.str();
}

void prepareMeshWork(const VkContext& ctx, const Scene& scene, const MeshData& meshData, i32 singleMatId,
                     GpuMeshBLAS& gpuMesh, PendingBlasWork& work, VkDeviceSize& accumStagingBytes) {
    gpuMesh.vertexCount = static_cast<u32>(meshData.vertices.size());
    gpuMesh.uploadedPrefix.fill(std::min(meshData.livePrefix,gpuMesh.vertexCount));
    gpuMesh.indexCount = static_cast<u32>(meshData.indices.size());
    gpuMesh.dynamic = meshData.dynamic;
    gpuMesh.packedVertices = false;
    work.dynamic = meshData.dynamic;

    bool usePackedVb = !meshData.dynamic && gpuMesh.vertexCount > 0 && !std::getenv("AETHER_DISABLE_PACKED_VB");
    if (usePackedVb) {
        for (const auto& v : meshData.vertices) {
            if (v.color.r < -1e-4f || v.color.r > 1.0001f ||
                v.color.g < -1e-4f || v.color.g > 1.0001f ||
                v.color.b < -1e-4f || v.color.b > 1.0001f ||
                v.color.a < -1e-4f || v.color.a > 1.0001f) {
                usePackedVb = false;
                break;
            }
        }
    }
    gpuMesh.packedVertices = usePackedVb;

    VkDeviceSize vbSize = gpuMesh.vertexCount * (usePackedVb ? sizeof(PackedVertexGPU) : sizeof(VertexGPU));
    VkDeviceSize ibSize = gpuMesh.indexCount * sizeof(u32);

    VkBufferUsageFlags rtInputUsage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT
                                    | VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR
                                    | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    VkBufferUsageFlags dynVbUsage = rtInputUsage | VK_BUFFER_USAGE_TRANSFER_SRC_BIT;

    gpuMesh.vertexBuffer = createBuffer(ctx, vbSize, meshData.dynamic ? dynVbUsage : rtInputUsage,
        meshData.dynamic ? VMA_MEMORY_USAGE_AUTO : VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, meshData.dynamic);
    if (meshData.dynamic) {
        gpuMesh.prevVertexBuffer = createBuffer(ctx, vbSize, dynVbUsage, VMA_MEMORY_USAGE_AUTO, true);
        gpuMesh.thirdVertexBuffer = createBuffer(ctx, vbSize, dynVbUsage, VMA_MEMORY_USAGE_AUTO, true);
    }
    gpuMesh.indexBuffer = createBuffer(ctx, ibSize, rtInputUsage, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false);

    if (meshData.dynamic) {
        if(meshData.deform.ready && meshData.deform.kind==5){
            const auto& d=meshData.deform;
            gpuMesh.deformFixed=createBuffer(ctx,d.fixed.size(),VK_BUFFER_USAGE_STORAGE_BUFFER_BIT |
                VK_BUFFER_USAGE_TRANSFER_DST_BIT,VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE,false,16);
            enqueueStagedCopy(ctx,work.copies,accumStagingBytes,gpuMesh.deformFixed,d.fixed.data(),d.fixed.size());
            gpuMesh.deformKind=d.kind;
            gpuMesh.deformRevision=d.revision;
            for(auto& slot:gpuMesh.deformFrame)
                slot=createBuffer(ctx,d.frame.size(),VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE,true,16);
        }
        if(meshData.deform.ready && meshData.deform.kind==1){
            gpuMesh.deformFixed=createBuffer(ctx,vbSize,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT |
                VK_BUFFER_USAGE_TRANSFER_DST_BIT,VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE,false,16);
            enqueueStagedCopy(ctx,work.copies,accumStagingBytes,gpuMesh.deformFixed,meshData.vertices.data(),vbSize);
        }
        if (vbSize > 0) {
            std::memcpy(gpuMesh.vertexBuffer.mapped, meshData.vertices.data(), static_cast<std::size_t>(vbSize));
            vmaFlushAllocation(ctx.allocator(), gpuMesh.vertexBuffer.allocation, 0, vbSize);
            std::memcpy(gpuMesh.prevVertexBuffer.mapped, meshData.vertices.data(), static_cast<std::size_t>(vbSize));
            vmaFlushAllocation(ctx.allocator(), gpuMesh.prevVertexBuffer.allocation, 0, vbSize);
            std::memcpy(gpuMesh.thirdVertexBuffer.mapped, meshData.vertices.data(), static_cast<std::size_t>(vbSize));
            vmaFlushAllocation(ctx.allocator(), gpuMesh.thirdVertexBuffer.allocation, 0, vbSize);
        }
        gpuMesh.currVbIdx = 0;
        gpuMesh.hasPrevVb = true;
    } else if (usePackedVb) {
        std::vector<PackedVertexGPU> packed(gpuMesh.vertexCount);
        for (u32 vi = 0; vi < gpuMesh.vertexCount; ++vi) {
            packed[vi] = packVertexGPU(meshData.vertices[vi]);
        }
        enqueueStagedCopy(ctx, work.copies, accumStagingBytes, gpuMesh.vertexBuffer, packed.data(), vbSize);
    } else {
        enqueueStagedCopy(ctx, work.copies, accumStagingBytes, gpuMesh.vertexBuffer, meshData.vertices.data(), vbSize);
    }
    enqueueStagedCopy(ctx, work.copies, accumStagingBytes, gpuMesh.indexBuffer, meshData.indices.data(), ibSize);

    u32 primitiveCount = gpuMesh.indexCount / 3;

    // Ada Hardware Opacity Micromap (VK_EXT_opacity_micromap) for static alpha-tested foliage/cutout meshes
    bool promotedFullyOpaque = false;
    if (meshData.alphaTested && !meshData.dynamic && primitiveCount > 0 && ctx.supportsOpacityMicromap()
        && singleMatId >= 0 && static_cast<std::size_t>(singleMatId) < scene.materials().size()) {
        const MaterialGPU& mat = scene.materials()[singleMatId].gpu;
        f32 alphaCutoff = 0.5f, alphaFactor = 1.0f;
        bool useVertAlpha = false;
        if (canBuildOmmForMaterial(mat, alphaCutoff, alphaFactor, useVertAlpha)
            && static_cast<std::size_t>(mat.albedoTex) < scene.textures().size()) {
            const TextureData& tex = scene.textures()[mat.albedoTex];
            if ((tex.format == TextureFormat::RGBA8 || tex.format == TextureFormat::BC3)
                && tex.width > 1 && tex.height > 1 && !tex.pixels.empty()) {
                // O(1) 2D Summed-Area Table + L2-cache-friendly subdivision (L=3 on >80k-tri trees fits in Ada 32MB L2!)
                const u32 subdiv = (primitiveCount > 80000u) ? 3u : std::min(4u, ctx.maxOmm4StateSubdiv());
                const u32 numMicro = 1u << (2u * subdiv);
                const u32 bytesPerTri = (numMicro * 2u + 7u) / 8u;

                const u64 ommKey = hashOmmInputs(meshData, tex, subdiv, alphaFactor, alphaCutoff, useVertAlpha);
                const std::filesystem::path ommCacheFile = ommCachePathFor(ommKey);

                std::vector<i32> triIndices;
                std::vector<u8> ommRawData;
                std::vector<VkMicromapTriangleEXT> ommTris;
                u32 numIndexed = 0;
                u32 ommStatus = 0; // 0 = skip, 1 = promotedFullyOpaque, 2 = ommBuilt
                u64 cntOpaque = 0, cntTrans = 0, cntUnk = 0;
                bool cacheHit = false;

                {
                    std::ifstream ifs(ommCacheFile, std::ios::binary);
                    OmmCacheHeader hdr{};
                    if (ifs && ifs.read(reinterpret_cast<char*>(&hdr), sizeof(hdr)) &&
                        std::memcmp(hdr.magic, "AETHOMM1", 8) == 0 &&
                        hdr.keyHash == ommKey && hdr.primitiveCount == primitiveCount && hdr.subdiv == subdiv) {
                        ommStatus = hdr.status;
                        numIndexed = hdr.numIndexed;
                        cntOpaque = hdr.cntOpaque;
                        cntTrans = hdr.cntTrans;
                        cntUnk = hdr.cntUnk;
                        if (ommStatus == 2u) {
                            triIndices.resize(primitiveCount);
                            ommRawData.resize(hdr.rawDataBytes);
                            ommTris.resize(hdr.triDescCount);
                            bool rdOk = ifs.read(reinterpret_cast<char*>(triIndices.data()), static_cast<std::streamsize>(triIndices.size() * sizeof(i32)))
                                     && (hdr.rawDataBytes == 0 || ifs.read(reinterpret_cast<char*>(ommRawData.data()), static_cast<std::streamsize>(hdr.rawDataBytes)))
                                     && (hdr.triDescCount == 0 || ifs.read(reinterpret_cast<char*>(ommTris.data()), static_cast<std::streamsize>(hdr.triDescCount * sizeof(VkMicromapTriangleEXT))));
                            cacheHit = rdOk;
                        } else {
                            cacheHit = true;
                        }
                    }
                }

                if (!cacheHit) {
                    const auto& microTable = getOmmMicroTriTable(subdiv);
                    OmmAlphaSAT sat;
                    sat.build(tex, alphaFactor, alphaCutoff);

                    triIndices.assign(primitiveCount, VK_OPACITY_MICROMAP_SPECIAL_INDEX_FULLY_UNKNOWN_OPAQUE_EXT);
                    std::vector<u8> perTriPacked(static_cast<std::size_t>(primitiveCount) * bytesPerTri, 0u);
                    std::vector<u8> triKind(primitiveCount, 0u); // 1=allOpaque, 2=allTrans, 3=allUnk, 4=indexed

                    const f32 texWf = static_cast<f32>(tex.width);
                    const f32 texHf = static_cast<f32>(tex.height);
                    const std::size_t vCount = meshData.vertices.size();

                    const u32 nThreads = (primitiveCount >= 2048u)
                        ? std::max(1u, std::min(16u, std::thread::hardware_concurrency()))
                        : 1u;
                    std::vector<u64> thOpaque(nThreads, 0), thTrans(nThreads, 0), thUnk(nThreads, 0);

                    auto bakeRange = [&](u32 tid, u32 tBegin, u32 tEnd) {
                        u64 cOp = 0, cTr = 0, cUn = 0;
                        for (u32 t = tBegin; t < tEnd; ++t) {
                            const u32 idx0 = meshData.indices[t * 3u + 0u];
                            const u32 idx1 = meshData.indices[t * 3u + 1u];
                            const u32 idx2 = meshData.indices[t * 3u + 2u];
                            if (idx0 >= vCount || idx1 >= vCount || idx2 >= vCount) {
                                triKind[t] = 3u;
                                cUn += microTable.size();
                                continue;
                            }
                            const VertexGPU& v0 = meshData.vertices[idx0];
                            const VertexGPU& v1 = meshData.vertices[idx1];
                            const VertexGPU& v2 = meshData.vertices[idx2];
                            bool varyingVertAlpha = useVertAlpha && (v0.color.a < 0.999f || v1.color.a < 0.999f || v2.color.a < 0.999f);
                            f32 minVA = varyingVertAlpha ? std::min({v0.color.a, v1.color.a, v2.color.a}) : 1.0f;
                            f32 maxVA = varyingVertAlpha ? std::max({v0.color.a, v1.color.a, v2.color.a}) : 1.0f;

                            u8* triBuf = perTriPacked.data() + static_cast<std::size_t>(t) * bytesPerTri;
                            bool tAllOpaque = true, tAllTrans = true, tAllUnk = true;

                            for (const auto& mt : microTable) {
                                f32 w0 = 1.0f - mt.u0 - mt.v0;
                                f32 w1 = 1.0f - mt.u1 - mt.v1;
                                f32 w2 = 1.0f - mt.u2 - mt.v2;
                                f32 cu0 = v0.u * w0 + v1.u * mt.u0 + v2.u * mt.v0;
                                f32 cv0 = v0.v * w0 + v1.v * mt.u0 + v2.v * mt.v0;
                                f32 cu1 = v0.u * w1 + v1.u * mt.u1 + v2.u * mt.v1;
                                f32 cv1 = v0.v * w1 + v1.v * mt.u1 + v2.v * mt.v1;
                                f32 cu2 = v0.u * w2 + v1.u * mt.u2 + v2.u * mt.v2;
                                f32 cv2 = v0.v * w2 + v1.v * mt.u2 + v2.v * mt.v2;

                                f32 tx0 = cu0 * texWf - 0.5f, ty0 = cv0 * texHf - 0.5f;
                                f32 tx1 = cu1 * texWf - 0.5f, ty1 = cv1 * texHf - 0.5f;
                                f32 tx2 = cu2 * texWf - 0.5f, ty2 = cv2 * texHf - 0.5f;

                                bool anyPass = true, anyFail = true;
                                const bool finiteUv = std::isfinite(tx0) && std::isfinite(ty0) &&
                                                      std::isfinite(tx1) && std::isfinite(ty1) &&
                                                      std::isfinite(tx2) && std::isfinite(ty2) &&
                                                      std::abs(tx0) < 1e7f && std::abs(ty0) < 1e7f &&
                                                      std::abs(tx1) < 1e7f && std::abs(ty1) < 1e7f &&
                                                      std::abs(tx2) < 1e7f && std::abs(ty2) < 1e7f;
                                if (finiteUv) {
                                    i32 minX = static_cast<i32>(std::floor(std::min({tx0, tx1, tx2}))) - 1;
                                    i32 maxX = static_cast<i32>(std::ceil(std::max({tx0, tx1, tx2}))) + 1;
                                    i32 minY = static_cast<i32>(std::floor(std::min({ty0, ty1, ty2}))) - 1;
                                    i32 maxY = static_cast<i32>(std::ceil(std::max({ty0, ty1, ty2}))) + 1;

                                    if (!varyingVertAlpha) {
                                        sat.queryWrapped(minX, maxX, minY, maxY, anyPass, anyFail);
                                    } else {
                                        if (maxVA <= 0.0f) { anyPass = false; anyFail = true; }
                                        else {
                                            sat.queryWrapped(minX, maxX, minY, maxY, anyPass, anyFail);
                                            if (minVA < 0.999f) anyFail = true;
                                        }
                                    }
                                }

                                // VK_EXT_opacity_micromap 4-state: 0=transparent, 1=opaque, 3=unknown-opaque
                                u32 state = 3u;
                                if (anyPass && !anyFail) {
                                    state = 1u;
                                    tAllTrans = false; tAllUnk = false;
                                    ++cOp;
                                } else if (!anyPass && anyFail) {
                                    state = 0u;
                                    tAllOpaque = false; tAllUnk = false;
                                    ++cTr;
                                } else {
                                    tAllOpaque = false; tAllTrans = false;
                                    ++cUn;
                                }

                                const u32 bitOff = mt.curveIdx * 2u;
                                triBuf[bitOff >> 3u] |= static_cast<u8>(state << (bitOff & 7u));
                            }

                            if (tAllOpaque)     triKind[t] = 1u;
                            else if (tAllTrans) triKind[t] = 2u;
                            else if (tAllUnk)   triKind[t] = 3u;
                            else                triKind[t] = 4u;
                        }
                        thOpaque[tid] = cOp;
                        thTrans[tid]  = cTr;
                        thUnk[tid]    = cUn;
                    };

                    if (nThreads == 1u) {
                        bakeRange(0, 0, primitiveCount);
                    } else {
                        std::vector<std::thread> workers;
                        workers.reserve(nThreads);
                        u32 chunk = (primitiveCount + nThreads - 1u) / nThreads;
                        for (u32 ti = 0; ti < nThreads; ++ti) {
                            u32 b = ti * chunk;
                            u32 e = std::min(primitiveCount, b + chunk);
                            if (b < e) workers.emplace_back(bakeRange, ti, b, e);
                        }
                        for (auto& w : workers) w.join();
                    }

                    for (u32 ti = 0; ti < nThreads; ++ti) {
                        cntOpaque += thOpaque[ti];
                        cntTrans  += thTrans[ti];
                        cntUnk    += thUnk[ti];
                    }

                    bool allTrisOpaque = true;
                    for (u32 t = 0; t < primitiveCount; ++t) {
                        if (triKind[t] != 1u) allTrisOpaque = false;
                        if (triKind[t] == 4u) ++numIndexed;
                    }

                    const u64 totalMicro = cntOpaque + cntTrans + cntUnk;
                    const f32 hwPct = (totalMicro > 0) ? (100.0f * static_cast<f32>(cntOpaque + cntTrans) / static_cast<f32>(totalMicro)) : 0.0f;
                    constexpr f32 kMinOmmHwResolvedPct = 35.0f;

                    if (allTrisOpaque) {
                        ommStatus = 1u;
                    } else if (cntOpaque + cntTrans > 0 && hwPct >= kMinOmmHwResolvedPct) {
                        ommStatus = 2u;
                        if (numIndexed > 0) {
                            ommRawData.reserve(static_cast<std::size_t>(numIndexed) * bytesPerTri);
                            ommTris.reserve(numIndexed);
                        }
                        u32 curIdx = 0;
                        for (u32 t = 0; t < primitiveCount; ++t) {
                            if (triKind[t] == 1u) {
                                triIndices[t] = VK_OPACITY_MICROMAP_SPECIAL_INDEX_FULLY_OPAQUE_EXT;
                            } else if (triKind[t] == 2u) {
                                triIndices[t] = VK_OPACITY_MICROMAP_SPECIAL_INDEX_FULLY_TRANSPARENT_EXT;
                            } else if (triKind[t] == 3u) {
                                triIndices[t] = VK_OPACITY_MICROMAP_SPECIAL_INDEX_FULLY_UNKNOWN_OPAQUE_EXT;
                            } else {
                                VkMicromapTriangleEXT mmTri{};
                                mmTri.dataOffset = static_cast<u32>(ommRawData.size());
                                mmTri.subdivisionLevel = static_cast<u16>(subdiv);
                                mmTri.format = VK_OPACITY_MICROMAP_FORMAT_4_STATE_EXT;
                                ommTris.push_back(mmTri);
                                const u8* src = perTriPacked.data() + static_cast<std::size_t>(t) * bytesPerTri;
                                ommRawData.insert(ommRawData.end(), src, src + bytesPerTri);
                                triIndices[t] = static_cast<i32>(curIdx++);
                            }
                        }
                    }

                    // Save baked OMM result to disk cache so future runs skip CPU microtriangle baking
                    OmmCacheHeader hdr{};
                    std::memcpy(hdr.magic, "AETHOMM1", 8);
                    hdr.keyHash = ommKey;
                    hdr.primitiveCount = primitiveCount;
                    hdr.subdiv = subdiv;
                    hdr.numIndexed = numIndexed;
                    hdr.rawDataBytes = static_cast<u32>(ommRawData.size());
                    hdr.triDescCount = static_cast<u32>(ommTris.size());
                    hdr.status = ommStatus;
                    hdr.cntOpaque = cntOpaque;
                    hdr.cntTrans = cntTrans;
                    hdr.cntUnk = cntUnk;
                    std::error_code ec;
                    std::filesystem::path tmpP = ommCacheFile;
                    tmpP += ".tmp";
                    std::ofstream ofs(tmpP, std::ios::binary | std::ios::trunc);
                    if (ofs) {
                        ofs.write(reinterpret_cast<const char*>(&hdr), sizeof(hdr));
                        if (ommStatus == 2u) {
                            ofs.write(reinterpret_cast<const char*>(triIndices.data()), static_cast<std::streamsize>(triIndices.size() * sizeof(i32)));
                            if (!ommRawData.empty()) ofs.write(reinterpret_cast<const char*>(ommRawData.data()), static_cast<std::streamsize>(ommRawData.size()));
                            if (!ommTris.empty()) ofs.write(reinterpret_cast<const char*>(ommTris.data()), static_cast<std::streamsize>(ommTris.size() * sizeof(VkMicromapTriangleEXT)));
                        }
                        ofs.close();
                        if (ofs) std::filesystem::rename(tmpP, ommCacheFile, ec);
                    }
                }

                const u64 totalMicro = cntOpaque + cntTrans + cntUnk;
                const f32 hwPct = (totalMicro > 0) ? (100.0f * static_cast<f32>(cntOpaque + cntTrans) / static_cast<f32>(totalMicro)) : 0.0f;
                constexpr f32 kMinOmmHwResolvedPct = 35.0f;

                if (ommStatus == 1u) {
                    promotedFullyOpaque = true;
                } else if (ommStatus == 2u) {

                    if (numIndexed > 0) {
                        work.ommUsage.count = numIndexed;
                        work.ommUsage.subdivisionLevel = subdiv;
                        work.ommUsage.format = VK_OPACITY_MICROMAP_FORMAT_4_STATE_EXT;

                        work.mmBuild.type = VK_MICROMAP_TYPE_OPACITY_MICROMAP_EXT;
                        work.mmBuild.flags = VK_BUILD_MICROMAP_PREFER_FAST_TRACE_BIT_EXT;
                        work.mmBuild.mode = VK_BUILD_MICROMAP_MODE_BUILD_EXT;
                        work.mmBuild.usageCountsCount = 1;
                        work.mmBuild.pUsageCounts = &work.ommUsage;

                        VkMicromapBuildSizesInfoEXT mmSizes{VK_STRUCTURE_TYPE_MICROMAP_BUILD_SIZES_INFO_EXT};
                        vkGetMicromapBuildSizesEXT(ctx.device(), VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR, &work.mmBuild, &mmSizes);

                        // VUID-vkCmdBuildMicromapsEXT-pInfos-07515: OMM storage, data, triangleArray & scratch MUST be 256-byte aligned!
                        gpuMesh.ommBuffer = createBuffer(ctx, mmSizes.micromapSize,
                            VK_BUFFER_USAGE_MICROMAP_STORAGE_BIT_EXT, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false, 256u);

                        VkMicromapCreateInfoEXT mmCi{VK_STRUCTURE_TYPE_MICROMAP_CREATE_INFO_EXT};
                        mmCi.buffer = gpuMesh.ommBuffer.buffer;
                        mmCi.offset = 0;
                        mmCi.size = mmSizes.micromapSize;
                        mmCi.type = VK_MICROMAP_TYPE_OPACITY_MICROMAP_EXT;
                        AETHER_CHECK_VK(vkCreateMicromapEXT(ctx.device(), &mmCi, nullptr, &gpuMesh.omm));

                        work.ommDataBuf = createBuffer(ctx, ommRawData.size(),
                            VK_BUFFER_USAGE_MICROMAP_BUILD_INPUT_READ_ONLY_BIT_EXT | VK_BUFFER_USAGE_TRANSFER_DST_BIT,
                            VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false, 256u);
                        enqueueStagedCopy(ctx, work.copies, accumStagingBytes, work.ommDataBuf, ommRawData.data(), ommRawData.size());

                        work.ommTriDescBuf = createBuffer(ctx, ommTris.size() * sizeof(VkMicromapTriangleEXT),
                            VK_BUFFER_USAGE_MICROMAP_BUILD_INPUT_READ_ONLY_BIT_EXT | VK_BUFFER_USAGE_TRANSFER_DST_BIT,
                            VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false, 256u);
                        enqueueStagedCopy(ctx, work.copies, accumStagingBytes, work.ommTriDescBuf, ommTris.data(), ommTris.size() * sizeof(VkMicromapTriangleEXT));

                        work.ommScratch = createBuffer(ctx, std::max<VkDeviceSize>(256, mmSizes.buildScratchSize),
                            VK_BUFFER_USAGE_STORAGE_BUFFER_BIT, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false,
                            std::max(256u, ctx.minScratchAlignment()));

                        work.mmBuild.dstMicromap = gpuMesh.omm;
                        work.mmBuild.data.deviceAddress = work.ommDataBuf.address;
                        work.mmBuild.scratchData.deviceAddress = work.ommScratch.address;
                        work.mmBuild.triangleArray.deviceAddress = work.ommTriDescBuf.address;
                        work.mmBuild.triangleArrayStride = sizeof(VkMicromapTriangleEXT);
                        work.hasOmmBuild = true;
                    }

                    work.ommIndexBuf = createBuffer(ctx, triIndices.size() * sizeof(i32),
                        VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR | VK_BUFFER_USAGE_TRANSFER_DST_BIT,
                        VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false, 16u);
                    enqueueStagedCopy(ctx, work.copies, accumStagingBytes, work.ommIndexBuf, triIndices.data(), triIndices.size() * sizeof(i32));

                    work.triOmm.indexType = VK_INDEX_TYPE_UINT32;
                    work.triOmm.indexBuffer.deviceAddress = work.ommIndexBuf.address;
                    work.triOmm.indexStride = sizeof(i32);
                    work.triOmm.baseTriangle = 0;
                    work.triOmm.usageCountsCount = (numIndexed > 0) ? 1u : 0u;
                    work.triOmm.pUsageCounts = (numIndexed > 0) ? &work.ommUsage : nullptr;
                    work.triOmm.micromap = gpuMesh.omm;
                    work.attachOmm = true;
                    work.ommFromCache = cacheHit;

                    if (!cacheHit) {
                        AETHER_INFO("OMM", "Built L=%u 4-state OMM for '%s' (%u tris, %u indexed): %.1f%% HW-resolved (%.1f%% opaque, %.1f%% trans, %.1f%% unk)",
                            subdiv, meshData.name.c_str(), primitiveCount, numIndexed, hwPct,
                            100.0f * static_cast<f32>(cntOpaque) / std::max<u64>(1, totalMicro),
                            100.0f * static_cast<f32>(cntTrans)  / std::max<u64>(1, totalMicro),
                            100.0f * static_cast<f32>(cntUnk)    / std::max<u64>(1, totalMicro));
                    }
                } else if (totalMicro > 0 && !cacheHit) {
                    AETHER_INFO("OMM", "Skipped OMM for '%s' (%u tris): %.1f%% HW-resolved (< %.0f%% threshold; keeping any-hit alpha test)",
                        meshData.name.c_str(), primitiveCount, hwPct, kMinOmmHwResolvedPct);
                }
            }
        }
    }

    VkAccelerationStructureGeometryTrianglesDataKHR triData{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_TRIANGLES_DATA_KHR};
    triData.pNext = work.attachOmm ? &work.triOmm : nullptr;
    triData.vertexFormat = VK_FORMAT_R32G32B32_SFLOAT;
    triData.vertexData.deviceAddress = gpuMesh.vertexBuffer.address;
    triData.vertexStride = gpuMesh.packedVertices ? sizeof(PackedVertexGPU) : sizeof(VertexGPU);
    triData.maxVertex = gpuMesh.vertexCount > 0 ? gpuMesh.vertexCount - 1 : 0;
    triData.indexType = VK_INDEX_TYPE_UINT32;
    triData.indexData.deviceAddress = gpuMesh.indexBuffer.address;

    work.geom.geometryType = VK_GEOMETRY_TYPE_TRIANGLES_KHR;
    work.geom.flags = (meshData.alphaTested && !promotedFullyOpaque) ? 0u : VK_GEOMETRY_OPAQUE_BIT_KHR;
    work.geom.geometry.triangles = triData;

    VkBuildAccelerationStructureFlagsKHR buildFlags = meshData.dynamic
        ? (VK_BUILD_ACCELERATION_STRUCTURE_ALLOW_UPDATE_BIT_KHR | VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR)
        : (VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR | VK_BUILD_ACCELERATION_STRUCTURE_ALLOW_COMPACTION_BIT_KHR);

    work.buildInfo.type = VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR;
    work.buildInfo.flags = buildFlags;
    work.buildInfo.mode = VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR;
    work.buildInfo.geometryCount = 1;
    work.buildInfo.pGeometries = &work.geom;

    VkAccelerationStructureBuildSizesInfoKHR sizeInfo{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_SIZES_INFO_KHR};
    vkGetAccelerationStructureBuildSizesKHR(ctx.device(), VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR,
                                            &work.buildInfo, &primitiveCount, &sizeInfo);

    gpuMesh.blasBuffer = createBuffer(ctx, sizeInfo.accelerationStructureSize,
        VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE);

    VkAccelerationStructureCreateInfoKHR asci{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR};
    asci.buffer = gpuMesh.blasBuffer.buffer;
    asci.size = sizeInfo.accelerationStructureSize;
    asci.type = VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR;
    AETHER_CHECK_VK(vkCreateAccelerationStructureKHR(ctx.device(), &asci, nullptr, &gpuMesh.blas));

    VkDeviceSize scratchSz = std::max(sizeInfo.buildScratchSize, sizeInfo.updateScratchSize);
    work.blasScratch = createBuffer(ctx, scratchSz, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,
                                    VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false, ctx.minScratchAlignment());

    work.buildInfo.dstAccelerationStructure = gpuMesh.blas;
    work.buildInfo.scratchData.deviceAddress = work.blasScratch.address;
    work.range.primitiveCount = primitiveCount;
    work.origBlasSize = sizeInfo.accelerationStructureSize;
    work.wantCompact = (!meshData.dynamic && sizeInfo.accelerationStructureSize >= 65536);
}

void flushMeshBatch(const VkContext& ctx, std::deque<PendingBlasWork>& batch, std::vector<GpuMeshBLAS>& meshes) {
    if (batch.empty()) return;

    u32 compactCount = 0;
    bool anyOmmBuild = false;
    bool anyCopy = false;
    for (auto& w : batch) {
        if (!w.copies.empty()) anyCopy = true;
        if (w.hasOmmBuild) anyOmmBuild = true;
        if (w.wantCompact) w.compactQueryIdx = compactCount++;
    }

    VkQueryPool qpool = VK_NULL_HANDLE;
    if (compactCount > 0) {
        VkQueryPoolCreateInfo qpci{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
        qpci.queryType = VK_QUERY_TYPE_ACCELERATION_STRUCTURE_COMPACTED_SIZE_KHR;
        qpci.queryCount = compactCount;
        AETHER_CHECK_VK(vkCreateQueryPool(ctx.device(), &qpci, nullptr, &qpool));
    }

    // Submit 1: staged VB/IB/OMM copies -> barrier -> OMM builds -> barrier -> BLAS builds -> compaction queries
    ctx.immediateSubmit([&](VkCommandBuffer cmd) {
        if (anyCopy) {
            for (const auto& w : batch) {
                for (const auto& cp : w.copies) {
                    VkBufferCopy region{0, 0, cp.size};
                    vkCmdCopyBuffer(cmd, cp.staging.buffer, cp.dst, 1, &region);
                }
            }
            VkMemoryBarrier2 mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
            mb.srcStageMask = VK_PIPELINE_STAGE_2_TRANSFER_BIT;
            mb.srcAccessMask = VK_ACCESS_2_TRANSFER_WRITE_BIT;
            mb.dstStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR
                            | VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT
                            | (anyOmmBuild ? VK_PIPELINE_STAGE_2_MICROMAP_BUILD_BIT_EXT : 0ull);
            mb.dstAccessMask = VK_ACCESS_2_SHADER_READ_BIT | VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR
                             | (anyOmmBuild ? VK_ACCESS_2_MICROMAP_READ_BIT_EXT : 0ull);
            VkDependencyInfo dep{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
            dep.memoryBarrierCount = 1;
            dep.pMemoryBarriers = &mb;
            vkCmdPipelineBarrier2(cmd, &dep);
        }

        if (anyOmmBuild) {
            for (const auto& w : batch) {
                if (w.hasOmmBuild) {
                    vkCmdBuildMicromapsEXT(cmd, 1, &w.mmBuild);
                }
            }
            VkMemoryBarrier2 mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
            mb.srcStageMask = VK_PIPELINE_STAGE_2_MICROMAP_BUILD_BIT_EXT;
            mb.srcAccessMask = VK_ACCESS_2_MICROMAP_WRITE_BIT_EXT;
            mb.dstStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
            mb.dstAccessMask = VK_ACCESS_2_MICROMAP_READ_BIT_EXT | VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR;
            VkDependencyInfo dep{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
            dep.memoryBarrierCount = 1;
            dep.pMemoryBarriers = &mb;
            vkCmdPipelineBarrier2(cmd, &dep);
        }

        if (qpool != VK_NULL_HANDLE) {
            vkCmdResetQueryPool(cmd, qpool, 0, compactCount);
        }

        for (const auto& w : batch) {
            const VkAccelerationStructureBuildRangeInfoKHR* pRange = &w.range;
            vkCmdBuildAccelerationStructuresKHR(cmd, 1, &w.buildInfo, &pRange);
        }

        if (qpool != VK_NULL_HANDLE) {
            VkMemoryBarrier2 mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
            mb.srcStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
            mb.srcAccessMask = VK_ACCESS_2_ACCELERATION_STRUCTURE_WRITE_BIT_KHR;
            mb.dstStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
            mb.dstAccessMask = VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR;
            VkDependencyInfo dep{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
            dep.memoryBarrierCount = 1;
            dep.pMemoryBarriers = &mb;
            vkCmdPipelineBarrier2(cmd, &dep);

            for (const auto& w : batch) {
                if (w.wantCompact) {
                    vkCmdWriteAccelerationStructuresPropertiesKHR(
                        cmd, 1, &meshes[w.meshIdx].blas,
                        VK_QUERY_TYPE_ACCELERATION_STRUCTURE_COMPACTED_SIZE_KHR, qpool, w.compactQueryIdx);
                }
            }
        }
    });

    // Release staging + temporary OMM build inputs + static BLAS scratch immediately
    for (auto& w : batch) {
        for (auto& cp : w.copies) destroyBuffer(ctx, cp.staging);
        destroyBuffer(ctx, w.ommDataBuf);
        destroyBuffer(ctx, w.ommTriDescBuf);
        destroyBuffer(ctx, w.ommScratch);
        destroyBuffer(ctx, w.ommIndexBuf);
        if (w.dynamic) {
            meshes[w.meshIdx].scratchBuffer = w.blasScratch;
        } else {
            destroyBuffer(ctx, w.blasScratch);
        }
    }

    // Submit 2 (optional): compact all eligible static BLASes in this batch in a single submit
    if (qpool != VK_NULL_HANDLE) {
        std::vector<VkDeviceSize> compSizes(compactCount, 0);
        if (vkGetQueryPoolResults(ctx.device(), qpool, 0, compactCount,
                                  compSizes.size() * sizeof(VkDeviceSize), compSizes.data(), sizeof(VkDeviceSize),
                                  VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT) == VK_SUCCESS) {
            struct CompactEntry {
                std::size_t meshIdx;
                GpuBuffer compBuf;
                VkAccelerationStructureKHR compBlas;
            };
            std::vector<CompactEntry> toCompact;
            toCompact.reserve(compactCount);
            for (const auto& w : batch) {
                if (!w.wantCompact) continue;
                VkDeviceSize csz = compSizes[w.compactQueryIdx];
                if (csz > 0 && csz < w.origBlasSize) {
                    GpuBuffer compBuf = createBuffer(ctx, csz,
                        VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE);
                    VkAccelerationStructureCreateInfoKHR cci{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR};
                    cci.buffer = compBuf.buffer;
                    cci.size = csz;
                    cci.type = VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR;
                    VkAccelerationStructureKHR compBlas = VK_NULL_HANDLE;
                    AETHER_CHECK_VK(vkCreateAccelerationStructureKHR(ctx.device(), &cci, nullptr, &compBlas));
                    toCompact.push_back({w.meshIdx, compBuf, compBlas});
                }
            }
            if (!toCompact.empty()) {
                ctx.immediateSubmit([&](VkCommandBuffer cmd) {
                    for (const auto& ce : toCompact) {
                        VkCopyAccelerationStructureInfoKHR copyInfo{VK_STRUCTURE_TYPE_COPY_ACCELERATION_STRUCTURE_INFO_KHR};
                        copyInfo.src = meshes[ce.meshIdx].blas;
                        copyInfo.dst = ce.compBlas;
                        copyInfo.mode = VK_COPY_ACCELERATION_STRUCTURE_MODE_COMPACT_KHR;
                        vkCmdCopyAccelerationStructureKHR(cmd, &copyInfo);
                    }
                });
                for (auto& ce : toCompact) {
                    vkDestroyAccelerationStructureKHR(ctx.device(), meshes[ce.meshIdx].blas, nullptr);
                    destroyBuffer(ctx, meshes[ce.meshIdx].blasBuffer);
                    meshes[ce.meshIdx].blas = ce.compBlas;
                    meshes[ce.meshIdx].blasBuffer = ce.compBuf;
                }
            }
        }
        vkDestroyQueryPool(ctx.device(), qpool, nullptr);
    }

    for (const auto& w : batch) {
        VkAccelerationStructureDeviceAddressInfoKHR addrInfo{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_DEVICE_ADDRESS_INFO_KHR};
        addrInfo.accelerationStructure = meshes[w.meshIdx].blas;
        meshes[w.meshIdx].blasAddress = vkGetAccelerationStructureDeviceAddressKHR(ctx.device(), &addrInfo);
    }

    batch.clear();
}

} // namespace

void VkAccelManager::buildSingleBLAS(const VkContext& ctx, const Scene& scene, const MeshData& meshData, i32 singleMatId, GpuMeshBLAS& gpuMesh) {
    std::vector<GpuMeshBLAS> tmp(1);
    std::deque<PendingBlasWork> batch;
    batch.emplace_back();
    batch.back().meshIdx = 0;
    VkDeviceSize stgBytes = 0;
    prepareMeshWork(ctx, scene, meshData, singleMatId, tmp[0], batch.back(), stgBytes);
    flushMeshBatch(ctx, batch, tmp);
    gpuMesh = tmp[0];
}

void VkAccelManager::syncSceneMeshes(const VkContext& ctx, Scene& scene) {
    if (m_syncedClearVersion == scene.clearVersion() && m_syncedTopologyVersion == scene.topologyVersion()) return;

    auto& sceneMeshes = scene.meshes();
    const bool incrementalAppend = (m_syncedClearVersion == scene.clearVersion())
                                && (m_meshes.size() <= sceneMeshes.size())
                                && !m_meshes.empty();

    std::size_t startIdx = 0;
    if (incrementalAppend) {
        vkDeviceWaitIdle(ctx.device());
        startIdx = m_meshes.size();
    } else {
        // Wait idle before rebuilding all static/topology BLASes
        vkDeviceWaitIdle(ctx.device());
        for(auto& m:m_meshes) releaseMesh(ctx,m);
        m_meshes.clear();
        m_pages.clear();m_remoteBytes=0;m_pageCursor=0;
    }

    std::vector<Entity> owner(sceneMeshes.size(),INVALID_ENTITY);
    std::vector<u8> shared(sceneMeshes.size(),0);
    std::vector<i32> meshSingleMat(sceneMeshes.size(), -1);
    std::vector<u8> keepFullCpuVerts(sceneMeshes.size(), 0u);
    const auto mrView = scene.registry().view<MeshRenderer>();
    const auto* clothComp = scene.registry().components<ClothBody>();
    const auto* skinComp  = scene.registry().components<SkinnedMesh>();
    for (Entity e : mrView) {
        const auto& mr = scene.registry().get<MeshRenderer>(e);
        if (mr.meshId < sceneMeshes.size()) {
            if(owner[mr.meshId]!=INVALID_ENTITY) shared[mr.meshId]=1;
            owner[mr.meshId]=e;
            i32 mid = static_cast<i32>(mr.materialId);
            if (meshSingleMat[mr.meshId] == -1) meshSingleMat[mr.meshId] = mid;
            else if (meshSingleMat[mr.meshId] != mid) meshSingleMat[mr.meshId] = -2;
            if (mr.materialId < scene.materials().size()) {
                const auto& mg = scene.materials()[mr.materialId].gpu;
                if (mg.emissive.w > 1e-4f || mg.emissiveTex >= 0) keepFullCpuVerts[mr.meshId] = 1u;
                // Cutting a textured pane or prop needs the original UVs and
                // vertex colours even after the static BLAS has been uploaded.
                const auto& cut=sceneMeshes[mr.meshId];
                if(scene.activeShowcase()==ShowcaseSceneId::IslaVista && cut.indices.size()<=32768*3 &&
                   !cut.dynamic && !cut.name.starts_with("G | Formation"))
                    keepFullCpuVerts[mr.meshId]=1u;
            }
            if ((clothComp && clothComp->has(e)) || (skinComp && skinComp->has(e))) {
                keepFullCpuVerts[mr.meshId] = 1u;
            }
        }
    }

    const bool street=scene.activeShowcase()==ShowcaseSceneId::IslaVista &&
        isla_vista::coastalStudy(scene) && !referenceFrameWork && !std::getenv("CYBRVYBE_CPU_DEFORM");
    if(street && !m_deformTried) {
        m_deformTried=true;
        deformation::create(ctx,m_deformLayout,m_deformPipeline);
    }
    const bool validate=street_perf::enabled && std::getenv("CYBRVYBE_VERIFY_DEFORM");
    m_meshes.resize(sceneMeshes.size());
    m_meshMaxDist.resize(sceneMeshes.size(), 0.f);
    for (std::size_t mi = startIdx; mi < sceneMeshes.size(); ++mi) {
        const std::string_view mnm(sceneMeshes[mi].name);
        if (mnm.starts_with("Micro/")) m_meshMaxDist[mi] = 36.f;
        else if (mnm.starts_with("MicroMid/")) m_meshMaxDist[mi] = 82.f;
        else m_meshMaxDist[mi] = 0.f;
    }

    constexpr std::size_t kMaxBatchMeshes = 64u;
    constexpr VkDeviceSize kMaxBatchStagingBytes = 192ull * 1024ull * 1024ull;
    std::deque<PendingBlasWork> batch;
    std::vector<std::size_t> pendingCompact;
    VkDeviceSize batchStagingBytes = 0;
    u32 cachedOmmCount = 0;
    size_t tiledMeshes=0, extraPieces=0;
    u64 compactedCpuBytes = 0;
    u64 packedVbSavedBytes = 0;
    const bool allowCpuCompact = !std::getenv("AETHER_DISABLE_CPU_VERT_COMPACT");

    auto compactFlushed = [&]() {
        if (!allowCpuCompact) { pendingCompact.clear(); return; }
        for (std::size_t mi : pendingCompact) {
            if (mi < sceneMeshes.size() && !sceneMeshes[mi].dynamic && !keepFullCpuVerts[mi] && sceneMeshes[mi].vertices.size() >= 256u) {
                compactedCpuBytes += sceneMeshes[mi].compactCpuVertices();
            }
        }
        pendingCompact.clear();
    };

    for (std::size_t i = startIdx; i < sceneMeshes.size(); ++i) {
        batch.emplace_back();
        batch.back().meshIdx = i;
        auto& d=sceneMeshes[i].deform;
        d.ready=street && m_deformPipeline && sceneMeshes[i].dynamic;
        d.validate=d.ready && validate;
        std::vector<MeshData> pieces;
        if (street && meshSingleMat[i]>=0 && static_cast<size_t>(meshSingleMat[i])<scene.materials().size() &&
            scene.materials()[meshSingleMat[i]].gpu.transmission==0.f &&
            isla_vista::streetClusters(sceneMeshes[i],pieces)) {
            if(!shared[i] && owner[i]!=INVALID_ENTITY && !std::getenv("IV_FIXED_GEOMETRY") &&
               (std::getenv("IV_STREAM_GEOMETRY") || std::getenv("IV_EAGER_GEOMETRY"))){
                auto& reg=scene.registry();
                const auto e=owner[i];
                const auto world=reg.has<Transform>(e)?reg.get<Transform>(e).matrix():glm::mat4(1);
                for(u32 k=0;k<pieces.size();++k){
                    const auto& piece=pieces[k];
                    const auto center=glm::vec3(world*glm::vec4(.5f*(piece.aabbMin+piece.aabbMax),1));
                    auto ext=.5f*(piece.aabbMax-piece.aabbMin);
                    const auto radius=glm::length(glm::abs(glm::vec3(world[0]))*ext.x+
                        glm::abs(glm::vec3(world[1]))*ext.y+glm::abs(glm::vec3(world[2]))*ext.z);
                    if(radius<48.f && piece.vertices.size()>=1024)
                        m_pages.push_back({u32(i),k,center,radius});
                }
            }
            auto& extra=m_meshes[i].parts;
            extra.resize(pieces.size()-1);
            ++tiledMeshes;
            extraPieces+=extra.size();
            std::deque<PendingBlasWork> pending;
            VkDeviceSize staging=0;
            for(size_t p=0;p<extra.size();++p) {
                auto& entry=pending.emplace_back();
                entry.meshIdx=p;
                prepareMeshWork(ctx,scene,pieces[p+1],meshSingleMat[i],extra[p],entry,staging);
                if (extra[p].packedVertices) packedVbSavedBytes += static_cast<u64>(extra[p].vertexCount) * (sizeof(VertexGPU) - sizeof(PackedVertexGPU));
                if (pending.size() >= kMaxBatchMeshes || staging >= kMaxBatchStagingBytes) {
                    flushMeshBatch(ctx, pending, extra);
                    staging = 0;
                }
            }
            if (!pending.empty()) flushMeshBatch(ctx,pending,extra);
        }
        // Baked district cells are already partitioned. Shared templates stay local.
        if(street && pieces.empty() && !sceneMeshes[i].dynamic && !shared[i] && owner[i]!=INVALID_ENTITY &&
           !std::getenv("IV_FIXED_GEOMETRY") && (sceneMeshes[i].name.starts_with("IVC/") ||
              sceneMeshes[i].name.find(".IVC.")!=std::string::npos)){
            const auto& mesh=sceneMeshes[i];
            auto& reg=scene.registry();
            const auto world=reg.get<Transform>(owner[i]).matrix();
            const auto center=glm::vec3(world*glm::vec4(.5f*(mesh.aabbMin+mesh.aabbMax),1));
            float radius=.5f*glm::length(mesh.aabbMax-mesh.aabbMin)*glm::length(glm::vec3(world[0]));
            if(radius<48.f)m_pages.push_back({u32(i),0,center,radius,false,true});
        }
        prepareMeshWork(ctx, scene, pieces.empty()?sceneMeshes[i]:pieces.front(),
                        meshSingleMat[i], m_meshes[i], batch.back(), batchStagingBytes);
        if (m_meshes[i].packedVertices) packedVbSavedBytes += static_cast<u64>(m_meshes[i].vertexCount) * (sizeof(VertexGPU) - sizeof(PackedVertexGPU));
        pendingCompact.push_back(i);
        if (batch.back().attachOmm && batch.back().ommFromCache) {
            ++cachedOmmCount;
        }
        sceneMeshes[i].gpuDirty = d.ready && d.pending;
        if (batch.size() >= kMaxBatchMeshes || batchStagingBytes >= kMaxBatchStagingBytes) {
            flushMeshBatch(ctx, batch, m_meshes);
            compactFlushed();
            batchStagingBytes = 0;
        }
    }
    if (!batch.empty()) {
        flushMeshBatch(ctx, batch, m_meshes);
        compactFlushed();
    }
    if (packedVbSavedBytes > 0 || compactedCpuBytes > 0) {
        AETHER_INFO("Accel", "Static mesh compaction: packed 32B VB saved %.1f MB VRAM, CPU vertex->position saved %.1f MB RAM",
            static_cast<f64>(packedVbSavedBytes) / (1024.0 * 1024.0),
            static_cast<f64>(compactedCpuBytes) / (1024.0 * 1024.0));
    }
    if(tiledMeshes) AETHER_INFO("Residency","%zu street pages eligible",m_pages.size());
    if(tiledMeshes) AETHER_INFO("Accel","Spatially grouped %zu source meshes into %zu ray tracing pieces",tiledMeshes,tiledMeshes+extraPieces);
    if (cachedOmmCount > 0) {
        AETHER_INFO("OMM", "Attached %u cached 4-state Ada OMMs", cachedOmmCount);
    }

    m_syncedClearVersion = scene.clearVersion();
    m_syncedTopologyVersion = scene.topologyVersion();
    m_tlasBuiltCount = 0;
    m_tlasRefitsSinceBuild = 0;
    m_tlasAllowsUpdate = false;
    m_tlasHasDynamic = true;
    m_lastMeshRendererCount = 0;
    m_lastTlasHash = 0;
    m_lastTlasTopoHash = 0;
    m_tlasSlotSynced = {false, false};
    size_t physicalBlasCount = 0;
    for (const auto& gm : m_meshes) {
        if (gm.blas != VK_NULL_HANDLE) ++physicalBlasCount;
        for (const auto& pt : gm.parts) {
            if (pt.blas != VK_NULL_HANDLE) ++physicalBlasCount;
        }
    }
    AETHER_INFO("Accel", "Built %zu BLASes (%s, total=%zu, physicalBLAS=%zu)",
        sceneMeshes.size() - startIdx, incrementalAppend ? "incremental" : "full", m_meshes.size(), physicalBlasCount);
    {
        VmaBudget budgets[VK_MAX_MEMORY_HEAPS]{};
        vmaGetHeapBudgets(ctx.allocator(), budgets);
        VkPhysicalDeviceMemoryProperties mp{};
        vkGetPhysicalDeviceMemoryProperties(ctx.physicalDevice(), &mp);
        u64 devUsage = 0, devBudget = 0;
        for (u32 hi = 0; hi < mp.memoryHeapCount; ++hi) {
            if (mp.memoryHeaps[hi].flags & VK_MEMORY_HEAP_DEVICE_LOCAL_BIT) {
                devUsage += budgets[hi].usage;
                devBudget += budgets[hi].budget;
            }
        }
        AETHER_INFO("VRAM", "Post-sync device-local heap: usage=%.1f MiB / budget=%.1f MiB (remote=%.1f MiB)",
            static_cast<f64>(devUsage) / (1024.0 * 1024.0),
            static_cast<f64>(devBudget) / (1024.0 * 1024.0),
            static_cast<f64>(m_remoteBytes) / (1024.0 * 1024.0));
    }
}

#include "gpu/geometry_residency.inl"

void VkAccelManager::collectInstances(const Scene& scene, InstanceBatch& batch) const {
    const bool cacheSlots=!referenceFrameWork && &batch==&m_interactiveBatch;
    const bool retain=cacheSlots && batch.valid && batch.clearVersion==scene.clearVersion() &&
        batch.topology==scene.topologyVersion() && batch.staticInputs.size()==batch.vk.size() &&
        batch.staticInputs.size()==batch.metadata.size();
    batch.layoutTopology=0;
    if(!retain) batch.staticInputs.clear();
    batch.changed.clear();
    batch.allStaticUnchanged=false;
    batch.valid=false;
    if(m_syncedClearVersion!=scene.clearVersion() || m_syncedTopologyVersion!=scene.topologyVersion())return;
    batch.dynamicSlots.clear();
    batch.motion=false;
    const auto& reg=scene.registry();
    const auto& mrView=reg.view<MeshRenderer>();
    auto& vkInstances=batch.vk;
    auto& outInstances=batch.metadata;
    vkInstances.reserve(mrView.size());
    outInstances.reserve(mrView.size());
    batch.dynamic = scene.hasActiveStormRain();
    const u32 stormMat=batch.dynamic && !referenceFrameWork ? scene.stormMaterialId() : ~0u;
    auto retained=[stormMat](const MeshRenderer& mr){
        return mr.visible || (stormMat!=~0u && mr.materialId==stormMat);
    };

    const auto* renderers=reg.components<MeshRenderer>();
    const auto* transforms=reg.components<Transform>();
    const auto* previous=reg.components<PrevTransform>();
    const auto* winds=reg.components<isla_vista::Breeze>();
    const auto* rigid=reg.components<RigidBody>();
    const auto* cloth=reg.components<ClothBody>();
    const auto* skin=reg.components<SkinnedMesh>();
    const auto* nodes=reg.components<AnimatedNode>();
    // Preserve dense ECS order and therefore shader instance indices. The prefix
    // scan reserves a contiguous output range per worker, including after hides,
    // sparse removals or glass-mask changes. No worker touches a mapped buffer.
    auto maskFor=[&](const MeshRenderer& mr) -> u8 {
        if(!mr.visible) return 0;
        const bool glass=mr.materialId<scene.materials().size() &&
                         scene.materials()[mr.materialId].gpu.transmission>.70f;
        return (mr.primaryVisible ? 0x08u : 0u)
             | (mr.secondaryVisible ? (glass ? 0x01u : 0xF5u) : 0u)
             | (mr.castShadows && !glass ? 0x02u : 0u);
    };
    struct Range {
        size_t begin=0, end=0;
        u32 first=0;
        bool dynamic=false, motion=false, changed=false;
    };
    bool knownStatic=false;
    auto fill=[&]<bool partitioned>(Range& range) {
        u32 idx=range.first;
        for (size_t i=range.begin;i<range.end;++i) {
            const Entity e=mrView[i];
            const auto& mr=street_perf::baseline ? reg.get<MeshRenderer>(e) : renderers->get(e);
            if (!retained(mr) || mr.meshId>=m_meshes.size()) continue;
            if constexpr(partitioned) {
                if(knownStatic && batch.masks[i]) {
                    // A valid key is written only for stationary objects.
                    // Keep checking their live transforms even if a writer
                    // edited the component without bumping a scene version.
                    const auto& key=batch.staticInputs[idx];
                    if(m_meshMaxDist[mr.meshId]==0.f && key.meshId==mr.meshId && transforms && transforms->has(e) &&
                       !std::memcmp(&key.transform,&transforms->get(e),sizeof(Transform)) &&
                       (!previous || !previous->has(e) ||
                        !std::memcmp(&outInstances[idx].model,&previous->get(e).matrix,sizeof(glm::mat4)))) {
                        idx+=1u+static_cast<u32>(m_meshes[mr.meshId].parts.size());
                        continue;
                    }
                }
            }
            const bool dynamic=street_perf::baseline ?
                (reg.has<RigidBody>(e) || reg.has<SkinnedMesh>(e) || reg.has<AnimatedNode>(e)) :
                ((rigid && rigid->has(e)) || (skin && skin->has(e)) || (nodes && nodes->has(e)));
            const bool hasCloth=cloth && cloth->has(e);
            range.dynamic |= dynamic || hasCloth;
            const auto& gm=m_meshes[mr.meshId];
            u8 mask=partitioned ? batch.masks[i] : maskFor(mr);
            const Transform* tf=nullptr;
            const PrevTransform* prev=nullptr;
            const isla_vista::Breeze* wind=nullptr;
            if(street_perf::baseline){
                if(reg.has<Transform>(e)) tf=&reg.get<Transform>(e);
                if(reg.has<PrevTransform>(e)) prev=&reg.get<PrevTransform>(e);
                if(reg.has<isla_vista::Breeze>(e)) wind=&reg.get<isla_vista::Breeze>(e);
            }else{
                if(transforms && transforms->has(e)) tf=&transforms->get(e);
                if(previous && previous->has(e)) prev=&previous->get(e);
                if(winds && winds->has(e)) wind=&winds->get(e);
            }
            const f32 maxD = mr.meshId < m_meshMaxDist.size() ? m_meshMaxDist[mr.meshId] : 0.f;
            if (maxD > 0.f && mask && m_hasStreamEye && tf) {
                const glm::vec3 d = tf->position - m_streamEye;
                if (glm::dot(d, d) > maxD * maxD) mask = 0u;
            }

            // Wind changes scene.transformVersion() even for a stationary building.
            // Reuse only this slot's exact current and previous data. A visibility
            // change can move an entity into a different shader instance index.
            const u32 staticFlags = (mr.castShadows ? 1u : 0u) | (gm.packedVertices ? 8u : 0u);
            InstanceBatch::StaticInput* key=nullptr;
            if constexpr (partitioned) {
                if(cacheSlots && (mask || !mr.visible)) {
                    auto& cached=batch.staticInputs[idx];
                    if(tf && !dynamic && !gm.dynamic && !wind && !hasCloth) {
                        key=&cached;
                        const auto& old=outInstances[idx];
                        const auto& vk=vkInstances[idx];
                        if(cached.meshId==mr.meshId && old.entityId==e+1 &&
                           old.materialId==mr.materialId && old.flags==staticFlags &&
                           vk.mask==mask && vk.accelerationStructureReference==gm.blasAddress &&
                           old.vertexAddress==gm.currVB().address && old.indexAddress==gm.indexBuffer.address &&
                           std::memcmp(&cached.transform,tf,sizeof(Transform))==0 &&
                           std::memcmp(&old.prevModel,prev ? &prev->matrix : &old.model,sizeof(glm::mat4))==0) {
                            idx+=1u+static_cast<u32>(gm.parts.size());
                            continue;
                        }
                    }
                    const bool trackUnchangedWind = wind && !dynamic && !gm.dynamic && !hasCloth && !batch.changed.empty();
                    if(!trackUnchangedWind && !batch.changed.empty()) batch.changed[idx]=1;
                    cached.meshId=INVALID_ENTITY;
                    range.changed=true;
                }
            }
            glm::mat4 model=tf ? tf->matrix() : glm::mat4(1.f);
            glm::mat4 prevModel=prev ? prev->matrix : model;
            if(wind){
                // Breeze moves the instance even if the mesh and ECS transform stay static.
                range.dynamic = true;
                model=wind->current*model;
                prevModel=wind->previous*prevModel;
            }
            // Masked slots require an invertible transform and valid BLAS.
            if(!mr.visible) {
                // Keep retired drops near their last leaves. Moving every
                // inactive drop to the world origin stretches refitted bounds.
                const glm::vec4 anchor=model[3];
                model=glm::mat4(1.f);
                model[3]=anchor;
                prevModel=model;
            }
            const bool moved=prevModel!=model;
            range.motion |= moved;
            if(!mask && mr.visible && maxD == 0.f) continue;
            if(key && !moved) {
                key->transform=*tf;
                key->meshId=mr.meshId;
            }
            if constexpr (!partitioned) {
                vkInstances.emplace_back();
                outInstances.emplace_back();
                if(gm.dynamic) batch.dynamicSlots.emplace_back(idx,mr.meshId);
            }
            InstanceGPU newInst{};
            newInst.model=model;
            newInst.prevModel=prevModel;
            newInst.vertexAddress=gm.currVB().address;
            newInst.indexAddress=gm.indexBuffer.address;
            newInst.materialId=mr.materialId;
            newInst.entityId=e+1;
            const bool actorDynamic = dynamic || hasCloth || (gm.dynamic && !wind) || (!wind && moved);
            newInst.flags = staticFlags | (actorDynamic ? 2u : 0u) | (wind ? 4u : 0u);
            newInst.prevVertexAddress=(gm.dynamic && gm.hasPrevVb && gm.refitThisFrame) ? gm.prevVB().address : 0ull;
            VkAccelerationStructureInstanceKHR newVk{};
            for(int r=0;r<3;++r)
                for(int c=0;c<4;++c) newVk.transform.matrix[r][c]=model[c][r];
            newVk.instanceCustomIndex=idx;
            newVk.mask=mask;
            newVk.instanceShaderBindingTableRecordOffset=0;
            newVk.flags=VK_GEOMETRY_INSTANCE_TRIANGLE_FACING_CULL_DISABLE_BIT_KHR;
            newVk.accelerationStructureReference=gm.blasAddress;
            if constexpr (partitioned) {
                if (wind && !dynamic && !gm.dynamic && !hasCloth && !batch.changed.empty()) {
                    const bool sameSlot = (std::memcmp(&outInstances[idx], &newInst, sizeof(InstanceGPU)) == 0)
                                       && (std::memcmp(&vkInstances[idx], &newVk, sizeof(VkAccelerationStructureInstanceKHR)) == 0);
                    if (!sameSlot) {
                        batch.changed[idx] = 1;
                    }
                }
            }
            auto& inst=outInstances[idx];
            inst=newInst;
            auto& vk=vkInstances[idx];
            vk=newVk;
            ++idx;
            if(!gm.parts.empty()) {
                // Save by value because the serial append can reallocate either vector.
                const auto parent=inst;
                const auto parentVk=vk;
                for(const auto& piece:gm.parts) {
                    if constexpr(!partitioned) {
                        vkInstances.emplace_back();
                        outInstances.emplace_back();
                    } else if(cacheSlots) {
                        batch.staticInputs[idx].meshId=INVALID_ENTITY;
                        if(!batch.changed.empty()) batch.changed[idx]=1;
                    }
                    auto& child=outInstances[idx];
                    child=parent;
                    child.vertexAddress=piece.vertexBuffer.address;
                    child.indexAddress=piece.indexBuffer.address;
                    child.flags=(parent.flags & ~8u) | (piece.packedVertices ? 8u : 0u);
                    auto& childVk=vkInstances[idx];
                    childVk=parentVk;
                    childVk.instanceCustomIndex=idx++;
                    childVk.accelerationStructureReference=piece.blasAddress;
                }
            }
        }
    };
    if (street_perf::baseline || mrView.size()<4096) {
        vkInstances.clear();
        outInstances.clear();
        batch.staticInputs.clear();
        batch.layout.clear();
        Range range{0,mrView.size()};
        fill.template operator()<false>(range);
        batch.dynamic |= range.dynamic;
        batch.motion = range.motion;
    } else {
        std::array<Range,16> ranges{};
        batch.masks.resize(mrView.size());
        // The dense renderer stream has the same order as mrView. A
        // transform-only change cannot alter counts, masks or AS membership.
        bool reuse=retain && batch.layout.size()==mrView.size() &&
                   batch.stormKey==stormMat && batch.glass.size()==scene.materials().size();
        batch.glass.resize(scene.materials().size());
        for(size_t k=0;k<batch.glass.size();++k){
            const u8 glass=scene.materials()[k].gpu.transmission>.70f;
            reuse &= batch.glass[k]==glass;
            batch.glass[k]=glass;
        }
        batch.stormKey=stormMat;
        batch.layout.resize(mrView.size());
        // Component pools store metadata in dense entity order.
        const auto* dense=&renderers->get(mrView.front());
        std::array<bool,16> reused{};
        // Count in parallel, then prefix-sum only the partitions. The order
        // within each range is ECS order, including split BLAS children.
        auto countRange=[&](Range& range){
            size_t j=&range-ranges.data();
            auto& slots=batch.localDynamic[j];
            range={mrView.size()*j/ranges.size(),mrView.size()*(j+1)/ranges.size(),0};
            const auto bytes=(range.end-range.begin)*sizeof(MeshRenderer);
            auto* saved=batch.layout.data()+range.begin;
            if(reuse && !std::memcmp(saved,dense+range.begin,bytes)) {
                range.first=batch.counts[j];
                reused[j]=true;
                return;
            }
            std::memcpy(saved,dense+range.begin,bytes);
            slots.clear();
            for(size_t cursor=range.begin;cursor<range.end;++cursor) {
                const auto& mr=renderers->get(mrView[cursor]);
                if (!retained(mr) || mr.meshId>=m_meshes.size()) continue;
                batch.masks[cursor]=maskFor(mr);
                if (!batch.masks[cursor] && mr.visible) continue;
                const auto& gm=m_meshes[mr.meshId];
                if(gm.dynamic) slots.emplace_back(range.first,mr.meshId);
                range.first+=1u+static_cast<u32>(gm.parts.size());
            }
        };
#ifdef _MSC_VER
        std::for_each(std::execution::par,ranges.begin(),ranges.end(),countRange);
#else
        for(auto& range:ranges) countRange(range);
#endif
        u32 total=0;
        for(size_t j=0;j<ranges.size();++j){
            for(auto [offset,mesh]:batch.localDynamic[j]) batch.dynamicSlots.emplace_back(total+offset,mesh);
            const auto size=ranges[j].first;
            batch.counts[j]=size;
            ranges[j].first=total;
            total+=size;
        }
        if(std::all_of(reused.begin(),reused.end(),[](bool x){return x;}))
            batch.layoutTopology=batch.topoHash;
        knownStatic=retain && batch.layoutTopology && batch.staticInputs.size()==total;
        auto checkMembers=[&](size_t index,const std::vector<Entity>& current) {
            auto& old=batch.membership[index];
            if(current!=old) { old=current; knownStatic=false; }
        };
        checkMembers(0,mrView);
        checkMembers(1,reg.view<RigidBody>());
        checkMembers(2,reg.view<SkinnedMesh>());
        checkMembers(3,reg.view<AnimatedNode>());
        checkMembers(4,reg.view<ClothBody>());
        checkMembers(5,reg.view<isla_vista::Breeze>());
        batch.allStaticUnchanged=retain && batch.staticInputs.size()==total;
        if(batch.allStaticUnchanged) batch.changed.resize(total,0);
        if(cacheSlots) batch.staticInputs.resize(total);
        vkInstances.resize(total);
        outInstances.resize(total);
        auto work=[&](Range& range){ fill.template operator()<true>(range); };
#ifdef _MSC_VER
        std::for_each(std::execution::par,ranges.begin(),ranges.end(),work);
#else
        for(auto& range:ranges) work(range);
#endif
        for(const auto& range:ranges) {
            batch.dynamic |= range.dynamic;
            batch.motion |= range.motion;
            batch.allStaticUnchanged &= !range.changed;
        }
    }

    u64 th = 14695981039346656037ull;
    if(batch.layoutTopology) th=batch.layoutTopology;
    else if(batch.allStaticUnchanged) th=batch.topoHash;
    else for (const auto& vki : vkInstances) {
        th ^= vki.accelerationStructureReference;
        th *= 1099511628211ull;
        // Ray masks are mutable. All slots retain a nonzero BLAS address.
    }
    batch.topoHash = th;
    batch.clearVersion=scene.clearVersion();
    batch.topology=scene.topologyVersion();
    batch.transforms=scene.transformVersion();
    batch.valid=true;
}

void VkAccelManager::updateDynamicMeshesAndBuildTLAS(const VkContext& ctx, VkCommandBuffer cmd, Scene& scene,
                                                     std::vector<InstanceGPU>& outInstances, InstanceBatch* prepared,
                                                     u32 frameSlot, bool dualSlot) {
    const u32 slot = frameSlot & 1u;
    // Capture and offline submissions can replace both resident arrays.
    if(prepared!=&m_interactiveBatch) {
        m_interactiveBatch.valid=false;
        m_tlasSlotSynced={false, false};
    }
    if(!deformation::checks.empty()) deformation::verify(ctx,m_meshes);
    syncSceneMeshes(ctx, scene);

    // 1. Refit any dirty dynamic BLAS (skinned characters & XPBD cloth) with 3-slot VB ring (2-in-flight safe)
    auto& sceneMeshes = scene.meshes();
    bool anyRefit = false;
    // A dynamic mesh owns its own storage and scratch allocation. Submit disjoint
    // refits together, with one barrier before the dependent TLAS build.
    constexpr size_t maxRefits=64;
    std::array<VkAccelerationStructureGeometryKHR,maxRefits> geometries;
    std::array<VkAccelerationStructureBuildGeometryInfoKHR,maxRefits> builds;
    std::array<VkAccelerationStructureBuildRangeInfoKHR,maxRefits> ranges;
    std::array<const VkAccelerationStructureBuildRangeInfoKHR*,maxRefits> pointers;
    u32 pending=0;
    bool computePending=false, bound=false, validating=false;
    u64 frameBytes=0, replacedBytes=0;
    auto flushRefits=[&] {
        if(computePending){
            deformation::barrier(ctx,cmd,validating);
            computePending=false;
        }
        if (pending) vkCmdBuildAccelerationStructuresKHR(cmd,pending,builds.data(),pointers.data());
        pending=0;
    };
    for (auto& gm : m_meshes) gm.refitThisFrame = false;
    for (std::size_t i = 0; i < sceneMeshes.size(); ++i) {
        if (!sceneMeshes[i].dynamic || !sceneMeshes[i].gpuDirty) continue;
        auto& gm = m_meshes[i];
        // A static BLAS has no mapped refit stream. Never write through it on a bad append.
        if (!gm.dynamic || !gm.vertexBuffer.mapped || !gm.prevVertexBuffer.mapped || !gm.thirdVertexBuffer.mapped ||
            gm.vertexCount != sceneMeshes[i].vertices.size()) {
            AETHER_WARN("Accel", "Skipping invalid dynamic refit for %zu (%s), needs topology rebuild",
                        i, sceneMeshes[i].name.c_str());
            sceneMeshes[i].gpuDirty = false;
            continue;
        }
        gm.currVbIdx = (gm.currVbIdx + 1u) % gm.ringSize();
        gm.refitThisFrame = true;
        // The shader uses current local positions for a zero previous address.
        // A recycled slot must not read the previous occupant or overwrite a
        // buffer that another submitted frame can still be reading.
        gm.hasPrevVb=!sceneMeshes[i].resetPrevVb;
        sceneMeshes[i].resetPrevVb=false;
        GpuBuffer& dstVB = gm.currVB();
        auto& in=sceneMeshes[i].deform;
        if(in.ready && in.pending){
            if(!bound) {
                vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,m_deformPipeline);
                bound=true;
            }
            deformation::dispatch(ctx,cmd,m_deformLayout,gm,sceneMeshes[i],slot);
            computePending=true;
            frameBytes+=in.frame.size();
            replacedBytes+=gm.vertexCount*sizeof(VertexGPU);
            if(in.validate){
                validating=true;
                deformation::capture(i,sceneMeshes[i]);
            }
        } else {
            // A shorter reuse must clear this ring slot's old tail, even if
            // the immediately preceding frame used a different, shorter slot.
            auto& previous=gm.uploadedPrefix[gm.currVbIdx];
            const u32 live=std::min(sceneMeshes[i].livePrefix,gm.vertexCount);
            const VkDeviceSize vbSize=std::max(live,previous)*sizeof(VertexGPU);
            if(vbSize){
                std::memcpy(dstVB.mapped,sceneMeshes[i].vertices.data(),size_t(vbSize));
                vmaFlushAllocation(ctx.allocator(),dstVB.allocation,0,vbSize);
            }
            previous=live;
        }
        VkAccelerationStructureGeometryTrianglesDataKHR triData{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_TRIANGLES_DATA_KHR};
        triData.vertexFormat = VK_FORMAT_R32G32B32_SFLOAT;
        triData.vertexData.deviceAddress = dstVB.address;
        triData.vertexStride = sizeof(VertexGPU);
        triData.maxVertex = gm.vertexCount - 1;
        triData.indexType = VK_INDEX_TYPE_UINT32;
        triData.indexData.deviceAddress = gm.indexBuffer.address;

        VkAccelerationStructureGeometryKHR geom{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
        geom.geometryType = VK_GEOMETRY_TYPE_TRIANGLES_KHR;
        geom.flags = sceneMeshes[i].alphaTested ? 0u : VK_GEOMETRY_OPAQUE_BIT_KHR;
        geom.geometry.triangles = triData;

        VkAccelerationStructureBuildGeometryInfoKHR buildInfo{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR};
        buildInfo.type = VK_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR;
        buildInfo.flags = VK_BUILD_ACCELERATION_STRUCTURE_ALLOW_UPDATE_BIT_KHR | VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR;
        buildInfo.mode = VK_BUILD_ACCELERATION_STRUCTURE_MODE_UPDATE_KHR;
        buildInfo.srcAccelerationStructure = gm.blas;
        buildInfo.dstAccelerationStructure = gm.blas;
        buildInfo.geometryCount = 1;
        buildInfo.pGeometries = &geom;
        buildInfo.scratchData.deviceAddress = gm.scratchBuffer.address;

        VkAccelerationStructureBuildRangeInfoKHR range{};
        range.primitiveCount = gm.indexCount / 3;
        geometries[pending]=geom;
        builds[pending]=buildInfo;
        builds[pending].pGeometries=&geometries[pending];
        ranges[pending]=range;
        pointers[pending]=&ranges[pending];
        ++pending;
        if (pending==maxRefits || street_perf::baseline) flushRefits();

        sceneMeshes[i].gpuDirty = false;
        anyRefit = true;
        ++m_blasRefitTotal;
        const std::string_view mnm(sceneMeshes[i].name);
        if (mnm.find("Pacific") != std::string_view::npos || mnm.find("Channel") != std::string_view::npos || sceneMeshes[i].deform.kind == 4)
            ++m_blasRefitOcean;
        else if (mnm.find("resident") != std::string_view::npos || mnm.find("Resident") != std::string_view::npos)
            ++m_blasRefitResident;
        else if (mnm.find("crown") != std::string_view::npos || mnm.find("6570 /") != std::string_view::npos || sceneMeshes[i].deform.kind == 1)
            ++m_blasRefitFoliage;
        else if (mnm.starts_with("Chassis_") || mnm.starts_with("Door_"))
            ++m_blasRefitVehicle;
        else if (mnm.find("vitruvian") != std::string_view::npos || mnm.find("Body") != std::string_view::npos ||
                 mnm.find("Shirt") != std::string_view::npos || mnm.find("Pants") != std::string_view::npos ||
                 mnm.find("Hair") != std::string_view::npos || mnm.find("hs_") != std::string_view::npos)
            ++m_blasRefitPlayer;
        else
            ++m_blasRefitOther;
    }

    flushRefits();
    if(street_perf::enabled) {
        street_perf::append("deformInput",double(frameBytes));
        street_perf::append("vertexBytesAvoided",double(replacedBytes));
    }
    if (anyRefit) {
        VkMemoryBarrier2 mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
        mb.srcStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
        mb.srcAccessMask = VK_ACCESS_2_ACCELERATION_STRUCTURE_WRITE_BIT_KHR;
        mb.dstStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
        mb.dstAccessMask = VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR;
        VkDependencyInfo dep{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
        dep.memoryBarrierCount = 1;
        dep.pMemoryBarriers = &mb;
        vkCmdPipelineBarrier2(cmd, &dep);
    }

    // 2. Collect TLAS instances & InstanceGPU metadata (0.00 ms fast-path when static scene is already built)
    // Interactive staging already owns this same vector. Keep its initialized storage.
    if (!prepared || &outInstances!=&prepared->metadata) {
        if (&outInstances==&m_interactiveBatch.metadata) m_interactiveBatch.valid=false;
        outInstances.clear();
    }
    const auto& reg = scene.registry();
    const auto& mrView = reg.view<MeshRenderer>();
    const bool currentBatch = prepared && prepared->valid &&
        prepared->clearVersion == scene.clearVersion() && prepared->topology == scene.topologyVersion() &&
        prepared->transforms == scene.transformVersion();
    if (m_tlas != VK_NULL_HANDLE && !anyRefit && !m_tlasHasDynamic && !m_hadMotionLastFrame &&
        (!prepared || (currentBatch && prepared->allStaticUnchanged)) &&
        !scene.materialsDirty() && m_lastTransformVersion == scene.transformVersion() &&
        scene.heroDroplets().empty() && !scene.hasActiveStormRain() && mrView.size() == m_lastMeshRendererCount) {
        // The interactive vector is also the retained CPU cache. Its matching
        // SSBO is already resident. Other output vectors were cleared above.
        ++m_tlasSkipTotal;
        return;
    }
    scene.clearMaterialsDirty();
    street_perf::split("refit");

    InstanceBatch fallback;
    if (!currentBatch) {
        collectInstances(scene,fallback);
        prepared=&fallback;
        street_perf::split("collect");
    }
    auto& vkInstances=prepared->vk;
    if (&outInstances!=&prepared->metadata) {
        // A topology fallback can replace the interactive metadata with another batch.
        prepared->valid=false;
        if (&outInstances==&m_interactiveBatch.metadata) m_interactiveBatch.valid=false;
        outInstances.swap(prepared->metadata);
    }
    const bool hasDynamicObjects=anyRefit || prepared->dynamic || !scene.heroDroplets().empty();
    const bool anyMotionThisFrame=prepared->motion;
    // Dynamic mesh refits can swap the current and previous buffer after staging.
    for (const auto& [index,mesh]:prepared->dynamicSlots) {
        const auto& gm=m_meshes[mesh];
        auto& inst=outInstances[index];
        inst.vertexAddress=gm.currVB().address;
        inst.prevVertexAddress=(gm.hasPrevVb && gm.refitThisFrame)?gm.prevVB().address:0ull;
    }

    u32 count = static_cast<u32>(vkInstances.size());
    if (count == 0) return;

    // Fast FNV-1a 64-bit hash of TLAS instances so static scenes skip redundant TLAS builds (0.00 ms)
    // and dynamic scenes use fast in-place VK_BUILD_ACCELERATION_STRUCTURE_MODE_UPDATE_KHR refits.
    u64 instHash = 14695981039346656037ull;
    const auto* hBytes = reinterpret_cast<const u8*>(vkInstances.data());
    const std::size_t hLen = static_cast<std::size_t>(count) * sizeof(VkAccelerationStructureInstanceKHR);
    // Dirty geometry always requires a refit. No static skip can consume this hash.
    if (!anyRefit || street_perf::baseline) for (std::size_t bi = 0; bi < hLen; bi += 4u) {
        u32 word = 0;
        std::memcpy(&word, hBytes + bi, sizeof(u32));
        instHash ^= static_cast<u64>(word);
        instHash *= 1099511628211ull;
    }

    if (m_tlas != VK_NULL_HANDLE && !anyRefit && count == m_tlasBuiltCount && instHash == m_lastTlasHash) {
        m_tlasHasDynamic = hasDynamicObjects;
        m_hadMotionLastFrame = anyMotionThisFrame;
        m_lastMeshRendererCount = mrView.size();
        m_lastTransformVersion = scene.transformVersion();
        ++m_tlasSkipTotal;
        return;
    }
    m_hadMotionLastFrame = anyMotionThisFrame;
    m_lastTransformVersion = scene.transformVersion();

    auto& slotInstBuf = m_instanceBuffer[slot];
    auto& slotCap     = m_tlasCapacity[slot];
    const bool growInstances = count > slotCap;
    if (growInstances) {
        slotCap = std::max(count + 512u, std::max(count * 2u, 64u));
        destroyBuffer(ctx, slotInstBuf);
        // VUID-vkCmdBuildAccelerationStructuresKHR-pInfos-03715: instance buffer BDA must be 16-byte aligned
        slotInstBuf = createBuffer(ctx, slotCap * sizeof(VkAccelerationStructureInstanceKHR),
            VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR, VMA_MEMORY_USAGE_AUTO, true, 16u);
    }

    const bool forceFullTlas = growInstances || !m_tlasSlotSynced[slot];
    const auto written=prepared->upload(slotInstBuf.mapped,vkInstances,forceFullTlas,dualSlot);
    m_tlasSlotSynced[slot] = (prepared == &m_interactiveBatch && prepared->valid);
    if(street_perf::enabled)street_perf::append("tlasBytes",double(written));
    vmaFlushAllocation(ctx.allocator(), slotInstBuf.allocation, 0, count * sizeof(VkAccelerationStructureInstanceKHR));

    VkAccelerationStructureGeometryInstancesDataKHR instData{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_INSTANCES_DATA_KHR};
    instData.arrayOfPointers = VK_FALSE;
    instData.data.deviceAddress = slotInstBuf.address;

    VkAccelerationStructureGeometryKHR geom{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_GEOMETRY_KHR};
    geom.geometryType = VK_GEOMETRY_TYPE_INSTANCES_KHR;
    geom.geometry.instances = instData;

    u64 topoHash = prepared->topoHash;
    if (topoHash == 0ull) {
        topoHash = 14695981039346656037ull;
        for (u32 ii = 0; ii < count; ++ii) {
            topoHash ^= vkInstances[ii].accelerationStructureReference;
            topoHash *= 1099511628211ull;

        }
    }

    // Rain respawns replace nearby leaves much faster than rigid motion.
    // Bound deterioration in traversal cost without rebuilding every frame.
    static const u32 stormRefits=[](){
        const char* value=std::getenv("CYBRVYBE_AGENT_SESSION") ? std::getenv("IV_STORM_REFITS") : nullptr;
        return value ? static_cast<u32>(std::clamp(std::atoi(value),0,128)) : 5u;
    }();
    // With stable street topology amortize periodic rebuilds over ~4s at 60 Hz.
    // Count, layout and BLAS identity changes always force a rebuild.
    static const bool shortRefits=std::getenv("IV_SHORT_REFITS")!=nullptr;
    const u32 dryRefits=(scene.activeShowcase()==ShowcaseSceneId::IslaVista ||
                         scene.activeShowcase()==ShowcaseSceneId::SimulatureForest) && !shortRefits?256u:128u;
    const bool canRefit = (m_tlas != VK_NULL_HANDLE)
                       && m_tlasAllowsUpdate
                       && (count == m_tlasBuiltCount)
                       && (topoHash == m_lastTlasTopoHash)
                       && (m_tlasRefitsSinceBuild < (scene.hasActiveStormRain() ? stormRefits : dryRefits));
    const bool wantUpdatable = hasDynamicObjects || canRefit;

    VkAccelerationStructureBuildGeometryInfoKHR buildInfo{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_GEOMETRY_INFO_KHR};
    buildInfo.type = VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR;
    buildInfo.flags = wantUpdatable
        ? (VK_BUILD_ACCELERATION_STRUCTURE_ALLOW_UPDATE_BIT_KHR | VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR)
        : VK_BUILD_ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT_KHR;
    buildInfo.mode = canRefit ? VK_BUILD_ACCELERATION_STRUCTURE_MODE_UPDATE_KHR
                              : VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR;
    buildInfo.srcAccelerationStructure = canRefit ? m_tlas : VK_NULL_HANDLE;
    buildInfo.geometryCount = 1;
    buildInfo.pGeometries = &geom;

    VkAccelerationStructureBuildSizesInfoKHR sizeInfo{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_BUILD_SIZES_INFO_KHR};
    vkGetAccelerationStructureBuildSizesKHR(ctx.device(), VK_ACCELERATION_STRUCTURE_BUILD_TYPE_DEVICE_KHR,
                                            &buildInfo, &count, &sizeInfo);

    if (m_tlasBuffer.size < sizeInfo.accelerationStructureSize) {
        if (m_tlas || m_tlasBuffer.buffer) {
            vkDeviceWaitIdle(ctx.device());
        }
        if (m_tlas) {
            vkDestroyAccelerationStructureKHR(ctx.device(), m_tlas, nullptr);
            m_tlas = VK_NULL_HANDLE;
        }
        destroyBuffer(ctx, m_tlasBuffer);
        m_tlasBuffer = createBuffer(ctx, sizeInfo.accelerationStructureSize * 2,
            VK_BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE);

        VkAccelerationStructureCreateInfoKHR asci{VK_STRUCTURE_TYPE_ACCELERATION_STRUCTURE_CREATE_INFO_KHR};
        asci.buffer = m_tlasBuffer.buffer;
        asci.size = m_tlasBuffer.size;
        asci.type = VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR;
        AETHER_CHECK_VK(vkCreateAccelerationStructureKHR(ctx.device(), &asci, nullptr, &m_tlas));
        ++m_tlasGeneration; // A replacement can reuse the previous handle.
        buildInfo.mode = VK_BUILD_ACCELERATION_STRUCTURE_MODE_BUILD_KHR;
        buildInfo.srcAccelerationStructure = VK_NULL_HANDLE;
    }

    VkDeviceSize needScratch = std::max(sizeInfo.buildScratchSize, sizeInfo.updateScratchSize);
    if (m_tlasScratch.size < needScratch) {
        if (m_tlasScratch.buffer) vkDeviceWaitIdle(ctx.device());
        destroyBuffer(ctx, m_tlasScratch);
        m_tlasScratch = createBuffer(ctx, needScratch * 2,
            VK_BUFFER_USAGE_STORAGE_BUFFER_BIT, VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE, false, ctx.minScratchAlignment());
    }

    buildInfo.dstAccelerationStructure = m_tlas;
    buildInfo.scratchData.deviceAddress = m_tlasScratch.address;

    VkAccelerationStructureBuildRangeInfoKHR range{};
    range.primitiveCount = count;
    const VkAccelerationStructureBuildRangeInfoKHR* pRange = &range;
    vkCmdBuildAccelerationStructuresKHR(cmd, 1, &buildInfo, &pRange);

    if (buildInfo.mode == VK_BUILD_ACCELERATION_STRUCTURE_MODE_UPDATE_KHR) {
        ++m_tlasRefitsSinceBuild;
        ++m_tlasRefitTotal;
    } else {
        m_tlasBuiltCount = count;
        m_tlasRefitsSinceBuild = 0;
        m_tlasAllowsUpdate = wantUpdatable;
        ++m_tlasRebuildTotal;
    }
    m_tlasHasDynamic = hasDynamicObjects;
    m_lastMeshRendererCount = mrView.size();
    m_lastTlasHash = anyRefit && !street_perf::baseline ? 0 : instHash;
    m_lastTlasTopoHash = topoHash;

    VkMemoryBarrier2 mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
    mb.srcStageMask = VK_PIPELINE_STAGE_2_ACCELERATION_STRUCTURE_BUILD_BIT_KHR;
    mb.srcAccessMask = VK_ACCESS_2_ACCELERATION_STRUCTURE_WRITE_BIT_KHR;
    mb.dstStageMask = VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT
                    | (ctx.supportsRayTracingPipeline() ? VK_PIPELINE_STAGE_2_RAY_TRACING_SHADER_BIT_KHR : 0ull);
    mb.dstAccessMask = VK_ACCESS_2_ACCELERATION_STRUCTURE_READ_BIT_KHR;
    VkDependencyInfo dep{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
    dep.memoryBarrierCount = 1;
    dep.pMemoryBarriers = &mb;
    vkCmdPipelineBarrier2(cmd, &dep);
}

} // namespace aether
