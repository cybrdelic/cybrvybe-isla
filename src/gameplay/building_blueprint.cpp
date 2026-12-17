#include "gameplay/building_blueprint.hpp"
#include "scene/scene.hpp"
#include <algorithm>
#include <cmath>

namespace aether {

bool StructuralBay::containsWorld(glm::vec3 worldPos, f32 padM) const {
    if (worldPos.x < boundsMin.x - padM || worldPos.x > boundsMax.x + padM ||
        worldPos.y < boundsMin.y - padM || worldPos.y > boundsMax.y + padM ||
        worldPos.z < boundsMin.z - padM || worldPos.z > boundsMax.z + padM) {
        return false;
    }
    const glm::vec3 loc = toLocal(worldPos);
    return loc.x >= -padM && loc.x <= widthM + padM &&
           loc.y >= -padM && loc.y <= heightM + padM &&
           loc.z >= -(totalThicknessM() + padM) && loc.z <= padM;
}

std::size_t BlueprintRegistry::totalBayCount() const {
    std::size_t total = 0;
    for (const auto& b : m_buildings) total += b.bays.size();
    return total;
}

void BlueprintRegistry::addWallBays(BuildingStructuralBlueprint& bld, u32 bldIdx,
                                    glm::vec3 startBase, glm::vec3 endBase, f32 heightM, glm::vec3 outNormal,
                                    WallArchetype arch, f32 outerSkin, f32 cavityDepth, f32 innerSkin,
                                    const std::vector<WallOpening>& wallOpenings, bool wetWall) {
    const glm::vec3 span = endBase - startBase;
    const f32 wallLen = glm::length(span);
    if (wallLen < 0.35f || heightM < 0.35f) return;

    const glm::vec3 uAxis = span / wallLen;
    const glm::vec3 vAxis(0.0f, 1.0f, 0.0f);
    const glm::vec3 nOut = glm::normalize(outNormal);
    constexpr f32 kTargetBayW = 2.60f;
    const int nBays = std::max(1, static_cast<int>(std::round(wallLen / kTargetBayW)));
    const f32 bayW = wallLen / static_cast<f32>(nBays);
    const f32 totalT = outerSkin + cavityDepth + innerSkin;

    for (int bi = 0; bi < nBays; ++bi) {
        const f32 u0 = static_cast<f32>(bi) * bayW;
        const f32 u1 = u0 + bayW;
        StructuralBay bay{};
        bay.buildingIdx = bldIdx;
        bay.bayId = m_nextBayId++;
        bay.archetype = arch;
        bay.origin = startBase + uAxis * u0;
        bay.uAxis = uAxis;
        bay.vAxis = vAxis;
        bay.outNormal = nOut;
        bay.widthM = bayW;
        bay.heightM = heightM;
        bay.outerSkinThickM = outerSkin;
        bay.cavityDepthM = cavityDepth;
        bay.innerSkinThickM = innerSkin;
        bay.hasWetPlumbing = wetWall;
        bay.hasConduit = (arch != WallArchetype::ConcreteFootingSlab);

        // Clip wall openings into this bay's local [0..bayW] range
        for (const auto& op : wallOpenings) {
            const f32 ou0 = std::max(op.uMin, u0) - u0;
            const f32 ou1 = std::min(op.uMax, u1) - u0;
            if (ou1 - ou0 > 0.08f) {
                bay.openings.push_back({ou0, ou1, op.vMin, op.vMax, op.isDoor});
            }
        }

        // Compute tight world AABB across all 8 corners of the bay volume
        bay.boundsMin = glm::vec3(1e9f);
        bay.boundsMax = glm::vec3(-1e9f);
        for (f32 cu : {0.0f, bayW}) {
            for (f32 cv : {0.0f, heightM}) {
                for (f32 cw : {-totalT, 0.0f}) {
                    const glm::vec3 p = bay.toWorld(cu, cv, cw);
                    bay.boundsMin = glm::min(bay.boundsMin, p);
                    bay.boundsMax = glm::max(bay.boundsMax, p);
                }
            }
        }
        bld.boundsMin = glm::min(bld.boundsMin, bay.boundsMin);
        bld.boundsMax = glm::max(bld.boundsMax, bay.boundsMax);
        bld.bays.push_back(std::move(bay));
    }
}

void BlueprintRegistry::addSlabBay(BuildingStructuralBlueprint& bld, u32 bldIdx,
                                   glm::vec3 lo, glm::vec3 hi, WallArchetype arch) {
    const f32 sx = hi.x - lo.x;
    const f32 sy = hi.y - lo.y;
    const f32 sz = hi.z - lo.z;
    if (sx < 0.3f || sy < 0.05f || sz < 0.3f) return;

    constexpr f32 kSlabTile = 4.2f;
    const int nx = std::max(1, static_cast<int>(std::round(sx / kSlabTile)));
    const int nz = std::max(1, static_cast<int>(std::round(sz / kSlabTile)));
    const f32 dx = sx / static_cast<f32>(nx);
    const f32 dz = sz / static_cast<f32>(nz);

    for (int ix = 0; ix < nx; ++ix) {
        for (int iz = 0; iz < nz; ++iz) {
            StructuralBay bay{};
            bay.buildingIdx = bldIdx;
            bay.bayId = m_nextBayId++;
            bay.archetype = arch;
            // Local frame: uAxis=+X, vAxis=+Z, outNormal=+Y (top face at w=0, slab extends down to -sy)
            bay.origin = {lo.x + ix * dx, hi.y, lo.z + iz * dz};
            bay.uAxis = {1.0f, 0.0f, 0.0f};
            bay.vAxis = {0.0f, 0.0f, 1.0f};
            bay.outNormal = {0.0f, 1.0f, 0.0f};
            bay.widthM = dx;
            bay.heightM = dz;
            if (arch == WallArchetype::ConcreteFootingSlab) {
                bay.outerSkinThickM = 0.045f; // 45 mm concrete cover over #5 rebar mat
                bay.cavityDepthM    = std::max(0.08f, sy - 0.090f);
                bay.innerSkinThickM = 0.045f;
            } else {
                bay.outerSkinThickM = 0.022f; // 3/4" oak + subfloor
                bay.cavityDepthM    = std::max(0.06f, sy - 0.035f);
                bay.innerSkinThickM = 0.013f; // 1/2" ceiling drywall
            }
            bay.hasConduit = (arch == WallArchetype::FloorJoistDeck);
            bay.boundsMin = {lo.x + ix * dx, lo.y, lo.z + iz * dz};
            bay.boundsMax = {lo.x + (ix + 1) * dx, hi.y, lo.z + (iz + 1) * dz};
            bld.boundsMin = glm::min(bld.boundsMin, bay.boundsMin);
            bld.boundsMax = glm::max(bld.boundsMax, bay.boundsMax);
            bld.bays.push_back(std::move(bay));
        }
    }
}

void BlueprintRegistry::buildForIslaVista() {
    m_buildings.clear();
    m_nextBayId = 1u;

    auto newBuilding = [&](const std::string& name) -> u32 {
        BuildingStructuralBlueprint b{};
        b.name = name;
        b.boundsMin = glm::vec3(1e9f);
        b.boundsMax = glm::vec3(-1e9f);
        const u32 idx = static_cast<u32>(m_buildings.size());
        m_buildings.push_back(std::move(b));
        return idx;
    };

    // =========================================================================
    // 1. HERO BUILDING: 6570 DEL PLAYA EAST WING (exact Pass D world_upgrade.cpp coordinates!)
    //    Exterior stucco: X[91.22..100.24], Z[1.04..14.32]; Interior drywall: X[91.44..99.98], Z[1.20..14.16]
    //    1F Y[-0.20..2.84], Floor joist plenum Y[2.84..2.95], 2F Y[2.95..5.64], Concrete slab Y[-0.82..-0.335]
    // =========================================================================
    {
        const u32 bi = newBuilding("6570_East");
        auto& b = m_buildings[bi];
        const f32 x0 = 91.22f, x1 = 100.24f, z0 = 1.04f, z1 = 14.32f;

        // 1F Exterior Walls (2x6 California Type V-B framing, 16" OC studs, authentic openings!)
        // Front South-facing wall (Z=z1, outNormal=+Z): Window SJ4 X[93.30..94.98] Y[0.90..2.19], Slider SJ5 X[96.40..98.43] Y[0..2.24]
        addWallBays(b, bi, {x0, -0.20f, z1}, {x1, -0.20f, z1}, 3.04f, {0, 0, 1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{93.30f - x0, 94.98f - x0, 1.08f, 2.40f, false},
                     {96.40f - x0, 98.43f - x0, 0.00f, 2.44f, true}}, false);
        // Back North wall (Z=z0, outNormal=-Z)
        addWallBays(b, bi, {x1, -0.20f, z0}, {x0, -0.20f, z0}, 3.04f, {0, 0, -1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
        // East wall (X=x1, outNormal=+X)
        addWallBays(b, bi, {x1, -0.20f, z1}, {x1, -0.20f, z0}, 3.04f, {1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
        // West breezeway wall (X=x0, outNormal=-X): Side entry door Z[8.60..9.56] Y[0..1.98]
        addWallBays(b, bi, {x0, -0.20f, z0}, {x0, -0.20f, z1}, 3.04f, {-1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{8.60f - z0, 9.56f - z0, 0.00f, 2.18f, true}}, false);

        // 2F Exterior Walls (Y[2.95..5.64])
        // Front 2F wall (Window SJ6 X[93.30..94.98], Balcony Slider SJ7 X[96.40..98.43])
        addWallBays(b, bi, {x0, 2.95f, z1}, {x1, 2.95f, z1}, 2.69f, {0, 0, 1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{93.30f - x0, 94.98f - x0, 1.07f, 2.39f, false},
                     {96.40f - x0, 98.43f - x0, 0.00f, 2.43f, true}}, false);
        addWallBays(b, bi, {x1, 2.95f, z0}, {x0, 2.95f, z0}, 2.69f, {0, 0, -1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
        addWallBays(b, bi, {x1, 2.95f, z1}, {x1, 2.95f, z0}, 2.69f, {1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
        addWallBays(b, bi, {x0, 2.95f, z0}, {x0, 2.95f, z1}, 2.69f, {-1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);

        // 1F-to-2F 2x10 Floor Joist Plenum (Y[2.84..2.95]) & tight building-footprint RC Foundation Slab (never protruding under yards/grass!)
        addSlabBay(b, bi, {93.25f, 2.84f, 1.20f}, {99.98f, 2.95f, 14.16f}, WallArchetype::FloorJoistDeck);
        addSlabBay(b, bi, {91.28f, -0.82f, 1.10f}, {100.18f, -0.36f, 14.26f}, WallArchetype::ConcreteFootingSlab);
    }

    // =========================================================================
    // 2. HERO BUILDING: 6570 DEL PLAYA WEST WING (Kitchen/Dining 1F + Studio Loft 2F)
    //    Exterior: X[78.52..87.14], Z[1.64..11.18]; Interior: X[78.68..86.98], Z[1.80..11.02]
    //    West wall X=78.52 is a WET WALL (galley kitchen plumbing copper/PVC risers!)
    // =========================================================================
    {
        const u32 bi = newBuilding("6570_West");
        auto& b = m_buildings[bi];
        const f32 x0 = 78.52f, x1 = 87.14f, z0 = 1.64f, z1 = 11.18f;

        // 1F Front wall (Slider SJ0 X[79.58..81.52], Window SJ1 X[83.34..85.18])
        addWallBays(b, bi, {x0, -0.25f, z1}, {x1, -0.25f, z1}, 3.05f, {0, 0, 1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{79.58f - x0, 81.52f - x0, 0.00f, 2.43f, true},
                     {83.34f - x0, 85.18f - x0, 1.07f, 2.39f, false}}, false);
        addWallBays(b, bi, {x1, -0.25f, z0}, {x0, -0.25f, z0}, 3.05f, {0, 0, -1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
        // West kitchen wet wall (X=x0, outNormal=-X): Kitchen sink window Z[5.70..8.35] + PRESSURIZED WATER PIPES!
        addWallBays(b, bi, {x0, -0.25f, z0}, {x0, -0.25f, z1}, 3.05f, {-1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{5.70f - z0, 8.35f - z0, 1.10f, 2.33f, false}}, true);
        // East breezeway wall (X=x1, outNormal=+X): Side entry door Z[8.60..9.56]
        addWallBays(b, bi, {x1, -0.25f, z1}, {x1, -0.25f, z0}, 3.05f, {1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{z1 - 9.56f, z1 - 8.60f, 0.00f, 2.21f, true}}, false);

        // 2F Exterior Walls (Y[2.88..5.56])
        addWallBays(b, bi, {x0, 2.88f, z1}, {x1, 2.88f, z1}, 2.68f, {0, 0, 1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                    {{79.58f - x0, 81.52f - x0, 0.00f, 2.44f, true},
                     {83.34f - x0, 85.18f - x0, 1.08f, 2.40f, false}}, false);
        addWallBays(b, bi, {x1, 2.88f, z0}, {x0, 2.88f, z0}, 2.68f, {0, 0, -1},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
        addWallBays(b, bi, {x0, 2.88f, z0}, {x0, 2.88f, z1}, 2.68f, {-1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, true);
        addWallBays(b, bi, {x1, 2.88f, z1}, {x1, 2.88f, z0}, 2.68f, {1, 0, 0},
                    WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);

        addSlabBay(b, bi, {78.68f, 2.80f, 1.80f}, {85.25f, 2.88f, 11.02f}, WallArchetype::FloorJoistDeck);
        addSlabBay(b, bi, {78.58f, -0.82f, 1.70f}, {87.08f, -0.36f, 11.12f}, WallArchetype::ConcreteFootingSlab);
    }

    // =========================================================================
    // 3. ALL 52 SURVEYED DEL PLAYA COASTAL HOUSES (from roof_envelopes.inc)
    //    Procedural CPU-only structural blueprints -> 0 B VRAM until damaged!
    // =========================================================================
    struct EnvelopeRow {
        const char* id;
        const char* roofMat;
        const char* renderMat;
        f32 x0, x1, z0, z1, base, eave, rise;
        bool acrossZ;
    };
    static constexpr EnvelopeRow kEnvelopes[] = {
#include "scene/isla_vista/roof_envelopes.inc"
    };

    for (const auto& env : kEnvelopes) {
        const u32 bi = newBuilding(std::string("DP_") + env.id);
        auto& b = m_buildings[bi];
        const f32 yBase = -0.34f;
        const f32 totalH = std::max(2.6f, env.base - yBase);
        const int stories = (totalH > 4.6f) ? 2 : 1;
        const f32 storyH = totalH / static_cast<f32>(stories);
        // roof_envelopes.inc stores exact exterior stucco wall planes (completeRoof adds +0.45m eaves outside them)!
        const f32 wx0 = env.x0, wx1 = env.x1;
        const f32 wz0 = env.z0, wz1 = env.z1;

        // Reinforced concrete foundation slab strictly beneath actual house footprint
        addSlabBay(b, bi, {wx0 + 0.08f, -0.82f, wz0 + 0.08f},
                          {wx1 - 0.08f, yBase - 0.04f, wz1 - 0.08f}, WallArchetype::ConcreteFootingSlab);

        for (int st = 0; st < stories; ++st) {
            const f32 y0 = yBase + static_cast<f32>(st) * storyH;
            const std::vector<WallOpening> noFakeOps;
            addWallBays(b, bi, {wx0, y0, wz1}, {wx1, y0, wz1}, storyH, {0, 0, 1},
                        WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noFakeOps, false);
            addWallBays(b, bi, {wx1, y0, wz0}, {wx0, y0, wz0}, storyH, {0, 0, -1},
                        WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noFakeOps, false);
            addWallBays(b, bi, {wx1, y0, wz1}, {wx1, y0, wz0}, storyH, {1, 0, 0},
                        WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noFakeOps, true);
            addWallBays(b, bi, {wx0, y0, wz0}, {wx0, y0, wz1}, storyH, {-1, 0, 0},
                        WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noFakeOps, false);
        }
    }
}

void BlueprintRegistry::buildForScene(const Scene& scene) {
    if (scene.activeShowcase() == ShowcaseSceneId::IslaVista) {
        buildForIslaVista();
    } else {
        m_buildings.clear();
        m_nextBayId = 1u;
    }
}

StructuralBay* BlueprintRegistry::findBay(glm::vec3 worldPos, glm::vec3 hitNormal, f32 searchPadM) {
    StructuralBay* best = nullptr;
    f32 bestScore = 1e9f;
    const glm::vec3 n = (glm::dot(hitNormal, hitNormal) > 1e-6f) ? glm::normalize(hitNormal) : glm::vec3(0.0f, 1.0f, 0.0f);

    for (auto& bld : m_buildings) {
        if (worldPos.x < bld.boundsMin.x - searchPadM || worldPos.x > bld.boundsMax.x + searchPadM ||
            worldPos.y < bld.boundsMin.y - searchPadM || worldPos.y > bld.boundsMax.y + searchPadM ||
            worldPos.z < bld.boundsMin.z - searchPadM || worldPos.z > bld.boundsMax.z + searchPadM) {
            continue;
        }
        for (auto& bay : bld.bays) {
            if (!bay.containsWorld(worldPos, searchPadM)) continue;
            // Match either outward wall face (+outNormal) OR inward interior drywall face (-outNormal)!
            const f32 align = std::abs(glm::dot(bay.outNormal, n));
            if (align < 0.55f) continue;
            const glm::vec3 loc = bay.toLocal(worldPos);
            const f32 planeDist = std::min(std::abs(loc.z), std::abs(loc.z + bay.totalThicknessM()));
            const f32 score = planeDist + (1.0f - align) * 0.5f;
            if (score < bestScore) {
                bestScore = score;
                best = &bay;
            }
        }
    }
    return best;
}

StructuralBay* BlueprintRegistry::synthesizeFallbackBay(glm::vec3 hitPos, glm::vec3 hitNormal,
                                                        glm::vec3 meshMinW, glm::vec3 meshMaxW,
                                                        WallArchetype arch) {
    if (m_buildings.empty() || m_buildings.back().name != "DynamicSynthesized") {
        BuildingStructuralBlueprint dyn{};
        dyn.name = "DynamicSynthesized";
        dyn.boundsMin = glm::vec3(1e9f);
        dyn.boundsMax = glm::vec3(-1e9f);
        m_buildings.push_back(std::move(dyn));
    }
    const u32 bi = static_cast<u32>(m_buildings.size() - 1u);
    auto& bld = m_buildings[bi];

    const glm::vec3 n = (glm::dot(hitNormal, hitNormal) > 1e-6f) ? glm::normalize(hitNormal) : glm::vec3(0.0f, 0.0f, 1.0f);
    StructuralBay bay{};
    bay.buildingIdx = bi;
    bay.bayId = m_nextBayId++;
    bay.archetype = arch;
    bay.outNormal = n;

    if (std::abs(n.y) > 0.7f) {
        bay.uAxis = {1.0f, 0.0f, 0.0f};
        bay.vAxis = {0.0f, 0.0f, 1.0f};
        bay.widthM = std::clamp(meshMaxW.x - meshMinW.x, 1.2f, 3.2f);
        bay.heightM = std::clamp(meshMaxW.z - meshMinW.z, 1.2f, 3.2f);
        bay.origin = {hitPos.x - bay.widthM * 0.5f, hitPos.y, hitPos.z - bay.heightM * 0.5f};
        bay.outerSkinThickM = 0.040f;
        bay.cavityDepthM = 0.160f;
        bay.innerSkinThickM = 0.040f;
    } else {
        bay.vAxis = {0.0f, 1.0f, 0.0f};
        bay.uAxis = glm::normalize(glm::cross(bay.vAxis, n));
        bay.widthM = 2.6f;
        bay.heightM = std::clamp(meshMaxW.y - meshMinW.y, 1.8f, 3.2f);
        const f32 baseY = std::clamp(meshMinW.y, hitPos.y - bay.heightM + 0.25f, hitPos.y - 0.25f);
        bay.origin = glm::vec3(hitPos.x, baseY, hitPos.z) - bay.uAxis * (bay.widthM * 0.5f);
        if (arch == WallArchetype::ReinforcedConcreteWall) {
            bay.outerSkinThickM = 0.040f;
            bay.cavityDepthM = 0.160f;
            bay.innerSkinThickM = 0.040f;
        } else if (arch == WallArchetype::WoodFrameInterior2x4) {
            bay.outerSkinThickM = 0.013f;
            bay.cavityDepthM = 0.089f;
            bay.innerSkinThickM = 0.013f;
        } else {
            bay.outerSkinThickM = 0.022f;
            bay.cavityDepthM = 0.140f;
            bay.innerSkinThickM = 0.013f;
        }
    }

    const f32 totalT = bay.totalThicknessM();
    bay.boundsMin = glm::vec3(1e9f);
    bay.boundsMax = glm::vec3(-1e9f);
    for (f32 cu : {0.0f, bay.widthM}) {
        for (f32 cv : {0.0f, bay.heightM}) {
            for (f32 cw : {-totalT, 0.0f}) {
                const glm::vec3 p = bay.toWorld(cu, cv, cw);
                bay.boundsMin = glm::min(bay.boundsMin, p);
                bay.boundsMax = glm::max(bay.boundsMax, p);
            }
        }
    }
    bld.boundsMin = glm::min(bld.boundsMin, bay.boundsMin);
    bld.boundsMax = glm::max(bld.boundsMax, bay.boundsMax);
    bld.bays.push_back(std::move(bay));
    return &bld.bays.back();
}

void BlueprintRegistry::populateBayInternals(StructuralBay& bay) {
    if (bay.internalsGenerated) return;
    bay.internalsGenerated = true;
    bay.members.clear();

    const f32 wMid = -(bay.outerSkinThickM + bay.cavityDepthM * 0.5f);

    auto addMember = [&](glm::vec3 a, glm::vec3 b, f32 widthM, f32 depthM, InternalKind kind, f32 hp,
                         bool water = false, bool elec = false) {
        if (glm::length(b - a) < 0.04f) return;
        InternalMemberSpec m{};
        m.a = a;
        m.b = b;
        m.normal = bay.outNormal;
        m.widthM = widthM;
        m.depthM = depthM;
        m.kind = kind;
        m.hp = hp;
        m.maxHp = hp;
        m.isPressurizedWater = water;
        m.isEnergizedElectric = elec;
        bay.members.push_back(m);
    };

    if (bay.archetype == WallArchetype::ReinforcedConcreteWall || bay.archetype == WallArchetype::ConcreteFootingSlab) {
        // Dual-mat #5 (16 mm) deformed steel rebar grid @ 0.18 m OC + #3 (9.5 mm) stirrup ties!
        constexpr f32 kRebarSpacing = 0.20f;
        const f32 wOuterMat = -(bay.outerSkinThickM + 0.012f);
        const f32 wInnerMat = -(bay.outerSkinThickM + bay.cavityDepthM - 0.012f);
        const bool dualMat = (bay.cavityDepthM >= 0.11f);

        auto addRebarMat = [&](f32 wOff) {
            for (f32 u = 0.10f; u <= bay.widthM - 0.08f; u += kRebarSpacing) {
                addMember(bay.toWorld(u, 0.04f, wOff), bay.toWorld(u, bay.heightM - 0.04f, wOff),
                          0.016f, 0.016f, InternalKind::RebarLongitudinal, 520.0f);
            }
            for (f32 v = 0.12f; v <= bay.heightM - 0.08f; v += kRebarSpacing) {
                addMember(bay.toWorld(0.04f, v, wOff), bay.toWorld(bay.widthM - 0.04f, v, wOff),
                          0.016f, 0.016f, InternalKind::RebarLongitudinal, 520.0f);
            }
        };
        addRebarMat(wOuterMat);
        if (dualMat) {
            addRebarMat(wInnerMat);
            // #3 transverse stirrup ties binding outer and inner rebar mats at ~0.40 m intervals
            for (f32 u = 0.25f; u <= bay.widthM - 0.20f; u += 0.45f) {
                for (f32 v = 0.30f; v <= bay.heightM - 0.25f; v += 0.45f) {
                    addMember(bay.toWorld(u, v - 0.06f, wMid), bay.toWorld(u, v + 0.06f, wMid),
                              0.15f, bay.cavityDepthM, InternalKind::RebarStirrup, 340.0f);
                }
            }
        }
        return;
    }

    if (bay.archetype == WallArchetype::FloorJoistDeck) {
        // 2x10 Douglas fir floor joists @ 16" (0.4064 m) OC spanning vAxis (+Z), plus rim joists along uAxis (+X)
        constexpr f32 kJoistOC = 0.4064f;
        for (f32 u = 0.04f; u <= bay.widthM - 0.02f; u += kJoistOC) {
            addMember(bay.toWorld(u, 0.04f, wMid), bay.toWorld(u, bay.heightM - 0.04f, wMid),
                      0.038f, std::min(0.235f, bay.cavityDepthM), InternalKind::FloorJoist, 220.0f);
        }
        addMember(bay.toWorld(0.02f, 0.02f, wMid), bay.toWorld(bay.widthM - 0.02f, 0.02f, wMid),
                  0.038f, std::min(0.235f, bay.cavityDepthM), InternalKind::FloorJoist, 240.0f);
        addMember(bay.toWorld(0.02f, bay.heightM - 0.02f, wMid), bay.toWorld(bay.widthM - 0.02f, bay.heightM - 0.02f, wMid),
                  0.038f, std::min(0.235f, bay.cavityDepthM), InternalKind::FloorJoist, 240.0f);
        return;
    }

    // =========================================================================
    // CALIFORNIA PLATFORM WOOD FRAMING (2x6 Exterior / 2x4 Interior, 16" OC)
    // =========================================================================
    const bool is2x6 = (bay.archetype == WallArchetype::WoodFrameExterior2x6);
    const f32 studDepth = is2x6 ? 0.140f : 0.089f;
    const InternalKind studKind = is2x6 ? InternalKind::Stud2x6 : InternalKind::Stud2x4;
    constexpr f32 kStudOC = 0.4064f; // 16 inches on-center!
    constexpr f32 kPlateH = 0.038f;  // 1.5" nominal plate thickness

    // 1. Bottom sill plate + double top plates
    addMember(bay.toWorld(0.0f, kPlateH * 0.5f, wMid),
              bay.toWorld(bay.widthM, kPlateH * 0.5f, wMid),
              kPlateH, studDepth, InternalKind::SillPlate, 180.0f);
    addMember(bay.toWorld(0.0f, bay.heightM - kPlateH * 1.0f, wMid),
              bay.toWorld(bay.widthM, bay.heightM - kPlateH * 1.0f, wMid),
              kPlateH * 2.0f, studDepth, InternalKind::TopPlate, 220.0f);

    const f32 vBot = kPlateH;
    const f32 vTop = std::max(vBot + 0.15f, bay.heightM - kPlateH * 2.0f);

    // 2. Opening framing: doubled King + Jack studs, solid 4x10 timber Header, window sill & cripples
    for (const auto& op : bay.openings) {
        const f32 hdrTop = std::min(vTop, op.vMax + 0.22f);
        // Solid header beam spanning opening + jack bearings
        if (hdrTop > op.vMax + 0.04f) {
            addMember(bay.toWorld(std::max(0.0f, op.uMin - 0.04f), 0.5f * (op.vMax + hdrTop), wMid),
                      bay.toWorld(std::min(bay.widthM, op.uMax + 0.04f), 0.5f * (op.vMax + hdrTop), wMid),
                      hdrTop - op.vMax, studDepth, InternalKind::HeaderBeam, 280.0f);
        }
        // Doubled king + jack studs on each jamb inside bay bounds
        for (f32 uJamb : {op.uMin - 0.02f, op.uMax + 0.02f}) {
            if (uJamb >= 0.01f && uJamb <= bay.widthM - 0.01f) {
                addMember(bay.toWorld(uJamb, vBot, wMid), bay.toWorld(uJamb, vTop, wMid),
                          0.038f, studDepth, InternalKind::KingStud, 195.0f);
                const f32 uJack = (uJamb < 0.5f * (op.uMin + op.uMax)) ? (uJamb + 0.038f) : (uJamb - 0.038f);
                if (uJack >= 0.01f && uJack <= bay.widthM - 0.01f && op.vMax > vBot + 0.1f) {
                    addMember(bay.toWorld(uJack, vBot, wMid), bay.toWorld(uJack, op.vMax, wMid),
                              0.038f, studDepth, InternalKind::JackStud, 165.0f);
                }
            }
        }
        // Window rough sill plate
        if (!op.isDoor && op.vMin > vBot + 0.08f) {
            addMember(bay.toWorld(op.uMin, op.vMin - 0.019f, wMid),
                      bay.toWorld(op.uMax, op.vMin - 0.019f, wMid),
                      0.038f, studDepth, InternalKind::SillPlate, 120.0f);
        }
    }

    // 3. Regular 16" OC studs (interrupted into cripple studs above/below windows & doors!) + cavity fiberglass batts
    std::vector<f32> studUs;
    for (f32 u = 0.04f; u < bay.widthM - 0.03f; u += kStudOC) studUs.push_back(u);
    if (studUs.empty() || bay.widthM - 0.04f - studUs.back() > 0.14f) studUs.push_back(bay.widthM - 0.04f);

    for (f32 u : studUs) {
        const WallOpening* hitOp = nullptr;
        for (const auto& op : bay.openings) {
            if (u >= op.uMin - 0.05f && u <= op.uMax + 0.05f) { hitOp = &op; break; }
        }
        if (!hitOp) {
            addMember(bay.toWorld(u, vBot, wMid), bay.toWorld(u, vTop, wMid),
                      0.038f, studDepth, studKind, 150.0f);
        } else {
            // Lower cripple stud beneath window sill
            if (!hitOp->isDoor && hitOp->vMin > vBot + 0.14f) {
                addMember(bay.toWorld(u, vBot, wMid), bay.toWorld(u, hitOp->vMin - 0.038f, wMid),
                          0.038f, studDepth, InternalKind::CrippleStud, 95.0f);
            }
            // Upper cripple stud above header
            const f32 hdrTop = hitOp->vMax + 0.22f;
            if (vTop > hdrTop + 0.10f) {
                addMember(bay.toWorld(u, hdrTop, wMid), bay.toWorld(u, vTop, wMid),
                          0.038f, studDepth, InternalKind::CrippleStud, 95.0f);
            }
        }
    }

    // 4. R-13 / R-19 Fiberglass Batt Insulation filling stud cavities (exterior walls)
    if (is2x6) {
        const f32 wWire = -(bay.outerSkinThickM + 0.004f);
        for (std::size_t si = 0; si + 1 < studUs.size(); ++si) {
            const f32 uMid = 0.5f * (studUs[si] + studUs[si + 1]);
            const f32 cavW = std::max(0.12f, (studUs[si + 1] - studUs[si]) - 0.042f);
            bool insideOp = false;
            for (const auto& op : bay.openings) {
                if (uMid >= op.uMin && uMid <= op.uMax) { insideOp = true; break; }
            }
            if (!insideOp) {
                addMember(bay.toWorld(uMid, vBot + 0.08f, wMid),
                          bay.toWorld(uMid, vTop - 0.08f, wMid),
                          cavW, studDepth * 0.78f, InternalKind::FiberglassBatt, 22.0f);
                // Torn galvanized wire-lath strip just behind stucco outer coat
                addMember(bay.toWorld(uMid, vBot + 0.45f, wWire),
                          bay.toWorld(uMid, vTop - 0.45f, wWire),
                          cavW, 0.004f, InternalKind::WireLath, 60.0f);
            }
        }
    }

    // 5. MEP Cavity Utilities: Energized EMT electrical conduit + pressurized copper/PVC plumbing in wet walls!
    if (bay.hasConduit) {
        const f32 vOutlet = std::min(vTop - 0.20f, 0.42f);
        addMember(bay.toWorld(0.05f, vOutlet, wMid + 0.015f),
                  bay.toWorld(bay.widthM - 0.05f, vOutlet, wMid + 0.015f),
                  0.017f, 0.017f, InternalKind::EMTConduit, 55.0f, false, true);
    }
    if (bay.hasWetPlumbing) {
        const f32 uPipe = std::clamp(bay.widthM * 0.52f, 0.22f, bay.widthM - 0.22f);
        addMember(bay.toWorld(uPipe, vBot, wMid - 0.015f),
                  bay.toWorld(uPipe, vTop, wMid - 0.015f),
                  0.019f, 0.019f, InternalKind::CopperPipe, 45.0f, true, false);
        addMember(bay.toWorld(uPipe + 0.11f, vBot, wMid),
                  bay.toWorld(uPipe + 0.11f, vTop, wMid),
                  0.060f, 0.060f, InternalKind::PVCPipe, 40.0f, true, false);
    }
}

} // namespace aether
