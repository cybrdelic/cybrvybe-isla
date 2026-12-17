#pragma once
// Hardware-instanced micro-craft kits (nuts & bolts CAD hardware + 3D individual flowers,
// sidewalk-crack weeds & feathered organic coastal grass clumps).
// Every kit loads ONCE (1 shared BLAS per submesh) and uses distance-banded TLAS masks:
//   "Micro/"    -> 36 m screen-space visibility radius (bolts, fasteners, crack weeds, flowers)
//   "MicroMid/" -> 82 m screen-space visibility radius (feathered organic grass clumps, iceplant drapes)

namespace aether::isla_vista {

inline void installMicroCraftKits(Scene& scene, const std::filesystem::path& propsRoot) {
    namespace fs = std::filesystem;
    const fs::path kitDir = propsRoot / "micro_craft";
    if (!fs::is_directory(kitDir)) return;

    struct AssetTemplate {
        std::vector<MeshRenderer> parts;
        std::vector<glm::mat4> localMats;
        bool valid() const { return !parts.empty(); }
    };

    auto setDetailTag = [](MaterialGPU& gpu, u32 tag) {
        gpu.gltfAuthored = (gpu.gltfAuthored & 0xFFFF00FFu) | ((tag & 0xFFu) << 8u);
    };

    auto loadKit = [&](const char* fileName, bool midRange) -> AssetTemplate {
        AssetTemplate tpl{};
        const fs::path path = kitDir / fileName;
        if (!fs::is_regular_file(path)) return tpl;

        auto& reg = scene.registry();
        const std::size_t prevMeshes = scene.meshes().size();
        const std::size_t prevMats   = scene.materials().size();
        const std::size_t prevEnts   = reg.view<MeshRenderer>().size();

        GltfImportOptions opt{};
        opt.authoredMaterialsOnly = true;
        opt.autoPlayAnimations = false;
        if (!loadGltfScene(path.string(), scene, glm::vec3(0.0f), 1.0f, opt)) return tpl;

        const std::string prefix = midRange ? "MicroMid/" : "Micro/";
        for (std::size_t mi = prevMeshes; mi < scene.meshes().size(); ++mi) {
            auto& mesh = scene.meshes()[mi];
            mesh.dynamic = false;
            if (!mesh.name.starts_with(prefix)) mesh.name = prefix + std::string(fileName) + "/" + mesh.name;
        }

        for (std::size_t mi = prevMats; mi < scene.materials().size(); ++mi) {
            auto& entry = scene.materials()[mi];
            const std::string_view n(entry.name);
            auto& g = entry.gpu;
            // Strictly opaque fast-path (staticAlpha=0(), blend=0())
            g.gltfAlphaMode = 1u;
            g.gltfAlphaFactor = 1.0f;
            g.baseColor.a = 1.0f;
            g.transmission = 0.0f;
            g.proceduralType = 0u;
            g.subsurfaceColor.a = 0.0f;

            if (n.starts_with("Flora_Petal") || n.starts_with("Flora_Bloom")) {
                g.flags = 0.38f; // luminous sunlit petal backscatter via bsdf.glsl islaLeaf()
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.42f, 0.64f);
                setDetailTag(g, 7u);
            } else if (n.starts_with("Flora_Leaf") || n.starts_with("Flora_Stem") || n.starts_with("Flora_Grass")) {
                g.flags = 0.30f; // organic thin-leaf & grass translucency
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.44f, 0.72f);
                setDetailTag(g, n.find("Grass") != std::string_view::npos ? 12u : 7u);
            } else if (n == "HW_GalvSteel" || n == "HW_CastIron" || n == "HW_Brass" || n == "HW_Stainless") {
                g.metallic = (n == "HW_CastIron") ? 0.76f : 0.86f;
                // Keep >= 0.36 roughness to avoid extra spec RT rays on tiny bolts while preserving crisp coastal glint
                g.roughness = std::clamp(g.roughness, 0.36f, 0.56f);
                g.normalStrength = std::max(g.normalStrength, 1.45f);
                setDetailTag(g, 15u);
            } else if (n == "HW_Concrete") {
                g.metallic = 0.0f;
                g.roughness = std::clamp(g.roughness, 0.76f, 0.94f);
                g.normalStrength = std::max(g.normalStrength, 1.70f);
                setDetailTag(g, 1u);
            } else if (n == "HW_GlassMeter") {
                g.metallic = 0.05f;
                g.roughness = 0.06f;
                g.ior = 1.52f;
                setDetailTag(g, 11u);
            } else {
                g.roughness = std::clamp(g.roughness, 0.44f, 0.92f);
            }
        }

