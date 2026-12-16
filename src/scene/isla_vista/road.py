"""Subdivide the existing road face boundaries without changing grade or footprint.
Bake the site's 10 cm tire and dust lookup into COLOR_0. The fine channels stay tiled.
"""
from pathlib import Path
import numpy as np, json,sys
from PIL import Image
src=Path(sys.argv[1])
data=json.loads((src/'district.json').read_text())|json.loads((src/'check/shore_ground.json').read_text())
a=np.array(data['roads'],dtype=np.float64)
def signed(t):
 x,y=(t[:,1]-t[:,0]).T;u,v=(t[:,2]-t[:,0]).T
 return x*v-y*u
a[signed(a)<0]=a[signed(a)<0,::-1]
area=signed(a).sum()*.5
a=a[signed(a)>1.e-9]
parts=[]
for _ in range(45):
 d=((a-np.roll(a,-1,1))**2).sum(2)
 full=d.max(1)<=.315**2
 parts.append(a[full])
 if full.all():break
 p=a[~full];i=d[~full].argmax(1)
 r=np.arange(len(i));u,v,w=[p[r,(i+j)%3]for j in range(3)]
 mid=(u+v)*.5
 a=np.concatenate([np.stack([u,mid,w],1),np.stack([mid,v,w],1)])
else:raise RuntimeError('nonconvergent road split')
tri=np.concatenate(parts)
assert abs(signed(tri).sum()*.5-area)<1.e-5
points,indices=np.unique(tri.reshape(-1,2),axis=0,return_inverse=True)
mask=np.array(Image.open(src/'check/contact.png')).astype('f')/255.
x,y=points.T
px=np.clip(np.rint((x+36)*10).astype(int),0,mask.shape[1]-1)
py=np.clip(np.rint((89-y)*10).astype(int),0,mask.shape[0]-1)
wear,dust,margin=mask[py,px,:3].T
rng=np.random.default_rng(91820)
def field(span):
 grid=rng.normal(size=(301,420))
 u=(x+106)/span;v=(y+130)/span
 i=np.floor(u).astype(int)%419;j=np.floor(v).astype(int)%300
 f=u%1;g=v%1
 return (grid[j,i]*(1-f)+grid[j,i+1]*f)*(1-g)+(grid[j+1,i]*(1-f)+grid[j+1,i+1]*f)*g
base=(.804+.081*field(6.)+.052*field(1.23)+.032*field(.43))*(1-.225*wear)
col=base[:,None]*[.95,.962,1.0]+dust[:,None]*[.36,.285,.19]
ind=indices.ravel().astype('uint32')
np.savez(src/'check/seal.npz',points=points.astype('f'),indices=ind,colors=np.clip(col,.24,1.).astype('f'))
print('road area, vertices, triangles, fraction worn',area,len(points),len(ind)//3,(wear>.5).mean())
