"""Build the 6570 reconstruction, keeping experimental variants off the desktop."""
from growth import *
import shutil,sys,subprocess as sp
from contextlib import ExitStack
from publish_studio import exclusive
from front_install import base,install
import atexit
root=lab.parents[2];dest=lab/'assets/isla_vista'
dest.mkdir(parents=True,exist_ok=True)
# Serialize only the copy and publish step. install.ps1 locks the same byte.
asset_lease=ExitStack()
atexit.register(asset_lease.close)
asset_lease.enter_context(exclusive(root/'build-fast/publish-assets.lock'))
source=base()
if (source/'.publishing').exists():
 raise RuntimeError('Main block is incomplete. Finish its install before publishing the study.')
g=json.loads((source/'block.gltf').read_text())
# Live Studio ignores intermediate writes. A failed export intentionally
# leaves the marker so partial files cannot replace the displayed scene.
marker=dest/'.publishing'
marker.write_text('Building the palm study')
for f in ['block.bin','cameras.txt','interior.txt']:shutil.copyfile(source/f,dest/f)
shutil.copytree(source/'maps',dest/'maps',dirs_exist_ok=True)
ids={v['name']:i for i,v in enumerate(g['materials'])}
unitInfo=next(a for a in json.load(open(root/'../isla-63/world/block/tour/units.json')) if a['address']=='6570')
XH,YH=np.asarray(unitInfo['axes'])
origin=np.array(unitInfo['o'])+XH*min(x[0]for x in unitInfo['xy'])
def rise(x,y):return .047+.011*np.sin(x*.75+y*1.96)+.009*np.cos(3.8*x+1.24*y)+.005*np.sin(8.24*x+2*y)
stations=[('West specimen',7.52,-5.59,-.008),('Court left',10.67,-2.85,-.32),('Court right',11.05,-2.64,.65),('Path specimen',3.93,-4.45,-.17)]
b=np.memmap(source/'block.bin','u1','r')
def read(k):
 a=g['accessors'][k]
 return np.frombuffer(b,'f',a['count']*3,g['bufferViews'][a['bufferView']]['byteOffset']).reshape(-1,3)
def write(v):
 i=v.ndim==1;v=np.ascontiguousarray(v,'<u4' if i else '<f4')
 assert np.isfinite(v).all()
 g['bufferViews'].append(dict(buffer=0,byteOffset=f.tell(),byteLength=v.nbytes,target=34963 if i else 34962))
 rec=dict(bufferView=len(g['bufferViews'])-1,count=len(v),componentType=5125 if i else 5126,type='SCALAR' if i else 'VEC'+str(v.shape[1]))
 if not i:rec.update(min=v.min(0).tolist(),max=v.max(0).tolist())
 g['accessors'].append(rec);f.write(v.tobytes());return len(g['accessors'])-1
def xy(world):
 v=world[:,[0,2]]*[1,-1]-origin
 return v@XH,v@YH
def field(data,x,y):
 return map_coordinates(data,[x/dx+mid,y/dx+mid],order=1,mode='constant',cval=0.)
