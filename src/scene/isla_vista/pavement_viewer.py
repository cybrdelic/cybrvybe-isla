"""Build a self-contained local flipbook. Each step is a distinct Cycles render."""
from pavement_gallery import root,title
import json,re,base64,zipfile
from pathlib import Path
from PIL import Image
from hashlib import sha256
desc=['The binder film still covers most of the stone.','Binder wear exposes the stone. The surface is still continuous.','A long split follows a weak path through the mix. Shorter cracks approach from the curb.','Cracks meet beneath the wheel path and isolate small pieces of the surface.','Several pieces have lost support. Material comes away around the open edges.','Adjacent holes merge. Islands of old asphalt sit above rough exposed base.']
def image(p):
    with Image.open(p) as im:im.verify()
    return 'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode()
def build():
    rec=[json.loads((root/f'step-{i}.json').read_text()) for i in range(6)]
    imgs=[[image(root/f'final-{i}{s}.jpg') for i in range(6)] for s in ('','-low')]
    html="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Del Playa • Asphalt wear</title>
<style>
*{box-sizing:border-box}body{background:#101619;color:#f5f2ea;font:16px/1.4 Segoe UI,system-ui;margin:0}main{width:min(1190px,96%);margin:0 auto;padding:2vh 0 3vh}header,nav,footer,aside{display:flex;align-items:center;justify-content:space-between;gap:.65em;flex-wrap:wrap}h1{font-size:clamp(21px,3.4vw,36px);font-weight:550;letter-spacing:-.03em;margin:.12em 0}small,footer{color:#b5bdbf;font-size:.85rem}small{letter-spacing:.12em;text-transform:uppercase}b{color:#f1b577}button{background:transparent;border:1px solid #465053;color:inherit;font:inherit;padding:.55em .85em;cursor:pointer}button[aria-pressed=true]{background:#f4cb94;color:#11181a;border-color:#f4cb94}figure{margin:.8em 0;background:#0c0f10}img{display:block;width:100%;height:min(61vh,64vw);object-fit:contain}nav{gap:5px}nav button{flex:1 1 120px;font-size:.88em;min-height:3.1em}input{width:100%;accent-color:#edb879;cursor:pointer;margin:.95em 0}p{margin:.25em 0;max-width:67ch}footer{border-top:1px solid #374143;padding-top:.8em;margin-top:.9em}#stat{font-variant-numeric:tabular-nums}a{color:#f4cb94}
</style><main><header><div><small>Isla Vista &nbsp; / &nbsp; 6570 Del Playa</small><h1><b id=number></b> &nbsp;<span id=name></span></h1></div><div><button id=wide>Overview</button> <button id=low>Road level</button></div></header>
<figure><img id=photo alt="Rendered asphalt"></figure>
<nav id=steps aria-label="Wear stage"></nav>
<input type=range min=0 max=5 step=1 value=0 id=slide aria-label="Asphalt wear">
<aside><p id=description></p><div id=stat></div></aside>
<footer><span>Cycles • simulated wear • fixed light and cameras</span><span>Use ← → to step through the renders. Press V to change view.</span></footer>
</main><script>
const labels=LABELS, desc=DESCRIPTIONS, stats=METRICS, photos=IMAGES;
const get=id=>document.getElementById(id);
let index=0,view=0;
const btn=labels.map((name,i)=>{const a=document.createElement('button');a.textContent=name;a.onclick=()=>show(i);get('steps').append(a);return a});
function show(i){index=Math.min(5,Math.max(0,i));get('number').textContent='0'+(index+1);get('name').textContent=labels[index];get('slide').value=index;get('photo').src=photos[view][index];get('photo').alt=labels[index]+(view?' from road level':' from above');get('description').textContent=desc[index];const d=stats[index],p=100*d.damaged/d.area;get('stat').textContent=(p>0&&p<.1?'<0.1':p.toFixed(1))+'% of test area lost over 10 mm';btn.forEach((b,k)=>b.setAttribute('aria-pressed',k===index));['wide','low'].forEach((id,k)=>get(id).setAttribute('aria-pressed',view===k))}
get('slide').oninput=e=>show(+e.target.value);get('wide').onclick=()=>{view=0;show(index)};get('low').onclick=()=>{view=1;show(index)};document.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show(index+(e.key==='ArrowLeft'?-1:1))}if(e.key.toLowerCase()==='v'){view=1-view;show(index)}});show(0)
</script></html>"""
    for key,value in [('LABELS',title),('DESCRIPTIONS',desc),('METRICS',rec),('IMAGES',imgs)]:
        html=html.replace(key,json.dumps(value))
    (root/'Del-Playa.html').write_text(html,encoding='utf8')
    times={}
    for log in root.glob('final-*-run.log'):
        for k,t in re.findall(r'CAPTURE ([\w-]+) ([\d.]+)',log.read_text(errors='replace')):times[k]=float(t)
    assert len(times)==13
    print('Renders',len(times),'seconds',times)
    (root/'seconds.json').write_text(json.dumps(times,indent=2))
    paths=list(root.glob('final-*.png'))
    assert len(paths)==13 and len(set(sha256(p.read_bytes()).digest() for p in paths))==13
    for p in paths:
        with Image.open(p) as im:assert im.size==(1536,1024);im.verify()
    paths+=list(root.glob('Progression*.jpg'))+[root/'Del-Playa.html',root/'seconds.json',root/'context.json',root/'Notes.md',root/'Answer.md']+list(root.glob('step-*.json'))
    paths += [root/'Loss.jpg',root/'sample.json']
    dest=root/'Asphalt-stages.zip'
    with zipfile.ZipFile(dest,'w') as z:
        for p in paths:z.write(p,p.name)
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
    print(dest.name,dest.stat().st_size)
if __name__=='__main__':build()
