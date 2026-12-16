# El Nido Lane and Sabado Tarde Road

## Reach the neighborhood

Start on Del Playa. Turn inland at El Embarcadero, then take the first right onto El Nido. Follow the lane around the northeast turn and come back west on Sabado Tarde. The extension includes the band between the lane and Del Playa as well as the inland loop. It ends at the surveyed campus-side bend. The residential street does not continue through to the bluff.

## Evidence and constraints

Use [the local comparison](../out/blocks/review.html) and [source index](../out/blocks/coverage.json). The source photos stay separate from game assets. The attribution for mapped data is [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. The survey, aerial and lidar surface grid are in the sibling isla-63 project. Individual photo dates and reuse rights are unverified. The missing listing faces, rear elevations, interiors and planting species remain inferred. The 6520 listing shows neighboring structures and its plaque needs a second independent check. A 6522 search hit for the wrong street was discarded.

The earlier Del Playa asset is the baseline. A continuous curved right of way should preserve the old west approaches, remove end caps, and avoid overlapping triangles under the bend. Separate overlapping road ribbons can leave a curb across the turn. Instead the generator offsets one centerline, intersects its successive bands with a replacement area and uses a local grade function near access mouths. The native test probes three lateral offsets including the joins. A height change above 170 mm exceeds the planned curb and is a failure. It caught two missed contacts and raised strips on the old Sabado approach. That approach was recut. The tests do not certify vehicle dynamics or every sidewalk.

Street names plus OSM way IDs identify wings. The facade operations cut actual openings and return the joinery into the wall. Roof height samples, floor count, entrance edge, stair footprint and taper can differ independently. The original protected source photographs and Blender benchmark are untouched. The fit study solves the same six image points twice with a level camera and with pitch and roll. Two held-out features test extrapolation. Camera residuals are in pixels and include landmark, lens and geometry uncertainty. The fits are approximate. Some repeated furnishings and structural details remain. Most rooms lack measured plans.

## Surface and vegetation checks

The first extension applied 0.42 UV units per metre to every horizontal face. The original block uses the same texture indices for Cast and 6570 broom, Kerb and 6570 rolled, Chip seal and 6570 asphalt. Their original glTF texture indices are 123, 126 and 129. The matching normal textures are 124, 127 and 130. Matching texture identity alone missed the scale error.

The revised surface mapping uses the original tilted charts for concrete and gutter, and the metre-based asphalt chart. The C++ check compares UV change against edge length on nearly horizontal loaded road faces longer than 18 cm. A tolerance of 0.018 UV units per metre accounts for crossfall, the crown and float quantization. Weathering and local repairs from the original street can still differ. Parking extents use mapped ways 627434829 through 627434831. The new walk has cross joints cut into the surface.

The 6570 West, Court left, Court right and Path specimens retain their original material splits and mesh data. Each copy has its own transform about a measured root position. Check the entire crown after the wind partition, because reusing the source mesh for the first animated frond would otherwise discard the rest of the shared crown. The original specimens retain their per-frond simulation and the copies have synchronized crown and sheath movement. The pre-existing street tree layer and new mapped sites were checked for duplicate roots and conflicts with the road and footprints. Heights, species and relocated positions are estimates.

## Reproduce from cybrvybe-isla

1. Run `python scripts/build_del_playa_east.py`. This uses scripts/el_nido.py, the local survey and the original tour frame. It writes IVE4, the placement manifest and HUD outlines. The loader requires matching asset and executable versions.
2. Use `python src/scene/isla_vista/publish_studio.py --keep-window`, then `python scripts/check_del_playa.py`. The independent packed triangle test covers every internal stair and pendant. The native check uses the loaded collision world, actual door leaves, roads, glass and tire geometry.
3. Run `python scripts/el_nido_cameras.py` with the photographs in out/blocks. Run Blender 4.5 in background mode with factory startup and scripts/el_nido_cycles.py. It renders six CPU clay diagnostics. Only packed geometry is included. The studio views also include the older district, foliage, glass and doors.
4. Run `python scripts/el_nido_review.py` after the private captures. The gallery links local artifacts and the original listing pages. It does not upload the sources. Performance was left for user testing.

The rollback archive is out/checkpoints/blocks-20261215-122351.zip. Extract it separately and restore the previous source, HUD, game binaries and del_playa_east asset as a set. It is a selective checkpoint. It does not contain the whole project.

## Closed-book exercise

Trace a Sabado Tarde wing from the OSM record through entry selection and opening subtraction to its moving collider, map outline and private camera. Where can an El Nido address with the same number be misassigned? Why can a smaller training residual leave an incorrect balcony? How would you distinguish a disconnected roadway from a blocked door? Compare with [the answer key](el-nido-key.md).
