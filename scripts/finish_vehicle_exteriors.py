"""Offline finishing pass for the checked pre-fairing GLBs. No live writes.
Run from cybrvybe-isla. Source and output arguments are directories.
"""
import argparse
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from rebuild_vehicle_coachwork import Asset,array
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def labels(p,f):
 _,i=np.unique(p.round(6),axis=0,return_inverse=True);i=i.ravel()
 u=i[f];k,c=connected_components(coo_matrix((np.ones(u.size),(u.ravel(),u[:,[1,2,0]].ravel())),shape=(len(p),)*2),directed=False)
 return c[i]
import copy

def unit(v):
 return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-14)
def smooth(v):
 v=np.clip(v,0,1);return v*v*(3-2*v)
def pack(a,p):
 b=copy.deepcopy(a)
 b.b=bytearray()
 b.d['bufferViews']=[];b.d['accessors']=[]
 for m,q,n in b.parts():
  q['indices']=b.copy(a,q['indices'])
  q['attributes']={k:b.copy(a,v) for k,v in q['attributes'].items()}
 for img in b.d.get('images',[]):
  if 'bufferView' in img:
   view=a.d['bufferViews'][img['bufferView']].copy()
   i=view.get('byteOffset',0)
   view['byteOffset']=len(b.b)
   b.b.extend(a.b[i:i+view['byteLength']]);b.b.extend(bytes(-len(b.b)%4))
   img['bufferView']=len(b.d['bufferViews']);b.d['bufferViews'].append(view)
 assert not b.d.get('animations') and not b.d.get('skins')
 b.save(p)


def remove_redundant_surround(a):
 # Legacy projection above the lenses is distinct from the bumper reveal.
 for m,q,n in a.parts():
  if m!='Chassis_Front__reveal':continue
  p=array(a,q['attributes']['POSITION'])
  faces=array(a,q['indices'])
  upper=p[faces,1].min(1)>.65
  if upper.any():
   assert np.all(np.abs(p[faces[upper],0])>.27) and (~upper).any()
   q['indices']=a.add(faces[~upper],True)

def wing(a):
 src=Asset(Path('../output/supra/27/supra.glb'))
 q=next(q for m,q,g in src.parts() if g['name']=='One piece rear aerofoil')
 p,n=[array(src,q['attributes'][k])[:,[2,1,0]]*[1,1,-1] for k in ('POSITION','NORMAL')]
 p+=[0,.31965,-.23]
 f=array(src,q['indices'])
 # Locate both foot contact patches independently against actual runtime paint.
 for side in (-1,1):
  verts=[]
  for m,pr,g in a.parts():
   if m not in ['Chassis_Body__paint','Chassis_Rear__paint']:continue
   t=array(a,pr['attributes']['POSITION'])[array(a,pr['indices'])]
   verts.extend(t[(t[:,:,0].max(1)*side>.53)&(t[:,:,1].max(1)>.8)&(t[:,:,2].min(1)<-1.61)])
  tri=np.array(verts)
  samples=p[(p[:,0]*side>0)&(p[:,1]<.906)]
  X,Y,Z=tri.transpose(2,1,0)
  gaps=[]
  for x,y,z in samples:
   u=X-x;v=Z-z
   h=u*np.roll(v,-1,axis=0)-v*np.roll(u,-1,axis=0)
   ok=((h.min(0)>=0)|(h.max(0)<=0))&(abs(h.sum(0))>1e-10)
   if ok.any():
    b=np.roll(h[:,ok],-1,axis=0)
    gaps.append(y-((Y[:,ok]*b).sum(0)/b.sum(0)).max())
  print('foot',side,len(samples),len(gaps),np.round(np.percentile(gaps,[0,25,50,100])*1000,2))
  assert min(gaps)<0
 pr,g=next((q,g) for m,q,g in a.parts() if m=='Chassis_Rear__paint')
 a.d['meshes'][g['mesh']]['primitives'].append(dict(material=pr['material'],attributes=dict(POSITION=a.add(p),NORMAL=a.add(unit(n))),indices=a.add(f,True)))
