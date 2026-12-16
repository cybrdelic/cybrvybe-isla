# Del Playa gameplay changes

The pre-change checkpoint is in out/checkpoints/before-life-20261215-105022. Extract restore.zip to a separate directory and compare each file against sha256.json before restoring. The archive predates the concurrent NOVA work. Keep a separate copy of later work before restoring files.

## Controls and behavior

1. On foot, run, release the stick and change direction. The movement solver bounds the change in horizontal velocity by elapsed time and remaining error. Doorway assistance requires both a clear lateral sweep and forward clearance. Hold forward or press Jump toward a climbable ledge with parkour enabled. Failed clearance leaves the ordinary jump available.
2. The animation search uses collision-constrained movement. It adds a cost for losing or swapping support. The cost is nonnegative, so a rejected block cannot beat the existing lower bound. A flight frame releases both planted feet.
3. The Supra, RAV4 and Willys share one CC0 source recording by domasx2. See assets/audio/engines/SOURCE.md. Each bank has three speeds and two loads. Missing data falls back to synthesis. Gear whine, reflected exhaust and wet contact noise respond to the drivetrain and road. NOVA retains its own synthesis.
4. Local impacts deform the chassis and can change alignment, damping and spring travel. A severe impact can detach a door and fracture separate cabin lenses, glass and selected trim. A successful cut removes the part from the parent transform group. Combined surfaces remain attached. This is a bounded panel model, with no full structural chassis simulation.
6. With empty hands use E or D-pad right to pick up a book or mug. Use again to drop, or left click or R2 to throw. Use a chair to push it, or hold crouch and use to sit. Move or use to stand. The three media drawers slide independently. The tap toggles its visible stream and the TV toggles its illuminated panel. These are local interactions.
5. Four residents reuse the character mesh with independent animation state. The coastal clock, rain, nearby people and moving vehicles influence their short sidewalk routes. Two cars use the normal vehicle simulation to travel opposite directions. Each stops twice, then parks at the far end of the corridor. This route has no traffic replenishment or citywide navigation.

## Reproduction

Run python scripts/check_street_motion.py, python scripts/check_drive_fracture.py and python scripts/check_street_game.py from cybrvybe-isla after publishing. The last test links the built objects and exercises the map on CPU. See out/life-motion.log, out/life-drive.log and out/life-integration.log. None of these tests measures display latency, character appearance, perceived sound or frame rate.

The initial route test let a westbound car pass after its first restart. At 20 simulated seconds it had incurred 0.042 damage beside a parked vehicle. The next revision aligned parked headings to the street, allowed space for vehicle widths and increased the passing distance. The test now requires a controlled stop for a walker, a restart at both sides of the street and zero damage at both destinations. A two-metre endpoint window keeps each vehicle center within half a car length of its target. The walker hold allows 15 cm for suspension settling.

## Closed-book exercise

Trace a player approaching a ledge, sitting and picking up an object, then dropping it near a resident. Explain which subsystem controls foot contact and when the object returns to the world. Trace how a car approaching a resident stops without reversing. If the car instead hits an obstacle, which systems change its sound and prevent a fractured lens from returning on the next frame? What evidence would still require a live session?
