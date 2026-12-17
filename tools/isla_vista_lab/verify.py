"""Independently inspect glTF, camera pose, scene files and actual engine captures."""
from pathlib import Path
import json,math,shlex,os
import numpy as np
from PIL import Image
os.chdir(Path(__file__).resolve().parents[3])
base=Path('assets/isla_vista')
g=json.loads((base/'block.gltf').read_text())
data=np.memmap(base/'block.bin',mode='r',dtype='u1')
assert data.size==g['buffers'][0]['byteLength']
def read(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
 ty={5125:'<u4',5126:'<f4'}[a['componentType']]
 n={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
 assert v['byteLength']==4*n*a['count']
 return np.frombuffer(data,ty,a['count']*n,v['byteOffset']).reshape(-1,n)
counts=[];lo=np.full(3,np.inf);hi=-lo
for mesh in g['meshes']:
 tri=0
 for p in mesh['primitives']:
  attrs=p['attributes'];x=read(attrs['POSITION']);n=read(attrs['NORMAL']);indices=read(p['indices'])
  assert len(indices)%3==0 and indices.max()<len(x)==len(n)
  assert np.isfinite(x).all() and np.max(abs(np.linalg.norm(n,axis=1)-1))<.002
  mat=g['materials'][p['material']]
  if 'normalTexture'in mat:
   uv=read(attrs['TEXCOORD_0']);assert len(uv)==len(x) and np.isfinite(uv).all()
  tri+=len(indices)//3
 counts.append(tri)
for im in g['images']:
 with Image.open(base/im['uri'])as image:image.verify()
n=sum(counts[node['mesh']]for node in g['nodes'])
assert n==json.loads((base/'export.json').read_text())['triangles']
assert f'{n} tris' in Path('renders/show.log').read_text() or 'Loaded cooked' in Path('renders/show.log').read_text()
poses=[shlex.split(x)for x in (base/'cameras.txt').read_text().splitlines()]
folder=Path('../isla-63/world/block/tour/film/relief')
rows={r[0]:r for r in map(json.loads,(folder/'frames.jsonl').read_text().splitlines())}
errors={}
for i,tag in enumerate(['Inland','Corner','Front','Reverse','6570detail','6560street','6560detail']):
 r=rows[tag];p=np.array(r[5]);rx,ry,rz=r[6]
 cam=np.array(poses[i][1:],float)
 # Independent XYZ Euler reconstruction including nonzero roll.
 sx,sy,sz=np.sin([rx,ry,rz]);cx,cy,cz=np.cos([rx,ry,rz])
 R=np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])@np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
 forward=np.array([-R[0,2],-R[2,2],R[1,2]])
 right=np.cross(forward,[0,1,0]);right/=np.linalg.norm(right)
 roll=np.radians(cam[7])
 actual=right*np.cos(roll)+np.cross(right,forward)*np.sin(roll)
 assert np.linalg.norm(actual-[R[0,0],R[2,0],-R[1,0]])<1e-4
 dist=np.linalg.norm(cam[:3]-[p[0],p[2],-p[1]])
 angle=np.linalg.norm((cam[3:6]-cam[:3])/12-forward)
 errors[tag]=[dist,angle]
 assert dist<.0001 and angle<.0001 and abs(cam[6]-r[7])<.001,(tag,dist,angle)
 a=rows['before'+tag]
 assert np.allclose(a[5],r[5],atol=1e-4) and np.allclose(a[6],r[6],atol=1e-4) and a[7:]==r[7:]
lum=[]
for j,_ in enumerate(poses):
 if poses[j][0].endswith('4x3'):continue
 with Image.open('renders/dp-%02d.png'%j) as im:
  assert im.size==(1600,900)
  x=np.asarray(im.convert('L'));lum.append([round(float(x.mean()),2),round(float(x.std()),2)])
print(len(g['nodes']),'nodes',n,'instanced triangles. Worst camera errors (m, rad)',np.max(list(errors.values()),0),'luma mean and SD',lum)
Path('renders/verified.json').write_text(json.dumps(dict(triangles=n,unique=sum(counts),cameraErrors=errors,luminance=lum),indent=1))