def load(index,label,x,y,lean):
 d=dict(np.load(lab/f'tree{index}-mesh.npz'));q=np.load(lab/f'tree{index}.npz')
 if '--smooth' not in sys.argv:d.update(dict(np.load(lab/f'tree{index}-mantle.npz')))
 if '--old-fronds' not in sys.argv:d.update(dict(np.load(lab/f'tree{index}-fronds.npz')))
 if '--smooth' not in sys.argv:d.update(dict(np.load(lab/f'tree{index}-fringe.npz')))
 if '--smooth' not in sys.argv:
  v=np.load(lab/f'tree{index}-sleeve.npz')
  for suffix in 'PFUC':
   data=v['sleeve'+suffix]
   if suffix=='F':data=data+len(d['bootP'])-len(v['sleeveP'])
   d['boot'+suffix]=np.concatenate([d['boot'+suffix],data])
 for suffix,channel,mat in [('stem','stem','Palm 70 Cortex'),('crown','leaf','6570 canopy'),('sheath margins','rib','Palm 70 Leaf rib'),('absorbing zone','root','Palm 70 Cortex'),('stem','fiber','Palm 70 Filament'),('stem','boot','Palm 70 Sheath'),('stem','tow','Palm 70 Filament'),('stem','fringe','Palm 70 Filament')]:
  if channel+'P' not in d:continue
  name='6570 / '+label+' '+suffix
  m=next(v for v in g['meshes'] if v['name']==name)
  p=d[channel+'P'];faces=d[channel+'F'];uv=d[channel+'U'];col=d[channel+'C']
  if channel=='leaf':col=np.clip(col/[.17,.32,.067],0,1)
  if channel=='stem':
   # Local capillary wetting above the deformed soil contact. Moisture
   # falloff length is assumed, not measured at 6570.
   contact=field(q['lift'],p[:,0],p[:,1])
   col*=1-np.exp(-np.maximum(0,p[:,2]-contact)[:,None]/.042)*[.58,.68,.73]
  if channel=='root':
   # Only surfaces near grade affect street views. All roots remain in the solver.
   # Determine orientation on the full local surface. World-space moments
   # after the grade cut would depend on the block's map coordinates.
   a,b1,c=p[faces].transpose(1,0,2)
   if np.einsum('ij,ij->',a,np.cross(b1-a,c-a),dtype='d')<0:faces=faces[:,::-1]
   del a,b1,c
   faces=faces[np.max(p[faces,2],axis=1)>-.033]
   sel,ix=np.unique(faces.ravel(),return_inverse=True)
   p=p[sel];uv=uv[sel];col=col[sel];faces=ix.reshape(-1,3)
  if faces.shape[1]==4:faces=np.concatenate([faces[:,[0,1,2]],faces[:,[0,2,3]]])
  px,py,h=p.T
  horizontal=origin+(x+px+lean*np.clip(h/q['history'][-1,0],0,1))[:,None]*XH+(y+py)[:,None]*YH
  world=np.c_[horizontal[:,0],h+rise(x,y)-.31,-horizontal[:,1]]
  if np.linalg.det([XH,YH])<0:faces=faces[:,::-1]
  N=np.zeros_like(world);i,j,k=faces.T;fn=np.cross(world[j]-world[i],world[k]-world[i])
  for a in (i,j,k):np.add.at(N,a,fn)
  N=unit(N);N[np.linalg.norm(N,axis=1)<.99]=[0,1,0]
  # glTF vertex color is a bounded reflectance multiplier.
  attrs=dict(POSITION=write(world),NORMAL=write(N),COLOR_0=write(np.clip(col,0,1)),TEXCOORD_0=write(uv*[1,-1]))
  if channel not in ('fiber','boot','tow','fringe'):m['primitives']=[]
  m['primitives'].append(dict(attributes=attrs,indices=write(faces.ravel()),material=ids[mat]))
 return q
