# Desktop priority and exclusive profiling

## Results on December 13

The installed Isla Vista shortcut and all three final test runs used executable SHA-256 `26c0884d08f096838616a2e6c2335521ef791abbe4ca5d0cc3057a20779014f1`. Each private Play session used preset 32 on an RTX 4060 Laptop GPU (8 GiB, 16 GiB system RAM) with the same 44,645,039-triangle main scene pack, DLSS RR Balanced at 742 × 556 into 1280 × 960, and no generated frame pairs. Each walk presented 180 frames. The first 20 were discarded and the next 160 intervals were measured. Times in the middle columns are milliseconds. The final column measures cold process startup in seconds.

| Receipt | Renderer PID | Inventory checks | Real FPS | Median frame | P95 frame | Median GPU sum | Median GI | First frame (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [singleStudio-d69c97e378](../out/agents/singleStudio-d69c97e378/result.json) | 19340 | 174 | 26.7 | 34.84 | 57.33 | 16.25 | 8.549 | 13.73 |
| [singleStudio-1da84c5474](../out/agents/singleStudio-1da84c5474/result.json) | 25388 | 206 | 38.44 | 23.67 | 36.05 | 16.20 | 8.282 | 12.97 |
| [singleStudio-bbaf8634b8](../out/agents/singleStudio-bbaf8634b8/result.json) | 11076 | 175 | 41.76 | 22.40 | 33.86 | 16.04 | 8.09 | 11.45 |

All 555 checks of the running games saw only their own renderer. The desktop was closed. A 100 ms polling interval can miss a short-lived unrelated process. The GPU queue lease is held throughout. The scripts independently recalculated FPS from the sum of successful presentation intervals and counted repeated GPU passes separately. The acceptable FPS discrepancy was 0.0051 due to two-decimal receipt rounding. The [last captured frame](../out/agents/singleStudio-bbaf8634b8/review.jpg) shows third-person Play. Movement follows elapsed time, so the final camera positions differ. Elapsed frame time includes CPU and GPU work that can overlap.

Earlier, the [contended profile](../out/agents/giPlayProfile-561138418d/findings.md) ran at 2.88 FPS with median GI time of 262.92 ms while another Studio retained memory. The new GPU pass sums were close across runs. CPU refit medians ranged from 3.01 to 6.79 ms. System load and camera paths varied. These tests demonstrate recovery in isolation and leave the exact causes of the remaining variance open. None of the 480 measured GPU pass sums fit a 10 ms budget.

## Scheduling and verification

- While Studio is visible, including editor and menus, the desktop owns the foreground. The switch defaults off. Shared camera requests can queue, but sampling and compilation wait for standby. A shared view reuses the resident geometry, textures and acceleration structures. Each sample uses eight fenced strips. The renderer checks for a wake between strips.
- A different scene needs its own renderer. An enabled, parked desktop receives the private request under the shared lock, saves value state, destroys its renderer and scene, and acknowledges release. The lightweight host retains the shortcut session. Waking revokes the lease. The private worker exits, and the desktop reconstructs the scene. A road batch verifies completed PNGs before retrying the remaining cameras. Already submitted GPU work can take time to drain. Tools outside the queue and unrelated CPU loads are outside this guarantee.
- A [hidden Vulkan test](../out/agents/priorityCheck-0ce7bbd0ab/run.log) used a separate namespace and a sleeping worker. A wake preempted the worker, the player resumed at the same recorded XYZ, and a second park and shutdown passed. After the transfer, the first interactive frame took 8.10 s from renderer initialization. The later shortcut log counter excludes the time rebuilding the scene. This test used a real game and an interruptible test worker. No production road batch was forced to stop.
- With Studio closed, an explicitly requested solo profile obtains the global GPU reservation, checks for conflicting Studio processes before startup and during the run, and rejects interference. The one-shot request leaves the background rendering switch untouched.

Run `python scripts/check_studio_queue.py` for foreground rejection, contention, crash cleanup and the cross-language lock. Run `python scripts/check_player_priority.py` with Studio closed for the hidden handoff test. For a requested solo measurement run `python scripts/studio_agent.py --renderer auto --name singleStudio --walk --preset 32 --frames 180 --profile play --solo-profile`. Validate a result with `python scripts/compare_street_profiles.py out/agents/<run>`.

## Closed-book exercise

Follow the GPU lock, renderer lifetime and frame accounting when a camera request waits in Play, Studio parks, a different road scene requests private rendering, and the player reopens the shortcut halfway through a shot. Which results can be reused and when can a profile be trusted?

[Check your answer](renderer-priority-answers.md)
