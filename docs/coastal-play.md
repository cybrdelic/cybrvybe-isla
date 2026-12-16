# Coastal Play

Checkpoint before these changes is out/checkpoints/before-coastal-20261215-024545. Extract restore.zip to a separate directory and compare with sha256.json before replacing any files.

## Controls
- In Street or Sport mode, steer and tap R1 to initiate a drift. Throttle sustains the request. Countersteering trims it. A fresh pull of R1 while steering decisively the other way requests a transfer. Lift to straighten.
- Use E or D-pad right facing a dining chair in the west kitchen to push it. The same button opens the upstairs east wardrobe. Stand clear of its tracks. Use the normal street layout save to record changes.
- During Play a six-minute weather cycle drives rain, wetness, wind and cloud. The daylight cycle lasts twenty minutes and ranges from warm low sun to daylight. It does not simulate night.
- The chase camera waits briefly after manual orbit. Rear glance overrides camera interpolation. The ocean uses the existing Pacific mesh and adds short-lived surface wakes on contact near sea level. There is no swimming or buoyancy simulation.

## Limits
The structural graph covers connected members of the 6570 interior and roof upgrade. World-space cuts use up to 48 resident meshes with 32,768 triangles in the largest slot. Falling members are limited to 4,096 triangles and 18 m diagonal. The 96-piece pool recycles old pieces. A resting fragment over 13 cm radius and 0.4 kg joins world collision. Saving prioritizes heavier sleeping fragments after edits and door states, within the 4,096-record layout file. Earlier layouts with merged interior mesh names may skip edits on replaced meshes. No frame or game feel claims were measured.

## Closed-book exercise
Trace a countersteered slide from dry pavement into a rain shower, followed by a handbrake transfer and a collision with an interior member. What changes instantly and what changes gradually? Describe how contact points, support loss, visual meshes, collision and layout restoration interact. Explain why a missing support should not drop an object still supported at another corner. Predict what happens when the weather clears and a player switches views beside a wall.
