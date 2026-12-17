#include "scene/simulature_forest/module.hpp"

#include "core/log.hpp"
#include "scene/gltf_loader.hpp"
#include "scene/material.hpp"
#include "scene/scene_pack.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <glm/gtc/constants.hpp>
#include <string_view>
#include <vector>

namespace aether::simulature_forest {

namespace {

struct BinaryHeightfield {
    u32 nx = 0u, ny = 0u;
    f32 x0 = -150.0f, x1 = 150.0f, y0 = -52.0f, y1 = 198.0f;
    std::vector<f32> z;
    bool loaded = false;

    bool loadFromFile(const std::filesystem::path& p) {
        std::ifstream f(p, std::ios::binary);
        if (!f.is_open()) return false;
        char magic[4] = {};
        f.read(magic, 4);
        if (std::memcmp(magic, "SV18", 4) != 0) return false;
        f.read(reinterpret_cast<char*>(&nx), sizeof(u32));
        f.read(reinterpret_cast<char*>(&ny), sizeof(u32));
        f.read(reinterpret_cast<char*>(&x0), sizeof(f32));
        f.read(reinterpret_cast<char*>(&x1), sizeof(f32));
        f.read(reinterpret_cast<char*>(&y0), sizeof(f32));
        f.read(reinterpret_cast<char*>(&y1), sizeof(f32));
        if (nx < 4u || ny < 4u || nx > 2048u || ny > 2048u) return false;
        z.resize(static_cast<std::size_t>(nx) * static_cast<std::size_t>(ny));
        f.read(reinterpret_cast<char*>(z.data()), static_cast<std::streamsize>(z.size() * sizeof(f32)));
        loaded = f.good();
        return loaded;
    }

