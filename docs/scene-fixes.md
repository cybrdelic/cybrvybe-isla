# Isla Vista and Sponza renderer follow-up

December 13, 2026. Shared Studio b1b6247b7bbc, RTX 4060 Laptop 8 GB, i7-13620H, driver 610.62. [Original audit](scene-integration-audit.md) and [session receipts](../out/scene-fixes/verified.json).

## Results

One private renderer per lease. Performance is the reciprocal of the mean interval between successful presentation returns after discarding 20 frames. Frame generation was off. The GPU column gives median diffuse GI time. The gameplay profiler tracks present returns, so it cannot measure display scanout. Each link includes the session ID, host hash, and timings. The desktop stayed closed. Camera 32 and the growth assets were used for Isla Vista.

| View | Internal → output | Total frames | Real FPS | GI ms |
|---|---|---:|---:|---:|
| Installed native editor [A](../out/agents/fixEditor-3d4ec6a610/result.json), [B](../out/agents/fixEditorRepeat-174c28f81a/result.json) | 1280×960 → 1280×960 | 100, 120 | 22.83, 22.89 | 22.12, 22.06 |
| Explicit 58% editor [A](../out/agents/integrationIsla58-a661478e30/result.json), [B](../out/agents/integrationIsla58-d4c72cb4ae/result.json) | 742×556 → 1280×960 | 100, 128 | 56.00, 56.57 | 7.75, 7.85 |
| Installed walk [A](../out/agents/fixWalk-a9926686ce/result.json), [B](../out/agents/fixWalkRepeat-7ff8398cec/result.json) | 742×556 → 1280×960 | 180 each | 48.00, 47.89 | 7.62, 7.59 |
| Sponza [old observer](../out/agents/integrationSponza-2752577d60/result.json) | 640×480 → 1280×960 | 128 | 75.97 | 7.90 |
| Sponza [A](../out/agents/integrationSponza-df04173d7d/result.json), [B](../out/agents/integrationSponza-88e93dcfc1/result.json) | 640×480 → 1280×960 | 100, 128 | 111.25, 111.06 | 3.42, 3.43 |
| Sponza wide [A](../out/agents/integrationSponzawide-8f913d0395/result.json), [B](../out/agents/integrationSponzawide-32e3f9bf40/result.json) | 800×450 → 1600×900 | 100, 128 | 72.23, 101.62 | 3.30, 3.66 |

The explicit-scale editor and Sponza tests used a private observer linked from publisher objects. The native editor and walk tests used the installed host directly. Wide A spent a median 6.14 ms in pacing. Its GPU time alone does not explain the slow presentation. First frame times were variable, from 11.4 to 12.2 seconds for native editor and 19.9 to 25.7 seconds for the two walk launches. Startup remains slow. The walks ended within 3 cm of each other. Both showed about 16 ms in median summed GPU passes against a 10 ms budget. No measured walk frame met that GPU budget. The previous 49–50 FPS walks were slightly faster. There is no demonstrated gameplay gain.

## Decisions and evidence

