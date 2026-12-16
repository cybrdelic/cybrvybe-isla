#pragma once
#include <filesystem>
namespace aether {
class Scene;
struct CameraPreset;
namespace isla_vista {
void load(Scene& scene);
CameraPreset afternoon();
std::filesystem::path assetRoot();
void selectRoot(const std::filesystem::path& folder, bool refreshTextures = false);
inline bool liveEnabled = true;
inline const char* liveStatus = "Watching files";
}
}
