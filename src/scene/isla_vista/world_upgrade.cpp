#include "scene/isla_vista/world_upgrade.hpp"
#include "scene/isla_vista/surface_finish.hpp"

#include "core/job_system.hpp"
#include "core/log.hpp"
#include "scene/material.hpp"
#include "scene/mesh.hpp"

#include <stb_dxt.h>
#include <stb_image.h>

#include <algorithm>
#include <array>
#include <map>
#include <numeric>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <glm/gtc/constants.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

namespace aether::isla_vista {
namespace {

constexpr f32 kPi = 3.14159265358979323846f;

// =============================================================================
// 1. Fast Cached 2K PBR Texture Loader (BC1/BC3 disk-cached in out/tex-bc)
//    Never touches block.gltf or maps/ so block.gltf.authored.aether stays valid!
// =============================================================================

struct PbrTexTriplet {
    i32 albedo = -1;
    i32 normal = -1;
    i32 mr     = -1;
};

struct CookedTexHeader {
    u32 magic = 0x54454156u; // "VAET"
    u32 version = 1u;
    u32 width = 0u;
    u32 height = 0u;
    u32 mipLevels = 1u;
    u32 format = 0u; // TextureFormat
    u32 srgb = 1u;
    u32 byteSize = 0u;
};

void downsampleBox(const std::vector<u8>& src, u32 w, u32 h,
                   std::vector<u8>& dst, u32& nw, u32& nh, bool srgb, bool normalMap) {
    nw = std::max(1u, w / 2u);
    nh = std::max(1u, h / 2u);
    dst.resize(static_cast<std::size_t>(nw) * nh * 4u);
    for (u32 y = 0; y < nh; ++y) {
        const u32 y0 = std::min(h - 1u, y * 2u);
        const u32 y1 = std::min(h - 1u, y * 2u + 1u);
        for (u32 x = 0; x < nw; ++x) {
            const u32 x0 = std::min(w - 1u, x * 2u);
            const u32 x1 = std::min(w - 1u, x * 2u + 1u);
            const u8* p00 = &src[(static_cast<std::size_t>(y0) * w + x0) * 4u];
            const u8* p10 = &src[(static_cast<std::size_t>(y0) * w + x1) * 4u];
            const u8* p01 = &src[(static_cast<std::size_t>(y1) * w + x0) * 4u];
            const u8* p11 = &src[(static_cast<std::size_t>(y1) * w + x1) * 4u];
            u8* d = &dst[(static_cast<std::size_t>(y) * nw + x) * 4u];
            for (int c = 0; c < 4; ++c) {
                if (srgb && c < 3) {
                    const u32 s = static_cast<u32>(p00[c]) * p00[c]
                                + static_cast<u32>(p10[c]) * p10[c]
                                + static_cast<u32>(p01[c]) * p01[c]
                                + static_cast<u32>(p11[c]) * p11[c];
                    d[c] = static_cast<u8>(std::min<u32>(255u, static_cast<u32>(std::sqrt(s * 0.25f) + 0.5f)));
                } else {
                    d[c] = static_cast<u8>((static_cast<u32>(p00[c]) + p10[c] + p01[c] + p11[c] + 2u) >> 2u);
                }
            }
            if (normalMap) {
                glm::vec3 n;
                for (int c=0;c<3;++c) n[c] = float(p00[c]+p10[c]+p01[c]+p11[c])-510.f;
                n = glm::dot(n,n)>0.f ? glm::normalize(n) : glm::vec3(0,0,1);
                for (int c=0;c<3;++c) d[c] = u8(std::clamp(128.f + 127.5f*n[c],0.f,255.f));
            }
        }
    }
}

bool loadOrCookPbrTexture(const std::filesystem::path& pngPath,
                          const std::filesystem::path& cacheDir,
                          const std::string& texName,
                          bool srgb,
                          TextureData& outTd) {
    namespace fs = std::filesystem;
    std::error_code ec;
    if (!fs::is_regular_file(pngPath, ec)) return false;

    const fs::path cachePath = cacheDir / ("iv4_" + texName + ".aetex");
    const auto pngTime = fs::last_write_time(pngPath, ec);
    if (!ec && fs::is_regular_file(cachePath, ec) && fs::last_write_time(cachePath, ec) >= pngTime) {
        std::ifstream ifs(cachePath, std::ios::binary);
        CookedTexHeader hdr{};
        if (ifs && ifs.read(reinterpret_cast<char*>(&hdr), sizeof(hdr)) &&
            hdr.magic == 0x54454156u && hdr.version == 1u &&
            hdr.width >= 16u && hdr.height >= 16u && hdr.byteSize > 0u && hdr.byteSize < (64u << 20)) {
            outTd.name = texName;
            outTd.width = hdr.width;
            outTd.height = hdr.height;
            outTd.mipLevels = hdr.mipLevels;
            outTd.format = static_cast<TextureFormat>(hdr.format);
            outTd.srgb = (hdr.srgb != 0u);
            outTd.pixels.resize(hdr.byteSize);
            if (ifs.read(reinterpret_cast<char*>(outTd.pixels.data()), hdr.byteSize)) {
                return true;
            }
        }
    }

    int w = 0, h = 0, comp = 0;
    unsigned char* raw = stbi_load(pngPath.string().c_str(), &w, &h, &comp, 4);
    if (!raw || w < 16 || h < 16) {
        if (raw) stbi_image_free(raw);
        return false;
    }

    std::vector<u8> cur(raw, raw + static_cast<std::size_t>(w) * h * 4u);
    stbi_image_free(raw);

    // High-precision encoding per map role:
    //   _normal -> BC5 (8-bit RG tangent normal fidelity, Z reconstructed in shader, ZERO RGB565 block stair-stepping!)
    //   _mr     -> BC3 (clean linear precision for AO/Roughness/Metallic)
    //   _albedo -> BC1 sRGB (8x compression)
    const bool isNormal = texName.ends_with("_normal");
    const bool isBC1    = srgb && !isNormal;
    const TextureFormat dstFmt = isNormal ? TextureFormat::BC5 : (isBC1 ? TextureFormat::BC1 : TextureFormat::BC3);
    const u32 blockBytes = isBC1 ? 8u : 16u;
    const int dxtAlpha = isBC1 ? 0 : 1;
    const u32 mipLevels = static_cast<u32>(std::floor(std::log2(static_cast<f32>(std::max(w, h))))) + 1u;

    std::size_t totalBytes = 0;
    {
        u32 mw = static_cast<u32>(w), mh = static_cast<u32>(h);
        for (u32 m = 0; m < mipLevels; ++m) {
            totalBytes += static_cast<std::size_t>((mw + 3u) / 4u) * ((mh + 3u) / 4u) * blockBytes;
            mw = std::max(1u, mw / 2u);
            mh = std::max(1u, mh / 2u);
        }
    }

    std::vector<u8> cooked(totalBytes);
    std::vector<u8> next;
    u32 mw = static_cast<u32>(w), mh = static_cast<u32>(h);
    std::size_t outOff = 0;
    for (u32 m = 0; m < mipLevels; ++m) {
        const u32 bxCount = (mw + 3u) / 4u;
        const u32 byCount = (mh + 3u) / 4u;
        u8 block[64];
        u8 rgBlock[32];
        for (u32 by = 0; by < byCount; ++by) {
            for (u32 bx = 0; bx < bxCount; ++bx) {
                for (u32 py = 0; py < 4u; ++py) {
                    const u32 sy = std::min(mh - 1u, by * 4u + py);
                    for (u32 px = 0; px < 4u; ++px) {
                        const u32 sx = std::min(mw - 1u, bx * 4u + px);
                        const u8* sp = &cur[(static_cast<std::size_t>(sy) * mw + sx) * 4u];
                        if (isNormal) {
                            u8* dp = &rgBlock[(py * 4u + px) * 2u];
                            dp[0] = sp[0]; dp[1] = sp[1];
                        } else {
                            u8* dp = &block[(py * 4u + px) * 4u];
                            dp[0] = sp[0]; dp[1] = sp[1]; dp[2] = sp[2]; dp[3] = 255u;
                        }
                    }
                }
                if (isNormal) {
                    stb_compress_bc5_block(&cooked[outOff], rgBlock);
                } else {
                    stb_compress_dxt_block(&cooked[outOff], block, dxtAlpha, STB_DXT_HIGHQUAL);
                }
                outOff += blockBytes;
            }
        }
        if (m + 1u < mipLevels) {
            u32 nw = 1u, nh = 1u;
            downsampleBox(cur, mw, mh, next, nw, nh, srgb, isNormal);
            cur.swap(next);
            mw = nw;
            mh = nh;
        }
    }

    outTd.name = texName;
    outTd.width = static_cast<u32>(w);
    outTd.height = static_cast<u32>(h);
    outTd.mipLevels = mipLevels;
    outTd.format = dstFmt;
    outTd.srgb = srgb;
    outTd.pixels = std::move(cooked);

    fs::create_directories(cacheDir, ec);
    if (!ec) {
        std::ofstream ofs(cachePath, std::ios::binary | std::ios::trunc);
        if (ofs) {
            CookedTexHeader hdr{};
            hdr.width = outTd.width;
            hdr.height = outTd.height;
            hdr.mipLevels = outTd.mipLevels;
            hdr.format = static_cast<u32>(outTd.format);
            hdr.srgb = outTd.srgb ? 1u : 0u;
            hdr.byteSize = static_cast<u32>(outTd.pixels.size());
            ofs.write(reinterpret_cast<const char*>(&hdr), sizeof(hdr));
            ofs.write(reinterpret_cast<const char*>(outTd.pixels.data()), static_cast<std::streamsize>(outTd.pixels.size()));
        }
    }
    return true;
}

struct PbrLibrary {
    PbrTexTriplet stucco;
    PbrTexTriplet cedar;
    PbrTexTriplet oak;
    PbrTexTriplet roofGravel;
    PbrTexTriplet tile;
    PbrTexTriplet quartz;
    PbrTexTriplet linen;
    PbrTexTriplet shaker;
    // Simulature GPU physics architectural PBR packs
    PbrTexTriplet asphalt;
    PbrTexTriplet concrete;
    PbrTexTriplet woodFence;
    PbrTexTriplet coastalBark;
    PbrTexTriplet castIron;
    PbrTexTriplet coastalSand;
};

PbrLibrary loadPbrLibrary(Scene& scene) {
    namespace fs = std::filesystem;
    PbrLibrary lib{};
    const fs::path repoRoot = fs::path(AETHER_SHADER_DIR).parent_path();
    const fs::path mapsDir = repoRoot / "assets" / "isla_vista" / "maps_v2";
    const fs::path cacheDir = repoRoot / "out" / "tex-bc";
    std::error_code ec;
    if (!fs::is_directory(mapsDir, ec)) {
        AETHER_WARN("IslaVistaUpgrade", "maps_v2 not found at %s; using procedural fallback", mapsDir.string().c_str());
        return lib;
    }

    struct TexJob {
        std::string stem;
        std::string suffix;
        bool srgb;
        i32* dstSlot;
        TextureData td;
        bool ok = false;
    };
    std::vector<TexJob> jobs;
    auto queueTriplet = [&](const char* stem, PbrTexTriplet& trip) {
        jobs.push_back({stem, "_albedo", true,  &trip.albedo, {}, false});
        jobs.push_back({stem, "_normal", false, &trip.normal, {}, false});
        jobs.push_back({stem, "_mr",     false, &trip.mr,     {}, false});
    };
    queueTriplet("stucco_2k",               lib.stucco);
    queueTriplet("cedar_shake_2k",          lib.cedar);
    queueTriplet("oak_plank_2k",            lib.oak);
    queueTriplet("roof_gravel_2k",          lib.roofGravel);
    queueTriplet("porcelain_tile_2k",       lib.tile);
    queueTriplet("quartz_vein_2k",          lib.quartz);
    queueTriplet("boucle_linen_2k",         lib.linen);
    queueTriplet("shaker_wood_2k",          lib.shaker);
    queueTriplet("asphalt_weathered_2k",    lib.asphalt);
    queueTriplet("concrete_broom_2k",       lib.concrete);
    queueTriplet("wood_fence_weathered_2k", lib.woodFence);
    queueTriplet("coastal_bark_2k",         lib.coastalBark);
    queueTriplet("cast_iron_2k",            lib.castIron);
    queueTriplet("coastal_sand_2k",         lib.coastalSand);

    JobSystem pool(std::clamp(std::thread::hardware_concurrency() / 2u, 2u, 6u));
    pool.parallelFor(0, jobs.size(), [&](std::size_t i) {
        auto& j = jobs[i];
        const std::string nm = j.stem + j.suffix;
        j.ok = loadOrCookPbrTexture(mapsDir / (nm + ".png"), cacheDir, nm, j.srgb, j.td);
    }, 1);

    std::size_t loaded = 0;
    for (auto& j : jobs) {
        if (j.ok) {
            *j.dstSlot = scene.addTexture(std::move(j.td));
            ++loaded;
        }
    }
    AETHER_INFO("IslaVistaUpgrade", "Loaded %zu/%zu cached 2K PBR textures from maps_v2", loaded, jobs.size());
    return lib;
}

// =============================================================================
// 2. Fast-Path Safe Architectural Material Factory (0 staticAlpha, 0 proc, 0 sss, 0 blend, 0 emissive)
// =============================================================================

struct UpgradeMaterials {
    u32 roofGravel     = 0;
    u32 roofCedar      = 0;
    u32 roofCedarSilv  = 0;
    u32 roofCedarDark  = 0;
    u32 parapetStucco  = 0;
    u32 parapetCoping  = 0;
    u32 galvMetal      = 0;
    u32 darkBronze     = 0;
    u32 foundationConc = 0;
    u32 coastalTurf    = 0;
    u32 eucalyptusLeaf = 0;
    u32 bluffSandstone = 0;
    u32 stormWindowGlz = 0;
    u32 whiteTrim      = 0;
    u32 drywall        = 0;
    u32 ceilingPlaster = 0;
    u32 oakFloor       = 0;
    u32 oakFurniture   = 0;
    u32 kitchenTile    = 0;
    u32 quartzCounter  = 0;
    u32 shakerCabinet  = 0;
    u32 doorWood       = 0;
    u32 brassHardware  = 0;
    u32 stainlessSteel = 0;
    u32 sofaLinen      = 0;
    u32 pillowSeafoam  = 0;
    u32 pillowTerra    = 0;
    u32 juteRug        = 0;
    u32 beddingWhite   = 0;
    u32 darkScreen     = 0;
    u32 surfBoardCream = 0;
    u32 surfBoardTeal  = 0;
    u32 terracottaPot  = 0;
    u32 indoorLeaf     = 0;
    u32 lampShadeWarm  = 0;
    u32 clearGlass     = 0;
    u32 coastalArtBlue = 0;
    u32 coastalArtGold = 0;
};

u32 makeFastMat(Scene& scene, const char* name, glm::vec3 color, f32 roughness, f32 metallic,
                u32 detailTag, const PbrTexTriplet* tex = nullptr, f32 normalStrength = 1.15f) {
    MaterialEntry m{};
    m.name = name;
    m.gpu.baseColor = glm::vec4(color, 1.0f);
    m.gpu.emissive = glm::vec4(0.0f);
    m.gpu.subsurfaceColor = glm::vec4(0.0f);
    m.gpu.roughness = roughness;
    m.gpu.metallic = metallic;
    m.gpu.ior = 1.50f;
    m.gpu.transmission = 0.0f;
    m.gpu.proceduralType = 0u;
    m.gpu.gltfAlphaMode = 1u; // Strictly OPAQUE -> staticAlpha=0(), blend=0()!
    m.gpu.gltfAlphaFactor = 1.0f;
    m.gpu.gltfAuthored = 1u | ((detailTag & 0xFFu) << 8u);
    m.gpu.normalStrength = normalStrength;
    if (tex) {
        m.gpu.albedoTex = tex->albedo;
        m.gpu.normalTex = tex->normal;
        m.gpu.mrTex = tex->mr;
    }
    return scene.addMaterial(std::move(m));
}

UpgradeMaterials createUpgradeMaterials(Scene& scene, const PbrLibrary& lib) {
    UpgradeMaterials u{};
    // Floor diffuse/satin roughness >= 0.39 to preserve 105 FPS (zero extra mirror spec RT rays on large matte/satin surfaces!)
    u.roofGravel     = makeFastMat(scene, "IV2_RoofGravel",     {0.58f, 0.57f, 0.55f}, 0.90f, 0.0f, 21u, &lib.roofGravel, 1.75f);
    u.roofCedar      = makeFastMat(scene, "IV2_RoofCedar",      {0.56f, 0.40f, 0.27f}, 0.84f, 0.0f,  9u, &lib.cedar,      1.75f);
    u.roofCedarSilv  = makeFastMat(scene, "IV2_RoofCedarSilv",  {0.48f, 0.45f, 0.41f}, 0.88f, 0.0f,  9u, &lib.cedar,      1.80f);
    u.roofCedarDark  = makeFastMat(scene, "IV2_RoofCedarDark",  {0.34f, 0.23f, 0.16f}, 0.86f, 0.0f,  9u, &lib.cedar,      1.80f);
    u.parapetStucco  = makeFastMat(scene, "IV2_ParapetStucco",  {0.79f, 0.71f, 0.61f}, 0.86f, 0.0f,  2u, &lib.stucco,     1.55f);
    u.parapetCoping  = makeFastMat(scene, "IV2_ParapetCoping",  {0.62f, 0.61f, 0.59f}, 0.68f, 0.0f,  1u, &lib.stucco,     1.45f);
    u.galvMetal      = makeFastMat(scene, "IV2_GalvMetal",      {0.58f, 0.60f, 0.62f}, 0.42f, 0.78f, 15u, nullptr,       1.20f);
    u.darkBronze     = makeFastMat(scene, "IV2_DarkBronze",     {0.18f, 0.16f, 0.15f}, 0.42f, 0.65f, 15u, nullptr,       1.10f);
    u.foundationConc = makeFastMat(scene, "IV2_FoundationConc", {0.50f, 0.49f, 0.47f}, 0.86f, 0.0f,  1u, &lib.concrete,   1.75f);
    u.coastalTurf    = makeFastMat(scene, "IV2_CoastalTurf",    {0.24f, 0.34f, 0.14f}, 0.78f, 0.0f, 12u, nullptr,       1.20f);
    u.eucalyptusLeaf = makeFastMat(scene, "IV2_EucalyptusLeaf", {0.14f, 0.22f, 0.13f}, 0.68f, 0.0f,  7u, nullptr,       1.10f);
    u.bluffSandstone = makeFastMat(scene, "IV2_BluffSandstone", {0.42f, 0.37f, 0.30f}, 0.90f, 0.0f,  2u, &lib.coastalSand,1.40f);
    u.stormWindowGlz = makeFastMat(scene, "IV2_StormWindowGlz", {0.12f, 0.16f, 0.19f}, 0.035f, 0.0f, 11u, nullptr,      0.60f);
    u.whiteTrim      = makeFastMat(scene, "IV2_WhiteTrim",      {0.89f, 0.88f, 0.85f}, 0.44f, 0.0f, 18u, &lib.shaker,     0.75f);
    u.drywall        = makeFastMat(scene, "IV2_Drywall",        {0.91f, 0.89f, 0.85f}, 0.82f, 0.0f, 18u, nullptr,      0.35f);
    u.ceilingPlaster = makeFastMat(scene, "IV2_CeilingPlaster", {0.94f, 0.93f, 0.90f}, 0.86f, 0.0f, 18u, nullptr,      0.28f);
    u.oakFloor       = makeFastMat(scene, "IV2_OakFloor",       {0.96f, 0.94f, 0.90f}, 0.46f, 0.0f, 17u, &lib.oak,        1.35f);
    u.oakFurniture   = makeFastMat(scene, "IV2_OakFurniture",   {0.86f, 0.76f, 0.62f}, 0.45f, 0.0f, 17u, &lib.oak,        1.15f);
    u.kitchenTile    = makeFastMat(scene, "IV2_KitchenTile",    {0.94f, 0.93f, 0.91f}, 0.48f, 0.0f, 19u, &lib.tile,       1.30f);
    u.quartzCounter  = makeFastMat(scene, "IV2_QuartzCounter",  {0.96f, 0.95f, 0.93f}, 0.40f, 0.0f, 19u, &lib.quartz,     0.65f);
    u.shakerCabinet  = makeFastMat(scene, "IV2_ShakerCabinet",  {0.82f, 0.85f, 0.83f}, 0.44f, 0.0f, 18u, &lib.shaker,     0.85f); // Soft coastal sage-white shaker
    u.doorWood       = makeFastMat(scene, "IV2_DoorWood",       {0.90f, 0.88f, 0.84f}, 0.45f, 0.0f, 18u, &lib.shaker,     0.90f);
    u.brassHardware  = makeFastMat(scene, "IV2_BrassHardware",  {0.78f, 0.62f, 0.30f}, 0.32f, 0.92f, 15u, nullptr,       0.80f);
    u.stainlessSteel = makeFastMat(scene, "IV2_StainlessSteel", {0.74f, 0.76f, 0.78f}, 0.28f, 0.94f, 15u, nullptr,       0.75f);
    u.sofaLinen      = makeFastMat(scene, "IV2_SofaLinen",      {0.84f, 0.80f, 0.73f}, 0.86f, 0.0f, 20u, &lib.linen,      1.35f);
    u.pillowSeafoam  = makeFastMat(scene, "IV2_PillowSeafoam",  {0.34f, 0.56f, 0.54f}, 0.84f, 0.0f, 20u, &lib.linen,      1.25f);
    u.pillowTerra    = makeFastMat(scene, "IV2_PillowTerra",    {0.72f, 0.36f, 0.23f}, 0.84f, 0.0f, 20u, &lib.linen,      1.25f);
    u.juteRug        = makeFastMat(scene, "IV2_JuteRug",        {0.68f, 0.58f, 0.44f}, 0.92f, 0.0f, 20u, &lib.linen,      1.75f);
    u.beddingWhite   = makeFastMat(scene, "IV2_BeddingWhite",   {0.91f, 0.89f, 0.85f}, 0.88f, 0.0f, 20u, &lib.linen,      1.15f);
    u.darkScreen     = makeFastMat(scene, "IV2_DarkScreen",     {0.03f, 0.035f, 0.04f}, 0.14f, 0.10f, 0u, nullptr,       0.50f);
    u.surfBoardCream = makeFastMat(scene, "IV2_SurfBoardCream", {0.93f, 0.86f, 0.70f}, 0.16f, 0.0f,  0u, nullptr,        0.40f);
    u.surfBoardTeal  = makeFastMat(scene, "IV2_SurfBoardTeal",  {0.18f, 0.56f, 0.58f}, 0.15f, 0.0f,  0u, nullptr,        0.40f);
    u.terracottaPot  = makeFastMat(scene, "IV2_TerracottaPot",  {0.66f, 0.34f, 0.21f}, 0.78f, 0.0f,  2u, &lib.stucco,    1.25f);
    u.indoorLeaf     = makeFastMat(scene, "IV2_IndoorLeaf",     {0.16f, 0.34f, 0.15f}, 0.46f, 0.0f,  7u, nullptr,        1.00f);
    u.lampShadeWarm  = makeFastMat(scene, "IV2_LampShadeWarm",  {0.98f, 0.90f, 0.74f}, 0.72f, 0.0f, 22u, nullptr,        0.50f);
    u.coastalArtBlue = makeFastMat(scene, "IV2_CoastalArtBlue", {0.26f, 0.49f, 0.62f}, 0.55f, 0.0f,  0u, nullptr,        0.40f);
    u.coastalArtGold = makeFastMat(scene, "IV2_CoastalArtGold", {0.82f, 0.64f, 0.42f}, 0.55f, 0.0f,  0u, nullptr,        0.40f);

    // Clear walk-in architectural glazing (transmission=0.96 -> OUTSIDE (0.5,0.7] so staticAlpha=0(), crystal-clear interior view!)
    MaterialEntry glass{};
    glass.name = "IV2_ClearGlass";
    glass.gpu.baseColor = glm::vec4(0.95f, 0.985f, 0.975f, 1.0f);
    glass.gpu.emissive = glm::vec4(0.0f);
    glass.gpu.subsurfaceColor = glm::vec4(0.0f);
    glass.gpu.roughness = 0.018f;
    glass.gpu.metallic = 0.0f;
    glass.gpu.ior = 1.52f;
    glass.gpu.transmission = 0.96f;
    glass.gpu.proceduralType = 0u;
    glass.gpu.gltfAlphaMode = 1u;
    glass.gpu.gltfAlphaFactor = 1.0f;
    glass.gpu.gltfAuthored = 1u | (23u << 8u); // Tag 23: clean architectural glass (no fake blind wash!)
    u.clearGlass = scene.addMaterial(std::move(glass));

    return u;
}

// =============================================================================
// 3. Procedural Architectural Geometry Builder (Chamfered, Curved, Non-Primitive!)
// =============================================================================

struct ArchBucket {
    std::vector<VertexGPU> verts;
    std::vector<u32> indices;

    void addTri(const glm::vec3& p0, const glm::vec3& p1, const glm::vec3& p2,
                const glm::vec2& uv0, const glm::vec2& uv1, const glm::vec2& uv2,
                f32 ao0 = 1.0f, f32 ao1 = 1.0f, f32 ao2 = 1.0f) {
        const glm::vec3 e1 = p1 - p0;
        const glm::vec3 e2 = p2 - p0;
        glm::vec3 n = glm::cross(e1, e2);
        const f32 len = glm::length(n);
        if (len < 1e-8f) return;
        n /= len;
        glm::vec3 t = (std::abs(n.y) < 0.9f) ? glm::normalize(glm::cross(glm::vec3(0.0f, 1.0f, 0.0f), n))
                                             : glm::vec3(1.0f, 0.0f, 0.0f);
        const u32 base = static_cast<u32>(verts.size());
        auto push = [&](const glm::vec3& p, const glm::vec2& uv, f32 ao) {
            VertexGPU v{};
            v.position = p;
            v.u = uv.x;
            v.v = uv.y;
            v.normal = n;
            v.tangent = glm::vec4(t, 1.0f);
            v.color = glm::vec4(ao, ao, ao, 1.0f);
            verts.push_back(v);
        };
        push(p0, uv0, ao0);
        push(p1, uv1, ao1);
        push(p2, uv2, ao2);
        indices.push_back(base + 0u);
        indices.push_back(base + 1u);
        indices.push_back(base + 2u);
    }

    void addQuad(const glm::vec3& p0, const glm::vec3& p1, const glm::vec3& p2, const glm::vec3& p3,
                 f32 uvScale = 0.5f, f32 ao0 = 1.0f, f32 ao1 = 1.0f, f32 ao2 = 1.0f, f32 ao3 = 1.0f) {
        const f32 w = glm::length(p1 - p0) * uvScale;
        const f32 h = glm::length(p3 - p0) * uvScale;
        addTri(p0, p1, p2, {0.0f, 0.0f}, {w, 0.0f}, {w, h}, ao0, ao1, ao2);
        addTri(p0, p2, p3, {0.0f, 0.0f}, {w, h}, {0.0f, h}, ao0, ao2, ao3);
    }

