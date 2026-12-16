# Isla Vista and Sponza renderer audit

December 13, 2026 local time. RTX 4060 Laptop 8 GB, driver 610.62, i7-13620H, Windows Vulkan. The private probes used published Studio 5044a95f57ac or copies linked from its objects with instrumentation. The inventory compared the publisher's 159 source hashes and every one of the 47 staged shader files. All matched. No change to the desktop build, settings or assets.

## What happened to 110 FPS

I found an [archived Sponza run](../../cybrvybe-engine/build-fast/startup-diag-2133/warmup.log) from December 11 at 21:34 local time. Its 108.0 FPS was the reciprocal of 9.261 ms for timed GPU passes. The [benchmark](../src/renderer/renderer_capture.cpp#L95) orbits by up to 5°, warms up for 8 frames, sums per-pass timestamps and returns without presenting. Its configuration matches the reported number. I cannot verify it is the exact run the user saw. An independent [video test](../../cybrvybe-engine/build-fast/sweep-check/studio.log) labeled 117.6 real FPS also measured GPU time. Neither receipt measures sustained Studio presents.

All rows below use the full main hall, curtains and ivy. The archived and current hosts report 452 entities but different mesh and material counts, 453/44 and 469/52. The archive used the other engine directory. The current orbit tests use the installed executable with 800×450 input, 1600×900 output, Ray Reconstruction Performance, transformer E, no frame generation. GPU durations are means in ms.

| Orbit | Frames after warm-up | Diffuse GI | Total GPU | GPU equivalent FPS |
|---|---:|---:|---:|---:|
| December 11 | 24 | 3.537 | 9.261 | 108.0 |
| [Installed A](../out/agents/sponzaOrbitCurrent-3cac95d022/orbit.json) | 24 | 4.335 | 9.514 | 105.1 |
| [Installed B](../out/agents/sponzaOrbitCurrent-414246512a/orbit.json) | 24 | 4.232 | 9.270 | 107.9 |
| [Earlier diffuse code A](../out/agents/sponzaOrbitHistorical-012727e41f/orbit.json) | 24 | 3.514 | 8.843 | 113.1 |
| [Earlier diffuse code B](../out/agents/sponzaOrbitHistorical-273f67a9ca/orbit.json) | 24 | 3.379 | 8.379 | 119.3 |
| [Installed longer orbit](../out/agents/sponzaOrbitLong-7340c2f7b8/orbit.json) | 160 | 3.576 | 8.784 | 113.8 |
| [Installed profiler timestamps](../out/agents/sponzaOrbitTimestamps-75e16edeb2/orbit.json) | 24 | 4.323 | 9.535 | 104.9 |

The current short orbit spends 0.72–0.96 ms more on diffuse GI than the two historical-code trials. The [current shader](../shaders/pathtrace_gi_body.glsl#L140) takes extra samples while the cache warms. The benchmark includes six of those first 14 frames and all its measured frames use the early recorder mask. Later frames and camera positions differ in the long orbit. The historical test takes the two diffuse files and matching HDR cone helper from commit 7540726, using today's bindings and cache resolve. It does not recreate the entire December binary, guarantee equivalent light transport, or isolate one function. Retain the quality safeguards.

### What was actually presented

Private Studio uses the stock showcase camera, closed desktop, one renderer, 160 frames per run, 20 discarded, no generated pairs. FPS is 1000 divided by the mean [interval between presentation returns](../src/core/street_perf.hpp#L27). This includes CPU pacing. It does not measure display scanout or input latency. The 4:3 agent default is different from the old 16:9 benchmark. Both are checked here. Camera position is fixed, but horizontal field of view changes with aspect ratio. See [wide](../out/agents/integrationSponzawide3-c9f5c4f345/frame.png) and [4:3](../out/agents/integrationSponza58-02ce17830a/frame.png).

| Sponza session | Input → output | Max bounces setting | Real FPS | Median GI ms |
|---|---|---:|---:|---:|
| [Wide default](../out/agents/integrationSponzawide-922da92bd3/result.json) | 800×450 → 1600×900 | 2 | 101.14 | 3.86 |
| [Wide high with explicit 50%](../out/agents/integrationSponzawide3-c9f5c4f345/result.json) | same | 3 | 100.30 | 3.90 |
| [Wide default with long pacing wait](../out/agents/integrationSponzawide-0de34ade1b/result.json) | same | 2 | 65.78 | 3.48 |
| [Wide with Reflex disabled](../out/agents/integrationSponzawidenosleep-a9c5e3f4fe/result.json) | same | 2 | 100.86 | 3.90 |
| [Wide earlier diffuse shader](../out/agents/integrationSponzawideold-5b224ce5d4/result.json) | same | 2 | 101.48 | 3.86 |
| [4:3 default A](../out/agents/integrationSponza-657e3d6bd1/result.json) and [B](../out/agents/integrationSponza-696e751f5d/result.json) | 640×480 → 1280×960 | 2 | 75.93–75.96 | 7.87 |
| [4:3 Balanced A](../out/agents/integrationSponza58-02ce17830a/result.json) and [B](../out/agents/integrationSponza58-e7a4745b62/result.json) | 742×556 → 1280×960 | 2 | 57.49–57.83 | 10.32–10.40 |
| [4:3 High at 58%](../out/agents/integrationSponza3-1192631149/result.json) | same | 3 | 57.83 | 10.34 |

The slow wide sample spent a median 13.55 ms in [beginInteractiveFrame](../src/renderer/renderer_frame.cpp#L1793), which includes the Reflex sleep semaphore. Its fence wait was near zero. The fast wide samples with Reflex spent about 0.07 ms there. These waits can overlap GPU work. The no-Reflex trial and repeat with Reflex both cleared 100. This does not justify a global Reflex change. The pacing outlier cannot explain the repeatable 4:3 GI difference.

I counted diffuse paths in separate [4:3](../out/agents/coverageSponzagi-fa64a899f0/integration.json) and [16:9](../out/agents/coverageSponzawidegi-c6b93292a8/integration.json) shader probes with two bounces, 92 frames, 36 warm-up and one delayed readback. Over the remaining 55 frames the narrower view traced 405,372 segments and 83,716 shadow rays per frame against 479,350 and 107,452 for wide. First-query acceptance was 94.24% vs 93.99%, with 17.17 vs 17.31 active lanes at the segment counter. Extra rays, lower cache acceptance and a large divergence change at that measurement point are unsupported explanations. The slower view also processed fewer inline intersection candidates. The two wide and narrow configurations change both projection and dispatch dimensions. To separate their effects, hold projection fixed while sweeping internal dimensions, then hold dispatch dimensions fixed while changing projection. Record hardware counters and clocks before assigning the remaining gap to traversal, latency, memory or scheduling.

## Isla Vista compared with full Sponza

At the same 742×556 input and 1280×960 output, Balanced preset E, stationary street camera 32 returned [56.07](../out/agents/integrationPlay-6d9c837799/result.json) and [56.18](../out/agents/integrationPlay-568b83a3a8/result.json) FPS, close to the 57.5–57.8 Sponza results. The earlier [walking profiles](street-gi-fixes.md) were 49.22–49.72 FPS. These cameras show different worlds. Use these comparisons to identify work, never to infer visual parity. The growth model has 56.8 million imported triangles and 87.65 million triangle references after instancing. Full Sponza has 10.81 million references. Triangle counts alone did not predict frame cost.

| Median ms | Sponza Balanced | Isla Vista Play |
|---|---:|---:|
| Primary hit and material pass | 0.78–0.79 | 1.23–1.24 |
| Direct lighting pass | 0.47 | 1.41–1.42 |
| Specular tracing | 1.44–1.45 | 1.37–1.38 |
| Diffuse GI | 10.32–10.40 | 7.86–7.91 |
| Ray Reconstruction | 2.53–2.56 | 2.81–2.83 |
| Sum of timed GPU passes per frame | 16.09–16.21 | 15.35–15.46 |

Sponza skips TLAS work on 159 of 160 frames. Isla Play also handles wind, avatar simulation and instance collection, which can overlap GPU work. The direct pass label can mislead. [Init](../src/renderer/renderer_frame.cpp#L865) is absent in both captures. [Spatial reuse](../shaders/restir_di.comp#L292) requires emitters, fire or a sampled authored dome. The measured passes still shade analytical sunlight. Isla also has one dynamic light, backlit vegetation and a coastal cloud path. No isolated cost is assigned to any one of those mechanisms.

## Integration failures and risks

### 1. The editor silently loses Ray Reconstruction

[Isla's atmospheric preset](../src/scene/isla_vista/module.cpp#L131) sets interactive scale to 1.0 and [raises the bounce limit to three](../src/renderer/renderer.hpp#L133). [Studio startup](../src/app_entry.cpp#L1913) reads the explicit render scale, then applies the scene preset again at line 1920. A [private 58% request](../out/agents/coverageIsla58-15a16414b5/game.log) still tried native DLAA on all 120 frames. [Play](../src/app_entry.cpp#L2439) clamps the active scale to 0.58 while rendering, which explains why Play and editor have different behavior.

[The editor](../out/agents/integrationIsla-aa9a692aae/result.json) returned **1.57 FPS**, with 160 failed NGX feature creations for 160 frames at 1280×960. The growth desktop log also contained 86 instances of this error when inspected. The installed SDK calls 0xBAD00002 a platform error. The code [clears the handle on failure](../src/gpu/dlss_context.cpp#L402) and [retries on the following frame](../src/renderer/renderer_frame.cpp#L557). RR never appears in the trace. Temporal GI resampling, spatial GI resampling, SVGF, à-trous filtering and history copy reappear. Median diffuse GI was 407.55 ms, GI spatial 124.99 ms, GI temporal 14.58 ms and the sum of all timed GPU passes 624.79 ms.

To separate call overhead from fallback cost, [the private attribution run](../out/agents/coverageIsla-284be95685/integration.json) alternated attempt/skip/skip/attempt only after a failure. Median initialization cost was 1.89 ms vs 0.009 ms skipped. It still ran at 1.58 FPS. A [second run](../out/agents/coverageIsla-20a65a5d26/integration.json) returned 1.58 FPS. A cooldown would prevent noisy retries. Recovery also needs a working reconstruction path and enough memory.

Reapplying the requested scale after environment settings in an isolated host produced [working RR](../out/agents/integrationControl-fabe01e808/game.log). That run returned 33.23 FPS during CPU contention with a map scan. A [repeat](../out/agents/integrationControl-e473bc6c63/result.json) returned just 5.17 FPS with RR enabled and GI at 158.27 ms. This rules out a failed RR request as the only cause of severe slowdowns. Neither control is a stable FPS target. Preserve the user's chosen scale and disclose feature fallback. Measure residency and page faults before selecting a memory policy.

### 2. Features that are off still have a substantial memory footprint

[GPU device samples](../out/integration-audit/device.csv) and [Windows process memory](../out/integration-audit/windows.csv) show little headroom. At the native editor sample, PID 28124 reached about 7,837 MiB dedicated and 418 MiB shared on the NVIDIA adapter. PID 20272, the 58% wind control, also reached about 7,827 MiB dedicated and 371 MiB shared. Sponza PID 26600 peaked near 2,814 MiB dedicated. These readings include startup. Committed and resident memory differ. This is evidence of pressure, not proof of an out-of-memory error or specific paging event.

| Unconditional allocations | Arithmetic | Nominal MiB |
|---|---|---:|
| Two fire simulation grids | (144×136×144 + 192×128×192) × 41 bytes | 294.77 |
| Two three-layer water arrays | 2 × 1024² × 3 × 8 | 48.00 |
| Three volumetric grids | 3 × 320×180×128 × 8 | 168.75 |
| Combined above | No fire, wave or froxel dispatch in the compared steady traces | **511.52** |
| Two GI reservoirs with RR enabled | 2 × 742×556 × 64 | 50.36 |

[Dimensions](../src/renderer/renderer.hpp#L318), [fluid allocations](../src/renderer/renderer.cpp#L192), [volume and reservoir allocations](../src/renderer/renderer.cpp#L1282) and [size assertions](../src/core/types.hpp#L128) establish the arithmetic. The old 22 MB comment on the volumetric grids understates the current size eightfold. Values exclude tiling, alignment and allocator overhead. These bytes are candidates for deferred allocation. They are not measured savings. A valid implementation must keep descriptors valid, clear histories on first use and handle live transitions into rain, fire, fog or non-RR rendering.

### 3. Wind transform motion falls through the TLAS update decision

The [instance collector](../src/gpu/vk_accel.cpp#L1145) counts rigid bodies, skin, animation and cloth as dynamic. It [applies wind transforms](../src/gpu/vk_accel.cpp#L1193) afterward and excludes wind from the static record shortcut. But [update eligibility](../src/gpu/vk_accel.cpp#L1458) does not include wind alone. With zero mesh refits and changing transforms, a new [non-updatable structure](../src/gpu/vk_accel.cpp#L1524) can be built repeatedly.

Both [editor](../out/agents/integrationIsla-aa9a692aae/game.log) and [scale control](../out/agents/integrationControl-fabe01e808/game.log) logged 160 builds, zero refits. A [private control counting wind](../out/agents/integrationControlwind-9d46e800f0/game.log) logged 10 builds and 150 refits with identical settings and topology. Play already recorded 10/150 because the avatar supplies dynamic geometry. Sponza logged 1 build and 159 skips. Only the rebuild counts support a causal claim. Future changes must respect geometry address, instance count and mask changes as well as the 16-refit limit.

## Which visual helpers actually run

[Isla's importer](../src/scene/isla_vista/module.cpp#L52) deliberately uses authored materials. [Showcase Sponza](../src/scene/showcases.cpp#L401) uses the general importer. The [archived Sponza HDR recipe](sponza-reference.md) is a third setup. Its peak-cone sampling is irrelevant to the observed analytical sun, and adding it on top of that sun would risk double counting.

The [Play material inventory](../out/agents/integrationPlay-568b83a3a8/materials.csv) and [street-only inventory](../out/agents/integrationIsla-aa9a692aae/materials.csv) exclude materials without visible mesh references from the totals. The [Isla](../out/agents/coveragePlay-ad594d94ad/integration.json) and [Sponza](../out/agents/coverageSponza58-5fe3cf967f/integration.json) pixel probes used 79 complete frames each after 20 warm-up frames and one delayed readback. Each frame accounts for exactly 412,552 input pixels. Percentages use first non-sky intersections unless described as helper invocations. Additional layers behind transparency can execute more helpers.

| Feature | Sponza showcase | Isla Vista street |
|---|---|---|
| Authored glTF flag | 0 of 35 used materials | 305 of 305 used street materials |
| Albedo + normal + metal/rough maps | 29 materials, 80.53% of primary surface hits | 305 materials, 100% of surface hits |
| Normal map filtering with explicit gradients | 99.90 calls per 100 surface hits including layers | 100 per 100 |
| Toksvig roughness adjustment | 99.90 calls per 100 | 100 per 100 |
| Authored close-up micro-cavity helper | No calls | No calls, no primary hits closer than 2.2 m |
| Procedural macro-weathering | No calls or assigned materials | No calls or assigned materials |
| Cloth sheen input | 34.94% of surface hits | 0% |
| Coastal leaf backscatter class | 0% | 21.77% of hits, 22 referenced leaf materials |
| Highly transmissive material | 0.03% of hits | 4.00% of hits |
| Clearcoat input | 0% | 1.56% of hits |
| Subsurface input | 0% | 0% in this camera |

The [source map check](../out/integration-audit/maps.json) found 42 color, 42 normal and 43 roughness source maps referenced by these 305 street materials. Every relevant channel set has nonzero range. The same plaster triplet serves 55 materials. Inspect repeated UV scale and surface variation before applying generic weathering. Shared maps are not automatically a defect. The audit did not establish absolute photorealism, visual equivalence to an offline render, or close-up skin quality.

- [The authored path](../src/scene/gltf_loader.cpp#L1236) avoids the automatic half-resolution and BC1/BC3 conversion. Street texture upload reported 943 MB with no BC textures. Sponza reported 365.3 MB with 29 BC1 and 54 BC3. Different source assets prevent interpreting the difference as potential savings. The [name-based material overrides](../src/scene/gltf_loader.cpp#L1389) are bypassed. Isla [restores thin-leaf behavior explicitly](../src/scene/isla_vista/module.cpp#L73) and selects [its own backscatter treatment](../shaders/bsdf.glsl#L7). Preserve full authored detail during memory tests.
- [G-buffer material resolution](../shaders/rt_shared.glsl#L578) uses gradients, normal maps, close-up cavity and Toksvig logic with distance gates. [Indirect shading](../shaders/rt_shared.glsl#L686) uses a reduced material path. The [directional radiance-cache evaluation](../shaders/subpath_diffuse.glsl#L212) still needs the shading normal on a hit. Skipping every normal read would change lighting. Defer only inputs proved unnecessary for the particular exit.
- No environment geometry in the editor had an opacity micromap. Its 9,010 alpha-marked triangle references all belonged to transmissive materials. The 2,176 triangle references with micromaps in Play belonged to VitSclera. Static eligible alpha cutouts are the [target of this optimization](../src/gpu/vk_accel.cpp#L443). The 23.13 million leaf-class triangle references are predominantly explicit geometry. Forcing opaque vegetation or enabling another micromap switch is not a supported fix.
- [Static BLAS compaction](../src/gpu/vk_accel.cpp#L818) is enabled for qualifying meshes of at least 64 KiB. The actual bytes reclaimed were not logged. The [street clustering](../src/gpu/street_clusters.hpp) log confirms 13 groups became 243 GPU pieces. The [prior geometry checks](street-gi-fixes.md) found no triangle mismatches.
- [Specular SER](../shaders/pathtrace_spec_body.glsl#L184) is present. Diffuse and primary shaders use inline ray queries with no reorder call. A global SER capability line is insufficient evidence of per-pass execution. Earlier experiments with diffuse SER increased time. The [custom cache path](../shaders/subpath_diffuse.glsl#L51) is active and its [previous walking counters](street-gi-fixes.md) measured 51.89% of paths ending at the cache. It combines queries and recording. It is not a drop-in NVIDIA SHaRC implementation.
- [RR inputs](../src/renderer/renderer_frame.cpp#L1347) include depth, motion, diffuse and specular albedo, normals, roughness, hit distance and reflection motion. [NGX receives them](../src/gpu/dlss_context.cpp#L487). RR deliberately disables [ReSTIR GI passes](../src/renderer/renderer_frame.cpp#L1141) and conventional denoising. Diffuse path tracing and world-space radiance caching remain enabled.
- [Coastal sky](../shaders/sky.glsl#L113) and [marine air](../shaders/tonemap.comp#L292) select on the signed environment parameter −2 observed at runtime. Sponza uses zero. Bloom and tone mapping ran in both. Coastal color grading was enabled. Manual exposure was selected despite the AutoExposure pass name. Generic fog, post depth of field, film grain, camera motion blur and frame generation were inactive here. Their absence follows the configured gates.
- The sibling checkout has a [same-view directional GI guide](../../cybrvybe-engine/src/renderer/renderer_frame.cpp#L123), [RR display detail history](../../cybrvybe-engine/src/renderer/renderer_frame.cpp#L179) and [separate cache relighting](../../cybrvybe-engine/shaders/cache_resolve.comp#L12). The shortcut branch uses different cache scaling, lighting-cut handling and shader flags. Those history features require a stable projection. They cannot account for the whole walking deficit. Test ports individually, with disocclusion and relighting checks. Neither checkout is a pristine historical snapshot.

## Priority order

1. Make the requested scale and actual reconstruction path explicit. Exercise the NGX failure path under controlled memory budgets. Retain image quality, report fallbacks and avoid repeated expensive attempts.
2. Allocate dormant volumes and unused histories on demand. Measure per-heap budgets, residency, page faults and feature creation before and after. The NGX platform code alone does not identify a cause.
3. Correct wind-only update eligibility, then repeat fixed-duration motion and topology checks. Keep full builds on structural changes.
4. Benchmark Sponza and Isla at fixed aspect ratio, camera, reconstruction mode and warm-up. Track return-to-return FPS and the GPU sum separately. Measure the GI path, direct shading and primary traversal before any broader rewrite. A 10 ms frame budget still requires more than one optimization.

## Reproducing the checks

Run from cybrvybe-isla on Windows with the desktop closed. Each run acquires its own GPU lease, checks renderer isolation and yields to a foreground session. Use one at a time. These scripts write to private run directories. An unchanged host needs no publication. The observer adds a session registration for Sponza and records the settings buffer and referenced materials on frame 64. The coverage host is separate. Its atomic counters change GPU timings, so those timings are excluded from performance comparisons.

```powershell
python scripts/audit_scene_integration.py build
python scripts/audit_scene_integration.py build --probe
python scripts/audit_scene_integration.py controlbuild
python scripts/audit_sponza_orbit.py current historical historical current long timestamps
foreach ($mode in 'sponza','sponza58','sponza3','sponzawide','sponzawide3','sponzawidenosleep','sponzawideold','play','isla','control','controlwind') {
    python scripts/audit_scene_integration.py $mode
}
python scripts/audit_scene_integration.py isla58 --probe --frames 120
python scripts/audit_scene_integration.py isla --probe --frames 80
python scripts/audit_scene_integration.py play --probe --frames 100
python scripts/audit_scene_integration.py sponza58 --probe --frames 100
python scripts/audit_scene_integration.py sponzagi --frames 92
python scripts/audit_scene_integration.py sponzawidegi --frames 92
```

Use [the report script](../scripts/report_scene_integration.py) with the successful private session directories as positional arguments. It checks executable and screenshot digests, frame totals, lease receipts, actual passes and independently recomputed FPS to within rounding (0.0051 FPS). It writes [summary data](../out/integration-audit/summary.json), per-run material CSVs, JSON and reduced previews. Run the texture scan after rendering. The Windows samples were collected with [a read-only monitor](../out/memoryAudit.ps1) and matched to process IDs in receipts. Tests did not collect Nsight occupancy, register spilling or memory page faults. They cannot attribute driver internals.

## Closed-book exercise

Trace a launch from scene material import to the screen. Explain why a 58% command can still select DLAA, why a failed request brings back GI resampling, why a wind-only scene can rebuild more frequently than the avatar version, and how a run can show a GPU-equivalent 108 FPS without demonstrating 108 presents per second. Which changes would you test first while retaining the authored surface detail?

[Separate answer key](scene-integration-answers.md)
