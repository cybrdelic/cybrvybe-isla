"""Assemble matched Cycles comparisons from completed frames."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
import json,sys,re,zipfile,hashlib
here=Path(__file__).resolve().parent
root=here.parents[3]/'renders/6570/growth/pavement-lab'
old=root.parent/'pavement-life'
names=['Fresh mix','Binder wear','First fractures','Linked cracks','Local breakup','Widespread failure']
def font(n):return ImageFont.truetype('segoeuib.ttf',n)
def make():
    stats=json.loads((root/'audit.json').read_text())
    titles=['Overview','Road level']
    times={}
    for f in [root/'final-5.log',root/'final-3.log',root/'final-installed.log',root/'final-toe.log']:
        s=f.read_text(errors='replace')
        times.update({k:float(v) for k,v in re.findall(r'CAPTURE ([\w-]+) ([\d.]+)',s)})
    assert len(times)>=15,times
    (root/'times.json').write_text(json.dumps(times,indent=2))
    images=[]
    for view,suffix in enumerate(['','-low']):
        sheet=Image.new('RGB',(1500,1584),'#11191d')
        draw=ImageDraw.Draw(sheet)
        for i,name in enumerate(names):
            stem=f'final-{i}{suffix}'
            a=Image.open(old/(stem+'.png')).convert('RGB')
            b=Image.open(root/(stem+'.png')).convert('RGB')
            assert a.size==b.size==(1536,1024)
            b.save(root/(stem+'.jpg'),quality=94,subsampling=0)
            images.append(hashlib.sha256(b.tobytes()).hexdigest())
            x=8+i%2*746;y=4+i//2*526
            draw.text((x+3,y+1),f'0{i+1}',font=font(20),fill='#efb467')
            draw.text((x+46,y),name,font=font(21),fill='#f4f1e9')
            sheet.paste(b.resize((738,492),Image.Resampling.LANCZOS),(x,y+30))
            pair=Image.new('RGB',(1584,572),'#10191e')
            for j,im in enumerate([a,b]):
                xx=4+792*j
                ImageDraw.Draw(pair).text((xx+8,9),['Previous','Rebuilt'][j]+f'    /    0{i+1}    '+name,font=font(19),fill='white')
                pair.paste(im.resize((784,523),Image.Resampling.LANCZOS),(xx,44))
            pair.save(root/f'Pair-{i}{suffix}.jpg',quality=95,subsampling=0)
        sheet.save(root/f'Stages{suffix}.jpg',quality=94,subsampling=0)
    assert len(set(images))==12
    for number in ['reference','reverse','relief']:
        im=Image.open(root/f'final-{number}.png').convert('RGB')
        im.save(root/f'final-{number}.jpg',quality=93)
    import numpy as np
    r=np.array(Image.open(root/'final-reference.png'),float)[:,:,:3]
    t=np.array(Image.open(root/'final-3-low.png'),float)[:,:,:3]
    print('Display absolute difference from 96 samples',np.mean(abs(t-r)),np.percentile(abs(t-r),95),times)
    html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Del Playa / Asphalt study</title>
<style>*{box-sizing:border-box}body{margin:0;background:#10181b;color:#f7f3ee;font:16px/1.5 system-ui}main{width:min(1460px,96%);margin:2vh auto}header,nav,footer{display:flex;align-items:center;justify-content:space-between;gap:7px;flex-wrap:wrap}h1{letter-spacing:-.04em;font-size:clamp(20px,3vw,36px);font-weight:540;margin:3px 0 12px}small,a{color:#f3bb7a}button{color:inherit;background:#19252a;border:1px solid #354549;font:inherit;padding:.52em .75em;cursor:pointer}nav button{flex:1 1 142px}button[aria-pressed=true]{color:#161814;background:#f6c990}img{display:block;width:100%;max-height:66vh;object-fit:contain;margin:1.2em auto;background:#0a1012}input{width:100%;margin:1em 0;accent-color:#efba7a}footer{font-size:14px;color:#a4b0b2;border-top:1px solid #415155;padding:.8em 0}#detail{font-variant-numeric:tabular-nums}</style>
<main><small>6570 DEL PLAYA &nbsp; / &nbsp; CYCLES</small><header><h1>Asphalt under load</h1><div><button id="wide">Overview</button> <button id="low">Road level</button> <button id="pair">Compare with original</button></div></header>
<nav id="buttons"></nav><input type="range" min="0" max="5" step="1" id="slider" aria-label="Stage">
<header><strong id="name"></strong><span id="detail"></span></header>
<a id="full"><img id="frame" alt="Pavement render"></a>
<footer><span>Click the image for full size. Use the arrow keys to change stages.</span><a href="final-relief.jpg">Geometry</a><a href="final-reverse.jpg">Reverse</a><a href="final-reference.png">96 samples</a><a href="Notes.md">Tests and limitations</a></footer></main>
<script>
const names=LABELS,data=DATA,el=id=>document.getElementById(id)
let index=0,low=false,pair=false
const buttons=names.map((v,i)=>{let b=document.createElement('button');b.textContent=v;b.onclick=()=>draw(i);el('buttons').append(b);return b})
function draw(i){index=Math.max(0,Math.min(5,i));let info=data[index],suffix=low?'-low':'',base=(pair?'Pair-':'final-')+index+suffix;el('frame').src=base+'.jpg';el('frame').alt=names[index];el('full').href=base+(pair?'.jpg':'.png');el('name').textContent='0'+(index+1)+'    /    '+names[index];el('slider').value=index;el('detail').textContent=info.passBlocks+' load blocks   ·   '+info.released_pct.toFixed(2)+'% released in test area   ·   '+info.chips+' loose pieces in scene';buttons.forEach((b,j)=>b.setAttribute('aria-pressed',j===index));el('wide').setAttribute('aria-pressed',!low);el('low').setAttribute('aria-pressed',low);el('pair').setAttribute('aria-pressed',pair)}
el('wide').onclick=()=>{low=false;draw(index)};el('low').onclick=()=>{low=true;draw(index)};el('pair').onclick=()=>{pair=!pair;draw(index)};el('slider').oninput=e=>draw(+e.target.value);document.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();draw(index+(e.key==='ArrowRight'?1:-1))}});draw(0)
</script></html>"""
    html=html.replace('<nav id="buttons">','<p><a href="Field.jpg">Photo references</a> &nbsp; / &nbsp; <a href="Benchmark.jpg">Isla Vista comparison</a> &nbsp; / &nbsp; <a href="Break.jpg">Engine capture</a></p><nav id="buttons">')
    html=html.replace('Photo references</a>', 'Photo references</a> &nbsp; / &nbsp; <a href="Street.jpg">Original and photos</a> &nbsp; / &nbsp; <a href="Toe.jpg">Local infill</a>')
    (root/'Compare.html').write_text(html.replace('LABELS',json.dumps(names)).replace('DATA',json.dumps(stats['frames'])),encoding='utf8')
def pack():
    files=[p for pattern in ['final-*.jpg','final-*.png','Pair-*.jpg','Stages*.jpg','*.md','Compare.html','surface-*.json','audit.json','times.json','rest.json'] for p in root.glob(pattern)]
    files.extend(root.glob('graded*.json'))
    files.extend(root/f for f in ('Field.jpg','Benchmark.jpg','Break.jpg','RoadPhotos.jpg','first-fill.jpg'))
    files.extend(root/f for f in ('Street.jpg','Toe.jpg','toe-check.json'))
    with zipfile.ZipFile(root/'Del-Playa-Cycles.zip','w') as z:
        for f in files:z.write(f,f.name)
    with zipfile.ZipFile(root/'Del-Playa-Cycles.zip') as z:assert z.testzip() is None
    print(len(files),'files')
if __name__=='__main__':
    if '--pack' in sys.argv:pack()
    else:make()
