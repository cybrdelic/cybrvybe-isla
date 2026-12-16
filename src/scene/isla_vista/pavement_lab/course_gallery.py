"""Link the actual Cycles outputs without resizing individual frames."""
from pathlib import Path
from PIL import Image
from course_review import out
import json,hashlib
def gallery():
    pairs=[('Gutter lip · 119 m','Lip'),('Outer wheel path · 326 m','Outer'),('Across the lane · 167 m','Band')]
    views=[(k,'../network/network-'+n+'.png','dry-course-'+n+'.png') for k,n in pairs]
    views+=[(name,f'{key}-before-Lip.png',f'{key}-course-Lip.png') for name,key in [('Overcast','cloud'),('Low sun','grazing'),('Water coating','wet'),('Night light','night'),('64 samples · Denoising off','reference')]]
    views.append(('Geometry · Six orthographic views','../network/Relief.jpg','Relief.jpg'))
    receipt={}
    def validate(file):
        path=out/file
        with Image.open(path) as im:
            dims=im.size
            im.verify()
        receipt[file]=dict(size=dims,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        return dims
    before=json.loads((out/'before.json').read_text())
    after=json.loads((out/'course.json').read_text())
    assert all(before[k]['camera']==after[k]['camera'] for k in before)
    pages=[]
    for i,(name,old,new) in enumerate(views):
        assert validate(old)==validate(new)
        pages.append(f'<section id="p{i}"><h2>{name}</h2><div class="pair"><a href="{old}"><small>Installed mesh</small><img alt="Installed · {name}" src="{old}"></a><a href="{new}"><small>Composite study</small><img alt="Revised · {name}" src="{new}"></a></div></section>')
    html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Del Playa | Pavement inspection</title><style>
*{box-sizing:border-box} body{font:16px/1.5 'Segoe UI',sans-serif;background:#10191b;color:#dce5e2;max-width:2120px;margin:auto;padding:2vw}
h1{font-size:clamp(31px,4vw,65px);letter-spacing:-.045em;font-weight:560;line-height:1.1;margin:20px 0}
p{max-width:75ch;color:#adbfbe}nav{position:sticky;top:0;display:flex;gap:1.5rem;background:#10191bf5;padding:.9rem 0;border-bottom:1px solid #345055;overflow:auto;white-space:nowrap}
a{color:#eabf8d;text-decoration:none}a:hover{text-decoration:underline}section{margin:2em 0 3em;scroll-margin-top:4em}
h2{font-size:23px;margin:.55em 0;font-weight:540}.pair{display:grid;grid-template-columns:1fr 1fr;gap:1vw}.pair a:first-child{color:#aabbbd}
small{font-size:14px;display:block;margin-bottom:6px}img{display:block;width:100%}
</style><body><header>ISLA VISTA &nbsp; / &nbsp; SURFACE STUDY<h1>Del Playa pavement</h1>
<p>Compare the saved Cycles cameras with the revised 3D mesh. Open either image at full resolution. Road-only crops leave empty space at the horizon. The lighting tests include adjacent sidewalk geometry.</p></header>
<nav><a href="#p0">Gutter</a><a href="#p1">Wheel path</a><a href="#p2">Lane</a><a href="#p3">Lighting</a><a href="#p7">64 samples</a><a href="#p8">Geometry</a><a href="History.png">Simulation</a><a href="Study.md">Methods</a></nav>"""
    (out/'Review.html').write_text(html+''.join(pages)+'</body></html>',encoding='utf8')
    for file in ('Matched.jpg','Controls.jpg','History.png'):validate(file)
    (out/'receipt.json').write_text(json.dumps(dict(camera={k:before[k]['camera'] for k in before},images=receipt),indent=2))
    print(len(views),'matched pairs verified')
if __name__=='__main__':gallery()
def package():
    from zipfile import ZipFile,ZIP_DEFLATED
    dst=out/'Pavement-review.zip'
    files=[out/k for k in json.loads((out/'receipt.json').read_text())['images']]
    files.extend(out/k for k in ('BeforeNormals.jpg','BeforeSlump.jpg','FirstLight.jpg','engine.log','Review.html','Study.md','Answer.md','files.json','receipt.json','controls.json','history.json','mix.json','walls.json','slump-2973-0.json','slump-2973-1.json','timings.json','road.log','test.log','skin.log'))
    with ZipFile(dst,'w',compression=ZIP_DEFLATED,compresslevel=2) as z:
        for p in files:z.write(p,p.resolve().relative_to(out.parent))
    with ZipFile(dst) as z:
        assert z.testzip() is None
        print(dst.name,len(z.namelist()),dst.stat().st_size)
if __name__=='__main__':package()
