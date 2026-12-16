"""Archive all nine matched pairs with a local full-resolution inspection gallery."""
from wide_front import *
from street_trials import test
from PIL import ImageFont
import numpy as np
import re
from street_response import analyze
titles=['Curb height','From across the street','Del Playa west','Low sidewalk','Looking east','Full frontage','Panel joints','The block','Along the wall']
def contact():
    sheet=Image.new('RGB',(1320,950),'#13202a')
    d=ImageDraw.Draw(sheet)
    for i,(k,c) in enumerate(views):
        path=test/f'matched-{k}.png'
        if not path.is_file():continue
        with Image.open(path) as im:
            assert im.size==(1536,1024)
            im.thumbnail((434,290),Image.Resampling.LANCZOS)
            x=3+i%3*440;y=4+i//3*316
            sheet.paste(im,(x,y));d.text((x+3,y+294),titles[i],fill='white',font=ImageFont.truetype('segoeui.ttf',14))
    sheet.save(test/'All.jpg',quality=92)
def pair(name,box=None):
    imgs=[]
    for file in (out/(name+'.png'),test/('matched-'+name+'.png')):
        pic=Image.open(file).convert('RGB')
        assert pic.size==(1536,1024)
        if box:pic=pic.crop(box)
        pic.thumbnail((782,530),Image.Resampling.LANCZOS)
        imgs.append(pic)
    w,h=imgs[0].size
    board=Image.new('RGB',(w*2+24,h+50),'#121d24')
    d=ImageDraw.Draw(board)
    for i,v in enumerate(imgs):
        x=8+i*(w+8);board.paste(v,(x,42))
        d.text((x+5,7),('Before','After')[i],font=ImageFont.truetype('segoeuib.ttf',20),fill=(244,244,238))
    board.save(test/(name+('-detail' if box else '-pair')+'.jpg'),quality=96,subsampling=0)
def gallery():
    digest=hashlib.sha256((lab/'assets/isla_vista/block.gltf').read_bytes()).hexdigest()
    for prefix,stem in [('matched-','matched'),('new-','after')]:
        manifest=test/(stem+'.json')
        info=json.loads(manifest.read_text())
        assert info['scene']==digest and info['views']==[list(v) for v in views]
        assert (test/(stem+'.log')).read_text(errors='replace').count('OK shot')==13
        for name,_ in views:
            frame=test/(prefix+name+'.png')
            assert frame.stat().st_mtime_ns>=manifest.stat().st_mtime_ns
            with Image.open(frame) as pic:
                assert pic.size==(1536,1024)
                pic.verify()
    for k,c in views:
        pair(k)
    pair('Joint',(418,455,1200,978))
    pair('Together',(265,415,1047,938))
    pair('House',(578,612,1360,923))
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>6570 Del Playa • Street comparisons</title>
<style>body{margin:0 auto;max-width:2050px;background:#10181e;color:#faf9f5;font:16px system-ui;padding:2vw}
h1{font-size:clamp(22px,3.6vw,52px);letter-spacing:-.04em;margin:0}p{color:#c4d4dc}nav{display:flex;gap:6px;flex-wrap:wrap;margin:20px 0}
button{font:inherit;font-size:14px;background:#253641;color:#eaf1ef;border:0;padding:9px 14px;border-radius:4px;cursor:pointer}button[aria-pressed=true]{background:#f2bb83;color:#1b252b}
figure{margin:0}figcaption{font-size:14px;color:#c4d4dc;margin:0 0 8px}img{display:block;width:100%}
main{display:grid;grid-template-columns:1fr 1fr;gap:10px} a{color:#f2bb83} #mix{position:relative}
#top{position:absolute;inset:0;clip-path:inset(0 0 0 50%)}input{accent-color:#ffb880;width:100%;margin:14px 0}
[hidden]{display:none!important}footer{margin:14px 0;font-size:14px;color:#abbcc3}#bar{position:absolute;inset:0 auto 0 50%;width:2px;background:#fff}</style>
<h1>6570 Del Playa</h1><p>Matched Cybrvybe renders · 1536 × 1024 · 36 frames · DLSS Ray Reconstruction at native resolution</p>
<nav></nav><p><button id="toggle">Compare with slider</button> &nbsp; Use ← and → to change cameras. Select either image to inspect its original PNG.</p>
<main><figure><figcaption>Before</figcaption><a target="_blank"><img alt="Before"></a></figure>
<figure><figcaption>After</figcaption><a target="_blank"><img alt="After"></a></figure></main>
<section hidden><div id="mix"><img alt="Before"><img id="top" alt="After"><div id="bar"></div></div>
<input type="range" min="0" max="100" value="50" aria-label="Before and after divider"></section>
<footer>Left · Before &nbsp; / &nbsp; Right · After &nbsp; &nbsp; <a href="Filters.jpg">Filter and lighting tests</a> &nbsp; <a href="matched-Low.png">Curb close-up</a> &nbsp; <a href="matched-Lip.png">Joint close-up</a> &nbsp; <a href="Mesh.jpg">Bare mesh</a> &nbsp; <a id="live" target="_blank">Current sky</a></footer>
<p>Original-size crops &nbsp; <a href="Joint-detail.jpg">One joint</a> &nbsp; <a href="Together-detail.jpg">Curb and wall</a> &nbsp; <a href="House-detail.jpg">Slab alignment</a></p>
<script>const names=CAMERAS, titles=TITLES, nav=document.querySelector("nav"), main=document.querySelector("main"), section=document.querySelector("section"), range=document.querySelector("input");
let active=0;function show(i){active=(i+names.length)%names.length;let key=names[active];let files=["../street-set/"+key+".png","matched-"+key+".png"];document.querySelectorAll("img").forEach((el,j)=>el.src=files[j%2]);document.querySelector("#live").href="new-"+key+".png";main.querySelectorAll("a").forEach((a,j)=>a.href=files[j]);nav.querySelectorAll("button").forEach((b,j)=>b.setAttribute("aria-pressed",j===active));}
titles.forEach((s,i)=>{let b=document.createElement("button");b.textContent=s;b.onclick=()=>show(i);nav.append(b)});
document.onkeydown=e=>{if(e.target===range)return;if(e.key==="ArrowLeft")show(active-1);if(e.key==="ArrowRight")show(active+1)};
document.querySelector("#toggle").onclick=e=>{main.hidden=!main.hidden;section.hidden=!main.hidden;e.target.textContent=main.hidden?"Show side by side":"Compare with slider"};
range.oninput=()=>{document.querySelector("#top").style.clipPath="inset(0 0 0 "+range.value+"%)";document.querySelector("#bar").style.left=range.value+"%"};
show(6);</script></html>'''
    (test/'Compare.html').write_text(body.replace('CAMERAS',json.dumps([k for k,c in views])).replace('TITLES',json.dumps(titles)),encoding='utf8')
    durations={}
    for log in (out/'engine.log',test/'after.log',test/'trials.log',test/'matched.log'):
        a=np.array([int(v) for v in re.findall('OK shot .*?wall_ms=([0-9]+)',log.read_text(errors='replace'))])
        durations[log.name]=a.tolist()
        print(log.name,len(a),'captures, warm median and range milliseconds',np.median(a[1:]),a[1:].min(),a[1:].max())
    (test/'durations-ms.json').write_text(json.dumps(durations,indent=2))
if __name__=='__main__':
    contact()
    if '--contact' not in sys.argv:gallery();analyze()
