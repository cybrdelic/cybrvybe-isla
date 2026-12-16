# Isla Vista gameplay checks

The December 14 Antigravity session ended during a review of destruction, the HUD and reloads. Its earlier v18 frame timings predate the current assets and code.

## Reproduce

Run these from the project root in an x64 Visual Studio developer prompt.

```bat
cl /nologo /O2 /EHsc /std:c++20 scripts\check_resume.cpp /Foout\check_resume.obj /Feout\check_resume.exe
out\check_resume.exe
python scripts/check_vehicle_bakes.py
python scripts/check_collision_cache.py
python scripts/check_instance_collection.py
python scripts/check_street_clusters.py
python scripts/check_street_game.py
```

The MSVC test uses assertions. Keep them enabled. The first trial warms the CPU. The next three runs took 23.1, 29.0 and 33.1 ms for 480,000 synthetic samples while other checks were running. These timings cover the pulse generator alone. The old waveform averaged 0.562 to 1.265 across three engines and three load levels. The revised waveform averaged within 0.00000002 of zero. The test compares each sample to an independent all-cylinder sum with numerical mean subtraction. The 0.000001 tolerance allows single-precision rounding.

The height check covers zero through four supported wheels. At 2 m/s downward for 10 ms the chassis must descend 20 mm. The old airborne branch moved both the reference origin and chassis by 20 mm each. The new calculation preserves all hub positions to 0.001 mm when the origin moves. The support test places a ceiling at 2.1 m over a 0.9 m drop and checks the floor, a curb, flat ground and a complete miss.

The vehicle check renders three untextured CPU projections of each baked mesh into `out/resume-clay.png`. It compares the twelve wheel pivots to the bake manifest within 1 mm, allowing rounding in the serialized coordinates. The triangle counts are 262594, 290287 and 136514. The views show intact silhouettes and attached wheels. The depth sorting can leave speckling around overlapping panels. These views do not exercise the runtime rig.

## Remaining live checks

The render switch was off. With Studio available in standby, use private Play for matched-camera walk, camera, actions, momentum and driving runs. Check both directions at the 6570 sliders, a diagonal approach to the garden gate, grass seams, stair landings, ragdoll contacts, held-item clipping, debris on balconies and a reload after leaving Play. Listen for idle buzz and transition clicks on all three vehicles. Compare presented frame times with equal settings. No new FPS, subjective audio or complete audit sign-off is established by the CPU tests.

## Closed-book exercise

Trace a player crossing a slider and dropping off a curb, entering a car, losing contact at one wheel and then all four, returning to the editor and accepting a reload. Which measurements prevent false support, which coordinates must remain continuous, when does the HUD read the simulation, and which IDs become invalid?
