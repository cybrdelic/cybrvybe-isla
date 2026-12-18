#include "scene/world_module.hpp"
#include "isla_vista/module.hpp"
#include "isla_vista/breeze.hpp"
#include "scene/scene.hpp"
#include "core/engine_config.hpp"
#include "gameplay/building_blueprint.hpp"
#include "gameplay/vehicle_sim.hpp"

#include <algorithm>
#include <cmath>
#include <filesystem>

namespace aether::isla_vista {

IWorldLiveHost* getLiveHost();

namespace {

inline f32 delPlayaCenter(f32 x) {
    if (x <= 240.f) return .18f * x + 13.34f;
    static constexpr f32 z[] = {
        56.54f, 58.36f, 60.18f, 62.f, 63.80f, 65.61f, 67.42f,
        69.22f, 71.03f, 72.84f, 74.65f, 76.46f, 78.25f, 79.97f, 81.71f, 83.43f,
        85.19f, 86.42f, 88.06f, 89.76f, 91.37f, 91.77f
    };
    const f32 t = std::min((x - 240.f) * .1f, 21.f);
    const int i = std::min(20, int(t));
    return z[i] + (t - f32(i)) * (z[i + 1] - z[i]);
}

inline f32 delPlayaSlope(f32 x) {
    return (delPlayaCenter(x + 2.f) - delPlayaCenter(x - 2.f)) * .25f;
}

class IslaVistaWorldModule final : public IWorldModule {
public:
    IslaVistaWorldModule() {
        m_profile.id = "isla-vista";
        m_profile.displayName = "Isla Vista - Del Playa";
        m_profile.saveSubdir = "IslaVista";
        m_profile.isOpenWorld = true;
        m_profile.fullBodyFirstPerson = true;
        m_profile.hasStreetNpcsAndTraffic = true;
        m_profile.hasCoastalAtmosphere = true;
        m_profile.hasStreetClusters = true;
        m_profile.skipFoliagePhysicsBvh = false;
        m_profile.useStagedBreezeFlush = false;
        m_profile.useDiskBvhCache = true;
        m_profile.enableFallRescue = true;
        m_profile.fallRescueLevel = -8.0f;
        m_profile.keepVfxResident = true;
        m_profile.useProxyCollapseSlab = false;
        m_profile.enableHairOceanWind = true;
        m_profile.hasOutdoorFootsteps = true;
        m_profile.useAlternateFirearms = true;
        m_profile.allowStudioAutoReload = true;
        m_profile.dryRefitBudget = 256u;

        m_corridor.centerZ = &delPlayaCenter;
        m_corridor.slopeDZDX = &delPlayaSlope;
        m_corridor.laneHalfOffset = 2.22f;
    }

    ShowcaseSceneId id() const override { return aether::isla_vista::kWorldId; }
    const WorldProfile& profile() const override { return m_profile; }

    std::vector<std::string_view> cliAliases() const override {
        return {"isla-vista", "isla_vista"};
    }

    void load(Scene& scene) override {
        isla_vista::load(scene);
    }

    bool isCoastalStudy(const Scene& scene) const override {
        return isla_vista::coastalStudy(scene);
    }

    bool isWeatherEnabled() const override {
        return isla_vista::weatherEnabled();
    }

    const RoadCorridor* roadCorridor() const override {
        return &m_corridor;
    }

    void populateVehicles(VehicleManager& mgr, Scene& scene, const PhysicsWorld& physics) const override {
        mgr.spawnVehicles(scene, physics, {
            {0u, {103.8f, 0.0f, delPlayaCenter(103.8f) - 3.35f}, -1.7489f},
            {1u, {110.8f, 0.0f, delPlayaCenter(110.8f) - 3.35f}, -1.7489f},
            {2u, { 72.0f, 0.0f, delPlayaCenter(72.0f)  + 3.45f},  1.3927f},
            {4u, {117.8f, 0.0f, delPlayaCenter(117.8f) - 3.35f}, -1.7489f},
        });
    }

    std::vector<WorldWaypoint> mapWaypoints() const override {
        return {
            {"6570  /  Front walk", 91.52f, 25.72f},
            {"West palms", 81.5f, 25.6f},
            {"East walk", 112.f, 30.f},
        };
    }

    std::vector<WorldMapLabel> mapLabels() const override {
        return {
            {"6570", 89.f, 6.f, false},
            {"6568", 112.f, 7.f, false},
            {"6574", 67.f, -1.f, false},
            {"DEL PLAYA DR", 104.f, 39.f, true},
        };
    }

