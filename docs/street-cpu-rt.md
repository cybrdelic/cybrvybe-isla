# Isla Vista street frame diagnosis

See [the published optimizations and follow-up profiles](street-compute-results.md) for the newer measurements.

13 December 2026 · Core i7-13620H · 16 GB RAM · RTX 4060 Laptop 8 GB · Vulkan Release

The installed game delivered **21.45 real FPS** in this walk. A 100 FPS target requires a frame every 10 ms. CPU simulation alone took 14.27 ms at the median, before wind, staging or submission. The summed GPU passes took 16.65 ms. CPU and GPU overlap, so adding these intervals would overstate frame time.

## Workload and evidence

Private preset 32, growth scene, third person, forward input, DLSS Ray Reconstruction Balanced preset E, 742 × 556 to 1280 × 960, no generated frames. Each walk presented 180 frames. Drop the first 20, then compute FPS from elapsed time across the remaining 160. Frame p95 uses nearest rank. Medians are calculated on per-frame totals. The scene had 55,545,095 cooked triangles and 25,733 entities before the avatar. The older [solo traces](renderer-priority.md) had 44,645,039 triangles. These are different workloads.

| Run and saved evidence | FPS | Frame median / p95 ms | GPU passes ms | GPU interval ms | Diffuse GI ms |
|---|---:|---:|---:|---:|---:|
| [Installed 26c0884d08](../out/agents/streetStock-bab5e03913/result.json) | 21.45 | 39.74 / 78.59 | 16.65 | unmeasured | 8.78 |
| [Detail A](../out/agents/streetDetail-8d8d456550/detail.json) | 25.51 | 34.64 / 74.90 | 15.97 | 16.24 | 8.16 |
| [Detail B](../out/agents/streetDetail-b06f743654/detail.json) | 13.67 | 67.29 / 128.14 | 17.74 | 18.42 | 9.99 |
| [Detail C with mesh attribution](../out/agents/streetDetail-20d2a755bc/detail.json) | 15.03 | 63.04 / 117.29 | 16.91 | 17.32 | 8.98 |

[Installed Play capture](../out/agents/streetStock-bab5e03913/review.jpg) · [A](../out/agents/streetDetail-8d8d456550/review.jpg) · [C](../out/agents/streetDetail-20d2a755bc/review.jpg) · [C log](../out/agents/streetDetail-20d2a755bc/game.log)

Every receipt reports a closed desktop and one renderer PID. The four walks and one GI experiment recorded 1,582 inventory checks under the GPU lease. Polling can miss a short-lived process. The walks use elapsed time, so slower runs travel farther and spend more samples near the wall. Detail A and B used the same executable. Camera endpoints and machine load varied. Neither instrumentation overhead nor a change in performance relative to the old scene can be inferred from these FPS differences.

## Where the CPU time goes

All figures below come from the normal quality path. Extra timing fields are nested inside the original timers. The replay in out/street-detail was an exploratory CPU check with deferred mesh reads. Its timings are excluded.

| Detail C median per frame | Avatar meshes only, 43 frames | At least 60 additional palm meshes, 77 frames |
|---|---:|---:|
| Presented interval | 29.65 ms | 87.38 ms |
| Wind | 0.58 ms | 18.90 ms |
| Vertex payload | 14.05 MB | 56.67 MB |
| All vertex copies to mapped buffers | 4.49 ms | 25.56 ms |
| Palm copies within those copies | 0 | 18.60 ms |
| Hair copies within those copies | 3.62 ms | 4.81 ms |
| Motion collision callbacks | 0.77 ms | 7.64 ms |
| GPU bottom-level updates | 0.13 ms | 0.59 ms |

