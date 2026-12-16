"""Visual audit of the actual G channel, all camera stops and matched render comparisons."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json, shlex
import numpy as np

root = Path(__file__).resolve().parents[3]
base = root / 'assets/isla_vista'
out = root / 'renders'
rows = json.loads((base/'finishes.json').read_text())
cams = [shlex.split(s)[0] for s in (base/'cameras.txt').read_text().splitlines()]
cams=[x for x in cams if not x.endswith('4x3')]
def sheet(title, sub, w, h, columns, tiles, name):
    margin = 24
    size = (2*margin+(w+12)*columns-12, 98+(h+39)*((len(tiles)+columns-1)//columns))
    page = Image.new('RGB',size,'#10181c')
    pen = ImageDraw.Draw(page)
    def label(x,y,t,n=16,color='#dae5e3'):
        font=ImageFont.truetype('segoeui.ttf',n)
        pen.text((x,y),t,font=font,fill=color)
    label(margin,12,title,28)
    label(margin,55,sub,16,'#8fc7bb')
    for i,(im,text) in enumerate(tiles):
        x,y = margin+i%columns*(w+12), 90+i//columns*(h+39)
        page.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
        label(x,y+h+4,text,15)
    page.save(out/name)
    print(name, page.size)
entries={}
for mat in rows.values():
    entries.setdefault(mat['family'],[]).append(mat['uri'])
tiles=[]
for family,uris in sorted(entries.items()):
    with Image.open(base/uris[0]) as im:
        green=im.convert('RGB').getchannel('G')
        tiles.append((green,f"{family.replace('_',' ')}   /   {len(uris)}"))
sheet('Del Playa    /    Surface roughness','Linear green channel before scaling. Lighter pixels scatter reflections more broadly. Counts show material assignments.',200,200,6,tiles,'roughness.png')
tiles=[(Image.open(out/f'dp-{j:02d}.png'),f'{j+1:02d}    {cam}') for j,cam in enumerate(cams)]
sheet('Isla Vista    /    Camera survey','Cybrvybe Engine     /     Hardware ray tracing     /     40 frames per view     /     1600 × 900',352,198,4,tiles,'views.jpg')
tiles=[]
film=root/'../isla-63/world/block/tour/film'
for i,ref in ((0,'relief/Inland.jpg'),(2,'field/6570-photo.jpg'),(1,'relief/Corner.jpg'),(13,'terrace/Wicker.jpg')):
    frame=f'dp-{i:02d}.png'
    a=Image.open(out/'rough-only'/frame)
    b=Image.open(out/frame)
    c=Image.open(film/ref).convert('RGB')
    c.thumbnail((496,279),Image.Resampling.LANCZOS)
    canvas=Image.new('RGB',(496,279),'#10181c')
    canvas.paste(c,((496-c.width)//2,(279-c.height)//2))
    tiles += [(a,cams[i]+'    /    Roughness pass'),(b,'Updated daylight and surfaces'),(canvas,'Site photo    /    6570' if i==2 else 'Cycles    /    Earlier render')]
sheet('Del Playa    /    Street depth','Left and middle use the same engine camera. The right column provides visual references. The photograph has a different lens and viewpoint.',496,279,3,tiles,'daylight.jpg')
d = out/'matching'
tiles=[]
stats={}
for i in (0,3,13,14,15,16):
    a,b = [Image.open(d/f'{k}{i}.png').convert('RGB') for k in ('base','new')]
    diff = np.abs(np.asarray(b,dtype='int16')-np.asarray(a,dtype='int16'))
    stats[cams[i]]={'meanAbsCodeDifference':float(diff.mean()),'p95':float(np.quantile(diff,.95))}
    if i in (0,13,14,15):
        tiles += [(a,cams[i]+'    /    Constant mean'),(b,'Textured roughness'),(Image.fromarray(np.clip(diff*10,0,255).astype('uint8')),'Absolute difference ×10')]
sheet('Isla Vista    /    Roughness comparison','Matched camera and light. The difference view also includes sampling and temporal reconstruction noise.',480,270,3,tiles,'comparison.png')
(d/'difference.json').write_text(json.dumps(stats,indent=2))
print(stats)
