# Isla Vista gameplay and agent sessions

The desktop owns the normal Windows events, camera and input. A private test gets its own event names, output folder, settings and log. It must render real game frames, leave the desktop alone, and hand the GPU to the next job even when it fails. The earlier navigation window is disabled by default.

## Working in parallel

Run these commands from the project directory.

In the shortcut's Scene panel, **Allow agent rendering** controls both private GPU jobs and shared requests. It starts off. Expand the status directly below it to see which processes still own memory. See [shared camera controls and profiling](shared-views.md) for standby behavior.

| Purpose | Command |
| --- | --- |
| See workers, waiters and elapsed time | `python scripts/studio_agent.py --status` |
| Run third-person movement in a private window | `python scripts/studio_agent.py --name movement --walk` |
| Verify private gameplay inputs | `python scripts/studio_agent.py --name actions --actions --frames 210` |
| Request a [shared camera](shared-views.md) | `python scripts/studio_agent.py --name west --preset 29 --samples 24` |
| Check private realtime presentation | `python scripts/studio_agent.py --name west --renderer private --preset 29` |
| Try shader edits privately | `python scripts/studio_agent.py --name light --working-shaders` |
| Publish a verified shader revision | `python src/scene/isla_vista/publish_studio.py --shaders` |
| Publish native changes | `python src/scene/isla_vista/publish_studio.py` |

Each private run snapshots the published executable, DLLs and shaders under the publisher lock. It releases that lock before queuing for the GPU. The process uses a separate working directory, a random session ID and the current growth export. It reads live assets and gameplay rules from the shared checkout, so the source tree is still shared. The launcher tests that an unrelated session ID cannot see its process. It saves a log, a receipt with the executable and frame digests, and a PNG in `out/agents/<task>-<id>`. Automated walking injects a forward input only in an unfocused hidden check. Normal input stays with the desktop.

The job queue uses one ticket per request. Jobs requesting the same resource are admitted in order. Jobs needing both publishing and the GPU reserve both together. The existing Windows byte locks still exclude older clients. A process owns a byte lock on its ticket for its entire lifetime. If an agent exits abnormally, Windows releases that lock and the next scan drops the stale ticket. Ordinary file edits are outside the queue. Use separate files or review overlapping changes together.

## Play startup

A normal idle publication prepares an actual hidden game at preset 32 once the GPU becomes available. Existing sessions keep their camera and mode. Closing a clean street in Play pauses rendering and haptics and retains the character, scene and Vulkan objects for up to 30 minutes. Reopening resumes input and rendering. This consumes RAM and video memory. Shift-close exits completely. Setting `CYBRVYBE_DISABLE_STANDBY=1` disables retention. A host replacement or offline render may release a parked session. After an exit, reboot or expiry, a new process still needs to initialize the renderer and load the street. There is no login service.

An offline job can supply compiled pipelines to another build when shader sources and the Vulkan device cache header match. The publisher copies the finished cache atomically. The renderer retains usable caches larger than the former 48 MiB cap. A live reload merges new cache contents before creating pipelines. On supporting drivers the first creation attempt forbids compilation. The resulting handle is used immediately on success. A real cache miss retries with compilation enabled. The startup log separately reports those counts. New shader edits or a new driver can require compilation. The street pack helper only links an existing pack when the authored geometry file and all referenced inputs are identical files with compatible timestamps. The normal loader validates the pack header.

## Evidence

Windows, Intel i7-13620H, 16 GB RAM, RTX 4060 Laptop, MSVC build-fast. The Play harness uses the growth export, 1280 × 960, camera 32, DLSS RR and normal walking scale 0.58. Timing starts before invoking the shortcut executable with the game arguments. The end point is a returned game frame with an active avatar recorded in the log, polled every 5 ms. It excludes desktop shell animation and physical display scanout. Private movement tests use synthetic input, not a physical controller.

| Workload | Observations |
| --- | --- |
| Previous launch during shader edits | 81.14 s for the pipeline stage, 87.70 s to the first full frame |
| First isolated Play check | 19/19 creations without compilation in 2.83 s. Process to Play 39.20 s. Four warm launches in 309, 181, 164 and 252 ms |
| Concurrent sky edit before live cache merge | Initial 19 pipelines in 1.43 s. The separate edit took 67.59 s with two driver compiles before the first frame |
| Replayed sky edit on the new host | 6 updated pipelines in 1.85 s with zero compiles. Initial full preparation 46.38 s. Four warm launches in 181, 187, 234 and 246 ms |
| Final desktop preparation | 19/19 pipelines without compilation in 0.746 s. Cooked scene import 9.80 s. GPU sync 9.45 s. First Play frame at 27.34 s, then parked. |
| Private movement run | 22 frames at 768 × 576. The unrelated ID probe returned no session. The game completed in 22.59 s excluding time in the queue. |

The private game ran after a separate street render and the sky replay. It left the queue before desktop preparation. The tests used the same installed host. See the [private frame](../out/agents/movement-ef446ec03c/frame.png), [private receipt](../out/agents/movement-ef446ec03c/result.json) and [desktop readiness log](../out/desktop-ready.log).

The replay uses the two saved local shader revisions in a private shader directory. Only the sky source differs. The host started with the earlier cache. It then imported the newer compatible cache during reload. The street export changed between runs and background workload varied. These observations do not guarantee constant launch time. Two low-priority headless probes with the same cache took 61.34 and 1.05 s for pipeline creation despite no compiles. Scheduling and memory pressure are possible contributors. Only reusing the running process avoids driver initialization entirely.

Run `python scripts/check_play_startup.py` for the Play test. Add `--replay-sky` when the light1 and light2 study folders are present. The test checks one initial 19-pipeline load and one street import, 4 wakeups with a live character and more than 10 cm of movement. That exceeds logging precision and normal idle jitter. Compare the engine output with the independent process timer. Run `python scripts/check_studio_queue.py`, `python scripts/check_publish.py` and `python scripts/check_navigation_publish.py` for queue, stale edit and warm-up checks.

[Original launch](../out/quick-launch.log) · [First Play run](../out/play-startup.log) · [Overlap](../out/overlapping-sky.log) · [Replay](../out/replay-game.log) · [Driver checks](../out/replay-session.log) · [Game frame](../out/game-review.jpg) · [Queue tests](../out/queue-check.log)

## Closed-book exercise

A street render is running while two agents want to test different cameras and a third changes the sky shader. Trace the copies, event IDs, resource reservations, cache checks and frame handoff. What happens if a waiting process crashes, a driver rejects a binary, or the user opens a paused game?

[Answer key](game-sessions-answers.md)
