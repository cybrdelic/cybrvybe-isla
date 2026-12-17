#include "scene/simulature_forest/module.hpp"

#include "core/log.hpp"
#include "scene/gltf_loader.hpp"

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <glm/gtc/constants.hpp>
#include <string_view>

namespace aether::simulature_forest {

namespace {

// Exact Sierra watershed ground height matching Simulature v17 (inputs in Y-up world X, Z -> returns Y).
f32 terrainHeightWorld(f32 x, f32 zWorld) {
    const f32 ySim = -zWorld;
    f32 h = 0.55f * std::sin(x * 0.024f) * std::cos(ySim * 0.022f)
          + 0.32f * std::sin(x * 0.065f + 0.4f) * std::cos(ySim * 0.055f - 0.2f)
          + 0.14f * std::sin(x * 0.18f - ySim * 0.15f + 0.9f);
    if (ySim > 36.0f) {
        const f32 dy = ySim - 36.0f;
        h += 0.12f * std::pow(dy, 1.18f) + 2.4f * std::sin(x * 0.038f + 0.7f) * std::cos(ySim * 0.032f);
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

    // Calibrate Simulature v17 botanical PBR & backlit thin-leaf translucency for Vulkan RT.
    u32 backlitCount = 0u;
    for (auto& entry : scene.materials()) {
        const std::string_view name(entry.name);
        if (name == "PonderosaNeedles") {
            entry.gpu.flags = 0.25f; // Physical backlit pine-needle scattering in bsdf.glsl
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.56f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "SierraMeadowGrass" || name == "YosemiteBrackenFern") {
            entry.gpu.flags = 0.30f; // Translucent backlit meadow grass & woodland bracken fronds
            entry.gpu.transmission = 0.0f;
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.54f;
            setDetailTag(entry.gpu, 7u);
            ++backlitCount;
        } else if (name == "PonderosaJigsawBark") {
            // Preserve embedded Simulature v17 2048^2 3,800-flake jigsaw bark PBR maps with dry matte cork roughness
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.88f;
            entry.gpu.normalStrength = 1.45f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "YosemiteForestFloor") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.88f;
            entry.gpu.normalStrength = 1.35f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "SierraGranite") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = 0.78f;
            entry.gpu.normalStrength = 1.30f;
            setDetailTag(entry.gpu, 0u);
        } else if (name == "PonderosaLimbBark" || name == "SierraDeadwood" || name == "PonderosaPineCones") {
            entry.gpu.metallic = 0.0f;
            entry.gpu.roughness = std::clamp(entry.gpu.roughness, 0.76f, 0.90f);
            setDetailTag(entry.gpu, 0u);
        }
    }

    SceneEnvironment env{};

    // Low golden-hour Yosemite sun shining back-raking THROUGH the 28m Ponderosa watershed toward the meadow clearing!
    // Forest extends along -Z (z in [0..-158m]); sun from (+X, low +Y, -Z) carves dramatic real-time volumetric god rays!
    env.sunDir = glm::normalize(glm::vec3(0.46f, 0.27f, -0.85f));
    env.sunIntensity = 135000.0f;
    env.sunColor = glm::vec3(1.00f, 0.88f, 0.70f);
    env.skyTurbidity = 2.4f;
    env.skyExposure = 0.88f;
    env.cloudCover = 0.26f;
    env.cloudScale = 1.25f;
    env.cloudOpacity = 0.70f;

    // Built-in Froxel Volumetric Forest Morning Mist & Mie Forward-Scattering God Rays
    env.fogDensity = 0.0085f;
    env.fogHeightFalloff = 0.065f;
    env.godRayStrength = 1.45f;
    env.hgG = 0.84f;

    // Physical Sunny-Golden-Hour Exposure & Warm Filmic Grade
    env.defaultFStop = 8.0f;
    env.defaultShutterInv = 250.0f;
    env.defaultISO = 100.0f;
    env.exposureEV100 = 13.97f;
    env.defaultExpComp = 1.35f;
    env.defaultColorGrading = true;
    env.defaultColorContrast = 1.04f;
    env.defaultColorSaturation = 1.06f;
    env.defaultBloomStrength = 0.012f;
    env.interactiveRenderScale = 0.67f;

    // Curated Yosemite Camera Presets (all terrain-aware, Y-up!)
    auto atGround = [](f32 x, f32 z, f32 eyeH) -> glm::vec3 {
        return glm::vec3(x, terrainHeightWorld(x, z) + eyeH, z);
    };
    env.cameraPresets = {
        {"01 Yosemite Meadow & Vehicles",  atGround( 0.8f, 39.6f, 2.15f),  atGround( 0.8f,  6.0f, 5.2f),  22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"02 Inside Forest — God Rays",    atGround(-10.5f, 17.5f, 1.95f), atGround( 4.5f,-16.0f, 7.6f),  22.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"03 Deep Grove — Light Shafts",   atGround( 2.4f, -3.5f, 2.05f),  atGround(11.8f,-22.0f, 8.0f),  21.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"04 Crown Shyness — Looking Up",  atGround(-4.2f,-12.5f, 1.80f),  atGround(-4.0f,-13.2f, 28.0f), 14.0f,  8.0f, 0.0f, 0.0f, 20.25f},
        {"05 Mother Tree Jigsaw Bark",     atGround(-3.4f,  5.0f, 1.75f),  atGround(-0.12f,-0.33f, 2.0f), 30.0f,  5.6f, 0.0f, 0.0f, 20.25f},
        {"06 Elevated Canopy Overlook",    atGround( 8.0f, 20.0f, 40.5f),  atGround( 0.5f,-14.0f, 14.5f), 24.0f, 11.0f, 0.0f, 0.0f, 20.25f},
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

    // Declarative Gameplay Manifest — shared engine walking + 240 Hz driving mechanics activate automatically!
    env.hasPlayerSpawn = true;
    env.playerSpawnPos = atGround(0.8f, 33.6f, 0.08f);
    env.playerSpawnYawRad = glm::pi<f32>(); // Facing -Z straight into the Ponderosa trail!

    // Drivable Fleet parked in the sunlit Yosemite meadow clearing (ZERO copied vehicle mechanics!)
    env.vehicleSpawns = {
        {2u, atGround( 0.8f, 27.2f, 0.0f), 3.04f}, // 1944 Willys MB 4x4 (center hero facing into the Ponderosa cathedral!)
        {0u, atGround(-4.0f, 28.8f, 0.0f), 3.34f}, // Toyota Supra 2JZ-GTE (left meadow flank, crimson clearcoat)
        {1u, atGround( 5.6f, 28.6f, 0.0f), 2.80f}, // Toyota RAV4 4WD (right trail flank, pearl white)
    };

    scene.environment() = std::move(env);
    AETHER_INFO("SimulatureForest",
                "Loaded Simulature v17 Ecological Yosemite Forest (%zu meshes, %u backlit foliage mats, %zu drivable vehicles)",
                scene.meshes().size(), backlitCount, scene.environment().vehicleSpawns.size());
}

} // namespace aether::simulature_forest
