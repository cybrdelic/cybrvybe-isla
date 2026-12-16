# Isla Vista Play performance

The desktop shortcut targets the real Vulkan game at preset 32. A ready host keeps its avatar, camera, scene, pipelines and device in memory for up to 30 minutes after a clean close. An activation wakes rendering and input. A private session has its own Windows events. It cannot create a desktop restore request.

## Where the time went

The installed block pack is 3,392 MiB and contains 44,645,039 triangles. The renderer uploads 831 MiB of street textures and builds 3,236 acceleration structures after processing the vegetation. All 19 pipelines came from cache in the original comparisons. Two later misses after shader changes are detailed below. Cold launches still have to read the scene, initialize the driver and DLSS, prepare geometry and upload textures.

Previously the renderer joined NGX discovery before starting the scene upload and allocated full-size targets before switching to Play. The new ordering joins discovery after upload, before the first feature query or teardown. The initial allocation uses the same 58% scale as the first Play frame. The street exporter already compacts indexed geometry. Reading an authored v1 street pack now skips a second compaction pass. Other import paths keep their migration checks.

During Play, repeated lookups of the component type for every entity cost more CPU time than any one rendering pass. The renderer and physics now resolve component storage once per traversal. Wind and instance preparation can run on the CPU while the previous GPU frame finishes. No mapped GPU buffer is written until the fence signals. Version checks discard stale staging and vertex addresses are patched after skinning and foliage refits. All game geometry, lighting passes and the existing reconstruction scale remain in use.

A 384-mesh upload batch was tried against the existing 64. Scene GPU synchronization took 7.45 s in the larger batch run versus 3.69 s in the comparison. That run also changed startup overlap and system load varied. There was no demonstrated benefit, so the 64-mesh limit remains.

## Reproducible measurements

Windows, RTX 4060 Laptop GPU with 8 GiB, preset 32, real-time path tracing and DLSS Ray Reconstruction at 742 × 556 internal, 1280 × 960 output. The profiler measures consecutive successful Vulkan presentation calls with an unclamped monotonic clock. These are application frame intervals. They do not measure the instant the panel scans out the frame. GPU queries describe the preceding completed submission and can overlap CPU work.

Run from the project directory with the standard shared queue. Use distinct names for each run.

```powershell
python scripts/studio_agent.py --name old --profile baseline --walk --frames 144
python scripts/studio_agent.py --name new --profile play --walk --frames 144
python scripts/studio_agent.py --name interp --profile play --walk --frame-gen --frames 144
python scripts/check_play_startup.py
python scripts/check_navigation_publish.py
python scripts/check_studio_queue.py
python scripts/check_publish.py
```

Each private profile stores a frame, log, raw intervals and a JSON summary in its own directory under `out/agents`. Pass those directory paths as arguments to `python scripts/compare_street_profiles.py` to independently recompute FPS and compare stationary frames. Run with `--avatar` in place of `--walk` for the fixed camera. The first 20 presents are excluded for runs of at least 80 frames. FPS is the frame count divided by elapsed time. The 95th percentile uses nearest rank. The baseline flag selects the original CPU traversal and serial startup ordering in the instrumented executable. Both paths share the same scene, cache, renderer and current gameplay code.

## Earlier comparisons

| Private run | Workload | FPS | Median ms | 95th percentile ms | Collection ms |
| --- | --- | ---: | ---: | ---: | ---: |
| ivfinal1-cd6aa67b26 | 120 frames, baseline walk | 19.64 | 46.61 | 64.09 | 17.97 |
| ivfinal0-c8e7b7a114 | 120 frames, optimized walk | 28.07 | 31.64 | 57.06 | 7.67 |
| ivfinal2-bd2e5e276f | 120 frames, optimized walk | 36.82 | 25.09 | 34.79 | 6.03 |
| ivfinal4-5c1050cffb | 76 frames, baseline stationary | 14.17 | 66.97 | 97.97 | 33.87 |
| ivfinal3-9e0f49e52e | 76 frames, optimized stationary | 34.09 | 26.81 | 47.15 | 6.77 |

These trials used host 46580cdada before the collision preparation change. Equal frame counts cover different distances because movement uses elapsed time. The stationary pair used exactly the same camera at (88.94, 2.17, 31.61). Mean absolute RGB differences were 3.31, 2.86 and 2.88 on a 0–255 scale. Moving vegetation, exposure history and stochastic lighting prevent an exact pixel match. The [baseline](../out/agents/ivfinal4-5c1050cffb/review.jpg) and [optimized](../out/agents/ivfinal3-9e0f49e52e/review.jpg) frames show the same street and lighting. The [walking frame](../out/agents/ivfinal2-bd2e5e276f/review.jpg) shows third person. PNG exports precede the HUD pass.

## Standby recovery

When a parked desktop yields to an offline job or upgrade, it writes a restore request. After release, one coordinator waits for six quiet seconds and verifies that the desktop is free. An active host is left alone. A queued GPU job gets priority. A normal quit, a private session or an expired standby does not request a new host. The request expires after 30 minutes. The tests cover the queue, expiration and restore decisions using isolated fixtures.