    std::filesystem::path resolveWorldAsset(std::string_view logicalRelPath) const override {
        namespace fs = std::filesystem;
        const fs::path repoRoot = aether::isla_vista::worldRoot();
        if (logicalRelPath == "civilian_hair_lod.glb") {
            const fs::path p = repoRoot / "assets" / "isla_props" / "del_playa_kit" / "civilian_hair_lod.glb";
            if (fs::is_regular_file(p)) return p;
            return {};
        }
        if (logicalRelPath.starts_with("vehicles/")) {
            const std::string_view fname = logicalRelPath.substr(9u);
            const char* lowPoly = aether::envCStr("IV_LOW_POLY_VEHICLES");
            const char* legacyVeh = aether::envCStr("IV_LEGACY_VEHICLES");
            if (lowPoly && std::string_view(lowPoly) == "1") {
                const fs::path opt = repoRoot / "assets" / "isla_vista" / "vehicles_opt" / fname;
                if (fs::is_regular_file(opt)) return opt;
            } else if (!legacyVeh || std::string_view(legacyVeh) != "1") {
                const fs::path v6 = repoRoot / "assets" / "isla_vista" / "vehicles_v6" / fname;
                if (fs::is_regular_file(v6)) return v6;
            }
            const fs::path base = repoRoot / "assets" / "isla_vista" / "vehicles" / fname;
            if (fs::is_regular_file(base)) return base;
        }
        if (logicalRelPath.starts_with("assets/isla_props/") || logicalRelPath.starts_with("assets/isla_vista/")) {
            const fs::path p = repoRoot / logicalRelPath;
            if (fs::is_regular_file(p)) return p;
        }
        return {};
    }

    void registerCatalogEntries(std::vector<AssetCatalogEntry>& out) const override {
        out.push_back({"isla_bicycles",  "Isla Vista Props", "Bicycle rack - five cruisers",          1.0f, "assets/isla_props/isla_bicycles.glb",  true, false});
        out.push_back({"isla_sofa",      "Isla Vista Props", "Weathered sofa - blanket and crate",    1.0f, "assets/isla_props/isla_sofa.glb",      true, false});
        out.push_back({"isla_surf",      "Isla Vista Props", "Surfboard rack - boards and wetsuit",   1.0f, "assets/isla_props/isla_surf.glb",      true, false});
        out.push_back({"isla_tower",     "Isla Vista Props", "Lifeguard tower - weathered timber",    1.0f, "assets/isla_props/isla_tower.glb",     true, false});
        out.push_back({"isla_generator", "Isla Vista Props", "Portable generator - twin lights",      1.0f, "assets/isla_props/isla_generator.glb", true, false});
        out.push_back({"isla_cabinet",   "Isla Vista Props", "Utility cabinet - faded green",         1.0f, "assets/isla_props/isla_cabinet.glb",   true, false});
        out.push_back({"isla_barrier",   "Isla Vista Props", "Road barrier - beacon and steel fence", 1.0f, "assets/isla_props/isla_barrier.glb",   true, false});
        out.push_back({"isla_atv",       "Isla Vista Props", "Utility ATV - olive and graphite",      1.0f, "assets/isla_props/isla_atv.glb",       true, false});
    }

    IWorldLiveHost* liveHost() override {
        return getLiveHost();
    }

