# Isla Vista and the 10 ms frame budget

December 13, 2026. Windows, i7-13620H, 16 GB RAM, RTX 4060 Laptop 8 GB, driver 610.62, Vulkan. The new shortcut host is `87e939f29d99`. The previous host was `b1b6247b7bbc`. [Verified receipts](../out/street100/verified.json) include individual process checks, camera coordinates, collision preparation, warm-up, timings and relative performance.

## Why the Sponza change did little here

The [Sponza paired trials](scene-fixes.md) used the same observer with two allocation policies for 19 idle effect images. Deferring 516.15 MiB at **640×480** cut Sponza GI from 7.99 to 3.42 ms. At **742×556**, Sponza GI was 3.82 and 3.83 ms. At that same size, Isla Vista [eager](../out/agents/integrationPlay-8ee95b3125/result.json) and [deferred](../out/agents/integrationPlay-30e03714fe/result.json) measured 7.89 and 7.88 ms. There was no comparable saving even in Sponza at this size. The driver-level cause of the 640×480 sensitivity is unresolved.

Isla's Play mode already ran at 58% scale. It has 34% more internal pixels than the fast Sponza configuration, a three-bounce budget versus two, and different geometry and materials. The growth pack contains 56,798,606 triangles before the avatar. No individual difference accounts for the entire gap. The native editor startup fix addressed a separate failed reconstruction path.

## Solo Play test

Private session, preset 32, third person, 742×556 to 1280×960, Balanced Ray Reconstruction preset E. No generated frames. The first 20 returns are excluded from each 220-frame walk or 120-frame fixed view. FPS equals 1000 divided by mean time between presentation returns in ms. This does not measure scanout. GPU is the median per-frame sum of timed passes. CPU work overlaps GPU work. Each session checks for a closed desktop and a single renderer PID. The walk holds forward over elapsed time, so a stalled run travels farther.

| Run | FPS | Median / p95 ms | Timed GPU ms | GI ms | Environment and scene sync ms |
|---|---:|---:|---:|---:|---:|
| [Old cold walk](../out/agents/routeBase-65ab9240a1/result.json) | 47.86 | 18.28 / 23.79 | 16.03 | 7.66 | 0.556 |
| [Old cold repeat](../out/agents/costpreviousWalk-a1fb4f21cc/result.json) | 46.31 | 18.45 / 23.19 | 16.14 | 7.72 | 0.574 |
| [New warm walk A](../out/agents/costbaseWalk-7eada54399/result.json) | 53.30 | 18.02 / 22.55 | 15.77 | 7.56 | 0.059 |
| [New warm walk B](../out/agents/costbaseWalk-9f47815d5c/result.json) | 52.92 | 18.34 / 23.07 | 16.45 | 7.90 | 0.048 |
| [New fixed](../out/agents/costbaseFixed-1a70a297fc/result.json) | 57.51 | 17.34 / 18.04 | 15.47 | 7.92 | 0.050 |
| [New final, 320 frames](../out/agents/routeFinal-3833a9a57f/result.json) | 50.50 | 18.96 / 23.05 | 16.51 | 8.14 | 0.076 |

The old cold and new warm pairs illustrate cache persistence across launches. Most of the difference is in long frames. The two old walks spent 335 and 459 ms building collision trees during the worst frame. Both new walks mapped 58 trees, had no tree work above 5 ms, and their worst frame was under 24.2 ms. Median GPU cost barely moved. Neither warm walk recorded a GPU sum under 10 ms. Even the faster walk would need at least 5.77 ms less median GPU work plus room for submission and presentation. The two new cameras finished within 6 cm of one another.

## Variability and the longer walk

All ten walk receipts are in the [summary](../out/street100/verified.json). The first new cold run delivered 28.57 FPS. A warm repeat delivered 37.47. An old executable rerun returned 39.23. The [old](../out/agents/costpreviousWalk-df18b82dcc/profile.txt) and [new](../out/agents/costbaseWalk-5b24e96c9a/profile.txt) consecutive warm trials later fell to 11.24 and 11.37 FPS. They had 33 and 24 intervals above 100 ms respectively. The new host spent 71.07 seconds loading the cooked pack. Its worst interval took 6.84 seconds, including 3.00 seconds in events, 2.28 in avatar and 1.40 in animation. No timed GPU sum in that run exceeded 20 ms. Even [Sponza at 640×480](../out/agents/integrationSponza-810adb5d0f/result.json) suffered 29 intervals above 100 ms with 3.53 ms median GI. The next [742×556 test](../out/agents/integrationSponza58-f2fd90fc55/result.json) recovered to 93.50 FPS and 3.79 ms GI. Host stalls remain unresolved. Low available memory was observed during testing, but these timings alone cannot identify paging or scheduling as the cause. The short cold versus warm comparison cannot establish a sustained percentage improvement.

