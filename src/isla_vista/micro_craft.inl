#pragma once
// Hardware-instanced micro-craft & Santa Barbara coastal hero kits (Wave 1 + Wave 3):
//   - 9 CAD nuts/bolts hardware GLBs (Simpson bases, bolted brackets, SCE conduit/meter, brass hose bibb,
//     curb storm grates, roof pipe/turbine boots, stainless handrail flanges, fence hardware)
//   - 8 Wave 1 individual 3D botanical GLBs (poppies, iceplant, mustard, dandelions, crack weeds, garden blooms, feathered grass)
//   - 16 Wave 3 hero Santa Barbara botanical & architectural GLBs (bird-of-paradise, agaves, lavender, wetland cattails,
//     beach bull-kelp/driftwood, eucalyptus leaf litter, 2-story downspouts/splashblocks, Del Playa mailboxes,
//     terracotta geranium pots, 3-board surfboard racks, beach rinse shower, bolted redwood gates,
//     rooftop HVAC condensers, monocrystalline solar arrays, coastal twin trash/recycling bins, UCen cafe umbrella tables)
//
// Every kit loads ONCE (shared BLAS per submesh) and uses zero-churn distance-banded TLAS masks:
//   "Micro/"    ->  44 m (fine bolts, crack weeds, dandelions, leaf litter, flowerpots, lavender)
//   "MicroMid/" ->  95 m (feathered grass clumps, iceplant, mailboxes, downspouts, surfboard racks, beach showers)
//   "MicroFar/" -> 260 m (Lagoon cattails, UCen cafe umbrellas, Storke agaves, rooftop HVAC/solar, beach kelp/driftwood)