        // Capture source entities as reusable template and hide the origin-placed prototypes
        const auto& view = reg.view<MeshRenderer>();
        for (std::size_t ei = prevEnts; ei < view.size(); ++ei) {
            Entity e = view[ei];
            auto& mr = reg.get<MeshRenderer>(e);
            const glm::mat4 lm = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
            MeshRenderer instMr = mr;
            instMr.visible = instMr.primaryVisible = instMr.secondaryVisible = instMr.castShadows = true;
            tpl.parts.push_back(instMr);
            tpl.localMats.push_back(lm);
            // Hide prototype at world origin so only real placements render
            mr.visible = mr.primaryVisible = mr.secondaryVisible = mr.castShadows = false;
        }
        return tpl;
    };

    // Build compact candidate list of ground/sidewalk/park meshes ONCE (< 25 meshes -> ultra-fast ground snap!)
    struct GroundCandidate {
        u32 meshId;
        glm::mat4 worldM;
        glm::vec3 lo, hi;
    };
    std::vector<GroundCandidate> groundMeshes;
    {
        const auto& reg = scene.registry();
        const auto& meshes = scene.meshes();
        for (auto e : reg.view<MeshRenderer>()) {
            const auto& mr = reg.get<MeshRenderer>(e);
            if (!mr.visible || mr.meshId >= meshes.size()) continue;
            const auto& m = meshes[mr.meshId];
            if (m.dynamic || m.indices.size() < 3u || m.indices.size() > 600000u) continue;
            const std::string_view nm(m.name);
            const bool isWalkable =
                nm.starts_with("G | Tooled") || nm.starts_with("G | Rolled") || nm.starts_with("G | Paving") ||
                nm.starts_with("T | Verge") || nm.starts_with("IVC/sward") || nm.starts_with("IVC/surf") ||
                nm.starts_with("IVC/dg") || nm.starts_with("IVC/stone") || nm.starts_with("IVC/brick") ||
                nm.starts_with("IVC/mulch") || nm.find("Lawn") != std::string_view::npos ||
                nm.find("Courtyard") != std::string_view::npos || nm.find("Side courts") != std::string_view::npos;
            if (!isWalkable) continue;
            const glm::mat4 wm = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
            const glm::vec3 c0 = glm::vec3(wm * glm::vec4(m.aabbMin, 1.0f));
            const glm::vec3 c1 = glm::vec3(wm * glm::vec4(m.aabbMax, 1.0f));
            const glm::vec3 lo = glm::min(c0, c1), hi = glm::max(c0, c1);
            if (lo.y > 2.2f || hi.y < -11.5f) continue;
            groundMeshes.push_back({mr.meshId, wm, lo, hi});
        }
    }

    auto probeGroundY = [&](float wx, float wz, float fallbackY, float minY = -1.2f, float maxY = 1.4f) -> float {
        float bestY = -1e9f;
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
                    if (y >= minY && y <= maxY && y > bestY) bestY = y;
                }
            }
        }
        return (bestY > -100.f) ? bestY : fallbackY;
    };

    // Deterministic hash for organic jitter/yaw/scale
    auto hash01 = [](u32 s) -> float {
        s ^= s >> 16; s *= 0x7feb352du; s ^= s >> 15; s *= 0x846ca68bu; s ^= s >> 16;
        return float(s & 0x00FFFFFFu) / 16777216.0f;
    };

    std::size_t totalInstances = 0;
    auto spawn = [&](const AssetTemplate& tpl, glm::vec3 pos, float yawRad, glm::vec3 sc = glm::vec3(1.f), float pitchRad = 0.f) {
        if (!tpl.valid()) return;
        auto& reg = scene.registry();
        const glm::quat q = glm::angleAxis(yawRad, glm::vec3(0, 1, 0)) * glm::angleAxis(pitchRad, glm::vec3(1, 0, 0));
        const glm::mat4 rootM = glm::translate(glm::mat4(1.0f), pos) * glm::mat4_cast(q) * glm::scale(glm::mat4(1.0f), sc);
        for (std::size_t i = 0; i < tpl.parts.size(); ++i) {
            const glm::mat4 fm = rootM * tpl.localMats[i];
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
        }
        ++totalInstances;
    };

    // Load all 17 hardware & botanical micro-craft templates ONCE
    const AssetTemplate hwSimpson    = loadKit("hw_simpson_post_base.glb", false);
    const AssetTemplate hwBracket    = loadKit("hw_steel_bracket_bolted.glb", false);
    const AssetTemplate hwConduit    = loadKit("hw_wall_conduit_meter.glb", false);
    const AssetTemplate hwHoseBibb   = loadKit("hw_hose_bibb.glb", false);
    const AssetTemplate hwStormGrate = loadKit("hw_curb_storm_grate.glb", false);
    const AssetTemplate hwPipeBoot   = loadKit("hw_roof_pipe_boot.glb", false);
    const AssetTemplate hwTurbine    = loadKit("hw_roof_turbine_boot.glb", false);
    const AssetTemplate hwFlange     = loadKit("hw_handrail_flange.glb", false);
    const AssetTemplate hwFence      = loadKit("hw_fence_hardware.glb", false);

    const AssetTemplate flPoppy      = loadKit("flora_california_poppy.glb", false);
    const AssetTemplate flIceplant   = loadKit("flora_iceplant_bloom.glb", true);
    const AssetTemplate flMustard    = loadKit("flora_wild_mustard.glb", false);
    const AssetTemplate flDandelion  = loadKit("flora_crack_dandelion.glb", false);
    const AssetTemplate flCrackWeed  = loadKit("flora_crack_weeds_mixed.glb", false);
    const AssetTemplate flGarden     = loadKit("flora_coastal_garden_blooms.glb", false);
    const AssetTemplate flGrassA     = loadKit("flora_grass_clump_feathered.glb", true);
    const AssetTemplate flGrassB     = loadKit("flora_grass_clump_b.glb", true);

    const float roadAngleRad = std::atan2(0.18f, 1.0f);
    constexpr float kPi = 3.14159265f;

    // =========================================================================
    // 1. ARCHITECTURAL "NUTS & BOLTS" HARDWARE CRAFT
    // =========================================================================
    // A. Beach access stair structural hardware (Camino Pescadero, El Embarcadero, West Headland)
    //    Matches stair(name, x, start, z, toe) geometry in scripts/bake_coast.py!
    struct StairSite { float x, startZ, z, toeZ; };
    const StairSite stairs[] = {
        { 21.0f, 66.0f,  81.4f,  88.0f}, // Camino Pescadero
        {223.0f, 93.0f, 108.1f, 114.0f}, // El Embarcadero
        {-16.0f, 70.0f,  78.9f,  98.0f}, // West Headland
    };
    for (const auto& st : stairs) {
        const float left = st.x - 2.61f;
        // Upper approach handrail stainless steel bolted deck flanges
        for (float sx : {left - 1.80f, left + 1.00f}) {
            for (float sz = st.startZ + 0.4f; sz <= st.z - 1.2f; sz += 2.6f) {
                spawn(hwFlange, {sx, -0.355f, sz}, 0.0f, glm::vec3(1.1f));
            }
        }
        // Upper landing beam-to-post heavy galvanized bolted L-brackets
        for (float kz : {st.z - 0.86f, st.z + 0.82f}) {
            spawn(hwBracket, {left - 1.63f, -0.68f, kz}, 0.0f, glm::vec3(1.15f));
            spawn(hwBracket, {left - 0.18f, -0.68f, kz}, kPi, glm::vec3(1.15f));
        }
        // Lower beach/sand Simpson concrete pier post bases grounding every stair footing visibly into the sand!
        const float yBeach = -9.96f;
        for (float px : {left - 1.63f, left, left + 5.22f, left + 6.99f}) {
            for (float pz : {st.z - 0.86f, st.z + 0.89f, st.z + 2.86f, st.z + 4.89f}) {
                spawn(hwSimpson, {px, yBeach, pz}, 0.0f, glm::vec3(1.15f));
            }
        }
        // Lower landing stringer-to-post bolted brackets
        for (float kz : {st.z + 3.11f, st.z + 4.89f}) {
            spawn(hwBracket, {left + 5.22f, -6.78f, kz}, kPi * 0.5f, glm::vec3(1.1f));
        }
    }

    // B. Del Playa street-level storm-drain cast-iron curb grates (seated flush in gutter pan!)
    for (float x : {44.0f, 74.0f, 108.0f, 144.0f, 178.0f, 206.0f}) {
        for (float side : {-4.22f, 4.22f}) {
            const float gz = del_playa::center(x) + side;
            const float gy = probeGroundY(x, gz, -0.45f) - 0.052f;
            spawn(hwStormGrate, {x, gy, gz}, -roadAngleRad + (side > 0 ? kPi : 0.f));
        }
    }

    // C. 6570 & neighboring Del Playa building utilities (conduit/SCE meters, brass hose bibbs, porch post bases, fence hardware)
    //    6570 West wall X=77.82, East wall X=100.90, front Z=15.56
    spawn(hwConduit, {77.78f, 0.52f,  6.20f}, -kPi * 0.5f); // 6570 West exterior utility meter & conduit
    spawn(hwConduit, {100.94f, 0.52f, 4.80f},  kPi * 0.5f); // 6570 East exterior utility meter & conduit
    spawn(hwHoseBibb, {77.78f, 0.24f, 11.40f}, -kPi * 0.5f); // 6570 West spigot + coiled hose
    spawn(hwHoseBibb, {100.94f, 0.24f, 13.80f}, kPi * 0.5f); // 6570 East spigot + coiled hose
    spawn(hwHoseBibb, {87.88f, 0.20f, 11.20f},  kPi * 0.5f); // 6570 Courtyard spigot
    // 6570 front veranda column galvanized post bases
    for (float px : {78.4f, 82.8f, 87.2f, 91.2f, 95.8f, 100.2f}) {
        const float pz = 15.85f;
        const float py = probeGroundY(px, pz, -0.32f) - 0.12f;
        spawn(hwSimpson, {px, py, pz}, 0.0f, glm::vec3(0.72f));
    }
    // Neighboring Del Playa rooftop turbine vents & plumbing pipe boots (cleanly placed on neighboring roofs, never 6570)
    const glm::vec3 turbineSites[] = {
        { 58.0f, 6.25f,  2.0f}, { 66.5f, 6.18f,  6.0f}, {114.5f, 6.15f,  9.0f},
        {132.0f, 6.32f, 12.0f}, {150.0f, 6.20f, 15.0f}, {172.0f, 6.25f, 18.0f},
    };
    for (const auto& p : turbineSites) {
        spawn(hwTurbine, p, 0.35f, glm::vec3(1.05f));
        spawn(hwPipeBoot, {p.x + 2.4f, p.y - 0.04f, p.z - 1.6f}, 0.0f, glm::vec3(1.0f));
    }
    // Sea Lookout & Del Playa split-rail fence hardware brackets & hinges
    for (float x = 13.0f; x <= 29.0f; x += 2.6f) {
        if (std::abs(x - 19.5f) < 2.2f) continue; // stair opening
        spawn(hwFence, {x, 0.48f, 72.4f}, kPi * 0.5f, glm::vec3(0.95f));
    }
    // UCSB Storke Plaza bolted handrail flanges & curb storm grates
    for (float sx : {726.0f, 760.0f}) {
        for (float sz : {-8.0f, 5.0f, 18.0f}) {
            spawn(hwFlange, {sx, -0.36f, sz}, 0.0f, glm::vec3(1.1f));
        }
    }
    for (float x : {635.0f, 695.0f, 755.0f, 810.0f}) {
        spawn(hwStormGrate, {x, -0.37f, 61.5f}, 0.0f);
    }

    // =========================================================================
    // 2. INDIVIDUAL SIDEWALK-CRACK & CURB-GUTTER WEEDS (DANDELIONS, SPURGE, CLOVER, FOXTAIL)
    // =========================================================================
    u32 seed = 1337u;
    for (float x = 26.0f; x <= 212.0f; x += 2.35f) {
        const float cx = del_playa::center(x);
        // Four authentic concrete seam lines: north curb gutter, north back-of-walk fence seam, south curb, south fence seam
        const float offsets[4] = {-4.44f, -6.22f, 4.44f, 6.22f};
        for (int oi = 0; oi < 4; ++oi) {
            const float r = hash01(++seed);
            if (r > 0.42f) continue; // organic sparse clusters, never uniform rhythm!
            const float jx = x + (hash01(++seed) - 0.5f) * 1.4f;
            const float jz = cx + offsets[oi] + (hash01(++seed) - 0.5f) * 0.14f;
            const float gy = probeGroundY(jx, jz, -0.36f) - 0.004f;
            const float yaw = -roadAngleRad + (hash01(++seed) - 0.5f) * 0.55f + ((oi & 1) ? kPi : 0.0f);
            const float sc = 0.82f + 0.48f * hash01(++seed);
            const bool isDandelion = hash01(++seed) < 0.48f;
            spawn(isDandelion ? flDandelion : flCrackWeed, {jx, gy, jz}, yaw, glm::vec3(sc));
        }
    }

    // =========================================================================
    // 3. 6570 FRONT GARDEN, COURTYARD & DEL PLAYA FLOWER BEDS (NASTURTIUM, BOUGAINVILLEA, POPPIES)
    // =========================================================================
    // Lush vibrant coastal blooms tucked along 6570's front border wall, planters & courtyard
    for (float x = 78.2f; x <= 100.4f; x += 1.65f) {
        if (std::abs(x - 89.2f) < 1.45f) continue; // keep center walkway clear!
        const float jx = x + (hash01(++seed) - 0.5f) * 0.45f;
        const float jz = 16.4f + hash01(++seed) * 2.2f;
        const float gy = probeGroundY(jx, jz, -0.31f) - 0.008f;
        const float yaw = hash01(++seed) * 6.28318f;
        const float sc = 0.88f + 0.42f * hash01(++seed);
        spawn((hash01(++seed) < 0.58f) ? flGarden : flPoppy, {jx, gy, jz}, yaw, glm::vec3(sc));
    }
    // 6570 front garden wall base: blooming iceplant & wildflower accents along sidewalk edge (Z ~ 21.8..22.8)
    for (float x = 78.0f; x <= 101.0f; x += 1.8f) {
        if (std::abs(x - 89.2f) < 1.6f) continue;
        const float jz = 21.6f + (x - 89.0f) * 0.13f + (hash01(++seed) - 0.5f) * 0.5f;
        const float gy = probeGroundY(x, jz, -0.32f) - 0.008f;
        spawn((hash01(++seed) < 0.5f) ? flPoppy : flIceplant, {x, gy, jz}, hash01(++seed) * 6.283f,
              glm::vec3(0.92f + 0.35f * hash01(++seed)));
    }
    // Neighboring Del Playa oceanfront & north yard floral accents + feathered grass patches (fills balding verges!)
    for (float x = 34.0f; x <= 204.0f; x += 3.2f) {
        const float cx = del_playa::center(x);
        for (float side : {-7.3f, 7.3f}) {
            if (x > 76.f && x < 103.f && side < 0.f) continue; // 6570 handled above
            const float jx = x + (hash01(++seed) - 0.5f) * 1.1f;
            const float jz = cx + side + (hash01(++seed) - 0.5f) * 0.9f;
            const float gy = probeGroundY(jx, jz, -0.33f) - 0.012f;
            const float yaw = hash01(++seed) * 6.283f;
            // Lush organic grass clump to eliminate bare flat-green/mud verges
            spawn((hash01(++seed) < 0.55f) ? flGrassA : flGrassB, {jx, gy, jz}, yaw,
                  glm::vec3(1.15f + 0.45f * hash01(++seed), 0.95f + 0.35f * hash01(++seed), 1.15f + 0.45f * hash01(++seed)));
            if (hash01(++seed) < 0.45f) {
                const float r = hash01(++seed);
                spawn(r < 0.4f ? flPoppy : (r < 0.75f ? flGarden : flMustard),
                      {jx + 0.45f, gy + 0.005f, jz + 0.35f}, yaw + 1.2f, glm::vec3(0.95f + 0.35f * hash01(++seed)));
            }
        }
    }

    // =========================================================================
    // 4. SEA LOOKOUT PARK: SEAMLESS FEATHERED GRASS MEADOW + BLOOMING BLUFF ICEPLANT + WILDFLOWERS
    // =========================================================================
    // Walk curve in Sea Lookout (approximates the curved DG path from Z=26..72 so we never place grass on the walkway)
    auto onLookoutPath = [](float x, float z) -> bool {
        const float pathX = 20.5f + 3.2f * std::sin((z - 28.0f) * 0.065f) - std::max(0.0f, z - 56.0f) * 0.14f;
        return (std::abs(x - pathX) < 1.95f) || (z > 64.5f && x > 15.5f && x < 22.8f);
    };
    for (float x = 12.6f; x <= 29.8f; x += 1.05f) {
        for (float z = 26.0f; z <= 72.2f; z += 1.05f) {
            const float jx = x + (hash01(++seed) - 0.5f) * 0.62f;
            const float jz = z + (hash01(++seed) - 0.5f) * 0.62f;
            if (onLookoutPath(jx, jz)) {
                // Occasional tiny weed right at the timber edge of the DG path!
                if (hash01(++seed) < 0.09f) {
                    const float gy = probeGroundY(jx, jz, -0.34f) - 0.005f;
                    spawn((hash01(++seed) < 0.5f) ? flDandelion : flCrackWeed, {jx, gy, jz}, hash01(++seed) * 6.283f, glm::vec3(0.95f));
                }
                continue;
            }
            const float gy = probeGroundY(jx, jz, -0.35f) - 0.015f;
            const float yaw = hash01(++seed) * 6.28318f;
            const float sx = 1.18f + 0.52f * hash01(++seed);
            const float sy = 0.88f + 0.48f * hash01(++seed);
            spawn((hash01(++seed) < 0.62f) ? flGrassA : flGrassB, {jx, gy, jz}, yaw, glm::vec3(sx, sy, sx));
            // Naturalized California poppies & coastal mustard scattered through the meadow
            const float rf = hash01(++seed);
            if (rf < 0.14f) {
                spawn(flPoppy, {jx, gy + 0.01f, jz}, yaw + 0.7f, glm::vec3(1.05f + 0.45f * hash01(++seed)));
            } else if (rf < 0.20f) {
                spawn(flMustard, {jx, gy + 0.01f, jz}, yaw + 1.4f, glm::vec3(0.85f + 0.40f * hash01(++seed)));
            }
        }
    }
    // Lush cascading magenta & yellow blooming coastal iceplant spilling over the Sea Lookout bluff lip!
    for (float x = 11.8f; x <= 30.6f; x += 0.92f) {
        if (x > 16.0f && x < 21.8f) continue; // Camino stair landing throat
        const float jz = 72.8f + (hash01(++seed) - 0.5f) * 1.1f;
        const float gy = probeGroundY(x, jz, -0.36f) - 0.03f;
        spawn(flIceplant, {x, gy, jz}, hash01(++seed) * 6.283f, glm::vec3(1.25f + 0.45f * hash01(++seed)), 0.18f);
    }

    // =========================================================================
    // 5. UCSB STORKE PLAZA PLANTERS & CAMPUS LAGOON WILDFLOWER / GRASS CRAFT
    // =========================================================================
    // Rich blooms & feathery grass inside Storke Plaza raised planters & lawn edges
    for (float x = 708.0f; x <= 786.0f; x += 2.6f) {
        for (float z : {-18.5f, -15.5f, 26.5f, 30.0f, 36.0f, 44.0f, 52.0f}) {
            if (x > 736.f && x < 750.f && z > 20.f) continue; // south promenade path
            const float jx = x + (hash01(++seed) - 0.5f) * 1.2f;
            const float jz = z + (hash01(++seed) - 0.5f) * 1.2f;
            const float gy = probeGroundY(jx, jz, -0.35f) - 0.012f;
            const float yaw = hash01(++seed) * 6.283f;
            spawn((hash01(++seed) < 0.6f) ? flGrassA : flGrassB, {jx, gy, jz}, yaw,
                  glm::vec3(1.35f + 0.45f * hash01(++seed), 0.95f + 0.35f * hash01(++seed), 1.35f + 0.45f * hash01(++seed)));
            const float rf = hash01(++seed);
            if (rf < 0.28f) {
                spawn(rf < 0.14f ? flGarden : flPoppy, {jx, gy + 0.01f, jz}, yaw, glm::vec3(1.1f + 0.35f * hash01(++seed)));
            }
        }
    }
    // UCSB Campus Lagoon shoreline wildflowers, blooming iceplant & coastal grasses around the natural bank
    for (int i = 0; i < 120; ++i) {
        const float a = float(i) * (2.0f * kPi / 120.0f);
        const float swell = 0.057f * (std::sin(3.f * a) + std::cos(5.f * a)) + 0.025f * std::sin(9.f * a);
        const float bx = 722.0f + (162.5f * (1.f + swell)) * std::cos(a);
        const float bz = 164.0f + (43.5f  * (1.f + swell)) * std::sin(a);
        if (std::abs(bx - 618.5f) < 5.5f) continue; // boardwalk crossing
        const float gy = probeGroundY(bx, bz, -0.36f) - 0.015f;
        const float yaw = hash01(++seed) * 6.283f;
        spawn((hash01(++seed) < 0.55f) ? flGrassB : flGrassA, {bx, gy, bz}, yaw,
              glm::vec3(1.45f + 0.45f * hash01(++seed), 1.05f + 0.35f * hash01(++seed), 1.45f + 0.45f * hash01(++seed)));
        const float rf = hash01(++seed);
        if (rf < 0.42f) {
            spawn(rf < 0.16f ? flPoppy : (rf < 0.30f ? flMustard : flIceplant),
                  {bx + 0.5f * std::cos(a), gy + 0.01f, bz + 0.5f * std::sin(a)}, yaw,
                  glm::vec3(1.15f + 0.40f * hash01(++seed)));
        }
    }

    AETHER_INFO("MicroCraft", "Installed %zu distance-banded micro-craft instances (hardware nuts/bolts, 3D flowers, crack weeds & feathered grass) across Del Playa, Sea Lookout & UCSB",
                totalInstances);
}

} // namespace aether::isla_vista