## Follow-up trials and limits

A second 144-frame set used the same executable (65162aede4) for the old and new traversal paths. After the first 20 iterations, the three walks produced 37.01 FPS (ivtrace0), 19.52 FPS (ivtrace1 baseline) and 36.97 FPS (ivtrace2). Median instance collection went from 16.84 ms to 5.54 and 5.52 ms. Median path tracing cost 8.7–9.7 ms. Fresh process startup varied from 11.36 to 13.25 seconds. The companion wake test reported 109.3, 96.1, 104.8 and 141.3 ms to a resumed Play frame. These timings exclude the Windows shell. The session check asserts avatar motion between reopens.

The 4 million triangle preparation budget left a first-use collision load of 69.27 ms inside a 90.04 ms frame on the first walk. The second walk with preparation hit 82.48 ms of loading in a 111.11 ms frame. Misses are tracked on the calling thread. Pair the previousBvh column with the preceding frame's avatar time. Increasing the limit alone did not help under load. The 1.5 s cutoff fired after only 14–19 meshes, while uploads continued for up to 16 seconds. The 12 million trial stops starting new meshes once GPU upload completes, with ceilings of 512 meshes and 12 million triangles intersecting the spawn corridor. The in-progress mesh must finish before physics starts. The implementation uses the normal collision structures, keeps them in host memory and still resolves misses on demand. This trades some host memory for fewer stalls.

Machine load varied dramatically. With the same host (238d8412a1), ivlast0 and ivlast1 fell to 10.99 and 3.84 FPS respectively. Their median GPU path trace times were 10.5 and 12.5 ms, while CPU refit rose from 17.3 to 45.0 ms. Free physical memory readings during this period fell from 2.32 GB to 0.46 GB out of 16.87 GB. Those are system-wide observations. They do not prove which background work or device caused the slowdown. The fully loaded first launch reached 80.1 seconds. The preloaded host is therefore important even with the shader cache populated.

## Scheduling under pressure

In the 80.1 second run the pack read took 19.6 s, GPU synchronization 45.7 s and pipeline reload 1.75 s with 19 no-compile creations. Startup work overlaps. The four reopens took 461.0, 295.1, 351.5 and 392.4 ms. The older publisher ran compiler workers concurrently with that session. Full Studio builds now take the two queue resources together on systems up to 16 GiB or with less than 6 GiB available. These are conservative scheduling thresholds based on the 3.3 GiB pack plus staging and compiler memory. They can increase the wait for a rebuild. Below 2 GiB available, Ninja runs one worker. Private snapshots and checks keep their independent reservation. Direct desktop use stays under the user's control. Queue tests verify the decision boundaries, combined ownership and shader priming without acquiring a lock twice. Other programs outside the queue can still cause contention.

## Earlier shortcut and interpolation check

On host 7164ed40f5, two 112-frame walks at the same preset and resolution excluded 20 warm-up frames each. The profiler measures successful application presentations. It counts a generated pair only when both Vulkan calls returned successfully. The independent check in compare_street_profiles.py verifies rates to 0.0051 FPS (two-decimal rounding) and split intervals within each measured iteration (0.0002 ms rounding allowance).

| Run | Real FPS | Presentations/s | Median real frame ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| [ivpair0, generation off](../out/agents/ivpair0-777914931f/result.json) | 35.15 | 35.15 | 24.94 | 39.40 |
| [ivpair1, DLSS 2×](../out/agents/ivpair1-1afa5b79e7/result.json) | 15.41 | 30.83 | 63.58 | 86.02 |

The second run produced 92 successful pairs. Median gaps between returns were 22.68 and 40.41 ms. The generation pass took 2.58 ms on the GPU. The submission path spent 23.18 ms including the extra wait and presentation. Workload and CPU times also varied. A pair of consecutive submissions cannot establish what the display actually showed. Keep generation off by default. The [third-person capture](../out/agents/ivpair0-777914931f/review.jpg) shows the current view. Two remaining collision loads of 147.46 and 48.61 ms occurred despite preparing 56 meshes. These misses still need work.

After shader edits, two of 19 pipelines missed twice. Reloads took 47.53 and 47.05 seconds. In that test a completed private session could retain one donor capped at 192 MiB in out/agents. Reuse requires the same shader digest, matching Vulkan device and driver header, and a newer, at least equally large blob. The publisher and private copies recheck the source before replacement. Invalid donors are optional and skipped. The [actual shortcut log](../out/ivpair-shortcut.log) shows a 52.2 MiB donor, 19 no-compile creations, a 1.60 second reload, a 6.37 second pack read and 7.65 seconds in GPU synchronization. The first playable frame took 15.82 seconds from a fresh host and Play entered standby. Cached binaries can still require compilation on new edits and driver changes.

## Street camera, collisions and 2× output

