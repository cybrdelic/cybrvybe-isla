# Isla Vista gameplay after the street optimizations

13 December 2026 · Windows Vulkan Release · i7-13620H · 16 GB RAM · RTX 4060 Laptop 8 GB

The published shortcut host `af45ad1124` delivered **49.63 and 50.66 real FPS** on two short walks. A longer walk into the vegetation and up to the building delivered **40.31 FPS**. The fastest observed sum of GPU passes was 14.26 ms. The target requires the entire frame every 10 ms.

## Gameplay evidence

The private launcher copied the published Play host and shaders, with Studio closed. Each receipt recorded one renderer PID and zero generated pairs. The three new walks recorded 916 process inventory checks. Polling can miss very short processes. All walks used the growth pack with 55,545,095 triangles, preset 32, third person, forward input, 742 × 556 to 1280 × 960, DLSS Ray Reconstruction Balanced preset E, and the existing material, path count, bounce, lighting and reconstruction settings.

| Receipt | Samples | Real FPS | Median / p95 frame ms | Median GPU passes ms | Diffuse GI ms | First frame s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Before](../out/agents/streetStock-bab5e03913/result.json) | 160 | 21.45 | 39.74 / 78.59 | 16.65 | 8.78 | 24.41 |
| [Walk A](../out/agents/streetFinalPerf-0e530d4694/result.json) | 160 | 49.63 | 20.00 / 23.39 | 16.66 | 8.21 | 22.62 |
| [Walk B](../out/agents/streetFinalPerf-ee8a1b511f/result.json) | 160 | 50.66 | 19.40 / 22.54 | 16.86 | 8.31 | 37.14 |
| [Extended walk](../out/agents/streetFinalPerf-cd46557c01/result.json) | 400 | 40.31 | 24.38 / 34.57 | 18.83 | 10.72 | 15.77 |

[Before diagnosis](street-cpu-rt.md) · [Play capture A](../out/agents/streetFinalPerf-0e530d4694/review.jpg) · [B](../out/agents/streetFinalPerf-ee8a1b511f/review.jpg) · [Extended](../out/agents/streetFinalPerf-cd46557c01/review.jpg)

Each measurement discards 20 warmup frames. FPS uses elapsed time across the remaining frames. Frame p95 uses nearest rank. Sums use per-frame values before taking medians. Fixed frame counts cover different distances because motion follows elapsed time. The walks compare real gameplay at different endpoints and system loads. Only the stationary shader comparison below fixes the camera. Startup varied widely even with a warm pipeline cache. Walk B spent 16.15 s loading the pack and 19.34 s in upload. These runs do not establish a startup improvement.

## Where time went

| Median ms | Before | Walk A | Walk B | Extended |
| --- | ---: | ---: | ---: | ---: |
| World + avatar + animation | 14.27 | 1.97 | 1.98 | 4.91 |
| Wind | 6.67 | 0.63 | 0.62 | 1.99 |
| CPU dynamic mesh update and refit recording | 8.32 | 0.14 | 0.15 | 0.27 |
| GPU passes excluding diffuse GI | 7.47 | 8.45 | 8.55 | 8.19 |

None of the 720 new frames fit the 10 ms budget even before the GPU costs of deformation, acceleration structures, blit and UI. The recorded passes outside diffuse GI leave only about 1.45–1.81 ms for those costs and diffuse GI together. CPU work overlaps GPU execution. Fence waits are a symptom of that overlap and cannot be added to the GPU time. The approach needs savings across multiple GPU passes to reach 100 FPS.

In 193 extended-walk frames with at least 47 MB of avoided vertex uploads, medians were 25.78 ms per frame, 7.10 ms simulation, 2.79 ms wind, 19.92 ms GPU passes and 11.34 ms diffuse GI. The worst frame (profile line 394) took 82.15 ms including 46.33 ms avatar work, 11.29 ms wind, 10.17 ms instance collection and 10.59 ms recording. The following row reported zero collision tree load time for that frame. Other CPU costs spiked together. The trace alone cannot distinguish scheduling stalls from work inside those functions.

