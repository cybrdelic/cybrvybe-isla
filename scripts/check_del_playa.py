"""CPU tests for assembled Del Playa geometry against the published objects."""
import json,subprocess,struct,sys
from pathlib import Path
import numpy as np
from check_studio_ui import run,root
out=root/'out/district'
out.mkdir(exist_ok=True)
assets=root/'assets/isla_vista'
manifest=json.loads((assets/'del_playa_east.json').read_text())
wings=manifest['wings']
assert len(set(b['way'] for b in wings))==len(wings)==51
# Use the assembled mesh triangles, without relying on the street's collision
# cache, to find the first floor, tread and ceiling along each vertical line.
def elevations(tri,x,z):
 a=tri[:,0];ab=tri[:,1]-a;ac=tri[:,2]-a
 dx=x-a[:,0];dz=z-a[:,2]
 determinant=ab[:,0]*ac[:,2]-ab[:,2]*ac[:,0]
 keep=abs(determinant)>1e-9
 determinant[~keep]=1
 u=(dx*ac[:,2]-dz*ac[:,0])/determinant
 v=(dz*ab[:,0]-dx*ab[:,2])/determinant
 keep&=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)
 return (a[:,1]+u*ab[:,1]+v*ac[:,1])[keep]
with open(assets/'del_playa_east.ivm','rb') as f:
 magic,groups=struct.unpack('<4sI',f.read(8));assert magic==b'IVE4'
 raw={};total=0;shades=[];campus_area=0.
 assert 0<groups<=2048
 for _ in range(groups):
  name,mat,count=struct.unpack('<48s48sI',f.read(100))
  v=np.fromfile(f,'<f4',9*count).reshape(-1,3,3)
  assert np.isfinite(v).all()
  raw.setdefault(name.rstrip(b'\0').decode(),[]).append(v)
  total+=count
  assert count<=300000 and total<=1920000
  owner=name.rstrip(b'\0').decode()
  if owner=='Ocean Road campus':
   e=v[:,1:].astype('f8')-v[:,:1]
   normal=np.cross(e[:,0],e[:,1])
   assert np.all(normal[:,1]>0),'vertical or reversed campus cell'
   campus_area+=normal[:,1].sum()*.5
  if owner=='Bluff groundcover':
   faces=np.sort(np.ascontiguousarray(v).view('V12').reshape(-1,3),axis=1).view('V36').ravel()
   assert len(np.unique(faces))==len(v),'overlapping leaf halves'
  if mat.rstrip(b'\0')==b'IV2_LampShadeWarm':
   shades.append(v.reshape(-1,900,3))
 # 0.02 square metres accommodates float32 quantization along the 736 m
 # perimeter at 608 m world X. A single dropped meter-scale cell must fail.
 assert abs(campus_area-152*216)<.02,campus_area
 buildings,trees=struct.unpack('<II',f.read(8))
 assert buildings==len(wings)+len(manifest['sliders'])+len(manifest['upperEntries'])==116
 assert trees==len(manifest['trees'])==71
 print('Ocean Road campus projected area (m2)',campus_area)
 f.seek(32*buildings+12*trees,1)
 fixtures,=struct.unpack('<I',f.read(4))
 sources=np.fromfile(f,'<f4',3*fixtures).reshape(-1,3)
 assert not f.read(1) and fixtures==455
 np.testing.assert_allclose(sources,manifest['lamps'],rtol=0,atol=.00002)
 # Recover each emitter from the lowest rim and diametrically opposite edges.
 shells=np.concatenate(shades)
 centers=(shells.min(1)+shells.max(1))/2
 centers[:,1]=shells[:,:,1].min(1)-.096
 distances=np.linalg.norm(sources[:,None,:]-centers[None,:,:],axis=2)
 assert (distances<.0001).sum()==fixtures==len(centers)
 assert np.max(distances.min(1))<.0001 and np.max(distances.min(0))<.0001
 print('District pendant alignment',fixtures,'max error (m)',distances.min(1).max())
 levels=0;headroom=10.;max_error=0.
 for b in wings:
  for flight in range(b['levels']-1):
   x,z=b['stair']
   tri=np.concatenate(raw[f"{b['key']} {b['address']} way {b['way']}"]).astype('f8')
   tri=tri[(tri[:,:,0].min(1)<x+.4)&(tri[:,:,0].max(1)>x-.4)]
   for i in range(-1,18):
    step=flight*3-.208+3*min(i+1,17)/17
    for offset in [-.29,0,.29]:
     values=elevations(tri,x+offset,z+(i+.5)*4.72/17)
     error=np.min(abs(values-step))
     max_error=max(error,max_error)
     assert error<.003,(b['address'],i,values)
     overhead=values[values>step+.025]
     if len(overhead):
      if min(overhead)-step<1.94:print("low",b["key"],b["address"],flight,i,min(overhead)-step)
      headroom=min(headroom,min(overhead)-step)
     levels+=1
 print('DP mesh audit',total,'triangles',levels,'tread and landing samples',max_error,'m max floor error',headroom,'m minimum headroom')
 assert headroom>=1.94
if '--mesh-only' not in sys.argv:run('check_del_playa.cpp')
