"""Independent common-point sample of geometry changes across the matched frames."""
import numpy as np,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parents[3]/'renders/6570/growth/pavement-life'
from pavement_gallery import title,font
a=np.load(root/'step-0.npz')
p,f=a['p'],a['f']
y,x=np.mgrid[.06:2.13:.003,-1.33:1.33:.003]
tree=cKDTree(p[:,:2])
dist,ids=tree.query(np.stack((x,-y),axis=-1))
board=Image.new('RGB',(1500,965),'#12191f')
pen=ImageDraw.Draw(board)
pen.text((14,12),'6570  /  Pavement loss relative to fresh asphalt',font=font(31,True),fill='white')
colors=np.array([[34,45,53],[58,86,96],[104,175,171],[243,204,135],[215,107,56],[241,231,218]])
ticks=[0,2,10,30,70,150]
for j,k in enumerate(ticks):
    x0=17+j*158
    pen.rectangle((x0,68,x0+26,91),fill=tuple(colors[j]))
    pen.text((x0+36,65),str(k)+' mm',font=font(18),fill='white')
log=[]
for i in range(6):
    z=np.load(root/f'step-{i}.npz')
    v=z['p']
    assert np.array_equal(v[:,:2],p[:,:2]) and np.array_equal(z['f'],f)
    mm=(p[ids,2]-v[ids,2])*1000
    frac=100*float((mm>10).mean())
    other=json.loads((root/f'step-{i}.json').read_text())
    expected=100*other['damaged']/other['area']
    log.append([i,round(frac,3),round(expected,3)])
    rgb=np.stack([np.interp(mm,ticks,c) for c in colors.T],axis=2).astype('uint8')
    left=12+(i%3)*496;top=112+(i//3)*422
    pen.text((left,top),title[i],font=font(20,True),fill='white')
    board.paste(Image.fromarray(rgb).resize((484,377),Image.Resampling.LANCZOS),(left,top+32))
print(log,flush=True)
board.save(root/'Loss.jpg',quality=94)
(root/'sample.json').write_text(json.dumps(log))
