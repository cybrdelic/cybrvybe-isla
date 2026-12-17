#include "scene/simulature_forest/module.hpp"

#include "core/log.hpp"
#include "scene/gltf_loader.hpp"
#include "scene/material.hpp"
#include "scene/scene_pack.hpp"

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <glm/gtc/constants.hpp>
#include <string_view>

namespace aether::simulature_forest {

namespace {

f32 creekCenterYSim(f32 x) {
    return -15.2f + 2.6f * std::sin(x * 0.085f) + 0.85f * std::cos(x * 0.18f + 0.4f);
}

f32 trailCenterXSim(f32 ySim) {
    if (ySim <= -15.0f) {
        const f32 t = std::clamp((ySim + 36.0f) / 21.0f, 0.0f, 1.0f);
        const f32 s = t * t * (3.0f - 2.0f * t);
        return 0.65f + 1.15f * s;
    }
    if (ySim <= 2.0f) {
        const f32 t = (ySim + 15.0f) / 17.0f;
        const f32 s = t * t * (3.0f - 2.0f * t);
        return 1.80f + 0.85f * s;
    }
    return 2.65f + 4.8f * std::sin((ySim - 2.0f) * 0.052f);
}

// Exact Yosemite watershed + alpine creek terrain height matching export_simulature_forest_glb.py (Y-up inputs X, Z -> returns Y).
f32 terrainHeightWorld(f32 x, f32 zWorld) {
    const f32 ySim = -zWorld;
    f32 h = 0.55f * std::sin(x * 0.024f) * std::cos(ySim * 0.022f)
          + 0.32f * std::sin(x * 0.065f + 0.4f) * std::cos(ySim * 0.055f - 0.2f)
          + 0.14f * std::sin(x * 0.18f - ySim * 0.15f + 0.9f);
    if (ySim > 36.0f) {
        const f32 dy = ySim - 36.0f;
        h += 0.12f * std::pow(dy, 1.18f) + 2.4f * std::sin(x * 0.038f + 0.7f) * std::cos(ySim * 0.032f);
    }
    const f32 dc = std::abs(ySim - creekCenterYSim(x));
    if (dc < 7.5f && ySim < -7.0f) {
        h -= 0.72f * std::exp(-std::pow(dc / 2.55f, 2.2f));
    }
    const f32 dt = std::abs(x - trailCenterXSim(ySim));
    if (dt < 3.6f && ySim >= -38.0f && ySim <= 70.0f) {
        const f32 tr = std::exp(-std::pow(dt / 2.2f, 2.4f));
        const f32 rut = std::exp(-std::pow(std::abs(dt - 0.82f) / 0.34f, 2.0f));
        h -= 0.028f * tr * rut;
    }
    return h;
}

std::filesystem::path resolveForestGlb() {
    namespace fs = std::filesystem;
    const fs::path rel("assets/simulature_forest/yosemite_forest.glb");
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

void load(Scene& scene) {
    const auto glbPath = resolveForestGlb();
    GltfImportOptions opt{};
    opt.authoredMaterialsOnly = true;
    opt.autoPlayAnimations = false;
    if (!std::filesystem::is_regular_file(glbPath) ||
        !loadGltfScene(glbPath.string(), scene, glm::vec3(0.0f), 1.0f, opt)) {
        AETHER_ERROR("SimulatureForest",
                     "Missing or invalid Simulature v17 Yosemite GLB at %s. Run export_simulature_forest_glb.py.",
                     glbPath.string().c_str());
        return;
    }

    // Bind native ray-traced Yosemite Alpine Creek water + backlit translucent foliage & wildflowers!
    u32 backlitCount = 0u;
    for (auto& entry : scene.materials()) {
        const std::string_view name(entry.name);
        if (name == "YosemiteAlpineCreek") {
            MaterialEntry water = materials::makeWater(entry.name);
            // Crystal-clear cold Sierra snowmelt creek: mirror pine/sky reflections + turquoise-amber cobble refraction!
            water.gpu.baseColor = glm::vec4(0.92f, 0.98f, 0.99f, 1.0f);
            water.gpu.roughness = 0.016f;
            water.gpu.ior = 1.333f;
            water.gpu.transmission = 1.0f;
            water.gpu.absorptionSigma = glm::vec4(0.62f, 0.22f, 0.16f, 0.0f);
            water.gpu.proceduralScale = 2.6f;
            water.gpu.normalStrength = 0.16f;
            entry.gpu = water.gpu;
        } else if (name == "PonderosaNeedles") {
            entry.gpu.flags = 0.25f; // Physical backlit pine-needle chlorophyll scattering in bsdf.glsl
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.50f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "SierraMeadowGrass") {
            entry.gpu.flags = 0.28f; // Warm golden-wheat / dry Sierra meadow grass translucency (preserves yellow grass patches!)
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.68f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "YosemiteBrackenFern") {
            entry.gpu.flags = 0.30f; // Translucent backlit green bracken fern fronds
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.60f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "SierraManzanita") {
            entry.gpu.flags = 0.25f; // Backlit evergreen Sierra Manzanita / Bear-Clover understory leaves!
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.64f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "SierraWildflowers") {
            entry.gpu.flags = 0.38f;
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.48f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "PonderosaJigsawBark") {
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
        } else if (name == "FallenPineDuff") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.90f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "SierraGranite") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.88f;
            entry.gpu.normalStrength = 1.40f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "PonderosaLimbBark" || name == "SierraDeadwood" || name == "PonderosaPineCones") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = std::clamp(entry.gpu.roughness, 0.76f, 0.90f);
            setDetailTag(entry.gpu, 0u);
        }
    }