    // Chamfered/beveled architectural block (real 45-deg beveled top & side edges, bottom contact AO!)
    void addChamferedBox(glm::vec3 mn, glm::vec3 mx, f32 bevel = 0.014f, f32 uvScale = 0.5f,
                         f32 bottomAO = 0.84f, f32 topAO = 1.0f) {
        const glm::vec3 a = glm::min(mn, mx);
        const glm::vec3 bMax = glm::max(mn, mx);
        mn = a;
        mx = bMax;
        const glm::vec3 sz = mx - mn;
        if (sz.x < 1e-4f || sz.y < 1e-4f || sz.z < 1e-4f) return;
        const f32 b = std::min({bevel, sz.x * 0.28f, sz.y * 0.28f, sz.z * 0.28f});
        const f32 x0 = mn.x, x1 = mn.x + b, x2 = mx.x - b, x3 = mx.x;
        const f32 y0 = mn.y, y1 = mn.y + b, y2 = mx.y - b, y3 = mx.y;
        const f32 z0 = mn.z, z1 = mn.z + b, z2 = mx.z - b, z3 = mx.z;
        const f32 midAO = 0.5f * (bottomAO + topAO);

        // 6 main inset faces
        addQuad({x1, y3, z2}, {x2, y3, z2}, {x2, y3, z1}, {x1, y3, z1}, uvScale, topAO, topAO, topAO, topAO);         // +Y
        addQuad({x1, y0, z1}, {x2, y0, z1}, {x2, y0, z2}, {x1, y0, z2}, uvScale, bottomAO, bottomAO, bottomAO, bottomAO); // -Y
        addQuad({x1, y1, z3}, {x2, y1, z3}, {x2, y2, z3}, {x1, y2, z3}, uvScale, bottomAO, bottomAO, topAO, topAO);   // +Z
        addQuad({x2, y1, z0}, {x1, y1, z0}, {x1, y2, z0}, {x2, y2, z0}, uvScale, bottomAO, bottomAO, topAO, topAO);   // -Z
        addQuad({x3, y1, z2}, {x3, y1, z1}, {x3, y2, z1}, {x3, y2, z2}, uvScale, bottomAO, bottomAO, topAO, topAO);   // +X
        addQuad({x0, y1, z1}, {x0, y1, z2}, {x0, y2, z2}, {x0, y2, z1}, uvScale, bottomAO, bottomAO, topAO, topAO);   // -X

        if (b < 5e-4f) return;
        // 12 chamfered edge strips
        addQuad({x1, y2, z3}, {x2, y2, z3}, {x2, y3, z2}, {x1, y3, z2}, uvScale, topAO, topAO, topAO, topAO);         // top +Z
        addQuad({x2, y2, z0}, {x1, y2, z0}, {x1, y3, z1}, {x2, y3, z1}, uvScale, topAO, topAO, topAO, topAO);         // top -Z
        addQuad({x3, y2, z2}, {x3, y2, z1}, {x2, y3, z1}, {x2, y3, z2}, uvScale, topAO, topAO, topAO, topAO);         // top +X
        addQuad({x0, y2, z1}, {x0, y2, z2}, {x1, y3, z2}, {x1, y3, z1}, uvScale, topAO, topAO, topAO, topAO);         // top -X

        addQuad({x1, y0, z2}, {x2, y0, z2}, {x2, y1, z3}, {x1, y1, z3}, uvScale, bottomAO, bottomAO, midAO, midAO);   // bot +Z
        addQuad({x2, y0, z1}, {x1, y0, z1}, {x1, y1, z0}, {x2, y1, z0}, uvScale, bottomAO, bottomAO, midAO, midAO);   // bot -Z
        addQuad({x2, y0, z2}, {x2, y0, z1}, {x3, y1, z1}, {x3, y1, z2}, uvScale, bottomAO, bottomAO, midAO, midAO);   // bot +X
        addQuad({x1, y0, z1}, {x1, y0, z2}, {x0, y1, z2}, {x0, y1, z1}, uvScale, bottomAO, bottomAO, midAO, midAO);   // bot -X

        addQuad({x2, y1, z3}, {x3, y1, z2}, {x3, y2, z2}, {x2, y2, z3}, uvScale, bottomAO, bottomAO, topAO, topAO);   // vert +X+Z
        addQuad({x3, y1, z1}, {x2, y1, z0}, {x2, y2, z0}, {x3, y2, z1}, uvScale, bottomAO, bottomAO, topAO, topAO);   // vert +X-Z
        addQuad({x1, y1, z0}, {x0, y1, z1}, {x0, y2, z1}, {x1, y2, z0}, uvScale, bottomAO, bottomAO, topAO, topAO);   // vert -X-Z
        addQuad({x0, y1, z2}, {x1, y1, z3}, {x1, y2, z3}, {x0, y2, z2}, uvScale, bottomAO, bottomAO, topAO, topAO);   // vert -X+Z

        // 8 corner bevel triangles (watertight!)
        auto cTri = [&](glm::vec3 a, glm::vec3 c, glm::vec3 d, f32 ao) {
            addTri(a, c, d, {0.0f, 0.0f}, {b * uvScale, 0.0f}, {0.0f, b * uvScale}, ao, ao, ao);
        };
        cTri({x2, y2, z3}, {x3, y2, z2}, {x2, y3, z2}, topAO);
        cTri({x3, y2, z1}, {x2, y2, z0}, {x2, y3, z1}, topAO);
        cTri({x1, y2, z0}, {x0, y2, z1}, {x1, y3, z1}, topAO);
        cTri({x0, y2, z2}, {x1, y2, z3}, {x1, y3, z2}, topAO);

        cTri({x3, y1, z2}, {x2, y1, z3}, {x2, y0, z2}, bottomAO);
        cTri({x2, y1, z0}, {x3, y1, z1}, {x2, y0, z1}, bottomAO);
        cTri({x0, y1, z1}, {x1, y1, z0}, {x1, y0, z1}, bottomAO);
        cTri({x1, y1, z3}, {x0, y1, z2}, {x1, y0, z2}, bottomAO);
    }

    // Smooth vertical or arbitrary-axis cylinder / tapered lathe column (pipes, vents, table legs, lamps, pots)
    void addCylinder(glm::vec3 a, glm::vec3 b, f32 rA, f32 rB, int segs = 16, f32 uvScale = 1.0f, f32 aoA = 0.88f, f32 aoB = 1.0f) {
        const glm::vec3 axis = b - a;
        const f32 len = glm::length(axis);
        if (len < 1e-5f) return;
        const glm::vec3 dir = axis / len;
        const glm::vec3 up = (std::abs(dir.y) < 0.92f) ? glm::vec3(0.0f, 1.0f, 0.0f) : glm::vec3(1.0f, 0.0f, 0.0f);
        const glm::vec3 u = glm::normalize(glm::cross(up, dir));
        const glm::vec3 v = glm::cross(dir, u);
        for (int i = 0; i < segs; ++i) {
            const f32 t0 = (2.0f * kPi * i) / segs;
            const f32 t1 = (2.0f * kPi * (i + 1)) / segs;
            const glm::vec3 d0 = u * std::cos(t0) + v * std::sin(t0);
            const glm::vec3 d1 = u * std::cos(t1) + v * std::sin(t1);
            const glm::vec3 p00 = a + d0 * rA;
            const glm::vec3 p10 = a + d1 * rA;
            const glm::vec3 p11 = b + d1 * rB;
            const glm::vec3 p01 = b + d0 * rB;
            addQuad(p00, p10, p11, p01, uvScale, aoA, aoA, aoB, aoB);
            if (rB > 1e-4f) addTri(b, p01, p11, {0.5f, 0.5f}, {0.5f + 0.5f * std::cos(t0), 0.5f + 0.5f * std::sin(t0)},
                                   {0.5f + 0.5f * std::cos(t1), 0.5f + 0.5f * std::sin(t1)}, aoB, aoB, aoB);
            if (rA > 1e-4f) addTri(a, p10, p00, {0.5f, 0.5f}, {0.5f + 0.5f * std::cos(t1), 0.5f + 0.5f * std::sin(t1)},
                                   {0.5f + 0.5f * std::cos(t0), 0.5f + 0.5f * std::sin(t0)}, aoA, aoA, aoA);
        }
    }

    // Pillowed soft rounded cushion / sofa seat / throw pillow / folded duvet
    void addCushion(glm::vec3 center, glm::vec3 halfExt, f32 uvScale = 1.4f, f32 bottomAO = 0.78f) {
        constexpr int NX = 6, NY = 4, NZ = 6;
        // Generate pillowed superellipsoid grid around center
        auto evalP = [&](f32 u, f32 v, f32 w) -> glm::vec3 {
            // u,v,w in [-1, 1] projected softly toward rounded cushion crown
            const f32 r2 = u * u + v * v + w * w;
            const f32 inv = (r2 > 1e-6f) ? 1.0f / std::sqrt(r2) : 1.0f;
            const glm::vec3 sph(u * inv, v * inv, w * inv);
            const glm::vec3 box(u, v, w);
            const glm::vec3 blended = glm::mix(box, sph, 0.34f);
            // Slight crown puff in center
            const f32 crown = 1.0f + 0.14f * (1.0f - std::min(1.0f, u * u * 0.5f + w * w * 0.5f));
            return center + glm::vec3(blended.x * halfExt.x, blended.y * halfExt.y * crown, blended.z * halfExt.z);
        };
        auto face = [&](int axis, f32 sign, int na, int nb) {
            for (int ia = 0; ia < na; ++ia) {
                for (int ib = 0; ib < nb; ++ib) {
                    const f32 a0 = -1.0f + 2.0f * ia / na, a1 = -1.0f + 2.0f * (ia + 1) / na;
                    const f32 b0 = -1.0f + 2.0f * ib / nb, b1 = -1.0f + 2.0f * (ib + 1) / nb;
                    auto mk = [&](f32 a, f32 b) {
                        if (axis == 0) return evalP(sign, a, b);
                        if (axis == 1) return evalP(a, sign, b);
                        return evalP(a, b, sign);
                    };
                    glm::vec3 p0 = mk(a0, b0), p1 = mk(a1, b0), p2 = mk(a1, b1), p3 = mk(a0, b1);
                    if ((axis == 1 && sign > 0) || (axis == 0 && sign < 0) || (axis == 2 && sign < 0)) {
                        std::swap(p1, p3);
                    }
                    auto aoAt = [&](const glm::vec3& p) {
                        const f32 t = std::clamp((p.y - (center.y - halfExt.y)) / std::max(0.02f, 2.0f * halfExt.y), 0.0f, 1.0f);
                        return glm::mix(bottomAO, 1.0f, t);
                    };
                    addQuad(p0, p1, p2, p3, uvScale, aoAt(p0), aoAt(p1), aoAt(p2), aoAt(p3));
                }
            }
        };
        face(1,  1.0f, NX, NZ);
        face(1, -1.0f, NX, NZ);
        face(0,  1.0f, NY, NZ);
        face(0, -1.0f, NY, NZ);
        face(2,  1.0f, NX, NY);
        face(2, -1.0f, NX, NY);
    }

    // Shaped California twin-fin surfboard (parabolic outline + domed deck + rocker + swallow-tail!)
    void addSurfboard(glm::vec3 center, glm::vec3 axisLen, glm::vec3 axisWidth, f32 length = 1.98f, f32 width = 0.52f, f32 thick = 0.068f) {
        const glm::vec3 L = glm::normalize(axisLen);
        const glm::vec3 W = glm::normalize(axisWidth);
        const glm::vec3 N = glm::normalize(glm::cross(L, W));
        constexpr int NL = 14, NW = 8;
        auto pt = [&](int il, int iw, f32 side) -> glm::vec3 {
            const f32 tl = static_cast<f32>(il) / NL; // 0=tail, 1=nose
            const f32 tw = -1.0f + 2.0f * static_cast<f32>(iw) / NW;
            // Authentic surfboard outline: tapered round-pin nose, wide mid, slight swallow tail
            const f32 env = std::pow(std::sin(std::clamp(tl, 0.01f, 0.99f) * kPi), 0.58f) * (0.85f + 0.15f * std::sin(tl * kPi * 1.4f));
            const f32 halfW = (0.5f * width) * env;
            const f32 dome = std::sqrt(std::max(0.0f, 1.0f - tw * tw));
            const f32 rocker = 0.065f * std::pow(std::max(0.0f, tl - 0.55f) / 0.45f, 2.0f)
                             + 0.025f * std::pow(std::max(0.0f, 0.35f - tl) / 0.35f, 2.0f);
            const f32 zOff = side * (0.5f * thick) * env * (0.25f + 0.75f * dome) + rocker;
            return center + L * ((tl - 0.5f) * length) + W * (tw * halfW) + N * zOff;
        };
        for (int il = 0; il < NL; ++il) {
            for (int iw = 0; iw < NW; ++iw) {
                addQuad(pt(il, iw, 1.0f), pt(il + 1, iw, 1.0f), pt(il + 1, iw + 1, 1.0f), pt(il, iw + 1, 1.0f), 0.7f);
                addQuad(pt(il, iw + 1, -1.0f), pt(il + 1, iw + 1, -1.0f), pt(il + 1, iw, -1.0f), pt(il, iw, -1.0f), 0.7f);
            }
        }
        // Twin swept keel fins on underside
        for (f32 fs : {-0.12f, 0.12f}) {
            const glm::vec3 fBase = center - L * (length * 0.34f) + W * fs - N * (thick * 0.32f);
            const glm::vec3 fFront = fBase + L * 0.16f;
            const glm::vec3 fTip = fBase - L * 0.03f - N * 0.13f;
            addTri(fBase, fFront, fTip, {0.0f, 0.0f}, {0.2f, 0.0f}, {0.1f, 0.2f});
            addTri(fFront, fBase, fTip, {0.2f, 0.0f}, {0.0f, 0.0f}, {0.1f, 0.2f});
        }
    }

    // Sloped watertight roof deck (z0 -> y0, z1 -> y1) with thickness so bottom soffit is closed too!
    void addSlopedRoofSlab(f32 x0, f32 x1, f32 z0, f32 z1, f32 yAtZ0, f32 yAtZ1, f32 thick = 0.22f, f32 uvScale = 0.45f) {
        const glm::vec3 t00(x0, yAtZ0, z0), t10(x1, yAtZ0, z0), t11(x1, yAtZ1, z1), t01(x0, yAtZ1, z1);
        const glm::vec3 b00(x0, yAtZ0 - thick, z0), b10(x1, yAtZ0 - thick, z0), b11(x1, yAtZ1 - thick, z1), b01(x0, yAtZ1 - thick, z1);
        addQuad(t01, t11, t10, t00, uvScale, 1.0f, 1.0f, 1.0f, 1.0f);         // Top roof surface
        addQuad(b00, b10, b11, b01, uvScale, 0.72f, 0.72f, 0.72f, 0.72f);     // Closed underside soffit
        addQuad(b01, b11, t11, t01, uvScale, 0.76f, 0.76f, 0.95f, 0.95f);     // +Z fascia
        addQuad(b10, b00, t00, t10, uvScale, 0.76f, 0.76f, 0.95f, 0.95f);     // -Z fascia
        addQuad(b11, b10, t10, t11, uvScale, 0.76f, 0.76f, 0.95f, 0.95f);     // +X rake
        addQuad(b00, b01, t01, t00, uvScale, 0.76f, 0.76f, 0.95f, 0.95f);     // -X rake
    }
};

struct ArchBatch {
    std::unordered_map<u32, ArchBucket> buckets;
    ArchBucket& mat(u32 matId) { return buckets[matId]; }

    void flushStatic(Scene& scene, const std::string& prefix, bool castShadows = true) {
        for (auto& [matId, b] : buckets) {
            if (b.indices.empty()) continue;
            // Retain physical members when batching architectural materials.
            // Weld seam duplicates for connectivity only. Never weld their UVs.
            if(prefix=="IV2_6570Interior" || prefix=="IV2_RoofsAndHardware"){
                std::vector<u32> parent(b.indices.size()/3);
                std::iota(parent.begin(),parent.end(),0u);
                auto root=[&](u32 i){
                    while(i!=parent[i]){parent[i]=parent[parent[i]];i=parent[i];}
                    return i;
                };
                std::map<std::array<int,3>,u32> weld;
                for(u32 k=0;k<b.indices.size();++k){
                    const auto v=glm::ivec3(glm::round(b.verts[b.indices[k]].position*2000.f));
                    auto [it,added]=weld.emplace(std::array<int,3>{v.x,v.y,v.z},k/3);
                    if(!added) parent[root(k/3)]=root(it->second);
                }
                std::map<u32,ArchBatch> members;
                for(u32 k=0;k<b.indices.size();++k){
                    auto& part=members[root(k/3)].mat(matId);
                    part.indices.push_back(u32(part.verts.size()));
                    part.verts.push_back(b.verts[b.indices[k]]);
                }
                for(auto& [id,part]:members)
                    part.flushStatic(scene,prefix+"_member"+std::to_string(id),castShadows);
                continue;
            }
            MeshData mesh{};
            mesh.name = prefix + "_m" + std::to_string(matId);
            mesh.vertices = std::move(b.verts);
            mesh.indices = std::move(b.indices);
            mesh.dynamic = false;
            computeTangents(mesh);
            computeBounds(mesh);
            const u32 meshId = scene.addMesh(std::move(mesh));

            const Entity e = scene.registry().create();
            Transform tf{};
            scene.registry().emplace<Transform>(e, tf);
            scene.registry().emplace<PrevTransform>(e, PrevTransform{glm::mat4(1.0f)});
            scene.registry().emplace<MeshRenderer>(e, MeshRenderer{meshId, matId, true, castShadows, true, true});
        }
        buckets.clear();
    }

