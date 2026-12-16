"""Create two matched image pairs and a local comparison with a draggable split."""
from pathlib import Path
import json,re,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
lab=Path(__file__).resolve().parents[3]/'renders/6570/weather'
out=lab/(sys.argv[1] if len(sys.argv)>1 else 'final')
def load(name):return np.asarray(Image.open(out/(name+'.png')).convert('RGB'),float)
def save(name,a): Image.fromarray(np.uint8(np.rint(a))).save(out/(name+'.png'))
log=(out/'engine.log').read_text(errors='replace')
times=[int(x) for x in re.findall(r'wall_ms=(\d+)',log)]
assert len(times)==9
stats={}
images=[]
for mode in ['before','after']:
    stack=np.stack([load('porch-'+mode+'-'+str(i)) for i in range(3)])
    avg=stack.mean(0)
    images.append(avg)
    save('bounce-'+mode,avg)
    stats[mode]=dict(wall_ms=[times[j] for j in ([3,6,7] if mode=='before' else [4,5,8])],
        repeat_mad=float(abs(stack[0]-stack[2]).mean()))
def luma(a):return a@np.array([.2126,.7152,.0722])
for key,x0,x1,y0,y1 in [('soffit',80,357,84,106),('shade',16,100,230,370),('sun',497,610,190,367),('whole',0,960,0,720)]:
    a,b=[luma(x[y0:y1,x0:x1]) for x in images]
    stats[key]=dict(before=a.mean(),after=b.mean(),absolute_change=abs(b-a).mean())
stats['clip']=[float((x>=254).all(-1).mean()) for x in images]
print(stats)
(out/'results.json').write_text(json.dumps(stats,indent=2))
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
bold=ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf',23)
pairs=[('cloud','Marine clouds','Original sampling','Distance-based sampling'),
       ('bounce','Indirect sunlight','Original bounce estimate','Cloud-filtered bounce and extra shade sample')]
html='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Isla Vista | Lighting study</title><style>
body{background:#101416;color:#f5f1e8;max-width:960px;margin:35px auto;padding:0 18px 72px;font:16px/1.4 system-ui}h1{font-weight:550}h2{font-weight:500;margin:48px 0 8px}p{color:#b7c5cd}div{position:relative;aspect-ratio:4/3;--cut:50%}img{position:absolute;width:100%;inset:0}img+img{clip-path:inset(0 calc(100% - var(--cut)) 0 0)}div:after{content:"";position:absolute;inset:0 auto 0 var(--cut);width:2px;background:white;pointer-events:none}input{width:100%;accent-color:#eeb887;cursor:ew-resize}div input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;z-index:1}section{display:flex;justify-content:space-between;font-size:15px;margin:12px 0}a{color:inherit;text-decoration:underline;text-underline-offset:4px}</style>
<h1>Isla Vista · 6570 Del Playa</h1><p>Drag across either view to compare the same pixels. The left side shows the earlier render. Both use the same camera and exposure.</p>'''
for key,title,first,second in pairs:
    canvas=Image.new('RGB',(1592,648),'#12191d')
    draw=ImageDraw.Draw(canvas)
    for i,(label,caption) in enumerate([('before',first),('after',second)]):
        x=12+790*i
        draw.text((x+3,13),label.title(),font=bold,fill='#fff4e1')
        draw.text((x+108,14),caption,font=font,fill='#bdc8cf')
        canvas.paste(Image.open(out/(key+'-'+label+'.png')).convert('RGB').resize((778,584),Image.Resampling.LANCZOS),(x,53))
    canvas.save(out/(key+'.jpg'),quality=95,subsampling=0)
    html+=f"""<h2>{title}</h2><section><a href="{key}-before.png">Before · {first}</a><a href="{key}-after.png">After · {second}</a></section>
<div><img alt="After" src="{key}-after.png"><img alt="Before" src="{key}-before.png"><input type="range" aria-label="{title} comparison" oninput="this.parentNode.style.setProperty('--cut',this.value+'%')"></div>"""
html+='<p>960 × 720 · DLSS Ray Reconstruction at 1× · 24 frames per capture. Each porch image averages three captures. The direct sunlight, cloud field and exposure are fixed in the porch comparison. Look at the underside of the balcony and the stucco beside the window.</p></html>'
(out/'compare.html').write_text(html,encoding='utf-8')

