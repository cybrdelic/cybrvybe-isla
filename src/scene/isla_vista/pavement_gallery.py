from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys,json,re
root=Path(__file__).resolve().parents[3]/'renders/6570/growth/pavement-life'
title=['Fresh asphalt','Surface wear','First cracks','Fatigue cracking','Potholes','Widespread failure']
def font(pt,b=False):
    return ImageFont.truetype('segoeuib.ttf' if b else 'segoeui.ttf',pt)
def convert(prefix):
    for p in root.glob(prefix+'-*.png'):
        with Image.open(p) as im:
            im.load();im.convert('RGB').save(p.with_suffix('.jpg'),quality=95,subsampling=0)
def board(suffix):
    out=Image.new('RGB',(1500,1584),'#11171b')
    draw=ImageDraw.Draw(out)
    for i in range(6):
        x,y=8+i%2*746,4+i//2*526
        im=Image.open(root/f'final-{i}{suffix}.png').convert('RGB')
        assert im.size==(1536,1024)
        draw.text((x+3,y+1),f'0{i+1}',font=font(20,True),fill='#e3ac6e')
        draw.text((x+46,y),title[i],font=font(21,True),fill='#f2f1ea')
        out.paste(im.resize((738,492),Image.Resampling.LANCZOS),(x,y+30))
    out.save(root/('Progression'+suffix+'.jpg'),quality=95,subsampling=0)
if __name__=='__main__':
    convert(sys.argv[1])
    if sys.argv[1]=='final':
        for s in ['', '-low']:board(s)
        m=[json.loads((root/f'step-{i}.json').read_text()) for i in range(6)]
        assert len(set(r['area'] for r in m))==1
        for a,b in zip(m,m[1:]):assert all(a[k]<=b[k] for k in ['peak_mm','deep','damaged'])
        print([(title[i],round(100*r['damaged']/r['area'],1)) for i,r in enumerate(m)])
    print([(p.name,p.stat().st_size) for p in root.glob('*.jpg')][:24])
