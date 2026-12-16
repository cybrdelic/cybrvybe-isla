# Isla Vista street play

Use the Isla Vista shortcut. In Studio, V or Triangle enters third person. During Play, V or a touchpad click changes camera. Triangle enters or exits a car. The bottom controls stay visible during play and change when you get into a vehicle. Left, right, up and down in the guide refer to the D-pad. Tab returns to Studio. The menus are designed for a controller or keyboard.

| Action | Controller | Keyboard and mouse |
| --- | --- | --- |
| Wheel | Hold L1 and point the right stick, then release L1 | Hold Q and move the mouse, then release Q |
| Choose directly | Up for Hands, right for MK18, down for M4, left for 2011, lower-left for Slate, lower-right for Vesper | 1 through 6 in the same order |
| Aim, fire, reload | L2, R2, L2 + Square | Right mouse, left mouse, R |
| Switch between first-person aiming and the right shoulder | Hold L2 and click R3 | Hold right mouse and press V |
| Move and look | Left and right sticks | WASD and mouse |
| Run | Click L3 while moving | Caps Lock enables automatic running and sprinting |
| Sprint | Hold L3 | Shift |
| Jump | Cross (X) | Space |
| Combat strike | Square | Z |
| Door | D-pad right | E |
| Flashlight | D-pad up | L |
| Shoulder, zoom | L2 + D-pad left, L2 + D-pad up | X, B |
| Foot trial | D-pad down | Y |
| Backflip | Hold R1 and press Cross at rest or moving backward | Alt and Space |
| Side flip | Add left or right on the left stick | Add A or D |
| Front flip | Add forward on the left stick | Add W |
| Crouch or slide, switch parkour | Hold Circle at low speed or press it while running, D-pad left | C or Ctrl, H |
| Waypoints | Options then Map | M or middle mouse |
| Pause and controls | Options, then Controls | Esc, or F6 for the guide |
| Choose and confirm | D-pad up or down, Cross | Arrows or W and S, Enter |
| Go back | Circle or Options | Backspace or Esc |
| Hide other HUD elements | | F4 |
| Courier, save layout | | F7, F8 |

### Driving

| Action | Controller | Keyboard |
| --- | --- | --- |
| Enter or exit | Triangle | F |
| Steer, orbit | Left stick, right stick | A and D, mouse |
| Accelerate, brake or reverse | R2, L2 | W, S |
| Handbrake, horn | R1, L3 | Space, E |
| Camera, look back | Touchpad, hold R3 | V, hold C |
| Lights, RAV4 lock | D-pad right, D-pad up | H, B |
| Handling, trial | D-pad left, D-pad down | G, T |
| Toggle manual, shift down or up | Cross, L1 or Square | N, [ or ] |

Hold L2 through a stop to reverse. Hold R2 to brake in reverse and move forward. Pressing both pedals keeps the transmission in its current range. Loaded tires under sustained slip leave temporary rubber marks and smoke.

### Closed-book check

From a walk, how do you run at a steady pace, sprint, slide, get into a car and use the handbrake without changing gear? What happens if you press Circle while walking instead?

<details><summary>Answer key</summary>

Click L3 to run until you stop. Hold L3 to sprint. Press Circle at running speed to slide. Hold Circle at walking speed to crouch. Use Triangle near the car, then hold R1 for the handbrake. The manual shift buttons are L1 and Square.

</details>

The map is a simplified local sketch of Del Playa. Building extents come from the block's Joinery meshes. Three walk destinations are available. Each marker uses the same world coordinates on the compass, map and 3D view. The small chart rotates to keep the camera heading up. The north marker turns with the street, while the full map stays north-up. Mint shows health, amber shows movement speed. The upper-right number measures the game's real frame rate over elapsed wall time. The 2x FG label indicates active interpolation, which never multiplies the number. The studio Render panel has the DLSS 4 Frame Gen checkbox. The wheel and menus pause play. See the [visual study](street-hud-prompt.md) for the design prompt. A destination within 2 m horizontally and near street level shows Arrived. This does not plan a route.

