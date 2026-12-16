"""Proof from game captures. DP_MODEL=cut."""
import os
os.environ['DP_MODEL']=os.environ.get('DP_CUT','cut')
from edge_gallery import *
from strata_board import publish
os.environ['DP_MODEL']='strata'
import strata_checks
def proof():
    import avenue_relief
    avenue_relief.run(source=out/'district/assets/isla_vista',output=out/'Relief.jpg',custom_cams=[(-32,.53,.75,.08),(-32,.53,.75,3.28),(16,3.7,4.2,.21),(42,.68,.86,.17),(175,6.14,.72,3.32),(175,6.14,.72,.22)])
def pair():
    pic=Image.new('RGB',(1572,1134),'#101819');dr=ImageDraw.Draw(pic)
    for i,(path,title) in enumerate([(work/'strata/micro','Earlier render'),(out/'severe','Rebuilt surface and stones')]):
        dx=10+i*780;dr.text((dx,5),title,font=font(25),fill='#ffcc87' if i else '#fff')
        for j,(k,title) in enumerate([('Lip','Gutter lip    /    119 m'),('Outer','Outer wheel path    /    326 m')]):
            dy=46+j*543
            a=Image.open(path/(k+'.png')).convert('RGB')
            dr.text((dx,dy),title,font=font(18),fill='#cfdfdc')
            pic.paste(a.resize((768,512),Image.Resampling.LANCZOS),(dx,dy+27))
    pic.save(out/'Same-cameras.jpg',quality=95,subsampling=0)
def finish():
    from avenue_shots import digest
    src=out/'severe'
    (out/'micro').mkdir(exist_ok=True)
    old=json.loads((work/'strata/micro/receipt.json').read_text())
    rec=json.loads((src/'receipt.json').read_text())
    assert old['host']==rec['host'] and all(rec['views'][k]==v for k,v in old['views'].items())
    for k in old['views']:
        for ext in ['.png','.jpg']:shutil.copyfile(src/(k+ext),out/'micro'/(k+ext))
    strata_checks.out=out;strata_checks.board()
    pair()
    mesh=json.loads((work/'fines/mesh.json').read_text())
    mesh['new']=digest(out/'district/assets/isla_vista/block.gltf')
    mesh['report_pre_refinement']=mesh.pop('report')
    mesh['log']=(out/'log.txt').read_text(errors='replace').splitlines()[:20]
    (out/'mesh.json').write_text(json.dumps(mesh,indent=2))
    compare()
    src=work/'fines'
    shutil.copyfile(src/'audit.json',out/'initial-audit.json')
    shutil.copyfile(src/'Crossings.jpg',out/'Crossings.jpg')
    stats=[json.loads(f.read_text()) for f in sorted(out.glob('uv*.json'))]
    info=json.loads((out/'results.json').read_text())
    timings=[]
    for key in ['prior','revised']:
        r=info[key];t=r['times_ms'];timings.append(f"| {key} | {t['Holes']} | {t['Repeat']} | {abs(t['Repeat']-t['Holes'])} | {r['repeat_MAE']} |")
    notes=f"""# Del Playa   /   Rebuilt asphalt and debris

Same-cameras.jpg compares the two views in the supplied screenshot against the final mesh. Both images in each pair come from the same private Cybrvybe executable at identical camera coordinates. Grit.jpg adds a third close camera. Spread, Curb and Lane compare with the earlier erosion study. The interactive viewer compares the original 13-site road with the final model at the same 20 viewpoints. All locations are illustrative.

## Geometry

The trial used 17 zones of edge loss and six cross-lane failures. Their initial displacement audit is in initial-audit.json. Crossings.jpg is the distribution before local refinement. The original simulated pavement had coarse triangular faces and interpolated heights across steep breaks. Separate estimates for the remaining surface and the exposed layer give a clearer lip. Adaptive splits sample the lip at about 5 mm in the two selected areas. The targeted sections are around 91, 119, 138, 167, 193, 215, 260 and 326 m. The adjustment fades to zero at patch boundaries and the grain positions follow the changed height. The localized study does not guarantee every possible angle has the same resolution.

Small hulls follow the surface and are locally flattened and resized. The final geometry contains 66,830 mineral fragments and 20,078 additional fine grains. Each stone face has its own tangent basis. The 99th percentile texture scale on those facets was within 0.1% of one. The minerals are static. Their positions approximate settling. A height field cannot show undercut asphalt and grains can intersect locally. Some very small material is subpixel.

Relief.jpg is an independent orthographic CPU view of actual triangles without texture. mesh.json records the local triangle counts and verification. UV verification uses the singular values of the surface derivative at steep faces. A value near one preserves texture scale. The following numbers compare interpolation on the new geometry with its final UV charts.

{chr(10).join(f"- {v['steep']:,} steep faces, 99th percentile from {v['percentiles'][2][0]:.3f} to {v['percentiles'][2][1]:.3f}" for v in stats if 'steep' in v)}

## Capture checks

RTX 4060 Laptop GPU, Vulkan, DLSS Ray Reconstruction at native 1344 × 896, 32 real frames per still. Holes and Repeat are identical camera poses after warm-up. The two runs start at different views. The times are capture wall milliseconds including output on a shared workstation and cannot establish gameplay performance. Repeat MAE measures absolute differences per 8-bit RGB channel in the source PNGs.

| Run | Holes | Repeat | Spread | Repeat MAE |
|---|---:|---:|---:|---:|
{chr(10).join(timings)}

Reproduce with wear_cut.py in the prepared study in pavement_lab, then cut_review.py clay and cut_review.py. The assets and renderer are isolated from the desktop shortcut.

## Closed-book exercise

Why can lowering the geometry create stretched stone textures and triangular silhouettes at the same time? Which diagnostic isolates each? How do you show the effect at street level without changing camera, light or exposure?
"""
    (out/'Notes.md').write_text(notes,encoding='utf8')
    (out/'Answer.md').write_text("""# Answer key

A top projection compresses UV distance down a steep face. Large triangles interpolate over narrow cracks. Check the physical texture scale with UV derivatives and inspect untextured reverse views for facets. Reproject into local tangent frames after refinement. Compare the same game cameras on the same executable and separate camera repeat noise from a changed silhouette.
""",encoding='utf8')
    publish()
if __name__=='__main__':
    if 'clay' in sys.argv:proof()
    elif 'pair' in sys.argv:pair()
    else:finish()


