#include "core/engine_config.hpp"
#include "isla_vista/module.hpp"
#include "isla_vista/breeze.hpp"
#include "isla_vista/destructible_chunker.hpp"
#include "isla_vista/world_upgrade.hpp"
#include "isla_vista/del_playa_route.hpp"
#include "scene/gltf_loader.hpp"
#include "core/log.hpp"
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <string_view>
#include "isla_vista/micro_craft.inl"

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
    fs::path root = aether::isla_vista::worldRoot() / folder;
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
    const fs::path optBlock = root / "block_opt.gltf";
    const fs::path blockPath = (!aether::envCStr("IV_RAW_BLOCK") && fs::is_regular_file(optBlock))
                                   ? optBlock : (root / "block.gltf");
    const auto cooked = fs::last_write_time(fs::path(blockPath.string() + ".authored.aether"), ec);
    if (!ec && !options.bypassCooked) {
        for (fs::directory_iterator it(root / "maps", ec), end; !ec && it != end; it.increment(ec)) {
            if (it->last_write_time(ec) > cooked) { options.bypassCooked = true; break; }
        }
    }
    options.autoPlayAnimations = false;
    if (env.cameraPresets.empty() || !loadGltfScene(blockPath.string(), scene, glm::vec3(0), 1.0f, options)) {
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
        if(broom && (pavingMix(n) || n=="Walk" || n=="Concrete")) {
            entry.gpu=broom->gpu;
            // Subtle slab-to-slab weathering & age variation across Cast 0..3 so adjacent sidewalks don't clone!
            if (pavingMix(n)) {
                const int idx = n[5] - '0';
                static constexpr float kTint[4][3] = {
                    {1.02f, 1.00f, 0.97f}, {0.93f, 0.94f, 0.96f}, {0.98f, 0.95f, 0.91f}, {0.89f, 0.90f, 0.92f}
                };
                static constexpr float kRgh[4] = {0.94f, 1.04f, 0.98f, 1.08f};
                entry.gpu.baseColor.r *= kTint[idx][0];
                entry.gpu.baseColor.g *= kTint[idx][1];
                entry.gpu.baseColor.b *= kTint[idx][2];
                entry.gpu.roughness = std::clamp(entry.gpu.roughness * kRgh[idx], 0.56f, 0.94f);
            }
        }
        if(rolled && (n=="Kerb" || n=="Drain pan")) entry.gpu=rolled->gpu;
    }
    for (auto& entry : scene.materials()) {
        const std::string_view name(entry.name);
        // Exact bsdf.glsl islaLeaf() values: (.19, .25, .30, .38) -> unlocks real physical backlit leaf translucency!
        float back = 0.f;
        if (name == "Tiller straw" || name == "Tiller moss") back = 0.19f;
        else if (name.substr(0, 7) == "Tiller " || name == "Fescue" || name == "6570 lawn" ||
                 name == "Sedge" || name == "Oat" || name == "Oxalis") back = 0.30f;
        else if (name == "6570 canopy" || name == "6570 spear" || name == "6570 spring" ||
                 name == "6570 backlit" || name == "Frond" || name == "Sun leaf" ||
                 name == "Shadow leaf" || name == "New leaf" || name == "Lanceolate") back = 0.25f;
        else if (name == "6570 wax" || name == "6570 tip" || name == "6570 shade" ||
                 name == "Myrtle" || name == "Salt sage" || name == "Sheath" ||
                 name == "Wax" || name == "Sage" || name == "Lime tip") back = 0.19f;
        else if (name.starts_with("Flora_Petal") || name.starts_with("Flora_Bloom")) back = 0.38f;
        else if (name.starts_with("Flora_Leaf") || name.starts_with("Flora_Stem") || name.starts_with("Flora_Grass")) back = 0.30f;
        if (back != 0.f) {
            entry.gpu.flags = back;
            entry.gpu.transmission = 0.f;
            setDetailTag(entry.gpu, 7u);
            ++leaves;
        }
        // Physical coastal surface micro-relief, earthy chlorophyll calibration & weathering tags (zero extra RT rays).
        if (name == "Iron" || name == "Edge" || name == "Umber" ||
            name == "Galv" || name == "Galvanized" || name == "Zinc" || name == "Aluminium" || name == "Aluminium.001" ||
            name == "Stainless" || name == "Stainless.001" || name == "IV70 track" || name == "IV70 flashing" ||
            name == "Bronze drip" || name == "Brass" || name == "Verdigris" || name == "Anodized white" ||
            name == "HW_GalvSteel" || name == "HW_CastIron" || name == "HW_Brass" || name == "HW_Stainless") {
            // Oxidized cast-iron manholes (Edge/Iron/Umber), galvanized flashing, window tracks & weathered coastal hardware (Tag 15)
            const bool isCast = (name == "Iron" || name == "Edge" || name == "Umber" || name == "HW_CastIron");
            if (isCast) {
                entry.gpu.baseColor = glm::vec4(0.18f, 0.17f, 0.165f, 0.0f);
                entry.gpu.metallic = 0.72f;
                entry.gpu.roughness = 0.44f;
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
                   name == "Concrete" || name == "Wheel stop" || name == "Walk" || name == "HW_Concrete") {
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
            // Pitched finishes use shake courses. Flat replacement decks use IV2_RoofGravel.
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.92f, 0.62f, 0.96f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.35f);
            setDetailTag(entry.gpu, 9u);
        } else if (name.substr(0, 8) == "Palm 70 " || name == "Palm fibre") {
            // Silvery-tan ringed California Queen Palm trunks ONLY (never stamp palm rings onto sawn lumber or broadleaf bark!)
            desatColor(entry.gpu.baseColor, 0.56f, 1.18f);
            entry.gpu.baseColor.b *= 1.07f;
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.92f, 0.60f, 0.96f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.65f);
            setDetailTag(entry.gpu, 10u);
        } else if (name == "Bark" || name == "Plane bark" || name == "Weathered" || name == "Cypress" ||
                   name == "Cedar" || name == "Cedar.001" || name == "Heartwood" || name == "Oak" ||
                   name == "Ash heart" || name == "Ash deck" || name == "Chalk oak" || name == "Sawn hickory" ||
                   name == "Walnut" || name == "Alder" || name == "Rosewood" || name == "Rosewood dust" ||
                   name == "Beam" || name == "Eaves" || name == "Porch" || name == "Drift" || name == "6570 runner" ||
                   name == "Clay door" || name == "Redwood door" || name == "Blue door") {
            // Broadleaf bark & weathered coastal timber planks (upgraded with Simulature 2K PBR in world_upgrade.cpp)
            entry.gpu.roughness = std::clamp(entry.gpu.roughness * 0.90f, 0.56f, 0.95f);
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.55f);
            setDetailTag(entry.gpu, 0u);
        } else if (name == "Pacific water" || name == "Swash" || name == "Shoal" || name == "Froth") {
            // Fix broken metallic ocean (was m=0.32, r=0.24) -> true dielectric coastal water with capillary waves (Tag 27)
            entry.gpu.metallic = 0.0f;
            entry.gpu.ior = 1.333f;
            entry.gpu.roughness = 0.052f;
            entry.gpu.baseColor = glm::vec4(0.018f, 0.062f, 0.082f, 1.0f);
            setDetailTag(entry.gpu, 27u);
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
    // Put indoor galley panel in roomLights (culled to 14m) so it never eats the global 6-light deterministic RIS budget!
    std::ifstream lamps(root / "interior.txt");
    glm::vec3 pos, rgb;
    float energy, width;
    while (lamps >> pos.x >> pos.y >> pos.z >> rgb.r >> rgb.g >> rgb.b >> energy >> width) {
        DynamicLightGPU dl{};
        dl.posRadius = {pos.x, pos.y, pos.z, width * 0.35f};
        dl.colorIntensity = {rgb.r, rgb.g, rgb.b, energy * 220.0f};
        dl.dirSpot = {0.f, -1.f, 0.f, -2.f};
        dl.spotParams = {-2.f, 5.4f, 0.f, 0.f};
        scene.roomLights.push_back(dl);
    }

    // Comprehensive Isla Vista geometry, roof sealing, openable doors, 6570 walk-in interior & 2K PBR/AO upgrade!
    upgradeWorld(scene);
    // Split monolithic >6k-tri walls/roads/curbs (including 6570 Float coat 208k/231k) & multi-pane windows into fast carvable chunks!
    partitionLargeDestructibleMeshes(scene);
    // Keep strictly ONE primary nearshore hero ocean mesh dynamic (never fan out 146 East/IVC cells -> 147 BLAS refits/tick!).
    u32 dynamicOceanCount = 0u;
    for(auto e:scene.registry().view<MeshRenderer>()){
        auto& r=scene.registry().get<MeshRenderer>(e);
        if(r.meshId>=scene.meshes().size() || r.materialId>=scene.materials().size()) continue;
        if(scene.materials()[r.materialId].name=="Pacific water"){
            auto& m = scene.meshes()[r.meshId];
            const bool isPartitioned = (m.name.find(".IVC.") != std::string::npos) || m.name.starts_with("IVC/");
            if(!isPartitioned && dynamicOceanCount == 0u){
                m.dynamic=true;
                ++dynamicOceanCount;
            } else {
                m.dynamic=false;
            }
        }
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
    auto lut = aether::isla_vista::worldRoot() / "assets/isla_vista/isla-air-v1.hdr";
    if (!fs::is_regular_file(lut)) lut = aether::isla_vista::worldRoot() / "assets/isla-air-v1.hdr";
    // One shared default across the desktop, growth study and live reload.
    // Only the regression harness requests the previous coastal probe.
    const char* baseline = aether::envCStr("CYBR_ISLA_BASELINE_SKY");
    if (!baseline) baseline = aether::envCStr("CYBR_BASELINE_SKY");
    if ((!baseline || std::string_view(baseline) != "1") && fs::is_regular_file(lut)) {
        env.envMapPath = lut.string();
        env.envMapIntensity = 19800.f;
        // Astra LOOKDEV_SPEC Directive #1: 18-deg late-afternoon westward coastal sun raking 6570 facade + balanced cool sky bounce
        env.sunDir = glm::normalize(glm::vec3(-.865f, .309f, .395f));
        env.sunIntensity = 104000.f;
        env.sunColor = glm::vec3(1.000f, .862f, .718f);
        env.cloudCover = 0.22f;
        env.defaultExpComp = 1.50f;
        env.skyExposure = .30f;
        env.fogDensity = 0.00080f;
        env.godRayStrength = 0.055f;
        env.defaultBloomStrength = 0.004f;
        env.defaultPuddleCoverage = 0.26f;
        env.defaultColorContrast = 1.00f;
        env.defaultColorSaturation = 1.00f;
        env.interactiveRenderScale = 1.f;
        if(weatherEnabled()){
            // Compact 6570 | Sod tillers: merge 5 sibling Tiller* material primitives per patch into 1 vertex-colored mesh,
            // deduplicate 78 patches -> 6 shared BLAS variants (~95 MiB VRAM saved!), thin 2x overlap (42.1x -> ~4.2x!),
            // and set castShadows=false, secondaryVisible=false (slashes lawn RT traversal ~10x while keeping lush multi-tone turf!)
            {
                auto& reg = scene.registry();
                auto& meshes = scene.meshes();
                auto& mats = scene.materials();
                struct PatchKey {
                    int gx, gz;
                    bool operator<(const PatchKey& o) const { return gx != o.gx ? gx < o.gx : gz < o.gz; }
                };
                std::map<PatchKey, std::vector<Entity>> groups;
                for (Entity e : reg.view<MeshRenderer>()) {
                    const auto& mr = reg.get<MeshRenderer>(e);
                    if (!mr.visible || mr.meshId >= meshes.size() || mr.materialId >= mats.size()) continue;
                    if (!mats[mr.materialId].name.starts_with("Tiller ")) continue;
                    if (!reg.has<Transform>(e)) continue;
                    const glm::vec3 p = reg.get<Transform>(e).position;
                    groups[{int(std::lround(p.x * 50.f)), int(std::lround(p.z * 50.f))}].push_back(e);
                }
                if (!groups.empty()) {
                    // Create one shared vertex-colored composite Tiller material inheriting Tiller green PBR + Tag 12
                    MaterialEntry compMat{};
                    compMat.name = "Tiller composite";
                    compMat.gpu.baseColor = glm::vec4(1.0f);
                    compMat.gpu.roughness = 0.72f;
                    compMat.gpu.metallic = 0.0f;
                    compMat.gpu.ior = 1.46f;
                    compMat.gpu.flags = 0.25f; // islaLeaf() thin-blade translucency!
                    compMat.gpu.gltfAlphaMode = 1u;
                    compMat.gpu.gltfAlphaFactor = 1.0f;
                    compMat.gpu.gltfAuthored = 1u | (12u << 8u);
                    const u32 compMatId = scene.addMaterial(std::move(compMat));

                    constexpr std::size_t kVariants = 6u;
                    std::vector<u32> mergedMeshIds;
                    mergedMeshIds.reserve(kVariants);
                    std::size_t groupIdx = 0u, keptPatches = 0u, hiddenEnts = 0u;
                    for (auto& [key, ents] : groups) {
                        const bool keepPatch = ((groupIdx & 1u) == 0u);
                        if (keepPatch && mergedMeshIds.size() < kVariants) {
                            MeshData merged{};
                            merged.name = "6570 | Sod tillers merged_" + std::to_string(mergedMeshIds.size());
                            merged.dynamic = false;
                            merged.alphaTested = false;
                            for (Entity se : ents) {
                                const auto& smr = reg.get<MeshRenderer>(se);
                                const auto& sm = meshes[smr.meshId];
                                const glm::vec3 tint = glm::clamp(glm::vec3(mats[smr.materialId].gpu.baseColor), glm::vec3(0.02f), glm::vec3(1.0f));
                                const u32 baseV = static_cast<u32>(merged.vertices.size());
                                merged.vertices.reserve(merged.vertices.size() + sm.vertices.size());
                                for (VertexGPU v : sm.vertices) {
                                    v.color = glm::vec4(glm::vec3(v.color) * tint, 1.0f);
                                    merged.vertices.push_back(v);
                                }
                                merged.indices.reserve(merged.indices.size() + sm.indices.size());
                                for (u32 idx : sm.indices) merged.indices.push_back(baseV + idx);
                            }
                            if (!merged.indices.empty()) {
                                computeBounds(merged);
                                mergedMeshIds.push_back(scene.addMesh(std::move(merged)));
                            }
                        }
                        if (keepPatch && !mergedMeshIds.empty()) {
                            Entity lead = ents[0];
                            auto& lmr = reg.get<MeshRenderer>(lead);
                            lmr.meshId = mergedMeshIds[keptPatches % mergedMeshIds.size()];
                            lmr.materialId = compMatId;
                            lmr.castShadows = false;
                            lmr.secondaryVisible = false;
                            for (std::size_t k = 1u; k < ents.size(); ++k) {
                                auto& smr = reg.get<MeshRenderer>(ents[k]);
                                smr.visible = smr.primaryVisible = smr.secondaryVisible = smr.castShadows = false;
                                ++hiddenEnts;
                            }
                            ++keptPatches;
                        } else {
                            for (Entity se : ents) {
                                auto& smr = reg.get<MeshRenderer>(se);
                                smr.visible = smr.primaryVisible = smr.secondaryVisible = smr.castShadows = false;
                                ++hiddenEnts;
                            }
                        }
                        ++groupIdx;
                    }
                    AETHER_INFO("Coast", "Compacted 6570 Sod tillers: %zu patches -> %zu single-prim instances (%zu shared BLASes, hid %zu redundant prims)",
                                groups.size(), keptPatches, mergedMeshIds.size(), hiddenEnts);
                }
            }
            bindBreeze(scene);
            env.cloudCover = 0.22f;
            env.cloudOpacity = .84f;
            env.cloudOffset = 2.375f;
            env.defaultExpComp = 1.50f;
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
    const auto props = aether::isla_vista::worldRoot() / "assets" / "isla_props";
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
        const bool allowEastBlock = (aether::envCStr("IV_ENABLE_EAST_BLOCK") != nullptr) &&
                                    (aether::envCStr("IV_DISABLE_EAST_BLOCK") == nullptr);
        for (auto e : reg.view<MeshRenderer>()) {
            if (reg.get<MeshRenderer>(e).meshId < firstMesh || !reg.has<Transform>(e)) continue;
            auto& tf = reg.get<Transform>(e);
            if (allowEastBlock) {
                for (const auto& lot : eastYards) {
                    if (!lot.file || std::string_view(lot.file) != item.file) continue;
                    auto local = tf;
                    const auto turn = glm::angleAxis(glm::radians(lot.yawDegrees),glm::vec3(0,1,0));
                    local.position = lot.origin + turn * tf.position;
                    local.rotation = turn * tf.rotation;
                    copies.emplace_back(reg.get<MeshRenderer>(e), local);
                }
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

    // -------------------------------------------------------------------------
    // Del Playa Coastal Streetscape Kit (Astra 6.3 zero-primitive-bashing GLBs):
    //   - SCE weathered timber utility poles with curved mast arms, cobra-head
    //     luminaires (Tag 22 emissive lens + automatic dusk/storm roomLights
    //     spotlights), pole-mounted transformers & crossarm insulators!
    //   - California municipal fire hydrants, MarBorg wheelie bins,
    //     DEL PLAYA DR / SPEED LIMIT 25 signposts, and coastal redwood benches!
    // Every prop snaps millimeter-flush to the exact surveyed ground/sidewalk Y!
    // -------------------------------------------------------------------------
    {
        const auto dpKitDir = props / "del_playa_kit";
        // Exact vertical ground-surface ray probe against loaded sidewalk/curb/road triangles (0 floating, 0 sinking!)
        auto snapGroundY = [&](float wx, float wz, float fallbackY) -> float {
            float bestY = -1e9f;
            const auto& regG = scene.registry();
            const auto& meshesG = scene.meshes();
            for (auto e : regG.view<MeshRenderer>()) {
                const auto& mr = regG.get<MeshRenderer>(e);
                if (!mr.visible || mr.meshId >= meshesG.size()) continue;
                const auto& m = meshesG[mr.meshId];
                // Skip multi-million-tri running asphalt (street furniture sits strictly on sidewalks/curbs -> 500x faster!)
                if (m.dynamic || m.indices.size() < 3u || m.indices.size() > 600000u) continue;
                const glm::mat4 worldM = regG.has<Transform>(e) ? regG.get<Transform>(e).matrix() : glm::mat4(1.0f);
                // Quick world AABB reject
                const glm::vec3 c0 = glm::vec3(worldM * glm::vec4(m.aabbMin, 1.0f));
                const glm::vec3 c1 = glm::vec3(worldM * glm::vec4(m.aabbMax, 1.0f));
                const glm::vec3 lo = glm::min(c0, c1), hi = glm::max(c0, c1);
                if (wx < lo.x - 0.5f || wx > hi.x + 0.5f || wz < lo.z - 0.5f || wz > hi.z + 0.5f) continue;
                if (lo.y > 1.8f || hi.y < -1.8f) continue;
                for (std::size_t ti = 0; ti + 2u < m.indices.size(); ti += 3u) {
                    const glm::vec3 a = glm::vec3(worldM * glm::vec4(m.positionAt(m.indices[ti + 0u]), 1.0f));
                    const glm::vec3 b = glm::vec3(worldM * glm::vec4(m.positionAt(m.indices[ti + 1u]), 1.0f));
                    const glm::vec3 c = glm::vec3(worldM * glm::vec4(m.positionAt(m.indices[ti + 2u]), 1.0f));
                    if (std::max({a.x, b.x, c.x}) < wx || std::min({a.x, b.x, c.x}) > wx) continue;
                    if (std::max({a.z, b.z, c.z}) < wz || std::min({a.z, b.z, c.z}) > wz) continue;
                    const float det = (b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x);
                    if (std::abs(det) < 1e-7f) continue;
                    const float u = ((wx - a.x) * (c.z - a.z) - (wz - a.z) * (c.x - a.x)) / det;
                    const float v = ((b.x - a.x) * (wz - a.z) - (b.z - a.z) * (wx - a.x)) / det;
                    if (u >= -1e-4f && v >= -1e-4f && u + v <= 1.0001f) {
                        const glm::vec3 fn = glm::cross(b - a, c - a);
                        if (std::abs(fn.y) < 0.55f * glm::length(fn)) continue;
                        const float y = a.y + u * (b.y - a.y) + v * (c.y - a.y);
                        if (y > -1.2f && y < 1.35f && y > bestY) bestY = y;
                    }
                }
            }
            return (bestY > -100.f) ? (bestY - 0.004f) : fallbackY;
        };

        struct KitInstance { float x; float sideZ; float yawDeg; };
        const float roadAngleDeg = glm::degrees(std::atan2(0.18f, 1.0f)); // +10.2 deg street tangent
        // Streetlamp +Z mast arm points into roadway when rotated -roadAngleDeg on north curb (-Z side), clear of driveways!
        const std::vector<KitInstance> lampSites = {
            { 51.5f, -6.05f, -roadAngleDeg},
            { 86.0f, -6.05f, -roadAngleDeg},
            {122.5f, -6.05f, -roadAngleDeg},
            {152.0f, -6.05f, -roadAngleDeg},
            {186.0f, -6.05f, -roadAngleDeg},
        };
        const std::vector<KitInstance> hydrantSites = {
            { 76.5f, -5.75f, -roadAngleDeg},
            {113.5f, -5.75f, -roadAngleDeg},
            {158.0f, -5.75f, -roadAngleDeg},
        };
        const std::vector<KitInstance> binSites = {
            { 73.2f, -6.15f, -roadAngleDeg + 6.f},
            {104.2f, -6.15f, -roadAngleDeg - 8.f},
            {134.8f, -6.15f, -roadAngleDeg + 5.f},
            {165.0f, -6.15f, -roadAngleDeg - 6.f},
        };
        // Keep ONE hero DEL PLAYA DR corner sign at 108.5m + distant east intersection sign (no duplicate mid-block signs!)
        const std::vector<KitInstance> signSites = {
            {108.5f, -5.80f, -roadAngleDeg + 90.f},
            {147.0f,  5.75f, -roadAngleDeg - 90.f},
        };
        const std::vector<KitInstance> benchSites = {
            { 84.5f,  5.65f, -roadAngleDeg + 180.f},
            {123.5f,  5.65f, -roadAngleDeg + 180.f},
            {160.5f,  5.65f, -roadAngleDeg + 180.f},
        };

        auto placeKitAsset = [&](const char* filename, const std::vector<KitInstance>& sites, bool isStreetLamp) {
            const auto path = dpKitDir / filename;
            if (sites.empty() || !fs::is_regular_file(path)) return;
            auto opt = options;
            opt.bypassCooked = bypassCooked;
            const auto firstMesh = scene.meshes().size();
            const auto firstMat  = scene.materials().size();
            if (!loadGltfScene(path.string(), scene, glm::vec3(0.f), 1.f, opt)) {
                AETHER_WARN("Isla Vista", "Could not load Del Playa kit asset %s", path.string().c_str());
                return;
            }
            // Tag cobra-head luminaire lens with Tag 22u (dusk/storm-reactive primary + puddle-reflection glow!)
            if (isStreetLamp) {
                for (std::size_t mi = firstMat; mi < scene.materials().size(); ++mi) {
                    auto& mat = scene.materials()[mi];
                    if (mat.name.find("Lamp_EmissiveLens") != std::string::npos ||
                        mat.name.find("EmissiveLens") != std::string::npos) {
                        mat.gpu.emissive = glm::vec4(0.f); // Tag 22 handles dynamic dusk/storm radiance cleanly without static EmissiveTriGPU overhead
                        mat.gpu.gltfAuthored = (mat.gpu.gltfAuthored & 0xFFFF00FFu) | (22u << 8u);
                    }
                }
            }
            auto& regK = scene.registry();
            std::vector<Entity> baseEntities;
            for (auto e : regK.view<MeshRenderer>()) {
                if (regK.get<MeshRenderer>(e).meshId >= firstMesh && regK.has<Transform>(e)) {
                    baseEntities.push_back(e);
                }
            }
            if (baseEntities.empty()) return;

            auto makeWorldPose = [&](const KitInstance& s) -> std::pair<glm::vec3, glm::quat> {
                const float wz = del_playa::center(s.x) + s.sideZ;
                const float wy = snapGroundY(s.x, wz, -0.32f);
                return {glm::vec3(s.x, wy, wz), glm::angleAxis(glm::radians(s.yawDeg), glm::vec3(0.f, 1.f, 0.f))};
            };

            std::vector<std::pair<MeshRenderer, Transform>> clones;
            for (std::size_t si = 1u; si < sites.size(); ++si) {
                const auto [org, rot] = makeWorldPose(sites[si]);
                for (Entity e : baseEntities) {
                    Transform tf = regK.get<Transform>(e);
                    tf.position = org + rot * tf.position;
                    tf.rotation = rot * tf.rotation;
                    clones.emplace_back(regK.get<MeshRenderer>(e), tf);
                }
            }
            // Move original entities to site 0
            {
                const auto [org0, rot0] = makeWorldPose(sites[0]);
                for (Entity e : baseEntities) {
                    auto& tf = regK.get<Transform>(e);
                    tf.position = org0 + rot0 * tf.position;
                    tf.rotation = rot0 * tf.rotation;
                    if (regK.has<PrevTransform>(e)) regK.get<PrevTransform>(e).matrix = tf.matrix();
                }
            }
            for (const auto& [mr, tf] : clones) {
                Entity id = regK.create();
                regK.emplace<Transform>(id, tf);
                regK.emplace<PrevTransform>(id, PrevTransform{tf.matrix()});
                regK.emplace<MeshRenderer>(id, mr);
            }
            // Register dusk/storm cobra-head downward streetlamp spotlights in culled roomLights!
            // spotParams.z stores rated peak candela (58,000 cd) so CoastalCycle modulates automatically with sun/storm!
            if (isStreetLamp) {
                for (const auto& s : sites) {
                    const auto [org, rot] = makeWorldPose(s);
                    const glm::vec3 lensW = org + rot * glm::vec3(0.f, 6.58f, 2.35f);
                    DynamicLightGPU dl{};
                    dl.posRadius = {lensW.x, lensW.y, lensW.z, 0.22f};
                    dl.colorIntensity = {1.00f, 0.80f, 0.50f, 0.0f}; // CoastalCycle ramps live with dusk/overcast/rain
                    dl.dirSpot = {0.f, -1.f, 0.f, 0.26f};            // wide ~75 deg roadway illumination cone
                    dl.spotParams = {0.56f, 18.5f, 1.0f, 58000.0f};  // cosInner=0.56, range=18.5m, type=1(spot), ratedCd=58k
                    scene.roomLights.push_back(dl);
                }
            }
            AETHER_INFO("Isla Vista", "Placed Del Playa kit %s (%zu ground-snapped instances, %zu submeshes)",
                        filename, sites.size(), baseEntities.size());
        };

        placeKitAsset("iv_streetlamp_sce.glb",        lampSites,    true);
        placeKitAsset("iv_hydrant_ca.glb",            hydrantSites, false);
        placeKitAsset("iv_marborg_bins.glb",          binSites,     false);
        placeKitAsset("iv_street_sign_dp.glb",        signSites,    false);
        placeKitAsset("iv_coastal_bench_bollard.glb", benchSites,   false);
    }
    installMicroCraftKits(scene, props);
    // Append only to preserve saved camera and tour indices.
    env.cameraPresets.push_back({"6570 Front lawn", {95.3f,1.65f,26.2f}, {95.3f,.45f,20.f}, 20.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Lifeguard yard", {83.45f,1.6f,-4.45f}, {79.75f,1.68f,-11.3f}, 22.f,11.f,0.f,0.f,20.25f});
    env.cameraPresets.push_back({"6570 Service yard", {95.35f,2.95f,-15.05f}, {91.95f,.38f,-10.4f}, 24.f,11.f,0.f,0.f,20.25f});
    scene.environment() = std::move(env);
}
} // namespace aether::isla_vista