    void buildStructuralBlueprints(BlueprintRegistry& reg) const override {
        reg.clear();

        // 1. Hero building: 6570 Del Playa East Wing
        {
            const u32 bi = reg.addBuilding("6570_East");
            auto& b = reg.buildings()[bi];
            const f32 x0 = 91.22f, x1 = 100.24f, z0 = 1.04f, z1 = 14.32f;

            reg.addWallBays(b, bi, {x0, -0.20f, z1}, {x1, -0.20f, z1}, 3.04f, {0, 0, 1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{93.30f - x0, 94.98f - x0, 1.08f, 2.40f, false},
                             {96.40f - x0, 98.43f - x0, 0.00f, 2.44f, true}}, false);
            reg.addWallBays(b, bi, {x1, -0.20f, z0}, {x0, -0.20f, z0}, 3.04f, {0, 0, -1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
            reg.addWallBays(b, bi, {x1, -0.20f, z1}, {x1, -0.20f, z0}, 3.04f, {1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
            reg.addWallBays(b, bi, {x0, -0.20f, z0}, {x0, -0.20f, z1}, 3.04f, {-1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{8.60f - z0, 9.56f - z0, 0.00f, 2.18f, true}}, false);

            reg.addWallBays(b, bi, {x0, 2.95f, z1}, {x1, 2.95f, z1}, 2.69f, {0, 0, 1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{93.30f - x0, 94.98f - x0, 1.07f, 2.39f, false},
                             {96.40f - x0, 98.43f - x0, 0.00f, 2.43f, true}}, false);
            reg.addWallBays(b, bi, {x1, 2.95f, z0}, {x0, 2.95f, z0}, 2.69f, {0, 0, -1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
            reg.addWallBays(b, bi, {x1, 2.95f, z1}, {x1, 2.95f, z0}, 2.69f, {1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
            reg.addWallBays(b, bi, {x0, 2.95f, z0}, {x0, 2.95f, z1}, 2.69f, {-1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);

            reg.addSlabBay(b, bi, {93.25f, 2.84f, 1.20f}, {99.98f, 2.95f, 14.16f}, WallArchetype::FloorJoistDeck);
            reg.addSlabBay(b, bi, {91.28f, -0.82f, 1.10f}, {100.18f, -0.36f, 14.26f}, WallArchetype::ConcreteFootingSlab);
        }

        // 2. Hero building: 6570 Del Playa West Wing
        {
            const u32 bi = reg.addBuilding("6570_West");
            auto& b = reg.buildings()[bi];
            const f32 x0 = 78.52f, x1 = 87.14f, z0 = 1.64f, z1 = 11.18f;

            reg.addWallBays(b, bi, {x0, -0.25f, z1}, {x1, -0.25f, z1}, 3.05f, {0, 0, 1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{79.58f - x0, 81.52f - x0, 0.00f, 2.43f, true},
                             {83.34f - x0, 85.18f - x0, 1.07f, 2.39f, false}}, false);
            reg.addWallBays(b, bi, {x1, -0.25f, z0}, {x0, -0.25f, z0}, 3.05f, {0, 0, -1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
            reg.addWallBays(b, bi, {x0, -0.25f, z0}, {x0, -0.25f, z1}, 3.05f, {-1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{5.70f - z0, 8.35f - z0, 1.10f, 2.33f, false}}, true);
            reg.addWallBays(b, bi, {x1, -0.25f, z1}, {x1, -0.25f, z0}, 3.05f, {1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{z1 - 9.56f, z1 - 8.60f, 0.00f, 2.21f, true}}, false);

            reg.addWallBays(b, bi, {x0, 2.88f, z1}, {x1, 2.88f, z1}, 2.68f, {0, 0, 1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f,
                            {{79.58f - x0, 81.52f - x0, 0.00f, 2.44f, true},
                             {83.34f - x0, 85.18f - x0, 1.08f, 2.40f, false}}, false);
            reg.addWallBays(b, bi, {x1, 2.88f, z0}, {x0, 2.88f, z0}, 2.68f, {0, 0, -1},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);
            reg.addWallBays(b, bi, {x0, 2.88f, z0}, {x0, 2.88f, z1}, 2.68f, {-1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, true);
            reg.addWallBays(b, bi, {x1, 2.88f, z1}, {x1, 2.88f, z0}, 2.68f, {1, 0, 0},
                            WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, {}, false);

            reg.addSlabBay(b, bi, {78.68f, 2.80f, 1.80f}, {85.25f, 2.88f, 11.02f}, WallArchetype::FloorJoistDeck);
            reg.addSlabBay(b, bi, {78.58f, -0.82f, 1.70f}, {87.08f, -0.36f, 11.12f}, WallArchetype::ConcreteFootingSlab);
        }

        // 3. All 52 surveyed Del Playa coastal houses (roof_envelopes.inc)
        struct EnvelopeRow {
            const char* id;
            const char* roofMat;
            const char* renderMat;
            f32 x0, x1, z0, z1, base, eave, rise;
            bool acrossZ;
        };
        static constexpr EnvelopeRow kEnvelopes[] = {
#include "isla_vista/roof_envelopes.inc"
        };

        for (const auto& env : kEnvelopes) {
            const u32 bi = reg.addBuilding(std::string("DP_") + env.id);
            auto& b = reg.buildings()[bi];
            const f32 yBase = -0.34f;
            const f32 totalH = std::max(2.6f, env.base - yBase);
            const int stories = (totalH > 4.6f) ? 2 : 1;
            const f32 storyH = totalH / static_cast<f32>(stories);
            const f32 wx0 = env.x0, wx1 = env.x1;
            const f32 wz0 = env.z0, wz1 = env.z1;

            reg.addSlabBay(b, bi, {wx0 + 0.08f, -0.82f, wz0 + 0.08f},
                           {wx1 - 0.08f, yBase - 0.04f, wz1 - 0.08f}, WallArchetype::ConcreteFootingSlab);

            for (int st = 0; st < stories; ++st) {
                const f32 y0 = yBase + static_cast<f32>(st) * storyH;
                const std::vector<WallOpening> noOps;
                reg.addWallBays(b, bi, {wx0, y0, wz1}, {wx1, y0, wz1}, storyH, {0, 0, 1},
                                WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noOps, false);
                reg.addWallBays(b, bi, {wx1, y0, wz0}, {wx0, y0, wz0}, storyH, {0, 0, -1},
                                WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noOps, false);
                reg.addWallBays(b, bi, {wx1, y0, wz1}, {wx1, y0, wz0}, storyH, {1, 0, 0},
                                WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noOps, true);
                reg.addWallBays(b, bi, {wx0, y0, wz0}, {wx0, y0, wz1}, storyH, {-1, 0, 0},
                                WallArchetype::WoodFrameExterior2x6, 0.022f, 0.140f, 0.013f, noOps, false);
            }
        }
    }

private:
    WorldProfile m_profile;
    RoadCorridor m_corridor;
};

} // namespace

void registerWorldModule() {
    WorldRegistry::instance().registerModule(std::make_unique<IslaVistaWorldModule>());
}

} // namespace aether::isla_vista
