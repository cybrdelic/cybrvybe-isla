"""Compare point-for-point against the real street before reviewing pixels."""
from compare import root,font
from PIL import Image,ImageDraw
import json,numpy as np
a=np.load(root.parent/'pavement-life/baseline.npz')
b=np.load(root/'toe.npz')
for k in ['f','uv']:assert np.array_equal(a[k],b[k])
p,q=a['p'],b['p']
assert np.array_equal(p[:,:2],q[:,:2])
dz=q[:,2]-p[:,2]
assert dz.min()>=0 and dz.max()<.021
assert np.array_equal(a['rgb'][dz==0],b['rgb'][dz==0])
f=a['f']
area=lambda x:np.linalg.norm(np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0]),axis=1)
use=dz[f].max(1)>.0001
before=area(p[f[use]]);after=area(q[f[use]])
assert (after[before>0]>0).all()
report=json.loads((root/'toe.json').read_text())
report.update(changed_faces=int(use.sum()),affected_area_ratio=float(after.sum()/before.sum()))
def shot(n):return Image.open(root/f'final-{n}.png').convert('RGB')
board=Image.new('RGB',(1520,1440),'#10191e')
d=ImageDraw.Draw(board)
d.text((12,8),'6570 Del Playa     /     Same mesh, local changes to the broken edge',font=font(30),fill='#ffd18f')
for i,(box,description) in enumerate([((0,40,1536,920),'Full opening'),((0,466,959,1015),'Broken edge'),((0,625,640,991),'Stone and fines')]):
    for col,key in enumerate(('installed','toe')):
        image=shot(key+'-low')
        x=12+col*751;y=60+i*457
        d.text((x,y),('Street mesh' if col==0 else 'Local infill test')+'     /     '+description,font=font(21),fill='white')
        board.paste(image.crop(box).resize((742,420),Image.Resampling.LANCZOS),(x,y+31))
board.save(root/'Toe.jpg',quality=94,subsampling=0)
a=np.asarray(shot('installed-low'),float);b=np.asarray(shot('toe-low'),float)
d=np.abs(a-b).mean(2)
report.update(mean_absolute_rgb=float(d.mean()),pixels_over_5=int((d>5).sum()),repeat_mae=float(np.abs(a-np.asarray(shot('installed-repeat'),float)).mean()))
(root/'toe-check.json').write_text(json.dumps(report,indent=2))
print(report)