    SceneEnvironment env{};
    // Apply Golden Morning Yosemite atmosphere (crisp high-Sierra cobalt sky, razor-sharp foreground, golden god rays!)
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

    // 7 Curated Yosemite Valley Hero Camera Presets
    env.cameraPresets = {
        {"01 Meadow Camp, Campfire & Vehicles",   atGround( 0.6f, 39.2f, 2.25f),  atGround( 1.2f,  6.0f, 4.4f),  22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"02 Alpine Creek & Timber Log Bridge",   atGround(-5.2f, 19.8f, 1.35f),  atGround( 3.8f, 12.2f, 1.4f),  24.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"03 Inside Forest — Golden God Rays",    atGround(-10.5f, 16.5f, 2.05f), atGround( 4.5f,-16.0f, 7.6f),  22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"04 Deep Grove — Trail & Light Shafts",  atGround( 2.4f, -3.5f, 2.05f),  atGround(11.8f,-22.0f, 8.0f),  21.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"05 Crown Shyness — Looking Up",         atGround(-4.2f,-12.5f, 1.80f),  atGround(-4.0f,-13.2f, 28.0f), 14.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"06 Mother Tree — Jigsaw Bark Closeup",  atGround(-3.4f,  5.0f, 1.75f),  atGround(-0.12f,-0.33f, 2.0f), 30.0f,  5.6f, 0.0f, 0.0f, 20.25f},
        {"07 Yosemite Valley Overlook",           atGround( 8.5f, 24.0f, 38.0f),  atGround( 0.5f,-24.0f, 14.0f), 24.0f, 11.0f, 0.0f, 0.0f, 20.25f},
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

    // Declarative Gameplay Manifest — shared engine walking + 240 Hz driving + campfire activate automatically!
    env.hasPlayerSpawn = true;
    env.playerSpawnPos = atGround(0.8f, 33.4f, 0.08f);
    env.playerSpawnYawRad = glm::pi<f32>(); // Facing -Z straight toward Willys MB Jeep, Timber Bridge & Forest Trail!

    // Drivable Fleet parked at the meadow trailhead ready to cross the Timber Log Bridge into the Ponderosa cathedral!
    env.vehicleSpawns = {
        {2u, atGround( 0.9f, 26.8f, 0.0f), 3.02f}, // 1944 Willys MB 4x4 (centered on trailhead facing timber bridge!)
        {0u, atGround(-4.2f, 28.6f, 0.0f), 3.35f}, // Toyota Supra 2JZ-GTE (left meadow flank, crimson clearcoat)
        {1u, atGround( 5.8f, 28.4f, 0.0f), 2.78f}, // Toyota RAV4 4WD (right trail flank, pearl white)
    };

    // Authentic Ground-Level Yosemite River-Stone Campfire Ring (3D Navier-Stokes fire + glowing coals + warm firelight!)
    const glm::vec3 campPos = atGround(-1.5f, 30.8f, 0.0f);
    env.campfireSpawns.push_back({campPos, 8200.0f});
    scene.spawnCampfireRingFixture(campPos, 8200.0f);

    scene.environment() = std::move(env);
    AETHER_INFO("SimulatureForest",
                "Loaded Simulature v17 MEGACOOK Yosemite Forest (%zu meshes, %u backlit mats, alpine creek + timber bridge + campfire + %zu drivable vehicles)",
                scene.meshes().size(), backlitCount, scene.environment().vehicleSpawns.size());
}

} // namespace aether::simulature_forest