def fair(a):
 for m,q,g in a.parts():
  if m!='Chassis_Body__XA30 mica':continue
  p,n=[array(a,q['attributes'][k]).astype(float) for k in ('POSITION','NORMAL')]
  f=array(a,q['indices']);l=labels(p,f)
  x,y,z=p.T
  edge=np.isin(l,[13,49])&(y<.795)&(z<-1.69)
  assert edge.any() and np.max(abs(x[edge]))>.84
  # Return the lower flange inside the bumper, away from the lamp opening.
  r=smooth((.785-y)/.058)*smooth((-z-1.69)/.18)*smooth((abs(x)-.688)/.109)*edge
  delta=np.stack([-np.sign(x)*.021*r,0*r,.012*r],1)
  # Transform existing normals by the change in local tangent frame.
  def face(p):
   t=p[f];h=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
   acc=np.zeros_like(p)
   for i in range(3):np.add.at(acc,f[:,i],h)
   return unit(acc)
  b=face(p);p+=delta;c=face(p);v=np.cross(b,c)
  rot=n+np.cross(v,n)+np.cross(v,np.cross(v,n))/np.maximum(1+(b*c).sum(1,keepdims=True),.1)
  n[edge]=unit(rot[edge])
  q['attributes']['POSITION']=a.add(p);q['attributes']['NORMAL']=a.add(n)
# Read only the relevant buffers from the high resolution CAD master.
class Master(Asset):
 def __init__(self,file):
  import mmap,struct,json
  self.file=file.open('rb')
  self.raw=mmap.mmap(self.file.fileno(),0,access=mmap.ACCESS_READ)
  size=struct.unpack_from('<I',self.raw,12)[0]
  self.d=json.loads(self.raw[20:20+size]);self.b=memoryview(self.raw)[28+size:]
def wheels(a,path,cad):
 src=Master(cad/path.name)
 lookup={m:(q,n) for m,q,n in src.parts()}
 targets={'supr':{'satin','bright'},'rav4':{'XA30 rubber','XA30 cast silver','XA30 polished'},'will':{'dark','edge'}}[path.name[:4]]
 updated=0
 for m,pr,node in a.parts():
  if not m.startswith('Wheel_') or m.split('__')[-1] not in targets:continue
  q,n=lookup[m]
  assert n.get('matrix')==node.get('matrix') and n.get('translation')==node.get('translation')
  old=array(a,pr['attributes']['POSITION']);p=array(src,q['attributes']['POSITION'])
  assert np.max(abs(np.ptp(old,0)-np.ptp(p,0)))<.025
  attrs={k:a.copy(src,v) for k,v in q['attributes'].items()}
  if 'COLOR_0' in pr['attributes']:
   # Transfer visibility without bleeding from the back of thin spokes.
   def features(file,prim,v):
    return np.c_[v,array(file,prim['attributes']['NORMAL'])*.008]
   dist,i=cKDTree(features(a,pr,old)).query(features(src,q,p))
   ac=a.d['accessors'][pr['attributes']['COLOR_0']]
   view=a.d['bufferViews'][ac['bufferView']]
   rgba=np.frombuffer(a.b,np.uint8,4*len(old),view.get('byteOffset',0)).reshape(-1,4)[i].copy()
   rgba[dist>.025]=255
   raw=rgba.tobytes();a.d['bufferViews'].append(dict(view,byteOffset=len(a.b),byteLength=len(raw)))
   a.b.extend(raw);a.d['accessors'].append(dict(ac,count=len(p),bufferView=len(a.d['bufferViews'])-1))
   attrs['COLOR_0']=len(a.d['accessors'])-1
  pr['attributes']=attrs;pr['indices']=a.copy(src,q['indices'])
  updated+=1
 assert updated=={'supr':6,'will':8,'rav4':12}[path.name[:4]]
 print(path.name,updated)

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('source',type=Path)
 parser.add_argument('target',type=Path)
 parser.add_argument('--cad',default=Path('out/cars-full/cad'),type=Path)
 args=parser.parse_args()
 if args.source.resolve()==args.target.resolve() or args.target.resolve()==Path('assets/isla_vista/vehicles').resolve():
  parser.error("Choose a separate staging directory")
 files=sorted(args.source.glob('*_rt.glb'))
 if len(files)!=4:parser.error('Expected four checkpoint vehicles')
 for path in files:
  a=Asset(path)
  if path.name.startswith('supra'):
   if any(m=='Chassis_Rear__paint' and array(a,q['attributes']['POSITION'])[:,1].max()>1.17 for m,q,n in a.parts()):
    parser.error('Wing already installed')
   remove_redundant_surround(a)
   wing(a)
  if path.name.startswith('rav4'):fair(a)
  if not path.name.startswith('nova'):wheels(a,path,args.cad)
  pack(a,args.target/path.name)
