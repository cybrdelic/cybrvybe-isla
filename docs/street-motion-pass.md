# Isla Vista movement and interaction pass

This is a source checkpoint. Studio, the desktop executable and renderer settings are untouched. No gameplay capture, sound audition, frame measurement, full link or publishing was performed.

## Controls and saved data

* F7 starts or cancels a courier job. Collect the parcel on foot at East Walk, board any of the three vehicles, stop by the west curb for 0.75 s and deliver on foot at West Palms. The 120 s timer starts at pickup. Leaving the car before stopping fails the job. Time and new vehicle damage reduce the score. The job uses the compass, radar, world marker and HUD. It has no carried parcel model. Avoid starting a time trial during a job as the courier marker takes priority.
* F8 saves the current door targets, hinge directions and discrete broken panes. Entering Play loads this layout. The normal door springs move toward restored targets. Exiting Play restores the editor's original door positions and the visibility flags of panes broken in Play. Movable fragments are transient. Opening a saved door from a changed map may be skipped if its label or pivot has changed.
* Saved files are under %LOCALAPPDATA%/Cybrvybe/IslaVista. The layout uses street-layout.txt and courier records use courier.txt. Live checks skip these files.
* E or the gamepad west button still interacts with doors. With empty hands and an anchor in range the animation tracks the moving leaf. No new key is needed. Hand contact uses the existing interaction pose. Some authored anchors are leaf midpoints. True handle contact is unverified.

## Mechanisms and expected behavior

### Motion

The previous stair probes used body yaw, the crouch collider changed height abruptly, and a high floor probe could select furniture. The movement frame now uses actual velocity above 0.25 m/s, then falls back to input. The lateral axis remains anatomical during backpedaling. The speed cap acts on the horizontal vector before external impulses. At rest a nearby tread does not advance the gait. Stance capture rejects implausible floor heights, and lateral steps sample each foot separately. The standing transition checks overhead clearance. The collision height follows smoothstep.

The 100 ms grace window only applies after an unpowered drop. A descending press can be held for 120 ms until touchdown, including slow landings. A low ceiling, crouch or hard fall can veto the buffered jump. Standing takeoffs preserve horizontal velocity. Crouch and sprint held state now survives the physics update through posing and camera framing. The curb filter advances once per frame along travel. Knee absorption uses a closed-form critically damped spring. Foot contacts use load transfer with hysteresis and a cooldown. A short ray under the loaded foot selects a procedural hard surface, grass, wood or metal sound.

### Actions and destruction

The action timer returns start, insertion, completion and empty events. Interruptions never emit completion. Input claimed by a vehicle or door is unavailable for another interaction. The same state drives HUD progress and pose phase. No real-world weapon functionality is modeled by these changes.

The 32 glass outlines come from half-plane clipping using a shared set of seeds. Every fragment rotates around its own area centroid. Sliding door fragments start in the current collider frame and scale to its opening. The same pool can be reused without assuming its cursor starts at zero. Debris uses tapered fracture outlines. Flat fragments settle on the contact plane and periodically recheck support. A moving shattered slider tests distance to its remaining perimeter. The fragments use center sweeps during flight, so edge contact on a large spinning fragment is approximate.

## Reproduction

From cybrvybe-isla, run the following offline commands with the existing MSVC and CMake setup.

    python scripts/check_street_motion.py --syntax
    python scripts/check_isla98.py
    python scripts/check_handling.py

The motion tests compare speed against a circular bound in 360 directions, spring displacement and velocity against the analytic solution at 100 ms, event counts at 30, 60 and 144 updates per second, and glass coverage at 10,403 points. The pane area tolerance is 0.00001 in normalized coordinates for single-precision bisector intersections. The door test uses 0.3/0.4/0.5 m triangle geometry. Save tests check round trips, duplicates, unknown versions, truncation and invalid boolean values. The courier test checks wrong-floor pickup, speed, handoff, exit, scoring and record persistence.

## Scope remaining

The current code does not implement a complete avatar reanimation, prone locomotion, furniture and window traversal, a full population and traffic system, property ownership, garages, vehicle recovery, a campaign, cinematic replay, structural building fracture, detached car panels, weather-dependent surface simulation, skid-mark and smoke rendering, or a complete world save. Recorded vehicle sound banks were not added. Existing authored character, hand and vehicle geometry still needs multi-angle in-game review. The numerical tests cannot certify visual quality, input feel, real-world route accessibility, audio balance or rendering performance.

## Closed-book exercise

Trace a sideways stair approach while holding crouch. Explain how the next foot target is determined, when a footstep should play, and what blocks standing beneath a lintel. Then describe what happens to a shattered sliding door when it moves, when F8 is pressed, when Play exits and when it starts again. Explain which parts can be proven offline.