### Extended diagnostic walk

A separate [instrumented build](../out/agents/streetDetail-614af827bf/detail.json) used the same published objects with private timing probes and a [verified Play capture](../out/agents/streetDetail-614af827bf/review.jpg). Its [receipt](../out/agents/streetDetail-614af827bf/result.json) shows one renderer across 341 checks. This repeat ran at 39.55 FPS with 34.75 ms p95 over 400 samples. It is excluded from the published-host totals.

- The GPU interval from deformation and geometry updates through final blit and UI was 20.38 ms at the median and 14.79 ms at minimum. It excludes scanout and time between submissions. Deformation plus bottom-level updates took 1.12 ms and top-level updates took 0.07 ms. The CPU recorded zero full vertex stream copies on every sampled frame.
- Median diffuse GI was 10.88 ms. The per-frame residual after subtracting GI had a median of 8.95 ms and reached 10 ms on 35 frames. Other large passes were reconstruction at 2.75 ms, primary visibility at 1.53 ms, direct lighting at 1.53 ms and specular at 1.51 ms. Reducing GI alone would leave only 1.05 ms for it at the median residual, with no margin for presentation or stalls.
- Motion collision callbacks took a median 2.87 ms within 4.00 ms avatar time. Hair and skin preparation took 0.011 and 0.017 ms on the CPU. On the 17 frames longer than 36 ms, median callbacks took 10.54 ms within 10.96 ms avatar time. In this repeat's slowest frame, 263 callbacks took 20.92 ms out of 58.35 ms total. The durations include any waiting or preemption. This identifies the expensive region on the repeat, without assigning an exact cause to the earlier 82.15 ms outlier.

## Changes and correctness checks

- [Physics](../src/physics/physics.cpp) compares 64-entry blocks of transforms and saved previous matrices. It repairs edited destinations, recomputes changed blocks and falls back to direct lookup for sparse or reordered pools. A read-only Windows mapping keeps the original tree layout. During upload, route prefetch can cover mapped trees beyond the old heap budget. Invalid or missing mappings use the original loader or builder. The final walks prepared 90 meshes and 25,916,869 triangles, up from 63 and 16,999,998 in the earlier detailed walk. [Byte checks](collision-cache-check.md) covered ordering changes and the 2,360,004-triangle garden wall. The largest recorded tree miss fell from 342.51 ms to zero in both short walks and 5.14 ms on the extended walk. The counter trails by one frame, so it excludes the last submission. Cold pages and off-route builds can still stall.
- [Compute deformation](../shaders/deform.comp) keeps the original vertex density. The CPU supplies 16 bytes of rotation data per 85-vertex palm blade, hair cage state and a skinning palette. Bind data and weights stay resident. The [character path](../shaders/character_deform.glsl) preserves dual-quaternion and linear blend skinning and shirt motion. The [GPU update](../src/gpu/vk_accel.cpp) alternates current and previous buffers, resets both on discontinuities and makes compute writes visible before acceleration updates and shader reads. CPU deformation remains available via `CYBRVYBE_CPU_DEFORM`. Dense extended-walk frames sent a median 139,392 input bytes in place of 54,285,440 vertex bytes, excluding initialization.
- [CPU reference tests](../out/skin-agent/README.md) compared 60,000 character vertices to the old path. A [separate GPU readback](../out/agents/deformCheck-ce29f901ff/game.log) checked the deformation implementation before the final instance upload optimization. Across 179 fences it sampled all 16 components of 123,501 palm, 11,399 hair and 45,973 skin vertices. Maximum absolute component errors were 7.63e-6, 1.20e-7 and 6.26e-7 against limits of 2e-5, 2e-6 and 5e-6. The limits allow FP32 rounding in chained rotations, cage interpolation and quaternion blending. Readback was disabled for all performance runs.
- Instance uploads compare 32-slot blocks and invalidate on topology changes or buffer replacement. The serial CPU reference matched the resulting bytes. Typical metadata uploads fell from 4,531,648 to 848,320 bytes and top-level instance uploads from 1,647,872 to 308,480 bytes. Median CPU work after the fence fell from 2.92 and 2.66 ms in the two intermediate walks to 1.50 and 1.65 ms in the final short walks. The intermediate walks recorded 46.99 and 47.89 FPS. The intermediate extended walk recorded 41.81 FPS with 29.69 ms p95. The final extended result is slower, leaving the benefit in dense scenes inconclusive.