The final run verified one renderer in 233 inventory checks. The [third-person capture](../out/agents/routeFinal-3833a9a57f/review.jpg) ends against the building. It is a longer route than the 220-frame tests. After dropping 20 intervals, the maximum was 26.50 ms. The GPU ranged from 15.17 to 19.84 ms. Median GI took 8.14 ms, reconstruction 2.81, direct resampling 1.81, specular 1.54 and primary visibility 1.49. None of 300 timed frames met the GPU budget. Startup took 16.24 seconds. One 8.86 ms collision build remained near the end. The large stalls did not recur. The [200 ms process samples](../out/street100/memory.json) record elapsed seconds, available system MiB, working set MiB, private committed MiB, cumulative page faults and process CPU seconds. Peak working set was 5,517 MiB, peak private commitment was 12,404 MiB and minimum available RAM was 1,538 MiB. Page faults include soft faults. These samples cover only this last run.

## What changed

* [Collision trees](../src/physics/physics.cpp). Private sessions can have fresh temporary directories. Reuse the same mesh-keyed tree files across launches under `out/street-bvh`, honoring legacy hits and falling back to temporary storage if the directory cannot be created. Existing header checks, atomic publication and exact traversal remain. The existing key samples geometry, so an edit between samples that preserves bounds and counts can still miss invalidation. A new scene can still hitch on cache misses. This consumes additional disk space.
* [Sky sync](../src/renderer/renderer.cpp). After mesh and texture updates, skip filesystem resolution for an unchanged, loaded, matching sky and radiance mode in interactive Isla Vista. Live invalidation clears the path. Retry missing resources immediately and check for unreported deletion every 120 frames. This cuts work after the GPU fence.
* [GI history](../src/renderer/renderer_frame.cpp). Keep valid single-record descriptors while Ray Reconstruction disables ReSTIR GI. Allocate and clear both full histories before first use, rebind both sets and retain them until resize. This avoids about 50.36 MiB of buffer requests at 742×556. First use can stall. An [injected feature creation failure](../out/agents/integrationSponzaretry-2de45d73de/game.log) exercised 640×480 history creation before successful 742×556 reconstruction and a clean capture.

The [fixed reference](../out/agents/integrationPlay-30e03714fe/review.jpg) and [new image](../out/agents/costbaseFixed-1a70a297fc/review.jpg) have identical camera coordinates. Across 8-bit RGB channels the mean absolute difference was 0.77 levels, signed mean −0.025, p99 absolute 10. Two older allocation variants differed by 0.42 levels on average. Wind and temporal history advance in real time during profiling. This is a visual check, not proof of exact pixel equality. The production changes leave the shaders, resolution, samples, bounces, materials and geometry intact.

## Private experiments

The [cost probe](../out/agents/costprobeFixed-f99bd66f29/cost.json) alternates eight variants after 40 warm-up frames. Attribute GPU results to the previous submission. Each row is a median of about 20 samples. History spans variants. Rows are diagnostic and their differences cannot be added.

| Diagnostic | GI ms | Direct resampling ms |
|---|---:|---:|
| Full | 8.000 | 1.450 |
| Skip dynamic light sampling | 7.942 | 1.432 |
| Skip marine sky path | 7.508 | 1.431 |
| Skip cloud sun integration | 7.968 | 0.841 |
| Skip shadow traversal in tested helpers | 6.764 | 1.403 |
| Force opaque | 7.911 | 1.425 |
| Stop after first shaded hit | 5.361 | 1.424 |
| Stop on hit before secondary surface evaluation | 4.128 | 1.437 |

Even removing later bounces saved only 2.64 ms and changes illumination. These shortcuts are absent from the installed game. A compute GI dispatch took 9.62 ms. Explicit device preference picked the same memory types and measured 7.10 versus 7.08 ms. Host preference raised GI to 8.34 ms. A dry-scene specialization reached 6.42 ms but assumes fixed weather, lights and materials. It remains a private experiment. A larger improvement calls for reducing traversal and shading cost per ray and direct light work while retaining visibility, light transport and image detail.

## Reproduction

Run each command separately with the desktop closed. Use the returned directories as arguments to the two reporting tools. The old-host test checks its SHA-256 and stops once the publisher has rotated the backup.

```powershell
python scripts/studio_agent.py --name streetCheck --walk --preset 32 --frames 220 --profile play --solo-profile
python scripts/street100.py previous previous base --walk --frames 220
python scripts/street100.py base --frames 120
python scripts/street100.py probe --frames 202
python scripts/compare_street_profiles.py out/agents/<walk>
python scripts/report_street100.py out/agents/<walk> out/agents/<fixed>
```

## Closed-book exercise

Trace the first warm Play frame from asset preparation through presentation. Explain what changes when reconstruction fails. A 200-frame measurement averages 18.8 ms with a 15.8 ms median GPU sum. Compute real FPS and the minimum median GPU saving for 100 FPS. Explain why neither removing a collision hitch nor applying the 640×480 Sponza result demonstrates that target. [Check your answer](street100-answers.md).
