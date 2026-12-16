# Historical navigation experiment

The desktop uses [full gameplay preparation and private agent sessions](game-sessions.md). The preview below now requires explicit opt-in with `CYBRVYBE_NAVIGATION_PREVIEW=1`.

## Earlier shortcut startup

The Windows desktop build uses two milestones. Navigation starts when the user can move the camera around the cached street. Play starts after the full scene, Vulkan pipelines and renderer are ready. The second milestone still varies considerably.

## Expected behavior

The invariant is that camera movement survives the transfer without modifying the authored scene or the full renderer's exposure. A cached street should show before the GPU driver finishes. A pure orbit must preserve its center and radius. An unavailable preview should leave normal loading intact. A mixed host and shader change should prepare the new pipelines while the old Studio is available, provided the offline GPU lock is free.

The publisher bakes a 53.1 MiB snapshot of the authored street around 6570. It clusters nearby vertices, drops collapsed triangles and keeps a subset of textures. The bake took 37.96 s once for 1,516,148 triangles across 1,934 sections and 39 material layers. It runs outside launch. To refresh the snapshot after street edits, run `python src/scene/isla_vista/navigation_cache.py` from this checkout. Publishing reuses a versioned snapshot, so recent edits may only appear when the full scene takes over.

The desktop preset and eligible host transfers open a temporary CPU-rendered window with depth testing, texture filtering and sun shadows. The window runs on its own thread, with up to 850 ms of priority before concurrent scene and driver initialization. The view is capped at 960 pixels wide at the shortcut aspect ratio. Drag to orbit, Shift-drag to pan, scroll to zoom and use WASD or Q/E to move. V or F3 queues Play. At handoff Studio takes the most recently rendered pose and releases the temporary buffers. Fine foliage, reflections, distant surfaces and material details may change visibly. The avatar, controller gameplay and editing tools require the full renderer.

A missing snapshot, a non-orbit camera, a starting position more than 50 m from (90, 2, 20), or setting `CYBRVYBE_DISABLE_NAVIGATION=1` selects conventional startup. Use `CYBRVYBE_SERIAL_NGX=1` to compare serial initialization. Existing standby behavior is covered in [Studio startup](studio-startup.md).

## Measurements

Windows, MSVC build-fast, i7-13620H, 16 GB RAM, RTX 4060 Laptop. The desktop target uses 1280 × 960, preset 32, DLSS RR, scale 1. Full launch measurements are individual observations on a shared machine with changing shader revisions, available memory and disk space. Filesystem and driver caches were left intact.

| Path | First navigation | First full frame |
| --- | ---: | ---: |
| Earlier desktop runs with ordinary startup | Same as full frame | 70.05 s, then 31.24 s after import changes |
| Experimental D3D11 window during host transfer | 19.35 s | 35.55 s |
| Published CPU window during host transfer with shader changes | 2.098 s | 87.700 s |

These are internal clocks. The navigation timer starts at the navigation thread launch after GLFW window creation. The full frame clock starts just before that point and ends after the frame returns. Neither includes Windows opening the shortcut. The D3D experiment stayed outside production because the separate GPU path still delayed navigation. [Launch log](../out/quick-launch.log) · [Presented preview](../out/quick-initial.jpg) · [Full renderer](../out/quick-final.jpg)

On the last transfer, loading 74.53 million instanced triangles took 12.16 s in parallel. The 19 Vulkan pipelines took 81.14 s despite reading a 38.4 MiB cache. All three ray generation shader binaries were written during this launch. GPU synchronization added 3.14 s. Two subsequent headless runs with the same shaders and a 43.7 MiB cache took 1.75 and 20.91 s in pipeline creation (7.55 and 23.86 s total). The precise source of the warm-run variance is unresolved. The preview does not remove this work.

The publisher previously skipped preparation when Studio was running. Mixed code and shader updates now run the staged CLI at below-normal priority before a host switch. They recheck source stability and session status, and pass over preparation if an offline render owns the GPU lock. If the cache grows past the renderer's 48 MiB limit, a second pass rebuilds it before handoff. Shader-only updates retain their existing live path. Unique staging names also disable incremental console linking to avoid a new unused ~44 MB linker file per publish. These publisher changes came after the measured transfer. No improved full-launch time is inferred.

## Reproduce

Run `python scripts/check_navigation_view.py` from this checkout after publication. It links the existing camera and log objects, draws a hidden 960 × 720 window, posts an 80 × 11 pixel drag and V to its own process, then verifies the queue, motion direction, pivot and radius. The independent double-precision radius check allows 1 mm for single-precision camera math at street coordinates. Measured error was 0.000002 m. The hidden test excludes the full renderer. After an initial run, three fresh test processes took 904, 1341 and 1204 ms to draw. Movement averaged 283, 306 and 271 ms per frame including diagnostic PNG writes. These are instrumented frame times, not display latency. [Repeats](../out/nav-repeat.txt) · [Radius check](../out/navigation-build-check.txt) · [Initial view](../out/navigation-1.png) · [After orbit](../out/navigation-12.png)

Run `python scripts/check_navigation_publish.py` for seven isolated publisher cases, including a held GPU lock and an oversized cache. These mock process launches. To measure a real change, compare the navigation and first interactive frame entries in `renders/6570/growth/cybrvybe_engine.log` after a mixed publication.

## Closed-book exercise

Trace a mixed shader and host update from the publisher to the first playable frame. During the temporary view, orbit and press V. Which values should remain constant, which work can overlap, and what changes if the snapshot is absent or an offline job holds the GPU lock? Explain why adding import time to pipeline time overstates the measured wait.

[Check your answer](quick-navigation-answers.md)
