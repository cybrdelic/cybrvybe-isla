#include "scene/isla_vista/module.hpp"
#include "scene/isla_vista/breeze.hpp"
#include "scene/isla_vista/world_upgrade.hpp"
#include "scene/gltf_loader.hpp"
#include "core/log.hpp"
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <string_view>

namespace aether::isla_vista {

namespace {
std::filesystem::path selected;
bool bypassCooked = false;
}
void selectRoot(const std::filesystem::path& folder, bool refreshTextures) {
    selected = folder;
    bypassCooked = refreshTextures;
}
std::filesystem::path assetRoot() {
    if (!selected.empty()) return selected;
    namespace fs = std::filesystem;
    const fs::path folder("assets/isla_vista");
    fs::path root = fs::path(AETHER_SHADER_DIR).parent_path() / folder;
    for (const auto& path : {folder, fs::path("..") / folder, root}) {
        if (fs::is_regular_file(path / "block.gltf")) { root = path; break; }
    }
    return fs::absolute(root).lexically_normal();
}

CameraPreset afternoon() {
    return {"6570 Afternoon", {88.94f,2.17f,31.61f}, {90.40f,2.85f,19.75f}, 19.15f,11.f,0.f,0.f,20.25f};
}

void load(Scene& scene) {
    namespace fs = std::filesystem;
    auto root = assetRoot();
    std::ifstream file(root / "cameras.txt");
    SceneEnvironment env{};
    CameraPreset shot;
    auto& p = shot.position;
    auto& t = shot.target;
    while (file >> std::quoted(shot.name) >> p.x >> p.y >> p.z >> t.x >> t.y >> t.z >> shot.focalMm >> shot.rollDeg) {
        if (glm::length(t - p) < 0.01f || !(shot.focalMm > 0)) continue;
        shot.sensorHeightMm = 20.25f;
        shot.fStop = 11.0f;
        env.cameraPresets.push_back(shot);
    }
    GltfImportOptions options{};
    options.authoredMaterialsOnly = true;
    options.bypassCooked = bypassCooked;
    // A texture-only edit also invalidates the pack across Studio restarts.
    std::error_code ec;
    const auto cooked = fs::last_write_time(root / "block.gltf.authored.aether", ec);
    if (!ec && !options.bypassCooked) {
        for (fs::directory_iterator it(root / "maps", ec), end; !ec && it != end; it.increment(ec)) {
            if (it->last_write_time(ec) > cooked) { options.bypassCooked = true; break; }
        }
    }
    options.autoPlayAnimations = false;
    if (env.cameraPresets.empty() || !loadGltfScene((root / "block.gltf").string(), scene, glm::vec3(0), 1.0f, options)) {
        AETHER_ERROR("Isla Vista", "Missing or invalid Del Playa export in %s. Run the module exporter.", root.string().c_str());
        return;
    }
    const auto& first = env.cameraPresets.front();
    // Authored glTF bypasses the loader's heuristic foliage classification.
    // Set thin diffuse backscatter only for known leaf tissues, after both
    // fresh and cooked loads. Keep bark, pots and architectural glass separate.
    size_t leaves = 0;
    auto desatColor = [](glm::vec4& c, float satKeep, float scale) {
        const float y = 0.2126f * c.r + 0.7152f * c.g + 0.0722f * c.b;
        c.r = (y + (c.r - y) * satKeep) * scale;
        c.g = (y + (c.g - y) * satKeep) * scale;
        c.b = (y + (c.b - y) * satKeep) * scale;
    };
    auto setDetailTag = [](MaterialGPU& gpu, u32 tag) {
        gpu.gltfAuthored = (gpu.gltfAuthored & 0xFFFF00FFu) | ((tag & 0xFFu) << 8u);
    };
    // Match the material set as a unit, including roughness and normal maps.
    auto reference=[&](std::string_view key){
        for(auto& m:scene.materials()) if(m.name==key) return &m;
        return static_cast<MaterialEntry*>(nullptr);
    };
    // Only the four surveyed cast paving mixes use this finish. Concrete.001
    // is the frame and sash material in block.gltf, not a sidewalk.
    auto pavingMix=[](std::string_view n){return n.size()==6 && n.starts_with("Cast ") && n[5]>='0' && n[5]<='3';};
    auto broom=reference("6570 broom"),rolled=reference("6570 rolled");
    for(auto& entry:scene.materials()){
        std::string_view n(entry.name);
        if(broom && (pavingMix(n) || n=="Walk" || n=="Concrete")) entry.gpu=broom->gpu;
        if(rolled && (n=="Kerb" || n=="Drain pan")) entry.gpu=rolled->gpu;
    }
    for (auto& entry : scene.materials()) {
        const std::string_view name(entry.name);
        float back = 0.f;
        if (name == "Tiller straw" || name == "Tiller moss") back = 0.13f;
        else if (name.substr(0, 7) == "Tiller " || name == "Fescue" || name == "6570 lawn" ||
                 name == "Sedge" || name == "Oat" || name == "Oxalis") back = 0.24f;
        else if (name == "6570 canopy" || name == "6570 spear" || name == "6570 spring" ||
                 name == "6570 backlit" || name == "Frond" || name == "Sun leaf" ||
                 name == "New leaf" || name == "Lanceolate") back = 0.20f;
        else if (name == "6570 wax" || name == "6570 tip" || name == "6570 shade" ||
                 name == "Myrtle" || name == "Salt sage" || name == "Sheath" ||
                 name == "Wax" || name == "Sage" || name == "Lime tip") back = 0.16f;
        if (back != 0.f) {
            entry.gpu.flags = back;
            entry.gpu.transmission = 0.f;
            setDetailTag(entry.gpu, 7u);
            ++leaves;
        }
        // Physical coastal surface micro-relief, earthy chlorophyll calibration & weathering tags (zero extra RT rays).
        if (name == "Iron" ||
            name == "Galv" || name == "Galvanized" || name == "Zinc" || name == "Aluminium" || name == "Aluminium.001" ||
            name == "Stainless" || name == "Stainless.001" || name == "IV70 track" || name == "IV70 flashing" ||
            name == "Bronze drip" || name == "Brass" || name == "Verdigris" || name == "Anodized white") {
            // Oxidized cast-iron manholes, galvanized flashing, window tracks & weathered coastal metal (Tag 15)
            const bool isCast = name == "Iron";
            if (isCast) {
                entry.gpu.metallic = std::max(entry.gpu.metallic, 0.22f);
                entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.72f, 0.44f, 0.74f);
            } else {
                entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.84f, 0.39f, 0.68f);
            }
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.55f);
            setDetailTag(entry.gpu, 15u);
        } else if (name == "Dark cane" || name == "Honey cane" || name == "Split cane" || name == "Deck chair") {
            // Woven rattan / wicker patio furniture with warm coastal cane relief & crevice AO (Tag 16)
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.84f, 0.48f, 0.78f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.65f);
            setDetailTag(entry.gpu, 16u);
        } else if (name == "6570 enamel" || name == "Enamel" || name == "Enamel.001" ||
            name == "White drip" || name == "Toprail" || name == "Linen white slat" || name == "Surf white" ||
            name == "IV70 satin") {
            // Floor painted wood/enamel at 0.39 to preserve crisp satin sun highlights without launching mirror spec RT rays on pickets.
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.76f, 0.39f, 0.54f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.25f);
            setDetailTag(entry.gpu, 3u);
        } else if (name == "6570 wax" || name == "6570 tip" || name == "6570 shade" ||
                   name == "6570 canopy" || name == "6570 spear" || name == "6570 spring" ||
                   name == "6570 backlit" || name == "Frond" || name == "Wax" ||
                   name == "Myrtle" || name == "Sage" || name == "Lime tip" ||
                   name == "New leaf" || name == "Lanceolate" || name == "Summer") {
            // Natural California coastal emerald/olive chlorophyll; floor roughness at 0.39 to keep waxy sun glints with zero extra spec RT rays.
            const bool isPalmFrond = (name == "6570 canopy" || name == "6570 spear" || name == "6570 spring" ||
                                      name == "6570 backlit" || name == "Frond");
            if (isPalmFrond) {
                entry.gpu.baseColor.r *= 1.02f;
                entry.gpu.baseColor.g *= 1.14f;
                entry.gpu.baseColor.b *= 0.86f;
            } else {
                const bool brightTip = (name == "6570 tip" || name == "Lime tip");
                desatColor(entry.gpu.baseColor, brightTip ? 0.88f : 0.94f, brightTip ? 0.92f : 0.98f);
            }
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.78f, 0.39f, 0.62f);
            entry.gpu.normalStrength = std::clamp(entry.gpu.normalStrength * 1.35f, 0.75f, 1.65f);
            setDetailTag(entry.gpu, 7u);
        } else if (name.substr(0, 7) == "Tiller " || name == "Fescue" || name == "6570 lawn" ||
                   name == "Lawn" || name == "Lawn turf" || name == "Dune grass" ||
                   name == "Sedge" || name == "Oat" || name == "Oxalis") {
            // Vibrant warm sunlit California coastal lawn turf matching reference.jpg luminance & green-gold saturation.
            if (name == "Lawn turf") {
                entry.gpu.baseColor.r *= 0.94f;
                entry.gpu.baseColor.g *= 1.42f;
                entry.gpu.baseColor.b *= 0.66f;
            } else if (name == "Tiller lime" || name == "Lawn") {
                entry.gpu.baseColor.r *= 1.04f;
                entry.gpu.baseColor.g *= 1.34f;
                entry.gpu.baseColor.b *= 0.66f;
            } else if (name == "Tiller straw") {
                entry.gpu.baseColor.r *= 1.08f;
                entry.gpu.baseColor.g *= 1.18f;
                entry.gpu.baseColor.b *= 0.78f;
            } else {
                entry.gpu.baseColor.r *= 1.22f;
                entry.gpu.baseColor.g *= 1.72f;
                entry.gpu.baseColor.b *= 0.64f;
            }
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.86f, 0.44f, 0.82f);
            setDetailTag(entry.gpu, 12u);
        } else if (pavingMix(name) || name == "Drain pan" || name == "6570 broom" || name == "6570 rolled" || name == "Kerb" ||
                   name == "Concrete" || name == "Wheel stop" || name == "Walk") {
            entry.gpu.metallic=0.f;
            // Sun-weathered dusty cool-grey coastal concrete & curbs (curb-lip bevel wear + gutter runoff in Tag 1).
            entry.gpu.baseColor.r *= 0.84f;
            entry.gpu.baseColor.g *= 0.84f;
            entry.gpu.baseColor.b *= 0.88f;
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.88f, 0.52f, 0.92f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.95f);
            setDetailTag(entry.gpu, 1u);
        } else if (name == "6570 asphalt" || name == "6570 repair" || name == "Cold patch" ||
                   name == "Chip seal" || name == "Court tar" ||
                   name == "course" || name == "split" || name == "dust") {
            // Neutral cool sun-faded charcoal-slate Del Playa asphalt & seam-suppressed curb repair patches.
            const bool isRepair = (name == "6570 repair" || name == "Cold patch");
            entry.gpu.baseColor.r *= isRepair ? 0.56f : 0.90f;
            entry.gpu.baseColor.g *= isRepair ? 0.58f : 0.92f;
            entry.gpu.baseColor.b *= isRepair ? 0.63f : 0.98f;
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.84f, 0.46f, 0.90f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 2.00f);
            setDetailTag(entry.gpu, 4u);
        } else if (name == "6570 ochre" || name == "Render / White render" ||
                   name == "White render" || name == "Rear white" ||
                   name.substr(0, 9) == "Render / " ||
                   name == "IV70 shell" || name == "IV70 return" || name == "IV70 soffit" || name == "IV70 chalk" ||
                   name == "Lime" || name == "Pumice") {
            // Sun-bleached chalky California sand-peach & coastal block plaster.
            if (name == "6570 ochre") {
                entry.gpu.baseColor.r *= 0.99f;
                entry.gpu.baseColor.g *= 0.98f;
                entry.gpu.baseColor.b *= 1.01f;
            }
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.92f, 0.58f, 0.95f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.60f);
            setDetailTag(entry.gpu, 2u);
        } else if (name.substr(0, 10) == "6570 cedar" || name == "Shingle" || name == "Shake") {
            // Rich weathered golden-umber & taupe coastal cedar shakes (matches reference.jpg depth instead of pale pastel).
            if (name.substr(0, 10) == "6570 cedar") {
                desatColor(entry.gpu.baseColor, 0.94f, 0.74f);
                entry.gpu.baseColor.r *= 1.04f;
                entry.gpu.baseColor.g *= 0.96f;
                entry.gpu.baseColor.b *= 0.84f;
            }
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.88f, 0.54f, 0.94f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.75f);
            setDetailTag(entry.gpu, 9u);
        } else if (name.substr(0, 5) == "Roof ") {
            // Flat / low-slope mineral membrane coastal roofs (unified Tag 21 — NEVER cedar-shake Tag 9!)
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.92f, 0.62f, 0.96f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.35f);
            setDetailTag(entry.gpu, 21u);
        } else if (name.substr(0, 8) == "Palm 70 " || name == "Palm fibre" || name == "Bark" || name == "Plane bark" ||
                   name == "Cedar" || name == "Cedar.001" || name == "Heartwood" || name == "Oak" ||
                   name == "Ash heart" || name == "Ash deck" || name == "Chalk oak" || name == "Sawn hickory" ||
                   name == "Walnut" || name == "Alder" || name == "Rosewood" || name == "Rosewood dust" ||
                   name == "Beam" || name == "Eaves" || name == "Porch" || name == "Drift" || name == "6570 runner" ||
                   name == "Clay door" || name == "Redwood door" || name == "Blue door") {
            // Silvery-tan ringed California Queen Palm trunks & weathered coastal bark/timber planks.
            if (name == "Palm 70 Cortex" || name == "Palm 70 Sheath" || name == "Palm 70 Filament" || name == "Palm fibre") {
                desatColor(entry.gpu.baseColor, 0.56f, 1.18f);
                entry.gpu.baseColor.b *= 1.07f;
            }
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.92f, 0.60f, 0.96f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.65f);
            setDetailTag(entry.gpu, 10u);
        } else if(name=="Sea glass.001"){
            entry.gpu.transmission=.94f;
            entry.gpu.ior=1.49f;
            entry.gpu.roughness=.032f;
            entry.gpu.normalTex=-1; entry.gpu.mrTex=-1;
            entry.gpu.baseColor={.89f,.962f,.987f,1};
            setDetailTag(entry.gpu,23u);
        } else if(name=="Sea glass"){
            // The teal 6565 clapboards share a Blender stem with 6563 glass.
            entry.gpu.transmission=entry.gpu.metallic=0;
            entry.gpu.roughness=.64f;entry.gpu.baseColor={.13f,.39f,.41f,1};
            entry.gpu.normalTex=entry.gpu.mrTex=-1;
            setDetailTag(entry.gpu,0u);
        } else if (name == "IV70 pane" || name == "Glass" || name == "Coastal glazing" ||
                    name == "Fog glass" || name == "Frosted") {
            // Crisp coastal architectural glazing: clean sky Fresnel reflections + lived-in interior venetian blind bounce (Tag 11).
            if (name == "IV70 pane" || name == "Glass" || name == "Coastal glazing") {
                entry.gpu.ior = std::max(entry.gpu.ior, 1.56f);
                entry.gpu.roughness = std::clamp(entry.gpu.roughness, 0.018f, 0.045f);
            }
            setDetailTag(entry.gpu, 11u);
        } else if (name == "Blind") {
            // Sunlit coastal off-white apartment venetian blinds behind lower windows (eliminates dark void windows!).
            entry.gpu.baseColor = glm::vec4(0.76f, 0.74f, 0.69f, 1.0f);
            entry.gpu.roughness = 0.72f;
        } else if (name == "Interior" || name == "Interior.001") {
            // Warm sunlit apartment interior plaster bounce visible through windows & sliding doors.
            entry.gpu.baseColor.r = std::min(1.0f, entry.gpu.baseColor.r * 1.18f);
            entry.gpu.baseColor.g = std::min(1.0f, entry.gpu.baseColor.g * 1.16f);
            entry.gpu.baseColor.b = std::min(1.0f, entry.gpu.baseColor.b * 1.12f);
        }
    }
    AETHER_INFO("Isla Vista", "Thin leaf tissue on %zu materials", leaves);
    // Finite-radius approximation to the galley daylight panel in the Blender scene.
    std::ifstream lamps(root / "interior.txt");
    glm::vec3 pos, rgb;
    float energy, width;
    while (lamps >> pos.x >> pos.y >> pos.z >> rgb.r >> rgb.g >> rgb.b >> energy >> width)
        scene.addPointLight(pos, rgb, energy * 220.0f, width * 0.35f, 5.4f);

    // Comprehensive Isla Vista geometry, roof sealing, openable doors, 6570 walk-in interior & 2K PBR/AO upgrade!
    upgradeWorld(scene);
    for(auto e:scene.registry().view<MeshRenderer>()){
        auto& r=scene.registry().get<MeshRenderer>(e);
        if(r.materialId<scene.materials().size() && scene.materials()[r.materialId].name=="Pacific water")
            scene.meshes()[r.meshId].dynamic=true;
    }
    const auto dir = glm::normalize(first.target - first.position);
    env.defaultCamPos = first.position;
    env.defaultRollDeg = first.rollDeg;
    env.defaultOrbitTarget = first.target;
    env.defaultYawDeg = glm::degrees(std::atan2(dir.z, dir.x));
    env.defaultPitchDeg = glm::degrees(std::asin(std::clamp(dir.y, -1.0f, 1.0f)));
    env.defaultFocalMm = first.focalMm;
    env.defaultSensorHeightMm = first.sensorHeightMm;
    env.defaultFocusDist = glm::length(first.target - first.position);
    env.defaultFStop = 11.0f;
    env.defaultShutterInv = 200.0f;
    env.defaultISO = 100;
    env.exposureEV100 = 14.56f;
    env.defaultExpComp = 2.26f;
    env.defaultColorGrading = true;
    env.defaultColorContrast = 1.0f;
    env.defaultColorSaturation = 1.0f;
    // The probe contains sky and ground bounce only. The analytic sun supplies the disk.
    env.envMapPath = (root / "maps/coastal.hdr").string();
    env.envMapIntensity = 17000.0f;
    env.envMapRotationDeg = 0.f;
    env.sunDir = glm::normalize(glm::vec3(0.257f, 0.784f, 0.565f));
    env.sunIntensity = 123000.0f;
    env.sunColor = {1.0f, 0.955f, 0.87f};
    env.skyExposure = 0.92f;
    env.skyTurbidity = 2.2f;
    env.fogDensity = 0.00052f;
    env.godRayStrength = 0.13f;
    env.defaultBloomStrength = 0.007f;
    env.interactiveRenderScale = 0.67f;
    // Append only. Existing tours and the publisher rely on stable preset indices.
    env.cameraPresets.push_back(afternoon());
    env.cameraPresets.push_back({"6570 Walk edge", {91.52f,.41f,25.72f}, {87.52f,-.04f,23.f}, 20.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Terrace", {94.45f,1.08f,19.96f}, {95.55f,1.02f,15.3f}, 21.5f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Interior Living", {98.55f,1.45f,13.15f}, {94.15f,0.88f,6.80f}, 20.f,8.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Upstairs Balcony", {94.45f,4.38f,7.80f}, {97.80f,3.92f,15.20f}, 20.f,8.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Del Playa Roofline", {112.50f,15.80f,26.50f}, {88.50f,5.40f,2.00f}, 24.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Del Playa Vehicles", {96.80f,1.45f,36.20f}, {106.40f,0.68f,32.40f}, 26.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6563 glass guard", {135.32f,2.19f,42.37f}, {138.06f,3.73f,50.07f}, 29.f,8.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Del Playa east", {310.5f,1.27f,68.1f}, {365.58f,1.41f,76.86f}, 24.f,9.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6518 paired gables", {373.95f,1.34f,73.2f}, {370.8f,2.88f,60.64f}, 25.f,9.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6521 entry court", {354.1f,1.42f,78.2f}, {355.5f,2.65f,93.61f}, 23.f,10.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Campus bluff", {342.f,19.f,157.f}, {370.f,2.f,111.f}, 22.f,9.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Ocean Road to Manzanita", {458.2f,1.45f,91.5f}, {500.f,5.0f,92.f}, 26.f,9.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Manzanita courtyard", {526.f,1.6f,98.f}, {499.f,5.6f,86.f}, 23.f,9.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"Del Playa tide line", {303.f,1.f,149.f}, {352.f,-2.f,134.f}, 25.f,9.f,0.f,0.f,20.25f});
    const auto lut = fs::path(AETHER_SHADER_DIR).parent_path() / "assets/isla-air-v1.hdr";
    // One shared default across the desktop, growth study and live reload.
    // Only the regression harness requests the previous coastal probe.
    const char* baseline = std::getenv("CYBR_ISLA_BASELINE_SKY");
    if ((!baseline || std::string_view(baseline) != "1") && fs::is_regular_file(lut)) {
        env.envMapPath = lut.string();
        env.envMapIntensity = 15200.f;
        env.sunDir = glm::normalize(glm::vec3(.32f, .76f, .56f));
        env.sunIntensity = 154000.f;
        env.sunColor = glm::vec3(1.f, .995f, .98f);
        env.cloudCover = 0.f;
        env.defaultExpComp = 1.62f;
        env.skyExposure = .25f; // subtle zenith polarization matching coastal photography
        env.defaultColorContrast = 1.12f;
        env.defaultColorSaturation = 1.07f;
        env.interactiveRenderScale = 1.f;
        if(weatherEnabled()){
            bindBreeze(scene);
            // Crisp clear California coastal sky by default (matching reference photo; clouds remain user-adjustable in UI).
            env.cloudCover = 0.f;
            env.cloudOpacity = .65f;
            env.cloudOffset = 2.375f;
            env.defaultExpComp = 1.62f;
        }
    }
    // Del Playa set dressing uses the same metre-scale GLBs as the asset library.
    // Import after the building/weather passes so those passes leave prop materials intact.
    struct Placement { const char* file; glm::vec3 origin; float yawDegrees; };
    static const Placement placements[] = {
        {"isla_sofa.glb", {92.950f, -0.274f, 19.480f}, 8.000f},
        {"isla_bicycles.glb", {97.500f, -0.268f, 21.100f}, -7.000f},
        {"isla_surf.glb", {95.830f, -0.269f, 18.850f}, -11.000f},
        {"isla_cabinet.glb", {93.220f, -0.375f, -9.320f}, 180.000f},
        {"isla_tower.glb", {79.000f, -0.375f, -11.380f}, 0.000f},
        {"isla_atv.glb", {81.560f, -0.375f, -10.750f}, -14.000f},
        {"isla_generator.glb", {91.000f, -0.375f, -9.360f}, 158.000f},
        {"isla_barrier.glb", {91.420f, -0.375f, -11.520f}, 176.000f},
    };
    const auto props = fs::path(AETHER_SHADER_DIR).parent_path() / "assets" / "isla_props";
    for (const auto& item : placements) {
        auto opt = options;
        opt.bypassCooked = bypassCooked;
        // Static packs retain their authored rotation but do not record a yaw offset.
        // Keep them in model space for both this scene and manual library spawns.
        const auto firstMesh = scene.meshes().size();
        const auto path = props / item.file;
        if (!fs::is_regular_file(path) || !loadGltfScene(path.string(), scene, glm::vec3(0.f), 1.f, opt)) {
            AETHER_ERROR("Isla Vista", "Unable to load prop %s", path.string().c_str());
            continue;
        }
        const auto yaw = glm::angleAxis(glm::radians(item.yawDegrees), glm::vec3(0,1,0));
        auto& reg = scene.registry();
        static const Placement eastYards[] = {
#include "east_props.inl"
            {nullptr, {}, 0}
        };
        // Reuse authored local transforms and mesh IDs. Finish registry iteration
        // before creating entities to avoid invalidating component references.
        std::vector<std::pair<MeshRenderer,Transform>> copies;
        unsigned count = 0;
        for (auto e : reg.view<MeshRenderer>()) {
            if (reg.get<MeshRenderer>(e).meshId < firstMesh || !reg.has<Transform>(e)) continue;
            auto& tf = reg.get<Transform>(e);
            for (const auto& lot : eastYards) {
                if (!lot.file || std::string_view(lot.file) != item.file) continue;
                auto local = tf;
                const auto turn = glm::angleAxis(glm::radians(lot.yawDegrees),glm::vec3(0,1,0));
                local.position = lot.origin + turn * tf.position;
                local.rotation = turn * tf.rotation;
                copies.emplace_back(reg.get<MeshRenderer>(e), local);
            }
            tf.position = item.origin + yaw * tf.position;
            tf.rotation = yaw * tf.rotation;
            if (reg.has<PrevTransform>(e)) reg.get<PrevTransform>(e).matrix = tf.matrix();
            ++count;
        }
        for (const auto& [model,pose] : copies) {
            auto id = reg.create();
            reg.emplace<Transform>(id,pose);
            reg.emplace<PrevTransform>(id,PrevTransform{pose.matrix()});
            reg.emplace<MeshRenderer>(id,model);
        }
        AETHER_INFO("Isla Vista", "Placed %s at %.3f %.3f %.3f (%u parts)", item.file,
                    item.origin.x, item.origin.y, item.origin.z, count);
    }
    // Append only to preserve saved camera and tour indices.
    env.cameraPresets.push_back({"6570 Front lawn", {95.3f,1.65f,26.2f}, {95.3f,.45f,20.f}, 20.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Lifeguard yard", {83.45f,1.6f,-4.45f}, {79.75f,1.68f,-11.3f}, 22.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Service yard", {95.35f,2.95f,-15.05f}, {91.95f,.38f,-10.4f}, 24.f,11.f,0.f,0.f,20.25f});
    scene.environment() = std::move(env);
}
} // namespace aether::isla_vista
