# Isla Vista • source review of 98 findings

The [original audit](isla-vista-source-audit.md) records the baseline at `checkpoint/isla98-before`. Each row below links to the current source. The review covers code paths. No game session, installed build change, asset export, listening test or performance measurement was performed.

73 rows received source changes, covering 40 defects, 32 risks and one further change to an existing correction. The other 25 already had source changes addressing the original diagnosis. “Retained” means the cited mechanism already changed before this pass. “Edited” records a source change, not runtime verification.

## Reproduction

Run `python scripts/check_isla98.py --syntax` in the project checkout with the existing MSVC build configuration. The check extracts production contact and vehicle pair helpers and uses numerical fixtures, then parses and links both G-buffer entry points including the SER variant. It also checks the 15 listed translation units using MSVC /Zs. Run `python scripts/check_isla_vehicle_export.py` for synthetic exporter tests. Generated checks and compiler logs stay under `out/isla98_checks`.

The contact reference is an analytic unit slab along each signed axis. The center-hit vehicle reference conserves linear momentum with restitution 0.16. Float comparisons allow 1e-5 in the tested units, above rounding at the small fixture scale. The exporter test checks UV interpolation against an affine mapping within 1e-5. The production sweep is checked against a 24 cm step, a 26 cm obstruction, a 1.20–1.26 m rail and an overhead clearance case. The 0.1 mm rail tolerance covers the 0.05 mm contact skin and spine search precision. A missed floor and a real floor at −2.5 m must yield distinct results. These tests cover selected invariants, not 98 independent reproductions.

## Results