These checks used the same Play preset, reconstruction, output and device described above, with the real SDR game HUD composited into the last frame. The shader files changed between some runs as other agents worked. Use results from matching builds and avoid attributing the entire change in FPS to one edit. The scripted walk holds forward for a frame count, so slower runs may see a different part of the block.

The first shoulder run on 3ca19886c3 took 267.34 s to return a playable frame after shader edits. Three pipeline misses took 254.63 s together with the hits. The slowest individual job was 237.21 s. Private caches now retain four shader digests alongside the legacy donor with the same device, validation and size checks. On a subsequent build check all 19 pipelines loaded in 1.58 s. This reduces repeated compilation for alternating shader sets. An unseen shader can still require a full build. The [shoulder test](../out/agents/ivShoulder-8185af8637/result.json) measured 38.14 real FPS across 53 frames after 17 warm-up frames.

Collision preparation now prioritizes a narrow strip along the first 14 m of the walk, then widens it. The cap is 17 million triangles. The old 56-mesh preparation left a 1.48 s collision miss on ivPlay. The [new walk](../out/agents/ivSmooth-db89697c8e/result.json) prepared 88 meshes and 15,016,813 triangles in 2.92 s during upload. No additional collision building was recorded in the 91 measured frame intervals with a following sample. New areas can still miss. More resident collision data uses additional RAM.

The instance collector retains scratch buffers and distributes disjoint ranges across workers. Dynamic mesh acceleration updates share a batch. The MSVC collection check compared 25,731 synthetic instances after 8 warm-ups over 60 iterations. Median serial time was 10.33 ms and parallel time 7.93 ms with identical bytes. These are component timings. In the actual walk on 98064b6b34, the median instance assembly was 6.76 ms, refit 7.21 ms and avatar update 7.68 ms. Timed GPU passes alone spanned 16.63 to 23.63 ms, with median 18.20 ms. All 92 measured frames exceeded the 10 ms budget. The profiler totals each row's timestamp intervals including repeated bloom passes. CPU and GPU work overlap.

The paired renderer now submits the second image with its own command buffer and acquisition semaphore. The queue fence retires both submissions. An interrupted pair retires the first submission before reuse. FIFO keeps visible pairs ordered. Two hidden FIFO runs hit roughly 1.1 s per frame. On ivPairFG the median combined fence and acquire time was 1,101 ms while DLSS generation took 3.35 ms. The follow-up build reports the two waits separately and requests MAILBOX while hidden, switching to FIFO when visible. A hidden surface can drop frames. The application can verify submissions and rendered pixels but cannot prove display pacing.

### Repeat on ad0a86b5e3

Both sessions ran 112 frames with the first 20 excluded. Camera 32 used the same Play settings, with the same hidden-window policy. DLSS generation was the only requested toggle. The host was updated afterward for foot support. The table describes the measured host.

| Hidden private run | First playable frame, s | Real FPS | Successful presentations/s | Frame median / p95, ms | Median GPU passes, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Off](../out/agents/ivCalm-ac87305d6e/result.json) | 18.97 | 22.50 | 22.50 | 42.59 / 69.54 | 18.83 |
| [2×](../out/agents/ivCalmFG-b1e0a71697/result.json) | 14.15 | 29.32 | 58.63 | 33.01 / 45.17 | 22.05 |

The second session had all 92 pairs. Median generation cost was 2.70 ms. Fence wait and acquisition medians were 2.317 ms and 0.017 ms. The two gaps between application returns were 32.682 ms and 0.142 ms. [The composed HUD](../out/agents/ivCalmFG-b1e0a71697/review.jpg) shows a rolling real-frame rate with a separate generation label. Neither session saw further collision loading across 91 observable intervals. CPU work varied. Collection took a median 6.00 ms with generation off and 4.08 ms with generation on. The two runs cannot establish a causal increase in real FPS. Neither meets 100 real FPS. Generation remains off by default.

Run `python scripts/compare_street_profiles.py out/agents/ivCalm-ac87305d6e out/agents/ivCalmFG-b1e0a71697` to verify measurements and produce the previews. Running `scripts/compare_play_intervals.py` with the same paths compares 600–2350 ms of both walks. That window measured 26.89 and 30.01 real FPS over 47 and 52 frames respectively. Use `--profile play --hud --walk --frames 112` with distinct session names to reproduce and add `--frame-gen` for the second run.

## Closed-book check

1. Trace a shortcut activation from an empty machine and a parked game. Why can 19 pipeline hits still leave a long wait?
2. Which scene work can run before the GPU fence, and what must stay after it? What happens if the geometry changes?
3. Compute the application FPS for 100 frames in 3 seconds. Explain why a simulation step capped at 100 ms can mislead.
4. What happens after an offline renderer takes over a parked desktop? How does a deliberate exit differ?
5. How would you check whether a long avatar update came from collision loading?
6. What does one generated frame per simulation update change about the measured rates?

[Separate answer key](street-performance-answers.md)
