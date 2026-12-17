# Isla Vista v4.2 | CPU polish report

Reviewed v4.1 captures 05, 07 and 08. No engine, Studio or GPU renderer was launched. No desktop promotion or push.

1. **Trees** — IVC2 stores 347 placements grouped by kind, with no baked tree faces. The loader reuses existing mesh and material IDs for Street crowns 1/3/5, shore palms 7505/7510 and two Palm 70 specimens. The five non-palm kinds share three broadleaf forms, so pine and cypress are visual substitutes. Groundcover uses curved, tapered blades including simplified sage.
2. **Santa Ynez** — A 64 × 24 grid covers X −650 to 1650 and Z −1220 to −520 m. Its peak is 169.7 m. Shared indices within chunks and area-weighted normals across seams support olive and sandstone shading with a distance tint approximating haze. The terrain is procedural. Two untextured CPU projections checked the silhouette.
3. **Water** — Tag 27 combines four warped wave directions and three octaves of wind chop. Shore distance approximates depth. Foam is restricted to the nearshore band within Z 88–135. The lagoon uses a separate low-amplitude teal response with no foam.
4. **Lawns and path** — Tag 42 blends olive and dry grass patches with distance-faded blade normals and roughness from 0.84 to 0.96. The Lookout path curves and widens into the Camino landing.

## CPU checks

- Rebuilt coast.ivc. check_coast.py screened 761 tree sites with zero shoreline, lagoon or stair violations, 2.409 m minimum clearance and zero apron gaps. Maximum estimated chunk sizes were 1,661,988 bytes for coast and 2,115,072 for east.
- glslang compiled all 30 stages to SPIR-V. All 51 synchronized sources matched byte for byte.
- Ninja stalled before compilation. Its generated pending commands ran directly under the CPU publisher lock. MSVC compiled 13 units and linked build-fast/cybrvybe_engine.exe with exit 0 and compiler warnings. Ninja may repeat work because this bypassed its completion log.
- The default vehicle set still exceeds the 650,000 triangle desktop gate at 1,994,686. The optimized set has 593,000. Vehicles were unchanged.

IVC1-only hosts cannot read this IVC2 bake. The shared Studio binary was left untouched. Final material appearance, runtime tree assembly, BLAS allocation, frame times and desktop gates remain unverified. No additional botanical meshes are created by the loader.
