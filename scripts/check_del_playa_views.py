"""CPU geometry inspection. No live Studio access or GPU required."""
import struct
import numpy as np
from numba import njit
from pathlib import Path
from PIL import Image
root=Path('out/district')
@njit(cache=True)
def shade(q,light,w,h):
 z=np.full((h,w),1.e8)
 result=np.full((h,w),232,np.uint8)
 for i in range(len(q)):
  x0,y0,z0=q[i,0];x1,y1,z1=q[i,1];x2,y2,z2=q[i,2]
  if min(z0,z1,z2)<=0.02:continue
  det=(x1-x0)*(y2-y0)-(y1-y0)*(x2-x0)
  if abs(det)<1e-7:continue
  for y in range(max(0,int(min(y0,y1,y2))),min(h,1+int(max(y0,y1,y2)))):
   for x in range(max(0,int(min(x0,x1,x2))),min(w,1+int(max(x0,x1,x2)))):
    b=((x-x0)*(y2-y0)-(y-y0)*(x2-x0))/det
    c=((y-y0)*(x1-x0)-(x-x0)*(y1-y0))/det
    if b<0 or c<0 or b+c>1:continue
    depth=1/((1-b-c)/z0+b/z1+c/z2)
    if depth<z[y,x]:result[y,x]=light[i];z[y,x]=depth
 for y in range(1,h-1):
  for x in range(1,w-1):
   d=z[y,x]
   if d<1e6 and max(d-z[y-1,x],d-z[y,x-1])>d*.008:result[y,x]//=2
 return result
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def view(v,cam,look,fov=.78):
 f=unit(np.array(look)-cam);r=unit(np.cross(f,[0,1,0]))
 n=unit(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]))
 n*=np.where(np.sum(n*(v[:,0]-cam),axis=1)>0,-1,1)[:,None]
 light=95+65*n[:,1]+60*np.maximum(0,n@unit([-.5,.4,.86]))
 q=(v-cam)@np.stack([r,np.cross(f,r),f],axis=1)
 # Clip huge spanning triangles in camera space before projection.
 keep=(q[:,:,2]>.025)
 fragments=[];shades=[]
 for i in np.flatnonzero(keep.any(1)&~keep.all(1)):
  poly=[]
  for j in range(3):
   a=q[i,j];b=q[i,(j+1)%3]
   if a[2]>.025:poly.append(a)
   if (a[2]>.025)!=(b[2]>.025):poly.append(a+(b-a)*((.025-a[2])/(b[2]-a[2])))
  for j in range(2,len(poly)):
   fragments.append([poly[0],poly[j-1],poly[j]]);shades.append(light[i])
 q=q[keep.all(1)];light=light[keep.all(1)]
 if fragments:
  q=np.concatenate([q,np.asarray(fragments)])
  light=np.concatenate([light,shades])
 q[:,:,:2]=q[:,:,:2]*960*fov/np.maximum(.0001,q[:,:,2:])+[480,320]
 return np.array(Image.fromarray(shade(q,light,960,640)).resize((480,320),Image.Resampling.LANCZOS))
def sheet(name,views):
 Image.fromarray(np.vstack([np.hstack(views[i:i+2]) for i in range(0,len(views),2)])).save(root/(name+'.png'))
tri=np.fromfile(root/'check.tri',dtype=[('id','i4'),('v','f4',(3,3))])
vehicles=[]
for i in range(2,6):
 v=tri['v'][tri['id']==i];c=(v.min((0,1))+v.max((0,1)))/2
 for d in ([4,1.9,4],[-4,1.1,-4]):vehicles.append(view(v,c+d,c,1.01))
sheet('garage',vehicles)
v=tri['v'][tri['id']==1]
sheet('guards',[view(v,x,[138,3.78,50.3],.78) for x in ([135,1.7,43],[142,5,45])])
with open('assets/isla_vista/del_playa_east.ivm','rb') as f:
 _,cnt=struct.unpack('<4sI',f.read(8));allv=[]
 for _ in range(cnt):
  name,m,n=struct.unpack('<48s48sI',f.read(100));v=np.fromfile(f,'<f4',n*9).reshape(-1,3,3)
  if not m.startswith(b'IV2_ClearGlass'):allv.append(v)
 v=np.vstack(allv)
sheet('east',[view(v,np.array(cam),target,f) for cam,target,f in [
 ([374,1.5,75],[370,3,61],.74),([360,9,34],[370,3,54],.82),
 ([335,3,78],[351,3,99],.78),([360,8.5,148],[355,3,125],.96),
 ([336,220,152],[345,0,82],.92),([301,1.46,68],[346,2,76],.81)]])
sheet('rooms',[view(v,np.array(cam),target,f) for cam,target,f in [
 ([354,1.29,95],[351.61,1.05,102],.68),([354,1.22,107],[351,1,102.9],.67),
 ([357,4.25,108],[351.8,3.56,102.9],.61),([358,4.36,114],[360,2.8,109],.58)]])
