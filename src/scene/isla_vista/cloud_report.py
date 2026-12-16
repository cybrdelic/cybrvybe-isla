"""Match old and new ray traced images without exposure or colour manipulation."""
import json,sys,statistics
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
coast=Path(__file__).resolve().parents[3]/'renders/6570/weather/cloud'
folders=[coast/'before',coast/(sys.argv[1] if len(sys.argv)>1 else 'after')]
out=coast/'review'
out.mkdir(exist_ok=True)
f=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
b=ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf',21)
def raw(p):return np.array(Image.open(p).convert('RGB'),float)
def y(a):return a@np.array([.2126,.7152,.0722])
def save_jpeg(im,name):
    im.save(out/name,quality=95,subsampling=0)
def shot(folder,key):
    if key =='edge':return np.mean([raw(folder/f'{key}{i}.png') for i in range(3)],0)
    return raw(folder/(key+'.png'))
old,new=[json.loads((folder/'revision.json').read_text()) for folder in folders]
assert old['pack']==new['pack'] and old['exe']==new['exe'], 'Rerender with matching scene and engine'
changed={k for k in old['shader'].keys() | new['shader'].keys() if old['shader'].get(k)!=new['shader'].get(k)}
assert changed=={'sky.glsl','restir_di.comp','pathtrace_ref.comp'},changed
for folder in folders:
    assert (folder/'timings.json').stat().st_mtime_ns >= (folder/'revision.json').stat().st_mtime_ns
labels={'bank':'Cloud bank','edge':'Cloud shadow · 53% cover','sky':'Sky over the palms','house':'6570 Del Playa','porch':'Porch · 53% cover','road':'Road · 53% cover','clear':'Clear sky','overcast':'65% cover'}
report={}
for key,label in labels.items():
    canvas=Image.new('RGB',(1592,648),'#131c21')
    draw=ImageDraw.Draw(canvas)
    image_pair=[]
    for i,folder in enumerate(folders):
        a=shot(folder,key)
        image_pair.append(a)
        im=Image.fromarray(np.uint8(np.rint(a)))
        x=12+790*i
        draw.text((x+4,13),['Before','After'][i],font=b,fill='#f5ead2')
        draw.text((x+100,14),label,font=f,fill='#b9c9cc')
        canvas.paste(im.resize((778,584),Image.Resampling.LANCZOS),(x,53))
        save_jpeg(im,key+str(i)+'.jpg')
    save_jpeg(canvas,key+'.jpg')
    report[key]={'white_clip':[float((a>=254).all(-1).mean()) for a in image_pair]}
    if key=='porch':
        for name,x1,x2,y1,y2 in [('soffit',80,357,84,106),('wall',16,100,230,370),('sun',497,610,190,367)]:
            report[key][name]=[float(y(a[y1:y2,x1:x2]).mean()) for a in image_pair]
    if key =='edge':
        report[key]['mad']=[float(np.abs(raw(folder/(key+'0.png'))-raw(folder/(key+'2.png'))).mean()) for folder in folders]
        for folder in folders:
            timing=json.loads((folder/'timings.json').read_text())
            v=[timing[key+str(i)]/32 for i in range(3)]
            report[key][folder.name]=dict(ms_per_frame=v,median=statistics.median(v))
