# CYBRVYBE Engine vs. Scene Modules & Packs Architecture

## Core Principle: One Reusable Engine, Plug-In Worlds On Top

**CYBRVYBE Engine** owns all reusable rendering, physics, audio, and gameplay mechanics once.
Individual worlds (**Isla Vista**, **Simulature – Yosemite Forest**, future maps) NEVER copy mechanics — they plug in on top of the engine as either:

1. **Zero-Recompile JSON Scene Packs (`--scene-pack <dir/scene.json>`):**
   Best for environments, driving playgrounds, architectural showcases, and biological simulations (like **Simulature – Yosemite Forest**, shipped with `assets/simulature_forest/scene.json`).
   - Declares `glb`, `waterMaterials`, `backlitMaterials`, `timeOfDayPreset`, `allowTimeOfDayCycle`, `cameraPresets`, `playerSpawn`, `vehicles`, and `campfires`.
   - Engine systems (`PlayableCharacterController`, `VehicleManager`, `DestructionSystem`, `WaterRipples`, 3D Navier-Stokes fire, froxel volumetrics, HUD, Time-of-Day cycling) activate automatically from these capabilities — **zero C++ required**.

2. **Thin Compiled C++ Scene Modules (`ISceneModule` + `SceneRegistry`):**
   Used ONLY when a world needs custom C++ gameplay rules unique to that map (e.g. Isla Vista's Del Playa traffic spline, courier delivery missions, neighborhood NPC routines, and live hot-reload watcher).

## Clean Repository Separation Plan

```text
cybrvybe-engine/                (PUBLIC repo — ONE core engine library + studio/engine host)
├── src/gpu/, renderer/, physics/
├── src/gameplay/               (ALL shared mechanics: player, vehicles, weapons, destruction)
├── src/scene/scene_pack.*      (SceneRegistry + JSON --scene-pack loader)
└── CMakeLists.txt              (exports target `cybrvybe::core`)

cybrvybe-isla/                  (PRIVATE repo — ZERO forked engine C++ files)
├── external/cybrvybe-engine/   (Git submodule pointing to public cybrvybe-engine)
├── src/isla_vista/             (ONLY Isla Vista module + Del Playa missions/traffic)
├── assets/isla_vista/          (Private Del Playa / UCSB geometry & textures)
└── CMakeLists.txt              (links `cybrvybe::core` + registers IslaVista module)
```

## Implemented Capability Boundary (Active Today)
- `SceneEnvironment` declarative manifests: `hasPlayerSpawn`, `playerSpawnPos`, `vehicleSpawns`, `campfireSpawns`, `allowTimeOfDayCycle`.
- `VehicleManager::spawnVehicles(...)` + `spawnFromSceneManifest(...)`: 100% scene-agnostic 240 Hz driving, off-road terrain physics, headlights, audio, and HUD.
- `Scene::spawnCampfireRingFixture(...)`: ground-level river-stone campfire pit with 3D Navier-Stokes volumetric flame & glowing ember bed usable in any outdoor scene.
- `loadScenePackFromJson(...)` + `--scene-pack`: dynamic zero-recompile world loading.
- `applyOutdoorTimeOfDayPreset(...)` + `F9`: live Golden Morning / Alpine Noon / Alpenglow Sunset / Blue-Hour Twilight cycling with automatic headlights.
