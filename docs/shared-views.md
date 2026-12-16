# Shared cameras in Isla Vista Studio

In the updated shortcut, open the Scene panel and turn on **Allow agent rendering**. This switch starts off each time Studio starts. With the palm study open, run these from separate terminals. Each camera command produces a frame.png and a result.json under its own out/agents directory.

```
python scripts/studio_agent.py --status
python scripts/studio_agent.py --name street --preset 32 --samples 24
python scripts/studio_agent.py --name canopy --preset 31 --samples 48
```

Use `--camera X Y Z TX TY TZ MM` with world coordinates for the eye and target and a focal length in millimeters. The preset provides the other lens settings. Shared views use 768 × 576 pixels, the live scene, manual exposure, reference transport and Studio's SDR curves. They average 1–256 samples in linear space. Moving objects can change between samples or strips. The first request can take longer while a worker builds the Vulkan pipeline. An active desktop dispatches one of eight horizontal strips at a time, waiting at least 25 ms after each dispatch. Parked views can sample on each event loop iteration. A strip or PNG readback can lengthen a desktop frame. The hidden proof uses two strips and a six FPS limit to check strip coverage while giving cold compilation time to finish.

Bare CLI camera requests use the shared renderer. An unavailable host fails the request. Use `--renderer private` to reproduce the prior isolated game check. Private checks still acquire the GPU lease and load their own scene. Walk, avatar, HUD, gameplay inputs, private lighting or shader variants, render comparisons and profiling use this path automatically. They need independent game or pipeline state. Programmatic callers of run() retain the private contract unless they specify renderer. The shared path has no gameplay frames, DLSS history or independent simulation clock.

## Checking that rendering stopped

Switch off **Allow agent rendering** and expand the GPU status underneath. It refreshes about once a second while the panel is visible. A queue entry can remain waiting without owning any GPU resources.

* A running private job keeps its lease until the job ends. A batch such as a panorama can contain multiple frames. Studio shows the job name and process IDs, including renderer children. A worker still reporting local GPU memory remains listed after the queue ticket ends. Processes that exit disappear on a subsequent refresh.
* A shared camera finishes its submitted strip and releases its images and pipeline. A pending shader compile finishes on its worker before cleanup. An unexpired request starts over when allowed again.
* **No agent work detected** means the monitor sees no active reservation, tracked worker or shared camera resources. The Studio total includes the scene and driver allocations. It does not have to reach zero. Unknown readings and other Studio processes are shown separately. This is a monitor for cooperating jobs on Studio's adapter. Unrelated applications and unregistered tools can still use the GPU.

Private profiles wait for the switch to be on and Studio to enter standby. The profile owns the same GPU lock as the shared camera and private jobs. Resuming Studio invalidates the measurement. This protects measurements from cooperating jobs only. CPU builds and unrelated applications can still influence timings. Existing queue and request timeouts apply.

## Ownership and failure behavior

The Studio loop advertises a session and generation after its first present. Each client atomically publishes one numeric request in that generation, identified by a random ID. Studio serves the oldest pending file, applies the pose to a copy of the camera and submits reference work on its existing queue. It copies descriptor references to the resident scene, including the texture array and TLAS. It owns two small uniform buffers and one reusable pair of images for all requests. No agent packet supplies an executable or output path.

A new request overwrites the entire average on sample one. The host publishes a PNG only after readback. The client verifies the header and records the host ID, sample count, camera and frame digest. A client timeout removes the request. A scene switch, reload or shutdown withdraws the generation. Stale requests cannot migrate into the new scene.

## Reproduce

Run `python scripts/check_studio_queue.py` in a Visual Studio Build Tools environment for a CPU-only C++ and Python coordination test. It uses a temporary gate, a mock worker and child, a real Windows file lock and a read-only query of the graphics memory API. Run `python scripts/check_navigation_publish.py` to test the publisher with mocked launches. The GPU proof below needs the switch enabled.

Run `python scripts/test_shared_view.py` for CPU-only fault tests. Run `python scripts/check_shared_views.py` to start a single bounded, hidden check host under the existing queue. It submits two concurrent views, repeats both and compares the repeats with the difference between poses. It records the first-present baseline, process memory, wall times, host binary digest, log, agent PNGs and final presented viewport under out/agents/shared-proof-*. The first pair includes shader warm-up and queueing. The repeat pair is sequential. These are end-to-end request times. Use private profiling for gameplay frame rates.

## Closed-book exercise

Two clients submit different cameras while a player is moving. Trace the work from the CLI through the GPU and back. Identify which memory scales with the number of clients, calculate the target footprint, explain how the second client avoids inheriting the first exposure or image, and predict the result of a shader reload halfway through the second request. Then explain why a private worker can still occupy VRAM after the switch turns off, and how to tell it apart from the loaded scene.

Check the [answer key](shared-views-answers.md) afterward.