- [Palm deformation](../src/scene/isla_vista/breeze.hpp#L79) starts inside 8 m and reaches full strength inside 4 m. It updates positions, normals and tangents and dirties each blade mesh. [Dynamic upload](../src/gpu/vk_accel.cpp#L1270) then copies every vertex. In all 160 C samples, removing the counted palm bytes left exactly 14,051,200 avatar bytes. The dense group added a median 42.62 MB. A and B show the same effect. Dense wind medians were 10.66 and 18.54 ms and copy medians were 14.41 and 22.25 ms. These groups also differ in viewpoint, so the full frame gap cannot be attributed solely to palms.
- [Hair simulation](../src/gameplay/secondary_motion.hpp#L193) took 3.78 ms inside 4.26 ms of [action prop updates](../src/gameplay/character_controller.cpp#L3336) in C. The 162,019-vertex hair stream alone consumed 10.37 MB and 3.88 ms of copying. The [skinning routine](../src/scene/skeleton.cpp#L215) handled 57,531 vertices and took 3.46 ms inside 4.31 ms of animation. The camera rig took 0.009 ms.
- [Previous transforms](../src/physics/physics.cpp#L35) recomputed matrices across 25,748 transforms. This took 4.72 ms of the 4.74 ms world step in C. There were zero rigid bodies. The rigid step took 0.004 ms. [Instance collection](../src/gpu/vk_accel.cpp#L1057) separately took 0.22 ms for the prefix scan and 3.35 ms for the parallel fill. The render fence wait was 0.011 ms.
- [Collision preparation](../src/physics/physics.cpp#L420) loads intersecting meshes in scene order, up to 17 million triangles. C prepared 63 meshes totaling 16,999,998 triangles. The chip-seal stream alone took 10,888,326 triangles and 1.73 s to load from cache. Other road streams loaded before first presentation. The capped garden wall was still missing when [motion queries](../src/physics/active_ragdoll_bridge.cpp#L158) reached it. [Raycast](../src/physics/physics.cpp#L1382) calls [ensureMeshBVH](../src/physics/physics.cpp#L450) synchronously. Even a disk hit allocates vectors and reads the tree and indices. The wall had 2,360,004 triangles. Its disk path took 543.44 ms including just 0.33 ms of hashing. Frame index 72 took 584.83 ms with 550.31 ms of ray callbacks and 549.10 ms of tree misses. Courtyard sod followed at 62.27 ms. The installed trace also recorded a 342.51 ms miss without mesh identifiers. No disk vs allocation breakdown is available.

## Where the GPU time goes

The [interactive renderer](../src/renderer/renderer_frame.cpp#L1940) records geometry updates before the pass graph. Private timestamp slots 64–67 bracket bottom-level structure updates, top-level updates, then everything through the final blit and UI. Queries resolve after the next fence. The interval excludes display scanout, queuing before the first stamp and time between submissions. Subtracting all graph passes and both geometry intervals leaves 0.050–0.067 ms across the 480 detailed samples. The fastest GPU interval was 14.45 ms. Zero of 640 full-quality walk samples had a pass sum within 10 ms.

C medians were 0.39 ms for bottom-level updates, 0.07 ms for the top level, 1.46 ms for the primary buffer, 1.60 ms for direct lighting, 1.48 ms for specular, 8.98 ms for diffuse GI and 2.52 ms for reconstruction. The CPU refit interval was 12.95 ms including 12.70 ms of copies.

### Private diffuse lighting experiment

[Stationary result](../out/agents/streetGI-85cce0d0ac/detail.json) at preset 32. One temporary raygen shader alternated nine modes over 144 frames after 36 warmup frames. Each mode ran 16 times. The normal path resumed at index 180. Each result uses the preceding submission's index. The code varies [path selection](../shaders/pathtrace_gi_body.glsl#L211) and [diffuse tracing](../shaders/subpath_diffuse.glsl#L76). All numbers are GI pass medians in ms.

| Mode | Overall | First eight | Last eight |
|---|---:|---:|---:|
| Full path inside probe | 7.64 | 7.65 | 7.64 |
| Exit before indirect query | 2.14 | 2.11 | 2.19 |
| Exit after first query and hit data | 3.42 | 3.39 | 3.45 |
| Stop after first shaded bounce | 4.81 | 4.83 | 4.80 |
| Skip sun evaluation | 5.92 | 5.91 | 6.01 |
| One path per pixel | 5.20 | 5.18 | 5.22 |
| One path on shaded coastal walls and overhangs | 6.28 | 6.28 | 6.29 |
| One path on leaves | 6.85 | 6.85 | 6.88 |
| Stop after two shaded bounces | 6.90 | 6.87 | 6.93 |

Changes overlap. Later bounces include sun work and additional paths can include both. The first-hit diagnostic includes result handling. Probe branches, cache history and altered lighting affect the estimates. Other GPU passes varied from 6.59 to 6.68 ms at the median. These are diagnostic contrasts only. No settings or assets were changed in the installed game.

## Next work and invariants

1. Address hitching by cooking spatial chunks and prefetching exact collision data along likely travel paths. Keep a correct fallback for teleports and late loads. Compare first-hit distances, normals and blocked traversal against the original geometry. Increasing the triangle budget alone increases startup and memory demands.
2. Tackle sustained CPU cost by keeping palm, hair and skin vertex streams on the GPU and updating only compact simulation inputs. Preserve all geometry, motion history and the write-to-acceleration-build dependency. Recheck GPU headroom because this moves work to an already busy GPU. Track changed transforms separately, with explicit previous-state handling for creation, teleport, stopping and reactivation.
3. Target diffuse GI continuation and sun visibility. Test scheduling and reuse against matched high-sample lighting, disocclusion and moving foliage. The probe modes discard work and do not establish visual equivalence. The installed non-GI passes alone took a median 7.47 ms, leaving about 2.53 ms for GI and uncounted GPU work if those passes stay unchanged.

## Reproduce

From cybrvybe-isla with Studio fully closed and a current build-fast Release build, run each command separately. The agent queue checks isolation. The detailed build stages private instrumented source copies in out/street-detail. Source anchors intentionally fail on drift.

```powershell
python scripts/studio_agent.py --name streetStock --walk --preset 32 --frames 180 --profile play --solo-profile
python scripts/profile_street_detail.py --build --run 1
python scripts/profile_street_detail.py --gi --run 1
python scripts/compare_street_profiles.py out/agents/<run>
python scripts/report_street_detail.py out/agents/<run>
```

Use each returned directory in place of the placeholder. The comparison checks presentation count, resolution and receipt FPS to 0.0051 FPS for rounding. The detail report sums repeated GPU labels, checks nested timers and allows 0.002 ms for accumulated timestamp text rounding. The GI experiment's aggregate FPS is meaningless for gameplay.

## Closed-book exercise

Trace the first step toward the garden wall from input through collision, animation, wind, mesh upload, acceleration updates, lighting and presentation. Explain which frame reports the collision miss, which frame owns the GPU timestamps, why the refit timer is large, and whether eliminating the CPU stall alone could meet 100 FPS.

<details>
<summary>Answer key</summary>

Movement triggers motion rays. An uncached in-memory wall tree is loaded synchronously even on a disk cache hit. The next physics snapshot emits the preceding miss time. The current pose drives hair and skinning. Nearby palms deform and dirty full vertex streams. CPU copies dominate the refit timer. The GPU then updates bottom-level and top-level structures and executes lighting, reconstruction and presentation work. The next fence resolves those GPU timestamps. Removing the collision stall improves tail latency. Measured GPU passes still exceed the 10 ms target in every full-quality sample.
</details>