## Input and simulation

One screen owns each input edge. Opening a panel keeps rendering and input alive while pausing physics, effects, motion and the game clock. Releasing the wheel commits one slot. Leaving a panel requires a fresh fire input. The controller polls SDL, applies the live movement rules, then supplies the selected action to the existing motion solver. A quick tap can wait up to 230 ms for an animation. The HUD and rumble use confirmed shot counts. Reload takes 1.2 simulation seconds with unlimited refills. Health falls on hard landings and knockdowns, then regenerates after four seconds. There is no death loop or enemy system in this pass.

A flip requires support and a clear landing. Hold R1 and press Cross with a direction, or use Alt and Space. Input is buffered for 240 ms. When already moving, horizontal momentum carries the player through the 1.2 second rotation. From rest, the chosen direction supplies a small push. The native traversal solver and clearance test share a 720 ms ballistic flight. Three swept spheres check each segment and floor probes validate push-off and recovery. A clear route can cross a small gap. If the full arc is obstructed, the game tries 55 percent travel and finally a stationary flip. It cancels when all three are blocked. A moving obstruction could still enter after takeoff.

## Reproducing the checks

Run from cybrvybe-isla. Each agent gets its own hidden session and temporary directory. The launcher probes a different ID and rejects any cross-session response. See [game sessions](game-sessions.md).

- `python scripts/check_street_game.py` exercises a virtual SDL controller, rumble, menu routing, a short trigger tap, health, reload and the five ImGui screens. The PNGs in `out/street-0.png` through `out/street-6.png` use a software raster of ImGui over a sample frame. Add `--hud` to an SDR private game run to capture the composited screen. Default PNG exports omit overlays.
- `python scripts/studio_agent.py --name street --actions --frames 210` exercises the published game at preset 32. The sequence expects enough simulated time between jumps. Inspect `out/agents/street-*/result.json`, `game.log` and `frame.png`. A fast GPU can finish the frame count before a stunt lands.
- `python scripts/studio_agent.py --name shoulder --profile play --hud --camera-check --frames 70` switches twice while aiming with movement in between. Run `python scripts/check_street_views.py out/agents/<session>` to compare shoulder offsets. Stop the private sequence at frame 39 for a first-person capture.
- `python scripts/studio_agent.py --name carry --profile play --hud --momentum-check --frames 96` moves forward through frame 15, starts a front flip and releases the stick. Run `python scripts/check_street_momentum.py out/agents/<session>` to compare travel against entry velocity over 1.2 seconds. This check assumes an open path. It allows one 50 ms tick and 2 cm for foot placement.
- `python scripts/check_handoff.py` and `python scripts/check_navigation_publish.py` cover session isolation, upgrade and shader warm-up behavior.

## Shoulder camera and movement checks

The street camera uses a pivot built from the current avatar position. It sweeps a sphere to the desired eye point and shortens the arm if blocked. View changes invalidate the old spring history. The shoulder is offset 0.48 m during a normal walk and 0.59 m while aiming. The camera arm retracts to 1.38 m for aiming. Look input keeps its own heading and pitch. The 3D item comes from the game's existing animated scene. Its visual bounds are measured after the first equip instead of caching an empty group at spawn.

Run `python scripts/studio_agent.py --name camera --profile play --camera-check --hud --frames 70` and pass the resulting folder to `python scripts/check_street_views.py`. A 39-frame run captures the first-person phase. The automated sequence only injects input into an unfocused private agent session. It equips at frame 2, starts aiming at frame 8, clicks the right stick on frames 26 and 60, and moves between clicks. The camera test checks the held item and view state and compares horizontal offsets on the first restored frame with a 5 cm tolerance. The tolerance allows residual shoulder easing, while an old world-space pose following a moving character would miss by much more.

