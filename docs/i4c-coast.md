# I4-C CPU handoff

The engine reads assets/isla_vista/coast.ivc relative to the repository shader directory. The assets directory is ignored by Git. Recreate the local file with `python scripts/bake_coast.py` using NumPy, Matplotlib and Shapely 2.1 with constrained triangulation support. Run `python scripts/check_coast.py` from the repository root. The existing block.gltf, block.bin, del_playa_east.ivm and vehicles_opt GLBs are required.

## Camera suggestions

World coordinates use metres in X, Y, Z order. These are proposed views for Antigravity, with a 20.25 mm sensor height. No existing preset numbers changed.

| View | Eye | Target | Focal length |
| --- | --- | --- | --- |
| Camino and Sea Lookout toward the Pacific | 28, 10, 48 | 20, -2, 78 | 17 mm |
| Beach toward Camino and the bluff | 30, -8.65, 93 | 21, -4.4, 80.5 | 17 mm |
| Lagoon and bike plaza toward Storke | 824, 72, 227 | 724, 10, 61 | 18 mm |

## Site anchors

| Access | Upper approach | First nosing | Toe centre before the side apron |
| --- | --- | --- | --- |
| Camino Pescadero | 17.59, -0.35, 66 | 18.39, -0.35, 81.4 | 24.49, -9.85, 88 |
| El Embarcadero | 219.59, -0.35, 93 | 220.39, -0.35, 108.1 | 226.49, -9.85, 114 |
| West headland | -19.41, -0.35, 70 | -18.61, -0.35, 78.9 | -12.51, -9.85, 98 |

Each stair turns twice, with 18, 17 and 18 rises of 0.179245 m over 0.29 m runs. Intermediate decks are at -3.576415 and -6.623585 m. The continuous inclined decks support walking. The individual nosings are excluded from physics. Each apron reaches 1.55 m beyond the requested toe station and returns 4.8 m toward negative X to reach the lower surveyed sand. West reaches the intertidal zone. The on-foot rescue threshold is -12 m in the coastal strip and -4 m around the sunken plaza. The vehicle suspension reset retains its -2.5 m threshold.

| Park | Lawn footprint X by Z |
| --- | --- |
| Sea Lookout | 12–30 by 24–74 |
| Walter Capps | -76 to -4 by 20–72 |
| Campus edge | 212–268 by 67–99 |
| Anisq'Oyo' | 150–210 by -95 to -55 |

The lawn footprints stop inland of the cliff. The parks share five botanical templates, seating, racks and fence sections. The Anisq'Oyo' bowl is a raised rim around the existing terrain. The three stairs use a common structural design with different finishes and west rope rails. The shower is a static fixture. Wrack, vegetation and signs are modeled details. The architecture and planting are design interpretations of the requested dimensions without field or photo matching.

| Campus feature | World coordinates |
| --- | --- |
| Ocean Road join | 448, -0.46, 91.77 |
| New Manzanita dorm footprint origins X,Z | 458,106 and 461,128 and 533,106 |
| Lagoon centre | 722, -2.2, 164 |
| Lagoon crossing | X 617–620, Z 112–215 |
| Bike circles | X 604, 706 and 782 at Z 65 |
| Henley median sign | 621, 1.4, -112 |
| Storke shaft centre | X 719, Z 5, Y -0.35 to 52.65 |
| Plaza floor centre | 743, -2.45, 5 |
| UCen and library footprint centres X,Z | 678.5,-1.5 and 805.5,-9.5 |

Campus buildings are exterior shells. The lagoon uses a static tag 25 sheet and a sloped rim. The Campus Point bluff lip spans X 540–900 at Z 220. The eroded face and sediment extend beyond the rim to about Z 242. There is no extension of the animated Pacific or walking route below this new cliff. The bike lanes are painted geometry without bike traffic simulation. The five existing survey dorms remain in the east asset. The Ocean Road alignment bends around their footprint bounds.

## CPU evidence

The build-fast Release graph for cybrvybe_engine was executed under the publisher lock. Ninja stalled before dispatch. The fallback executed its dry-run commands directly in build-fast using the MSVC environment, including the shader synchronization and vs_link_exe command. All 15 jobs returned zero. Ninja may schedule those jobs again because the fallback does not update its dependency log. The executable SHA-256 is 5DE3918FFBC25627C0910CCA69DDB120AC83D50338402C6B4FC672239728D9A7. The 27 compute and three ray-generation stages compiled with standalone glslang for Vulkan 1.3. Source synchronization covers all 51 shader files. SPIR-V and job logs are in out/i4c. No engine, Studio, GPU renderer or runtime shader cache was launched.

| Static input | Chunks | Source triangles | Maximum triangles | Worst-case vertex and index bytes per chunk |
| --- | ---: | ---: | ---: | ---: |
| Coast, parks and campus | 848 | 96,240 | 7,343 | 1,497,972 |
| East IVE4 | 3,529 | 1,813,964 | 10,368 | 2,115,072 |

The new asset contains 512,436 triangles counting placements. East counts cover static source groups only, excluding runtime doors, lamps and garden instances. The upper bound uses three unshared 64-byte vertices and three 32-bit indices per triangle. It excludes acceleration structures, allocator overhead and textures. The audit checks finite coordinates, projected UVs and deck slopes. Route samples every 5 cm or less over generated geometry and source sand found at most 3.08 cm height change and zero final sand gap. This is a centreline test without a live capsule, legacy obstacles or tide animation. CPU untextured projections are in out/i4c/sections.png.

IV_DISABLE_EAST_BLOCK disables the east survey. IV_FULL_SOD preserves the original blades. IV_CLASS_A_VEHICLES selects the 1,994,686-triangle full vehicle files. The default optimized four files contain normal attributes and total 593,000 triangles. They reduce exterior detail too. Paint and glazing selected by the existing rebuild script alone accounted for 1,164,154 full-detail triangles, so trimming interiors alone could not achieve 650,000. No GLBs were overwritten.

The base road has 16,247,786 triangles and the growth variant has 17,589,059. Both exceed the existing six-million clustering guard and are unchanged. The base sod has 964,080 unique source triangles across 78 shared meshes. The loader samples connected components at approximately one quarter density. Placement counts overstate the potential memory saving.

For eligible static, single-owner district cells the overlap path can move shading buffers beyond the cell radius plus 148 m, or 96 m under pressure. IV_FIXED_GEOMETRY disables registration. Shared templates remain local. The existing 256 MiB remote cap and per-frame copy limits still apply. This does not evict BLAS or eliminate initial build cost. GPU memory, frame rate, surface quality, collision clearance, scene alignment, actual page moves, shader specialization, TLAS builds, dynamic refits and all promotion gates remain unverified. No desktop promotion was performed.