    // Flush into a DynamicPropGroup (local coordinates relative to door pivot, resident static BLAS, 0 refits!)
    void flushToPropGroup(Scene& scene, const std::string& prefix, Scene::DynamicPropGroup& outGroup) {
        for (auto& [matId, b] : buckets) {
            if (b.indices.empty()) continue;
            MeshData mesh{};
            mesh.name = prefix + "_m" + std::to_string(matId);
            mesh.vertices = std::move(b.verts);
            mesh.indices = std::move(b.indices);
            mesh.dynamic = false; // Rigid BLAS, transformed via TLAS instance matrix (zero BLAS refit!)
            computeTangents(mesh);
            computeBounds(mesh);
            const u32 meshId = scene.addMesh(std::move(mesh));

            const Entity e = scene.registry().create();
            Transform tf{};
            scene.registry().emplace<Transform>(e, tf);
            scene.registry().emplace<PrevTransform>(e, PrevTransform{glm::mat4(1.0f)});
            scene.registry().emplace<MeshRenderer>(e, MeshRenderer{meshId, matId, true, true, true, true});
            outGroup.entries.push_back({e, glm::mat4(1.0f)});
        }
        buckets.clear();
    }
};

// =============================================================================
// 4. Composite Architectural Prefabs (Parapets, Rooftop HVAC, Skylights, Gutters,
//    Hardware, Furniture, Stairs, Shaker Doors, Aluminum Sliders)
// =============================================================================

void addBeveledParapetRing(ArchBatch& batch, u32 wallMat, u32 copingMat,
                           f32 x0, f32 x1, f32 z0, f32 z1, f32 deckY, f32 parapetH = 0.44f, f32 wallT = 0.24f,
                           bool includeFrontZ1 = true) {
    const f32 yTop = deckY + parapetH;
    // Parapet curb walls using the building's EXACT exterior stucco material (zero mixed wall materials!)
    batch.mat(wallMat).addChamferedBox({x0, deckY - 0.22f, z0}, {x1, yTop, z0 + wallT}, 0.012f, 0.45f, 0.80f, 0.96f);
    if (includeFrontZ1) {
        batch.mat(wallMat).addChamferedBox({x0, deckY - 0.22f, z1 - wallT}, {x1, yTop, z1}, 0.012f, 0.45f, 0.80f, 0.96f);
    }
    const f32 zSideEnd = includeFrontZ1 ? (z1 - wallT) : z1;
    batch.mat(wallMat).addChamferedBox({x0, deckY - 0.22f, z0 + wallT}, {x0 + wallT, yTop, zSideEnd}, 0.012f, 0.45f, 0.80f, 0.96f);
    batch.mat(wallMat).addChamferedBox({x1 - wallT, deckY - 0.22f, z0 + wallT}, {x1, yTop, zSideEnd}, 0.012f, 0.45f, 0.80f, 0.96f);

    // Overhanging beveled galvanized metal coping caps with crisp drip-edge overhang (1mm inset Z-end prevents corner Z-fighting!)
    const f32 cOver = 0.032f;
    const f32 cH = 0.068f;
    batch.mat(copingMat).addChamferedBox({x0 - cOver, yTop, z0 - cOver}, {x1 + cOver, yTop + cH, z0 + wallT + cOver}, 0.014f, 0.6f, 0.86f, 1.0f);
    if (includeFrontZ1) {
        batch.mat(copingMat).addChamferedBox({x0 - cOver, yTop, z1 - wallT - cOver}, {x1 + cOver, yTop + cH, z1 + cOver}, 0.014f, 0.6f, 0.86f, 1.0f);
    }
    const f32 cSideStart = z0 + wallT + cOver + 0.002f;
    const f32 cSideEnd   = includeFrontZ1 ? (z1 - wallT - cOver - 0.002f) : zSideEnd;
    batch.mat(copingMat).addChamferedBox({x0 - cOver, yTop, cSideStart}, {x0 + wallT + cOver, yTop + cH, cSideEnd}, 0.014f, 0.6f, 0.86f, 1.0f);
    batch.mat(copingMat).addChamferedBox({x1 - wallT - cOver, yTop, cSideStart}, {x1 + cOver, yTop + cH, cSideEnd}, 0.014f, 0.6f, 0.86f, 1.0f);
}

void addRooftopHvacUnit(ArchBatch& batch, const UpgradeMaterials& M, glm::vec3 baseCenter) {
    const f32 cx = baseCenter.x, cy = baseCenter.y, cz = baseCenter.z;
    // Chamfered concrete equipment pad + rubber anti-vibration isolation feet
    batch.mat(M.foundationConc).addChamferedBox({cx - 0.56f, cy, cz - 0.56f}, {cx + 0.56f, cy + 0.085f, cz + 0.56f}, 0.015f, 0.8f, 0.78f, 0.96f);
    for (f32 sx : {-0.38f, 0.38f}) {
        for (f32 sz : {-0.38f, 0.38f}) {
            batch.mat(M.darkBronze).addChamferedBox({cx + sx - 0.055f, cy + 0.085f, cz + sz - 0.055f},
                                                    {cx + sx + 0.055f, cy + 0.135f, cz + sz + 0.055f}, 0.008f, 1.0f, 0.72f, 0.90f);
        }
    }
    // Lower condensate drip pan & corner structural posts + recessed inner dark fin-coil core
    batch.mat(M.galvMetal).addChamferedBox({cx - 0.43f, cy + 0.135f, cz - 0.43f}, {cx + 0.43f, cy + 0.21f, cz + 0.43f}, 0.014f, 0.8f, 0.78f, 0.96f);
    batch.mat(M.darkBronze).addChamferedBox({cx - 0.39f, cy + 0.20f, cz - 0.39f}, {cx + 0.39f, cy + 0.79f, cz + 0.39f}, 0.012f, 1.2f, 0.62f, 0.78f);
    for (f32 sx : {-0.405f, 0.405f}) {
        for (f32 sz : {-0.405f, 0.405f}) {
            batch.mat(M.galvMetal).addChamferedBox({cx + sx - 0.042f, cy + 0.19f, cz + sz - 0.042f},
                                                   {cx + sx + 0.042f, cy + 0.86f, cz + sz + 0.042f}, 0.012f, 1.0f, 0.82f, 0.98f);
        }
    }
    // Stamped steel louvered grille slats around all 4 condenser faces (exposing recessed dark aluminum fins behind!)
    for (int li = 0; li < 7; ++li) {
        const f32 ly = cy + 0.24f + li * 0.078f;
        batch.mat(M.galvMetal).addChamferedBox({cx - 0.438f, ly, cz - 0.365f}, {cx - 0.410f, ly + 0.026f, cz + 0.365f}, 0.004f, 1.2f);
        batch.mat(M.galvMetal).addChamferedBox({cx + 0.410f, ly, cz - 0.365f}, {cx + 0.438f, ly + 0.026f, cz + 0.365f}, 0.004f, 1.2f);
        batch.mat(M.galvMetal).addChamferedBox({cx - 0.365f, ly, cz - 0.438f}, {cx + 0.365f, ly + 0.026f, cz - 0.410f}, 0.004f, 1.2f);
        batch.mat(M.galvMetal).addChamferedBox({cx - 0.365f, ly, cz + 0.410f}, {cx + 0.365f, ly + 0.026f, cz + 0.438f}, 0.004f, 1.2f);
    }
    // Stamped top deck plate with circular fan aperture rim
    batch.mat(M.galvMetal).addChamferedBox({cx - 0.44f, cy + 0.79f, cz - 0.44f}, {cx + 0.44f, cy + 0.865f, cz + 0.44f}, 0.018f, 0.8f, 0.85f, 1.0f);
    // Recessed dark fan chamber + central motor hub + 4 pitched aluminum fan blades!
    batch.mat(M.darkBronze).addCylinder({cx, cy + 0.858f, cz}, {cx, cy + 0.875f, cz}, 0.305f, 0.305f, 24, 1.0f, 0.55f, 0.65f);
    batch.mat(M.stainlessSteel).addCylinder({cx, cy + 0.87f, cz}, {cx, cy + 0.915f, cz}, 0.068f, 0.052f, 14, 1.0f, 0.86f, 1.0f);
    for (int bi = 0; bi < 4; ++bi) {
        const f32 ang = (0.5f * kPi * bi) + 0.35f;
        const glm::vec3 radDir(std::cos(ang), 0.0f, std::sin(ang));
        const glm::vec3 tanDir(-radDir.z, 0.0f, radDir.x);
        const glm::vec3 r0 = glm::vec3(cx, cy + 0.882f, cz) + radDir * 0.06f;
        const glm::vec3 r1 = glm::vec3(cx, cy + 0.892f, cz) + radDir * 0.275f;
        const glm::vec3 p0 = r0 - tanDir * 0.032f - glm::vec3(0.0f, 0.010f, 0.0f);
        const glm::vec3 p1 = r1 - tanDir * 0.068f - glm::vec3(0.0f, 0.016f, 0.0f);
        const glm::vec3 p2 = r1 + tanDir * 0.068f + glm::vec3(0.0f, 0.016f, 0.0f);
        const glm::vec3 p3 = r0 + tanDir * 0.032f + glm::vec3(0.0f, 0.010f, 0.0f);
        batch.mat(M.galvMetal).addQuad(p0, p1, p2, p3, 1.5f);
        batch.mat(M.galvMetal).addQuad(p0, p3, p2, p1, 1.5f);
    }
    // Concentric wire fan-guard rings + 4 radial wire guard struts
    for (f32 gr : {0.14f, 0.22f, 0.30f}) {
        constexpr int kSegs = 20;
        for (int s = 0; s < kSegs; ++s) {
            const f32 a0 = (2.0f * kPi * s) / kSegs;
            const f32 a1 = (2.0f * kPi * (s + 1)) / kSegs;
            batch.mat(M.darkBronze).addCylinder({cx + std::cos(a0) * gr, cy + 0.916f, cz + std::sin(a0) * gr},
                                                {cx + std::cos(a1) * gr, cy + 0.916f, cz + std::sin(a1) * gr}, 0.0055f, 0.0055f, 6);
        }
    }
    for (int ri = 0; ri < 4; ++ri) {
        const f32 a = 0.5f * kPi * ri;
        batch.mat(M.darkBronze).addCylinder({cx + std::cos(a) * 0.06f, cy + 0.918f, cz + std::sin(a) * 0.06f},
                                            {cx + std::cos(a) * 0.33f, cy + 0.870f, cz + std::sin(a) * 0.33f}, 0.006f, 0.006f, 6);
    }
    // Insulated black suction line + bare copper/brass liquid line curving into flashed roof pitch-pocket + electrical disconnect box
    batch.mat(M.darkBronze).addCylinder({cx + 0.42f, cy + 0.28f, cz - 0.06f}, {cx + 0.72f, cy + 0.28f, cz - 0.06f}, 0.024f, 0.024f, 10);
    batch.mat(M.darkBronze).addCylinder({cx + 0.72f, cy, cz - 0.06f}, {cx + 0.72f, cy + 0.29f, cz - 0.06f}, 0.026f, 0.026f, 10);
    batch.mat(M.brassHardware).addCylinder({cx + 0.42f, cy + 0.23f, cz + 0.04f}, {cx + 0.70f, cy + 0.23f, cz + 0.04f}, 0.011f, 0.011f, 8);
    batch.mat(M.brassHardware).addCylinder({cx + 0.70f, cy, cz + 0.04f}, {cx + 0.70f, cy + 0.24f, cz + 0.04f}, 0.011f, 0.011f, 8);
    batch.mat(M.galvMetal).addChamferedBox({cx + 0.64f, cy, cz - 0.14f}, {cx + 0.82f, cy + 0.12f, cz + 0.14f}, 0.010f, 1.2f);
    // Side NEMA service disconnect box
    batch.mat(M.galvMetal).addChamferedBox({cx + 0.43f, cy + 0.42f, cz + 0.14f}, {cx + 0.52f, cy + 0.64f, cz + 0.32f}, 0.008f, 1.2f);
}

void addRoofVentStack(ArchBatch& batch, const UpgradeMaterials& M, glm::vec3 basePos, f32 height = 0.68f, f32 rad = 0.068f) {
    // Flashed conical boot
    batch.mat(M.galvMetal).addCylinder(basePos, basePos + glm::vec3(0.0f, 0.14f, 0.0f), rad * 2.1f, rad * 1.15f, 14, 1.0f, 0.78f, 0.96f);
    // Vertical galvanized flue pipe
    batch.mat(M.galvMetal).addCylinder(basePos + glm::vec3(0.0f, 0.12f, 0.0f), basePos + glm::vec3(0.0f, height, 0.0f), rad, rad, 14, 1.0f, 0.86f, 0.98f);
    // Conical rain cap above pipe
    batch.mat(M.galvMetal).addCylinder(basePos + glm::vec3(0.0f, height + 0.05f, 0.0f), basePos + glm::vec3(0.0f, height + 0.12f, 0.0f), rad * 2.1f, rad * 0.25f, 14, 1.0f, 0.82f, 1.0f);
}

void addSkylightAssembly(ArchBatch& batch, const UpgradeMaterials& M, f32 x0, f32 x1, f32 z0, f32 z1, f32 roofY, bool openShaftBelow = false) {
    const f32 cT = 0.10f;
    const f32 cH = 0.24f;
    // Flashed aluminum/bronze skylight curb perimeter
    batch.mat(M.darkBronze).addChamferedBox({x0, roofY - 0.06f, z0}, {x1, roofY + cH, z0 + cT}, 0.012f, 0.8f);
    batch.mat(M.darkBronze).addChamferedBox({x0, roofY - 0.06f, z1 - cT}, {x1, roofY + cH, z1}, 0.012f, 0.8f);
    batch.mat(M.darkBronze).addChamferedBox({x0, roofY - 0.06f, z0 + cT}, {x0 + cT, roofY + cH, z1 - cT}, 0.012f, 0.8f);
    batch.mat(M.darkBronze).addChamferedBox({x1 - cT, roofY - 0.06f, z0 + cT}, {x1, roofY + cH, z1 - cT}, 0.012f, 0.8f);
    // Top cap frame + center mullion
    const f32 mx = 0.5f * (x0 + x1);
    batch.mat(M.darkBronze).addChamferedBox({mx - 0.025f, roofY + cH - 0.02f, z0 + cT}, {mx + 0.025f, roofY + cH + 0.04f, z1 - cT}, 0.008f, 1.0f);
    // Clear architectural skylight glazing pane (lets real sunbeams stream down the interior stairs!)
    batch.mat(M.clearGlass).addChamferedBox({x0 + cT * 0.7f, roofY + cH - 0.01f, z0 + cT * 0.7f},
                                            {x1 - cT * 0.7f, roofY + cH + 0.018f, z1 - cT * 0.7f}, 0.002f, 0.5f);
    if (openShaftBelow) {
        // White painted interior drywall light-well shaft flush down to 2F ceiling plane (no hanging / Z-fighting!)
        const f32 shaftBot = roofY - 0.22f;
        batch.mat(M.drywall).addChamferedBox({x0 + 0.002f, shaftBot, z0 + 0.002f}, {x1 - 0.002f, roofY - 0.01f, z0 + cT}, 0.006f, 0.6f, 0.92f, 1.0f);
        batch.mat(M.drywall).addChamferedBox({x0 + 0.002f, shaftBot, z1 - cT}, {x1 - 0.002f, roofY - 0.01f, z1 - 0.002f}, 0.006f, 0.6f, 0.92f, 1.0f);
        batch.mat(M.drywall).addChamferedBox({x0 + 0.002f, shaftBot, z0 + cT}, {x0 + cT, roofY - 0.01f, z1 - cT}, 0.006f, 0.6f, 0.92f, 1.0f);
        batch.mat(M.drywall).addChamferedBox({x1 - cT, shaftBot, z0 + cT}, {x1 - 0.002f, roofY - 0.01f, z1 - cT}, 0.006f, 0.6f, 0.92f, 1.0f);
    }
}

void addPostShoeAndBracket(ArchBatch& batch, const UpgradeMaterials& M, f32 px, f32 pyBase, f32 pyTop, f32 pz, f32 postHalf = 0.072f) {
    // Simpson-style galvanized post base shoe + side anchor flanges
    batch.mat(M.galvMetal).addChamferedBox({px - postHalf - 0.018f, pyBase, pz - postHalf - 0.018f},
                                           {px + postHalf + 0.018f, pyBase + 0.025f, pz + postHalf + 0.018f}, 0.005f, 1.5f, 0.72f, 0.92f);
    batch.mat(M.galvMetal).addChamferedBox({px - postHalf - 0.014f, pyBase + 0.02f, pz - postHalf * 0.7f},
                                           {px + postHalf + 0.014f, pyBase + 0.145f, pz + postHalf * 0.7f}, 0.005f, 1.5f, 0.78f, 0.95f);
    // Upper post-to-beam saddle bracket
    batch.mat(M.galvMetal).addChamferedBox({px - postHalf - 0.016f, pyTop - 0.12f, pz - postHalf - 0.016f},
                                           {px + postHalf + 0.016f, pyTop + 0.04f, pz + postHalf + 0.016f}, 0.006f, 1.5f, 0.80f, 0.95f);
}

void addGutterAndDownspout(ArchBatch& batch, const UpgradeMaterials& M, f32 x0, f32 x1, f32 eaveY, f32 zFront, f32 groundY, bool spoutOnRight) {
    // Continuous beveled aluminum eave gutter
    batch.mat(M.galvMetal).addChamferedBox({x0, eaveY - 0.09f, zFront}, {x1, eaveY + 0.02f, zFront + 0.11f}, 0.014f, 0.8f, 0.78f, 0.98f);
    // End caps + fascia hanger brackets
    const int nBrackets = std::max(3, static_cast<int>((x1 - x0) / 1.4f));
    for (int i = 0; i <= nBrackets; ++i) {
        const f32 bx = x0 + (x1 - x0) * static_cast<f32>(i) / nBrackets;
        batch.mat(M.darkBronze).addChamferedBox({bx - 0.015f, eaveY - 0.10f, zFront - 0.01f}, {bx + 0.015f, eaveY + 0.03f, zFront + 0.12f}, 0.004f, 1.5f);
    }
    // Vertical corrugated downspout with upper elbow, wall mounting straps & concrete splash block!
    const f32 sx = spoutOnRight ? (x1 - 0.16f) : (x0 + 0.16f);
    const f32 sz = zFront - 0.06f;
    batch.mat(M.galvMetal).addCylinder({sx, eaveY - 0.06f, zFront + 0.05f}, {sx, eaveY - 0.24f, sz}, 0.042f, 0.042f, 10);
    batch.mat(M.galvMetal).addCylinder({sx, groundY + 0.14f, sz}, {sx, eaveY - 0.22f, sz}, 0.038f, 0.038f, 12);
    // Kickout shoe at bottom
    batch.mat(M.galvMetal).addCylinder({sx, groundY + 0.15f, sz}, {sx, groundY + 0.05f, sz + 0.22f}, 0.040f, 0.042f, 10);
    // Wall straps
    for (f32 sy = groundY + 1.2f; sy < eaveY - 0.5f; sy += 1.6f) {
        batch.mat(M.darkBronze).addChamferedBox({sx - 0.065f, sy - 0.016f, sz - 0.045f}, {sx + 0.065f, sy + 0.016f, sz + 0.045f}, 0.004f, 1.5f);
    }
    // Concrete splash block at base
    batch.mat(M.foundationConc).addChamferedBox({sx - 0.14f, groundY, sz + 0.04f}, {sx + 0.14f, groundY + 0.055f, sz + 0.52f}, 0.012f, 1.0f, 0.72f, 0.95f);
}

void addCoastalSconceLantern(ArchBatch& batch, const UpgradeMaterials& M, glm::vec3 wallPos, f32 normalZ) {
    const f32 s = (normalZ >= 0.0f) ? 1.0f : -1.0f;
    const f32 x = wallPos.x, y = wallPos.y, z = wallPos.z;
    // Backplate
    batch.mat(M.darkBronze).addChamferedBox({x - 0.065f, y - 0.11f, z}, {x + 0.065f, y + 0.11f, z + s * 0.03f}, 0.008f, 1.5f);
    // Arm + metal dome hood
    batch.mat(M.darkBronze).addCylinder({x, y + 0.04f, z + s * 0.02f}, {x, y + 0.06f, z + s * 0.18f}, 0.012f, 0.012f, 8);
    batch.mat(M.darkBronze).addCylinder({x, y + 0.04f, z + s * 0.18f}, {x, y + 0.10f, z + s * 0.18f}, 0.115f, 0.035f, 14);
    // Warm diffuser glass globe (Tag 22 gentle warm glow, 0 emissive triangles!)
    batch.mat(M.lampShadeWarm).addCylinder({x, y - 0.08f, z + s * 0.18f}, {x, y + 0.04f, z + s * 0.18f}, 0.055f, 0.065f, 12);
}

void addIndoorPottedPlant(ArchBatch& batch, const UpgradeMaterials& M, glm::vec3 floorPos, f32 scale = 1.0f) {
    const f32 x = floorPos.x, y = floorPos.y, z = floorPos.z;
    // Sculpted terracotta tapered planter pot with rim lip
    batch.mat(M.terracottaPot).addCylinder({x, y, z}, {x, y + 0.34f * scale, z}, 0.14f * scale, 0.195f * scale, 16, 1.2f, 0.72f, 0.96f);
    batch.mat(M.terracottaPot).addCylinder({x, y + 0.31f * scale, z}, {x, y + 0.37f * scale, z}, 0.21f * scale, 0.21f * scale, 16, 1.2f, 0.85f, 1.0f);
    // Organic radiating arched stems & broad leaves
    for (int i = 0; i < 9; ++i) {
        const f32 ang = (2.0f * kPi * i) / 9.0f + 0.35f;
        const f32 h = (0.58f + 0.32f * (i % 3) * 0.5f) * scale;
        const f32 r = (0.20f + 0.16f * ((i + 1) % 3) * 0.5f) * scale;
        const glm::vec3 dir(std::cos(ang), 0.0f, std::sin(ang));
        const glm::vec3 side(-dir.z, 0.0f, dir.x);
        const glm::vec3 tip = glm::vec3(x, y + h, z) + dir * r;
        batch.mat(M.indoorLeaf).addCylinder({x, y + 0.32f * scale, z}, tip, 0.011f * scale, 0.006f * scale, 6);
        // Sculpted diamond leaf blade
        const glm::vec3 l0 = tip - dir * (0.04f * scale);
        const glm::vec3 l1 = tip + dir * (0.09f * scale) + side * (0.095f * scale) - glm::vec3(0.0f, 0.03f * scale, 0.0f);
        const glm::vec3 l2 = tip + dir * (0.24f * scale) - glm::vec3(0.0f, 0.09f * scale, 0.0f);
        const glm::vec3 l3 = tip + dir * (0.09f * scale) - side * (0.095f * scale) - glm::vec3(0.0f, 0.03f * scale, 0.0f);
        batch.mat(M.indoorLeaf).addQuad(l0, l1, l2, l3, 1.0f, 0.84f, 0.96f, 1.0f, 0.96f);
        batch.mat(M.indoorLeaf).addQuad(l0, l3, l2, l1, 1.0f, 0.78f, 0.88f, 0.92f, 0.88f);
    }
}

// =============================================================================
// 5. Interactive Sliding Glass Door & Shaker Hinged Door Constructors
// =============================================================================

void spawnInteractiveSliderDoor(Scene& scene, const UpgradeMaterials& M,
                                const std::string& label,
                                f32 x0, f32 x1, f32 y0, f32 y1, f32 zCenter,
                                bool slideRight) {
    // Left half = fixed aluminum+glass panel (static); right half (or left if !slideRight) = live dynamic sliding door!
    const f32 midX = 0.5f * (x0 + x1);
    const f32 frameT = 0.055f;
    const f32 panelDepth = 0.048f;

    // 1. Static outer aluminum track frame + fixed half-panel (flush ADA low-threshold track!)
    ArchBatch stat{};
    // Flush recessed bottom sill track + top header + side jambs (<= 1.0 cm threshold lip, zero ankle snag!)
    stat.mat(M.darkBronze).addChamferedBox({x0 - 0.03f, y0 - 0.03f, zCenter - 0.065f}, {x1 + 0.03f, y0 + 0.008f, zCenter + 0.065f}, 0.004f, 1.0f, 0.78f, 0.95f);
    stat.mat(M.darkBronze).addChamferedBox({x0 - 0.03f, y1 - 0.035f, zCenter - 0.065f}, {x1 + 0.03f, y1 + 0.03f, zCenter + 0.065f}, 0.006f, 1.0f, 0.85f, 0.95f);
    stat.mat(M.darkBronze).addChamferedBox({x0 - 0.03f, y0, zCenter - 0.065f}, {x0 + 0.035f, y1, zCenter + 0.065f}, 0.006f, 1.0f, 0.82f, 0.95f);
    stat.mat(M.darkBronze).addChamferedBox({x1 - 0.035f, y0, zCenter - 0.065f}, {x1 + 0.03f, y1, zCenter + 0.065f}, 0.006f, 1.0f, 0.82f, 0.95f);

    // Fixed panel occupies one half (slightly inset on back track Z - 0.025)
    const f32 fx0 = slideRight ? x0 + 0.025f : midX - 0.025f;
    const f32 fx1 = slideRight ? midX + 0.025f : x1 - 0.025f;
    const f32 fz = zCenter - 0.024f;
    stat.mat(M.darkBronze).addChamferedBox({fx0, y0 + 0.028f, fz - panelDepth * 0.5f}, {fx0 + frameT, y1 - 0.028f, fz + panelDepth * 0.5f}, 0.005f, 1.2f);
    stat.mat(M.darkBronze).addChamferedBox({fx1 - frameT, y0 + 0.028f, fz - panelDepth * 0.5f}, {fx1, y1 - 0.028f, fz + panelDepth * 0.5f}, 0.005f, 1.2f);
    stat.mat(M.darkBronze).addChamferedBox({fx0 + frameT, y0 + 0.028f, fz - panelDepth * 0.5f}, {fx1 - frameT, y0 + 0.088f, fz + panelDepth * 0.5f}, 0.005f, 1.2f);
    stat.mat(M.darkBronze).addChamferedBox({fx0 + frameT, y1 - 0.088f, fz - panelDepth * 0.5f}, {fx1 - frameT, y1 - 0.028f, fz + panelDepth * 0.5f}, 0.005f, 1.2f);
    stat.mat(M.clearGlass).addChamferedBox({fx0 + frameT - 0.005f, y0 + 0.084f, fz - 0.006f}, {fx1 - frameT + 0.005f, y1 - 0.084f, fz + 0.006f}, 0.001f, 0.5f);
    stat.flushStatic(scene, "IV2_SliderFrame_" + label);

    // 2. Live Openable Sliding Leaf (centered locally around pivot at closed leaf center!)
    const f32 sx0 = slideRight ? midX - 0.025f : x0 + 0.025f;
    const f32 sx1 = slideRight ? x1 - 0.025f : midX + 0.025f;
    const f32 leafW = sx1 - sx0;
    const f32 leafH = (y1 - 0.028f) - (y0 + 0.028f);
    const glm::vec3 pivot(0.5f * (sx0 + sx1), 0.5f * (y0 + y1), zCenter + 0.024f);
    const f32 hw = 0.5f * leafW;
    const f32 hh = 0.5f * leafH;

    ArchBatch dyn{};
    // Aluminum perimeter stiles & rails
    dyn.mat(M.darkBronze).addChamferedBox({-hw, -hh, -panelDepth * 0.5f}, {-hw + frameT, hh, panelDepth * 0.5f}, 0.006f, 1.2f);
    dyn.mat(M.darkBronze).addChamferedBox({hw - frameT, -hh, -panelDepth * 0.5f}, {hw, hh, panelDepth * 0.5f}, 0.006f, 1.2f);
    dyn.mat(M.darkBronze).addChamferedBox({-hw + frameT, -hh, -panelDepth * 0.5f}, {hw - frameT, -hh + 0.065f, panelDepth * 0.5f}, 0.006f, 1.2f);
    dyn.mat(M.darkBronze).addChamferedBox({-hw + frameT, hh - 0.065f, -panelDepth * 0.5f}, {hw - frameT, hh, panelDepth * 0.5f}, 0.006f, 1.2f);
    // Clear tempered glass pane
    dyn.mat(M.clearGlass).addChamferedBox({-hw + frameT - 0.005f, -hh + 0.060f, -0.006f}, {hw - frameT + 0.005f, hh - 0.060f, 0.006f}, 0.001f, 0.5f);
    // Dual interior/exterior brushed stainless pull handles on leading stile!
    const f32 hx = slideRight ? (hw - 0.032f) : (-hw + 0.032f);
    for (f32 hzSign : {-1.0f, 1.0f}) {
        dyn.mat(M.stainlessSteel).addChamferedBox({hx - 0.014f, -0.22f, hzSign * 0.044f}, {hx + 0.014f, 0.14f, hzSign * 0.066f}, 0.005f, 1.5f);
        dyn.mat(M.stainlessSteel).addChamferedBox({hx - 0.012f, -0.21f, hzSign * 0.022f}, {hx + 0.012f, -0.18f, hzSign * 0.048f}, 0.004f, 1.5f);
        dyn.mat(M.stainlessSteel).addChamferedBox({hx - 0.012f, 0.11f, hzSign * 0.022f}, {hx + 0.012f, 0.14f, hzSign * 0.048f}, 0.004f, 1.5f);
    }

    Scene::InteractiveDoor door{};
    door.label = label;
    door.kind = Scene::DoorKind::Sliding;
    door.pivotWorld = pivot;
    // Slide smoothly right across the fixed panel (leaves wide >= 0.90 m open doorway!)
    const f32 slideDist = std::max(0.90f, leafW - 0.06f);
    door.slideDeltaWorld = glm::vec3(slideRight ? -slideDist : slideDist, 0.0f, 0.0f);
    door.colliderLocalCenter = glm::vec3(0.0f);
    door.colliderHalfExtents = glm::vec3(hw, hh, 0.045f);
    door.paneOpening={hw-frameT,hh-.065f};
    door.interactAnchorLocal = glm::vec3(0.0f, (y0 + 1.08f) - pivot.y, 0.0f);
    door.interactAnchorWorld = glm::vec3(pivot.x, y0 + 1.08f, zCenter);
    door.pushable = true;
    dyn.flushToPropGroup(scene, "IV2_SliderLeaf_" + label, door.prop);
    for (u32 ei = 0; ei < static_cast<u32>(door.prop.entries.size()); ++ei) {
        const Entity pe = door.prop.entries[ei].entity;
        if (pe != INVALID_ENTITY && scene.registry().has<MeshRenderer>(pe) &&
            scene.registry().get<MeshRenderer>(pe).materialId == M.clearGlass) {
            door.glassSubEntryIdx = ei;
            break;
        }
    }
    scene.addInteractiveDoor(std::move(door));
}

void spawnInteractiveHingedDoor(Scene& scene, const UpgradeMaterials& M,
                                const std::string& label,
                                glm::vec3 hingeWorld, f32 width, f32 height,
                                f32 closedYawRad, f32 maxOpenAngleRad,
                                bool isGardenGate = false) {
    // Leaf extends along local +X from 0..width, height 0..height, centered in Z (-0.022..+0.022)
    const f32 t = isGardenGate ? 0.036f : 0.044f;
    ArchBatch dyn{};
    const u32 leafMat = isGardenGate ? M.whiteTrim : M.doorWood;

    if (isGardenGate) {
        // Coastal louvered/slatted white garden gate (stiles, rails, diagonal brace, slatted pickets, black iron latch!)
        dyn.mat(leafMat).addChamferedBox({0.0f, 0.02f, -t * 0.5f}, {0.085f, height, t * 0.5f}, 0.006f, 1.0f);
        dyn.mat(leafMat).addChamferedBox({width - 0.085f, 0.02f, -t * 0.5f}, {width, height, t * 0.5f}, 0.006f, 1.0f);
        dyn.mat(leafMat).addChamferedBox({0.08f, 0.08f, -t * 0.45f}, {width - 0.08f, 0.19f, t * 0.45f}, 0.006f, 1.0f);
        dyn.mat(leafMat).addChamferedBox({0.08f, height - 0.18f, -t * 0.45f}, {width - 0.08f, height - 0.06f, t * 0.45f}, 0.006f, 1.0f);
        dyn.mat(leafMat).addChamferedBox({0.08f, height * 0.48f, -t * 0.45f}, {width - 0.08f, height * 0.55f, t * 0.45f}, 0.006f, 1.0f);
        const int slats = 7;
        for (int i = 0; i < slats; ++i) {
            const f32 sx0 = 0.095f + (width - 0.19f) * static_cast<f32>(i) / slats + 0.008f;
            const f32 sx1 = 0.095f + (width - 0.19f) * static_cast<f32>(i + 1) / slats - 0.008f;
            dyn.mat(leafMat).addChamferedBox({sx0, 0.14f, -0.011f}, {sx1, height - 0.09f, 0.011f}, 0.004f, 1.2f);
        }
        // Iron gate latch
        dyn.mat(M.darkBronze).addChamferedBox({width - 0.10f, 0.96f, -0.045f}, {width - 0.02f, 1.04f, 0.045f}, 0.005f, 1.5f);
    } else {
        // Authentic 2-panel coastal Shaker interior/entry door (stiles, rails, recessed beveled panels, brass hinges & lever handles!)
        const f32 st = 0.11f;
        // Left & right stiles
        dyn.mat(leafMat).addChamferedBox({0.0f, 0.0f, -t * 0.5f}, {st, height, t * 0.5f}, 0.006f, 1.0f, 0.85f, 1.0f);
        dyn.mat(leafMat).addChamferedBox({width - st, 0.0f, -t * 0.5f}, {width, height, t * 0.5f}, 0.006f, 1.0f, 0.85f, 1.0f);
        // Bottom rail, lock rail, top rail
        dyn.mat(leafMat).addChamferedBox({st, 0.0f, -t * 0.5f}, {width - st, 0.22f, t * 0.5f}, 0.006f, 1.0f, 0.80f, 0.96f);
        dyn.mat(leafMat).addChamferedBox({st, 0.86f, -t * 0.5f}, {width - st, 1.04f, t * 0.5f}, 0.006f, 1.0f, 0.90f, 0.98f);
        dyn.mat(leafMat).addChamferedBox({st, height - 0.14f, -t * 0.5f}, {width - st, height, t * 0.5f}, 0.006f, 1.0f, 0.92f, 1.0f);
        // Recessed lower & upper shaker panels (real 10mm shadow reveal!)
        dyn.mat(leafMat).addChamferedBox({st - 0.005f, 0.215f, -t * 0.25f}, {width - st + 0.005f, 0.865f, t * 0.25f}, 0.005f, 1.0f, 0.82f, 0.92f);
        dyn.mat(leafMat).addChamferedBox({st - 0.005f, 1.035f, -t * 0.25f}, {width - st + 0.005f, height - 0.135f, t * 0.25f}, 0.005f, 1.0f, 0.84f, 0.94f);
        // Brushed-brass lever handles & escutcheon rosettes on both sides
        const f32 lx = width - 0.072f;
        const f32 ly = 0.95f;
        for (f32 s : {-1.0f, 1.0f}) {
            dyn.mat(M.brassHardware).addCylinder({lx, ly, s * t * 0.5f}, {lx, ly, s * (t * 0.5f + 0.016f)}, 0.030f, 0.028f, 12);
            dyn.mat(M.brassHardware).addCylinder({lx, ly, s * (t * 0.5f + 0.015f)}, {lx, ly, s * (t * 0.5f + 0.056f)}, 0.011f, 0.011f, 10);
            dyn.mat(M.brassHardware).addChamferedBox({lx - 0.115f, ly - 0.012f, s > 0 ? (t * 0.5f + 0.044f) : (-t * 0.5f - 0.064f)},
                                                     {lx + 0.012f, ly + 0.012f, s > 0 ? (t * 0.5f + 0.064f) : (-t * 0.5f - 0.044f)}, 0.004f, 2.0f);
        }
        // 3 brass hinge barrels on hinge edge
        for (f32 hy : {0.26f, height * 0.5f, height - 0.26f}) {
            dyn.mat(M.brassHardware).addCylinder({-0.006f, hy - 0.045f, 0.0f}, {-0.006f, hy + 0.045f, 0.0f}, 0.009f, 0.009f, 8);
        }
    }

    // Rotate local geometry by closedYawRad so open01 == 0 sits cleanly in the doorframe!
    const glm::mat4 closedRot = glm::rotate(glm::mat4(1.0f), closedYawRad, glm::vec3(0.0f, 1.0f, 0.0f));
    Scene::InteractiveDoor door{};
    door.label = label;
    door.kind = Scene::DoorKind::Hinged;
    door.pivotWorld = hingeWorld;
    door.hingeAxis = glm::vec3(0.0f, 1.0f, 0.0f);
    door.maxOpenAngleRad = maxOpenAngleRad;
    door.pushable = true;

    dyn.flushToPropGroup(scene, "IV2_HingedDoor_" + label, door.prop);
    for (auto& e : door.prop.entries) {
        e.localMatrix = closedRot * e.localMatrix;
    }

    // Collider OBB matches the rotated leaf cleanly
    const glm::vec3 leafCenterLocal = glm::vec3(closedRot * glm::vec4(0.5f * width, 0.5f * height, 0.0f, 1.0f));
    door.colliderLocalCenter = leafCenterLocal;
    // Rotate half-extents for axis-aligned door orientations (0, +/-90, 180 deg)
    const f32 cY = std::abs(std::cos(closedYawRad));
    const f32 sY = std::abs(std::sin(closedYawRad));
    door.colliderHalfExtents = glm::vec3(
        0.5f * width * cY + 0.04f * sY,
        0.5f * height,
        0.5f * width * sY + 0.04f * cY);
    door.interactAnchorLocal = glm::vec3(closedRot * glm::vec4(0.62f * width, 1.02f, 0.0f, 1.0f));
    door.interactAnchorWorld = hingeWorld + door.interactAnchorLocal;
    scene.addInteractiveDoor(std::move(door));
}

// =============================================================================
// 6. PASS A: Ground Overlap Cleanup & Watertight Sub-Base
// =============================================================================

void cleanupGroundOverlapsAndSkirts(Scene& scene, const UpgradeMaterials& M) {
    auto& reg = scene.registry();
    auto& meshes = scene.meshes();

    // Count mesh usage so we never accidentally mutate a shared mesh twice
    std::vector<u32> meshUseCount(meshes.size(), 0u);
    std::vector<u8> meshAdjusted(meshes.size(), 0u);
    for (Entity e : reg.view<MeshRenderer>()) {
        const auto& mr = reg.get<MeshRenderer>(e);
        if (mr.meshId < meshes.size()) ++meshUseCount[mr.meshId];
    }

    // Repair strips and roadbed are disjoint draws exported in the same
    // world frame. Independent height fields opened their shared boundary.
    // Index only repair samples. Do not merge vertically separated surfaces.
    {
        struct EdgeHeight { float initial, target, delta; };
        auto key=[](glm::vec3 p) {
            u32 x,z;
            std::memcpy(&x,&p.x,sizeof(x));std::memcpy(&z,&p.z,sizeof(z));
            return (uint64_t(x)<<32)|z;
        };
        std::unordered_map<uint64_t,EdgeHeight> seams;
        for(auto& m:meshes)if(m.name.starts_with("G | Asphalt joints"))
            for(auto& v:m.vertices)seams.try_emplace(key(v.position),EdgeHeight{v.position.y,v.position.y,.032f});
        if(!seams.empty()){
            for(auto& m:meshes)if(m.name.starts_with("G | Running surface")){
                for(auto& v:m.vertices){
                    auto it=seams.find(key(v.position));
                    if(it==seams.end())continue;
                    auto& hit=it->second;
                    float diff=std::abs(v.position.y-hit.initial);
                    if(diff<hit.delta)hit={hit.initial,v.position.y,diff};
                }
            }
            size_t adjusted=0;
            for(auto& m:meshes)if(m.name.starts_with("G | Asphalt joints")){
                for(auto& v:m.vertices){
                    const auto& hit=seams.at(key(v.position));
                    if(hit.delta<.032f && hit.target!=v.position.y && std::abs(hit.target-v.position.y)<.032f){
                        v.position.y=hit.target;
                        ++adjusted;
                    }
                }
                computeBounds(m);
            }
            AETHER_INFO("District","Matched %zu seam vertices to roadbed height",adjusted);
        }
    }
    // Smooth excessive 90mm lunar-crater bumps on Del Playa running asphalt toward the local surveyed road crown
    // Uses a fast flat dense 2D height grid + parallel O(N) pass (~0.4s across 17.5M verts instead of 22s!)
    {
        constexpr f32 kCell = 1.25f;
        std::vector<std::pair<Entity, u32>> roadTargets;
        std::vector<u8> seenRoad(meshes.size(), 0u);
        glm::vec2 gMin(1e9f), gMax(-1e9f);
        for (Entity e : reg.view<MeshRenderer>()) {
            const auto& mr = reg.get<MeshRenderer>(e);
            if (!mr.visible || mr.meshId >= meshes.size() || seenRoad[mr.meshId]) continue;
            const std::string_view nm(meshes[mr.meshId].name);
            if (!nm.starts_with("G | Running surface") && !nm.starts_with("G | Asphalt joints")) continue;
            seenRoad[mr.meshId] = 1u;
            roadTargets.push_back({e, mr.meshId});
            const glm::mat4 world = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
            const auto& m = meshes[mr.meshId];
            for (const glm::vec3& c : {m.aabbMin, m.aabbMax}) {
                const glm::vec3 wp = glm::vec3(world * glm::vec4(c, 1.0f));
                gMin = glm::min(gMin, glm::vec2(wp.x, wp.z));
                gMax = glm::max(gMax, glm::vec2(wp.x, wp.z));
            }
        }
        if (!roadTargets.empty() && gMax.x > gMin.x && gMax.y > gMin.y) {
            const int gw = std::clamp(static_cast<int>(std::ceil((gMax.x - gMin.x) / kCell)) + 4, 4, 2048);
            const int gh = std::clamp(static_cast<int>(std::ceil((gMax.y - gMin.y) / kCell)) + 4, 4, 2048);
            const f32 ox = gMin.x - kCell;
            const f32 oz = gMin.y - kCell;
            std::vector<double> sumY(static_cast<std::size_t>(gw) * gh, 0.0);
            std::vector<u32> cntY(static_cast<std::size_t>(gw) * gh, 0u);
            for (const auto& [e, mid] : roadTargets) {
                const glm::mat4 world = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
                const auto& verts = meshes[mid].vertices;
                for (std::size_t vi = 0; vi < verts.size(); vi += 2u) {
                    const glm::vec3 wp = glm::vec3(world * glm::vec4(verts[vi].position, 1.0f));
                    const int ix = std::clamp(static_cast<int>(std::floor((wp.x - ox) / kCell)), 0, gw - 1);
                    const int iz = std::clamp(static_cast<int>(std::floor((wp.z - oz) / kCell)), 0, gh - 1);
                    const std::size_t idx = static_cast<std::size_t>(iz) * gw + ix;
                    sumY[idx] += wp.y;
                    ++cntY[idx];
                }
            }
            // Pre-compute smooth 5x5 Gaussian-filtered crown heightfield on the tiny 2D grid (<0.2 ms!)
            std::vector<f32> crownGrid(static_cast<std::size_t>(gw) * gh, -0.50f);
            std::vector<u8> crownValid(static_cast<std::size_t>(gw) * gh, 0u);
            static constexpr f32 kW[5] = {0.10f, 0.24f, 0.32f, 0.24f, 0.10f};
            for (int iz = 0; iz < gh; ++iz) {
                for (int ix = 0; ix < gw; ++ix) {
                    double ws = 0.0, ys = 0.0;
                    for (int dz = -2; dz <= 2; ++dz) {
                        const int nz = iz + dz;
                        if (nz < 0 || nz >= gh) continue;
                        for (int dx = -2; dx <= 2; ++dx) {
                            const int nx = ix + dx;
                            if (nx < 0 || nx >= gw) continue;
                            const std::size_t nIdx = static_cast<std::size_t>(nz) * gw + nx;
                            if (cntY[nIdx] == 0u) continue;
                            const double w = static_cast<double>(kW[dx + 2] * kW[dz + 2]);
                            ys += (sumY[nIdx] / cntY[nIdx]) * w;
                            ws += w;
                        }
                    }
                    const std::size_t idx = static_cast<std::size_t>(iz) * gw + ix;
                    if (ws > 1e-6) {
                        crownGrid[idx] = static_cast<f32>(ys / ws);
                        crownValid[idx] = 1u;
                    }
                }
            }
            auto sampleCrown = [&](f32 wx, f32 wz, f32 fallbackY) -> f32 {
                const f32 fx = (wx - ox) / kCell - 0.5f;
                const f32 fz = (wz - oz) / kCell - 0.5f;
                const int x0 = std::clamp(static_cast<int>(std::floor(fx)), 0, gw - 2);
                const int z0 = std::clamp(static_cast<int>(std::floor(fz)), 0, gh - 2);
                const f32 tx = std::clamp(fx - x0, 0.0f, 1.0f);
                const f32 tz = std::clamp(fz - z0, 0.0f, 1.0f);
                const std::size_t i00 = static_cast<std::size_t>(z0) * gw + x0;
                const std::size_t i10 = i00 + 1u;
                const std::size_t i01 = i00 + gw;
                const std::size_t i11 = i01 + 1u;
                if (!crownValid[i00] || !crownValid[i10] || !crownValid[i01] || !crownValid[i11]) {
                    const int cx = std::clamp(static_cast<int>(std::floor((wx - ox) / kCell)), 0, gw - 1);
                    const int cz = std::clamp(static_cast<int>(std::floor((wz - oz) / kCell)), 0, gh - 1);
                    const std::size_t ci = static_cast<std::size_t>(cz) * gw + cx;
                    return crownValid[ci] ? crownGrid[ci] : fallbackY;
                }
                const f32 a = glm::mix(crownGrid[i00], crownGrid[i10], tx);
                const f32 b = glm::mix(crownGrid[i01], crownGrid[i11], tx);
                return glm::mix(a, b, tz);
            };

            JobSystem roadPool(std::clamp(std::thread::hardware_concurrency(), 2u, 8u));
            std::size_t smoothedVerts = 0;
            for (const auto& [e, mid] : roadTargets) {
                MeshData& mesh = meshes[mid];
                const glm::mat4 world = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
                const glm::mat4 invW  = glm::inverse(world);
                const std::size_t nv = mesh.vertices.size();
                roadPool.parallelFor(0, nv, [&](std::size_t vi) {
                    auto& v = mesh.vertices[vi];
                    glm::vec3 wp = glm::vec3(world * glm::vec4(v.position, 1.0f));
                    const f32 cy = sampleCrown(wp.x, wp.z, wp.y);
                    wp.y = glm::mix(wp.y, cy, 0.76f);
                    v.position = glm::vec3(invW * glm::vec4(wp, 1.0f));
                    // Damp steep crater normal tilt cleanly toward road normal + orthogonalize tangent!
                    v.normal = glm::normalize(glm::vec3(v.normal.x * 0.24f, std::max(0.25f, v.normal.y), v.normal.z * 0.24f));
                    const glm::vec3 t = glm::vec3(v.tangent) - v.normal * glm::dot(glm::vec3(v.tangent), v.normal);
                    if (glm::dot(t, t) > 1e-8f) v.tangent = glm::vec4(glm::normalize(t), v.tangent.w);
                }, 4096);
                smoothedVerts += nv;
                computeBounds(mesh);
            }
            if (smoothedVerts > 0) {
                AETHER_INFO("IslaVistaUpgrade", "Pass A0: Fast-smoothed %zu Del Playa running-surface asphalt vertices & normals (flat 2D crown grid)", smoothedVerts);
            }
        }
    }
    // Index projected pavement triangles, including long faces spanning many cells.
    struct RoadFace { glm::vec3 a,b,c; };
    std::unordered_map<int,std::vector<RoadFace>> road;
    for(Entity e:reg.view<MeshRenderer>()){
        const auto& mr=reg.get<MeshRenderer>(e);
        if(!mr.visible || mr.meshId>=meshes.size()) continue;
        const auto& mesh=meshes[mr.meshId];
        if(mesh.name.find("G | Tar")==std::string::npos) continue;
        const auto t=reg.has<Transform>(e)?reg.get<Transform>(e).matrix():glm::mat4(1);
        auto at=[&](size_t i){return glm::vec3(t*glm::vec4(mesh.positionAt(mesh.indices[i]),1));};
        for(size_t i=0;i+2<mesh.indices.size();i+=3){
            const RoadFace f{at(i),at(i+1),at(i+2)};
            const int lo=int(std::floor(std::min({f.a.x,f.b.x,f.c.x})));
            const int hi=int(std::floor(std::max({f.a.x,f.b.x,f.c.x})));
            for(int x=lo;x<=hi;++x) road[x].push_back(f);
        }
    }
    std::size_t groundAdjustedMeshes = 0;
    for (Entity e : reg.view<MeshRenderer>()) {
        const auto& mr = reg.get<MeshRenderer>(e);
        if (!mr.visible || mr.meshId >= meshes.size() || meshAdjusted[mr.meshId]) continue;
        MeshData& mesh = meshes[mr.meshId];
        if (mesh.vertices.empty()) continue;

        // The measured 1015 court ends at the inside of the planted strip.
        // Keep the entire last bevel course (max x 212.20) and leave the
        // existing concrete crossing and public walk exposed beyond it.
        if(mesh.name.find("Side courts, stalls and alleys")!=std::string::npos &&
           mr.materialId<scene.materials().size() &&
           scene.materials()[mr.materialId].name.starts_with("Brick ")){
            const auto world=reg.has<Transform>(e)?reg.get<Transform>(e).matrix():glm::mat4(1.f);
            auto points=mesh.vertices;
            std::vector<u32> map(points.size(),~0u),kept;
            size_t used=0;
            auto at=[&](u32 k){return glm::vec3(world*glm::vec4(points[k].position,1.f));};
            std::vector<u32> parent(points.size());
            for(u32 k=0;k<parent.size();++k)parent[k]=k;
            auto root=[&](u32 k){while(parent[k]!=k){parent[k]=parent[parent[k]];k=parent[k];}return k;};
            for(size_t j=0;j+2<mesh.indices.size();j+=3){
                auto a=root(mesh.indices[j]);
                parent[root(mesh.indices[j+1])]=a;
                parent[root(mesh.indices[j+2])]=a;
            }
            std::vector<u8> prune(points.size());
            for(u32 k=0;k<points.size();++k){
                auto p=at(k);
                if(p.z> -38.5f && p.z< -25.6f && p.x<214.5f && p.x>212.23f)prune[root(k)]=1;
            }
            for(size_t j=0;j+2<mesh.indices.size();j+=3){
                if(prune[root(mesh.indices[j])])continue;
                for(int k=0;k<3;++k){
                    auto id=mesh.indices[j+k];
                    if(map[id]==~0u){map[id]=u32(used);mesh.vertices[used++]=points[id];}
                    kept.push_back(map[id]);
                }
            }
            if(used && kept.size()<mesh.indices.size()){
                mesh.indices.swap(kept);mesh.vertices.resize(used);
                computeBounds(mesh);mesh.gpuDirty=true;
                AETHER_INFO("District","Court return %s, %zu triangles",mesh.name.c_str(),mesh.indices.size()/3);
            }else mesh.vertices.swap(points);
        }
        f32 dy = 0.0f;
        bool flattenToSubBase = false;
        const std::string_view nm(mesh.name);
        if (nm.find("G | Formation") != std::string_view::npos) {
            // Lower G | Formation (-0.354 -> -0.585) so it NEVER slices through road (-0.571), gutter or driveways,
            // while acting as a continuous watertight subterranean collision sub-base across the entire map!
            flattenToSubBase = true;
        } else if (nm.find("G | Tar") != std::string_view::npos) {
            dy = -0.0045f; // Separates cleanly below overlapping Driveway entries (-0.317) & Cast walks (-0.314)
        } else if (nm.find("G | Paving edge returns") != std::string_view::npos) {
            dy = -0.0030f; // Eliminates coplanar Z-fighting with Driveway entries & Cast walks
        } else if (nm.find("G | Tooled perimeter") != std::string_view::npos) {
            dy = -0.0020f; // Eliminates coplanar ash seam Z-fighting with Tooled panels
        } else if (nm.find("G | Driveway entries") != std::string_view::npos) {
            dy = +0.0025f; // Concrete driveway aprons sit crisply atop asphalt & returns
        } else if (nm.find("G | Windrow") != std::string_view::npos) {
            dy = +0.0016f; // Gutter litter windrow sits cleanly on drain pan
        }

        if (!flattenToSubBase && std::abs(dy) < 1e-6f) continue;

        // Apply elevation adjustment in mesh local space (account for entity world transform scale/rotation)
        const glm::mat4 world = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
        const glm::mat4 invW  = glm::inverse(world);
        if (flattenToSubBase) {
            for (auto& v : mesh.vertices) {
                glm::vec3 wp = glm::vec3(world * glm::vec4(v.position, 1.0f));
                const auto it=road.find(int(std::floor(wp.x)));
                wp.y=std::min(wp.y,-.375f);
                if(it!=road.end()) for(const auto& face:it->second){
                    const auto ab=face.b-face.a,ac=face.c-face.a,ap=wp-face.a;
                    const float det=ab.x*ac.z-ab.z*ac.x;
                    if(std::abs(det)<1e-8f) continue;
                    const float u=(ap.x*ac.z-ap.z*ac.x)/det,v=(ab.x*ap.z-ab.z*ap.x)/det;
                    if(u>=-.0001f && v>=-.0001f && u+v<=1.0001f)
                        wp.y=std::min(wp.y,face.a.y+ab.y*u+ac.y*v-.02f);
                }
                v.position = glm::vec3(invW * glm::vec4(wp, 1.0f));
            }
        } else {
            const glm::vec3 localShift = glm::vec3(invW * glm::vec4(0.0f, dy, 0.0f, 0.0f));
            for (auto& v : mesh.vertices) {
                v.position += localShift;
            }
        }
        computeBounds(mesh);
        meshAdjusted[mr.meshId] = 1u;
        ++groundAdjustedMeshes;
    }

    // Add continuous watertight concrete foundation skirts underneath all 13 building footprints + 6570 porches
    // so NO building corner, stair or porch edge can ever expose an under-map gap!
    struct LotFootprint { f32 x0, x1, z0, z1; };
    static constexpr LotFootprint kLotSkirts[] = {
        {184.90f, 206.32f,  17.17f,  34.73f}, // 6552
        {166.49f, 179.58f,  16.83f,  31.54f}, // 6554
        {170.62f, 179.56f, -12.36f,  -1.89f}, // 6556
        {151.69f, 165.10f,  15.31f,  29.56f}, // 6558
        {151.71f, 163.98f,   1.27f,  12.99f}, // 6560
        {153.04f, 167.78f, -12.37f,   0.01f}, // 6562
        {122.04f, 149.61f, -52.81f, -38.54f}, // 6565
        {106.24f, 117.84f, -51.57f, -26.17f}, // 6567
        { 78.40f,  87.22f,  -3.10f,  13.35f}, // 6570 West + Veranda 0
        { 87.10f,  91.26f,  -2.60f,  13.55f}, // 6570 Central Breezeway (side doors -> courtyard gate!)
        { 91.15f, 100.30f,  -7.95f,  16.50f}, // 6570 East + Veranda 1
        { 90.27f, 102.46f, -52.03f, -26.05f}, // 6571
        { 76.37f,  88.70f, -52.24f, -26.10f}, // 6573
        { 61.17f,  73.34f,  -8.72f,   9.49f}, // 6574
        { 61.21f,  73.33f, -53.21f, -26.42f}, // 6583
    };
    ArchBatch skirts{};
    for (const auto& lot : kLotSkirts) {
        // Solid foundation footing slab (-0.82m -> -0.34m) under every house/porch
        skirts.mat(M.foundationConc).addChamferedBox({lot.x0 + 0.04f, -0.82f, lot.z0 + 0.04f},
                                                     {lot.x1 - 0.04f, -0.335f, lot.z1 - 0.04f}, 0.015f, 0.35f, 0.65f, 0.85f);
    }
    // Seal the black sidewalk-to-lawn gap wedge beside 6570 East & MarBorg bins (X[100.3..109.2], Z[20.5..27.6]) seamlessly in concrete!
    skirts.mat(M.foundationConc).addChamferedBox({100.25f, -0.85f, 20.50f}, {109.20f, -0.355f, 27.55f}, 0.012f, 0.45f, 0.72f, 0.92f);
    skirts.flushStatic(scene, "IV2_Foundations");
    AETHER_INFO("IslaVistaUpgrade", "Pass A: Resolved coplanar overlaps on %zu ground meshes + sealed 14 lot foundation skirts & 6570 east sidewalk-lawn wedge", groundAdjustedMeshes);
}

// =============================================================================
// 7. PASS B: Seal Every Open Roof Across All 13 Lots + Architectural Trim/Hardware
// =============================================================================

u32 findSceneMat(const Scene& scene, std::string_view name, u32 fallback) {
    const auto& mats = scene.materials();
    for (u32 i = 0; i < static_cast<u32>(mats.size()); ++i) {
        if (mats[i].name == name) return i;
    }
    return fallback;
}

void sealAllRoofsAndAddArchDetails(Scene& scene, const UpgradeMaterials& M) {
    ArchBatch roofs{};

    // Resolve each lot's EXACT authored exterior stucco & roof materials so NO building ever has mixed/mismatched roof or wall patches!
    const u32 mat6570Wall  = findSceneMat(scene, "6570 ochre",            M.parapetStucco);
    const u32 matRoofShale = findSceneMat(scene, "Roof shale",            M.roofGravel);
    const u32 matRoofTaupe = findSceneMat(scene, "Roof taupe",            M.roofGravel);
    const u32 matRoofSmoke = findSceneMat(scene, "Roof smoke",            M.roofGravel);
    const u32 matRoofSien  = findSceneMat(scene, "Roof sienna",           M.roofGravel);
    const u32 matRoofSand  = findSceneMat(scene, "Roof sand",             M.roofGravel);
    const u32 matRoofFrost = findSceneMat(scene, "Roof frost",            M.roofGravel);
    const u32 matRoofPearl = findSceneMat(scene, "Roof pearl",            M.roofGravel);
    const u32 matRenderWht = findSceneMat(scene, "Render / White render", M.parapetStucco);
    const u32 matRenderLim = findSceneMat(scene, "Render / Lime",         M.parapetStucco);
    const u32 matRenderBrz = findSceneMat(scene, "Render / Breeze",       M.parapetStucco);
    const u32 matRenderDun = findSceneMat(scene, "Render / Dune",         M.parapetStucco);
    const u32 matRenderCam = findSceneMat(scene, "Render / Cameo",        M.parapetStucco);

    // --- 1. LOT 6570 EAST, WEST & REAR BRIDGE — UNIFIED SEALED FLAT MEMBRANE ROOF + FULL-HEIGHT MATCHED 6570 OCHRE PARAPETS + TRUE 3D GEOMETRIC CEDAR SHAKE MANSARD! ---
    // Hide the flat printed cardboard '6570 / Cedar apron' AND the rigid cyan plastic balcony accordion ('Pacific dye')!
    {
        auto& regH = scene.registry();
        const auto& meshesH = scene.meshes();
        const auto& matsH = scene.materials();
        for (Entity e : regH.view<MeshRenderer>()) {
            auto& mr = regH.get<MeshRenderer>(e);
            if (!mr.visible || mr.meshId >= meshesH.size()) continue;
            const std::string_view mNm(meshesH[mr.meshId].name);
            const std::string_view matNm = (mr.materialId < matsH.size()) ? std::string_view(matsH[mr.materialId].name) : std::string_view{};
            if (mNm.find("6570 / Cedar apron") != std::string_view::npos ||
                (mNm.find("6570 / West court and balcony seating") != std::string_view::npos && matNm == "Pacific dye")) {
                mr.visible = false;
                mr.primaryVisible = false;
                mr.secondaryVisible = false;
                mr.castShadows = false;
            }
        }
    }

    // Build TRUE 3D GEOMETRIC OVERLAPPING CEDAR SHAKE COURSES + galvanized flashing + closed sloped cheek walls
    // Batched in IV2_CedarMansard (NOT IV2_RoofsAndHardware!) so all shakes merge into 3 static BLASes -> 0.00 ms FPS cost!
    ArchBatch mansard{};
    auto build3DCedarMansardWing = [&](f32 xMin, f32 xChim0, f32 xChim1, f32 xMax,
                                       f32 zEave, f32 yEave, f32 zCrest, f32 yCrest,
                                       int nCourses, int wingSeed) {
        const glm::vec3 vSlope(0.0f, yCrest - yEave, zCrest - zEave);
        const f32 slantLen = glm::length(vSlope);
        const glm::vec3 tUp = vSlope / std::max(1e-4f, slantLen);
        // Outward normal pointing +Y/+Z from the sloped cedar face
        const glm::vec3 nOut = glm::normalize(glm::vec3(0.0f, -(zCrest - zEave), yCrest - yEave));
        const u32 cedarMats[3] = {M.roofCedar, M.roofCedarSilv, M.roofCedarDark};

        auto addPanel = [&](f32 xa, f32 xb, int panelId) {
            if (xb - xa < 0.25f) return;
            // Solid waterproof dark underlayment backing board + closed underside soffit
            const glm::vec3 e0(xa, yEave, zEave), e1(xb, yEave, zEave);
            const glm::vec3 c0(xa, yCrest, zCrest), c1(xb, yCrest, zCrest);
            const glm::vec3 thick = nOut * 0.045f;
            mansard.mat(M.darkBronze).addQuad(e0 - thick, e1 - thick, c1 - thick, c0 - thick, 0.5f, 0.65f, 0.65f, 0.80f, 0.80f);
            mansard.mat(M.whiteTrim).addQuad(c0 - thick * 1.4f, c1 - thick * 1.4f, e1 - thick * 1.4f, e0 - thick * 1.4f, 0.5f, 0.72f, 0.72f, 0.72f, 0.72f);

            // Individual 3D overlapping hand-split cedar shakes (7-9 staggered courses, real 24-28mm butt overhang!)
            const f32 courseExp = slantLen / static_cast<f32>(nCourses);
            const f32 shakeLen  = courseExp * 1.24f;
            for (int ci = 0; ci < nCourses; ++ci) {
                const f32 s0 = ci * courseExp;
                const f32 s1 = std::min(slantLen + 0.02f, s0 + shakeLen);
                f32 xCur = xa + ((ci % 2 == 1) ? -0.07f : 0.0f);
                int si = 0;
                while (xCur < xb - 0.01f) {
                    const u32 h = static_cast<u32>((wingSeed * 73856093u) ^ (panelId * 19349663u) ^ (ci * 83492791u) ^ (si * 2654435761u));
                    const f32 r0 = static_cast<f32>(h & 0xFFu) / 255.0f;
                    const f32 r1 = static_cast<f32>((h >> 8) & 0xFFu) / 255.0f;
                    const f32 r2 = static_cast<f32>((h >> 16) & 0xFFu) / 255.0f;
                    const f32 sw = 0.145f + 0.125f * r0;
                    const f32 sx0 = std::max(xa, xCur + 0.005f);
                    const f32 sx1 = std::min(xb, xCur + sw - 0.005f);
                    xCur += sw;
                    ++si;
                    if (sx1 - sx0 < 0.045f) continue;

                    const f32 buttThk = 0.024f + 0.009f * r1;
                    const f32 tipThk  = 0.005f;
                    const f32 liftJit = (r2 - 0.5f) * 0.008f;
                    const f32 buttDrop = (r0 - 0.5f) * 0.014f;
                    const glm::vec3 baseB = glm::vec3(0.0f, yEave, zEave) + tUp * std::max(-0.025f, s0 + buttDrop);
                    const glm::vec3 baseT = glm::vec3(0.0f, yEave, zEave) + tUp * s1;
                    // Outward pitched top face of each cedar shake
                    const glm::vec3 p0 = glm::vec3(sx0, baseB.y, baseB.z) + nOut * (buttThk + liftJit);
                    const glm::vec3 p1 = glm::vec3(sx1, baseB.y, baseB.z) + nOut * (buttThk + liftJit);
                    const glm::vec3 p2 = glm::vec3(sx1, baseT.y, baseT.z) + nOut * tipThk;
                    const glm::vec3 p3 = glm::vec3(sx0, baseT.y, baseT.z) + nOut * tipThk;
                    // Underside butt heel (casts crisp horizontal lap shadow onto course below!)
                    const glm::vec3 b0 = glm::vec3(sx0, baseB.y, baseB.z) + nOut * 0.001f;
                    const glm::vec3 b1 = glm::vec3(sx1, baseB.y, baseB.z) + nOut * 0.001f;

                    const u32 cMat = cedarMats[(h >> 24) % 3u];
                    const f32 aoBot = 0.72f + 0.12f * r1;
                    const f32 aoTop = 0.90f + 0.10f * r2;
                    mansard.mat(cMat).addQuad(p0, p1, p2, p3, 1.35f, aoBot, aoBot, aoTop, aoTop);
                    mansard.mat(cMat).addQuad(b0, b1, p1, p0, 1.35f, 0.52f, 0.52f, 0.70f, 0.70f); // crisp 26mm butt step
                    mansard.mat(cMat).addTri(p1, b1, p2, {0.0f, 0.0f}, {0.05f, 0.0f}, {0.0f, 0.25f}, 0.68f, 0.55f, 0.80f);
                    mansard.mat(cMat).addTri(b0, p0, p3, {0.0f, 0.0f}, {0.05f, 0.0f}, {0.0f, 0.25f}, 0.55f, 0.68f, 0.80f);
                }
            }
            // Galvanized metal crest cap flashing & eave drip trim (keeps '6570' house numerals cleanly unobstructed below eave!)
            mansard.mat(M.galvMetal).addChamferedBox({xa - 0.02f, yCrest - 0.02f, zCrest - 0.10f},
                                                     {xb + 0.02f, yCrest + 0.055f, zCrest + 0.07f}, 0.010f, 0.9f, 0.86f, 1.0f);
            mansard.mat(M.galvMetal).addChamferedBox({xa - 0.02f, yEave - 0.020f, zEave - 0.03f},
                                                     {xb + 0.02f, yEave + 0.022f, zEave + 0.048f}, 0.008f, 0.9f, 0.78f, 0.96f);
        };
        addPanel(xMin, xChim0, 1);
        addPanel(xChim1, xMax, 2);

        // Stepped galvanized chimney counter-flashing along both sides of the masonry chimney shaft!
        for (f32 xFl : {xChim0, xChim1}) {
            const glm::vec3 f0(xFl - 0.045f, yEave - 0.02f, zEave + 0.02f);
            const glm::vec3 f1(xFl + 0.045f, yEave - 0.02f, zEave + 0.02f);
            const glm::vec3 f2(xFl + 0.045f, yCrest + 0.04f, zCrest - 0.02f);
            const glm::vec3 f3(xFl - 0.045f, yCrest + 0.04f, zCrest - 0.02f);
            mansard.mat(M.galvMetal).addQuad(f0 + nOut * 0.042f, f1 + nOut * 0.042f, f2 + nOut * 0.042f, f3 + nOut * 0.042f, 1.2f);
        }

        // Solid tapered stucco gable cheek walls sealing BOTH lateral triangles between front mansard & main house wall (ZERO hollow gap!)
        auto addCheekWall = [&](f32 xOut, f32 xIn) {
            const f32 xa = std::min(xOut, xIn), xb = std::max(xOut, xIn);
            // Rear vertical bulkhead connecting mansard crest down to deck
            mansard.mat(mat6570Wall).addChamferedBox({xa, yEave - 0.25f, zCrest - 0.24f}, {xb, yCrest + 0.01f, zCrest + 0.04f}, 0.010f, 0.45f, 0.80f, 0.96f);
            // Sloped triangular wedge under the mansard slope (solid both sides + soffit!)
            const glm::vec3 bE(xa, yEave - 0.10f, zEave), bC(xa, yEave - 0.10f, zCrest), tC(xa, yCrest, zCrest);
            const glm::vec3 bE2(xb, yEave - 0.10f, zEave), bC2(xb, yEave - 0.10f, zCrest), tC2(xb, yCrest, zCrest);
            mansard.mat(mat6570Wall).addTri(bC, bE, tC, {0,0}, {1,0}, {0,1}, 0.82f, 0.82f, 0.96f);
            mansard.mat(mat6570Wall).addTri(bE2, bC2, tC2, {0,0}, {1,0}, {0,1}, 0.82f, 0.82f, 0.96f);
            mansard.mat(mat6570Wall).addQuad(bE, bE2, tC2, tC, 0.5f);
            mansard.mat(M.whiteTrim).addQuad(bC, bC2, bE2, bE, 0.5f, 0.70f, 0.70f, 0.70f, 0.70f);
            // Crisp galvanized rake trim edge along outer gable rake (seated cleanly flush without clipping outer cedar shakes!)
            mansard.mat(M.galvMetal).addQuad(bE + nOut * 0.012f, bE2 + nOut * 0.012f, tC2 + nOut * 0.012f, tC + nOut * 0.012f, 1.0f);
        };
        addCheekWall(xMin, xMin + 0.26f);
        addCheekWall(xMax - 0.26f, xMax);
    };

    build3DCedarMansardWing(78.023f, 81.836f, 83.243f, 87.583f, 12.28f, 5.837f, 11.08f, 6.738f, 7, 101);
    build3DCedarMansardWing(90.797f, 95.091f, 96.534f, 100.658f, 15.46f, 5.903f, 14.28f, 7.222f, 8, 202);

    // Full-height rear crest bulkheads sealing 100% of the open space behind BOTH 6570 mansard aprons!
    mansard.mat(mat6570Wall).addChamferedBox({78.38f, 5.66f, 10.86f}, {87.26f, 6.73f, 11.14f}, 0.012f, 0.45f, 0.82f, 0.96f);
    mansard.mat(M.galvMetal).addChamferedBox({78.34f, 6.72f, 10.82f}, {87.30f, 6.79f, 11.18f}, 0.012f, 0.65f, 0.88f, 1.0f);
    mansard.mat(mat6570Wall).addChamferedBox({91.12f, 5.66f, 14.04f}, {100.34f, 7.21f, 14.32f}, 0.012f, 0.45f, 0.82f, 0.96f);
    mansard.mat(M.galvMetal).addChamferedBox({91.08f, 7.20f, 14.00f}, {100.38f, 7.27f, 14.36f}, 0.012f, 0.65f, 0.88f, 1.0f);

    // Recessed architectural glazed windows on 6570 East side exterior wall (X=100.32 -> breaks blank beige side slab!)
    auto addEastSideWindow = [&](f32 z0, f32 z1, f32 y0, f32 y1) {
        const f32 xW = 100.31f;
        mansard.mat(M.darkBronze).addChamferedBox({xW - 0.02f, y0 - 0.05f, z0 - 0.05f}, {xW + 0.08f, y0 + 0.03f, z1 + 0.05f}, 0.008f, 1.0f);
        mansard.mat(M.darkBronze).addChamferedBox({xW - 0.02f, y1 - 0.03f, z0 - 0.05f}, {xW + 0.07f, y1 + 0.05f, z1 + 0.05f}, 0.008f, 1.0f);
        mansard.mat(M.darkBronze).addChamferedBox({xW - 0.02f, y0, z0 - 0.05f}, {xW + 0.07f, y1, z0 + 0.03f}, 0.008f, 1.0f);
        mansard.mat(M.darkBronze).addChamferedBox({xW - 0.02f, y0, z1 - 0.03f}, {xW + 0.07f, y1, z1 + 0.05f}, 0.008f, 1.0f);
        const f32 zm = 0.5f * (z0 + z1);
        mansard.mat(M.darkBronze).addChamferedBox({xW + 0.01f, y0 + 0.02f, zm - 0.022f}, {xW + 0.055f, y1 - 0.02f, zm + 0.022f}, 0.005f, 1.2f);
        mansard.mat(M.stormWindowGlz).addChamferedBox({xW + 0.015f, y0 + 0.025f, z0 + 0.025f}, {xW + 0.038f, y1 - 0.025f, z1 - 0.025f}, 0.002f, 0.5f);
    };
    addEastSideWindow(5.10f, 6.75f, 1.04f, 2.24f);
    addEastSideWindow(10.30f, 11.95f, 1.04f, 2.24f);
    addEastSideWindow(5.10f, 6.75f, 4.10f, 5.26f);
    addEastSideWindow(10.30f, 11.95f, 4.10f, 5.26f);
    mansard.flushStatic(scene, "IV2_CedarMansard");

    // West Wing (X[78.42..87.22], Z[-3.05..11.12], deck Y=5.86, clean skylight cutout X[84.18..86.12], Z[5.18..6.82])
    roofs.mat(M.roofGravel).addChamferedBox({78.44f, 5.66f, -3.05f}, {87.20f, 5.86f,  5.18f}, 0.010f, 0.34f, 0.84f, 1.0f);
    roofs.mat(M.roofGravel).addChamferedBox({78.44f, 5.66f,  5.18f}, {84.18f, 5.86f,  6.82f}, 0.010f, 0.34f, 0.84f, 1.0f);
    roofs.mat(M.roofGravel).addChamferedBox({86.12f, 5.66f,  5.18f}, {87.20f, 5.86f,  6.82f}, 0.010f, 0.34f, 0.84f, 1.0f);
    roofs.mat(M.roofGravel).addChamferedBox({78.44f, 5.66f,  6.82f}, {87.20f, 5.86f, 11.10f}, 0.010f, 0.34f, 0.84f, 1.0f);
    // Raised matching ochre parapets tying cleanly into the 6.73m cedar mansard crest (ZERO pink-salmon color clash, ZERO open rear void!)
    addBeveledParapetRing(roofs, mat6570Wall, M.galvMetal, 78.40f, 87.24f, -3.08f, 11.14f, 5.84f, 0.84f, 0.24f, false);
    addSkylightAssembly(roofs, M, 84.18f, 86.12f, 5.18f, 6.82f, 5.86f, true);
    addRooftopHvacUnit(roofs, M, {81.2f, 5.86f, 0.4f});
    addRoofVentStack(roofs, M, {79.6f, 5.86f, 2.2f}, 0.72f);
    addRoofVentStack(roofs, M, {85.6f, 5.86f, -1.2f}, 0.58f, 0.055f);
    // Corner cast-iron roof drain scupper & gravel-stop membrane seam strips
    roofs.mat(M.darkBronze).addChamferedBox({78.85f, 5.84f, -2.55f}, {79.22f, 5.89f, -2.18f}, 0.008f, 1.2f);
    for (f32 sz : {0.8f, 4.2f, 8.2f}) {
        roofs.mat(M.darkBronze).addChamferedBox({78.66f, 5.855f, sz}, {86.98f, 5.872f, sz + 0.045f}, 0.003f, 1.0f);
    }

    // Rear connector bridge roof sealing the back hall between West & East wings (same unified M.roofGravel + mat6570Wall!)
    roofs.mat(M.roofGravel).addChamferedBox({87.16f, 5.66f, -7.95f}, {91.22f, 5.86f, -2.55f}, 0.010f, 0.34f, 0.84f, 1.0f);
    addBeveledParapetRing(roofs, mat6570Wall, M.galvMetal, 87.14f, 91.24f, -7.98f, -2.52f, 5.84f, 0.54f, 0.22f, true);

    // East Wing (X[91.16..100.30], Z[-7.95..14.24], deck Y=5.86, clean skylight cutout X[91.83..93.62], Z[4.58..6.37])
    roofs.mat(M.roofGravel).addChamferedBox({91.18f, 5.66f, -7.95f}, {100.28f, 5.86f,  4.58f}, 0.010f, 0.34f, 0.84f, 1.0f);
    roofs.mat(M.roofGravel).addChamferedBox({93.62f, 5.66f,  4.58f}, {100.28f, 5.86f,  6.37f}, 0.010f, 0.34f, 0.84f, 1.0f);
    roofs.mat(M.roofGravel).addChamferedBox({91.18f, 5.66f,  4.58f}, {91.83f,  5.86f,  6.37f}, 0.010f, 0.34f, 0.84f, 1.0f);
    roofs.mat(M.roofGravel).addChamferedBox({91.18f, 5.66f,  6.37f}, {100.28f, 5.86f, 14.22f}, 0.010f, 0.34f, 0.84f, 1.0f);
    // Raised matching ochre parapets tying cleanly into the 7.21m East cedar mansard crest!
    addBeveledParapetRing(roofs, mat6570Wall, M.galvMetal, 91.14f, 100.32f, -7.98f, 14.26f, 5.84f, 1.02f, 0.24f, false);
    addSkylightAssembly(roofs, M, 91.83f, 93.62f, 4.58f, 6.37f, 5.86f, true);
    addRooftopHvacUnit(roofs, M, {96.8f, 5.86f, 1.5f});
    addRooftopHvacUnit(roofs, M, {94.4f, 5.86f, -3.8f});
    addRoofVentStack(roofs, M, {98.5f, 5.86f, 4.2f}, 0.74f);
    addRoofVentStack(roofs, M, {92.6f, 5.86f, -1.6f}, 0.62f, 0.055f);
    roofs.mat(M.darkBronze).addChamferedBox({99.45f, 5.84f, -7.45f}, {99.82f, 5.89f, -7.08f}, 0.008f, 1.2f);
    for (f32 sz : {-4.0f, 0.6f, 7.6f, 11.2f}) {
        roofs.mat(M.darkBronze).addChamferedBox({91.42f, 5.855f, sz}, {100.06f, 5.872f, sz + 0.045f}, 0.003f, 1.0f);
    }

    // --- 2. LOT 6574 (Single-story coastal bungalow — matched 100% to 6574's authored Roof shale material!) ---
    {
        const f32 x0 = 61.12f, x1 = 73.38f, xm = 0.5f * (x0 + x1);
        const f32 z0 = -8.76f, z1 = 9.52f;
        const f32 yEave = 2.52f, yRidge = 3.34f;
        auto addGableSlope = [&](f32 xa, f32 xb, f32 ya, f32 yb) {
            const f32 th = 0.20f;
            const glm::vec3 t00(xa, ya, z0), t10(xb, yb, z0), t11(xb, yb, z1), t01(xa, ya, z1);
            const glm::vec3 b00(xa, ya - th, z0), b10(xb, yb - th, z0), b11(xb, yb - th, z1), b01(xa, ya - th, z1);
            roofs.mat(matRoofShale).addQuad(t01, t11, t10, t00, 0.45f);
            roofs.mat(M.whiteTrim).addQuad(b00, b10, b11, b01, 0.50f, 0.74f, 0.74f, 0.74f, 0.74f);
            roofs.mat(M.whiteTrim).addQuad(b01, b11, t11, t01, 0.60f);
            roofs.mat(M.whiteTrim).addQuad(b10, b00, t00, t10, 0.60f);
        };
        addGableSlope(x0 - 0.28f, xm, yEave, yRidge);
        addGableSlope(xm, x1 + 0.28f, yRidge, yEave);
        roofs.mat(matRoofShale).addChamferedBox({xm - 0.16f, yRidge - 0.04f, z0 - 0.10f}, {xm + 0.16f, yRidge + 0.09f, z1 + 0.10f}, 0.025f, 0.6f);
        addRoofVentStack(roofs, M, {xm + 1.8f, yRidge - 0.24f, -2.5f}, 0.65f);
        addRoofVentStack(roofs, M, {xm - 2.1f, yRidge - 0.28f,  3.2f}, 0.55f, 0.055f);
    }

    // --- 3. ALL OTHER OPEN LOTS (6552..6583) — EACH BUILDING USES ITS OWN AUTHORED ROOF & EXTERIOR STUCCO MATERIAL! ---
    struct FlatRoofSpec { f32 x0, x1, z0, z1, yDeck, parapetH; u32 roofMat; u32 wallMat; bool addHvac; bool addSkylight; };
    const FlatRoofSpec kFlatRoofs[] = {
        {184.90f, 206.32f,  17.17f,  34.70f, 5.95f, 0.34f, matRoofSand,  matRenderWht, true,  true }, // 6552
        {170.62f, 179.56f, -12.36f,  -1.92f, 6.08f, 0.36f, matRoofSand,  matRenderWht, true,  false}, // 6556
        {151.71f, 163.98f,   1.27f,  12.99f, 6.72f, 0.36f, matRoofSien,  matRenderWht, true,  true }, // 6560
        {153.04f, 167.78f, -12.37f,   0.01f, 6.62f, 0.34f, matRoofSmoke, matRenderWht, true,  false}, // 6562
        {122.04f, 149.61f, -52.81f, -38.54f, 8.50f, 0.38f, matRoofTaupe, matRenderLim, true,  true }, // 6565
        {106.24f, 117.84f, -51.57f, -26.17f, 5.42f, 0.38f, matRoofShale, matRenderBrz, true,  true }, // 6567
        { 90.27f, 102.46f, -52.03f, -26.05f, 5.54f, 0.34f, matRoofFrost, matRenderDun, true,  false}, // 6571
        { 76.37f,  88.70f, -52.24f, -26.10f, 5.49f, 0.34f, matRoofFrost, matRenderCam, true,  false}, // 6573
        { 61.21f,  73.33f, -53.21f, -26.42f, 5.39f, 0.34f, matRoofPearl, matRenderDun, true,  false}, // 6583
    };
    for (const auto& r : kFlatRoofs) {
        // Watertight roof deck using THAT building's exact authored Roof material (zero mismatched materials on same roof!)
        roofs.mat(r.roofMat).addChamferedBox({r.x0 + 0.08f, r.yDeck - 0.22f, r.z0 + 0.08f},
                                             {r.x1 - 0.08f, r.yDeck, r.z1 - 0.08f}, 0.012f, 0.34f, 0.80f, 1.0f);
        addBeveledParapetRing(roofs, r.wallMat, M.galvMetal, r.x0, r.x1, r.z0, r.z1, r.yDeck, r.parapetH, 0.22f, true);
        const f32 cx = 0.5f * (r.x0 + r.x1);
        const f32 cz = 0.5f * (r.z0 + r.z1);
        if (r.addHvac) {
            addRooftopHvacUnit(roofs, M, {cx + (r.x1 - r.x0) * 0.16f, r.yDeck, cz - (r.z1 - r.z0) * 0.14f});
        }
        if (r.addSkylight) {
            addSkylightAssembly(roofs, M, cx - 1.1f, cx + 0.5f, cz + 0.8f, cz + 2.2f, r.yDeck, false);
        }
        addRoofVentStack(roofs, M, {r.x0 + 1.8f, r.yDeck, r.z0 + 2.2f}, 0.68f);
        addRoofVentStack(roofs, M, {r.x1 - 2.0f, r.yDeck, r.z1 - 2.6f}, 0.54f, 0.052f);
    }

    // --- 4. ARCHITECTURAL HARDWARE, GUTTERS, SCONCES & COASTAL STREET DETAILS ON 6570 ---
    // Simpson galvanized post base shoes & upper beam saddle brackets on Veranda 0 & Veranda 1 posts!
    for (f32 px : {78.42f, 82.95f, 87.52f}) {
        addPostShoeAndBracket(roofs, M, px, -0.24f, 2.62f, 13.18f, 0.070f);
    }
    for (f32 px : {91.22f, 95.88f, 100.62f}) {
        addPostShoeAndBracket(roofs, M, px, -0.24f, 2.68f, 16.33f, 0.070f);
    }
    // Continuous galvanized rain gutters & corrugated downspouts tucked neatly against Veranda corner columns
    addGutterAndDownspout(roofs, M, 78.30f, 87.74f, 2.86f, 13.26f, -0.26f, false);
    addGutterAndDownspout(roofs, M, 91.04f, 100.78f, 2.93f, 16.41f, -0.26f, true);
    // Coastal exterior wall sconce lanterns flanking 6570's sliding patio doors!
    addCoastalSconceLantern(roofs, M, {96.05f, 1.86f, 14.42f}, 1.0f);
    addCoastalSconceLantern(roofs, M, {98.78f, 1.86f, 14.42f}, 1.0f);
    addCoastalSconceLantern(roofs, M, {79.22f, 1.82f, 11.26f}, 1.0f);
    addCoastalSconceLantern(roofs, M, {81.88f, 1.82f, 11.26f}, 1.0f);
    addCoastalSconceLantern(roofs, M, {96.05f, 4.98f, 14.42f}, 1.0f);
    // Shaped California twin-fin surfboard leaning naturally on Veranda 1 porch corner!
    roofs.mat(M.surfBoardTeal).addSurfboard({99.92f, 0.78f, 14.66f},
                                            glm::normalize(glm::vec3(-0.08f, 0.96f, -0.24f)),
                                            glm::normalize(glm::vec3(0.95f, 0.10f, 0.08f)), 1.96f, 0.50f, 0.065f);
    // Coastal terracotta agave planters framing 6570's East patio doorway & breezeway gate
    addIndoorPottedPlant(roofs, M, {95.78f, -0.23f, 14.78f}, 1.15f);
    addIndoorPottedPlant(roofs, M, {90.42f, -0.24f, 13.78f}, 1.05f);
    // Weathered oak-post & galvanized Del Playa mailbox cluster tucked neatly off the public sidewalk at the west lawn corner!
    {
        const f32 mx = 77.78f, mz = 20.55f, my = -0.31f;
        roofs.mat(M.oakFurniture).addChamferedBox({mx - 0.055f, my, mz - 0.055f}, {mx + 0.055f, my + 1.08f, mz + 0.055f}, 0.010f, 1.0f, 0.72f, 0.96f);
        roofs.mat(M.oakFurniture).addChamferedBox({mx - 0.34f, my + 1.04f, mz - 0.07f}, {mx + 0.34f, my + 1.11f, mz + 0.07f}, 0.010f, 1.0f);
        for (f32 dx : {-0.18f, 0.18f}) {
            roofs.mat(M.darkBronze).addChamferedBox({mx + dx - 0.105f, my + 1.11f, mz - 0.24f}, {mx + dx + 0.105f, my + 1.29f, mz + 0.24f}, 0.018f, 1.2f);
            roofs.mat(M.galvMetal).addCylinder({mx + dx, my + 1.27f, mz - 0.235f}, {mx + dx, my + 1.27f, mz + 0.235f}, 0.098f, 0.098f, 12);
            roofs.mat(M.pillowTerra).addChamferedBox({mx + dx + 0.108f, my + 1.18f, mz + 0.06f}, {mx + dx + 0.122f, my + 1.32f, mz + 0.11f}, 0.002f, 1.5f);
        }
    }

    roofs.flushStatic(scene, "IV2_RoofsAndHardware");

    // --- 5. CLOSE THE FAR WEST DEL PLAYA HORIZON VISTA USING REAL INSTANCED BOTANICAL TREES FROM block.gltf! ---
    // Clones actual high-detail Street crown & Shore canopy botanical trees (0 extra BLASes, 0 blocky primitives!)
    // so looking west down Del Playa terminates in lush authentic Santa Barbara coastal foliage!
    {
        auto& regT = scene.registry();
        const auto& meshesT = scene.meshes();
        struct TreeTemplate {
            std::vector<std::pair<MeshRenderer, Transform>> parts;
            glm::vec3 anchor{0.0f};
        };
        std::vector<TreeTemplate> templates;
        const std::vector<std::string_view> srcPrefixes = {
            "T | Street crown 1",
            "T | Street crown 3",
            "T | Street crown 5",
            "20 \xc2\xb7 Shore canopy / 7505",
            "20 \xc2\xb7 Shore canopy / 7510",
        };
        for (const auto& pref : srcPrefixes) {
            TreeTemplate tpl{};
            glm::vec3 bMin(1e9f), bMax(-1e9f);
            for (Entity e : regT.view<MeshRenderer>()) {
                const auto& mr = regT.get<MeshRenderer>(e);
                if (!mr.visible || mr.meshId >= meshesT.size() || !regT.has<Transform>(e)) continue;
                const auto& m = meshesT[mr.meshId];
                if (m.dynamic) continue;
                if (std::string_view(m.name).find(pref) == std::string_view::npos) continue;
                const Transform tf = regT.get<Transform>(e);
                const glm::mat4 wm = tf.matrix();
                const glm::vec3 c0 = glm::vec3(wm * glm::vec4(m.aabbMin, 1.0f));
                const glm::vec3 c1 = glm::vec3(wm * glm::vec4(m.aabbMax, 1.0f));
                bMin = glm::min(bMin, glm::min(c0, c1));
                bMax = glm::max(bMax, glm::max(c0, c1));
                tpl.parts.push_back({mr, tf});
            }
            if (!tpl.parts.empty() && bMin.x < bMax.x) {
                tpl.anchor = glm::vec3(0.5f * (bMin.x + bMax.x), bMin.y, 0.5f * (bMin.z + bMax.z));
                templates.push_back(std::move(tpl));
            }
        }
        if (!templates.empty()) {
            struct WestTreeInst { f32 x, z, y, yawDeg, scale; int tplIdx; };
            static constexpr WestTreeInst kWestGrove[] = {
                { 42.0f,  15.5f, -0.48f,  25.f, 1.08f, 0},
                { 35.5f,  20.5f, -0.50f, 110.f, 1.15f, 1},
                { 30.0f,  26.5f, -0.52f, 210.f, 1.22f, 2},
                { 26.5f,  14.5f, -0.50f,  68.f, 1.18f, 0},
                { 22.0f,  23.0f, -0.52f, 145.f, 1.26f, 1},
                { 28.0f,  32.0f, -0.52f, 290.f, 1.12f, 2},
                { 36.5f,  33.5f, -0.50f,  40.f, 1.05f, 3},
                { 44.0f,  35.0f, -0.48f, 175.f, 1.02f, 4},
                { 18.0f,  17.5f, -0.55f, 315.f, 1.30f, 2},
                { 16.0f,  28.5f, -0.55f,  92.f, 1.28f, 0},
                { 32.0f,   8.0f, -0.48f, 195.f, 1.12f, 4},
                { 24.0f,   6.0f, -0.50f,  15.f, 1.20f, 3},
            };
            std::vector<std::pair<MeshRenderer, Transform>> clones;
            for (const auto& inst : kWestGrove) {
                const auto& tpl = templates[static_cast<std::size_t>(inst.tplIdx) % templates.size()];
                const glm::quat q = glm::angleAxis(glm::radians(inst.yawDeg), glm::vec3(0.0f, 1.0f, 0.0f));
                const glm::vec3 dst(inst.x, inst.y, inst.z);
                for (const auto& [mr, srcTf] : tpl.parts) {
                    Transform tf = srcTf;
                    const glm::vec3 rel = (srcTf.position - tpl.anchor) * inst.scale;
                    tf.position = dst + q * rel;
                    tf.rotation = q * srcTf.rotation;
                    tf.scale    = srcTf.scale * inst.scale;
                    clones.push_back({mr, tf});
                }
            }
            for (const auto& [mr, tf] : clones) {
                Entity id = regT.create();
                regT.emplace<Transform>(id, tf);
                regT.emplace<PrevTransform>(id, PrevTransform{tf.matrix()});
                regT.emplace<MeshRenderer>(id, mr);
            }
            AETHER_INFO("IslaVistaUpgrade", "Pass B2: Instanced %zu real botanical tree parts across 12 west Del Playa horizon sites (0 extra BLASes)", clones.size());
        }
    }

    AETHER_INFO("IslaVistaUpgrade", "Pass B: Built 3D overlapping cedar mansards + sealed 11 open lots + real botanical west horizon");
}

// =============================================================================
// 8. PASS C: Clean 6570 Aperture Surgery + Interactive Sliding & Hinged Doors
// =============================================================================

struct CutBox {
    glm::vec3 mn;
    glm::vec3 mx;
};

bool triOverlapsAnyBox(const glm::vec3& a, const glm::vec3& b, const glm::vec3& c, const std::vector<CutBox>& boxes, bool centroidOnly = false) {
    const glm::vec3 ctr = (a + b + c) * (1.0f / 3.0f);
    const glm::vec3 tmin = glm::min(a, glm::min(b, c));
    const glm::vec3 tmax = glm::max(a, glm::max(b, c));
    for (const auto& bx : boxes) {
        if (centroidOnly) {
            if (ctr.x >= bx.mn.x && ctr.x <= bx.mx.x &&
                ctr.y >= bx.mn.y && ctr.y <= bx.mx.y &&
                ctr.z >= bx.mn.z && ctr.z <= bx.mx.z) {
                return true;
            }
        } else {
            if (tmax.x >= bx.mn.x && tmin.x <= bx.mx.x &&
                tmax.y >= bx.mn.y && tmin.y <= bx.mx.y &&
                tmax.z >= bx.mn.z && tmin.z <= bx.mx.z) {
                return true;
            }
        }
    }
    return false;
}

void perform6570ApertureSurgeryAndDoors(Scene& scene, const UpgradeMaterials& M) {
    auto& reg = scene.registry();
    auto& meshes = scene.meshes();
    const auto& mats = scene.materials();

    // Clean cut boxes for the 4 sliding glass doorways (SJ0, SJ2, SJ5, SJ7) + 4 front windows (SJ1, SJ3, SJ4, SJ6)
    const std::vector<CutBox> floatCoatCuts = {
        // West 1F Slider (SJ0) & Window (SJ1)
        {{79.60f, -0.20f, 10.95f}, {81.50f, 2.15f, 11.45f}},
        {{83.38f,  0.88f, 10.95f}, {85.14f, 2.08f, 11.45f}},
        // West 2F Slider (SJ2) & Window (SJ3)
        {{79.60f,  2.95f, 10.95f}, {81.50f, 5.29f, 11.45f}},
        {{83.38f,  4.02f, 10.95f}, {85.14f, 5.22f, 11.45f}},
        // East 1F Window (SJ4) & Widened Slider (SJ5: 2.00m wide -> >= 0.92m clear walkthrough!)
        {{93.35f,  0.94f, 14.10f}, {94.93f, 2.15f, 14.65f}},
        {{96.42f, -0.12f, 14.10f}, {98.41f, 2.20f, 14.65f}},
        // East 2F Window (SJ6) & Widened Slider (SJ7)
        {{93.35f,  4.08f, 14.10f}, {94.93f, 5.29f, 14.65f}},
        {{96.42f,  3.02f, 14.10f}, {98.41f, 5.34f, 14.65f}},
    };

    const std::vector<CutBox> latticeGateCut = {
        {{88.62f, -0.24f, 13.15f}, {89.78f, 1.95f, 13.50f}},
    };

    const std::vector<CutBox> sideDoorCuts = {
        // East wing west-wall side entry doorway into central breezeway (X=91.18, Z[8.62..9.54], Y[-0.20..1.96])
        {{90.98f, -0.20f, 8.62f}, {91.45f, 1.96f, 9.54f}},
        // West wing east-wall side entry doorway into central breezeway (X=87.18, Z[8.62..9.54], Y[-0.22..1.94])
        {{86.95f, -0.22f, 8.62f}, {87.45f, 1.94f, 9.54f}},
    };

    const std::vector<CutBox> interiorStubCuts = {
        // Clear old stub partition walls strictly inside 6570 East Wing (X[91.45..99.95], Z[1.30..14.15])
        // & West Wing front open area (X[81.10..86.95], Z[2.00..10.95]) — preserves all exterior masonry facades!
        {{91.45f, -0.10f, 1.30f}, {99.95f, 5.58f, 14.15f}},
        {{81.10f, -0.10f, 2.00f}, {86.95f, 5.50f, 10.95f}},
    };

    std::size_t clippedTris = 0;
    std::size_t hiddenStaticPanels = 0;

    auto clipEntityMesh = [&](Entity e, MeshData& mesh, const std::vector<CutBox>& cuts, bool centroidOnly) {
        if (mesh.vertices.empty() || mesh.indices.size() < 3u) return;
        const glm::mat4 world = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
        std::vector<u32> kept;
        kept.reserve(mesh.indices.size());
        for (std::size_t i = 0; i + 2u < mesh.indices.size(); i += 3u) {
            const u32 i0 = mesh.indices[i + 0u];
            const u32 i1 = mesh.indices[i + 1u];
            const u32 i2 = mesh.indices[i + 2u];
            const glm::vec3 p0 = glm::vec3(world * glm::vec4(mesh.vertices[i0].position, 1.0f));
            const glm::vec3 p1 = glm::vec3(world * glm::vec4(mesh.vertices[i1].position, 1.0f));
            const glm::vec3 p2 = glm::vec3(world * glm::vec4(mesh.vertices[i2].position, 1.0f));
            if (triOverlapsAnyBox(p0, p1, p2, cuts, centroidOnly)) {
                ++clippedTris;
                continue;
            }
            kept.push_back(i0);
            kept.push_back(i1);
            kept.push_back(i2);
        }
        if (kept.size() != mesh.indices.size()) {
            mesh.indices.swap(kept);
            computeBounds(mesh);
        }
    };

    std::vector<u8> meshDone(meshes.size(), 0u);
    for (Entity e : reg.view<MeshRenderer>()) {
        auto& mr = reg.get<MeshRenderer>(e);
        if (!mr.visible || mr.meshId >= meshes.size()) continue;
        MeshData& mesh = meshes[mr.meshId];
        const std::string_view nm(mesh.name);
        const std::string_view matNm = (mr.materialId < mats.size()) ? std::string_view(mats[mr.materialId].name) : std::string_view{};

        // 1. Cut blocking stucco out of Float coat 0 & Float coat 1 across all 8 openings (4 sliders + 4 windows)!
        if ((nm.find("Float coat 0") != std::string_view::npos || nm.find("Float coat 1") != std::string_view::npos) &&
            matNm == "IV70 shell") {
            if (!meshDone[mr.meshId]) {
                clipEntityMesh(e, mesh, floatCoatCuts, false);
                meshDone[mr.meshId] = 1u;
            }
        }
        // 2. Cut breezeway garden gate opening cleanly in 6570 | Garden lattice (exact overlap removes all 635 spanning bars!)
        else if (nm.find("Garden lattice") != std::string_view::npos) {
            if (!meshDone[mr.meshId]) {
                clipEntityMesh(e, mesh, latticeGateCut, false);
                meshDone[mr.meshId] = 1u;
            }
        }
        // 3. Remove old blocking giant interior backdrop quads (p01 Interior, p05 Drift, p17 Weathered, p02 Enamel ceiling)
        //    and stub walls inside 6570 / custom masonry.001 so our remodeled 2-story interiors & windows are 100% open!
        else if (nm.find("6570 / custom masonry.001") != std::string_view::npos) {
            if (matNm == "Interior" || matNm == "Drift" || matNm == "Weathered") {
                mr.visible = false;
                mr.primaryVisible = false;
                mr.secondaryVisible = false;
                mr.castShadows = false;
                ++hiddenStaticPanels;
            } else if (matNm == "Render / Tangerine" || matNm == "Render / Bone" || matNm == "Enamel") {
                if (!meshDone[mr.meshId]) {
                    // Clip side entry doorways with exact AABB overlap (razor-clean jambs, zero jagged edge slivers!)
                    clipEntityMesh(e, mesh, sideDoorCuts, false);
                    std::vector<CutBox> combined = interiorStubCuts;
                    combined.insert(combined.end(), floatCoatCuts.begin(), floatCoatCuts.end());
                    clipEntityMesh(e, mesh, combined, true);
                    meshDone[mr.meshId] = 1u;
                }
            }
        }
        // 4. Hide static blocking mullions, glass, shade, track & frame parts on SJ0, SJ2, SJ5, SJ7
        //    so our widened live interactive sliding glass doors are 100% unobstructed!
        else if (nm.find("Sliding joinery 0") != std::string_view::npos ||
                 nm.find("Sliding joinery 2") != std::string_view::npos ||
                 nm.find("Sliding joinery 5") != std::string_view::npos ||
                 nm.find("Sliding joinery 7") != std::string_view::npos) {
            const bool isWidenedEastSlider = (nm.find("Sliding joinery 5") != std::string_view::npos ||
                                              nm.find("Sliding joinery 7") != std::string_view::npos);
            if (isWidenedEastSlider ||
                matNm == "IV70 pane" || matNm == "IV70 shade" || matNm == "IV70 linen" ||
                matNm == "IV70 track" || matNm == "IV70 gasket" || matNm == "IV70 chalk" || matNm == "IV70 satin") {
                mr.visible = false;
                mr.primaryVisible = false;
                mr.secondaryVisible = false;
                mr.castShadows = false;
                ++hiddenStaticPanels;
            }
        }
        // 5. On the 4 front windows (SJ1, SJ3, SJ4, SJ6), open the heavy opaque shade curtains slightly by hiding
        //    only the opaque blind sheets and upgrading window glass to clear glass so real sunlit interiors shine through!
        else if (nm.find("Sliding joinery 1") != std::string_view::npos ||
                 nm.find("Sliding joinery 3") != std::string_view::npos ||
                 nm.find("Sliding joinery 4") != std::string_view::npos ||
                 nm.find("Sliding joinery 6") != std::string_view::npos) {
            if (matNm == "IV70 shade" || matNm == "IV70 linen") {
                mr.visible = false;
                mr.primaryVisible = false;
                mr.secondaryVisible = false;
                mr.castShadows = false;
                ++hiddenStaticPanels;
            } else if (matNm == "IV70 pane") {
                mr.materialId = M.clearGlass;
            }
        }
    }

    // Spawn all 7 live interactive doors (resident dynamic transforms, 0 TLAS/BVH rebuilds!)
    // 1-4: 6570's 4 Sliding Glass Patio & 2nd-Floor Balcony Doors (East SJ5/SJ7 widened to 2.00m -> >= 0.92m clear walkthrough!)
    spawnInteractiveSliderDoor(scene, M, "East Patio Slider",    96.42f, 98.42f, -0.15f, 2.22f, 14.31f, true);
    spawnInteractiveSliderDoor(scene, M, "East Balcony Slider",  96.42f, 98.42f,  2.98f, 5.36f, 14.31f, true);
    spawnInteractiveSliderDoor(scene, M, "West Patio Slider",    79.60f, 81.50f, -0.22f, 2.16f, 11.15f, true);
    spawnInteractiveSliderDoor(scene, M, "West Balcony Slider",  79.60f, 81.50f,  2.92f, 5.30f, 11.15f, true);

    // 5-7: Hinged Coastal Shaker Entry Doors + Breezeway Garden Gate (swing cleanly clear of interior casings at 83.6 deg!)
    // East wing side entry door (hinged at X=91.26, Z=8.63, extends along +Z [yaw=-pi/2], swings inward +X!)
    spawnInteractiveHingedDoor(scene, M, "East Entry Door",   {91.26f, -0.20f, 8.63f}, 0.90f, 2.14f, -0.5f * kPi,  1.46f, false);
    // West wing side entry door (hinged at X=87.14, Z=8.63, extends along +Z [yaw=-pi/2], swings inward -X!)
    spawnInteractiveHingedDoor(scene, M, "West Entry Door",   {87.14f, -0.23f, 8.63f}, 0.90f, 2.14f, -0.5f * kPi, -1.46f, false);
    // Central courtyard breezeway garden gate (hinged at X=88.66, Z=13.31, swings inward -Z!)
    spawnInteractiveHingedDoor(scene, M, "Courtyard Gate",    {88.66f, -0.22f, 13.31f}, 1.08f, 1.88f, 0.0f,       1.52f, true);

    AETHER_INFO("IslaVistaUpgrade", "Pass C: Clipped %zu blocking aperture tris, replaced %zu static panes, spawned %zu live interactive doors",
                clippedTris, hiddenStaticPanels, scene.interactiveDoors().size());
}

// =============================================================================
// 9. PASS D: Hero Walk-In Furnished 6570 Del Playa Interior
//    (1F East Living + Interior Oak Stairs + 2F Master Bedroom -> Veranda 1 Balcony;
//     1F West Galley Kitchen & Dining + Interior Oak Stairs + 2F Loft -> Veranda 0 Balcony!)
// =============================================================================

void buildInteriorStaircase(ArchBatch& batch, const UpgradeMaterials& M,
                            f32 x0, f32 x1, f32 zBottom, f32 zTop, f32 yBottom, f32 yTop,
                            bool railOnLeft, bool railOnRight) {
    constexpr int kSteps = 16;
    const f32 dz = (zTop - zBottom) / kSteps;
    const f32 dy = (yTop - yBottom) / kSteps;
    const f32 stepDir = (dz >= 0.0f) ? 1.0f : -1.0f;

    for (int i = 0; i < kSteps; ++i) {
        const f32 za = zBottom + dz * i;
        const f32 zb = zBottom + dz * (i + 1);
        const f32 zMin = std::min(za, zb);
        const f32 zMax = std::max(za, zb);
        const f32 yPrev = yBottom + dy * i;
        const f32 yCur  = yBottom + dy * (i + 1);

        // White painted closed riser & structural stair carriage below tread
        batch.mat(M.whiteTrim).addChamferedBox({x0, yPrev - 0.14f, zMin}, {x1, yCur - 0.036f, zMax}, 0.004f, 0.8f, 0.76f, 0.94f);
        // Chamfered wide-plank white oak tread with subtle 22mm bullnose overhang!
        const f32 noseMin = (stepDir > 0.0f) ? (zMin - 0.022f) : zMin;
        const f32 noseMax = (stepDir > 0.0f) ? zMax : (zMax + 0.022f);
        batch.mat(M.oakFloor).addChamferedBox({x0 - 0.01f, yCur - 0.038f, noseMin}, {x1 + 0.01f, yCur, noseMax}, 0.008f, 0.75f, 0.82f, 1.0f);

        // Vertical brushed-iron balusters every step
        const f32 zMid = 0.5f * (zMin + zMax);
        if (railOnLeft) {
            batch.mat(M.darkBronze).addCylinder({x0 + 0.045f, yCur, zMid}, {x0 + 0.045f, yCur + 0.90f, zMid}, 0.011f, 0.011f, 8);
        }
        if (railOnRight) {
            batch.mat(M.darkBronze).addCylinder({x1 - 0.045f, yCur, zMid}, {x1 - 0.045f, yCur + 0.90f, zMid}, 0.011f, 0.011f, 8);
        }
    }

    // Continuous sloped oak handrails + square oak newel posts at bottom & top
    auto addRail = [&](f32 rx) {
        // Bottom & top chamfered oak newel posts
        batch.mat(M.oakFurniture).addChamferedBox({rx - 0.042f, yBottom, zBottom - 0.042f}, {rx + 0.042f, yBottom + 1.02f, zBottom + 0.042f}, 0.008f, 1.0f);
        batch.mat(M.oakFurniture).addChamferedBox({rx - 0.042f, yTop, zTop - 0.042f}, {rx + 0.042f, yTop + 1.02f, zTop + 0.042f}, 0.008f, 1.0f);
        // Sloped oak handrail cylinder/bar
        batch.mat(M.oakFurniture).addCylinder({rx, yBottom + 0.94f, zBottom}, {rx, yTop + 0.94f, zTop}, 0.028f, 0.028f, 12);
    };
    if (railOnLeft)  addRail(x0 + 0.045f);
    if (railOnRight) addRail(x1 - 0.045f);
}

void build6570WalkInInteriors(Scene& scene, const UpgradeMaterials& M) {
    ArchBatch in{};

    // =========================================================================
    // A. 6570 EAST WING — 1ST FLOOR LIVING ROOM (strictly inset inside X[91.38..100.06], Z[1.20..14.16], floor Y=-0.20, ceil Y=2.84)
    // =========================================================================
    {
        const f32 x0 = 91.44f, x1 = 99.98f, z0 = 1.20f, z1 = 14.16f;
        const f32 yF = -0.20f, yC = 2.84f;

        // 1. Watertight wide-plank white oak floor slab (long 2m coastal oak boards at 0.24 uvScale!)
        in.mat(M.oakFloor).addChamferedBox({x0 - 0.08f, yF - 0.14f, z0 - 0.04f}, {x1 + 0.08f, yF, z1 + 0.16f}, 0.006f, 0.24f, 0.85f, 1.0f);
        // 2. Crisp drywall inner lining walls strictly inset inside exterior peach stucco (ZERO exterior bleed!)
        // Back wall (Z=z0)
        in.mat(M.drywall).addChamferedBox({x0, yF, z0 - 0.12f}, {x1, yC, z0}, 0.006f, 0.40f, 0.82f, 0.98f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yF, z0}, {x1, yF + 0.13f, z0 + 0.024f}, 0.005f, 0.8f, 0.82f, 0.98f);
        // East wall (X=x1, extends outward only to 100.08 — strictly inside exterior peach wall at 100.24!)
        in.mat(M.drywall).addChamferedBox({x1, yF, z0}, {x1 + 0.09f, yC, z1}, 0.006f, 0.40f, 0.82f, 0.98f);
        in.mat(M.whiteTrim).addChamferedBox({x1 - 0.024f, yF, z0}, {x1, yF + 0.13f, z1}, 0.005f, 0.8f, 0.82f, 0.98f);
        // West wall (X=x0, extends outward only to 91.36 — strictly inside exterior wall at 91.22!)
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, yF, z0}, {x0, yC, 8.60f}, 0.006f, 0.40f, 0.82f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, yF, 9.56f}, {x0, yC, z1}, 0.006f, 0.40f, 0.82f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, 1.98f, 8.60f}, {x0, yC, 9.56f}, 0.006f, 0.40f, 0.88f, 0.98f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yF, z0}, {x0 + 0.024f, yF + 0.13f, 8.58f}, 0.005f, 0.8f, 0.82f, 0.98f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yF, 9.58f}, {x0 + 0.024f, yF + 0.13f, z1}, 0.005f, 0.8f, 0.82f, 0.98f);
        // Beveled door casing around East side entry door
        in.mat(M.whiteTrim).addChamferedBox({x0 - 0.24f, yF, 8.54f}, {x0 + 0.04f, 2.02f, 8.62f}, 0.008f, 1.0f);
        in.mat(M.whiteTrim).addChamferedBox({x0 - 0.24f, yF, 9.54f}, {x0 + 0.04f, 2.02f, 9.62f}, 0.008f, 1.0f);
        in.mat(M.whiteTrim).addChamferedBox({x0 - 0.24f, 1.96f, 8.54f}, {x0 + 0.04f, 2.06f, 9.62f}, 0.008f, 1.0f);
        // Front interior wall segments around Window SJ4 (X[93.30..94.98], Y[0.90..2.19]) & Widened Slider SJ5 (X[96.40..98.43])
        in.mat(M.drywall).addChamferedBox({x0, yF, z1 - 0.08f}, {93.30f, yC, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({93.30f, yF, z1 - 0.08f}, {94.98f, 0.88f, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({93.30f, 2.20f, z1 - 0.08f}, {94.98f, yC, z1}, 0.005f, 0.40f, 0.90f, 0.98f);
        in.mat(M.drywall).addChamferedBox({94.98f, yF, z1 - 0.08f}, {96.40f, yC, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({96.40f, 2.24f, z1 - 0.08f}, {98.43f, yC, z1}, 0.005f, 0.40f, 0.90f, 0.98f);
        in.mat(M.drywall).addChamferedBox({98.43f, yF, z1 - 0.08f}, {x1, yC, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        // Beveled window sill & interior trim on SJ4
        in.mat(M.whiteTrim).addChamferedBox({93.24f, 0.84f, z1 - 0.14f}, {95.04f, 0.90f, z1 + 0.05f}, 0.008f, 1.0f);

        // 3. 1F Ceiling / 2F Floor Slab (Y=2.84..2.95) with CLEAN STAIRWELL CUTOUT at X[91.32..93.25], Z[3.20..8.15]!
        const f32 y2F = 2.95f;
        in.mat(M.ceilingPlaster).addChamferedBox({93.25f, yC, z0}, {x1, yC + 0.05f, z1}, 0.004f, 0.4f, 0.92f, 1.0f);
        in.mat(M.ceilingPlaster).addChamferedBox({x0, yC, z0}, {93.25f, yC + 0.05f, 3.20f}, 0.004f, 0.4f, 0.92f, 1.0f);
        in.mat(M.ceilingPlaster).addChamferedBox({x0, yC, 8.15f}, {93.25f, yC + 0.05f, z1}, 0.004f, 0.4f, 0.92f, 1.0f);
        in.mat(M.oakFloor).addChamferedBox({93.25f, yC + 0.05f, z0}, {x1, y2F, z1 + 0.12f}, 0.005f, 0.24f, 0.86f, 1.0f);
        in.mat(M.oakFloor).addChamferedBox({x0, yC + 0.05f, z0}, {93.25f, y2F, 3.20f}, 0.005f, 0.24f, 0.86f, 1.0f);
        in.mat(M.oakFloor).addChamferedBox({x0, yC + 0.05f, 8.15f}, {93.25f, y2F, z1 + 0.12f}, 0.005f, 0.24f, 0.86f, 1.0f);
        // White painted stairwell fascia trim sealing slab cutout edges cleanly
        in.mat(M.whiteTrim).addChamferedBox({93.22f, yC, 3.20f}, {93.26f, y2F, 8.15f}, 0.003f, 0.8f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yC, 8.12f}, {93.26f, y2F, 8.16f}, 0.003f, 0.8f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yC, 3.19f}, {93.26f, y2F, 3.23f}, 0.003f, 0.8f);

        // 4. Walkable Interior Oak Staircase along West wall rising from Z=7.95 (bottom) -> Z=3.20 (2F landing)!
        buildInteriorStaircase(in, M, 91.42f, 93.22f, 7.95f, 3.20f, yF, y2F, false, true);

        // 5. Furnished Living Room (Jute rug, L-shaped tufted linen sectional sofa, chamfered coffee table, credenza + TV, surfboards, art, lamps!)
        // Woven coastal jute area rug
        in.mat(M.juteRug).addChamferedBox({93.75f, yF, 8.10f}, {97.85f, yF + 0.018f, 12.10f}, 0.006f, 0.85f, 0.82f, 1.0f);

        // Mid-Century L-Shaped Coastal Linen Sectional Sofa (facing East media wall & front patio!)
        {
            // Base plinth + tapered oak legs
            in.mat(M.oakFurniture).addChamferedBox({93.95f, yF + 0.13f, 8.45f}, {95.02f, yF + 0.24f, 11.45f}, 0.012f, 0.8f);
            in.mat(M.oakFurniture).addChamferedBox({94.95f, yF + 0.13f, 8.45f}, {96.85f, yF + 0.24f, 9.48f}, 0.012f, 0.8f);
            for (glm::vec2 lp : {glm::vec2{94.08f, 8.58f}, {94.08f, 11.32f}, {94.90f, 11.32f}, {96.72f, 8.58f}, {96.72f, 9.35f}, {94.90f, 9.35f}}) {
                in.mat(M.oakFurniture).addCylinder({lp.x, yF, lp.y}, {lp.x, yF + 0.14f, lp.y}, 0.022f, 0.032f, 10);
            }
            // Sculpted seat cushions (3 along main run + chaise)
            in.mat(M.sofaLinen).addCushion({94.52f, yF + 0.34f, 8.98f},  {0.48f, 0.115f, 0.48f});
            in.mat(M.sofaLinen).addCushion({94.52f, yF + 0.34f, 9.96f},  {0.48f, 0.115f, 0.48f});
            in.mat(M.sofaLinen).addCushion({94.52f, yF + 0.34f, 10.94f}, {0.48f, 0.115f, 0.48f});
            in.mat(M.sofaLinen).addCushion({95.46f, yF + 0.34f, 8.98f},  {0.46f, 0.115f, 0.48f});
            in.mat(M.sofaLinen).addCushion({96.38f, yF + 0.34f, 8.98f},  {0.46f, 0.115f, 0.48f});
            // Upholstered back & armrests
            in.mat(M.sofaLinen).addChamferedBox({93.92f, yF + 0.22f, 8.42f}, {94.18f, yF + 0.82f, 11.48f}, 0.035f, 1.0f);
            in.mat(M.sofaLinen).addChamferedBox({93.92f, yF + 0.22f, 8.42f}, {96.88f, yF + 0.82f, 8.68f}, 0.035f, 1.0f);
            in.mat(M.sofaLinen).addChamferedBox({93.92f, yF + 0.22f, 11.30f}, {95.04f, yF + 0.64f, 11.52f}, 0.035f, 1.0f);
            // Soft pillowed backrest & accent coastal throw pillows (seafoam & terracotta!)
            in.mat(M.sofaLinen).addCushion({94.28f, yF + 0.64f, 9.95f},  {0.14f, 0.22f, 0.46f});
            in.mat(M.sofaLinen).addCushion({94.28f, yF + 0.64f, 10.88f}, {0.14f, 0.22f, 0.44f});
            in.mat(M.sofaLinen).addCushion({95.55f, yF + 0.64f, 8.78f},  {0.46f, 0.22f, 0.14f});
            in.mat(M.pillowSeafoam).addCushion({94.36f, yF + 0.56f, 9.08f},  {0.18f, 0.18f, 0.16f});
            in.mat(M.pillowTerra).addCushion({94.42f, yF + 0.56f, 11.12f}, {0.16f, 0.17f, 0.16f});
            in.mat(M.pillowSeafoam).addCushion({96.42f, yF + 0.56f, 8.86f},  {0.17f, 0.18f, 0.14f});
        }

        // Chamfered Live-Edge Oak Coffee Table + Hardcover Surf Books + Ceramic Mug
        {
            const f32 tx = 96.15f, tz = 10.55f;
            ArchBatch table;
            table.mat(M.oakFurniture).addChamferedBox({tx - 0.56f, yF + 0.36f, tz - 0.72f}, {tx + 0.56f, yF + 0.42f, tz + 0.72f}, 0.018f, 0.8f);
            table.mat(M.oakFurniture).addChamferedBox({tx - 0.46f, yF + 0.14f, tz - 0.58f}, {tx + 0.46f, yF + 0.17f, tz + 0.58f}, 0.010f, 0.8f);
            for (f32 dx : {-0.44f, 0.44f}) {
                for (f32 dz : {-0.58f, 0.58f}) {
                    table.mat(M.oakFurniture).addCylinder({tx + dx * 1.08f, yF, tz + dz * 1.06f}, {tx + dx, yF + 0.37f, tz + dz}, 0.018f, 0.026f, 10);
                }
            }
            // Coffee table books & ceramic cup
            table.mat(M.coastalArtBlue).addChamferedBox({tx - 0.22f, yF + 0.42f, tz - 0.36f}, {tx + 0.12f, yF + 0.455f, tz - 0.08f}, 0.004f, 1.5f);
            table.mat(M.beddingWhite).addChamferedBox({tx - 0.18f, yF + 0.455f, tz - 0.32f}, {tx + 0.08f, yF + 0.482f, tz - 0.12f}, 0.004f, 1.5f);
            table.mat(M.terracottaPot).addCylinder({tx + 0.22f, yF + 0.42f, tz + 0.24f}, {tx + 0.22f, yF + 0.52f, tz + 0.24f}, 0.042f, 0.046f, 12);
            table.flushStatic(scene,"IV2_CoffeeTable");
        }

        // Fluted Oak Media Credenza + Slim Wall-Mounted OLED TV strictly clear of East drywall (X <= 99.97!)
        {
            const f32 cz = 10.45f;
            // Folded carcass with a recessed back and open front. Trace
            // each wall section around the lip rather than filling its cavity.
            auto profile=[](ArchBucket& b,glm::vec3 c,float w,float h,float deep,float gauge,bool vertical){
                auto rim=[&](float d,float r){
                    auto point=[&](float u,float v){
                        return c+(vertical?glm::vec3(u,d,-v):glm::vec3(-d,v,u));
                    };
                    return std::array<glm::vec3,4>{point(r-w,r-h),point(w-r,r-h),point(w-r,h-r),point(r-w,h-r)};
                };
                auto old=rim(0,.004f);
                b.addQuad(old[3],old[2],old[1],old[0]);
                for(auto p:std::array<glm::vec2,6>{{{.004f,0},{deep-.004f,0},{deep,.004f},
                    {deep,gauge-.003f},{deep-.003f,gauge},{gauge,gauge}}}){
                    auto next=rim(p.x,p.y);
                    for(int i=0;i<4;++i){
                        int k=(i+1)%4;
                        b.addQuad(old[i],old[k],next[k],next[i],1.f);
                    }
                    old=next;
                }
                b.addQuad(old[0],old[1],old[2],old[3]);
            };
            ArchBatch console;
            profile(console.mat(M.oakFurniture),{99.97f,yF+.39f,cz},1.25f,.25f,.58f,.024f,false);
            console.flushStatic(scene,"IV2_Credenza");
            for (f32 lz : {cz - 1.12f, cz, cz + 1.12f}) {
                in.mat(M.darkBronze).addCylinder({99.49f, yF, lz}, {99.49f, yF + 0.15f, lz}, 0.018f, 0.022f, 8);
                in.mat(M.darkBronze).addCylinder({99.87f, yF, lz}, {99.87f, yF + 0.15f, lz}, 0.018f, 0.022f, 8);
            }
            // Brass drawer pulls
            for (f32 pz : {cz - 0.80f, cz, cz + 0.80f}) {
                Scene::InteractiveDoor d{};
                d.kind=Scene::DoorKind::Sliding;d.pushable=false;
                d.label="Media drawer "+std::to_string(2+int(std::round((pz-cz)/.8f)));
                d.pivotWorld={99.65f,yF+.39f,pz};
                d.slideDeltaWorld={-.37f,0,0};
                d.colliderHalfExtents={.256f,.216f,.392f};
                d.interactAnchorLocal={-.274f,.062f,0};
                d.interactAnchorWorld=d.pivotWorld+d.interactAnchorLocal;
                ArchBatch drawer;
                profile(drawer.mat(M.oakFurniture),{0,-.216f,0},.256f,.392f,.432f,.016f,true);
                // Folded brass finger pull. Sweep the rolled lip and mounting
                // flange around the outward bow between the fixing points.
                auto& pull=drawer.mat(M.brassHardware);
                auto section=[](int i,int k){
                    constexpr float path[][2]={{0,.008f},{.001f,.011f},{.006f,.012f},{.011f,.008f},
                        {.012f,-.003f},{.011f,-.008f},{.008f,-.009f},{.008f,.004f},{.005f,.008f}};
                    float u=i/24.f;
                    float bow=.028f*std::pow(std::sin(kPi*u),2.f);
                    return glm::vec3(-.252f-bow-path[k][0],.062f+path[k][1],-.108f+.216f*u);
                };
                for(int k=0;k<9;++k){
                    int n=(k+1)%9;
                    for(int i=0;i<24;++i)
                        pull.addQuad(section(i,k),section(i,n),section(i+1,n),section(i+1,k));
                }
                constexpr int cap[][3]={{8,0,1},{8,1,2},{8,2,3},{8,3,7},{7,3,4},{7,4,5},{7,5,6}};
                for(auto& t:cap){
                    pull.addTri(section(0,t[0]),section(0,t[2]),section(0,t[1]),{0,0},{0,1},{1,0});
                    pull.addTri(section(24,t[0]),section(24,t[1]),section(24,t[2]),{0,0},{1,0},{0,1});
                }
                drawer.flushToPropGroup(scene,"IV2_"+d.label,d.prop);
                scene.addInteractiveDoor(std::move(d));
            }
            // Wall-mounted slim OLED TV mounted cleanly onto East drywall face (X <= 99.975!)
            in.mat(M.darkBronze).addChamferedBox({99.89f, yF + 0.94f, cz - 0.88f}, {99.975f, yF + 1.92f, cz + 0.88f}, 0.008f, 1.0f);
            ArchBatch oled;
            oled.mat(M.darkScreen).addChamferedBox({99.878f, yF + 0.96f, cz - 0.86f}, {99.895f, yF + 1.90f, cz + 0.86f}, 0.002f, 1.0f);
            oled.flushStatic(scene,"IV2_Switch_TV");
            // Warm ceramic table lamp on credenza
            in.mat(M.terracottaPot).addCylinder({99.65f, yF + 0.64f, cz + 0.96f}, {99.65f, yF + 0.88f, cz + 0.96f}, 0.085f, 0.055f, 14);
            in.mat(M.lampShadeWarm).addCylinder({99.65f, yF + 0.86f, cz + 0.96f}, {99.65f, yF + 1.12f, cz + 0.96f}, 0.16f, 0.12f, 16);
        }

        // Twin-Fin Fiberglass Surfboard Wall Rack on Back Wall (Z=1.20, X=96.2..99.4, boards clear of back drywall!)
        in.mat(M.oakFurniture).addChamferedBox({96.15f, yF + 1.25f, z0}, {99.45f, yF + 1.32f, z0 + 0.28f}, 0.008f, 1.0f);
        in.mat(M.oakFurniture).addChamferedBox({96.15f, yF + 1.85f, z0}, {99.45f, yF + 1.92f, z0 + 0.28f}, 0.008f, 1.0f);
        in.mat(M.surfBoardCream).addSurfboard({97.80f, yF + 1.38f, z0 + 0.26f}, {1.0f, 0.0f, 0.0f}, {0.0f, 0.18f, 0.98f}, 2.10f, 0.52f, 0.068f);
        in.mat(M.surfBoardTeal).addSurfboard({97.90f, yF + 1.98f, z0 + 0.26f}, {1.0f, 0.0f, 0.0f}, {0.0f, 0.18f, 0.98f}, 1.94f, 0.48f, 0.064f);

        // Framed Coastal Art Gallery Pair cleanly beside the staircase (zero overlap with surfboards!)
        for (int ai = 0; ai < 2; ++ai) {
            const f32 ax = 93.95f + ai * 1.12f;
            in.mat(M.oakFurniture).addChamferedBox({ax - 0.42f, yF + 1.28f, z0}, {ax + 0.42f, yF + 2.10f, z0 + 0.045f}, 0.008f, 1.0f);
            in.mat(M.beddingWhite).addChamferedBox({ax - 0.37f, yF + 1.33f, z0 + 0.03f}, {ax + 0.37f, yF + 2.05f, z0 + 0.048f}, 0.003f, 1.0f);
            in.mat(ai == 0 ? M.coastalArtBlue : M.coastalArtGold).addChamferedBox({ax - 0.29f, yF + 1.42f, z0 + 0.044f}, {ax + 0.29f, yF + 1.96f, z0 + 0.052f}, 0.002f, 1.0f);
        }

        // Potted indoor coastal plant in living room corner beside window SJ4
        addIndoorPottedPlant(in, M, {92.25f, yF, 13.55f}, 1.25f);
        // Ceiling recessed can light bezels + warm diffusers
        for (glm::vec2 lp : {glm::vec2{95.4f, 10.6f}, {98.2f, 10.6f}, {95.8f, 5.2f}, {98.2f, 5.2f}}) {
            in.mat(M.whiteTrim).addCylinder({lp.x, yC - 0.015f, lp.y}, {lp.x, yC + 0.01f, lp.y}, 0.095f, 0.095f, 14);
            in.mat(M.lampShadeWarm).addCylinder({lp.x, yC - 0.018f, lp.y}, {lp.x, yC - 0.004f, lp.y}, 0.068f, 0.068f, 12);
        }
    }

    // =========================================================================
    // B. 6570 EAST WING — 2ND FLOOR MASTER BEDROOM -> VERANDA 1 BALCONY
    //    (strictly inset inside X[91.44..99.98], Z[1.20..14.16], floor Y=2.95, ceil Y=5.64)
    // =========================================================================
    {
        const f32 x0 = 91.44f, x1 = 99.98f, z0 = 1.20f, z1 = 14.16f;
        const f32 yF = 2.95f, yC = 5.64f;

        // Watertight 2F drywall walls strictly inset inside exterior peach stucco (ZERO exterior bleed!)
        in.mat(M.drywall).addChamferedBox({x0, yF, z0 - 0.12f}, {x1, yC, z0}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x1, yF, z0}, {x1 + 0.09f, yC, z1}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, yF, z0}, {x0, yC, z1}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yF, z0}, {x1, yF + 0.12f, z0 + 0.024f}, 0.005f, 0.8f);
        in.mat(M.whiteTrim).addChamferedBox({x1 - 0.024f, yF, z0}, {x1, yF + 0.12f, z1}, 0.005f, 0.8f);
        in.mat(M.whiteTrim).addChamferedBox({x0, yF, z0}, {x0 + 0.024f, yF + 0.12f, z1}, 0.005f, 0.8f);
        // Front 2F wall around Window SJ6 (X[93.30..94.98], Y[4.04..5.33]) & Widened Balcony Slider SJ7 (X[96.40..98.43], Y[2.98..5.36])
        in.mat(M.drywall).addChamferedBox({x0, yF, z1 - 0.08f}, {93.30f, yC, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({93.30f, yF, z1 - 0.08f}, {94.98f, 4.02f, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({93.30f, 5.34f, z1 - 0.08f}, {94.98f, yC, z1}, 0.005f, 0.40f, 0.90f, 0.98f);
        in.mat(M.drywall).addChamferedBox({94.98f, yF, z1 - 0.08f}, {96.40f, yC, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({96.40f, 5.38f, z1 - 0.08f}, {98.43f, yC, z1}, 0.005f, 0.40f, 0.90f, 0.98f);
        in.mat(M.drywall).addChamferedBox({98.43f, yF, z1 - 0.08f}, {x1, yC, z1}, 0.005f, 0.40f, 0.84f, 0.98f);
        in.mat(M.whiteTrim).addChamferedBox({93.24f, 3.98f, z1 - 0.14f}, {95.04f, 4.04f, z1 + 0.05f}, 0.008f, 1.0f);

        // 2F Ceiling with Skylight Opening aligned over stairwell (X[91.83..93.62], Z[4.58..6.37])!
        in.mat(M.ceilingPlaster).addChamferedBox({93.62f, yC, z0}, {x1, yC + 0.06f, z1}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({x0, yC, z0}, {93.62f, yC + 0.06f, 4.58f}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({x0, yC, 6.37f}, {93.62f, yC + 0.06f, z1}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({x0, yC, 4.58f}, {91.83f, yC + 0.06f, 6.37f}, 0.004f, 0.4f);

        // Protective oak & iron Stairwell Guardrail around open stairwell void (X=93.25, Z[3.20..8.15] + end Z=8.15)!
        in.mat(M.oakFurniture).addChamferedBox({93.22f, yF + 0.96f, 3.20f}, {93.32f, yF + 1.02f, 8.20f}, 0.008f, 1.0f);
        in.mat(M.oakFurniture).addChamferedBox({x0, yF + 0.96f, 8.12f}, {93.32f, yF + 1.02f, 8.22f}, 0.008f, 1.0f);
        for (f32 bz = 3.40f; bz <= 8.05f; bz += 0.24f) {
            in.mat(M.darkBronze).addCylinder({93.27f, yF, bz}, {93.27f, yF + 0.96f, bz}, 0.010f, 0.010f, 8);
        }
        for (f32 bx = x0 + 0.20f; bx <= 93.15f; bx += 0.24f) {
            in.mat(M.darkBronze).addCylinder({bx, yF, 8.17f}, {bx, yF + 0.96f, 8.17f}, 0.010f, 0.010f, 8);
        }

        // Master Bedroom Furnishings: Oak Platform Bed + Layered Duvet & Pillows + Nightstands (strictly clear of East drywall X <= 99.97!)
        {
            const f32 bx = 98.66f, bz = 9.25f;
            // Woven bedroom rug under bed
            in.mat(M.juteRug).addChamferedBox({96.28f, yF, bz - 1.75f}, {99.92f, yF + 0.018f, bz + 1.75f}, 0.006f, 0.85f);
            // Low-profile chamfered oak platform bed (head flush against East drywall X=99.97!)
            in.mat(M.oakFurniture).addChamferedBox({bx - 1.15f, yF + 0.14f, bz - 0.98f}, {99.96f, yF + 0.28f, bz + 0.98f}, 0.014f, 0.7f);
            in.mat(M.oakFurniture).addChamferedBox({99.84f, yF + 0.14f, bz - 1.06f}, {99.97f, yF + 1.18f, bz + 1.06f}, 0.016f, 0.7f); // Headboard
            for (f32 dx : {-1.02f, 1.08f}) for (f32 dz : {-0.86f, 0.86f}) {
                in.mat(M.oakFurniture).addCylinder({bx + dx, yF, bz + dz}, {bx + dx, yF + 0.15f, bz + dz}, 0.028f, 0.032f, 10);
            }
            // Mattress + pillowed white linen duvet + seafoam knit foot throw + 4 stacked pillows
            in.mat(M.beddingWhite).addCushion({bx + 0.04f, yF + 0.44f, bz}, {1.06f, 0.17f, 0.90f}, 1.0f, 0.84f);
            in.mat(M.pillowSeafoam).addCushion({bx - 0.74f, yF + 0.50f, bz}, {0.34f, 0.13f, 0.93f}, 1.2f, 0.82f);
            in.mat(M.beddingWhite).addCushion({bx + 0.88f, yF + 0.66f, bz - 0.44f}, {0.20f, 0.12f, 0.36f});
            in.mat(M.beddingWhite).addCushion({bx + 0.88f, yF + 0.66f, bz + 0.44f}, {0.20f, 0.12f, 0.36f});
            in.mat(M.pillowTerra).addCushion({bx + 0.64f, yF + 0.66f, bz - 0.28f}, {0.14f, 0.15f, 0.22f});
            in.mat(M.pillowSeafoam).addCushion({bx + 0.64f, yF + 0.66f, bz + 0.28f}, {0.14f, 0.15f, 0.22f});
            // Twin slatted oak nightstands + warm ceramic bedside lamps (clear of East drywall!)
            for (f32 nz : {bz - 1.38f, bz + 1.38f}) {
                in.mat(M.oakFurniture).addChamferedBox({99.43f, yF + 0.12f, nz - 0.28f}, {99.97f, yF + 0.56f, nz + 0.28f}, 0.012f, 0.9f);
                in.mat(M.terracottaPot).addCylinder({99.69f, yF + 0.56f, nz}, {99.69f, yF + 0.76f, nz}, 0.075f, 0.052f, 14);
                in.mat(M.lampShadeWarm).addCylinder({99.69f, yF + 0.74f, nz}, {99.69f, yF + 0.98f, nz}, 0.145f, 0.11f, 16);
            }
            // Sunlit coastal study desk & chair under front window SJ6 (X=94.15, Z=13.55)
            in.mat(M.oakFurniture).addChamferedBox({93.25f, yF + 0.72f, 13.38f}, {94.95f, yF + 0.765f, 14.05f}, 0.012f, 0.8f);
            for (f32 dx : {93.36f, 94.84f}) for (f32 dz : {13.48f, 13.95f}) {
                in.mat(M.oakFurniture).addCylinder({dx, yF, dz}, {dx, yF + 0.73f, dz}, 0.018f, 0.025f, 10);
            }
            // Open laptop on desk
            in.mat(M.stainlessSteel).addChamferedBox({93.92f, yF + 0.765f, 13.62f}, {94.28f, yF + 0.780f, 13.86f}, 0.003f, 1.5f);
            in.mat(M.darkScreen).addChamferedBox({93.92f, yF + 0.78f, 13.85f}, {94.28f, yF + 1.00f, 13.88f}, 0.003f, 1.5f);
            // Built-in coastal wardrobe closet along back wall (X[94.4..98.6], Z[1.24..1.92])
            // Sweep one carcass section from the back around the two
            // bypass tracks and down the inside faces to the back lining.
            using Loop=std::array<glm::vec3,4>;
            auto ring=[](glm::vec3 c,float w,float h){
                return Loop{c+glm::vec3(-w,-h,0),c+glm::vec3(w,-h,0),
                    c+glm::vec3(w,h,0),c+glm::vec3(-w,h,0)};
            };
            auto route=[](ArchBucket& b,Loop a,const Loop& next){
                for(int k=0;k<4;++k){
                    int n=(k+1)%4;
                    b.addQuad(a[k],a[n],next[n],next[k],1.f);
                }
                return next;
            };
            auto face=[](ArchBucket& b,const Loop& l,bool back){
                if(back) b.addQuad(l[3],l[2],l[1],l[0]);
                else b.addQuad(l[0],l[1],l[2],l[3]);
            };
            ArchBatch casework;
            auto& oak=casework.mat(M.oakFurniture);
            auto rim=[&](float inset,float z){
                return ring({96.5f,yF+1.19f,z},2.10f-inset,1.19f-inset);
            };
            auto back=rim(0,1.24f);
            face(oak,back,true);
            for(auto v:std::array<glm::vec2,14>{{
                {0,1.924f},{.005f,1.929f},{.041f,1.929f},{.046f,1.924f},
                {.046f,1.908f},{.033f,1.908f},{.033f,1.866f},{.046f,1.866f},
                {.046f,1.853f},{.033f,1.853f},{.033f,1.811f},{.046f,1.811f},
                {.046f,1.274f},{.056f,1.264f}}})
                back=route(oak,back,rim(v.x,v.y));
            face(oak,back,false);
            casework.flushStatic(scene,"IV2_WardrobeCase");
            for(int k=0;k<4;++k){
                ArchBatch leaf;
                auto& paint=leaf.mat(M.shakerCabinet);
                auto loop=ring({0,0,-.016f},.511f,1.151f);
                face(paint,loop,true);
                for(auto v:std::array<glm::vec2,6>{{
                    {0,.012f},{.004f,.016f},{.062f,.016f},{.068f,.010f},{.070f,.003f},{.076f,-.002f}}})
                    loop=route(paint,loop,ring({0,0,v.y},.511f-v.x,1.151f-v.x));
                face(paint,loop,false);
                float hand=k%2?1.f:-1.f;
                auto& brass=leaf.mat(M.brassHardware);
                auto cup=ring({hand*.478f,-.08f,.016f},.016f,.09f);
                cup=route(brass,cup,ring({hand*.478f,-.08f,.019f},.014f,.088f));
                route(brass,cup,ring({hand*.478f,-.08f,.0162f},.01f,.084f));
                Scene::InteractiveDoor d{};
                d.kind=Scene::DoorKind::Sliding;
                d.label="Wardrobe "+std::to_string(k+1);
                d.pivotWorld={94.96f+1.027f*k,yF+1.19f,k%2?1.887f:1.832f};
                d.slideDeltaWorld={-hand*1.027f,0,0};
                d.colliderHalfExtents={.511f,1.151f,.019f};
                d.interactAnchorLocal={hand*.478f,-.08f,.019f};
                d.interactAnchorWorld=d.pivotWorld+d.interactAnchorLocal;
                d.pushable=false;
                leaf.flushToPropGroup(scene,"IV2_Wardrobe_"+std::to_string(k),d.prop);
                scene.addInteractiveDoor(std::move(d));
            }
        }
        // Smooth transition threshold out onto Veranda 1 (Y=2.89 -> 2.95)
        in.mat(M.oakFloor).addChamferedBox({96.36f, 2.88f, 14.18f}, {98.48f, 2.95f, 14.46f}, 0.012f, 1.0f);
    }

    // =========================================================================
    // C. 6570 WEST WING — 1ST FLOOR COASTAL GALLEY KITCHEN & DINING + STAIRS
    //    (strictly inset inside X[78.68..86.98], Z[1.80..11.02], floor Y=-0.25, ceil Y=2.80)
    // =========================================================================
    {
        const f32 x0 = 78.68f, x1 = 86.98f, z0 = 1.80f, z1 = 11.02f;
        const f32 yF = -0.25f, yC = 2.80f, y2F = 2.88f;

        // Large-format honed limestone/porcelain floor tile across West 1F kitchen & dining!
        in.mat(M.kitchenTile).addChamferedBox({x0 - 0.08f, yF - 0.14f, z0 - 0.04f}, {x1 + 0.08f, yF, z1 + 0.16f}, 0.006f, 0.55f, 0.86f, 1.0f);
        // Watertight walls strictly inset inside exterior peach stucco (leaves kitchen over-sink blind window open!)
        in.mat(M.drywall).addChamferedBox({x0, yF, z0 - 0.12f}, {x1, yC, z0}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, yF, z0}, {x0, yC, 5.70f}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, yF, 8.35f}, {x0, yC, z1}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, yF, 5.70f}, {x0, 0.85f, 8.35f}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.08f, 2.08f, 5.70f}, {x0, yC, 8.35f}, 0.006f, 0.40f, 0.88f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x1, yF, z0}, {x1 + 0.08f, yC, 8.60f}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x1, yF, 9.56f}, {x1 + 0.08f, yC, z1}, 0.006f, 0.40f, 0.84f, 0.98f);
        in.mat(M.drywall).addChamferedBox({x1, 1.96f, 8.60f}, {x1 + 0.08f, yC, 9.56f}, 0.006f, 0.40f, 0.88f, 0.98f);
        // Door casing around West side entry door
        in.mat(M.whiteTrim).addChamferedBox({x1 - 0.04f, yF, 8.54f}, {x1 + 0.22f, 2.00f, 8.62f}, 0.008f, 1.0f);
        in.mat(M.whiteTrim).addChamferedBox({x1 - 0.04f, yF, 9.54f}, {x1 + 0.22f, 2.00f, 9.62f}, 0.008f, 1.0f);
        in.mat(M.whiteTrim).addChamferedBox({x1 - 0.04f, 1.94f, 8.54f}, {x1 + 0.22f, 2.04f, 9.62f}, 0.008f, 1.0f);
        // Front wall segments around Slider SJ0 (X[79.58..81.52]) & Window SJ1 (X[83.34..85.18], Y[0.84..2.12])
        in.mat(M.drywall).addChamferedBox({x0, yF, z1 - 0.10f}, {79.58f, yC, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({79.58f, 2.18f, z1 - 0.10f}, {81.52f, yC, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({81.52f, yF, z1 - 0.10f}, {83.34f, yC, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({83.34f, yF, z1 - 0.10f}, {85.18f, 0.82f, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({83.34f, 2.14f, z1 - 0.10f}, {85.18f, yC, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({85.18f, yF, z1 - 0.10f}, {x1, yC, z1}, 0.005f, 0.40f);
        in.mat(M.whiteTrim).addChamferedBox({83.28f, 0.78f, z1 - 0.16f}, {85.24f, 0.84f, z1 + 0.03f}, 0.008f, 1.0f);

        // 1F Ceiling / 2F Floor Slab with Stairwell Cutout along East wall X[85.25..87.10], Z[3.00..7.85]
        in.mat(M.ceilingPlaster).addChamferedBox({x0, yC, z0}, {85.25f, yC + 0.04f, z1}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({85.25f, yC, z0}, {x1, yC + 0.04f, 3.00f}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({85.25f, yC, 7.85f}, {x1, yC + 0.04f, z1}, 0.004f, 0.4f);
        in.mat(M.oakFloor).addChamferedBox({x0, yC + 0.04f, z0}, {85.25f, y2F, z1 + 0.12f}, 0.005f, 0.24f);
        in.mat(M.oakFloor).addChamferedBox({85.25f, yC + 0.04f, z0}, {x1, y2F, 3.00f}, 0.005f, 0.24f);
        in.mat(M.oakFloor).addChamferedBox({85.25f, yC + 0.04f, 7.85f}, {x1, y2F, z1 + 0.12f}, 0.005f, 0.24f);
        // White painted fascia sealing West stairwell slab cutout edges cleanly
        in.mat(M.whiteTrim).addChamferedBox({85.24f, yC, 3.00f}, {85.28f, y2F, 7.85f}, 0.003f, 0.8f);
        in.mat(M.whiteTrim).addChamferedBox({85.24f, yC, 7.82f}, {x1, y2F, 7.86f}, 0.003f, 0.8f);
        in.mat(M.whiteTrim).addChamferedBox({85.24f, yC, 2.99f}, {x1, y2F, 3.03f}, 0.003f, 0.8f);

        // Walkable Interior Oak Staircase climbing up to West 2F Loft!
        buildInteriorStaircase(in, M, 85.28f, 87.00f, 7.65f, 3.00f, yF, y2F, true, false);

        // Shaker Kitchen Island with Honed Calacatta Quartz Waterfall Top, Real Recessed Sink Bowl, Brass Pulls & Pendants!
        {
            const f32 ix0 = 81.95f, ix1 = 83.05f, iz0 = 5.45f, iz1 = 8.45f;
            // Recessed toe-kick + shaker cabinet body
            in.mat(M.darkBronze).addChamferedBox({ix0 + 0.08f, yF, iz0 + 0.08f}, {ix1 - 0.16f, yF + 0.10f, iz1 - 0.08f}, 0.005f, 1.0f);
            // One continuous section from the toe kick through the countertop
            // and rolled sink lip to the drain. No cabinet lid crosses the bowl.
            constexpr int perCorner=6, count=4*perCorner;
            using Loop=std::array<glm::vec3,count>;
            auto perimeter=[&](float x0,float x1,float z0,float z1,float y,float radius){
                Loop points{};
                for(int i=0;i<count;++i){
                    const int corner=i/perCorner;
                    const float t=float(i%perCorner)/(perCorner-1);
                    const float angle=(1-corner-t)*kPi*.5f;
                    const float x=(corner==0 || corner==1)?x1-radius:x0+radius;
                    const float z=(corner==0 || corner==3)?z1-radius:z0+radius;
                    points[i]={x+radius*std::cos(angle),yF+y,z+radius*std::sin(angle)};
                }
                return points;
            };
            auto rim=perimeter(ix0+.04f,ix1-.18f,iz0+.04f,iz1-.04f,.1f,.012f);
            auto extend=[&](u32 material,const Loop& next){
                auto& surface=in.mat(material);
                for(int i=0;i<count;++i){
                    int j=(i+1)%count;
                    surface.addQuad(rim[i],rim[j],next[j],next[i],.85f);
                }
                rim=next;
            };
            extend(M.shakerCabinet,perimeter(ix0+.04f,ix1-.18f,iz0+.04f,iz1-.04f,.87f,.012f));
            extend(M.quartzCounter,perimeter(ix0,ix1+.18f,iz0,iz1,.87f,.018f));
            extend(M.quartzCounter,perimeter(ix0,ix1+.18f,iz0,iz1,.919f,.018f));
            extend(M.quartzCounter,perimeter(ix0+.006f,ix1+.174f,iz0+.006f,iz1-.006f,.925f,.012f));
            const float sx0=ix0+.21f,sx1=ix0+.75f,sz0=6.65f,sz1=7.35f;
            auto bowl=[&](float inset,float y,float radius){
                return perimeter(sx0+inset,sx1-inset,sz0+inset,sz1-inset,y,radius);
            };
            extend(M.quartzCounter,bowl(-.004f,.925f,.052f));
            extend(M.quartzCounter,bowl(0,.921f,.048f));
            extend(M.quartzCounter,bowl(0,.886f,.048f));
            extend(M.stainlessSteel,bowl(.006f,.882f,.042f));
            extend(M.stainlessSteel,bowl(.015f,.735f,.041f));
            extend(M.stainlessSteel,bowl(.023f,.724f,.033f));
            extend(M.stainlessSteel,bowl(.038f,.718f,.018f));
            const glm::vec3 center((sx0+sx1)*.5f,yF+.708f,(sz0+sz1)*.5f);
            Loop drain{};
            for(int i=0;i<count;++i){
                const auto d=rim[i]-center;
                drain[i]=center+glm::normalize(glm::vec3(d.x,0,d.z))*.042f;
            }
            extend(M.stainlessSteel,drain);
            for(int i=0;i<count;++i)
                in.mat(M.darkBronze).addTri(center-glm::vec3(0,.006f,0),rim[i],rim[(i+1)%count],{.5f,.5f},{0,0},{1,0},.6f,.8f,.8f);
            in.mat(M.stainlessSteel).addCylinder({ix0 + 0.14f, yF + 0.92f, 7.00f}, {ix0 + 0.14f, yF + 0.955f, 7.00f}, 0.028f, 0.022f, 14);
            in.mat(M.stainlessSteel).addCylinder({ix0 + 0.14f, yF + 0.95f, 7.00f}, {ix0 + 0.14f, yF + 1.18f, 7.00f}, 0.014f, 0.013f, 12);
            for (int fi = 0; fi < 7; ++fi) {
                const f32 a0 = kPi * (static_cast<f32>(fi) / 7.0f);
                const f32 a1 = kPi * (static_cast<f32>(fi + 1) / 7.0f);
                const glm::vec3 g0(ix0 + 0.24f - 0.10f * std::cos(a0), yF + 1.18f + 0.10f * std::sin(a0), 7.00f);
                const glm::vec3 g1(ix0 + 0.24f - 0.10f * std::cos(a1), yF + 1.18f + 0.10f * std::sin(a1), 7.00f);
                in.mat(M.stainlessSteel).addCylinder(g0, g1, 0.012f, 0.012f, 10);
            }
            in.mat(M.stainlessSteel).addCylinder({ix0 + 0.34f, yF + 1.14f, 7.00f}, {ix0 + 0.34f, yF + 1.185f, 7.00f}, 0.016f, 0.013f, 12);
            in.mat(M.stainlessSteel).addCylinder({ix0 + 0.14f, yF + 0.98f, 7.02f}, {ix0 + 0.14f, yF + 1.03f, 7.11f}, 0.008f, 0.006f, 8);
            // Continuity of volume flux through the falling tap stream.
            ArchBatch water;
            auto jet=[&](int i,int j){
                float t=i/18.f, a=j*(2*kPi/14.f);
                float radius=.007f*std::pow(1+2*9.81f*.422f*t/1.44f,-.25f);
                return glm::vec3(ix0+.34f+radius*std::cos(a),yF+1.14f-.422f*t,7+radius*std::sin(a));
            };
            for(int i=0;i<18;++i) for(int j=0;j<14;++j)
                water.mat(M.clearGlass).addQuad(jet(i,j),jet(i,j+1),jet(i+1,j+1),jet(i+1,j));
            Scene::DynamicPropGroup stream{};
            water.flushToPropGroup(scene,"IV2_Switch_Tap",stream);
            for(auto& entry:stream.entries){
                scene.registry().get<MeshRenderer>(entry.entity).visible=false;
                scene.registry().emplace<VisualEffect>(entry.entity,VisualEffect{});
            }
            // 3 Mid-Century Oak Barstools tucked along East island overhang
            for (f32 sz : {5.95f, 6.95f, 7.95f}) {
                const f32 sx = ix1 + 0.24f;
                in.mat(M.oakFurniture).addCylinder({sx, yF + 0.62f, sz}, {sx, yF + 0.665f, sz}, 0.175f, 0.175f, 16);
                for (int li = 0; li < 4; ++li) {
                    const f32 a = kPi * 0.25f + li * 0.5f * kPi;
                    in.mat(M.oakFurniture).addCylinder({sx + std::cos(a) * 0.17f, yF, sz + std::sin(a) * 0.17f},
                                                       {sx + std::cos(a) * 0.11f, yF + 0.63f, sz + std::sin(a) * 0.11f}, 0.014f, 0.018f, 8);
                }
            }
            // 2 Suspended brushed-brass + warm milk-glass globe pendants above island!
            for (f32 pz : {6.15f, 7.75f}) {
                in.mat(M.brassHardware).addCylinder({82.55f, yF + 2.02f, pz}, {82.55f, yC, pz}, 0.008f, 0.008f, 8);
                in.mat(M.lampShadeWarm).addCylinder({82.55f, yF + 1.80f, pz}, {82.55f, yF + 2.04f, pz}, 0.115f, 0.085f, 16);
            }
        }

        // Coastal Oak Dining Table + 4 Sculpted Chairs in front sunny nook (X=83.6, Z=9.65)
        {
            const f32 tx = 83.65f, tz = 9.65f;
            in.mat(M.oakFurniture).addChamferedBox({tx - 0.85f, yF + 0.72f, tz - 0.48f}, {tx + 0.85f, yF + 0.765f, tz + 0.48f}, 0.014f, 0.75f);
            for (f32 dx : {-0.72f, 0.72f}) for (f32 dz : {-0.38f, 0.38f}) {
                in.mat(M.oakFurniture).addCylinder({tx + dx, yF, tz + dz}, {tx + dx, yF + 0.73f, tz + dz}, 0.020f, 0.028f, 10);
            }
            for (f32 cx : {tx - 0.42f, tx + 0.42f}) {
                for (f32 czOff : {-0.62f, 0.62f}) {
                    const f32 cz = tz + czOff;
                    ArchBatch chair;
                    chair.mat(M.oakFurniture).addChamferedBox({cx - 0.21f, yF + 0.44f, cz - 0.20f}, {cx + 0.21f, yF + 0.48f, cz + 0.20f}, 0.012f, 1.0f);
                    const f32 backZ = (czOff < 0.0f) ? (cz - 0.18f) : (cz + 0.18f);
                    chair.mat(M.oakFurniture).addChamferedBox({cx - 0.20f, yF + 0.48f, backZ - 0.022f}, {cx + 0.20f, yF + 0.84f, backZ + 0.022f}, 0.010f, 1.0f);
                    for (f32 lx : {-0.17f, 0.17f}) for (f32 lz : {-0.16f, 0.16f}) {
                        chair.mat(M.oakFurniture).addCylinder({cx + lx, yF, cz + lz}, {cx + lx, yF + 0.45f, cz + lz}, 0.014f, 0.017f, 8);
                    }
                    chair.flushStatic(scene,"IV2_Move_Chair");
                }
            }
        }

        // =====================================================================
        // D. 6570 WEST WING — 2ND FLOOR STUDIO LOFT -> VERANDA 0 BALCONY
        // =====================================================================
        const f32 y2C = 5.56f;
        in.mat(M.drywall).addChamferedBox({x0, y2F, z0 - 0.16f}, {x1, y2C, z0}, 0.006f, 0.40f);
        in.mat(M.drywall).addChamferedBox({x0 - 0.12f, y2F, z0}, {x0, y2C, z1}, 0.006f, 0.40f);
        in.mat(M.drywall).addChamferedBox({x1, y2F, z0}, {x1 + 0.12f, y2C, z1}, 0.006f, 0.40f);
        in.mat(M.drywall).addChamferedBox({x0, y2F, z1 - 0.10f}, {79.58f, y2C, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({79.58f, 5.32f, z1 - 0.10f}, {81.52f, y2C, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({81.52f, y2F, z1 - 0.10f}, {83.34f, y2C, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({83.34f, y2F, z1 - 0.10f}, {85.18f, 3.96f, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({83.34f, 5.28f, z1 - 0.10f}, {85.18f, y2C, z1}, 0.005f, 0.40f);
        in.mat(M.drywall).addChamferedBox({85.18f, y2F, z1 - 0.10f}, {x1, y2C, z1}, 0.005f, 0.40f);
        // 2F Ceiling with skylight shaft cutout (X[84.18..86.12], Z[5.18..6.82])
        in.mat(M.ceilingPlaster).addChamferedBox({x0, y2C, z0}, {84.18f, y2C + 0.06f, z1}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({84.18f, y2C, z0}, {x1, y2C + 0.06f, 5.18f}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({84.18f, y2C, 6.82f}, {x1, y2C + 0.06f, z1}, 0.004f, 0.4f);
        in.mat(M.ceilingPlaster).addChamferedBox({86.12f, y2C, 5.18f}, {x1, y2C + 0.06f, 6.82f}, 0.004f, 0.4f);
        // Protective stairwell guardrail along X=85.25 + end rail balusters at Z=7.87
        in.mat(M.oakFurniture).addChamferedBox({85.20f, y2F + 0.96f, 3.00f}, {85.30f, y2F + 1.02f, 7.90f}, 0.008f, 1.0f);
        in.mat(M.oakFurniture).addChamferedBox({85.20f, y2F + 0.96f, 7.82f}, {x1, y2F + 1.02f, 7.92f}, 0.008f, 1.0f);
        for (f32 bz = 3.20f; bz <= 7.75f; bz += 0.24f) {
            in.mat(M.darkBronze).addCylinder({85.25f, y2F, bz}, {85.25f, y2F + 0.96f, bz}, 0.010f, 0.010f, 8);
        }
        for (f32 bx = 85.45f; bx <= x1 - 0.14f; bx += 0.24f) {
            in.mat(M.darkBronze).addCylinder({bx, y2F, 7.87f}, {bx, y2F + 0.96f, 7.87f}, 0.010f, 0.010f, 8);
        }
        // Studio loft daybed + rug + bookshelf + surfboard display
        in.mat(M.juteRug).addChamferedBox({79.2f, y2F, 5.4f}, {83.8f, y2F + 0.018f, 9.6f}, 0.006f, 0.85f);
        in.mat(M.oakFurniture).addChamferedBox({78.72f, y2F + 0.14f, 6.20f}, {79.78f, y2F + 0.26f, 8.45f}, 0.014f, 0.8f);
        in.mat(M.sofaLinen).addCushion({79.25f, y2F + 0.40f, 7.32f}, {0.48f, 0.15f, 1.08f});
        in.mat(M.pillowTerra).addCushion({78.92f, y2F + 0.62f, 6.65f}, {0.15f, 0.18f, 0.22f});
        in.mat(M.pillowSeafoam).addCushion({78.92f, y2F + 0.62f, 7.95f}, {0.15f, 0.18f, 0.22f});
        in.mat(M.oakFurniture).addChamferedBox({80.2f, y2F, 1.88f}, {83.4f, y2F + 1.95f, 2.34f}, 0.012f, 0.8f);
        // Smooth transition threshold out onto Veranda 0 (Y=2.82 -> 2.88)
        in.mat(M.oakFloor).addChamferedBox({79.55f, 2.82f, 11.02f}, {81.55f, 2.88f, 11.30f}, 0.012f, 1.0f);
    }

    in.flushStatic(scene, "IV2_6570Interior");

    // Place the 6 interior 6570 practical lights in roomLights (nearest-6 culled within 14m) instead of global dynamicLights!
    // Keeps global dynamic light count <= 6 outdoors -> deterministic zero-noise ReSTIR DI for streetlamps & headlights!
    auto addRoomPt = [&](glm::vec3 p, glm::vec3 c, float cd, float rad, float range) {
        DynamicLightGPU dl{};
        dl.posRadius = {p.x, p.y, p.z, rad};
        dl.colorIntensity = {c.r, c.g, c.b, cd};
        dl.dirSpot = {0.f, -1.f, 0.f, -2.f};
        dl.spotParams = {-2.f, range, 0.f, 0.f};
        scene.roomLights.push_back(dl);
    };
    addRoomPt({95.90f, 2.42f, 10.60f}, {1.00f, 0.90f, 0.74f}, 48000.0f, 0.22f, 7.2f);
    addRoomPt({94.80f, 2.40f,  4.80f}, {1.00f, 0.88f, 0.70f}, 36000.0f, 0.20f, 6.4f);
    addRoomPt({99.35f, 1.18f, 11.40f}, {1.00f, 0.80f, 0.50f}, 18000.0f, 0.14f, 4.8f);
    addRoomPt({82.65f, 2.20f,  7.40f}, {1.00f, 0.91f, 0.76f}, 44000.0f, 0.22f, 6.8f);
    addRoomPt({96.60f, 5.18f, 10.40f}, {1.00f, 0.90f, 0.72f}, 46000.0f, 0.22f, 7.2f);
    addRoomPt({81.80f, 5.10f,  7.50f}, {1.00f, 0.90f, 0.74f}, 38000.0f, 0.20f, 6.4f);
    AETHER_INFO("IslaVistaUpgrade", "Pass D: Built 2-story walk-in furnished 6570 interiors + 6 culled roomLights (zero outdoor RIS spill)");
}

// =============================================================================
// 10. PASS E: Upgrade Existing Recycled Low-Res Exterior Materials with 2K PBR Maps
//     + Bake Fast Geometric Contact & Crevice AO into VertexGPU::color (0.00 ms GPU cost!)
// =============================================================================

void upgradeAllPalmTrees(Scene& scene) {
    // Give EVERY palm tree on the entire Del Playa block the exact high-res hero Palm 70 Cortex / Sheath / Filament / Leaf materials
    // (fixes the 45+ street/yard palms that previously fell back to generic eucalyptus bark & cuticle leaf materials!)
    const u32 invalidMat = UINT32_MAX;
    const u32 cortexMat  = findSceneMat(scene, "Palm 70 Cortex",   invalidMat);
    const u32 sheathMat  = findSceneMat(scene, "Palm 70 Sheath",   invalidMat);
    const u32 filamMat   = findSceneMat(scene, "Palm 70 Filament", invalidMat);
    const u32 canopySrc  = findSceneMat(scene, "6570 canopy",      invalidMat);
    const u32 springSrc  = findSceneMat(scene, "6570 spring",      invalidMat);
    const u32 backlitSrc = findSceneMat(scene, "6570 backlit",     invalidMat);
    if (cortexMat == invalidMat || canopySrc == invalidMat) return;

    // Clone frond materials under distinct names so bindBreeze (which matches "6570 canopy" on "... crown") stays strictly unaffected!
    auto clonePalmLeaf = [&](u32 srcIdx, const char* newName, glm::vec3 tintScale) -> u32 {
        if (srcIdx == invalidMat) return canopySrc;
        MaterialEntry copy = scene.materials()[srcIdx];
        copy.name = newName;
        copy.gpu.baseColor.r *= tintScale.r;
        copy.gpu.baseColor.g *= tintScale.g;
        copy.gpu.baseColor.b *= tintScale.b;
        return scene.addMaterial(std::move(copy));
    };
    const u32 palmCanopyAll  = clonePalmLeaf(canopySrc,  "IV2_PalmCanopyAll",  {1.05f, 1.08f, 1.00f});
    const u32 palmSpringAll  = clonePalmLeaf(springSrc != invalidMat ? springSrc : canopySrc,  "IV2_PalmSpringAll",  {1.00f, 1.05f, 0.96f});
    const u32 palmBacklitAll = clonePalmLeaf(backlitSrc != invalidMat ? backlitSrc : canopySrc, "IV2_PalmBacklitAll", {0.96f, 1.04f, 0.94f});
    const u32 palmSheathUse  = (sheathMat != invalidMat) ? sheathMat : cortexMat;
    const u32 palmFilamUse   = (filamMat  != invalidMat) ? filamMat  : palmSheathUse;

    auto& reg = scene.registry();
    const auto& meshes = scene.meshes();
    const auto& mats = scene.materials();
    std::size_t upgradedPrims = 0;

    for (Entity e : reg.view<MeshRenderer>()) {
        auto& mr = reg.get<MeshRenderer>(e);
        if (!mr.visible || mr.meshId >= meshes.size() || mr.materialId >= mats.size()) continue;
        const std::string_view mName(meshes[mr.meshId].name);
        const std::string_view matName(mats[mr.materialId].name);
        const bool isStreetPalm =
            (mName.find("20 ") == 0u &&
             (mName.find("palm") != std::string_view::npos || mName.find("Palm") != std::string_view::npos ||
              mName.find("queen") != std::string_view::npos || mName.find("Washingtonia") != std::string_view::npos ||
              mName.find("date") != std::string_view::npos || mName.find("Date") != std::string_view::npos ||
              mName.find("fan") != std::string_view::npos || mName.find("Shore canopy") != std::string_view::npos))
            || (mName.find("T | Palm collars") != std::string_view::npos);
        if (!isStreetPalm) continue;

        if (matName == "Palm fibre" || matName == "Scar") {
            mr.materialId = cortexMat;
            ++upgradedPrims;
        } else if (matName == "Husk" || matName == "Petiole") {
            mr.materialId = palmSheathUse;
            ++upgradedPrims;
        } else if (matName == "Spent") {
            mr.materialId = palmFilamUse;
            ++upgradedPrims;
        } else if (matName == "Summer" || matName == "Frond") {
            mr.materialId = palmCanopyAll;
            ++upgradedPrims;
        } else if (matName == "New leaf") {
            mr.materialId = palmSpringAll;
            ++upgradedPrims;
        } else if (matName == "Lanceolate") {
            mr.materialId = palmBacklitAll;
            ++upgradedPrims;
        }
    }
    AETHER_INFO("IslaVistaUpgrade", "Pass E0: Upgraded ALL street & yard palm trees (%zu palm primitives -> hero Palm 70 Cortex/Sheath/Leaf materials)", upgradedPrims);
}

void upgradeExistingMaterialsAndBakeAO(Scene& scene, const PbrLibrary& lib) {
    upgradeAllPalmTrees(scene);

    // 1. Bind crisp 2K normal & roughness micro-detail onto low-res 512x512 recycled exterior material families
    //    (strictly matched by material class: NEVER put cedar shingle normals onto flat mineral/gravel Roof * materials!)
    auto& mats = scene.materials();
    const auto& texs = scene.textures();
    std::size_t upgradedMats = 0;
    for (auto& entry : mats) {
        const std::string_view name(entry.name);
        const bool isLowResNormal = (entry.gpu.normalTex < 0) ||
            (static_cast<std::size_t>(entry.gpu.normalTex) < texs.size() && texs[entry.gpu.normalTex].width <= 512u);
        // Interior finishes use the same calibrated material families as 6570.
        // Keep existing albedo, including dyed cloth and painted joinery.
        auto finish=[&](const PbrTexTriplet& maps,u32 tag,float strength,float rough){
            if(maps.normal>=0 && (isLowResNormal || name=="Milled" || name=="Sea glass")){
                entry.gpu.normalTex=maps.normal;entry.gpu.mrTex=maps.mr;
            }
            entry.gpu.metallic=0;
            entry.gpu.gltfAuthored=(entry.gpu.gltfAuthored&0xffff00ffu)|(tag<<8u);
            entry.gpu.normalStrength=strength;
            entry.gpu.roughness=rough;
            ++upgradedMats;
        };
        if(name=="Bay linen" || name=="Clay linen" || name=="Boucle" || name=="Flax" ||
           name=="Oatmeal" || name=="Linen" || name=="Cotton" || name=="IV70 linen"){
            finish(lib.linen,20u,1.1f,.84f);continue;
        }
        if(name=="Interior" || name=="Interior.001" || name=="Rear white" || name=="Gesso"){
            finish(lib.stucco,18u,.52f,.79f);continue;
        }
        if(name=="Sea glass" || name=="Milled" || name=="Redwood door" || name=="Blue door" || name=="Clay door"){
            finish(lib.shaker,18u,.72f,.51f);continue;
        }
        if(name=="Soapstone" || name=="Crema" || name=="Porcelain" || name=="Ceramic"){
            finish(name=="Soapstone"?lib.quartz:lib.tile,19u,.71f,.47f);continue;
        }
        if(name=="Oak" || name=="Ash heart" || name=="Ash deck" || name=="Beam" || name=="Walnut" ||
           name=="Heartwood" || name=="Eaves" || name=="Porch" || name=="Cedar" || name=="Cedar.001" ||
           name=="Alder" || name=="Drift" || name=="Sawn hickory" || name=="6570 runner" || name=="Chalk oak"){
            const bool flooring=name=="Ash deck" || name=="6570 runner";
            finish(lib.oak,flooring?17u:0u,1.08f,flooring?.58f:.49f);continue;
        }
        // Upgrade ONLY low-res (<=512px) recycled exterior textures; NEVER overwrite authored 6570 asphalt, broom concrete, stucco, or fences!
        if ((name == "Edge" || name == "Umber" || name == "Iron") && lib.castIron.albedo >= 0) {
            entry.gpu.albedoTex = lib.castIron.albedo;
            entry.gpu.normalTex = lib.castIron.normal;
            entry.gpu.mrTex     = lib.castIron.mr;
            entry.gpu.baseColor = glm::vec4(0.32f, 0.31f, 0.30f, 0.0f);
            entry.gpu.metallic  = 0.76f;
            entry.gpu.roughness = 0.52f;
            entry.gpu.normalStrength = 1.45f;
            entry.gpu.gltfAuthored = (entry.gpu.gltfAuthored & 0xFFFF00FFu) | (15u << 8u);
            ++upgradedMats;
            continue;
        }
        if (!isLowResNormal) continue;
        if ((name.substr(0, 9) == "Render / " || name == "White render" || name == "Rear white" ||
             name == "Lime" || name == "Pumice" || name == "Bungalow") && lib.stucco.normal >= 0) {
            entry.gpu.normalTex = lib.stucco.normal;
            entry.gpu.mrTex = lib.stucco.mr;
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.45f);
            ++upgradedMats;
        } else if ((name == "Shingle" || name == "Shake") && lib.cedar.normal >= 0) {
            entry.gpu.normalTex = lib.cedar.normal;
            entry.gpu.mrTex = lib.cedar.mr;
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.65f);
            ++upgradedMats;
        } else if (name.substr(0, 5) == "Roof " && lib.roofGravel.normal >= 0) {
            // Flat/membrane coastal roofs get seamless mineral-gravel normal/roughness & Tag 21 (NOT cedar shingles!)
            entry.gpu.normalTex = lib.roofGravel.normal;
            entry.gpu.mrTex = lib.roofGravel.mr;
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.35f);
            entry.gpu.gltfAuthored = (entry.gpu.gltfAuthored & 0xFFFF00FFu) | (21u << 8u);
            ++upgradedMats;
        } else if ((name == "Tile IV" || name == "Travertine") && lib.tile.normal >= 0) {
            entry.gpu.normalTex = lib.tile.normal;
            entry.gpu.mrTex = lib.tile.mr;
            entry.gpu.normalStrength = std::max(entry.gpu.normalStrength, 1.35f);
            ++upgradedMats;
        }
    }

    // Seat floating street manhole covers (Node 188 / Edge & Aluminium grates sitting 1.8-4.0 cm above running asphalt) flush onto the road!
    {
        auto& regM = scene.registry();
        auto& meshesM = scene.meshes();
        std::size_t seatedVerts = 0;
        for (Entity e : regM.view<MeshRenderer>()) {
            const auto& mr = regM.get<MeshRenderer>(e);
            if (!mr.visible || mr.meshId >= meshesM.size() || mr.materialId >= mats.size()) continue;
            const std::string_view mnm(mats[mr.materialId].name);
            const std::string_view meshNm(meshesM[mr.meshId].name);
            if ((mnm == "Edge" || mnm == "Aluminium") && meshNm.find("52") != std::string_view::npos &&
                meshNm.find("Yard") != std::string_view::npos) {
                auto& mesh = meshesM[mr.meshId];
                for (auto& v : mesh.vertices) {
                    if (v.position.y > -0.52f && v.position.y < -0.43f) {
                        v.position.y -= 0.026f;
                        ++seatedVerts;
                    }
                }
                if (seatedVerts > 0) computeBounds(mesh);
            }
        }
        if (seatedVerts > 0) AETHER_INFO("IslaVistaUpgrade", "Seated floating street manhole vertices flush (%zu verts lowered -2.6cm)", seatedVerts);
    }

    // 2. Fast deterministic architectural contact & soffit AO baked directly into VertexGPU::color (0.00 ms RT cost!)
    //    Grounds every wall-to-sidewalk seam, under-balcony soffit, eave return & porch column across Del Playa!
    auto& reg = scene.registry();
    auto& meshes = scene.meshes();
    std::vector<u8> meshBaked(meshes.size(), 0u);
    std::size_t bakedVerts = 0;

    for (Entity e : reg.view<MeshRenderer>()) {
        const auto& mr = reg.get<MeshRenderer>(e);
        if (!mr.visible || mr.meshId >= meshes.size() || meshBaked[mr.meshId]) continue;
        MeshData& mesh = meshes[mr.meshId];
        if (mesh.vertices.empty() || mesh.dynamic) continue;
        // Skip huge road/foliage/palm meshes (only bake onto architectural buildings, walls, porches, joinery, curbs!)
        if (mesh.vertices.size() > 320000u) continue;
        const std::string_view nm(mesh.name);
        if (nm.find("IV2_") == 0u) continue; // Our newly built meshes already have authored vertex AO!
        const bool isArch = nm.starts_with("DP ") || nm.find("measured footprint") != std::string_view::npos || (nm.find("custom masonry") != std::string_view::npos && nm.find("custom masonry.002") == std::string_view::npos)
                         || nm.find("Float coat") != std::string_view::npos
                         || nm.find("Veranda") != std::string_view::npos
                         || nm.find("Joinery") != std::string_view::npos
                         || nm.find("Inferred") != std::string_view::npos
                         || nm.find("Porch") != std::string_view::npos
                         || nm.find("Garden lattice") != std::string_view::npos;
        if (!isArch) continue;

        const glm::mat4 world = reg.has<Transform>(e) ? reg.get<Transform>(e).matrix() : glm::mat4(1.0f);
        const glm::mat3 normM = glm::transpose(glm::inverse(glm::mat3(world)));
        for (auto& v : mesh.vertices) {
            const glm::vec3 wp = glm::vec3(world * glm::vec4(v.position, 1.0f));
            const glm::vec3 wn = glm::normalize(normM * v.normal);
            f32 ao = 1.0f;
            // Ground-contact architectural AO along base of walls/columns (-0.34m -> +0.28m)
            if (std::abs(wn.y) < 0.55f && wp.y > -0.45f && wp.y < 0.30f) {
                const f32 h = std::clamp((wp.y + 0.32f) / 0.58f, 0.0f, 1.0f);
                ao *= (0.78f + 0.22f * std::sqrt(h));
            }
            // Downward-facing soffit & under-balcony bounce occlusion
            if (wn.y < -0.45f) {
                ao *= 0.84f;
            }
            // Under-balcony wall darkening band (tucked right beneath 2F deck soffits Y=2.40..2.85)
            if (std::abs(wn.y) < 0.45f && wp.y > 2.25f && wp.y < 2.86f) {
                const f32 t = std::clamp((2.86f - wp.y) / 0.56f, 0.0f, 1.0f);
                ao *= (0.86f + 0.14f * t);
            }
            // Under-eave wall darkening band (Y=5.25..5.85)
            if (std::abs(wn.y) < 0.45f && wp.y > 5.20f && wp.y < 5.88f) {
                const f32 t = std::clamp((5.88f - wp.y) / 0.62f, 0.0f, 1.0f);
                ao *= (0.88f + 0.12f * t);
            }
            v.color.r *= ao;
            v.color.g *= ao;
            v.color.b *= ao;
            ++bakedVerts;
        }
        meshBaked[mr.meshId] = 1u;
    }

    AETHER_INFO("IslaVistaUpgrade", "Pass E: Upgraded %zu low-res exterior materials to 2K PBR + baked architectural contact AO onto %zu vertices",
                upgradedMats, bakedVerts);
}

#include "east_block.inl"
} // namespace

void upgradeWorld(Scene& scene) {
    const auto t0 = std::chrono::steady_clock::now();
    const PbrLibrary lib = loadPbrLibrary(scene);
    const UpgradeMaterials mats = createUpgradeMaterials(scene, lib);

    cleanupGroundOverlapsAndSkirts(scene, mats);
    sealAllRoofsAndAddArchDetails(scene, mats);
    perform6570ApertureSurgeryAndDoors(scene, mats);
    build6570WalkInInteriors(scene, mats);
    {
        size_t dropped=0,finished=0;
        std::vector<bool> done(scene.meshes().size());
        for(auto e:scene.registry().view<MeshRenderer>()){
            auto& mr=scene.registry().get<MeshRenderer>(e);
            if(!mr.visible || mr.meshId>=done.size() || done[mr.meshId] || mr.materialId>=scene.materials().size()) continue;
            done[mr.meshId]=true;
            auto& mesh=scene.meshes()[mr.meshId];
            std::string_view n=mesh.name, mat=scene.materials()[mr.materialId].name;
            if(n.starts_with("IV2_") || mesh.dynamic) continue;
            bool plane=mat=="Sea glass.001" || mat=="Coastal glazing" || mat=="Glass" || mat=="IV70 pane" ||
                mat.starts_with("Render / ") || mat=="Interior" || mat=="Interior.001" || mat=="Lattice red";
            bool arch=n.find("measured footprint")!=std::string_view::npos || n.find("custom masonry")!=std::string_view::npos ||
                n.find("Inferred")!=std::string_view::npos || n.find("Joinery")!=std::string_view::npos || n.find("balustrade")!=std::string_view::npos ||
                n.find("Veranda")!=std::string_view::npos || n.find("Float coat")!=std::string_view::npos;
            if(!plane && !arch) continue;
            dropped+=finishSurface(mesh,mat=="Sea glass.001" && n.find("D6563")!=std::string_view::npos);++finished;
        }
        AETHER_INFO("District","Repaired %zu architectural meshes, culled %zu coincident or collapsed triangles",finished,dropped);
    }
    if (std::getenv("IV_ENABLE_EAST_BLOCK")) {
        if(!installEastBlock(scene)) AETHER_ERROR("District","East block unavailable, keeping original road end");
    } else {
        AETHER_INFO("District","East block deferred (set IV_ENABLE_EAST_BLOCK=1 to load unmatched east survey)");
    }
    upgradeExistingMaterialsAndBakeAO(scene, lib);

    // Optional deterministic verification mode: open all interactive doors cleanly for interior/balcony capture checks
    const char* openDoorsEnv = std::getenv("CYBR_TEST_OPEN_DOORS");
    if (openDoorsEnv && std::string_view(openDoorsEnv) == "1") {
        scene.setAllInteractiveDoorsOpen(true, true);
        AETHER_INFO("IslaVistaUpgrade", "CYBR_TEST_OPEN_DOORS=1: snapped all %zu interactive doors open", scene.interactiveDoors().size());
    }

    const f64 elapsedMs = std::chrono::duration<f64, std::milli>(std::chrono::steady_clock::now() - t0).count();
    AETHER_INFO("IslaVistaUpgrade", "World architecture, interior & material upgrade complete in %.1f ms", elapsedMs);
}

} // namespace aether::isla_vista
