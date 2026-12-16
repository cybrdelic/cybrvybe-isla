# Del Playa towards UCSB

This records the first coastal expansion. For the current combined asset and test procedure see [El Nido and Sabado Tarde](el-nido.md).

## Visit

Follow Del Playa in the direction of decreasing house numbers, past El Embarcadero. The east extension starts at world X 257. The new road ends near X 448. At 6518 look for the blue board-and-batten house. Across the road at 6521, check the covered court and the ocean-side deck. Entries use the existing door interaction. The editor also has presets for 6563, the road, 6518, 6521 and the bluff.

## What the evidence supports

The previous scene remains the source for existing houses. The district pass separates sharp edges, removes coincident faces within individual material meshes, calibrates material families and extends contact shading. The old red balcony is the measured bay at 6563. Each of its eight panels had eight shared corners with nearly diagonal normals. The CPU check compares the final 96 triangle normals with every corner normal. A dot product above .999 excludes those diagonal normals. The photographed house at 6553 instead has a red door and circular gable window.

The local reference set is in isla-63/street/photos. I used 6563-00 for the bay, 6518-00 for the blue siding and balcony and 6521-00 through 6521-11 for rooflines, carport, railing, rear terrace and interior details. The photographs are inspection references only. The archive does not establish capture dates or rights for redistribution. The 6598 reference and model comparison are the existing quality benchmark. These views do not establish the exact layouts behind the street fronts.

The extension uses [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL, from the local openstreetmap.json and the project's ground and surface grid. The generator checks its projection against the original block's mapped building centroids within 3 mm. This tests numerical registration against the same source, not real-world surveying accuracy. The manifest records 26 building way IDs, including separate wings sharing 6528 and 6534, plus 21 access links. Roof heights are estimated from grid samples. Most elevations, rooms, fittings and tree species are inferred. The east road and coast are finite. There is no UCSB campus build in this change.

## Lighting

The original coastal file ended with 192 pendant source positions. The CPU audit reconstructs the emitter location 96 mm below each lowest shade rim and requires agreement within 0.1 mm. Each camera selects up to six nearest fixtures inside 14 m after reserving space for gameplay lights. A separate buffer at binding 14 lets the agent inspect a different room without moving the player. This local selection can omit distant lights seen through open windows.

## Reproduction

Use the cybrvybe-isla root. The input survey lives in the sibling isla-63 tree.

1. Run `python scripts/build_del_playa_east.py` to regenerate the combined IVE4 geometry, JSON provenance and HUD outlines. Requires NumPy and Shapely 2.1.
2. Build with `python src/scene/isla_vista/publish_studio.py --keep-window`. The engine reads assets/isla_vista/del_playa_east.ivm at launch. It validates all groups before cutting the original end cap.
3. Run `python scripts/check_del_playa.py`. The Python stage intersects the packed triangles directly. The C++ stage links the published objects, opens the doors and checks scene collision, glazing and actual tire vertices. A 165 mm road limit allows the authored 150 mm curb with a small margin. The static wheel grounding check allows 9 mm of mesh and contact discretization. These are geometry tests, not motion or frame-rate tests.
4. Run `python scripts/check_del_playa_views.py` for CPU untextured diagnostics of the bay, cars, rooms and extension. These diagrams omit transparent panels in the extension and omit dynamic entries and vegetation instances. Use the Studio agent queue for material and lighting checks.
5. Run `python scripts/check_drive_fracture.py` and `python scripts/check_street_game.py` for existing vehicle and gameplay regression suites.

## Checkpoint

The pre-edit source and binary archive is out/checkpoints/district-20261215-113224.zip. Extract separately and compare before restoring. It covers existing engine and game source, shaders, scripts, vehicle GLBs and published binaries. It is not a full asset backup. The original block files were retained. The new generated extension is only loaded by the updated code.

## Closed-book exercise

Explain why 6563 could have flat pane positions and curved reflections. Trace one mapped entry from source footprint to visible frame and collision. Explain why checking an open angle alone missed 6503 and how to independently verify a tire contact. Finally, name one aspect of the new houses that still needs photographic evidence.
