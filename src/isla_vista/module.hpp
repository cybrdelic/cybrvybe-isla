#pragma once

#include "scene/scene.hpp"

#include <filesystem>

namespace aether {
class Scene;
struct CameraPreset;
namespace isla_vista {

inline constexpr ShowcaseSceneId kWorldId = ShowcaseSceneId::WorldPluginBase;

inline std::filesystem::path worldRoot() {
#ifdef CYBRVYBE_WORLD_ROOT_DIR
    return std::filesystem::path(CYBRVYBE_WORLD_ROOT_DIR);
#else
    return std::filesystem::path(AETHER_SHADER_DIR).parent_path();
#endif
}

void registerWorldModule();
void load(Scene& scene);
CameraPreset afternoon();
std::filesystem::path assetRoot();
void selectRoot(const std::filesystem::path& folder, bool refreshTextures = false);
inline bool liveEnabled = true;
inline const char* liveStatus = "Watching files";

} // namespace isla_vista
} // namespace aether
