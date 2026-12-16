import json,numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[3]
base=root/'renders/relief/assets/isla_vista'
cam=json.load(open(root/'renders/6570/camera.json'))
eye=cam['eye'];R=np.array(cam['rotation']);f=cam['lens']*1120/36
g=json.load(open(base/'block.gltf'))
data=np.memmap(base/'block.bin','u1','r')
def read(i):
 a=g['accessors'][i]
 return np.frombuffer(data,'<f4',3*a['count'],g['bufferViews'][a['bufferView']]['byteOffset']).reshape(-1,3)
def project(p):
 x,y,z=((p-eye)@R).T;return np.stack([560-x*f/z,420+y*f/z,-z],axis=1)
for n in g['nodes']:
 xf=np.array(n['matrix']).reshape(4,4)
 mesh=g['meshes'][n['mesh']]
 for p in mesh['primitives']:
  a=p['attributes']['POSITION']
  box=g['accessors'][a]
  mid=np.mean([box['min'],box['max']],0)@xf[:3,:3]+xf[3,:3]
  if abs(mid[0]-85)>np.linalg.norm(np.subtract(box['min'],box['max']))*.55+10:continue
  pts=read(a)@xf[:3,:3].astype('f')+xf[3,:3].astype('f')
  q=project(pts[:,[0,2,1]]*[1,-1,1])
  u,v,d=q.T
  ok=(u>327)&(u<356)&(v>502)&(v<530)&(d>0)&(d<20)
  if ok.any():
   print(n['name'],g['materials'][p['material']]['name'],int(ok.sum()),np.round(q[ok][:1],2).tolist(),np.round(pts[ok][:1],2).tolist())
