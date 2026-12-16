"""Build local, ungraded image pairs and a browser for private Studio proofs."""
from pathlib import Path
import json
import shutil
from PIL import Image,ImageDraw,ImageFont

root=Path(__file__).resolve().parents[1]
out=root/'out/agents/solar-range'
cases=[
('dawn-clear','Dawn','Clear',5),('morning-broken','Morning','Broken clouds',24),
('noon-clear','Midday','Clear',69),('afternoon-broken','Afternoon','Studio default',24),
('evening-marine','Evening','Marine layer',10),('sunset-broken','Sunset','Broken clouds',2),
('afternoon-clear','Clear','Dry ground',24),('afternoon-marine','Marine layer','68% cover setting',24),
('afternoon-overcast','Overcast','Full cloud cover',24),('afternoon-rain','Rain','Wetness 98%',24),
('afternoon-wet','After rain','Puddles 48%',24),('afternoon-mist','Mist test','Fog setting 0.055',24),
('morning-overcast','Morning','Overcast',24),('noon-broken','Midday','Broken clouds',69),
('evening-clear','Evening','Clear',10)]
items=[]
for key,title,desc,elev in cases:
    p=out/('solar-'+key+'.json')
    if not p.exists(): continue
    r=json.loads(p.read_text())
    folder=out.parent/('solar-'+key+'-'+r['session'][:10])
    src=folder/'frame.png'
    assert r['frames']==32 and r['preset']==32 and r['mode']=='editor'
    assert Image.open(src).size==(768,576)
    shutil.copyfile(src,out/(key+'.png'))
    items.append(dict(key=key,title=title,desc=desc,sun=elev,host=r['host'][:8],args=r['lighting_args']))
def font(sz,b=False):
    return ImageFont.truetype('segoeuib.ttf' if b else 'segoeui.ttf',sz)
def sheet(keys,name,heading):
    selected=[a for k in keys for a in items if a['key']==k]
    if len(selected)!=len(keys):return
    width=1552
    im=Image.new('RGB',(width,80+((len(keys)+2)//3)*430),'#10181f')
    draw=ImageDraw.Draw(im)
    draw.text((20,16),heading,fill='#f2f5f8',font=font(30,True))
    draw.text((width-22,27),'ISLA VISTA    /    CAMERA 32    /    STUDIO',anchor='ra',fill='#a9c5d6',font=font(16,True))
    for j,item in enumerate(selected):
        x,y=20+508*(j%3),75+430*(j//3)
        frame=Image.open(out/(item['key']+'.png')).convert('RGB')
        im.paste(frame.resize((496,372),Image.Resampling.LANCZOS),(x,y))
        draw.text((x,y+378),item['title'],fill='#f4f6f8',font=font(21,True))
        draw.text((x+495,y+382),item['desc']+'    /    '+str(item['sun'])+'°',anchor='ra',fill='#b6d2e1',font=font(16))
    im.save(out/(name+'.jpg'),quality=95,subsampling=0)
sheet([c[0] for c in cases[:6]],'day','The coastal day')
sheet(['afternoon-clear','afternoon-broken','afternoon-marine','afternoon-overcast','afternoon-rain','afternoon-wet'],'weather','One sun angle, six weather settings')
html="""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Isla Vista · Daylight studies</title><style>
*{box-sizing:border-box}body{background:#10181f;color:#f4f6fa;font:16px/1.5 'Segoe UI',sans-serif;margin:auto;max-width:1380px;padding:2.3vw}
header,footer{display:flex;align-items:center;justify-content:space-between;gap:1em;flex-wrap:wrap}
h1{font-size:clamp(24px,3vw,38px);margin:.3em 0}small,p,summary{color:#b4cada}button,select{font:inherit;background:#182732;color:inherit;border:1px solid #455969;border-radius:5px;padding:.5em .7em;cursor:pointer}
main{display:grid;grid-template-columns:minmax(400px,2.7fr) minmax(250px,1fr);gap:2vw;margin:1em auto}
figure{position:relative;margin:0;aspect-ratio:4/3;overflow:hidden;align-self:start;background:black}figure img{position:absolute;width:100%}
#split{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:ew-resize;margin:0}#line{position:absolute;height:100%;width:2px;background:white;pointer-events:none}
figure:focus-within{outline:2px solid #fbca78}nav{max-height:68vh;overflow:auto}nav button{display:flex;align-items:center;width:100%;text-align:left;gap:12px;margin-bottom:5px;padding:5px}
nav img{width:82px}nav button[aria-pressed=true]{border-color:#fbca78;background:#304654}a{color:#fbca78}code{overflow-wrap:anywhere;color:#b4cada}details{margin-top:1em}
@media(max-width:770px){main{display:block}nav{margin-top:16px;max-height:32vh}} </style>
<header><h1>Isla Vista · Coastal daylight</h1><small>6570 DEL PLAYA &nbsp; / &nbsp; VIEW 32 &nbsp; / &nbsp; FIXED EXPOSURE</small></header>
<header><label>Left &nbsp;<select id=left></select></label><span>Drag across the frame to compare</span><button id=single>Show right only</button></header>
<main><div><figure><img id=b alt="Selected lighting"><img id=a alt="Comparison lighting"><div id=line></div><input aria-label="Comparison split" id=split type=range value=50></figure>
<footer><h2 id=label></h2><a id=full>Open native frame</a></footer><small id=info></small><details><summary>Renderer settings</summary><code id=params></code></details></div><nav aria-label="Right frame" id=list></nav></main>
<p>Private Studio captures, 768 × 576, frame 32. Angles are solar elevations. These are lighting scenarios with live wind. Sun color follows relative atmospheric transmission. No clock, location-specific forecast or night sky is simulated here. Cover values describe controls, not measured cloud fractions.</p>
<script>const data=DATA;
const el=id=>document.getElementById(id), s=el('split'), left=el('left'), list=el('list');
function update(){el('a').style.clipPath='inset(0 '+(100-s.value)+'% 0 0)';el('line').style.left=s.value+'%';el('single').textContent=s.value==0?'Compare':'Show right only'}
function choose(i){let d=data[i];el('b').src=d.key+'.png';el('full').href=d.key+'.png';el('label').textContent=d.title+' · '+d.desc;el('info').textContent='Sun '+d.sun+'° above horizon   /   Studio '+d.host;el('params').textContent=d.args.join(' ');[...list.children].forEach((b,j)=>b.setAttribute('aria-pressed',i==j))}
data.forEach((d,i)=>{let b=document.createElement('button');b.innerHTML='<img alt="" src="'+d.key+'.png"><span>'+d.title+'<br><small>'+d.desc+' · '+d.sun+'°</small></span>';b.onclick=()=>choose(i);list.appendChild(b);left.add(new Option(d.title+' · '+d.desc,d.key))});
left.onchange=()=>{el('a').src=left.value+'.png';if(s.value==0)s.value=50;update()};s.oninput=update;el('single').onclick=()=>{s.value=s.value==0?50:0;update()};
if(data.length){left.value=data.find(d=>d.key=='afternoon-broken')?.key||data[0].key;left.onchange();choose(0)}</script></html>"""
(out/'index.html').write_text(html.replace('=DATA;', '='+json.dumps(items)+';'),encoding='utf-8')
print(len(items),'cases',len({a['host'] for a in items}),'host revisions')
