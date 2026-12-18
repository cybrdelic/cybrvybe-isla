#pragma once

#include "scene/scene.hpp"

namespace aether::isla_vista {

// Comprehensive Isla Vista world architecture, material & interactivity upgrade pass.
// Runs immediately after loadGltfScene(...) and before GPU upload / physics BVH build:
//   1. Resolves coplanar ground-plane overlaps & builds watertight foundation sub-bases.
//   2. Seals every open roof across lots 6552-6583 with beveled parapets, skylights, vents & HVAC units.
//   3. Cuts clean apertures into 6570's sliding doors/windows and builds walkable 2-story furnished interiors.
//   4. Spawns resident dynamic interactive sliding & hinged doors (0 TLAS/BVH rebuilds).
//   5. Injects crisp cached 2K PBR texture sets and bakes geometric architectural contact/crevice AO into COLOR_0.
void upgradeWorld(Scene& scene);

} // namespace aether::isla_vista
