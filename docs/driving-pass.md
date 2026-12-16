# Isla Vista driving pass

## Source snapshots

The baseline tag is `checkpoint/isla-driving-before`. It includes the working sources under src, shaders, scripts, docs, third_party/cybr-motion and CMakeLists.txt, including files outside the regular index. It does not back up ignored binaries, assets, saves or build directories. The second tag `checkpoint/isla-driving-after` contains this pass. Neither snapshot moves HEAD or stages work.

From cybrvybe-isla, review the difference with `git diff --stat checkpoint/isla-driving-before checkpoint/isla-driving-after`. To revert just these changes, first preserve subsequent edits, then use the following in PowerShell. The check aborts on conflicts. Applying the patch removes files added by this pass. No branch reset is required.

```powershell
git diff --binary --output=out/driving-revert.patch checkpoint/isla-driving-after checkpoint/isla-driving-before
git apply --check out/driving-revert.patch
if ($LASTEXITCODE -eq 0) { git apply out/driving-revert.patch }
```

## Controls

| Action | Keyboard | Gamepad |
| --- | --- | --- |
| Street, Sport, Simulation | G | D-pad left |
| Accelerate and brake | W and S | Right and left triggers |
| Handbrake | Hold Space | Hold east face button |
| Automatic or manual | N | D-pad right |
| Downshift and upshift | [ and ] | Left and right shoulder |
| Record or finish a driving route | T | D-pad down |
| Record or finish a foot route | Y | D-pad down |
| Map | M | Touchpad or Back |

Street starts with the strongest assistance. Sport allows larger power slides. Simulation leaves steering recovery and traction to the player. ABS remains active. Holding the handbrake will keep braking. Release it and keep steering into the turn with power to sustain an initiated slide. Lifting removes the requested slide angle.

Record at least three points before setting the finish. Gates are spaced 15 m apart in a car and 6 m apart on foot. Return to the first gate, then reach each gate in order. Retry after finishing with the same button. Cancel a ready or running route to record another. A completed recording replaces that vehicle's saved route. Each car and the foot course has one record in `%LOCALAPPDATA%/Cybrvybe/IslaVista/trial-0.txt` through `trial-3.txt`. The game uses simulation time. Exiting the car interrupts a driving run.

## Evidence and limits

Run `python scripts/check_handling.py` in the existing MSVC build environment. The script compiles the old and current production substeps into a CPU harness, removes the audio callback and supplies level ground with nominal wheel pivots. No game, GPU or wall-clock measurement is involved. The fixture uses 240 Hz, three starting speeds of 12, 18 and 25 m/s, handbrake times of 0, 0.2 and 0.4 s, both turn directions and a four-second window. The checkpoint is evaluated in the positive turn direction. The steering input lasts two thirds of a second. A separate powered Supra case sustains throttle and steering before releasing them.

| Vehicle | Worst checkpoint angle | Street peak | Sport peak |
| --- | ---: | ---: | ---: |
| Supra | 180.00° | 22.43° | 23.30° |
| RAV4 | 179.97° | 23.23° | 24.76° |
| Willys | 180.00° | 21.11° | 24.60° |

The assisted cases finished within 0.01° at printed precision. Simulation can still rotate past 90°. The separate powered Supra case held a scored slide for 1.017 s in Street and 1.775 s in Sport. It finished at 0.44° and 0.00°. Scoring requires forward motion, contact at both axles, released handbrake, yaw rate above 0.12 rad/s and sideslip between 0.17 and 0.86 radians.

The recovery checks require a peak above 10° to reject a disabled slide, below 55° to keep forward travel dominant in the tested maneuvers, below 5° after recovery and mirrored peaks within 3°. These are design gates. They do not establish handling quality on the actual map. Wall cases check contact separation and kinetic energy against an independent quadratic calculation with a float rounding allowance. The harness also checks loss of contact, manual shifts, pressure buildup, route order, height separation, file round trips, malformed data and the mixer against a known sine wave.

Optional engine banks live under assets/audio/engines as supra.iva, rav4.iva and willys.iva. The converter `scripts/build_engine_bank.py` accepts six phase-aligned steady PCM recordings. No recorded banks are included. The fallback uses the procedural engine. The converter fixture is synthetic and stays in out.

Debris persists only until its resident slot is reused. Damage and handling settings are session state. No full world save, pedestrian population, traffic simulation, property economy, mission campaign, complete avatar animation replacement, new vehicle meshes, deformable building system, tire smoke or skid-mark renderer was delivered here. Visual alignment, acoustic quality, actual input feel and performance remain untested.

## Closed-book exercise

Trace a driver holding the gamepad handbrake, releasing it into a powered slide, crossing patched pavement and clipping a wall near one front wheel. Explain which signals change steering, shifting, the camera, sound, damping and the trial record. What should happen if the car becomes airborne or a trial file is truncated?