The [shoulder check](../out/agents/ivShoulder-8185af8637/review.jpg) on 3ca19886c3ba measured offsets of (0.419, 1.428) m before and after the switch. Reporting precision is 1 mm. The [controller test](../scripts/check_street_game.cpp) verifies virtual SDL R3 is a single edge, input routing and all five overlay draw lists. The native testFlipArc integrates gravity from 20 to 200 Hz with a 1e-10 metre tolerance on the analytical arc. The test covers changes in ground height from -0.60 to +0.32 m.

## Earlier build observed on 2026-12-13

Windows, RTX 4060 Laptop GPU, native motion, real-time DLSS RR, private 768 x 576, Play scale 0.58. Each run started a fresh host with all 19 pipelines cached. Each median uses 30 frames after the first ten. The game clock caps individual samples at 100 ms. These measurements cannot establish input-to-display latency.

| Run under out/agents | Full scene to first returned frame | First equip upload | Three median frame times |
| --- | --- | --- | --- |
| streetproof-a119ffe0ff, 110 frames | 50.80 s | 388 MB in 1202.1 ms | 100, 100, 100 ms |
| streetfinal-e683d090e5, 210 frames | 31.17 s | 28 MB in 21.4 ms | 69.25, 100, 87.13 ms |

The final build limits large street prop textures to 1024 px on compatible RGBA images. Both versions read the full source packs on first equip. A hitch remains possible. Other workloads and warm caches varied. The memory saving is directly measurable. The difference in startup or overall frame time cannot be attributed to this change. The separate 1280 x 960 desktop warm-up reached Play standby in 16.44 s. Waking a prepared game was not timed in this run.

The earlier streetfinal session recorded the first waypoint change, pause, wheel selection, three confirmed shots, reload and grounded landings after both side flips and the backflip. Right travel was 1.56 m and left travel was 1.51 m. The reference distance is 1.95 m/s times 60% of 1.32 s, or 1.54 m. A 0.10 m tolerance allows one capped 50 ms motion update at either phase boundary. Physical DualSense feel remains unverified.

## New view and travel checks

The [shoulder sequence](../out/agents/ivShoulder-8185af8637/review.jpg) switched views twice with movement in between. The horizontal shoulder offset at the first frame back agreed with the offset before switching to within the 1 mm reporting resolution. This is below a 5 cm limit for perceptible camera drift. The [first-person frame](../out/agents/ivFirst-bab7ff7422/review.jpg) shows the model beneath the central aiming dot. The tests check the game camera and simulated pad, without any physical controller connected.

The [moving front flip](../out/agents/ivMomentum-7dbaf5d883/game.log) entered at 2.651 m/s. Travel after releasing movement was 3.242 m. Constant horizontal velocity predicts 3.181 m. Maximum horizontal error in the air was 3.9 cm, with 6.1 cm error after landing. Peak height was 51 cm above the higher endpoint. The test checks travel and ground contact. It does not measure every joint during rotation.

An earlier right flip ended on a road crack at XZ (90.51, 31.80) and the next two requests failed. Triangle sampling at these logged coordinates measured a center normal with Y of 0.677. The minimum accepted value was 0.68. At offsets of 10.5 cm, all four adjacent surface normals had Y of 0.875 or more and the heights spanned 2.7 mm. After a failed center ray, three neighboring points must support the feet within a 55 mm height spread. A center hit differing by 75 mm or more from their mean invalidates support. The normal single-ray path stays in place for flat ground. These thresholds admit shallow road grooves and reject the split-level and deep-depression regression cases. The body and overhead sweeps remain active.

## Closed-book exercise

Trace a private run from the launcher to a right flip landing. Explain what keeps another session isolated, which input opens the wheel, why holding fire across a menu does not spend ammunition, what changes health, and how to tell a real landing from a menu selection. Predict what happens if a low ceiling interrupts the proposed arc. Check the [separate answer key](street-play-answers.md) afterward.