namespace aether::isla_vista {

inline void installMicroCraftKits(Scene& scene, const std::filesystem::path& propsRoot) {
    namespace fs = std::filesystem;
    const fs::path kitDir1 = propsRoot / "micro_craft";
    const fs::path kitDir2 = propsRoot / "micro_craft_v2";
    if (!fs::is_directory(kitDir1) && !fs::is_directory(kitDir2)) return;

    enum class CraftRange { Near, Mid, Far };

    struct AssetTemplate {
        std::vector<MeshRenderer> parts;
        std::vector<glm::mat4> localMats;
        bool cellBatch = false;
        bool valid() const { return !parts.empty(); }
    };

    auto setDetailTag = [](MaterialGPU& gpu, u32 tag) {
        gpu.gltfAuthored = (gpu.gltfAuthored & 0xFFFF00FFu) | ((tag & 0xFFu) << 8u);
    };

    auto loadKitFrom = [&](const fs::path& dir, const char* fileName, CraftRange range,
                           bool castShadows = true, bool secondaryVisible = true, bool cellBatch = false) -> AssetTemplate {
        AssetTemplate tpl{};
        tpl.cellBatch = cellBatch;
        const fs::path path = dir / fileName;
        if (!fs::is_regular_file(path)) return tpl;

        auto& reg = scene.registry();
        const std::size_t prevMeshes = scene.meshes().size();
        const std::size_t prevMats   = scene.materials().size();
        const std::size_t prevEnts   = reg.view<MeshRenderer>().size();

        GltfImportOptions opt{};
        opt.authoredMaterialsOnly = true;
        opt.autoPlayAnimations = false;
        if (!loadGltfScene(path.string(), scene, glm::vec3(0.0f), 1.0f, opt)) return tpl;

        const std::string prefix = (range == CraftRange::Far) ? "MicroFar/" :
                                   (range == CraftRange::Mid) ? "MicroMid/" : "Micro/";
        for (std::size_t mi = prevMeshes; mi < scene.meshes().size(); ++mi) {
            auto& mesh = scene.meshes()[mi];
            mesh.dynamic = false;
            if (!mesh.name.starts_with(prefix)) mesh.name = prefix + std::string(fileName) + "/" + mesh.name;
        }

        for (std::size_t mi = prevMats; mi < scene.materials().size(); ++mi) {
            auto& entry = scene.materials()[mi];
            const std::string_view n(entry.name);
            auto& g = entry.gpu;
            // Strictly opaque fast-path (staticAlpha=0(), blend=0(), procedural=0(), sss=0())
            g.gltfAlphaMode = 1u;
            g.gltfAlphaFactor = 1.0f;
            g.baseColor.a = 1.0f;
            g.transmission = 0.0f;
            g.proceduralType = 0u;
            g.subsurfaceColor.a = 0.0f;

            if (n.starts_with("Flora_Petal") || n.starts_with("Flora_Bloom")) {
                g.flags = 0.38f; // luminous sunlit petal backscatter via bsdf.glsl islaLeaf()
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.38f, 0.62f);
                setDetailTag(g, 7u);
            } else if (n.starts_with("Flora_Leaf") || n.starts_with("Flora_Stem") || n.starts_with("Flora_Grass")) {
                g.flags = 0.30f; // organic waxy leaf / cattail / grass translucency
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.36f, 0.72f);
                setDetailTag(g, n.find("Grass") != std::string_view::npos ? 12u : 7u);
            } else if (n == "HW_GalvSteel" || n == "HW_CastIron" || n == "HW_Brass" || n == "HW_Stainless" ||
                       n == "HW_Aluminum" || n == "HW_BlackIron") {
                g.metallic = (n == "HW_CastIron" || n == "HW_BlackIron") ? 0.76f : 0.88f;
                g.roughness = std::clamp(g.roughness, 0.34f, 0.56f);
                g.normalStrength = std::max(g.normalStrength, 1.45f);
                setDetailTag(g, 15u);
            } else if (n == "HW_Concrete") {
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.76f, 0.94f);
                g.normalStrength = std::max(g.normalStrength, 1.65f);
                setDetailTag(g, 1u);
            } else if (n == "HW_WoodWeathered" || n == "HW_WoodRedwood") {
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.66f, 0.90f);
                g.normalStrength = std::max(g.normalStrength, 1.50f);
                setDetailTag(g, 9u);
            } else if (n == "HW_Terracotta") {
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.62f, 0.86f);
                g.normalStrength = std::max(g.normalStrength, 1.40f);
                setDetailTag(g, 2u);
            } else if (n == "HW_SolarGlass") {
                g.metallic = 0.14f;
                g.roughness = 0.07f;
                g.ior = 1.52f;
                setDetailTag(g, 11u);
            } else if (n == "HW_GlassMeter") {
                g.metallic = 0.0f;
                g.roughness = 0.03f;
                g.transmission = 0.92f; // clear glass fast-path (>0.70f, keeps blend=0 & staticAlpha=0)
                g.ior = 1.52f;
                setDetailTag(g, 11u);
            } else if (n == "HW_KelpWet") {
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.16f, 0.34f); // glistening wet ocean bull-kelp!
                setDetailTag(g, 7u);
            } else if (n == "HW_Canvas") {
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.76f, 0.94f);
                g.flags = 0.24f; // subtle sunlit umbrella canopy translucency!
                setDetailTag(g, 20u);
            } else if (n == "HW_PaintedMetal") {
                g.metallic = 0.32f;
                g.roughness = std::clamp(g.roughness, 0.36f, 0.58f);
                setDetailTag(g, 3u);
            } else {
                g.roughness = std::clamp(g.roughness, 0.42f, 0.92f);
            }
        }

        struct RawPart { MeshRenderer mr; glm::mat4 lm; };
        std::vector<RawPart> rawParts;
        const auto& view = reg.view<MeshRenderer>();
        for (std::size_t ei = prevEnts; ei < view.size(); ++ei) {
            Entity e = view[ei];
            auto& mr = reg.get<MeshRenderer>(e);
            const glm::mat4 lm = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
            MeshRenderer instMr = mr;
            instMr.visible = instMr.primaryVisible = true;
            instMr.secondaryVisible = secondaryVisible;
            instMr.castShadows = castShadows;
            rawParts.push_back({instMr, lm});
            mr.visible = mr.primaryVisible = mr.secondaryVisible = mr.castShadows = false;
        }

        // Merge same-texture primitives within this kit prototype (baking local transform + baseColor ratio
        // into vertex colors) so multi-part flora & hero props consume 1-2 TLAS instances per spawn instead of 4-10!
        struct KitMatSig {
            i32 aTex, mrTex, nTex, eTex;
            u32 authored;
            int metalBin, roughBin;
            bool operator<(const KitMatSig& o) const {
                return std::tie(aTex, mrTex, nTex, eTex, authored, metalBin, roughBin) <
                       std::tie(o.aTex, o.mrTex, o.nTex, o.eTex, o.authored, o.metalBin, o.roughBin);
            }
        };
        const bool smallGroundFlora = (!castShadows && !secondaryVisible);
        std::map<KitMatSig, std::vector<RawPart>> groups;
        for (const auto& rp : rawParts) {
            if (rp.mr.meshId >= scene.meshes().size() || rp.mr.materialId >= scene.materials().size()) continue;
            const auto& g = scene.materials()[rp.mr.materialId].gpu;
            KitMatSig sig{
                g.albedoTex, g.mrTex, g.normalTex, g.emissiveTex,
                smallGroundFlora ? (g.gltfAuthored & 0xFFFF00FFu) : g.gltfAuthored,
                int(std::lround(g.metallic * 10.f)),
                smallGroundFlora ? 0 : int(std::lround(g.roughness * 4.f))
            };
            groups[sig].push_back(rp);
        }
        u32 gIdx = 0;
        for (auto& [sig, items] : groups) {
            if (items.size() == 1u) {
                tpl.parts.push_back(items[0].mr);
                tpl.localMats.push_back(items[0].lm);
                continue;
            }
            bool sameMat = true;
            const u32 firstMatId = items[0].mr.materialId;
            for (const auto& rp : items) sameMat &= (rp.mr.materialId == firstMatId);
            u32 targetMatId = firstMatId;
            glm::vec3 maxCol(1.0f);
            if (!sameMat) {
                maxCol = glm::vec3(1e-4f);
                float maxFlags = 0.f;
                float roughSum = 0.f;
                for (const auto& rp : items) {
                    const auto& g = scene.materials()[rp.mr.materialId].gpu;
                    maxCol = glm::max(maxCol, glm::vec3(g.baseColor));
                    maxFlags = std::max(maxFlags, g.flags);
                    roughSum += g.roughness;
                }
                auto mergedMat = scene.materials()[firstMatId];
                mergedMat.name = std::string(fileName) + "_mergedMat_" + std::to_string(gIdx);
                mergedMat.gpu.baseColor = glm::vec4(maxCol, 1.0f);
                mergedMat.gpu.flags = maxFlags;
                mergedMat.gpu.roughness = roughSum / float(items.size());
                targetMatId = scene.addMaterial(std::move(mergedMat));
            }
            MeshData merged{};
            merged.name = prefix + std::string(fileName) + "/merged_" + std::to_string(gIdx++);
            merged.dynamic = false;
            for (const auto& rp : items) {
                const auto& src = scene.meshes()[rp.mr.meshId];
                if (src.vertices.empty() || src.indices.empty()) continue;
                const u32 baseV = static_cast<u32>(merged.vertices.size());
                const glm::mat3 m3(rp.lm);
                const float det = glm::determinant(m3);
                const glm::mat3 nMat = (std::abs(det) > 1e-8f) ? glm::transpose(glm::inverse(m3)) : glm::mat3(1.f);
                const glm::vec3 subCol = glm::vec3(scene.materials()[rp.mr.materialId].gpu.baseColor);
                const glm::vec3 scaleCol = sameMat ? glm::vec3(1.0f) : glm::clamp(subCol / maxCol, glm::vec3(0.f), glm::vec3(1.f));
                merged.vertices.reserve(merged.vertices.size() + src.vertices.size());
                for (auto v : src.vertices) {
                    v.position = glm::vec3(rp.lm * glm::vec4(v.position, 1.0f));
                    const glm::vec3 nn = nMat * v.normal;
                    v.normal = glm::dot(nn, nn) > 1e-12f ? glm::normalize(nn) : glm::vec3(0.f, 1.f, 0.f);
                    const glm::vec3 tt = m3 * glm::vec3(v.tangent);
                    v.tangent = glm::vec4(glm::dot(tt, tt) > 1e-12f ? glm::normalize(tt) : glm::vec3(1.f, 0.f, 0.f), v.tangent.w);
                    v.color.r *= scaleCol.r;
                    v.color.g *= scaleCol.g;
                    v.color.b *= scaleCol.b;
                    merged.vertices.push_back(v);
                }
                merged.indices.reserve(merged.indices.size() + src.indices.size());
                for (u32 idx : src.indices) merged.indices.push_back(baseV + idx);
            }
            if (merged.indices.empty()) continue;
            computeBounds(merged);
            const u32 newMeshId = scene.addMesh(std::move(merged));
            MeshRenderer newMr = items[0].mr;
            newMr.meshId = newMeshId;
            newMr.materialId = targetMatId;
            tpl.parts.push_back(newMr);
            tpl.localMats.push_back(glm::mat4(1.0f));
        }
        return tpl;
    };

    // Fast compact walkable surface probe list (paved + soft ground + beach sand, tagged with hardscape flag)
    struct GroundCandidate {
        u32 meshId;
        glm::mat4 worldM;
        glm::vec3 lo, hi;
        bool isHardscape;
    };
    std::vector<GroundCandidate> groundMeshes;
    {
        const auto& reg = scene.registry();
        const auto& meshes = scene.meshes();
        for (auto e : reg.view<MeshRenderer>()) {
            const auto& mr = reg.get<MeshRenderer>(e);
            if (!mr.visible || mr.meshId >= meshes.size()) continue;
            const auto& m = meshes[mr.meshId];
            if (m.dynamic || m.indices.size() < 3u || m.indices.size() > 180000u) continue;
            const std::string_view nm(m.name);
            const bool isHardscape =
                nm.starts_with("G | Tooled") || nm.starts_with("G | Rolled") || nm.starts_with("G | Paving") ||
                nm.starts_with("G | Driveway") || nm.starts_with("G | Cast walks") || nm.starts_with("G | Tar") ||
                nm.starts_with("G | Running") || nm.starts_with("Promenade/brick") ||
                nm.find("Side courts") != std::string_view::npos ||
                nm.find("Porch thresholds") != std::string_view::npos;
            const bool isWalkable = isHardscape ||
                nm.starts_with("IVC/surf") || nm.starts_with("IVC/stone") ||
                nm.starts_with("IVC/sward") || nm.starts_with("IVC/dg") || nm.starts_with("IVC/ochre") ||
                nm.starts_with("G | Formation") ||
                nm.find("Courtyard") != std::string_view::npos;
            if (!isWalkable) continue;
            const glm::mat4 wm = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
            const glm::vec3 c0 = glm::vec3(wm * glm::vec4(m.aabbMin, 1.0f));
            const glm::vec3 c1 = glm::vec3(wm * glm::vec4(m.aabbMax, 1.0f));
            const glm::vec3 lo = glm::min(c0, c1), hi = glm::max(c0, c1);
            if (lo.y > 2.2f || hi.y < -11.8f) continue;
            groundMeshes.push_back({mr.meshId, wm, lo, hi, isHardscape});
        }
    }

    auto probeGroundY = [&](float wx, float wz, float fallbackY, float minY = -1.2f, float maxY = 1.4f,
                            bool* outHardscape = nullptr) -> float {
        float bestY = -1e9f;
        bool bestHard = false;
        const auto& meshes = scene.meshes();
        for (const auto& gc : groundMeshes) {
            if (wx < gc.lo.x - 0.15f || wx > gc.hi.x + 0.15f || wz < gc.lo.z - 0.15f || wz > gc.hi.z + 0.15f) continue;
            const auto& m = meshes[gc.meshId];
            for (std::size_t ti = 0; ti + 2u < m.indices.size(); ti += 3u) {
                const glm::vec3 a = glm::vec3(gc.worldM * glm::vec4(m.positionAt(m.indices[ti + 0u]), 1.0f));
                const glm::vec3 b = glm::vec3(gc.worldM * glm::vec4(m.positionAt(m.indices[ti + 1u]), 1.0f));
                const glm::vec3 c = glm::vec3(gc.worldM * glm::vec4(m.positionAt(m.indices[ti + 2u]), 1.0f));
                if (std::max({a.x, b.x, c.x}) < wx || std::min({a.x, b.x, c.x}) > wx) continue;
                if (std::max({a.z, b.z, c.z}) < wz || std::min({a.z, b.z, c.z}) > wz) continue;
                const float det = (b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x);
                if (std::abs(det) < 1e-7f) continue;
                const float u = ((wx - a.x) * (c.z - a.z) - (wz - a.z) * (c.x - a.x)) / det;
                const float v = ((b.x - a.x) * (wz - a.z) - (b.z - a.z) * (wx - a.x)) / det;
                if (u >= -1e-4f && v >= -1e-4f && u + v <= 1.0001f) {
                    const glm::vec3 fn = glm::cross(b - a, c - a);
                    if (std::abs(fn.y) < 0.50f * glm::length(fn)) continue;
                    const float y = a.y + u * (b.y - a.y) + v * (c.y - a.y);
                    if (y >= minY && y <= maxY && y > bestY) {
                        bestY = y;
                        bestHard = gc.isHardscape;
                    }
                }
            }
        }
        if (outHardscape) *outHardscape = (bestY > -100.f) ? bestHard : false;
        return (bestY > -100.f) ? bestY : fallbackY;
    };

    auto hash01 = [](u32 s) -> float {
        s ^= s >> 16; s *= 0x7feb352du; s ^= s >> 15; s *= 0x846ca68bu; s ^= s >> 16;
        return float(s & 0x00FFFFFFu) / 16777216.0f;
    };

    struct PendingCellPart {
        u32 meshId;
        u32 materialId;
        bool castShadows;
        bool secondaryVisible;
        glm::mat4 worldM;
    };
    struct CellKey {
        u32 matId;
        int cx, cz;
        bool operator<(const CellKey& o) const { return std::tie(matId, cx, cz) < std::tie(o.matId, o.cx, o.cz); }
    };
    std::map<CellKey, std::vector<PendingCellPart>> cellBatches;

    std::size_t totalInstances = 0;
    std::size_t totalEntities = 0;
    auto spawn = [&](const AssetTemplate& tpl, glm::vec3 pos, float yawRad, glm::vec3 sc = glm::vec3(1.f), float pitchRad = 0.f) {
        if (!tpl.valid()) return;
        auto& reg = scene.registry();
        const glm::quat q = glm::angleAxis(yawRad, glm::vec3(0, 1, 0)) * glm::angleAxis(pitchRad, glm::vec3(1, 0, 0));
        const glm::mat4 rootM = glm::translate(glm::mat4(1.0f), pos) * glm::mat4_cast(q) * glm::scale(glm::mat4(1.0f), sc);
        for (std::size_t i = 0; i < tpl.parts.size(); ++i) {
            const glm::mat4 fm = rootM * tpl.localMats[i];
            if (tpl.cellBatch) {
                const glm::vec3 wp = glm::vec3(fm[3]);
                const CellKey ck{tpl.parts[i].materialId, int(std::floor(wp.x / 16.f)), int(std::floor(wp.z / 16.f))};
                cellBatches[ck].push_back({tpl.parts[i].meshId, tpl.parts[i].materialId, tpl.parts[i].castShadows, tpl.parts[i].secondaryVisible, fm});
                continue;
            }
            Transform tf{};
            tf.position = glm::vec3(fm[3]);
            glm::vec3 sx(glm::length(glm::vec3(fm[0])), glm::length(glm::vec3(fm[1])), glm::length(glm::vec3(fm[2])));
            tf.scale = sx;
            glm::mat3 rm(sx.x > 1e-6f ? glm::vec3(fm[0]) / sx.x : glm::vec3(1, 0, 0),
                         sx.y > 1e-6f ? glm::vec3(fm[1]) / sx.y : glm::vec3(0, 1, 0),
                         sx.z > 1e-6f ? glm::vec3(fm[2]) / sx.z : glm::vec3(0, 0, 1));
            tf.rotation = glm::normalize(glm::quat_cast(rm));
            Entity e = reg.create();
            reg.emplace<Transform>(e, tf);
            reg.emplace<PrevTransform>(e, PrevTransform{fm});
            reg.emplace<MeshRenderer>(e, tpl.parts[i]);
            ++totalEntities;
        }
        ++totalInstances;
    };

    // Wave 1 kits (only actively placed GLBs — skip unused hwSimpson/hwBracket/hwFence to save VRAM & load time)
    const AssetTemplate hwConduit    = loadKitFrom(kitDir1, "hw_wall_conduit_meter.glb", CraftRange::Near);
    const AssetTemplate hwHoseBibb   = loadKitFrom(kitDir1, "hw_hose_bibb.glb", CraftRange::Near);
    const AssetTemplate hwStormGrate = loadKitFrom(kitDir1, "hw_curb_storm_grate.glb", CraftRange::Near);
    const AssetTemplate hwPipeBoot   = loadKitFrom(kitDir1, "hw_roof_pipe_boot.glb", CraftRange::Mid);
    const AssetTemplate hwTurbine    = loadKitFrom(kitDir1, "hw_roof_turbine_boot.glb", CraftRange::Mid);
    const AssetTemplate hwFlange     = loadKitFrom(kitDir1, "hw_handrail_flange.glb", CraftRange::Near);

    // Spatially batch small static ground flora into compact 16m TLAS cells (slashes activeSlots by thousands!)
    const AssetTemplate flPoppy      = loadKitFrom(kitDir1, "flora_california_poppy.glb", CraftRange::Near, false, false, true);
    const AssetTemplate flIceplant   = loadKitFrom(kitDir1, "flora_iceplant_bloom.glb", CraftRange::Mid, false, false, true);
    const AssetTemplate flMustard    = loadKitFrom(kitDir1, "flora_wild_mustard.glb", CraftRange::Near, false, false, true);
    const AssetTemplate flDandelion  = loadKitFrom(kitDir1, "flora_crack_dandelion.glb", CraftRange::Near, false, false, true);
    const AssetTemplate flCrackWeed  = loadKitFrom(kitDir1, "flora_crack_weeds_mixed.glb", CraftRange::Near, false, false, true);
    const AssetTemplate flGarden     = loadKitFrom(kitDir1, "flora_coastal_garden_blooms.glb", CraftRange::Near, false, false, true);
    const AssetTemplate flGrassA     = loadKitFrom(kitDir1, "flora_grass_clump_feathered.glb", CraftRange::Mid, false, false, true);
    const AssetTemplate flGrassB     = loadKitFrom(kitDir1, "flora_grass_clump_b.glb", CraftRange::Mid, false, false, true);

    // Wave 3 hero Santa Barbara botanical & architectural craft kits (skip unused ivWoodGate)
    const AssetTemplate sbBird       = loadKitFrom(kitDir2, "sb_bird_of_paradise.glb", CraftRange::Mid);
    const AssetTemplate sbAgave      = loadKitFrom(kitDir2, "sb_agave_succulent_cluster.glb", CraftRange::Far);
    const AssetTemplate sbLavender   = loadKitFrom(kitDir2, "sb_lavender_rosemary_bush.glb", CraftRange::Near, false, false, true);
    const AssetTemplate sbCattails   = loadKitFrom(kitDir2, "sb_cattails_wetland_reeds.glb", CraftRange::Far, false, false, true);
    const AssetTemplate sbKelpDrift  = loadKitFrom(kitDir2, "sb_beach_kelp_driftwood.glb", CraftRange::Far);
    const AssetTemplate sbLeafLitter = loadKitFrom(kitDir2, "sb_eucalyptus_leaf_litter.glb", CraftRange::Near, false, false, true);

    const AssetTemplate ivDownspout  = loadKitFrom(kitDir2, "iv_downspout_splashblock.glb", CraftRange::Mid);
    const AssetTemplate ivMailbox    = loadKitFrom(kitDir2, "iv_mailbox_cluster_dp.glb", CraftRange::Mid);
    const AssetTemplate ivPots       = loadKitFrom(kitDir2, "iv_porch_terracotta_pots.glb", CraftRange::Near);
    const AssetTemplate ivSurfRack   = loadKitFrom(kitDir2, "iv_surfboard_rack_delplaya.glb", CraftRange::Mid);
    const AssetTemplate ivBeachShow  = loadKitFrom(kitDir2, "iv_beach_shower_fixture.glb", CraftRange::Mid);
    const AssetTemplate ivRoofHvac   = loadKitFrom(kitDir2, "iv_rooftop_hvac_unit.glb", CraftRange::Far);
    const AssetTemplate ivRoofSolar  = loadKitFrom(kitDir2, "iv_rooftop_solar_array.glb", CraftRange::Far);
    const AssetTemplate ivParkBins   = loadKitFrom(kitDir2, "iv_park_trash_recycling.glb", CraftRange::Far);
    const AssetTemplate ivCafeTable  = loadKitFrom(kitDir2, "iv_cafe_umbrella_table.glb", CraftRange::Far);

    const float roadAngleRad = std::atan2(0.18f, 1.0f);
    constexpr float kPi = 3.14159265f;
    u32 seed = 1337u;

    // =========================================================================
    // 1. ARCHITECTURAL "NUTS & BOLTS", UTILITY, PORCH & ROOFTOP MECHANICAL CRAFT
    // =========================================================================
    // A. Beach access stair upper approach handrail stainless bolted deck flanges
    struct StairSite { float x, startZ, z, toeZ; };
    const StairSite stairs[] = {
        { 21.0f, 66.0f,  81.4f,  88.0f}, // Camino Pescadero
        {223.0f, 93.0f, 108.1f, 114.0f}, // El Embarcadero
        {-16.0f, 70.0f,  78.9f,  98.0f}, // West Headland
    };
    for (const auto& st : stairs) {
        const float left = st.x - 2.61f;
        for (float sx : {left - 1.80f, left + 1.00f}) {
            for (float sz = st.startZ + 0.4f; sz <= st.z - 1.2f; sz += 2.6f) {
                spawn(hwFlange, {sx, -0.315f, sz}, 0.0f, glm::vec3(1.1f));
            }
        }
    }

    // B. Del Playa street-level storm-drain cast-iron curb grates (seated flush in gutter pan!)
    for (float x : {44.0f, 74.0f, 108.0f, 144.0f, 178.0f, 206.0f}) {
        for (float side : {-4.05f, 4.05f}) {
            const float gz = del_playa::center(x) + side;
            const float gy = probeGroundY(x, gz, -0.45f) - 0.070f;
            spawn(hwStormGrate, {x, gy, gz}, -roadAngleRad + (side > 0 ? kPi : 0.f));
        }
    }

    // C. 6570 & neighboring Del Playa building utilities (EXACT measured stucco wall planes: 6570 West=78.485, West-East=87.18, East=100.335, 6568 West=106.245!)
    spawn(hwConduit, {78.47f, -0.34f,  5.85f}, -kPi * 0.5f, {1.0f, 1.24f, 1.0f}); // 6570 West SCE meter bolted FLUSH on stucco wall!
    spawn(hwConduit, {100.35f,-0.34f,  4.80f},  kPi * 0.5f, {1.0f, 1.24f, 1.0f}); // 6570 East SCE meter bolted FLUSH on stucco wall!
    spawn(hwHoseBibb, {78.47f, 0.24f,  9.40f}, -kPi * 0.5f); // 6570 West brass spigot + coiled hose FLUSH on stucco wall!
    spawn(hwHoseBibb, {100.35f,0.24f, 13.80f},  kPi * 0.5f); // 6570 East spigot + coiled hose FLUSH on stucco wall!
    spawn(hwHoseBibb, {87.19f, 0.20f, 11.20f},  kPi * 0.5f); // 6570 Courtyard spigot FLUSH on West-wing East stucco wall!
    // Aluminum downspouts & concrete splash blocks mounted flush at measured stucco corners (6574 is 1-story!)
    spawn(ivDownspout, {78.46f, -0.34f, 11.15f}, -kPi * 0.5f, glm::vec3(1.0f));
    spawn(ivDownspout, {78.46f, -0.34f,  1.20f}, -kPi * 0.5f, glm::vec3(1.0f));
    spawn(ivDownspout, {100.36f,-0.34f, 14.15f},  kPi * 0.5f, glm::vec3(1.0f));
    spawn(ivDownspout, {100.36f,-0.34f,  1.80f},  kPi * 0.5f, glm::vec3(1.0f));
    spawn(ivDownspout, {106.24f,-0.34f, 16.50f}, -kPi * 0.5f, glm::vec3(1.0f));
    spawn(ivDownspout, { 73.40f,-0.34f,  8.60f},  kPi * 0.5f, {1.0f, 0.50f, 1.0f});

    // D. Del Playa curbside mailboxes (strictly clear of driveways & bin pads!), porch terracotta pots & surfboard racks
    for (float mx : {60.5f, 100.8f, 121.0f, 147.0f, 171.8f}) {
        const float mz = del_playa::center(mx) - 6.05f;
        const float my = probeGroundY(mx, mz, -0.34f) - 0.01f;
        spawn(ivMailbox, {mx, my, mz}, -roadAngleRad, glm::vec3(1.0f));
    }
    // 6570 & neighboring porch terracotta geranium / aloe pot clusters (probed flush on ground/porch!)
    struct PropSite { float x, yFb, z, yaw, sc; };
    for (const PropSite& ps : {
            PropSite{ 87.85f, -0.30f, 16.20f,  0.35f, 1.05f},
            PropSite{ 90.75f, -0.30f, 16.35f, -0.42f, 1.00f},
            PropSite{ 95.10f, -0.24f, 14.95f,  0.85f, 1.08f},
            PropSite{ 79.20f, -0.25f, 13.65f,  1.25f, 0.98f},
            PropSite{ 77.68f, -0.34f,  9.55f,  0.40f, 1.00f},
            PropSite{108.40f, -0.32f, 20.60f, -0.60f, 1.05f},
            PropSite{125.50f, -0.32f, 23.20f,  0.25f, 1.05f}}) {
        spawn(ivPots, {ps.x, probeGroundY(ps.x, ps.z, ps.yFb), ps.z}, ps.yaw, glm::vec3(ps.sc));
    }
    // Authentic Isla Vista redwood 3-board surfboard racks cleanly grounded & clear of 2nd-floor veranda overhangs!
    for (const PropSite& sr : {
            PropSite{ 99.55f, -0.31f, 18.85f, -kPi * 0.48f, 0.86f},
            PropSite{118.20f, -0.32f, 22.80f, -kPi * 0.50f, 0.92f},
            PropSite{ 74.20f, -0.33f, 11.40f,  kPi * 0.46f, 0.92f}}) {
        spawn(ivSurfRack, {sr.x, probeGroundY(sr.x, sr.z, sr.yFb), sr.z}, sr.yaw, glm::vec3(sr.sc));
    }
    // (Removed freestanding driveway gates that had no adjoining fence structure!)

    // E. Neighboring Flat Apartment Roof Mechanical Craft (exact surveyed eave elevations from roof_envelopes.inc!)
    //    Dresses 6583, 6573, 6571, 6567, 6565 & ocean-side flat roofs visible in aerial & balcony sightlines!
    struct FlatRoofSite { float x0, x1, z0, z1, y; bool solar; };
    const FlatRoofSite flatRoofs[] = {
        { 60.5f,  73.8f, -52.5f, -27.0f, 6.059f, false}, // 6583
        { 76.0f,  88.0f, -52.8f, -26.4f, 6.044f, true }, // 6573
        { 90.2f, 103.2f, -52.7f, -26.6f, 6.010f, true }, // 6571
        {106.0f, 118.5f, -52.1f, -26.6f, 6.305f, false}, // 6567
        {122.5f, 149.0f, -52.5f, -39.0f, 9.279f, true }, // 6565
        {144.5f, 162.5f,  58.0f,  84.5f, 6.919f, true }, // D6561
        {106.2f, 110.0f,  48.0f,  73.0f, 6.275f, false}, // D6571
        {113.8f, 117.5f,  50.0f,  74.5f, 6.285f, false}, // D6569
        {152.2f, 164.5f,  15.5f,  29.0f, 8.194f, true }, // 6558
        {167.0f, 179.0f,  17.5f,  31.0f, 7.562f, false}, // 6554
    };
    for (const auto& fr : flatRoofs) {
        const float cx = 0.5f * (fr.x0 + fr.x1);
        const float cz = 0.5f * (fr.z0 + fr.z1);
        const float spanX = fr.x1 - fr.x0;
        const float spanZ = fr.z1 - fr.z0;
        // Packaged HVAC condenser units + plumbing vent boots + turbines seated cleanly clear of chimneys, skylights & procedural HVACs!
        spawn(ivRoofHvac, {cx + spanX * 0.22f, fr.y, cz - spanZ * 0.22f}, 0.0f, glm::vec3(1.0f));
        if (spanZ > 16.0f) {
            spawn(ivRoofHvac, {cx - spanX * 0.22f, fr.y, cz + spanZ * 0.22f}, kPi * 0.5f, glm::vec3(0.95f));
        }
        spawn(hwTurbine,  {cx + spanX * 0.28f, fr.y, cz - spanZ * 0.34f}, 0.35f, glm::vec3(1.05f));
        spawn(hwPipeBoot, {cx - spanX * 0.30f, fr.y, cz + spanZ * 0.32f}, 0.0f,  glm::vec3(1.05f));
        if (fr.solar && spanX >= 10.0f) {
            spawn(ivRoofSolar, {cx, fr.y, cz - 2.2f}, 0.0f, glm::vec3(1.05f));
            if (spanZ > 22.0f) {
                spawn(ivRoofSolar, {cx, fr.y, cz - 7.5f}, 0.0f, glm::vec3(1.05f));
            }
        }
    }
    // UCSB Davidson Library podium (roof slab top Y=8.052m!) & UCen rooftop HVAC mechanical clusters (MicroFar 260m!)
    spawn(ivRoofHvac, {798.0f, 8.055f, 10.0f}, 0.0f, glm::vec3(1.65f));
    spawn(ivRoofHvac, {816.0f, 8.055f, 12.0f}, kPi * 0.5f, glm::vec3(1.55f));
    spawn(ivRoofSolar,{807.0f, 8.055f, 14.5f}, 0.0f, glm::vec3(1.50f));
    spawn(ivRoofHvac, {665.0f, 12.60f, -8.0f}, 0.0f, glm::vec3(1.55f));
    spawn(ivRoofHvac, {682.0f, 12.60f, -8.0f}, 0.0f, glm::vec3(1.55f));

    // =========================================================================
    // 2. DENSE DEL PLAYA SIDEWALK-CRACK WEEDS, DANDELIONS & CURB EUCALYPTUS LEAF LITTER
    // =========================================================================
    for (float x = 26.0f; x <= 212.0f; x += 1.85f) {
        const float cx = del_playa::center(x);
        const float offsets[4] = {-4.44f, -6.22f, 4.44f, 6.22f};
        for (int oi = 0; oi < 4; ++oi) {
            const float r = hash01(++seed);
            if (r < 0.62f) {
                const float jx = x + (hash01(++seed) - 0.5f) * 1.2f;
                const float jz = cx + offsets[oi] + (hash01(++seed) - 0.5f) * 0.14f;
                const float gy = probeGroundY(jx, jz, -0.36f) - 0.004f;
                const float yaw = -roadAngleRad + (hash01(++seed) - 0.5f) * 0.65f + ((oi & 1) ? kPi : 0.0f);
                const float sc = 0.85f + 0.55f * hash01(++seed);
                const bool isDandelion = hash01(++seed) < 0.50f;
                spawn(isDandelion ? flDandelion : flCrackWeed, {jx, gy, jz}, yaw, glm::vec3(sc));
            }
            // Dried curled eucalyptus leaf litter & twigs collected naturally in curb gutter pan!
            if ((oi == 0 || oi == 2) && hash01(++seed) < 0.34f) {
                const float lx = x + (hash01(++seed) - 0.5f) * 1.4f;
                const float lz = cx + (oi == 0 ? -4.16f : 4.16f) + (hash01(++seed) - 0.5f) * 0.18f;
                const float ly = probeGroundY(lx, lz, -0.46f) + 0.003f;
                spawn(sbLeafLitter, {lx, ly, lz}, -roadAngleRad + (hash01(++seed) - 0.5f) * 0.8f,
                      glm::vec3(0.75f + 0.40f * hash01(++seed)));
            }
        }
    }

    // =========================================================================
    // 3. 6570 COASTAL GARDENS & DEL PLAYA YARDS (BIRD-OF-PARADISE, AGAVES, LAVENDER, POPPIES, BLOOMS)
    // =========================================================================
    // 6570 West side yard (under grounded SCE meter & brass hose bibb!): dense layered coastal garden craft!
    for (float wz = 3.8f; wz <= 14.5f; wz += 1.05f) {
        const float wx = 77.26f - (hash01(++seed) * 0.42f);
        const float gy = probeGroundY(wx, wz, -0.335f) - 0.004f;
        const float yaw = hash01(++seed) * 6.283f;
        const float rf = hash01(++seed);
        if (rf < 0.28f) {
            spawn(sbLavender, {wx - 0.10f, gy, wz}, yaw, glm::vec3(0.88f + 0.25f * hash01(++seed)));
        } else if (rf < 0.58f) {
            spawn(flGarden, {wx, gy, wz}, yaw, glm::vec3(0.98f + 0.32f * hash01(++seed)));
        } else {
            spawn(flPoppy, {wx, gy, wz}, yaw, glm::vec3(1.05f + 0.35f * hash01(++seed)));
        }
        if (hash01(++seed) < 0.45f) {
            const float dy = probeGroundY(77.62f, wz + 0.42f, -0.335f) - 0.004f;
            spawn(flDandelion, {77.62f, dy, wz + 0.42f}, yaw, glm::vec3(0.95f));
        }
    }
    // Signature Santa Barbara Bird-of-Paradise & Agave clumps anchoring 6570's corners & yard beds!
    auto spawnGrounded = [&](const AssetTemplate& tpl, float x, float yFb, float z, float yaw, float sc) {
        spawn(tpl, {x, probeGroundY(x, z, yFb) - 0.004f, z}, yaw, glm::vec3(sc));
    };
    spawnGrounded(sbBird,     77.15f, -0.34f, 13.90f,  0.45f, 1.02f);
    spawnGrounded(sbBird,     86.80f, -0.32f, 17.60f, -0.35f, 1.08f);
    spawnGrounded(sbBird,     91.90f, -0.32f, 18.20f,  1.10f, 1.05f);
    spawnGrounded(sbBird,    100.80f, -0.33f, 17.40f,  2.20f, 0.98f);
    spawnGrounded(sbAgave,    78.30f, -0.33f, 20.40f,  0.70f, 0.92f);
    spawnGrounded(sbAgave,    99.80f, -0.32f, 22.10f,  1.80f, 0.95f);
    spawnGrounded(sbLavender, 81.40f, -0.32f, 17.40f,  0.20f, 1.05f);
    spawnGrounded(sbLavender, 94.60f, -0.32f, 18.40f,  1.50f, 1.05f);
    spawnGrounded(sbLavender, 97.80f, -0.32f, 19.10f,  2.40f, 0.95f);

    // Lush vibrant coastal blooms tucked strictly inside 6570's front border wall & yard
    for (float x = 78.2f; x <= 100.4f; x += 1.40f) {
        if (std::abs(x - 89.2f) < 1.45f) continue;
        const float jx = x + (hash01(++seed) - 0.5f) * 0.45f;
        const float jz = 16.4f + hash01(++seed) * 2.4f;
        const float gy = probeGroundY(jx, jz, -0.31f) - 0.008f;
        const float yaw = hash01(++seed) * 6.28318f;
        const float sc = 0.90f + 0.45f * hash01(++seed);
        const float r = hash01(++seed);
        spawn(r < 0.45f ? flGarden : (r < 0.78f ? flPoppy : sbLavender), {jx, gy, jz}, yaw, glm::vec3(sc));
    }
    for (float x = 78.0f; x <= 101.0f; x += 1.65f) {
        if (std::abs(x - 89.2f) < 1.6f) continue;
        const float jz = 21.05f + (x - 89.0f) * 0.13f + (hash01(++seed) - 0.5f) * 0.40f;
        const float gy = probeGroundY(x, jz, -0.32f) - 0.008f;
        spawn((hash01(++seed) < 0.5f) ? flPoppy : flIceplant, {x, gy, jz}, hash01(++seed) * 6.283f,
              glm::vec3(0.95f + 0.35f * hash01(++seed)));
    }
    // Neighboring Del Playa oceanfront & north yards: skip paved driveways/walks via hardscape probe!
    for (float x = 34.0f; x <= 204.0f; x += 3.6f) {
        const float cx = del_playa::center(x);
        for (float side : {-7.3f, 7.3f}) {
            if (x > 76.f && x < 103.f && side < 0.f) continue;
            const float jx = x + (hash01(++seed) - 0.5f) * 1.0f;
            const float jz = cx + side + (hash01(++seed) - 0.5f) * 0.9f;
            bool isHard = false;
            const float gy = probeGroundY(jx, jz, -0.33f, -1.2f, 1.4f, &isHard) - 0.010f;
            if (isHard) continue;
            const float yaw = hash01(++seed) * 6.283f;
            const float gxz = 0.90f + 0.28f * hash01(++seed);
            const float gySc = 0.88f + 0.26f * hash01(++seed);
            spawn((hash01(++seed) < 0.55f) ? flGrassA : flGrassB, {jx, gy, jz}, yaw, glm::vec3(gxz, gySc, gxz));
            const float r = hash01(++seed);
            bool isHard2 = false;
            const float gy2 = probeGroundY(jx + 0.4f, jz + 0.3f, gy + 0.010f, -1.2f, 1.4f, &isHard2) - 0.006f;
            if (isHard2) continue;
            if (r < 0.16f)      spawn(sbBird,     {jx + 0.4f, gy2, jz + 0.3f}, yaw, glm::vec3(0.92f + 0.25f * hash01(++seed)));
            else if (r < 0.32f) spawn(sbAgave,    {jx + 0.4f, gy2, jz + 0.3f}, yaw, glm::vec3(0.88f + 0.25f * hash01(++seed)));
            else if (r < 0.48f) spawn(sbLavender, {jx + 0.4f, gy2, jz + 0.3f}, yaw, glm::vec3(0.92f + 0.30f * hash01(++seed)));
            else if (r < 0.68f) spawn(flPoppy,    {jx + 0.4f, gy2, jz + 0.3f}, yaw, glm::vec3(1.02f + 0.35f * hash01(++seed)));
            else if (r < 0.82f) spawn(flGarden,   {jx + 0.4f, gy2, jz + 0.3f}, yaw, glm::vec3(1.00f + 0.30f * hash01(++seed)));
        }
    }

    // =========================================================================
    // 4. SEA LOOKOUT PARK & CAMINO PESCADERO BEACH WRACK LINE / SHOWER CRAFT
    // =========================================================================
    auto onLookoutPath = [](float x, float z) -> bool {
        if (z >= 63.5f && z <= 82.0f && x >= 15.8f && x <= 20.6f) return true;
        if (z < 23.0f || z > 65.0f) return false;
        const float t = std::clamp((z - 24.0f) / 42.0f, 0.0f, 1.0f);
        const float s1 = std::sin(t * 2.0f * kPi), s2 = std::sin(t * kPi);
        const float pathX = 18.0f + 2.62f * s1 * s2 * s2;
        const float half  = 1.19f + 0.08f * std::sin(13.0f * t) + 0.23f * std::pow(t, 9.0f);
        return std::abs(x - pathX) < (half + 0.56f);
    };
    const float kCoastGrade = -0.35f;
    const float kLookoutGrade = -0.337f;
    // Lush Sea Lookout Park & west bluff meadow (terrain-probed Y + natural non-pancake grass clumps!)
    for (float x = 2.4f; x <= 30.0f; x += 2.05f) {
        const float zMin = (x < 12.0f) ? 45.0f : 25.0f;
        for (float z = zMin; z <= 72.4f; z += 2.05f) {
            const float jx = x + (hash01(++seed) - 0.5f) * 0.95f;
            const float jz = z + (hash01(++seed) - 0.5f) * 0.95f;
            const float fbY = (jx >= 12.0f && jx <= 30.0f) ? kLookoutGrade : kCoastGrade;
            const float gY = probeGroundY(jx, jz, fbY, -1.2f, 1.4f);
            if (gY < -0.65f) continue; // skip cliff face drop-offs!
            if (onLookoutPath(jx, jz)) {
                if (hash01(++seed) < 0.26f) {
                    const float t = std::clamp((jz - 24.0f) / 42.0f, 0.0f, 1.0f);
                    const float s1 = std::sin(t * 2.0f * kPi), s2 = std::sin(t * kPi);
                    const float pathX = 18.0f + 2.62f * s1 * s2 * s2;
                    const float half  = 1.19f + 0.08f * std::sin(13.0f * t) + 0.23f * std::pow(t, 9.0f);
                    const float edgeX = pathX + ((jx >= pathX) ? (half + 0.16f) : -(half + 0.16f));
                    const float edgeY = probeGroundY(edgeX, jz, gY, -1.2f, 1.4f);
                    const float r = hash01(++seed);
                    if (r < 0.45f) spawn(sbLeafLitter, {edgeX, edgeY + 0.008f, jz}, hash01(++seed) * 6.283f, glm::vec3(0.85f));
                    else           spawn(r < 0.75f ? flDandelion : flCrackWeed, {edgeX, edgeY - 0.002f, jz}, hash01(++seed) * 6.283f, glm::vec3(1.08f));
                }
                continue;
            }
            const float yaw = hash01(++seed) * 6.28318f;
            const float sx = 0.92f + 0.28f * hash01(++seed);
            const float sy = 0.88f + 0.28f * hash01(++seed);
            spawn((hash01(++seed) < 0.58f) ? flGrassA : flGrassB, {jx, gY - 0.006f, jz}, yaw, glm::vec3(sx, sy, sx));
            const float rf = hash01(++seed);
            if (rf < 0.20f)      spawn(flPoppy,    {jx, gY - 0.002f, jz}, yaw + 0.7f, glm::vec3(1.22f + 0.45f * hash01(++seed)));
            else if (rf < 0.28f) spawn(flMustard,  {jx, gY - 0.002f, jz}, yaw + 1.4f, glm::vec3(0.92f + 0.42f * hash01(++seed)));
            else if (rf < 0.34f && (jz > 60.0f || jx > 25.0f || jx < 14.5f))
                                 spawn(sbLavender, {jx, gY - 0.004f, jz}, yaw + 2.1f, glm::vec3(1.05f + 0.35f * hash01(++seed)));
            else if (rf < 0.39f && jz > 64.0f)
                                 spawn(flGarden,   {jx, gY - 0.002f, jz}, yaw + 1.1f, glm::vec3(1.10f + 0.35f * hash01(++seed)));
        }
    }
    // Giant Coastal Agaves, Bird-of-Paradise & SB County twin redwood trash/recycling station at Sea Lookout!
    for (glm::vec2 ap : {glm::vec2{13.4f, 68.5f}, glm::vec2{15.1f, 70.8f}, glm::vec2{22.6f, 70.4f},
                         glm::vec2{26.8f, 69.2f}, glm::vec2{28.2f, 52.0f}, glm::vec2{13.6f, 44.0f},
                         glm::vec2{ 9.2f, 68.0f}, glm::vec2{ 5.4f, 69.5f}}) {
        const float fbY = (ap.x >= 12.0f && ap.x <= 30.0f) ? kLookoutGrade : kCoastGrade;
        const float gY = probeGroundY(ap.x, ap.y, fbY, -1.2f, 1.4f);
        spawn(sbAgave, {ap.x, gY - 0.005f, ap.y}, ap.x * 1.7f, glm::vec3(1.12f + 0.28f * hash01(++seed)));
    }
    spawn(sbBird,     {27.6f, probeGroundY(27.6f, 62.5f, kLookoutGrade), 62.5f}, 0.6f, glm::vec3(1.15f));
    spawn(sbBird,     {13.2f, probeGroundY(13.2f, 57.5f, kLookoutGrade), 57.5f}, 2.2f, glm::vec3(1.10f));
    spawn(ivParkBins, {21.8f, probeGroundY(21.8f, 34.0f, kLookoutGrade) + 0.003f, 34.0f}, -kPi * 0.5f, glm::vec3(1.02f));
    spawn(ivParkBins, {22.4f, probeGroundY(22.4f, 63.2f, kLookoutGrade) + 0.003f, 63.2f},  kPi * 0.15f, glm::vec3(1.02f));
    // Thick cascading magenta & yellow blooming coastal iceplant spilling over the Sea Lookout & West bluff lip (strictly on bluff soil!)
    for (float x = 1.2f; x <= 29.8f; x += 0.92f) {
        if (x > 16.0f && x < 21.8f) continue;
        const float jz = 72.3f + (hash01(++seed) - 0.5f) * 1.0f;
        const float fbY = (x >= 12.0f && x <= 30.0f) ? kLookoutGrade : kCoastGrade;
        const float gY = probeGroundY(x, jz, fbY, -1.5f, 1.4f);
        if (gY < -0.50f) continue;
        spawn(flIceplant, {x, gY - 0.015f, jz}, hash01(++seed) * 6.283f, glm::vec3(1.35f + 0.42f * hash01(++seed)), 0.20f);
    }

    // Beach wrack line along Camino Pescadero & Del Playa beach: probe sand surface (IVC/dg) so nothing buries in cliff toe!
    for (float bx = -12.0f; bx <= 62.0f; bx += 5.4f) {
        if (bx > 15.5f && bx < 26.8f) continue; // keep Camino stair exit boardwalk 100% clear!
        const float jx = bx + (hash01(++seed) - 0.5f) * 2.0f;
        const float jz = 83.2f + (hash01(++seed) - 0.5f) * 3.4f + 0.12f * std::max(0.0f, jx);
        const float gy = probeGroundY(jx, jz, -9.93f, -11.5f, -7.0f);
        if (gy > -9.20f) continue; // skip cliff talus/toe!
        const float yaw = (hash01(++seed) - 0.5f) * 1.3f;
        const float sc = 0.88f + 0.48f * hash01(++seed);
        spawn(sbKelpDrift, {jx, gy, jz}, yaw, glm::vec3(sc));
    }
    // Weathered coastal cedar/brass outdoor beach rinse showers seated FLUSH in beach sand cleanly clear of stair landings!
    spawn(ivBeachShow, { 26.15f, probeGroundY( 26.15f,  86.85f, -10.02f, -11.5f, -8.5f),  86.85f},  kPi * 0.15f, glm::vec3(1.02f));
    spawn(ivBeachShow, {229.00f, probeGroundY(229.00f, 114.50f, -10.25f, -11.5f, -8.5f), 114.50f}, -kPi * 0.20f, glm::vec3(1.02f));

    // =========================================================================
    // 5. UCSB STORKE PLAZA PLANTERS, UCEN PATIO UMBRELLAS & LAGOON CATTAILS / WETLAND CRAFT
    // =========================================================================
    // Directly populate Astra's 7 brand-new Storke Plaza stepped upper planters (lower soil Y=+0.03, upper soil Y=+0.41)
    // with iconic UCSB Agaves, Bird-of-Paradise, Coastal Lavender & poppies (leaving center palm stem clear!)
    struct SteppedBed { float cx, cz, halfW; };
    const SteppedBed upperBeds[] = {
        {701.5f, -18.0f, 3.4f}, {701.5f,  1.0f, 3.4f}, {701.5f, 20.0f, 3.4f},
        {724.0f, -29.0f, 3.4f}, {758.0f, -29.0f, 3.4f},
        {776.7f,  -9.0f, 2.4f}, {776.7f, 17.0f, 2.4f},
    };
    for (const auto& ub : upperBeds) {
        spawn(sbAgave,    {ub.cx - ub.halfW * 0.75f, 0.03f, ub.cz + 1.85f}, ub.cx * 0.7f, glm::vec3(1.12f));
        spawn(sbAgave,    {ub.cx + ub.halfW * 0.75f, 0.03f, ub.cz - 1.85f}, ub.cz * 0.9f, glm::vec3(1.10f));
        spawn(sbBird,     {ub.cx - ub.halfW * 0.58f, 0.41f, ub.cz - 0.55f}, ub.cx * 1.1f, glm::vec3(1.06f));
        spawn(sbBird,     {ub.cx + ub.halfW * 0.58f, 0.41f, ub.cz + 0.55f}, ub.cz * 1.3f, glm::vec3(1.04f));
        spawn(sbLavender, {ub.cx - ub.halfW * 0.65f, 0.03f, ub.cz - 1.85f}, ub.cx * 0.4f, glm::vec3(1.05f));
        spawn(sbLavender, {ub.cx + ub.halfW * 0.65f, 0.03f, ub.cz + 1.85f}, ub.cz * 0.6f, glm::vec3(1.05f));
        spawn(flPoppy,    {ub.cx,                    0.03f, ub.cz + 1.85f}, ub.cx * 2.1f, glm::vec3(1.22f));
        spawn(flGarden,   {ub.cx,                    0.03f, ub.cz - 1.85f}, ub.cz * 2.3f, glm::vec3(1.15f));
    }
    // Directly pack Astra's two sunken Storke Plaza curved planters (u=734, 752, z=1, soil Y=-2.07m)
    // with iconic UCSB giant Agaves, Bird-of-Paradise, Coastal Lavender, Poppies & feathered grasses!
    for (float pu : {734.0f, 752.0f}) {
        spawn(sbAgave, {pu - 4.4f, -2.07f,  0.4f}, 0.4f, glm::vec3(1.18f));
        spawn(sbAgave, {pu + 4.4f, -2.07f,  1.6f}, 2.1f, glm::vec3(1.15f));
        spawn(sbAgave, {pu - 1.8f, -2.07f,  2.1f}, 1.3f, glm::vec3(1.02f));
        spawn(sbAgave, {pu + 2.1f, -2.07f, -0.2f}, 3.6f, glm::vec3(1.05f));
        spawn(sbBird,  {pu - 2.9f, -2.07f,  0.8f}, 0.9f, glm::vec3(1.08f));
        spawn(sbBird,  {pu + 3.0f, -2.07f,  1.1f}, 2.7f, glm::vec3(1.10f));
        for (float dx = -4.8f; dx <= 4.8f; dx += 1.45f) {
            for (float dz : {-1.15f, 0.0f, 1.15f}) {
                if (std::abs(dx) < 1.0f && std::abs(dz) < 0.6f) continue;
                const float px = pu + dx + (hash01(++seed) - 0.5f) * 0.40f;
                const float pz = 1.0f + dz + (hash01(++seed) - 0.5f) * 0.35f;
                const float yaw = hash01(++seed) * 6.283f;
                spawn((hash01(++seed) < 0.55f) ? flGrassA : flGrassB, {px, -2.08f, pz}, yaw,
                      glm::vec3(1.15f + 0.35f * hash01(++seed), 0.95f + 0.30f * hash01(++seed), 1.15f + 0.35f * hash01(++seed)));
                const float rf = hash01(++seed);
                if (rf < 0.30f)      spawn(sbLavender, {px, -2.07f, pz}, yaw, glm::vec3(1.02f));
                else if (rf < 0.55f) spawn(flGarden,   {px, -2.07f, pz}, yaw, glm::vec3(1.10f));
                else if (rf < 0.72f) spawn(flPoppy,    {px, -2.07f, pz}, yaw, glm::vec3(1.12f));
            }
        }
    }
    // UCSB UCen lakeside patio & Storke Plaza upper terraces: outdoor cafe tables + cream/navy market umbrellas & bins!
    for (float ux : {658.0f, 665.5f, 678.5f, 686.0f, 693.0f}) {
        spawn(ivCafeTable, {ux, probeGroundY(ux, 26.8f, kCoastGrade + 0.01f), 26.8f}, ux * 0.4f, glm::vec3(1.05f));
    }
    for (float ux : {706.0f, 711.5f, 766.0f, 772.0f}) {
        spawn(ivCafeTable, {ux, -0.324f, 14.0f}, ux * 0.7f, glm::vec3(1.02f));
    }
    spawn(ivParkBins, {724.5f, -0.324f, 27.0f},  0.0f, glm::vec3(1.05f));
    spawn(ivParkBins, {761.5f, -0.324f, 24.0f},  kPi,  glm::vec3(1.05f));
    spawn(ivParkBins, {622.0f, probeGroundY(622.0f, 114.0f, kCoastGrade + 0.01f), 114.0f}, 0.2f, glm::vec3(1.05f));

    // UCSB Campus Lagoon Shoreline: 150 wetland cattail & tule reed clusters matching exact bake_coast.py cove silhouette!
    for (int i = 0; i < 150; ++i) {
        const float a = float(i) * (2.0f * kPi / 150.0f);
        const float inlet = std::pow(0.5f + 0.5f * std::cos(7.f * a + 0.6f * std::sin(11.f * a)), 3.f)
                          + 0.48f * std::pow(0.5f + 0.5f * std::sin(13.f * a), 4.f);
        const float rx = 152.5f - 16.0f * inlet;
        const float rz = 35.8f  - 8.0f  * inlet;
        // Inner waterline ring (cattails & tule reeds rising from water Y=-2.20m, clear of boardwalk & overlook deck X=615..630!)
        const float wx = 722.0f + rx * std::cos(a);
        const float wz = 164.0f + rz * std::sin(a);
        if (!(wx > 614.0f && wx < 631.0f && wz > 148.0f && wz < 166.0f) && std::abs(wx - 618.5f) > 3.8f) {
            const float cyaw = hash01(++seed) * 6.283f;
            const float csc = 1.05f + 0.55f * hash01(++seed);
            spawn(sbCattails, {wx, -2.20f, wz}, cyaw, glm::vec3(csc, 0.95f + 0.45f * hash01(++seed), csc));
        }
        // Upper bank ring (feathered coastal grasses, agaves, poppies, mustard & blooming iceplant!)
        const float bx = 722.0f + (rx + 10.5f) * std::cos(a);
        const float bz = 164.0f + (rz + 6.5f)  * std::sin(a);
        if (std::abs(bx - 618.5f) < 5.5f) continue;
        const float by = probeGroundY(bx, bz, kCoastGrade, -2.0f, 1.4f);
        const float yaw = hash01(++seed) * 6.283f;
        const float gxz = 0.95f + 0.30f * hash01(++seed);
        const float gsy = 0.92f + 0.28f * hash01(++seed);
        spawn((hash01(++seed) < 0.55f) ? flGrassB : flGrassA, {bx, by - 0.012f, bz}, yaw, glm::vec3(gxz, gsy, gxz));
        const float rf = hash01(++seed);
        if (rf < 0.16f)      spawn(sbAgave,    {bx + 0.8f * std::cos(a), by, bz + 0.8f * std::sin(a)}, yaw, glm::vec3(1.15f));
        else if (rf < 0.30f) spawn(flPoppy,    {bx + 0.5f * std::cos(a), by, bz + 0.5f * std::sin(a)}, yaw, glm::vec3(1.25f));
        else if (rf < 0.44f) spawn(flMustard,  {bx + 0.5f * std::cos(a), by, bz + 0.5f * std::sin(a)}, yaw, glm::vec3(1.15f));
        else if (rf < 0.58f) spawn(flIceplant, {bx + 0.5f * std::cos(a), by, bz + 0.5f * std::sin(a)}, yaw, glm::vec3(1.30f));
    }

    // Flush spatially cell-batched micro ground flora into centroid-centered static cells (zero near-edge pop-in, compact TLAS!)
    {
        auto& reg = scene.registry();
        std::size_t cellCount = 0;
        for (const auto& [ck, items] : cellBatches) {
            if (items.empty()) continue;
            glm::vec3 centroid(0.f);
            for (const auto& it : items) centroid += glm::vec3(it.worldM[3]);
            centroid /= float(items.size());

            MeshData cellMesh{};
            cellMesh.name = "MicroMid/FloraCell_" + std::to_string(ck.matId) + "_" + std::to_string(ck.cx) + "_" + std::to_string(ck.cz);
            cellMesh.dynamic = false;
            for (const auto& it : items) {
                if (it.meshId >= scene.meshes().size()) continue;
                const auto& src = scene.meshes()[it.meshId];
                if (src.vertices.empty() || src.indices.empty()) continue;
                const u32 baseV = static_cast<u32>(cellMesh.vertices.size());
                const glm::mat3 m3(it.worldM);
                const float det = glm::determinant(m3);
                const glm::mat3 nMat = (std::abs(det) > 1e-8f) ? glm::transpose(glm::inverse(m3)) : glm::mat3(1.f);
                cellMesh.vertices.reserve(cellMesh.vertices.size() + src.vertices.size());
                for (auto v : src.vertices) {
                    v.position = glm::vec3(it.worldM * glm::vec4(v.position, 1.0f)) - centroid;
                    const glm::vec3 nn = nMat * v.normal;
                    v.normal = glm::dot(nn, nn) > 1e-12f ? glm::normalize(nn) : glm::vec3(0.f, 1.f, 0.f);
                    const glm::vec3 tt = m3 * glm::vec3(v.tangent);
                    v.tangent = glm::vec4(glm::dot(tt, tt) > 1e-12f ? glm::normalize(tt) : glm::vec3(1.f, 0.f, 0.f), v.tangent.w);
                    cellMesh.vertices.push_back(v);
                }
                cellMesh.indices.reserve(cellMesh.indices.size() + src.indices.size());
                for (u32 idx : src.indices) cellMesh.indices.push_back(baseV + idx);
            }
            if (cellMesh.indices.empty()) continue;
            computeBounds(cellMesh);
            const u32 cid = scene.addMesh(std::move(cellMesh));
            Transform tf{};
            tf.position = centroid;
            Entity e = reg.create();
            reg.emplace<Transform>(e, tf);
            reg.emplace<PrevTransform>(e, PrevTransform{tf.matrix()});
            reg.emplace<MeshRenderer>(e, MeshRenderer{cid, ck.matId, true, items[0].castShadows, true, items[0].secondaryVisible});
            ++totalEntities;
            ++cellCount;
        }
        AETHER_INFO("MicroCraft", "Spatially merged small ground flora into %zu 16m TLAS cells", cellCount);
    }

    AETHER_INFO("MicroCraft", "Installed %zu distance-banded micro-craft v1+v2 instances (%zu merged entities) across Del Playa, Sea Lookout, Beach & UCSB",
                totalInstances, totalEntities);
}

} // namespace aether::isla_vista
