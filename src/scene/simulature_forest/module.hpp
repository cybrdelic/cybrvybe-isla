#pragma once

#include "scene/scene.hpp"

namespace aether::simulature_forest {

void load(Scene& scene);
bool setMyceliumXRay(Scene& scene, bool enable);
bool isMyceliumXRayEnabled();

} // namespace aether::simulature_forest
