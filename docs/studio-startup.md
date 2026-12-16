# Studio startup and quick reopen

Use the Isla Vista shortcut as usual. Closing a clean Windows street editor hides the window and suspends scene updates and rendering for up to two minutes. Studio keeps its CPU scene and Vulkan allocations in memory during that time. Reopening reuses the same scene and camera. Holding Shift while closing skips standby. Play, a locked drone cursor, editor placements, a pending change of street or an in-progress capture bypass standby. Set CYBRVYBE_DISABLE_STANDBY=1 for normal shutdown on every close. An upgrade or a new offline Isla Vista daemon can end standby early.

## Design and checks

A single session owns the scene. A second shortcut signals the appropriate street event. The owner shows the window, resets its frame clock, checks for a newer export, and logs elapsed time after the interactive frame returns. If no session owns the street, import and renderer setup overlap. The first frame still waits for both. A newly launched Isla Vista rendering daemon waits for this preparation to complete for up to 90 seconds. An already running job can still compete for memory.

On an uncached street, the loader maps the exact-size external block.bin read-only on Windows. It falls back to the normal glTF buffer reader if the mapping is unavailable. The CPU workers decode separate images and static mesh primitives. Only the loader thread inserts the results in original first-use order, so the mesh indices match the sequential path. Rigged assets keep their existing traversal. The job queue publishes its completion count while holding the waiter mutex. This prevents teardown between the last decrement and the notification.

### Observations on December 13, 2026

Windows, i7-13620H, 16 GB RAM, RTX 4060 Laptop, Release build 6ce0f154. Times end at the return of the interactive render call. The camera was also checked in the [desktop client frame](../out/shortcut-frame.jpg). These measurements do not include display scanout.

| Case | Measurements |
| --- | --- |
| Original 1280 × 960 desktop window with DLSS RR | 70.05 s to first frame. Import 28.53 s. About 36 s to the geometry build log and 4.97 s to upload textures. |
| Published 1280 × 960 window, preset 32, DLSS RR | 31.24 s to first frame. Import 9.82 s overlapped initialization. Pipeline creation 17.71 s. GPU synchronization including textures 3.16 s. |
| Active desktop shortcut, four consecutive opens | 120, 97, 115, 99 ms from launching the shortcut target to observing a new frame in the log. The in-process portion was 64.5 to 66.0 ms. |
| Separate hidden 960 × 540 Vulkan test, full main street, DLSS RR | Cold launch 57.09 s while the desktop instance remained active. After one warm-up launch, four simulated closes and reopens took 625, 383, 893, 361 ms. One scene import. The owner released its session on upgrade. |

The original and published exports changed from 68.6 to 74.5 million instanced triangles. Concurrent loads and shader revisions also changed. The measurements describe these runs and do not establish a fixed speedup. The disk had less free space than a complete cooked scene would need with the existing reserve. The map path works without that second file. The remaining cold-start costs include driver initialization, changed shaders and the full street. No scene detail or resolution was reduced for the desktop build.

### Reproduction

* Run `scripts/time_studio_shortcut.ps1` with the street open. It uses the desktop link's target, arguments and working directory, then polls the frame log every 5 ms. See [active measurements](../out/timing-results.txt).
* Run `python scripts/check_studio_resume.py` with the published build. This uses the isolated test event namespace, a hidden window and the full main street. It needs enough memory for a second renderer if Studio is already open. See [standby measurements](../out/resume-test.log).
* Run `python scripts/check_street_load.py` in fresh processes with CYBRVYBE_SERIAL_IMPORT set to 1 for the reference, then unset it for parallel loading. Keep the export fixed. Expect exact matching vertex, index and texture byte checksums. In the initial full-street test both parallel runs and the serial run produced b4f80bb3ce1edde2 with 3024 meshes and 135 imported textures. The times were 20.18, 92.88 and 28.69 s in parallel, serial, parallel order. Memory pressure varied substantially. See [import measurements](../out/street-compare.log).

## Closed-book exercise

A user closes the editor, launches the shortcut 30 seconds later, then holds Shift to close and launches again. Trace the events, CPU work and GPU work on each launch. Which clock measures what the user experiences? How would you check mesh ordering independently?