print(json.dumps(report,indent=None)[:1550])
(out/'metrics.json').write_text(json.dumps(report,indent=2))
html="""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Isla Vista · Clouds and shadows</title>
<style>
*{box-sizing:border-box}body{background:#11191c;color:#f7f2df;font:16px/1.5 system-ui;margin:0 auto;width:min(960px,96vw);padding:25px 0 56px}
h1{font-size:clamp(1.6rem,4vw,2.3rem);letter-spacing:-.03em;font-weight:550;margin:.3em 0}
p{color:#acc2c9;margin:.4em 0 1.25em}nav{display:flex;gap:6px;flex-wrap:wrap;margin:16px 0}button{background:#213137;color:#dbebed;border:none;border-radius:6px;padding:9px 13px;font-size:14px;cursor:pointer}button[aria-pressed=true]{background:#f6d7a4;color:#162127}
figure{position:relative;aspect-ratio:4/3;--s:50%;margin:0}img{position:absolute;inset:0;width:100%}img+img{clip-path:inset(0 calc(100% - var(--s)) 0 0)}figure:after{content:"";position:absolute;left:var(--s);top:0;bottom:0;width:2px;background:white;pointer-events:none}
input{position:absolute;inset:0;opacity:0;cursor:ew-resize;width:100%;height:100%;margin:0}figure:focus-within{outline:2px solid #f6d7a4}span{position:absolute;top:13px;padding:4px 12px;border-radius:5px;background:#142229dd;pointer-events:none}#old{left:12px}#new{right:12px}footer{margin-top:20px;font-size:14px;color:#b7cbd0}
</style><h1>Isla Vista · Clouds and shadows</h1><p>Choose a view and drag across it to compare the same camera and exposure.</p><nav></nav><figure><img alt="After"><img alt="Before"><input type="range" aria-label="Before and after split"><span id="old">Before</span><span id="new">After</span></figure><footer>960 × 720 · DLSS Ray Reconstruction at 1× · 32 rendered frames per capture. The shadow comparison averages three captures per side. All views use the same frozen geometry. Sky, bank and house use 34% cover. <a style='color:#f6d7a4' href='trace.png'>See the calculated shadow crossing</a>.</footer><script>
const data=DATA,nav=document.querySelector('nav'),fig=document.querySelector('figure'),imgs=document.querySelectorAll('img');
for(const [key,label] of Object.entries(data)){let btn=document.createElement('button');btn.textContent=label;nav.append(btn);btn.onclick=()=>{[...nav.children].forEach(b=>b.setAttribute('aria-pressed',b===btn));imgs[0].src=key+'1.jpg';imgs[1].src=key+'0.jpg'};}
nav.firstChild.click();document.querySelector('input').oninput=e=>fig.style.setProperty('--s',e.target.value+'%');
</script></html>"""
ground="""<style>
.row{display:flex;gap:12px}.map{flex:1;min-width:0}.tile{position:relative;aspect-ratio:113/69;overflow:hidden;margin:10px 0}
.tile img{width:163.716814%;max-width:none;left:auto;right:0}.tile:after{content:"";position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:8px;height:8px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px #151515,0 0 0 1px #151515 inset}
#clock{position:static;opacity:1;flex:1;accent-color:#f6d7a4}output{width:65px}h2{margin:2em 0 .4em;font-weight:500}
</style>
<h2>Watch the cloud shadow cross the house</h2>
<p>Calculated from above at 53% cover. Each circle marks the same point at the house. Gold means full sun and dark blue means deep cloud shadow. This isolates clouds from trees and buildings.</p>
<div class="row">
<div class="map">Before<div class="tile"><img src="old.png" alt="Coarse cloud shadow"></div></div>
<div class="map">After<div class="tile"><img src="new.png" alt="Detailed cloud shadow"></div></div>
<div class="map">Fine reference<div class="tile"><img src="fine.png" alt="256 interval integration"></div></div>
</div>
<div class="row" style="align-items:center"><button id="play">Play</button><input id="clock" type="range" min="0" max="20" step="0.01" value="0" aria-label="Elapsed seconds"><output>0.0 s</output></div>
<p>112 × 68 m per view · wind 3.6 m/s to the right · center of the sun · 256 intervals in the reference</p>
<script>
const slider=document.querySelector('#clock'),toggle=document.querySelector('#play');
let playing=false,start;
function draw(){document.querySelectorAll('.tile img').forEach(im=>im.style.transform='translateX('+(slider.value*360/185)+'%)');document.querySelector('output').textContent=Number(slider.value).toFixed(1)+' s'}
function stop(){playing=false;toggle.textContent='Play'}
function advance(now){if(!playing)return;slider.value=Math.min(20,(now-start)/1000);draw();if(+slider.value>=20)stop();else requestAnimationFrame(advance)}
toggle.onclick=()=>{if(playing){stop();return}if(+slider.value>=20)slider.value=0;playing=true;toggle.textContent='Pause';start=performance.now()-1000*slider.value;requestAnimationFrame(advance)};
slider.oninput=()=>{stop();draw()};
</script>"""
(out/'compare.html').write_text(html.replace('DATA',json.dumps(labels)).replace('</html>',ground+'</html>'),encoding='utf-8')



