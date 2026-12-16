"""Create ungraded pairs from completed private Studio session receipts."""
import json
import re
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

agents = Path(__file__).resolve().parents[1] / 'out/agents'
study = agents/'canopy-study'
font = ImageFont.truetype('segoeuib.ttf',19)
meta = ImageFont.truetype('segoeui.ttf',16)
pairs = [
    ('palm','palm-control','palm-bounce','Original','Transmission and indirect light'),
    ('bounce','palm-key','palm-bounce','New sky and direct transmission','Same settings with new indirect light'),
    ('street','street-control','canopy-bounce','Original','New sky and foliage'),
    ('porch','porch-control','porch-bounce','Original','New foliage and indirect light')]

def read(prefix):
    candidates = sorted(agents.glob(prefix+'-*/result.json'),key=lambda p:p.stat().st_mtime)
    p = candidates[-1]
    receipt = json.loads(p.read_text())
    log = p.with_name('game.log').read_text(errors='replace')
    receipt['camera'] = re.search(r'Captured current view at (.*)',log)[1]
    receipt['fps'] = float(re.search(r'frames \(([.0-9]+) FPS\)',log)[1])
    receipt['path'] = p.parent.name
    frame = Image.open(p.with_name('frame.png')).convert('RGB')
    assert frame.size == (768,576)
    return frame,receipt

def measure(name,images):
    a,b = [np.array(i,dtype=float) for i in images]
    def y(rgb):
        return rgb @ [.2126,.7152,.0722]
    if name=='street':
        return dict(sky_rgb=[np.median(i[65:119,350:490],axis=(0,1)).tolist() for i in (a,b)],
                    sun_wall=[round(float(np.median(y(i[224:247,407:448]))),2) for i in (a,b)])
    if name=='porch':
        a,b = a[387:576,:280],b[387:576,:280]
    def green(i):
        r,g,blue = i.transpose(2,0,1)
        return (g>r+3)&(g>blue+8)
    mask = green(a)&green(b)
    return dict(pixels=int(mask.sum()),foliage_luma_p10_p50_p90=[
        np.round(np.percentile(y(i)[mask],[10,50,90]),2).tolist() for i in (a,b)])

for name,left,right,l1,l2 in pairs:
    try:
        (a,r1),(b,r2) = read(left),read(right)
    except IndexError:
        continue
    for k in ('preset','camera','frames','mode'):
        assert r1[k]==r2[k], k
    diff = measure(name,[a,b])
    info = dict(sessions=[r1,r2],same_host=r1['host']==r2['host'],**diff)
    (study/f'{name}.json').write_text(json.dumps(info,indent=2))
    layout = Image.new('RGB',(1560,642),'#11171a')
    draw = ImageDraw.Draw(layout)
    for x,frame,title in [(8,a,l1),(784,b,l2)]:
        layout.paste(frame,(x,58))
        draw.text((x+5,15),title,fill='#faf9f6',font=font)
    label = 'Same Studio build' if info['same_host'] else 'Studio revisions differ'
    draw.text((1548,19),f"{label}    /    View {r1['preset']}    /    Frame {r1['frames']}",anchor='ra',font=meta,fill='#c0c8ce')
    layout.save(study/f'{name}.png')
    print(name,info['same_host'],r1['fps'],r2['fps'],diff)