with open(dest/'block.bin','ab') as f:
 models=[load(i,*t)for i,t in enumerate(stations,70)]
 freq=np.bincount([n['mesh']for n in g['nodes']])
 for node in g['nodes']:
  sod=node['name'].startswith('6570 / Courtyard sod')
  tiller=node['name'].startswith('6570 | Sod tillers')
  if not (sod or tiller) or freq[node['mesh']]!=1:continue
  M=np.reshape(node['matrix'],(4,4)).T
  for prim in g['meshes'][node['mesh']]['primitives']:
   attrs=prim['attributes']
   p=read(attrs['POSITION']);world=p@M[:3,:3].T+M[:3,3]
   x,y=xy(world);dz=np.zeros_like(x)
   if tiller:
    # Recover connected blade feet in patches cleared for the previous
    # trunk radii. Replant intact blades only outside the new envelope.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a=g['accessors'][prim['indices']]
    tri=np.frombuffer(b,'<u4',a['count'],g['bufferViews'][a['bufferView']]['byteOffset']).reshape(-1,3)
    edges=coo_matrix((np.ones(tri.size),(tri.ravel(),np.roll(tri,1,axis=1).ravel())),shape=(len(p),len(p)))
    count,clusters=connected_components(edges,directed=False)
    feet=np.full(count,np.inf);np.minimum.at(feet,clusters,world[:,1])
    sel=np.zeros(count,dtype=int);np.maximum.at(sel,clusters,np.where(world[:,1]==feet[clusters],np.arange(len(x)),0))
    ix=sel[clusters];x=x[ix];y=y[ix]
    bottom=world[ix,1];above=world[:,1]-bottom
    dz=rise(x,y)-.31-.007-bottom
   for (_,a,c,_),model in zip(stations,models):
    effect=field(model['lift'],x-a,y-c)
    if sod:
     dz+=effect
    else:
     biomass=field(model['grass']-model['grassRef'],x-a,y-c)
     dz+=effect+above*biomass
     gap=np.hypot(x-a,y-c)-model['r']*1.038
     dz-=np.where(gap<0,.175,0.)
   if sod:
    original=rise(x,y)-.31
    mask=(abs(world[:,1]-original)<.04)
    world[mask,1]=original[mask]+dz[mask]
   else:world[:,1]+=dz
   attrs['POSITION']=write((world-M[:3,3])@np.linalg.inv(M[:3,:3]).T)
 if '--palms-only' not in sys.argv:
  from frontage import publish
  publish(g,write,dest)
 g['buffers'][0]['byteLength']=f.tell()
(dest/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
marker.unlink()
desktop=not set(sys.argv[1:]).intersection({'--smooth','--old-fronds','--palms-only','--study','--proof'})
if desktop:
 # Release the Windows mapping before replacing the original pack.
 b._mmap.close()
 install()
asset_lease.close()
studio=root/'build-fast/cybrvybe_studio.exe'
if '--proof' not in sys.argv and studio.exists() and sp.run([studio,'--isla-status'],cwd=lab).returncode==0:
 print('Published', 'to the desktop scene' if desktop else 'to the study', 'with Studio open.')
 sys.exit()
if desktop:sys.exit()
cmd=['scale 1']
for name,args in [(s.split('"')[1].split()[-1],s.split('"')[-1].split())for s in (dest/'cameras.txt').read_text().splitlines()if '6570 Palm' in s]:
 cmd+=['cam '+','.join(args[:3])+' '+','.join(args[3:6])+' '+args[6],f'shot static 28 {name}-site.png']
if '--palms-only' not in sys.argv:
 for name,eye,aim,lens in [('walk',(12,-11.38,.35),(7.52,-7.73,.14),32),('plaster',(9.4,-8.43,.035),(9.08,-7.41,-.014),57),('gutter',(11,-11.51,-.028),(8.78,-10.05,-.311),46),('join',(9,-9.31,1.73),(7.8,-8.25,-.315),31),('street',(9.9,-10.59,.245),(6.23,-7.98,-.144),27),('broom',(6.3,-9.54,.036),(5.91,-8.63,-.31),38)]:
  def vec(p):
   xy=origin+p[0]*XH+p[1]*YH
   return f'{xy[0]},{p[2]},{-xy[1]}'
  cmd.extend([f'cam {vec(eye)} {vec(aim)} {lens}',f'shot static 40 {name}-site.png'])
cmd+=['quit']
with open(lab/'site.log','w') as log:
 sp.run([root/'build-fast/cybrvybe_engine.exe','--scene','isla-vista','--daemon','--realtime','--width','1280','--height','720','--scale','1','--dlss','rr'],cwd=lab,input='\n'.join(cmd)+'\n',text=True,stdout=log,stderr=sp.STDOUT,check=True)
assert (lab/'site.log').read_text(errors='replace').count('OK shot')==(len(cmd)-2)//2
print('Captured', (len(cmd)-2)//2, 'camera views in the separate site copy.')