| # | Finding | Audit | Review | Source and conclusion |
|---:|---|---|---|---|
| 1 | Ground grade | Risk | Edited | [world_upgrade.cpp L1091](../src/scene/isla_vista/world_upgrade.cpp#L1091) · Formation height follows projected street faces in world space. Coverage still depends on terrain tessellation. |
| 2 | Grass collision | Defect | Edited | [physics.cpp L225](../src/physics/physics.cpp#L225) · Only named ground surfaces override foliage filtering. Opaque glTF uses mode 1. A material name such as coat cannot opt in. |
| 3 | Void recovery | Defect | Edited | [physanim_v7.cpp L3820](../third_party/cybr-motion/src/physanim_v7.cpp#L3820) · Store a supported root and distinguish a deep valid surface from an empty 256 m cast. Recover after 12 m of unsupported descent. |
| 4 | Breezeway | Changed | Retained | [world_upgrade.cpp L1127](../src/scene/isla_vista/world_upgrade.cpp#L1127) · After the 4 cm trims, west and center overlap by 4 cm and center and east by 3 cm before edge bevels. |
| 5 | Indoor stairs | Changed | Retained | [physanim_v7.cpp L880](../third_party/cybr-motion/src/physanim_v7.cpp#L880) · Keep the local obstacle span test and bounded step query for stair risers under ceilings. |
| 6 | Slope and backface rules | Risk | Edited | [physics.cpp L1600](../src/physics/physics.cpp#L1600) · Reject down-facing and too-steep support triangles before orienting the normal toward a ray. Other queries stay two-sided. |
| 7 | Garden lattice | Changed | Retained | [world_upgrade.cpp L1348](../src/scene/isla_vista/world_upgrade.cpp#L1348) · Gate subtraction already uses overlap filtering. The historical triangle count is stale. |
| 8 | Static mullions | Changed | Retained | [world_upgrade.cpp L1438](../src/scene/isla_vista/world_upgrade.cpp#L1438) · The selected slider cleanup already removes chalk and satin joinery. |
| 9 | Slider widths | Changed | Retained | [world_upgrade.cpp L890](../src/scene/isla_vista/world_upgrade.cpp#L890) · The east openings use 2 m and the leaf travels 0.94 m. These are authored dimensions. |
| 10 | Thresholds | Risk | Edited | [physanim_v7.cpp L990](../third_party/cybr-motion/src/physanim_v7.cpp#L990) · Start the horizontal sweep 2 mm above the step budget so it sees obstructions below the old 32 cm probe. |
| 11 | Push to open | Changed | Retained | [controller.cpp L769](../src/gameplay/controller.cpp#L769) · The caller supplies movement intent even when displacement falls to zero. |
| 12 | Swing direction | Defect | Edited | [scene.cpp L336](../src/scene/scene.cpp#L336) · Choose the initial hinge direction from the occupant or incoming motion. Check intermediate spring positions against the occupant. |
| 13 | Climb detection | Risk | Edited | [physanim_v7.cpp L3796](../third_party/cybr-motion/src/physanim_v7.cpp#L3796) · Pass door identity through the bridge. Exclude it from grounded, overhead and airborne traversal candidates. |
| 14 | Door contacts | Defect | Edited | [physics.cpp L1297](../src/physics/physics.cpp#L1297) · Clip against the slab interval. Rays from inside use the exit. Sweeps report initial contact and depth. |
| 15 | Thin walls | Changed | Retained | [physanim_v7.cpp L897](../third_party/cybr-motion/src/physanim_v7.cpp#L897) · Thin surfaces no longer depend solely on a far-side height query. The new volume sweep also covers these contacts. |
| 16 | Probe gaps | Defect | Edited | [physics.cpp L1394](../src/physics/physics.cpp#L1394) · Minimize point-to-triangle distance along the vertical spine during advancement. Native overlap recovery uses the same shape. |
| 17 | Warped traversal | Defect | Edited | [physanim_v7.cpp L1909](../third_party/cybr-motion/src/physanim_v7.cpp#L1909) · Constrain the horizontal slide, mantle and ladder paths and ladder finish with the movement solver. Vertical authored motion remains a separate constraint. |
| 18 | Ragdoll walls | Risk | Edited | [physanim_v7.cpp L1862](../third_party/cybr-motion/src/physanim_v7.cpp#L1862) · Use a fixed proxy boundary independent of limb penetration. |
| 19 | Parked cars | Defect | Edited | [physanim_v7.cpp L1057](../third_party/cybr-motion/src/physanim_v7.cpp#L1057) · Native motion solves overlap before publishing pose. The separate horizontal correction is reserved for legacy movement. |
| 20 | First-person offset | Risk | Edited | [character_controller.cpp L2730](../src/gameplay/character_controller.cpp#L2730) · Sweep the torso height before applying the first-person backward offset. |
| 21 | Shoulder camera | Changed | Retained | [character_controller.cpp L4691](../src/gameplay/character_controller.cpp#L4691) · Keep the side-aware shoulder checks and posture-dependent eye pivot. |
| 22 | Camera sweep | Defect | Edited | [physics.cpp L1352](../src/physics/physics.cpp#L1352) · Support stationary queries and grow the traversal stack. An iteration limit alone never constitutes contact. |
| 23 | Auto-sprint | Changed | Retained | [controller.cpp L777](../src/gameplay/controller.cpp#L777) · Keep indoor sprint suppression and the slide speed gate. |
| 24 | Short stair flights | Risk | Edited | [physanim_v7.cpp L2138](../third_party/cybr-motion/src/physanim_v7.cpp#L2138) · A near isolated step can engage stair IK without another distant riser. |
| 25 | Motion clock and landing | Defect | Edited | [native_backend.cpp L5117](../third_party/cybr-motion/src/native_backend.cpp#L5117) · Carry fractional motion time and allow five fixed steps for a 100 ms tick. Landing tolerance is 1 mm. |
| 26 | Third-person metrics | Changed | Retained | [character_controller.cpp L2914](../src/gameplay/character_controller.cpp#L2914) · The final and intermediate long-prop transforms already select the active model. |
| 27 | Support hand | Risk | Edited | [geometry_solver.hpp L148](../src/gameplay/geometry_solver.hpp#L148) · Intersect comfortable reach with measured support bounds. Fall back to the closest surface when disjoint. |
| 28 | Locked hand drift | Defect | Edited | [character_controller.cpp L4254](../src/gameplay/character_controller.cpp#L4254) · Use elbow correction without translating a locked palm. |
| 29 | Split prop history | Risk | Edited | [scene.cpp L260](../src/scene/scene.cpp#L260) · Record history once per update. Carry a detached visual through the full relative transform. |
| 30 | Palm orientation | Changed | Retained | [character_controller.cpp L4306](../src/gameplay/character_controller.cpp#L4306) · Retain the existing handed palm basis. |
| 31 | Arm reach | Changed | Retained | [character_controller.cpp L2828](../src/gameplay/character_controller.cpp#L2828) · The first-person path already constrains both arms when both are attached. |
| 32 | Camera clearance | Risk | Edited | [character_controller.cpp L2829](../src/gameplay/character_controller.cpp#L2829) · Iterate camera depth and dual-arm reach constraints. In infeasible poses the final projection prioritizes the near plane. |
| 33 | Invisible body on exit | Defect | Edited | [character_controller.cpp L553](../src/gameplay/character_controller.cpp#L553) · Use body-part visibility on Isla Vista teleports. Keep the same policy on restoration. |
| 34 | Singular scale | Changed | Retained | [character_controller.cpp L3307](../src/gameplay/character_controller.cpp#L3307) · The two scaling paths already have positive lower bounds. |
| 35 | Chest-relative smoothing | Defect | Edited | [character_controller.cpp L3530](../src/gameplay/character_controller.cpp#L3530) · Follow chest displacement before damping relative travel. Invalidate old history across view cuts. |
| 36 | Animation pivot | Risk | Edited | [character_controller.cpp L1299](../src/gameplay/character_controller.cpp#L1299) · Use the authored animation origin when contained in the mesh, otherwise use its center. Token matching narrows subgroup selection. |
| 37 | Rigid held prop | Risk | Edited | [showcases.cpp L2870](../src/scene/showcases.cpp#L2870) · Apply an independent cosmetic channel to recognized moving entries while retaining immutable bind transforms. Source node membership needs an asset check. |
| 38 | Contact volumes | Risk | Edited | [geometry_solver.hpp L550](../src/gameplay/geometry_solver.hpp#L550) · Add protruding mesh bounds to the contact set. These remain capsule approximations. |
| 39 | Finger contacts | Defect | Edited | [geometry_solver.hpp L820](../src/gameplay/geometry_solver.hpp#L820) · Extended thumbs now participate in the phalanx distance search. |
| 40 | Holster offset | Risk | Edited | [character_controller.cpp L2560](../src/gameplay/character_controller.cpp#L2560) · Use the measured thigh radius without the earlier reduction. |
| 41 | Crosshair consistency | Defect | Edited | [character_controller.cpp L3712](../src/gameplay/character_controller.cpp#L3712) · Use one segment origin and basis for game hits and visible trails. |
| 42 | Transparent layers | Changed | Retained | [gbuffer_body.glsl L577](../shaders/gbuffer_body.glsl#L577) · The transparent continuation already advances the current primary ray. |
| 43 | Temporal reprojection | Risk | Edited | [gbuffer_body.glsl L467](../shaders/gbuffer_body.glsl#L467) · Mark the actual overlay contribution separately from reflected light. Apply the same history rejection to sky and geometry. This remains a temporal heuristic. |
| 44 | Animated lens state | Changed | Retained | [character_controller.cpp L2874](../src/gameplay/character_controller.cpp#L2874) · View and pose already gate lens state. |
| 45 | Pose discontinuity | Defect | Edited | [character_controller.cpp L2754](../src/gameplay/character_controller.cpp#L2754) · Blend the pose continuously as wall proximity changes. |
| 46 | Queued input | Defect | Edited | [controller.cpp L923](../src/gameplay/controller.cpp#L923) · Separate a pending accepted tap from the held-input lock. Observation consumes it. |
| 47 | Crouched wall check | Defect | Edited | [character_controller.cpp L2706](../src/gameplay/character_controller.cpp#L2706) · Use animated chest height for the wall query. |
| 48 | Mesh simplification | Risk | Edited | [build_vehicles_rt.py L133](../src/scene/isla_vista/build_vehicles_rt.py#L133) · Bound simplification cost and sample both directed surface distances. Reject results exceeding the part-scaled 0.5–4 mm tolerance. Preserve explicit UV seams. |
| 49 | Material export | Defect | Edited | [build_vehicles_rt.py L222](../src/scene/isla_vista/build_vehicles_rt.py#L222) · Forward map channels and alpha settings. Preserve UVs even without a base map. |
| 50 | RAV4 panels | Changed | Retained | [build_vehicles_rt.py L654](../src/scene/isla_vista/build_vehicles_rt.py#L654) · Named fixed panes remain distinct from body panels. |
| 51 | RAV4 wheel wells | Changed | Edited | [build_vehicles_rt.py L636](../src/scene/isla_vista/build_vehicles_rt.py#L636) · Exclude wheel housings and trim from the steering prefix as well as the wheel groups. |
| 52 | RAV4 paint and lamps | Risk | Edited | [build_vehicles_rt.py L663](../src/scene/isla_vista/build_vehicles_rt.py#L663) · Narrow lamp membership, exclude brackets and housings, and retain paint budget floors. |
| 53 | Supra grouping | Risk | Edited | [vehicle_sim.cpp L395](../src/gameplay/vehicle_sim.cpp#L395) · Moving door glazing follows its hinge and responds to side-glass visibility. Requires regenerated vehicle assets. |
| 54 | Willys grouping | Risk | Edited | [build_vehicles_rt.py L373](../src/scene/isla_vista/build_vehicles_rt.py#L373) · Recover disconnected islands in merged controls and classify against the authored hub and axis. |
| 55 | Door pivots | Risk | Edited | [build_vehicles_rt.py L472](../src/scene/isla_vista/build_vehicles_rt.py#L472) · Exclude outboard trim from fallback bounds. Report an invalid trim-only door instead of inventing its pivot. |
| 56 | Steering axis | Changed | Retained | [vehicle_sim.cpp L1183](../src/gameplay/vehicle_sim.cpp#L1183) · Retain the shared steering-axis convention. |
| 57 | Crash deformation | Risk | Edited | [vehicle_sim.cpp L1144](../src/gameplay/vehicle_sim.cpp#L1144) · Compress each end toward a fixed cabin-side seam. This is a visual deformation model. |
| 58 | Center of gravity | Changed | Retained | [vehicle_sim.cpp L332](../src/gameplay/vehicle_sim.cpp#L332) · The longitudinal center-of-gravity offset is already applied. |
| 59 | Drivetrain | Changed | Retained | [vehicle_sim.cpp L758](../src/gameplay/vehicle_sim.cpp#L758) · Keep the existing traction, shift and stability modulation. |
| 60 | Brake and reverse | Risk | Edited | [vehicle_sim.cpp L660](../src/gameplay/vehicle_sim.cpp#L660) · Braking from motion disarms reverse until release and another press. A deliberate hold from rest still selects reverse. |
| 61 | Steering bias | Defect | Edited | [vehicle_sim.cpp L991](../src/gameplay/vehicle_sim.cpp#L991) · Accumulate signed lateral damage. Symmetric front impact has no automatic steering sign. |
| 62 | Wheel contact | Defect | Edited | [vehicle_sim.cpp L1423](../src/gameplay/vehicle_sim.cpp#L1423) · Recompute four wheel contacts at each substep and reset stale road gradients. |
| 63 | Chassis pivot | Changed | Retained | [vehicle_sim.cpp L1130](../src/gameplay/vehicle_sim.cpp#L1130) · The sprung chassis uses the offset center-of-gravity pivot. |
| 64 | Vehicle collision | Defect | Edited | [vehicle_sim.cpp L1104](../src/gameplay/vehicle_sim.cpp#L1104) · Use relative point velocities, inverse masses and yaw inertia. Skip separating impulses. |
| 65 | Enter and exit | Defect | Edited | [vehicle_sim.cpp L526](../src/gameplay/vehicle_sim.cpp#L526) · Check entry and exit routes, support slope, standing room and nearby vehicles. Refuse ordinary exits with no valid candidate. |
| 66 | Chase camera | Defect | Edited | [vehicle_sim.cpp L1551](../src/gameplay/vehicle_sim.cpp#L1551) · Sphere-sweep the arm, contract immediately and sweep the resulting interpolated position. |
| 67 | Engine synthesis | Changed | Retained | [weapon_audio.hpp L1036](../src/gameplay/weapon_audio.hpp#L1036) · The current mixer already uses periodic pulses and resonant filtering. Timbre remains a listening check. |
| 68 | Turbo and overrun | Changed | Retained | [weapon_audio.hpp L1041](../src/gameplay/weapon_audio.hpp#L1041) · The turbo and overrun branches have evolving phase and envelopes. |
| 69 | Reflections | Risk | Edited | [weapon_audio.hpp L1126](../src/gameplay/weapon_audio.hpp#L1126) · Smooth direct stereo pan and cabin filtering per sample. |
| 70 | Tire audio | Defect | Edited | [vehicle_sim.cpp L1299](../src/gameplay/vehicle_sim.cpp#L1299) · Only wheels touching the ground contribute tire and surface cues. |
| 71 | Suspension audio | Risk | Edited | [vehicle_sim.cpp L1449](../src/gameplay/vehicle_sim.cpp#L1449) · Track actual load change and relative suspension speed. |
| 72 | Starter and mute | Risk | Edited | [weapon_audio.hpp L988](../src/gameplay/weapon_audio.hpp#L988) · Start the continuous fade from the remaining vehicle envelope. Retain the mute ramp. Audible transitions need listening. |
| 73 | One-shot phase | Changed | Retained | [weapon_audio.hpp L542](../src/gameplay/weapon_audio.hpp#L542) · Retain stepped oscillator phase for the changed one-shot paths. |
| 74 | Audio startup | Defect | Edited | [weapon_audio.hpp L813](../src/gameplay/weapon_audio.hpp#L813) · Accept startup events in the bounded voice queue. The audio thread constructs banks before consuming events. |
| 75 | Effect geometry | Defect | Edited | [showcases.cpp L2939](../src/scene/showcases.cpp#L2939) · Generate effect silhouettes from profiles. Keep 12 independent event slots and use fractured debris geometry. |
| 76 | Surface marks | Defect | Edited | [destruction.cpp L232](../src/gameplay/destruction.cpp#L232) · Right-handed decal basis, submillimeter separation and door-relative attachment. |
| 77 | Glass state | Defect | Edited | [physics.cpp L1318](../src/physics/physics.cpp#L1318) · Separate rails and glass during contact. Remember a broken pane on every spring update, snap and settle. |
| 78 | Fragment motion | Defect | Edited | [destruction.cpp L459](../src/gameplay/destruction.cpp#L459) · Initialize recycled history from the new pose. Small moving fragments sweep the scene instead of following a player-height floor. |
| 79 | Vehicle effects | Defect | Edited | [character_controller.cpp L3699](../src/gameplay/character_controller.cpp#L3699) · Disable the coarse vehicle query when a detailed query runs in parallel. |
| 80 | Flash lifetime | Changed | Retained | [character_controller.cpp L1167](../src/gameplay/character_controller.cpp#L1167) · Keep the first-frame lifetime guard and separate street light cap. |
| 81 | 6570 interior | Risk | Edited | [world_upgrade.cpp L1823](../src/scene/isla_vista/world_upgrade.cpp#L1823) · The old cabinet lid crossed the bowl. The island now has an open rim, wall relief and sloping drain. Other interior clearances still require inspection. |
| 82 | Play exit | Risk | Edited | [controller.cpp L77](../src/gameplay/controller.cpp#L77) · Require scene and physics arguments at exit call sites, including the walk harness. Clear all overlapping effect slots. |
| 83 | Reload and light slots | Changed | Retained | [app_entry.cpp L2190](../src/app_entry.cpp#L2190) · The existing reload path clears runtime references and invalidates dynamic light slots. |
| 84 | HUD timing | Defect | Edited | [app_entry.cpp L2481](../src/app_entry.cpp#L2481) · Issue street HUD drawing after gameplay observation and close ImGui frames before scene-switch paths. |
| 85 | Texture and editor state | Risk | Edited | [destruction.cpp L175](../src/gameplay/destruction.cpp#L175) · Use explicit effect membership for collision and static light exclusions. Keep existing texture and editor fixes. |
| 86 | Restored loading flag | Defect | Edited | [app_entry.cpp L2236](../src/app_entry.cpp#L2236) · Keep the newly initialized scene’s loading state when restoring saved game fields. |
| 87 | Vehicle restore | Risk | Edited | [app_entry.cpp L2098](../src/app_entry.cpp#L2098) · Defer private handoff while seated or transitioning. This avoids restoring a seat coordinate as an on-foot spawn. |
| 88 | Animation phase | Risk | Edited | [controller.cpp L938](../src/gameplay/controller.cpp#L938) · Normalize animation against the actual duration and clamp to the unit interval. |
| 89 | Exit prompt | Defect | Edited | [vehicle_sim.cpp L515](../src/gameplay/vehicle_sim.cpp#L515) · Use the same inclusive 4.5 m/s limit in prompt and action. |
| 90 | Pair update order | Defect | Edited | [vehicle_sim.cpp L1455](../src/gameplay/vehicle_sim.cpp#L1455) · Integrate every vehicle, solve each unordered pair once per substep and publish all poses afterward. |
| 91 | Coupled controls | Risk | Edited | [controller.cpp L643](../src/gameplay/controller.cpp#L643) · L controls lights. B changes the RAV4 drivetrain lock only. |
| 92 | Driver pose | Defect | Edited | [character_controller.cpp L1357](../src/gameplay/character_controller.cpp#L1357) · Use the interpolated location with a seated blend and bind-pose hip correction. |
| 93 | Clock mismatch | Defect | Edited | [vehicle_sim.cpp L1334](../src/gameplay/vehicle_sim.cpp#L1334) · Character and vehicle simulation share a 100 ms cap. Zero duration advances neither. |
| 94 | Leaking tire sleep | Defect | Edited | [vehicle_sim.cpp L1394](../src/gameplay/vehicle_sim.cpp#L1394) · Keep parked cars awake while any leaking tire has positive gauge pressure. |
| 95 | Stale hit metadata | Defect | Edited | [physics.cpp L1674](../src/physics/physics.cpp#L1674) · Clear door metadata when a nearer skinned hit replaces it. |
| 96 | Ignored entities | Defect | Edited | [physics.cpp L1622](../src/physics/physics.cpp#L1622) · Exclude the leaf when a member appears in the ignored entity set. |
| 97 | Camera orbit | Risk | Edited | [vehicle_sim.cpp L1561](../src/gameplay/vehicle_sim.cpp#L1561) · Sweep the previous camera to its proposed position and then ensure a clear arm from the pivot. |
| 98 | Audio timestamps | Defect | Edited | [weapon_audio.hpp L820](../src/gameplay/weapon_audio.hpp#L820) · Serialize duplicate checks with slot reservation. Reject equal, older and sub-window timestamps. |

## Scope and remaining evidence

Current GLBs and desktop executables remain unchanged. Confirm the moving nodes, surface clearances, cabin deformation and apartment geometry after export and build. The contact models approximate real surfaces. The shader uses history rejection on altered rays. The editor defers private handoff during a vehicle session, so a waiting job may wait longer. Engine tone and transition quality require listening. All new tunings are provisional until gameplay testing.

## Closed-book exercise

Trace a frame where the player walks from the breezeway onto grass, approaches a sliding door, enters a car, hits another car off-center, switches cameras and exits. Where is support accepted, where do collision identities change, which velocities enter the impulse, when are poses published, and when is the HUD allowed to display observed state? What changes if a private handoff is requested while driving?

[Separate answer key](isla98-key.md)
