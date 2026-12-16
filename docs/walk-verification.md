# Isla Vista desktop verification

## Checks and expected behavior

Keep the complete controller state in Studio. Replace only a validated rule function between input samples. A failed compilation or incompatible DLL must leave the current module active. Native edits can change memory layouts, so they go through a separately staged executable and a handoff in an idle editor. During Play, keep the current host. A graphics device belongs to one interactive session at a time.

Never change an existing static mesh's buffer class when importing a character. The 6570 armchair used to match the character hair test. Upload the street first to exercise this path. A valid dynamic update requires mapped current and previous vertex streams with the same vertex count.

A local ray or swept sphere needs only instances overlapping a conservative XZ query rectangle. Keep original order, all storeys and exact triangle tests. Rebuild after a collision transform or topology change. Wind modifies only the visual transform version. Long rays, small scenes and viewport picking retain their original traversal. The filter trades a copy of the local instance records for fewer full-street scans.

Climb acceptance requires forward intent, a clear approach, room above the lip and a supported landing. Test the lift and destination across the body width. On descent trace from above the previous sole through the new sole. The lateral probes can bridge a narrow crack. They should still allow falling from an actual ledge. These are sampled tests, so unusual thin or moving obstructions between rays are a residual risk.

## Reproduction

Run from the checkout in a Windows developer console with the configured MSVC toolchain.

- `python scripts/check_publish.py` uses three publisher processes and mocked compiler output. Require one stable pair and one host notification, including an edit during the build. Test active, occupied GPU, cold, warm and stale pipeline paths.
- `python scripts/check_live_play.py` loads two independent DLLs and a malformed intermediate. The measured spring arm sequence must be 4, 4, 5 m. The desktop also loaded three revisions in the same Studio process.
- `python scripts/check_handoff.py` launches a second test process in a temporary variant directory. Require exclusive ownership, one consumption of the request, rejection of a truncated snapshot, and exact camera and control restoration. No GPU work in this protocol test.
- `cl /nologo /std:c++20 /EHsc scripts/check_traversal.cpp /Fo:out/check_traversal.obj /Fe:out/check_traversal.exe` then `out\\check_traversal.exe` checks analytic ray distances and blocked destinations. The parallel ceiling at 1.82 m allows 3 cm of rise with a 1.79 m envelope. The 1 µm test tolerance allows double rounding. It is much smaller than the collision margins.
- Build the optional `check_walk` CMake target outside the shared build. Run it without arguments from `renders/6570/growth` for virtual pad and CPU motion checks. Run `--motion` only with the interactive session closed for a 960×540 presentation check. The test uses scripted character commands and the preset named 6570 balconies. Live play uses the DLL tuning in addition to the native controller.
- Use `python src/scene/isla_vista/publish_studio.py` for a full publish. Use `--isla-capture` on the installed Studio to check the actual active frame. An event being accepted does not by itself prove that a frame was displayed.

## Measurements

Windows, MSVC Release, RTX 4060 Laptop GPU, authored street. Timings below are CPU-only including simulation, skinning and camera. Each run uses 360 steps at a fixed simulated 60 Hz. Three 30-step blocks each discard ten steps, then use twenty samples. The workload alternates views and includes jumping. Each ray number averages 50 queries after the first block of 50.

| Test | Median step times by block (ms) | Center ray, warm (µs) |
| --- | --- | --- |
| Original all-instance scan | 60.49, 42.10, 50.83 | 312–492 |
| Local scan with earlier motion library | 25.67, 28.38, 17.13 | 3.82–5.98 |
| Local scan with revised motion | 6.96, 7.20, 7.16 | 3.28–3.58 |

The street export changed between the first and second tests, and compiler, renderer and memory pressure varied. These are observations, not an isolated speedup ratio or a display latency measurement. The final three step p95 values were 10.45, 37.25 and 8.42 ms. A 0.958 m center hit and 115 mm radius predict a 0.843 m swept contact. Actual values 0.9584 and 0.8420 m agree within 2 mm on the authored wall, inside the 15 mm mesh tolerance. The simulation covered 16.86 m, jumped, vaulted, slid and returned to the editor. Physical DualSense feel remains unverified.

Local logs are in `out/desktop-walk.log`, `out/walk-index.log`, `out/walk-optimized.log`, `out/handoff-test.log`, `out/publish-final.log` and `out/play-final.log`. The first corrected Studio capture is in `out/controls/desktop-avatar.png`.

## Installed desktop run

Build d3e9a1ad opened the growth variant on camera 32 with the avatar flag. The current cache loaded the street in 2.967 seconds. Pipeline creation took 270.5 ms and the first interactive frame returned at 10.154 seconds, including both overlapping stages. A previous launch after shader edits took 109 seconds. A cold compile is still expensive. Rebuilding pipelines offline during publication avoids that cost on an unchanged next launch.

The live 1280×960 capture shows the avatar outside 6570. Play used DLSS RR at 742×556 internally. After the first ten frames, three consecutive groups of 30 idle third-person frames had median frame times of 41.73, 39.87 and 40.66 ms and p95 values of 51.62, 49.92 and 45.48 ms. These are frame intervals. They do not measure physical input-to-photon latency. See `out/controls/6570-play.log` and `out/controls/6570-play.png`. The editor keeps its chosen render scale.

[Closed-book exercise](walk-exercise.md) · [Answer key](walk-answers.md)
