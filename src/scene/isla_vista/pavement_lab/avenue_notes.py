"""Generate an audit from the exact recorded runs."""
import json,sys
from avenue_shots import work,lab,digest
def read(name):return json.loads((work/(name+'.json')).read_text())
a=read('captures');m=read('mesh');e=read('evidence')
total=sum(e['surface']);deep=sum(e['over5']);changed=sum(e['changed'])
assert len(e['changed'])==70 and min(e['changed'])>0
assert sum(row[1] for row in e['orientation'])==0
times=[]
for key in ('before','after'):
    r=a[key]; t=r['times_ms']
    assert len(t)==len(r['captures'])
    log=(work/key/'engine.log').read_text(errors='replace')
    assert 'Created DLSS' in log and 'RTX 4060' in log
    path=next(l for l in log.splitlines() if 'Loaded cooked' in l and 'block.gltf.' in l)
    assert ('avenue' in path)==(key=='after')
    times.append(f"| {key} | {t['Block']} | {t['Holes']} | {t['Repeat']} | {abs(t['Repeat']-t['Holes'])} | {r['repeat_MAE']} |")
active=digest(lab/'assets/isla_vista/block.gltf')
notes=f"""# Del Playa Drive | In-engine pavement study

Open Del-Playa.html in the extracted folder. The left and right arrow keys cycle through each set. Compare reveals the original street on the left. The two JPEG sheets crop some sky and foreground. Open full frame retains the entire camera view. Native PNG captures are retained on the workstation.

## What changed

This is the modeled 347 m section, measured west to east along the road coordinate. The work stops at the modeled ends. It excludes the side streets. The damage locations illustrate possible conditions. No survey established that a particular crack exists at a particular address.

The original and the trial use the same cameras, preset 32 and executable. The original uses the installed street. The trial uses a separate cooked scene under avenue/district. Only the running surface mesh was changed. The contact sheets and tour use game frames. Extent and Relief are separate CPU diagnostics.

Use a continuous, curved road coordinate for wandering wheel paths and broad wear. Thirteen local sites mix different amounts of joint splitting, settlement, uplift, raveling, rutting, transverse cracking, fatigue and material loss. Large failures should cluster. Uplift should stay local. The asphalt should taper off at intersections and preserve separate repairs. Failure signs include flipped triangles, new holes, a repeated severe pattern, or displacement outside the road. The procedural model approximates accumulated wear and does not solve full pavement mechanics. It retains pre-existing cracks and repairs. A single displaced surface cannot form an undercut or reveal free fragments beneath an overhang.

The local site fields drive elevation and vertex color. The mesh is refined where finer sampling is needed, displaced vertically and assigned new surface normals. Larger facets can still be visible near the narrowest cracks. The trial adds {m['report'][0]['new']-m['report'][0]['old']:,} triangles. The mesh write pass took {m['seconds']:.1f} seconds excluding field preparation and game cooking. This is a quality study with additional memory cost.

## Coverage

Extent.jpg shows peak signed change in 5 cm cells, dilated for visibility with a nonlinear scale. Each strip starts at the distance on its left. The small numbered marks locate the 13 sites. Orange includes both loss and settlement. Blue indicates uplift. Relief.jpg uses untextured orthographic face shading of mesh positions in road coordinates, with true vertical scale. Separate joint and tar geometry is included. Tiny uncovered slivers remain at some mesh boundaries in this diagnostic. Sections.jpg shows the height change, with vertical exaggeration, interpolated along cuts through the three asphalt materials. The illustrated damage groups overlap.

The independently reprojected positions agreed to within 0.05 mm, allowing for float storage across hundreds of metres. One borderline point rounded onto the 7.615 m limit with 0.165 mm of motion. No vertex beyond the limit by more than one micrometre moved. The change in plan area of the subdivided material was {abs(m['report'][0]['area']-m['report'][0]['final']):.8f} m². This checks conservation of projected area, not every possible overlap. There were zero reversed road faces. Triangle centroids were binned in five-metre intervals, ending in a two-metre interval. All 70 contain movement over 0.1 mm. Of {total:.1f} m² sampled, {changed:.1f} m² exceeded 0.1 mm and {deep:.1f} m² ({100*deep/total:.1f}%) exceeded 5 mm. The thresholds separate small surface variation and larger deformation. They are not engineering severity classes.

## Capture checks

Private Cybrvybe Studio Vulkan sessions on GeForce RTX 4060 Laptop GPU. DLSS Ray Reconstruction, 1344 × 896 at 1.0 scale, 32 real frames per static image. Block is the initial capture. Holes and Repeat use the same camera twice after warm-up. Times are capture wall time in milliseconds including output. They do not measure gameplay FPS or display latency. MAE is the mean absolute difference per 8-bit channel between repeats. Shared machine load and reconstruction history can vary.

| Run | Block | Holes | Repeat | Absolute spread | Repeat MAE |
|---|---:|---:|---:|---:|---:|
{chr(10).join(times)}

The revised capture job was slower. Additional triangles raise acceleration structure costs. Memory pressure and concurrent workloads may also contribute. This run does not isolate their individual effects. The code has not been promoted to the desktop scene.

The installed scene manifest {'still matches the baseline' if active==m['old'] else 'changed independently after baseline capture'}. captures.json records camera values, executable and manifest hashes, pixel hashes and times. mesh.json and evidence.json contain geometry measurements.

## Reproduction on this checkout

Use the pavement_lab scripts inside src/scene/isla_vista. Preserve the original growth scene and a private copy in renders/6570/growth/avenue/district. The generation sequence is avenue_fields.py then avenue_mesh.py with the corresponding study assets. Cook only the private copy using the Studio --isla-cook option. For the existing prepared study use avenue_check.py and avenue_relief.py, then avenue_shots.py before and avenue_shots.py after. The latter two reserve the shared GPU queue. Run avenue_gallery.py, avenue_notes.py, then avenue_sections.py and avenue_gallery.py --pack. Use node avenue_smoke.cjs for the offline navigation test.

## Closed-book exercise

Follow a point beside the gutter from the road survey to the final comparison. Which input would you change to make a short ridge instead of a depression? Why might a dark area stay fixed across both captures? How would you distinguish local relief from an illumination change and verify that the scene did not stop at the first house? Check Answer.md afterward.
"""
(work/'Notes.md').write_text(notes,encoding='utf8')
(work/'Answer.md').write_text("""# Answer key

Convert the point to distance along the curved road and distance inward from the relevant curb. Use the corresponding side and site. Increase local uplift and reduce settlement there. A repair mask can suppress the change, and an existing stain or tree shadow can stay dark. The field changes vertex height and shading on the running surface, and face normals are recomputed. The game reads the separately cooked mesh. Check the same camera in both versions, then check the signed height map and the untextured mesh to separate geometry from lighting. Inspect west, middle and east game frames and confirm that every interval in evidence.json has positive changed area. Coverage alone does not establish visual realism or prove the cause of damage.
""",encoding='utf8')
print('notes',times,active==m['old'])

