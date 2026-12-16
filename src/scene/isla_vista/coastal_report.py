"""Build the local before/after viewer from the same-process capture only."""
from coastal_study import lab,views,inventory
from cloud_run import check_pack,studio_assets
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,sys,statistics
import numpy as np

root=lab/'light'/sys.argv[1]
review=root/'review'
review.mkdir(exist_ok=True)
m=json.loads((root/'settings.json').read_text())
assert m['assets']==check_pack(root/'assets')
labels={'house':'Del Playa','edge':'Shadow edge','porch':'Indirect light','bank':'Cloud structure','street':'Street haze','glass':'Porch window','walk':'Dry pavement','wet':'Wet pavement','clear':'Clear light'}
data={}
for k,title in labels.items():
    pair=[]
    for side in ('before','after'):
        files=sorted(root.glob(f'{side}_{k}[0-9].png'))
        assert len(files)==(3 if k in ('bank','edge') else 1)
        raw=np.stack([np.asarray(Image.open(p).convert('RGB'),np.float32) for p in files])
        a=np.rint(raw.mean(0)).astype('uint8')
        pair.append(a)
        Image.fromarray(a).save(review/(k+side+'.jpg'),quality=96,subsampling=0)
        times=[m['ms'][f.stem] for f in files]
        data.setdefault(k,{})[side]=dict(ms=times,median=statistics.median(times),mean=float(a.mean()),
            clip=float((a>=254).all(-1).mean()),repeat=float(abs(raw[-1]-raw[0]).mean()))
    data[k]['delta']=float(abs(pair[0].astype(float)-pair[1]).mean())
    im=Image.new('RGB',(1584,642),'#101c22')
    d=ImageDraw.Draw(im)
    for i,a in enumerate(pair):
        x=10+i*787
        d.text((x+4,10),['Before','After'][i],font=ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf',21),fill='#fff2dc')
        d.text((x+100,11),title,font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20),fill='#b7c9ce')
        im.paste(Image.fromarray(a).resize((777,583),Image.Resampling.LANCZOS),(x,48))
    im.save(review/(k+'.jpg'),quality=95,subsampling=0)
(review/'stats.json').write_text(json.dumps(data,indent=2))
html="""<!DOCTYPE html><html lang=en><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Isla Vista · Light study</title><style>
body{width:min(96vw,896px);margin:2rem auto 4rem;background:#101b21;color:#f6ecd8;font:16px/1.55 system-ui}
h1{font-size:clamp(24px,4vw,34px);font-weight:550;letter-spacing:-.04em;margin:.2em 0}
p{color:#bcd1d9;margin:6px 0 14px}nav{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0}
button{background:#27383f;border:0;cursor:pointer;padding:9px 14px;border-radius:6px;color:#f0f4ef;font-size:15px}
button[aria-pressed=true]{background:#ffe1a6;color:#162329}figure{position:relative;margin:0;aspect-ratio:4/3;--x:50%}
figure>*{position:absolute;inset:0;width:100%;height:100%;margin:0}figure img+img{clip-path:inset(0 calc(100% - var(--x)) 0 0)}
figure:after{content:"";position:absolute;top:0;bottom:0;left:var(--x);width:2px;background:white;pointer-events:none}
input{opacity:0;cursor:ew-resize}figure:focus-within{outline:2px solid #ffe1a6}section{display:flex;justify-content:space-between;margin:8px 0}small{color:#99b6c1}
</style><h1>Isla Vista · Light study</h1><p>Choose a view, then drag the divider or use the arrow keys.</p>
<nav></nav><section><b>Before</b><span></span><b>After</b></section>
<figure><img alt="After"><img alt="Before"><input type=range value=50 aria-label="Before and after split"></figure>
<p id="note"></p><small>6570 Del Playa · 896 × 672 · Ray Reconstruction at native resolution · 24 rendered frames per capture. Shadow edge and cloud structure average three captures each. Both sides share the same engine binary, geometry and textures.</small>
<script>
const views=LABELS, nav=document.querySelector('nav'),figure=document.querySelector('figure'),[after,before]=document.images;
for(const [key,name] of Object.entries(views)){
const b=document.createElement('button');nav.append(b);b.textContent=name;
b.onclick=()=>{for(const a of nav.children)a.setAttribute('aria-pressed',a===b);
before.src=key+'before.jpg';after.src=key+'after.jpg';
const cover=key==='clear'?0:['house','bank','glass'].includes(key)?34:53;
document.querySelector('span').textContent=cover+'% cloud cover';
document.querySelector('#note').textContent=key==='wet'?'Wet test at 82% wetness and 36% puddle coverage. The live scene stays dry.':key==='walk'?'This is the same camera used for wet pavement.':'Sun, camera, weather and manual exposure are held constant across this pair.';};}
nav.firstChild.click();document.querySelector('input').oninput=e=>figure.style.setProperty('--x',e.target.value+'%');
</script></html>"""
(review/'compare.html').write_text(html.replace('LABELS',json.dumps(labels)),encoding='utf-8')
print('Current pack match',check_pack(studio_assets)==m['assets'])
print({k:tuple(round(v,2) for v in [row['before']['median'],row['after']['median'],row['delta']]) for k,row in data.items()})

