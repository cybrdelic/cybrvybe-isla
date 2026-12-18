#pragma once

#include "core/log.hpp"
#include "core/surface_types.hpp"
#include "scene/scene.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <unordered_map>
#include <vector>

namespace aether::isla_vista {

// Partitions monolithic architectural walls, roads, sidewalks, curbs (> 6,000 tris) into compact <= 3,600-tri
// spatial chunks and splits combined multi-window glass meshes into individually shatterable window panes.
// Runs ONCE at Isla Vista load time BEFORE GPU sync:
//  - Unlocks 6570 | Float coat 0/1 (208k/231k tris), Capped garden wall (90k), roads/sidewalks (60k-230k),
//    and all 20+ neighbor houses > 30k tris for fast <0.5 ms wall carving in small 4k Destr_Structure pages!
//  - Preserves 100% of authored 2K PBR UVs, normals, tangents, vertex AO & material bindings.
inline void partitionLargeDestructibleMeshes(Scene& scene) {
    auto& reg = scene.registry();
    auto& meshes = scene.meshes();
    const auto& mats = scene.materials();

    // Count mesh usage so we only split single-owner architectural/hardscape shells (never shared instanced kits).
    std::vector<u32> meshUseCount(meshes.size(), 0u);
    std::vector<Entity> initialEntities;
    initialEntities.reserve(reg.view<MeshRenderer>().size());
    for (Entity e : reg.view<MeshRenderer>()) {
        const auto& mr = reg.get<MeshRenderer>(e);
        if (mr.visible && mr.meshId < meshes.size()) {
            ++meshUseCount[mr.meshId];
            initialEntities.push_back(e);
        }
    }

    auto buildChunkMesh = [](const MeshData& src, const std::vector<u32>& triIndices,
                             std::vector<u32>& remap) -> MeshData {
        MeshData dst{};
        dst.name = src.name;
        dst.dynamic = false;
        dst.alphaTested = src.alphaTested;
        dst.roleFlags = src.roleFlags;
        dst.surfaceClass = src.surfaceClass;
        dst.indices.reserve(triIndices.size());
        dst.vertices.reserve(std::min(src.vertices.size(), triIndices.size()));
        for (u32 idx : triIndices) {
            u32& slot = remap[idx];
            if (slot == UINT32_MAX) {
                slot = static_cast<u32>(dst.vertices.size());
                dst.vertices.push_back(src.vertices[idx]);
            }
            dst.indices.push_back(slot);
        }
        for (u32 idx : triIndices) remap[idx] = UINT32_MAX;
        computeBounds(dst);
        return dst;
    };

    struct PendingSpawn {
        Transform tf;
        PrevTransform prev;
        MeshRenderer mr;
        MeshData mesh;
    };
    std::vector<PendingSpawn> spawns;

    std::size_t splitArchCount = 0u;
    std::size_t archChunkTotal = 0u;
    std::size_t splitGlassCount = 0u;
    std::size_t glassPaneTotal = 0u;

    for (Entity e : initialEntities) {
        if (!reg.has<MeshRenderer>(e) || !reg.has<Transform>(e)) continue;
        if (reg.has<RigidBody>(e) || reg.has<SkinnedMesh>(e) || reg.has<ClothBody>(e) || reg.has<VisualEffect>(e)) continue;
        if (scene.isInteractiveDoorEntity(e)) continue;

        const auto mr = reg.get<MeshRenderer>(e);
        if (!mr.visible || mr.meshId >= meshes.size() || mr.materialId >= mats.size()) continue;
        if (meshUseCount[mr.meshId] != 1u) continue;

        const MeshData& src = meshes[mr.meshId];
        if (src.dynamic || src.vertices.empty() || src.indices.size() < 9u || (src.indices.size() % 3u) != 0u) continue;
        if (hasRole(src.roleFlags, MeshRoleFlags::Foliage) ||
            hasRole(src.roleFlags, MeshRoleFlags::Backdrop) ||
            hasRole(src.roleFlags, MeshRoleFlags::DestructionPool)) continue;

        const std::string_view nm(src.name);
        if (nm.starts_with("G | Formation") || nm.starts_with("G | Corner grade") ||
            nm.starts_with("IVC/") || nm.starts_with("Coast ") ||
            nm.find("Courtyard sod") != std::string_view::npos ||
            nm.find("Sod tillers") != std::string_view::npos) continue;

        const auto& mat = mats[mr.materialId];
        if (src.surfaceClass == SurfaceClass::Water || mat.name == "Pacific water" || mat.name == "Swash") continue;
        const bool isGlass = (mat.gpu.transmission > 0.35f && mat.gpu.proceduralType == 0u);
        const std::size_t triCount = src.indices.size() / 3u;
        const Transform tf = reg.get<Transform>(e);
        const PrevTransform prev = reg.has<PrevTransform>(e) ? reg.get<PrevTransform>(e) : PrevTransform{tf.matrix()};
        const glm::vec3 ext = glm::abs(tf.scale * (src.aabbMax - src.aabbMin));
        const f32 maxSpan = std::max({ext.x, ext.y, ext.z});

        // 1. Multi-window glass splitter: separate disconnected window panes in combined glass meshes (> 2.6m)
        if (isGlass && maxSpan > 2.6f && triCount >= 4u && triCount <= 36000u) {
            std::vector<u32> parent(triCount);
            for (u32 i = 0; i < triCount; ++i) parent[i] = i;
            auto findRoot = [&](u32 x) {
                while (parent[x] != x) { parent[x] = parent[parent[x]]; x = parent[x]; }
                return x;
            };
            auto unite = [&](u32 a, u32 b) {
                a = findRoot(a); b = findRoot(b);
                if (a != b) parent[a] = b;
            };

            auto keyFor = [](const glm::vec3& p) -> u64 {
                const i64 ix = static_cast<i64>(std::llround(p.x * 200.0f));
                const i64 iy = static_cast<i64>(std::llround(p.y * 200.0f));
                const i64 iz = static_cast<i64>(std::llround(p.z * 200.0f));
                return (static_cast<u64>(ix) * 73856093ull) ^
                       (static_cast<u64>(iy) * 19349663ull) ^
                       (static_cast<u64>(iz) * 83492791ull);
            };

            std::unordered_map<u64, u32> vertOwner;
            vertOwner.reserve(src.vertices.size() * 2u);
            for (u32 t = 0; t < triCount; ++t) {
                for (int k = 0; k < 3; ++k) {
                    const u32 vi = src.indices[t * 3u + k];
                    if (vi >= src.vertices.size()) continue;
                    const u64 ky = keyFor(src.vertices[vi].position);
                    auto [it, ins] = vertOwner.emplace(ky, t);
                    if (!ins) unite(t, it->second);
                }
            }

            std::unordered_map<u32, std::vector<u32>> islands;
            for (u32 t = 0; t < triCount; ++t) {
                auto& dstIdx = islands[findRoot(t)];
                dstIdx.push_back(src.indices[t * 3u + 0u]);
                dstIdx.push_back(src.indices[t * 3u + 1u]);
                dstIdx.push_back(src.indices[t * 3u + 2u]);
            }

            if (islands.size() >= 2u && islands.size() <= 96u) {
                std::vector<u32> remap(src.vertices.size(), UINT32_MAX);
                std::vector<MeshData> panes;
                panes.reserve(islands.size());
                for (const auto& [root, idxList] : islands) {
                    if (idxList.size() < 3u) continue;
                    panes.push_back(buildChunkMesh(src, idxList, remap));
                }
                if (panes.size() >= 2u) {
                    meshes[mr.meshId] = std::move(panes[0]);
                    for (std::size_t pi = 1u; pi < panes.size(); ++pi) {
                        spawns.push_back({tf, prev, mr, std::move(panes[pi])});
                    }
                    ++splitGlassCount;
                    glassPaneTotal += panes.size();
                }
            }
            continue;
        }

        // 2. Monolithic architectural wall & street hardscape chunker (> 6,000 tris -> <= 3,600 tris per spatial chunk)
        if (isGlass || triCount <= 6000u || triCount > 450000u) continue;

        const bool isFlatHardscape = (ext.y <= 1.25f) || hasRole(src.roleFlags, MeshRoleFlags::GroundHardscape);
        const f32 sx = std::max(0.05f, std::abs(tf.scale.x));
        const f32 sy = std::max(0.05f, std::abs(tf.scale.y));
        const f32 sz = std::max(0.05f, std::abs(tf.scale.z));
        const f32 cellX = (isFlatHardscape ? 8.0f : 5.5f) / sx;
        const f32 cellY = (isFlatHardscape ? 8.0f : 3.6f) / sy;
        const f32 cellZ = (isFlatHardscape ? 8.0f : 5.5f) / sz;

        auto cellHash = [](int cx, int cy, int cz) -> u64 {
            return (static_cast<u64>(static_cast<u32>(cx)) * 73856093ull) ^
                   (static_cast<u64>(static_cast<u32>(cy)) * 19349663ull) ^
                   (static_cast<u64>(static_cast<u32>(cz)) * 83492791ull);
        };

        std::unordered_map<u64, std::vector<u32>> grid;
        grid.reserve(std::min<std::size_t>(triCount / 256u + 16u, 512u));
        for (std::size_t f = 0; f < src.indices.size(); f += 3u) {
            const u32 i0 = src.indices[f + 0u];
            const u32 i1 = src.indices[f + 1u];
            const u32 i2 = src.indices[f + 2u];
            if (i0 >= src.vertices.size() || i1 >= src.vertices.size() || i2 >= src.vertices.size()) continue;
            const glm::vec3 c = (src.vertices[i0].position + src.vertices[i1].position + src.vertices[i2].position) * (1.0f / 3.0f);
            const int cx = static_cast<int>(std::floor(c.x / cellX));
            const int cy = static_cast<int>(std::floor(c.y / cellY));
            const int cz = static_cast<int>(std::floor(c.z / cellZ));
            auto& b = grid[cellHash(cx, cy, cz)];
            b.push_back(i0);
            b.push_back(i1);
            b.push_back(i2);
        }

        // Recursively subdivide any dense cell still exceeding 3,600 triangles along its longest spatial axis
        constexpr std::size_t kMaxChunkTris = 3600u;
        std::vector<std::vector<u32>> finalBuckets;
        finalBuckets.reserve(grid.size() * 2u);

        auto pushOrSplit = [&](auto&& self, std::vector<u32>&& idxList, int depth) -> void {
            const std::size_t nTris = idxList.size() / 3u;
            if (nTris == 0u) return;
            if (nTris <= kMaxChunkTris || depth >= 10) {
                finalBuckets.push_back(std::move(idxList));
                return;
            }
            glm::vec3 cMin(1e9f), cMax(-1e9f);
            struct TriCent { f32 key; u32 i0, i1, i2; };
            std::vector<TriCent> tris;
            tris.reserve(nTris);
            for (std::size_t f = 0; f < idxList.size(); f += 3u) {
                const u32 a = idxList[f], b = idxList[f + 1u], c = idxList[f + 2u];
                const glm::vec3 ctr = (src.vertices[a].position + src.vertices[b].position + src.vertices[c].position) * (1.0f / 3.0f);
                cMin = glm::min(cMin, ctr);
                cMax = glm::max(cMax, ctr);
                tris.push_back({0.0f, a, b, c});
            }
            const glm::vec3 span = cMax - cMin;
            int axis = 0;
            if (span.y > span.x && span.y >= span.z) axis = 1;
            else if (span.z > span.x && span.z > span.y) axis = 2;
            for (auto& tr : tris) {
                tr.key = src.vertices[tr.i0].position[axis] + src.vertices[tr.i1].position[axis] + src.vertices[tr.i2].position[axis];
            }
            const std::size_t mid = tris.size() / 2u;
            std::nth_element(tris.begin(), tris.begin() + mid, tris.end(),
                             [](const TriCent& a, const TriCent& b) { return a.key < b.key; });

            std::vector<u32> leftIdx, rightIdx;
            leftIdx.reserve(mid * 3u);
            rightIdx.reserve((tris.size() - mid) * 3u);
            for (std::size_t i = 0; i < mid; ++i) {
                leftIdx.push_back(tris[i].i0); leftIdx.push_back(tris[i].i1); leftIdx.push_back(tris[i].i2);
            }
            for (std::size_t i = mid; i < tris.size(); ++i) {
                rightIdx.push_back(tris[i].i0); rightIdx.push_back(tris[i].i1); rightIdx.push_back(tris[i].i2);
            }
            self(self, std::move(leftIdx), depth + 1);
            self(self, std::move(rightIdx), depth + 1);
        };

        for (auto& [key, bucket] : grid) {
            pushOrSplit(pushOrSplit, std::move(bucket), 0);
        }

        if (finalBuckets.size() < 2u) continue;

        std::vector<u32> remap(src.vertices.size(), UINT32_MAX);
        std::vector<MeshData> chunks;
        chunks.reserve(finalBuckets.size());
        for (const auto& b : finalBuckets) {
            if (b.size() < 3u) continue;
            chunks.push_back(buildChunkMesh(src, b, remap));
        }
        if (chunks.size() < 2u) continue;

        meshes[mr.meshId] = std::move(chunks[0]);
        for (std::size_t ci = 1u; ci < chunks.size(); ++ci) {
            spawns.push_back({tf, prev, mr, std::move(chunks[ci])});
        }
        ++splitArchCount;
        archChunkTotal += chunks.size();
    }

    // Commit all newly created chunk entities & meshes safely after iterating initialEntities
    for (auto& sp : spawns) {
        const u32 newMeshId = scene.addMesh(std::move(sp.mesh));
        MeshRenderer newMr = sp.mr;
        newMr.meshId = newMeshId;
        Entity ne = reg.create();
        reg.emplace<Transform>(ne, sp.tf);
        reg.emplace<PrevTransform>(ne, sp.prev);
        reg.emplace<MeshRenderer>(ne, newMr);
    }

    if (splitArchCount > 0u || splitGlassCount > 0u) {
        AETHER_INFO("Destruction", "Partitioned %zu monolithic walls/streets into %zu <=3.6k-tri carvable chunks & %zu multi-window glass meshes into %zu panes",
                    splitArchCount, archChunkTotal, splitGlassCount, glassPaneTotal);
    }
}

} // namespace aether::isla_vista