* [Scale precedence](../src/app_entry.cpp#L1837). Allocate the requested initial scale for fixed-resolution startup and apply explicit overrides after environment defaults. Retain native editor quality by default and the existing temporary Play cap. An explicit 58% request now selects Balanced. Both native runs created Ray Reconstruction with DLAA on the first attempt. The [old editor](../out/agents/integrationIsla-aa9a692aae/result.json) failed on every frame and ran at 1.57 FPS. The old failure code alone cannot prove a memory allocation failure. Compare the [original frame](../out/agents/integrationIsla-aa9a692aae/review.jpg), [new frame](../out/agents/fixEditor-3d4ec6a610/review.jpg) and [walking avatar](../out/agents/fixWalk-a9926686ce/review.jpg). The native comparison includes a change of denoiser.
* [Reconstruction recovery](../src/gpu/dlss_context.cpp#L337). An unsuccessful request uses the existing fallback. Suppress identical retries for five seconds, allow changed dimensions or upscaler modes immediately, and reset history on successful activation. The [injected failure](../out/agents/integrationSponzaretry-7d09326c7b/game.log) tests recovery after a scale change. It does not measure the delay of a persistent platform failure.
* [Effect memory](../src/renderer/renderer.cpp#L1170). The previous frame must have retired. Keep initialized 1×1 domains of the right view type, all water layers, zero density and identity fog transmission. Promote each domain independently before binding the graph. Rebind both descriptor sets and retain active history. Full sizes remain allocated after first use to avoid repeated stalls. Fog is reset on resize. The [transition test](../out/agents/integrationSponzaeffects-b59f5fff35/game.log) activated water, fog, hearth and arena in order. Their passes appeared in the trace and stopped after deactivation. First use can hitch because promotion and clearing are synchronous.
* [Wind](../src/gpu/vk_accel.cpp#L1193). Breeze contributes dynamic instance transforms. Keep the existing topology and rebuild checks. The two native runs performed 6 builds with 94 refits and 8 builds with 112 refits. Play was already dynamic. This does not assign a frame rate gain to refitting alone.

## Isolating the Sponza difference

With the old allocation policy, changing only the camera projection moved GI from 7.86 to 7.46 ms at 640×480 and from 3.88 to 3.92 ms at 800×450 after frame 64. Adding empty dispatch lanes in eight interleaved trials kept GI within 7.77–8.31 ms and 3.80–3.92 ms respectively. Neither experiment changed the production shader.

The same private executable with [full idle allocation](../out/agents/integrationSponza-a72a33e0fc/result.json) and [on-demand allocation](../out/agents/integrationSponza-1b5ff35245/result.json) measured 541,237,248 and 11,776 bytes across 19 Vulkan allocator image allocations. The difference is 516.15 MiB. This measures requested backing allocations, not physical residency. At 640×480, GI changed from 7.99 to 3.42 ms and real FPS from 73.21 to 112.64. At 742×556, [full](../out/agents/integrationSponza58-4249a42026/result.json) and [deferred](../out/agents/integrationSponza58-fb112b6080/result.json) measured 3.82 and 3.83 ms. Both used the corrected startup scale. The difference depends on configuration. GPU counters would be needed to distinguish allocation placement, cache behavior and other hardware effects.

No render quality settings, samples, materials, or shaders changed. The two matched 128-frame Sponza captures differed by 0.59 levels per RGB channel on average, with the 99th percentile at 3 on an 8-bit scale. This checks the final presented images for gross differences. It does not establish temporal equivalence or match a high-sample ground truth.

## Reproduction

Use the shared queue with Studio closed. The profile harness checks isolation on every run. Run each command from the Isla checkout. Save the console stream to a separate log per invocation for the receipt verifier.

```powershell
python scripts/studio_agent.py --name fixEditor --renderer private --preset 32 --frames 120 --profile play --solo-profile *> out/native-test.log
python scripts/studio_agent.py --name fixWalk --walk --preset 32 --frames 180 --profile play --solo-profile *> out/walk-test.log
python scripts/check_scene_fixes.py build isla58 sponza sponzawide sponzaEffects sponzaRetry --frames 128 *> out/scene-test.log
python scripts/check_scene_fixes.py sponzaEager sponza sponza58 sponza58Eager --frames 100 *> out/allocation-test.log
python scripts/check_scene_fixes.py sponzaProjectedWide sponzawideProjectedNarrow sponzaPad sponzawidePad --frames 256 *> out/projection-test.log
python scripts/report_scene_fixes.py out/native-test.log out/walk-test.log out/scene-test.log out/allocation-test.log out/projection-test.log
```

## Closed-book exercise

An editor session requests 58% at 1280×960. The first reconstruction request fails, wind moves a palm, rain starts, then the user switches to native. Trace the scale, feature state, resource and descriptor changes, acceleration structure decision and timing evidence needed to verify 100 real FPS. [Separate answer key](scene-fixes-answers.md).
