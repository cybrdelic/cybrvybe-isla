# Isla Vista Play render review

The first four sections describe the baseline coastal Play path. The implementation and checks follow below. The counts describe shader code and dispatch dimensions, without assuming a runtime speed gain. The goal is to preserve the authored geometry, lighting model, reconstruction scale and effects.

## 1. Share the camera's air column across the frame

[Weather selection](../src/renderer/renderer_frame.cpp#L435) sets the environment marker to −2 for Isla air with weather. [Tone mapping](../shaders/air_column.glsl#L4) calls sampleAirColumn before pixel bounds checks. Its only changing coordinates are local invocation indices 0 through 63. Every group samples the same directions, time, camera position and sun. [The two sky table lookups per direction](../shaders/isla_marine.glsl#L10) also use the same texture level. The cloud term depends on the camera and weather, with no tile coordinate.

At 1280 × 960, a grid of 160 × 120 groups repeats this 64-lane reduction 19,200 times. That is 1,228,800 sky samples for a single shared RGB and transmission value. Compute the four values once per view per frame. The first 64 lanes of the existing single-group [exposure pass](../src/renderer/renderer_frame.cpp#L1392) could use the same reduction order, with all lanes participating in barriers. Keep the existing compute-write to compute-read dependency. Ensure a producer still runs in manual-exposure mode. A dedicated one-group producer is another option if exposure becomes conditional. Avoid cross-workgroup synchronization within the tone-map dispatch. Retain the per-segment aerosol integration and the distant marinePath evaluation at [the camera-to-surface path](../shaders/tonemap.comp#L369). Those have different inputs at each pixel.

## 2. Skip neighborhood work for single-sample DLSS display

[The display tile](../shaders/tonemap.comp#L545) evaluates 100 samples per 64 output pixels, including borders. [Center effects](../shaders/tonemap.comp#L614) can add 64 evaluations over the same centers. For normal display, DLSS active and accumFrameCount at most one, the accumulated edge filter is off, the temporal history branch is off and the sharpening coefficient is zero. Use one evaluateDisplay call per pixel with the existing center-effects condition, identical UVs, exposure, grain and output encoding. This takes the source-level call count from 1.92 million or 3.15 million to 1.23 million at 1280 × 960. Keep velocity dilation for motion blur and the motion debug view. Keep the original neighborhood for accumulated renders and native temporal processing. Any branch preceding shared barriers must be workgroup-uniform.

[The history store](../shaders/tonemap.comp#L741) writes an RGBA16F image even though [the history copy](../src/renderer/renderer_frame.cpp#L1564) runs only outside DLSS. At this resolution the store covers 9,830,400 bytes per frame before compression or caching. Guard the store on actual DLSS activity. Maintain Vulkan descriptor layouts and history invalidation when changing modes. A shader variant that never references those images could also remove the associated resource accesses.

## 3. Distinguish physical colliders from visible particles

[Play sets a fluid collider](../src/gameplay/controller.cpp#L323). [The effects list](../src/scene/scene.cpp#L3399) stores this as a type-6 entry with zero power. [Particle spawning](../shaders/particles_sim.comp#L125) emits zero power for colliders, yet [the renderer](../src/renderer/renderer_frame.cpp#L379) schedules ParticlesSim and SceneFxPrep from the total entry count. The [tile loop](../shaders/scene_fx_prep.comp#L125) checks 384 spark slots for each of 4,800 groups at 1280 × 960. That is 1,843,200 candidate checks when the only entries are colliders.

Keep all colliders available to the fluid solver. Track whether any visible emitter or living particle remains, including tails from an earlier effect. Avoid leaving stale projected sprites when simulation resumes. Gate the tile list and simulation on this state. Skip the whole preparation pass only when depth of field, pyro effects, fog composition and other consumers permit identical output. Keep the CPU shader flags, bloom source and tone-map source in agreement. Dropping the pass without checking fog and the HDR path can change the picture.

## 4. Avoid resending unchanged resources

[Scene updates](../src/renderer/renderer_frame.cpp#L532) rebuild the material vector, clamp indices and flush the table even when no material changed. [Every interactive frame](../src/renderer/renderer_frame.cpp#L1946) also calls [updateSet0Bindings](../src/renderer/renderer.cpp#L1879) for both descriptor sets, including the entire texture list. Separate content updates from binding changes. Invalidate changed materials and recheck indices on texture residency changes. Update descriptors on buffer replacement, range changes, changed texture views or samplers, descriptor pool recreation and TLAS handle replacement. In-place animation and camera writes can keep the same bindings. Preserve live editing and the first equipment upload.

## Already gated

[ReSTIR GI reuse](../src/renderer/renderer_frame.cpp#L1135), [TemporalSVGF and AtrousDenoise](../src/renderer/renderer_frame.cpp#L1189) are already excluded under DLSS Ray Reconstruction. The ray-traced GI and specular passes generate lighting inputs. Removing them would change the scene. Removing the full exposure pass could disrupt adaptation and exposure state when switching modes.

## Implementation and reproducible checks

The reference and optimized paths use the same workload, camera, weather, resolution and quality flags. These checks collect no performance profile. The counts above describe work scheduled by the source and are not measurements of speed.

- The camera air column is a single vec4 following the 16-byte exposure state. The single-group exposure dispatch uses lanes 0–63 with all 256 lanes reaching the barriers. Its existing compute dependency makes the result visible to tone mapping. The old buffer size selects the original local reduction so an older host can still load the shaders.
- A uniform branch evaluates one center color per output pixel for ordinary DLSS display at accumulation count zero or one. Partial edge groups return safely. The same output function handles grain, SDR and HDR. The neighborhood path handles accumulated images. History writes remain enabled for native temporal processing.
- The fluid solver still receives the entire emitter list. The renderer keeps sparks alive for 3.1 seconds of dispatched particle simulation after a visible source. The shader's longest lifetime is 3 seconds. Time spent paused without dispatch cannot exhaust the allowance. The tile scan is disabled while idle. Native resampling, post depth of field, active fog and pyro retain their existing composition paths.
- Material records are compared against CPU copies before clamping texture indices. Texture-count changes and replacement buffers invalidate the copies. Sparse edits write changed entries and flush the enclosing span. Both descriptor sets track their own buffer ranges, acceleration-structure generation and image bindings. Recreating reservoirs, descriptors or textures invalidates the relevant cache. The tradeoff is one additional CPU copy of the material records and the retained texture descriptor list.

Run from the project directory. Use the private session directories printed by the launcher as the final two arguments to the comparison command.

```powershell
python scripts/check_frame_work.py
python src/scene/isla_vista/publish_studio.py --check-shaders
python scripts/studio_agent.py --name workCheckreference --avatar --frames 16 --render-check reference
python scripts/studio_agent.py --name workCheckoptimized --avatar --frames 16 --render-check optimized
python scripts/check_frame_work.py out/agents/<reference-session> out/agents/<optimized-session>
```

MSVC C++20 checked 512 material revisions against independently clamped GPU bytes, unchanged and replaced buffers, 64 combinations of effects, and four time steps across the particle lifetime. A separate float32 reduction model checked 640 nonnegative sample arrays against double-precision summation. The two lane counts produced identical reductions. The reference tolerance is 4 × 10⁻⁷ relative for six additions per path and 2 × 10⁻⁷ absolute after exponential transmission. The shader compiler and project self-test passed. The image comparison permits at most one 8-bit code value per channel for rounding.

### Image checks on build 7b9476109b26

The [reference](../out/agents/workCheckreference-edbccaa1d1/frame.png), [optimized](../out/agents/workCheckoptimized-33b0a2fd9e/frame.png) and [repeated reference](../out/agents/workRepeat-4f630ce978/frame.png) used preset 32, 16 fixed simulation steps at 1/60 s, and DLSS Ray Reconstruction at 444 × 334 internal and 768 × 576 output on the RTX 4060 Laptop. Separate launches failed the strict maximum-one-code comparison. Mean absolute RGB changes were (0.481, 0.461, 0.463) out of 255 between versions and (0.480, 0.461, 0.463) between references. Peak differences were 19 and 20 respectively. The source of run-to-run variation has not been isolated.

Run `python scripts/check_display_equivalence.py` for a same-input control. Only a temporary private shader runs the old reduction and display branch alongside the new ones, after one shared reconstruction. The [diagnostic](../out/agents/sameInput-42cd8e4777/frame.png) on a 12-step walk confirmed both branches and identical atmospheric values at all 442,368 pixels. Zero pixels differed after rounding RGB to the renderer's actual half-float storage precision. This isolates the display changes. It cannot establish equivalence of upstream passes or other weather and quality modes.

The [reference walk](../out/agents/workWalkreference-b303311573/frame.png) and [optimized walk](../out/agents/workWalkoptimized-9e83cc68e2/frame.png) used the same executable, preset, DLSS settings and fixed simulation step, with `--walk --frames 12` replacing `--avatar --frames 16`. Both reached camera position (89.1373, 1.2521, 33.9327). Both frames showed the avatar and the same visible scene detail. The strict separate-launch comparison again failed. Mean absolute RGB changes were (0.530, 0.505, 0.500) out of 255 with a maximum of 16. The control above shows that separate launches also differ with unchanged code. No performance profile was collected.

## Closed-book check

Trace one frame from the avatar collider through the emitter list, scene effects, DLSS display and history handling. Which work can be shared between tiles, what can be skipped, and which three changes in scene state would make those shortcuts unsafe?

[Answer key](street-render-audit-answers.md)
