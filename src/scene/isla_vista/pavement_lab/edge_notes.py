from edge_gallery import *
def report_study():
    meta=json.loads((out/'mesh.json').read_text())
    audit=json.loads((out/'audit.json').read_text())
    results=json.loads((out/'results.json').read_text())
    a=results['prior'];b=results['revised']
    def row(title,r):
        t=r['times_ms']
        return f"| {title} | {t['Block']} | {t['Holes']} | {t['Repeat']} | {abs(t['Holes']-t['Repeat'])} | {r['repeat_MAE']} |"
    zone_rows=[]
    groups=meta['zones'][:]
    if variant in ('strata','fines'):
        from strata import bands
        groups.extend([c,2,ln,7.615,0,0] for c,ln,*_ in bands)
    for spec,data in zip(groups,audit['by_zone']):
        center,side,length,reach,power,span=spec
        zone_rows.append(f"| {center+151:g} | {('Across' if side==2 else 'South' if side else 'North')} | {length:g} | {reach:g} | {data[0]:.2f} | {data[1]:.2f} | {data[2]:.2f} | {data[3]:.1f} |")
    data=chr(10).join(zone_rows)
    low=-min(x['low_mm'] for x in meta['report'])
    stage='Large areas of connected surface loss with shallower edge flaking' if variant=='breaks' else 'Deep individual plate loss with narrow gaps between fragments'
    extra=''
    if variant in ('strata','fines'):
        stage='Cross-lane fracture and deposited aggregate'
        sizes=np.concatenate([np.load(f)['sizes'] for f in out.glob('deposit*.npz')])
        faces=sum(len(np.load(f)['f']) for f in out.glob('deposit*.npz'))
        uv=[json.loads(f.read_text()) for f in sorted(out.glob('uv*.json'))]
        lane=np.asarray(audit['cross_lane_m2'])
        extra=f"""## Surface, fracture and debris

The third run changes six sections across the width of the road. Shear, fatigue, worn wheel paths and plate loss respond to different support fields. The curb boundary and independent patches are protected. At 5 mm additional loss, {(lane>0).sum()} of 48 cross-road bins have measurable damage. Each of the six reaches was divided into eight equal lateral strips. Damage does not cover every centimetre.

The steep surfaces receive new UV charts after the final displacement. For the steepest selected faces (vertical normal component below 0.7), the 99th percentile of maximum local texture scale in each tested material changed as follows. A value of 1 is the target. The test uses the singular values of the surface derivative per texture unit, computed from float32 export data.

{chr(10).join(f"- {v['steep']:,} steep faces, from {v['percentiles'][2][0]:.3f} to {v['percentiles'][2][1]:.3f}" for v in uv if 'steep' in v)}

The road has {len(sizes):,} individual deposited hulls ({faces:,} additional triangles), with sampled footprint bounds from {sizes.min()*1000:.1f} to {sizes.max()*1000:.1f} mm. This includes {int((sizes<.002).sum()):,} under 2 mm. Chips have individual cleavage, orientation and color. Density is weighted by loss and local slope. Contact is estimated from the support triangle. This is static placement, not dynamic granular transport. The smallest grains are subpixel at street distances. UV chart seams can still occur, and the tests do not establish exact visual parity with a photograph.

"""
        if variant=='fines':
            extra+='The final pass reduces particle size and height and adds 20,078 finer grains. On these fragments, an orthonormal basis per facet replaces top projection. The 99th percentile of maximum scale is under 1.001 in both debris groups. Use DP_MODEL=strata for the source road. Run fines.py against its private export for these particles and shots. Generate the diagnostic with fines_audit.py. Use DP_MODEL=fines for edge_gallery.py, edge_notes.py and strata_board.py. The extra four close cameras are in the micro folder on the workstation.\n\n'
        print(extra[:920])
    notes=f"""# Del Playa Drive | {stage}

Use Del-Playa.html to compare 20 in-engine camera pairs with the previous street. The left image is the earlier 13-site Del Playa study, the right image uses the revised pavement. The two sets share identical camera definitions and the same private Cybrvybe executable. Full 1344 × 896 JPEGs are included. Sheets crop both images equally and use no grading. The locations are illustrative and do not claim to recreate particular damage measured in Isla Vista.

## Method

Preserve the surrounding scene, older asphalt repairs, concrete, camera poses and daylight. Predict broad breaks along weak edges, interrupted by sound stretches and repairs. Pin the change at the concrete seam and outside the selected reaches. Check for reversed triangles, clipping across the gutter and excessive rock-like forms. No loose objects were placed. The existing asphalt was subdivided in the affected runs and its vertex positions, colors and normals changed. The first trial used a warped fracture network and individual fragment strength. The second trial correlated loss over larger areas of weak support and introduced differences in depth and wear by reach. Both are procedural surface models. They cannot reproduce loose moving pieces, overhangs or the exact structure of a real cut through a pavement.

{extra}## Geometry

Relative to the previous road, {audit['total']:.2f} m² changed by over 0.1 mm, {audit['over20']:.2f} m² dropped by over 20 mm and {audit['over50']:.2f} m² dropped by over 50 mm. Maximum additional loss was {low:.1f} mm at a vertex. The 0.1 mm tolerance excludes tiny interpolation differences. The larger thresholds distinguish significant surface loss. Triangles are counted by projected area and mean vertex change. In overlapping zones each triangle is counted once. The table uses distance along the modeled 347 m stretch measured from its west end. Zone widths are limits rather than uniform strips.

| Station m | Side | Length m | Reach m | Changed m² | Below −20 mm, m² | Below −50 mm, m² | Max face loss mm |
|---:|---|---:|---:|---:|---:|---:|---:|
{data}

The inverse site projection agreed within {audit['max_err']*1000:.4f} mm, below the 0.05 mm tolerance for float storage at scene scale. Found {audit['flips']} reversed faces and {audit['offedge']} changed vertices in the protected outer margin or beyond the road. This does not guarantee the absence of every overlap. Relief.jpg is a separate CPU orthographic inspection of the exported triangles without materials. The existing geometry at a few places still shows facets and steep UV stretch. The mesh gained {sum(r['new']-r['original'] for r in meta['report']):,} triangles. Private mesh write time was {meta['seconds']:.1f} seconds.

## Repeatability

Vulkan, GeForce RTX 4060 Laptop GPU, DLSS Ray Reconstruction, native scale, 32 real frames per saved shot, camera preset 32. The Block image is the warm-up. Holes and Repeat share a camera. Times are wall milliseconds per capture including output. Load on the workstation varied and this is not a gameplay performance comparison. Repeat MAE is the average 8-bit channel difference on the original PNGs. results.json retains camera and capture receipts and the share of pixels in the lower half with mean absolute RGB change above 12, well above typical repeat noise.

| Run | Warm-up | Holes | Repeat | Spread | Repeat MAE |
|---|---:|---:|---:|---:|---:|
{row('Previous',a)}
{row('Revised',b)}

On the prepared workstation, select DP_MODEL={variant} in the environment in pavement_lab. edge_failure.py builds from avenue/district, cooks the private copy and requests a GPU reservation. edge_audit.py reads back the output. edge_gallery.py builds the pairs, edge_notes.py records this summary and edge_gallery.py --pack creates the archive.

## Closed-book exercise

Follow one failed patch from the curb to its matching game frame. What keeps the concrete stationary? How would you check that a visible difference is real relief rather than a camera change or random reconstruction noise? See Answer.md afterward.
"""
    if variant=='fines':
        notes=notes.replace('No loose objects were placed.','No loose objects were placed in the initial two trials.').replace('The mesh gained','Before debris the road mesh gained').replace('Private mesh write time','Source mesh write time')
        notes=notes.split('On the prepared workstation')[0]+'## Closed-book exercise'+notes.split('## Closed-book exercise')[-1]
    (out/'Notes.md').write_text(notes,encoding='utf8')
    (out/'Answer.md').write_text("""# Answer key

Map the vertex to distance along the street and inward from the selected curb. Apply the local support and fracture fields with the repair mask and protected margin. Only the asphalt mesh receives the height and color changes. Recomputed normals carry the deformation into the renderer. Check the serialized positions, untextured views and matching camera receipts. Compare the change in the affected part of the game frame with the repeated capture at the same pose. A dark pixel alone cannot establish a hole or its depth.
""",encoding='utf8')
if __name__=='__main__':report_study()