## Diffuse lighting comparison

[Sun visibility](../shaders/subpath_diffuse.glsl) shares the two-sided shadow query site and keeps the second test when the front is blocked and both sides apply. [Path selection](../shaders/pathtrace_gi_body.glsl) drops unreachable work. The branch check exercised 16,000 combinations. A private comparison on host `2eb7025a52` used the same stationary camera at (88.9400, 2.1700, 31.6100) with 120 frames per run including 20 warmup frames.

| Order | Original A | Revised B | Revised B | Original A |
| --- | ---: | ---: | ---: | ---: |
| Median GI ms | [8.358](../out/agents/sunBefore-387bfff1e1/result.json) | [7.948](../out/agents/sunAfter-78cfd28ddc/result.json) | [8.031](../out/agents/sunAfter-199cedaa83/result.json) | [8.314](../out/agents/sunBefore-1e3f4d226e/result.json) |

The mean of the revised medians was 4.2% lower. Mean absolute RGB differences between paired captures were 1.38 and 1.29 levels out of 255. Repeats within one shader version differed by 0.75 and 0.90. The captures retained the avatar, foliage, surface detail and shadows on visual inspection. Animation and temporal reconstruction histories varied. This check cannot establish pixel identity or exclude subtle temporal artifacts.

## Reproduce

From `cybrvybe-isla` with Studio fully closed, run the GPU commands individually. The private launcher checks isolation each time. The CPU and offline checks use the existing local artifacts.

```powershell
python scripts/check_collision_cache.py
python scripts/check_instance_collection.py
python scripts/studio_agent.py --name streetFinalPerf --walk --preset 32 --frames 180 --profile play --solo-profile
python scripts/studio_agent.py --name streetFinalPerf --walk --preset 32 --frames 180 --profile play --solo-profile
python scripts/studio_agent.py --name streetFinalPerf --walk --preset 32 --frames 420 --profile play --solo-profile
python scripts/profile_street_detail.py --build --frames 420 --run 1
$walks = @('out/agents/streetFinalPerf-0e530d4694','out/agents/streetFinalPerf-ee8a1b511f','out/agents/streetFinalPerf-cd46557c01')
python scripts/compare_street_profiles.py @walks
python scripts/report_street_detail.py @walks
python scripts/check_street_compute.py --vertices out/agents/deformCheck-ce29f901ff @walks
```

For fresh evidence, substitute the new output directories. A private walk with `CYBRVYBE_VERIFY_DEFORM=1` produces the readback log for `--vertices`. Unset the variable before timing. The local lighting comparison uses [the original shader copies](../out/street-detail/source-baseline/), [the paired runs](../out/pair-gi.py) and [the image comparison](../out/compare-sun.py).

## Closed-book exercise

A character teleports into dense foliage beside an uncached wall and stops. Trace the previous transform, vertex history, GPU synchronization, collision fallback and submission. If all CPU work takes 3 ms and the GPU passes total 16.66 ms, can this meet 100 real FPS? What would you measure next?

<details>
<summary>Answer key</summary>

A changed transform block is recomputed. A stale previous matrix is repaired even if the source stayed still. The discontinuity resets both vertex histories. Normal updates alternate buffers and upload compact inputs. A compute barrier makes the new vertices visible before the acceleration refit and shading. The wall lookup can open an exact mapped tree, fall back to the heap reader or synchronously build a missing tree. Dirty instance blocks update metadata and top-level acceleration inputs. CPU and GPU work can overlap, but 16.66 ms of GPU passes already exceeds the 10 ms budget. Measure the full GPU interval, GI continuation and other pass costs at matched camera positions, plus motion query times and page faults on the wall approach.

</details>