    f32 sampleSim(f32 x, f32 y) const {
        const f32 fx = std::clamp((x - x0) / std::max(1e-4f, x1 - x0) * static_cast<f32>(nx - 1u), 0.0f, static_cast<f32>(nx - 1u) - 1e-4f);
        const f32 fy = std::clamp((y - y0) / std::max(1e-4f, y1 - y0) * static_cast<f32>(ny - 1u), 0.0f, static_cast<f32>(ny - 1u) - 1e-4f);
        const u32 ix = static_cast<u32>(fx);
        const u32 iy = static_cast<u32>(fy);
        const f32 wx = fx - static_cast<f32>(ix);
        const f32 wy = fy - static_cast<f32>(iy);
        const auto at = [&](u32 r, u32 c) -> f32 { return z[static_cast<std::size_t>(r) * nx + c]; };
        return (1.0f - wx) * (1.0f - wy) * at(iy, ix)
             + wx * (1.0f - wy) * at(iy, ix + 1u)
             + (1.0f - wx) * wy * at(iy + 1u, ix)
             + wx * wy * at(iy + 1u, ix + 1u);
    }
};

BinaryHeightfield g_heightfield{};
bool g_myceliumXRay = false;
MaterialGPU g_savedFloorMat{};
bool g_hasSavedFloorMat = false;

f32 creekCenterYSim(f32 x) {
    return -15.2f + 2.6f * std::sin(x * 0.085f) + 0.85f * std::cos(x * 0.18f + 0.4f);
}

f32 terrainHeightWorld(f32 x, f32 zWorld) {
    const f32 ySim = -zWorld;
    if (g_heightfield.loaded) {
        return g_heightfield.sampleSim(x, ySim);
    }
    f32 h = 0.55f * std::sin(x * 0.024f) * std::cos(ySim * 0.022f)
          + 0.32f * std::sin(x * 0.065f + 0.4f) * std::cos(ySim * 0.055f - 0.2f)
          + 0.14f * std::sin(x * 0.18f - ySim * 0.15f + 0.9f);
    if (ySim > 34.0f) {
        const f32 dy = ySim - 34.0f;
        h += 0.115f * std::pow(dy, 1.18f) + 2.35f * std::sin(x * 0.038f + 0.7f) * std::cos(ySim * 0.032f);
    }
    const f32 dc = std::abs(ySim - creekCenterYSim(x));
    if (dc < 7.5f) {
        h -= 0.86f * std::exp(-std::pow(dc / 2.45f, 2.35f));
    }
    return h;
}

std::filesystem::path resolveForestAsset(const char* relStr) {
    namespace fs = std::filesystem;
    const fs::path rel(relStr);
    const fs::path repoRoot = fs::path(AETHER_SHADER_DIR).parent_path();
    for (const auto& candidate : {rel, fs::path("..") / rel, repoRoot / rel}) {
        if (fs::is_regular_file(candidate)) {
            return fs::absolute(candidate).lexically_normal();
        }
    }
    return repoRoot / rel;
}

void setDetailTag(MaterialGPU& gpu, u32 tag) {
    gpu.gltfAuthored = (gpu.gltfAuthored & 0xFFFF00FFu) | ((tag & 0xFFu) << 8u);
}

} // namespace

bool isMyceliumXRayEnabled() {
    return g_myceliumXRay;
}

bool setMyceliumXRay(Scene& scene, bool enable) {
    if (scene.activeShowcase() != ShowcaseSceneId::SimulatureForest) return false;
    g_myceliumXRay = enable;

    const auto& meshes = scene.meshes();
    auto& mats = scene.materials();

    // Toggle YosemiteForestFloor between solid photoreal soil and crystal-clear ghostly subsurface cutaway!
    for (auto& m : mats) {
        if (m.name == "YosemiteForestFloor") {
            if (!g_hasSavedFloorMat) {
                g_savedFloorMat = m.gpu;
                g_hasSavedFloorMat = true;
            }
            if (enable) {
                // Start from a clean untextured MaterialGPU so soil albedo/normal textures don't muddy or scramble X-Ray rays!
                // Rich dark smoky earth-glass cutaway gives dramatic contrast behind glowing cyan/amber mycelium & roots!
                MaterialGPU xrayFloor{};
                xrayFloor.baseColor = glm::vec4(0.24f, 0.34f, 0.32f, 1.0f);
                xrayFloor.roughness = 0.05f;
                xrayFloor.metallic = 0.0f;
                xrayFloor.transmission = 0.88f;
                xrayFloor.ior = 1.015f;
                xrayFloor.absorptionSigma = glm::vec4(0.55f, 0.32f, 0.28f, 0.0f);
                m.gpu = xrayFloor;
            } else {
                m.gpu = g_savedFloorMat;
            }
        } else if (m.name == "MyceliumEcto" || m.name == "MyceliumNetwork") {
            if (enable) {
                m.gpu.baseColor = glm::vec4(0.10f, 0.90f, 1.00f, 1.0f);
                // Daylight-calibrated physical radiance (nits) so cyan ectomycorrhizal highways blaze under EV100 ~ 13.7!
                m.gpu.emissive = glm::vec4(0.06f, 0.88f, 1.00f, 42000.0f);
                m.gpu.roughness = 0.25f;
            } else {
                m.gpu.emissive = glm::vec4(0.0f);
            }
        } else if (m.name == "MyceliumSapro") {
            if (enable) {
                m.gpu.baseColor = glm::vec4(1.00f, 0.60f, 0.12f, 1.0f);
                // Daylight-calibrated physical radiance (nits) for golden-amber saprotrophic nurse-log hyphae!
                m.gpu.emissive = glm::vec4(1.00f, 0.54f, 0.06f, 34000.0f);
                m.gpu.roughness = 0.25f;
            } else {
                m.gpu.emissive = glm::vec4(0.0f);
            }
        } else if (m.name == "UndergroundRoots") {
            if (enable) {
                m.gpu.baseColor = glm::vec4(0.86f, 0.48f, 0.20f, 1.0f);
                m.gpu.emissive = glm::vec4(0.95f, 0.48f, 0.14f, 20000.0f);
                m.gpu.roughness = 0.65f;
            } else {
                m.gpu.emissive = glm::vec4(0.0f);
            }
        }
    }

    // Show/hide UndergroundRoots, dual-guild MyceliumEcto/MyceliumSapro, & ground-obscuring duff/grass!
    auto& reg = scene.registry();
    for (Entity e : reg.view<MeshRenderer>()) {
        auto& mr = reg.get<MeshRenderer>(e);
        if (mr.meshId >= meshes.size()) continue;
        const std::string& mname = meshes[mr.meshId].name;
        if (mname == "UndergroundRoots" || mname == "MyceliumEcto" || mname == "MyceliumSapro" || mname == "MyceliumNetwork") {
            mr.visible = enable;
            mr.primaryVisible = enable;
            mr.castShadows = false;
        } else if (mname.starts_with("FallenPineDuff_") || mname.starts_with("SierraMeadowGrass_")) {
            mr.visible = !enable;
            mr.primaryVisible = !enable;
        }
    }

    scene.bumpTopologyVersion();
    scene.markMaterialsDirty();
    AETHER_INFO("SimulatureForest", "Subsurface Mycelium & Root X-Ray Mode: %s", enable ? "ON" : "OFF");
    return true;
}

void load(Scene& scene) {
    g_myceliumXRay = false;
    g_hasSavedFloorMat = false;
    const auto hbinPath = resolveForestAsset("assets/simulature_forest/terrain_height.bin");
    if (g_heightfield.loadFromFile(hbinPath)) {
        AETHER_INFO("SimulatureForest", "Loaded millimeter-exact root-uplift heightfield (%ux%u) from %s",
                    g_heightfield.nx, g_heightfield.ny, hbinPath.string().c_str());
    } else {
        g_heightfield.loaded = false;
    }

    const auto glbPath = resolveForestAsset("assets/simulature_forest/yosemite_forest.glb");
    GltfImportOptions opt{};
    opt.authoredMaterialsOnly = true;
    opt.autoPlayAnimations = false;
    if (!std::filesystem::is_regular_file(glbPath) ||
        !loadGltfScene(glbPath.string(), scene, glm::vec3(0.0f), 1.0f, opt)) {
        AETHER_ERROR("SimulatureForest",
                     "Missing or invalid Simulature v18 Yosemite GLB at %s. Run export_simulature_forest_glb.py.",
                     glbPath.string().c_str());
        return;
    }

    // Bind native ray-traced Yosemite Alpine Creek water, whitewater foam, 3-species foliage, moss, wildflowers & mushrooms!
    u32 backlitCount = 0u;
    for (auto& entry : scene.materials()) {
        const std::string_view name(entry.name);
        if (name == "YosemiteAlpineCreek") {
            MaterialEntry water = materials::makeWater(entry.name);
            // Crystal-clear tumbling cold Sierra snowmelt mountain stream: bright refractive cobbles + crisp alpine riffles!
            water.gpu.baseColor = glm::vec4(0.94f, 0.98f, 0.99f, 1.0f);
            water.gpu.roughness = 0.012f;
            water.gpu.ior = 1.333f;
            water.gpu.transmission = 1.0f;
            water.gpu.absorptionSigma = glm::vec4(0.34f, 0.12f, 0.09f, 0.0f);
            water.gpu.proceduralScale = 4.2f;
            water.gpu.normalStrength = 0.28f;
            entry.gpu = water.gpu;
        } else if (name == "YosemiteCreekFoam") {
            entry.gpu.baseColor = glm::vec4(0.92f, 0.96f, 0.98f, 0.72f);
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.36f;
            entry.gpu.gltfAlphaMode = 2u;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "PonderosaNeedles" || name == "IncenseCedarFoliage") {
            entry.gpu.flags = 0.25f;
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.50f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "BlackOakFoliage") {
            entry.gpu.flags = 0.30f; // Warm backlit deciduous California Black Oak leaves!
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.46f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "SierraMeadowGrass" || name == "RiparianSedge") {
            entry.gpu.flags = 0.28f;
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = (name == "RiparianSedge") ? 0.56f : 0.68f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "YosemiteBrackenFern") {
            entry.gpu.flags = 0.30f;
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.58f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "SierraManzanita") {
            entry.gpu.flags = 0.25f;
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.62f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "ForestMossCushion") {
            entry.gpu.flags = 0.16f; // Velvety soft forest-floor moss pillows
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.92f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "SierraWildflowers") {
            entry.gpu.flags = 0.38f;
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.48f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "EmergentMushrooms") {
            entry.gpu.flags = 0.14f; // Subtle organic waxy mushroom cap scattering
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.58f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "PonderosaJigsawBark" || name == "IncenseCedarBark" || name == "BlackOakBark") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.92f;
            entry.gpu.normalStrength = 1.35f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "YosemiteCedarTimber") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.88f;
            entry.gpu.normalStrength = 1.15f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "YosemiteForestFloor") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.94f;
            entry.gpu.normalStrength = 1.25f;
            setDetailTag(entry.gpu, 0u);
            g_savedFloorMat = entry.gpu;
            g_hasSavedFloorMat = true;
        } else if (name == "FallenPineDuff") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.90f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "SierraGranite") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.86f;
            entry.gpu.normalStrength = 1.40f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "PonderosaLimbBark" || name == "SierraDeadwood" || name == "PonderosaPineCones") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = std::clamp(entry.gpu.roughness, 0.78f, 0.92f);
            setDetailTag(entry.gpu, 0u);
        } else if (name == "UndergroundRoots" || name == "MyceliumEcto" || name == "MyceliumSapro" || name == "MyceliumNetwork") {
            entry.gpu.emissive = glm::vec4(0.0f);
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.55f;
        }
    }

    // Hide subterranean 3D roots & mycelium cleanly by default (press M or daemon `xray 1` to reveal!)
    const auto& meshes = scene.meshes();
    for (Entity e : scene.registry().view<MeshRenderer>()) {
        auto& mr = scene.registry().get<MeshRenderer>(e);
        if (mr.meshId < meshes.size()) {
            const std::string& mname = meshes[mr.meshId].name;
            if (mname == "UndergroundRoots" || mname == "MyceliumEcto" || mname == "MyceliumSapro" || mname == "MyceliumNetwork") {
                mr.visible = false;
                mr.primaryVisible = false;
                mr.castShadows = false;
            }
        }
    }

    SceneEnvironment env{};
    applyOutdoorTimeOfDayPreset(env, 0);
    env.allowTimeOfDayCycle = true;
    env.timeOfDayPreset = 0;

    env.defaultFStop = 8.0f;
    env.defaultShutterInv = 250.0f;
    env.defaultISO = 100.0f;
    env.defaultColorGrading = true;
    env.defaultColorContrast = 1.05f;
    env.defaultColorSaturation = 0.98f;
    env.defaultBloomStrength = 0.010f;
    env.interactiveRenderScale = 0.67f;

    auto atGround = [](f32 x, f32 z, f32 eyeH) -> glm::vec3 {
        return glm::vec3(x, terrainHeightWorld(x, z) + eyeH, z);
    };

    env.cameraPresets = {
        {"01 Meadow Camp, Campfire & Vehicles",   atGround( 0.6f, 39.2f, 2.25f),  atGround( 1.2f,  6.0f, 4.4f),  22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"02 Rocky Alpine Stream & Cedar Bridge", atGround(-5.6f, 19.6f, 1.45f),  atGround( 4.2f, 13.0f, 1.2f),  24.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"03 Inside Forest — 3-Species Canopy",   atGround(-10.5f, 14.5f, 2.05f), atGround( 4.5f,-14.0f, 6.8f),  22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"04 Mossy Gnarled Roots & Mushrooms",    atGround(-9.2f, -0.6f, 1.35f),  atGround(-11.8f,-4.4f, 0.80f), 30.0f,  5.6f, 0.0f, 0.0f, 20.25f},
        {"05 Crown Shyness — Looking Up",         atGround(-4.2f,-10.5f, 1.80f),  atGround(-4.0f,-11.2f, 26.0f), 14.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"06 Pure-Physics Jigsaw Bark Macro",     atGround(-10.1f,-2.7f, 1.65f),  atGround(-11.8f,-4.4f, 1.75f), 45.0f,  5.6f, 0.0f, 0.0f, 20.25f},
        {"07 Subsurface Mycelium Overlook (M)",   atGround( 0.0f, 22.0f, 16.0f),  atGround( 0.0f, -6.0f, -0.8f), 22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
    };

    const auto& first = env.cameraPresets.front();
    const glm::vec3 dir = glm::normalize(first.target - first.position);
    env.defaultCamPos = first.position;
    env.defaultOrbitTarget = first.target;
    env.defaultYawDeg = glm::degrees(std::atan2(dir.z, dir.x));
    env.defaultPitchDeg = glm::degrees(std::asin(std::clamp(dir.y, -0.99f, 0.99f)));
    env.defaultFocalMm = first.focalMm;
    env.defaultSensorHeightMm = first.sensorHeightMm;
    env.defaultFocusDist = glm::length(first.target - first.position);

    env.hasPlayerSpawn = true;
    env.playerSpawnPos = atGround(0.8f, 33.4f, 0.08f);
    env.playerSpawnYawRad = glm::pi<f32>();

    env.vehicleSpawns = {
        {2u, atGround( 0.9f, 26.8f, 0.0f), 3.02f},
        {0u, atGround(-4.2f, 28.6f, 0.0f), 3.35f},
        {1u, atGround( 5.8f, 28.4f, 0.0f), 2.78f},
    };

    const glm::vec3 campPos = atGround(-1.5f, 30.8f, 0.0f);
    env.campfireSpawns.push_back({campPos, 8200.0f});
    scene.spawnCampfireRingFixture(campPos, 8200.0f);

    scene.environment() = std::move(env);
    AETHER_INFO("SimulatureForest",
                "Loaded Simulature v18 Unified Ecological Yosemite Forest (%zu meshes, %u backlit mats, 3-species trees + root uplift + rocky stream + 3D mycelium X-Ray [M])",
                scene.meshes().size(), backlitCount);
}

} // namespace aether::simulature_forest
