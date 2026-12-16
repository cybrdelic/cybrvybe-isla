"""Tooling in metres, +Z forward. Sweep die sections along the measured panels.
Every aperture is sampled back onto its own vehicle, including lens curvature.
"""
from pathlib import Path
import argparse
import json,struct,sys
import numpy as np

class Asset:
 def __init__(self,p):
  with p.open('rb') as f:
   f.seek(12);n,t=struct.unpack('<II',f.read(8));self.d=json.loads(f.read(n));f.seek(8,1); self.b=bytearray(f.read())
 def add(self,a,index=False):
  data=np.ascontiguousarray(a,dtype='<u4' if index else '<f4')
  self.b.extend(bytes(-len(self.b)%4))
  d=self.d
  d['bufferViews'].append(dict(buffer=0,byteOffset=len(self.b),byteLength=data.nbytes,target=34963 if index else 34962))
  self.b.extend(data.tobytes())
  a=data.reshape(-1,1 if index else 3)
  d['accessors'].append(dict(bufferView=len(d['bufferViews'])-1,componentType=5125 if index else 5126,count=len(a),type='SCALAR' if index else 'VEC3',min=a.min(0).tolist(),max=a.max(0).tolist()))
  return len(d['accessors'])-1
 def save(self,p):
  d=self.d
  d['buffers'][0]['byteLength']=len(self.b)
  j=json.dumps(d,separators=(',',':')).encode()
  j+=b' '*(-len(j)%4)
  p.parent.mkdir(exist_ok=True)
  p.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(j)+len(self.b)+28,len(j),b'JSON')+j+struct.pack('<I4s',len(self.b),b'BIN\0')+self.b)
 def parts(self):
  for node in self.d['nodes']:
   if 'mesh' not in node:continue
   for pr in self.d['meshes'][node['mesh']]['primitives']:
    yield self.d['materials'][pr['material']]['name'],pr,node
 def copy(self,src,i):
  acc=src.d['accessors'][i].copy()
  view=src.d['bufferViews'][acc['bufferView']].copy()
  j=view.get('byteOffset',0)
  view['byteOffset']=len(self.b)
  self.b.extend(src.b[j:j+view['byteLength']]);self.b.extend(bytes(-len(self.b)%4))
  acc['bufferView']=len(self.d['bufferViews']);self.d['bufferViews'].append(view)
  self.d['accessors'].append(acc)
  return len(self.d['accessors'])-1

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/scene/isla_vista'))
from vehicle_finish import read,unit,o3d,bake
from scipy.interpolate import PchipInterpolator
from collections import defaultdict
def array(a,i):
 ac=a.d['accessors'][i];v=a.d['bufferViews'][ac['bufferView']]
 return np.frombuffer(a.b,{5123:'<u2',5125:'<u4',5126:'<f4'}[ac['componentType']],ac['count']*(1 if ac['type']=='SCALAR' else 3),v.get('byteOffset',0)+ac.get('byteOffset',0)).reshape(-1,3).copy()
def recover(a,src):
 # Restore complete disconnected pieces in the rear closure. Do not
 # cut triangles across the boundary of the region.
 from scipy.sparse import coo_matrix
 from scipy.sparse.csgraph import connected_components
 def split(a,q,keep):
  p,n=[array(a,q['attributes'][k]) for k in ('POSITION','NORMAL')]
  f=array(a,q['indices'])
  _,ids=np.unique(p.round(5),axis=0,return_inverse=True)
  u=ids.ravel()[f]
  k,c=connected_components(coo_matrix((np.ones(u.size),(u.ravel(),u[:,[1,2,0]].ravel())),shape=(u.max()+1,)*2),directed=False)
  labels=c[u[:,0]]
  lo=np.full(k,10.);hi=np.full(k,-10.)
  np.minimum.at(lo,labels,p[f,2].min(1));np.maximum.at(hi,labels,p[f,2].max(1))
  sel=((hi< -1.86)&(lo< -2.012)) | ((lo>2.13)&(hi>2.215))
  i,j=np.unique(f[sel[labels]==keep],return_inverse=True)
  return p[i],n[i],j.reshape(-1,3)
 alt={m:q for m,q,n in src.parts()}
 for m,q,n in a.parts():
  if not m.startswith('Chassis_Body__XA30 ') or m.split()[-1] not in ('plate','ink','satin','brushed','polished','seal','tungsten','enamel','ruby'):continue
  x,y,z=split(a,q,False);u,v,f=split(src,alt[m],True)
  if not len(f) or len(f)>30000:continue
  q['indices']=a.add(np.vstack([z,f+len(x)]),True)
  q['attributes']=dict(POSITION=a.add(np.vstack([x,u])),NORMAL=a.add(np.vstack([y,v])))
def emit(name,side,xyz,maxstep=.045,uv=None):
 r,c,_=xyz.shape
 i=np.arange(r*c).reshape(r,c)[:-1,:-1].ravel()
 f=np.vstack([np.stack([i,i+1,i+c],1),np.stack([i+1,i+c+1,i+c],1)])
 p=xyz.reshape(-1,3);t=p[f]
 ok=(np.linalg.norm(t-t[:,[1,2,0]],axis=-1).max(1)<maxstep)&(t[:,:,2]*side>minimum).all(1)
 norm=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);ok&=abs(norm[:,2])>1e-9
 f[norm[:,2]*side<0]=f[norm[:,2]*side<0,::-1]
 if ok.any():items[name].append((p,f[ok],uv))
def surface(x,y,s,depth):
 a=np.broadcast_arrays(x,y)
 ray=np.stack([*a,x*0+y*0+3*s,x*0+y*0,x*0+y*0,x*0+y*0-s],-1).astype('f')
 z=3-sc.cast_rays(ray,nthreads=2)['t_hit'].numpy()
 return np.stack([*a,s*(z+depth)],-1)
def sweep(g,s,xy,width,height=.002):
 xy=np.array(xy);d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
 p=PchipInterpolator(d,xy)(np.linspace(0,d[-1],max(7,int(d[-1]/.009))))
 n=unit(np.gradient(p,axis=0)[:,::-1]*[1,-1])
 shape=np.array([[-1,-.75],[-.92,.18],[-.59,.9],[0,1],[.57,.83],[.88,.21],[1,-.75]])
 q=p[:,None,:]+n[:,None,:]*shape[None,:,0,None]*width*.5
 emit(g,s,surface(q[:,:,0],q[:,:,1],s,shape[:,1]*height))
def aperture(ch,s,x,y,rx,ry,slope=0,power=.5):
 # Variable-width fluted optical die, with stepped perimeter and rib highlights.
 u=np.linspace(-.995,.995,39 if rx>.08 else 23)[:,None];v=np.linspace(-1,1,13)[None,:]
 h=ry*(1-u**2)**power
 X=x+rx*u;Y=y+slope*u+h*v
 z=.0016+.0012*(1-u*u)*(1-v*v)+.00045*np.cos(10*np.pi*u)
 if car=='willys' and ch in (6,7): z+=.002
 uv=np.stack(np.broadcast_arrays(.5+.5*u,.5+.5*v),2).reshape(-1,2)
 from vehicle_lens_profile import relief
 cover=surface(X,Y,s,z)
 cover[:,:,2]+=s*relief(car,ch,uv,cover.reshape(-1,3)).reshape(z.shape)
 emit('Filament'+str(ch),s,cover,uv=uv)
def pair(x,y,rx,ry,slope=0,power=.5):
 aperture(1,-1,x,y,rx,ry,slope,power);aperture(2,-1,x,y,rx,ry,slope,power)
def design(car):
 global minimum
 minimum={'rav4':1.59,'supra':1.86,'willys':1.29,'nova':1.85}[car]
 F='Chassis_Front__reveal';R='Chassis_Rear__reveal'
 for a in (-1,1):
  front=4 if a==1 else 5;back=front+2
  def line(g,s,pts,w,h=.002):sweep(g,s,[(a*x,y) for x,y in pts],w,h)
  if car=='rav4':
   # Tail door inner fold and compliant reverse-flange seal. Wrap around
   # the lower corner before joining the horizontal threshold.
   # The side flange and lamp pocket turn inboard independently of
   # the optical cover. Section depths measured at the factory skin.
   yy=np.linspace(.492,1.285,113)[:,None]
   zz=PchipInterpolator([.492,.55,.76,.94,1,1.1,1.16,1.2,1.24,1.285],
        [2.005,2.011,2.034,2.044,2.045,2.014,1.986,1.953,1.864,1.767])(yy)
   xx=np.array([.544,.565,.586,.611,.622,.629,.636,.64,.643,.651,.658,.667,.676,.695,.714])
   depth=zz+np.array([-.087,-.081,-.074,-.042,-.006,.003,.007,.004,-.011,-.011,.009,.008,-.001,-.034,-.062])
   emit('Chassis_Rear__mica',-1,np.stack(np.broadcast_arrays(xx*a,yy,-depth),2),.060)
   # Recessed shadow line, with a folded weatherstrip across the sill.
   emit(R,-1,np.stack(np.broadcast_arrays(np.array([.641,.643,.65,.654])*a,yy,
       -zz+np.array([-.001,-.004,-.004,.003])),2))
   skirt=np.linspace(0,.655,69)[:,None]
   sy=np.array([.472,.49,.501,.507,.512,.519,.529,.536,.542,.551,.565,.581])
   sz=np.array([2.096,2.103,2.102,2.098,2.094,2.09,2.085,2.075,2.063,2.054,2.038,2.012])-.055*skirt**2
   emit('Chassis_Rear__mica',-1,np.stack(np.broadcast_arrays(a*skirt,sy,-sz),2))
   line(R,-1,[(.65,.503),(.755,.508),(.837,.526),(.865,.544)],.005)
   line(F,1,[(.495,.723),(.568,.726),(.735,.754),(.792,.773),(.812,.792)],.006)
   line(F,1,[(0,.87),(.355,.869),(.439,.867),(.5,.878),(.603,.908),(.758,.94)],.005)
   aperture(0,1,a*.575,.814,.048,.038,a*.006)
   aperture(0,1,a*.686,.832,.043,.036,a*.006)
   aperture(front,1,a*.762,.864,.027,.015,a*.006,.32)
   pair(a*.733,1.047,.077,.037,a*.019,.28)
   aperture(back,-1,a*.737,1.131,.071,.018,a*.009,.32)
   aperture(3,-1,a*.699,.943,.036,.019,a*.014)
  elif car=='supra':
   line(R,-1,[(0,.651),(.156,.65),(.221,.657),(.528,.659),(.731,.665),(.767,.693),(.795,.723)],.005)
   line(R,-1,[(0,.899),(.23,.896),(.51,.889),(.634,.877),(.692,.849),(.715,.81)],.006)
   line(F,1,[(0,.566),(.309,.568),(.448,.568),(.662,.584),(.724,.604),(.77,.636)],.005)
   # The headlight already has a molded surround. A projected arc here
   # would cut across the painted nose beyond both lamp tips.
   for x in (.392,.521):pair(a*x,.738,.045,.043)
   aperture(3,-1,a*.266,.737,.036,.037)
   aperture(back,-1,a*.65,.739,.041,.04)
   aperture(0,1,a*.625,.638,.041,.039)
   aperture(0,1,a*.461,.625,.038,.031)
   aperture(front,1,a*.607,.465,.057,.016,a*.005,.28)
  elif car=='willys':
   # Folded lower channel on the bumper, rolled hood hem and rear tub.
   line('Chassis_Body__rolled',1,[(0,.427),(.27,.427),(.555,.427),(.635,.43)],.014,.005)
   line('Chassis_Body__rolled',1,[(0,.506),(.38,.506),(.584,.506),(.636,.503)],.012,.004)
   line(F,1,[(0,1.107),(.30,1.107),(.423,1.104),(.486,1.074),(.506,1.021)],.009)
   if a>0:line('Chassis_Body__rolled',-1,[(.12,.527),(.41,.527),(.652,.527),(.703,.531)],.018,.005)
   if a>0:line('Chassis_Body__rolled',-1,[(.356,1.037),(.493,1.037),(.645,1.037),(.705,1.029)],.012,.004)
   aperture(0,1,a*.398,.977,.057,.057)
   # Back panel's stiffening swages sit below the rear grab rail.
   if a>0:
    for y in (.766,.92):
     line('Chassis_Body__rolled',-1,[(.175,y),(.214,y+.002),(.399,y+.002),(.46,y)],.018,.006)
   aperture(front,1,a*.35,.847,.021,.006,0,.15)
   pair(a*.604,.682,.028,.029)
   aperture(back,-1,a*.604,.68,.027,.008)
  else:
   # Radiused reveal above the diffuser and return at the mesh cassette.
   line(R,-1,[(0,.67),(.26,.667),(.493,.665),(.81,.661),(.899,.651),(.922,.624),(.923,.534),(.91,.469),(.74,.458),(.439,.458),(.31,.462)],.011,.004)
   line(F,1,[(0,.352),(.335,.351),(.52,.338),(.716,.348),(.826,.371),(.882,.405)],.007,.003)
   line(F,1,[(.507,.419),(.5,.521),(.506,.579),(.736,.589),(.813,.571),(.81,.497),(.803,.446)],.006)
   for y in (.514,.562,.61):
    pair(a*.69,y,.132,.0065,a*.004,.14)
   aperture(back,-1,a*.854,.569,.037,.011,a*.004,.22)
   aperture(3,-1,a*.494,.517,.033,.006)
   for x in (.584,.727):aperture(0,1,a*x,.533,.049,.025,a*.002,.25)
   aperture(front,1,a*.694,.304,.085,.007,a*.002,.18)
 if car=='supra':aperture(2,-1,0,.874,.126,.006,0,.22)
 if car=='rav4':
  aperture(2,-1,0,1.613,.126,.007,0,.16)
  # Rolled retaining lip around spare-wheel hard shell.
  t=np.linspace(0,2*np.pi,201)
  sweep('Chassis_Rear__rolled',-1,np.stack([-.145+.357*np.cos(t),.944+.356*np.sin(t)],1),.012,.004)
def commit(a):
 d=a.d
 for name,pieces in items.items():
  points=[];faces=[];idx=0
  coords=[]
  for p,f,uv in pieces:
   ids,j=np.unique(f,return_inverse=True)
   if uv is not None:coords.append(uv[ids])
   points.append(p[ids]);faces.append(j.reshape(-1,3)+idx);idx+=len(ids)
  p=np.vstack(points);f=np.vstack(faces)
  t=p[f];n=np.zeros_like(p)
  vec=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
  for k in range(3):np.add.at(n,f[:,k],vec)
  if name.endswith(('__burnished','__soot')):
   k=len(n)//57
   n[:k]+=n[-k:]
   n[-k:]=n[:k]
  n=unit(n)
  assert np.isfinite(p).all() and np.linalg.norm(n,axis=1).min()>.99
  lamp=name.startswith('Filament')
  # Fallback pigment for rays and viewers without the aperture shader.
  if lamp:
   ch=int(name[8])
   color=([.48 if ch==2 else .19,.0016,.0007] if ch in (1,2) else
          [.62,.092,.001] if ch>=4 else [.61,.57,.49])
  else:color= ([.079,.088,.081] if 'rolled' in name else [.013,.012,.011])
  mat=dict(name=name,pbrMetallicRoughness=dict(baseColorFactor=color+[1],metallicFactor=.28 if not lamp else 0,roughnessFactor=.37 if not lamp else .18))
  pr=dict(attributes=dict(POSITION=a.add(p),NORMAL=a.add(n)),indices=a.add(f,True),material=len(d['materials']))
  if coords:
   data=np.ascontiguousarray(np.vstack(coords),dtype='<f4')
   assert len(data)==len(p)
   d['bufferViews'].append(dict(buffer=0,byteOffset=len(a.b),byteLength=data.nbytes,target=34962))
   a.b.extend(data.tobytes())
   pr['attributes']['TEXCOORD_0']=len(d['accessors'])
   d['accessors'].append(dict(bufferView=len(d['bufferViews'])-1,componentType=5126,count=len(p),type='VEC2'))
  if name.endswith('__burnished'):
   mat['pbrMetallicRoughness'].update(baseColorFactor=[.54,.51,.464,1],metallicFactor=.96,roughnessFactor=.215)
  if name.endswith('__soot'):
   mat['pbrMetallicRoughness'].update(baseColorFactor=[.009,.008,.008,1],metallicFactor=.14,roughnessFactor=.76)
  if name.endswith('__mica'):
   import copy
   mat=copy.deepcopy(next(m for m in d['materials'] if m['name']=='Chassis_Rear__XA30 mica'))
   mat['name']=name
  d['materials'].append(mat)
  d['scenes'][d.get('scene',0)]['nodes'].append(len(d['nodes']))
  d['nodes'].append(dict(name=name,mesh=len(d['meshes'])))
  d['meshes'].append(dict(name=name,primitives=[pr]))
  print(name,len(f),np.round(p.min(0),3),np.round(p.max(0),3))
def formed_finisher(a):
 # Recut the eleven-point collapsed Supra outlet around the original
 # centerline. The ferrule seats on the existing iron sleeve at z=-2.16.
 for m,q,node in a.parts():
  if m!='Chassis_Body__bright':continue
  p=array(a,q['attributes']['POSITION']);n=array(a,q['attributes']['NORMAL'])
  f=array(a,q['indices'])
  inside=(p[:,1]<.28)&(p[:,2]<-2.10)&(abs(p[:,0]-.552)<.055)
  assert inside.sum()>=10
  q['indices']=a.add(f[~inside[f].all(1)],True)
  break
 for name,profile in [
   ('Chassis_Body__burnished',[(2.137,.029),(2.159,.031),(2.17,.04),(2.184,.046),
      (2.203,.047),(2.238,.048),(2.256,.05),(2.26,.051),(2.264,.05),(2.266,.048),
      (2.265,.045),(2.262,.043),(2.255,.042)]),
   ('Chassis_Body__soot',[(2.255,.042),(2.225,.041),(2.194,.039),(2.177,.033),
      (2.165,.026),(2.149,.024)])]:
  r=np.array(profile)
  angle=np.linspace(0,2*np.pi,57)[:,None]
  x=.552+r[:,1]*np.cos(angle)
  y=.210+r[:,1]*np.sin(angle)-.036*(r[:,0]-2.14)
  z=-r[:,0]-.009*np.sin(angle)*np.clip((r[:,0]-2.21)/.044,0,1)
  p=np.stack([x,y,z],2).reshape(-1,3)
  k=len(profile)
  i=np.arange(len(p)).reshape(-1,k)[:-1,:-1].ravel()
  f=np.vstack([np.stack([i,i+1,i+k],1),np.stack([i+1,i+k+1,i+k],1)])
  items[name].append((p,f,None))
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('work',type=Path,help='Tooling directory containing uncolored shell/ and surface masters in cad/')
 parser.add_argument('destination',type=Path,help='Write new private bakes here before installation')
 parser.add_argument('--only',choices=['rav4','supra','willys','nova'])
 args=parser.parse_args()
 w=args.work
 args.destination.mkdir(parents=True,exist_ok=True)
 for p in sorted((w/'shell').glob('*.glb')):
  if args.only and not p.name.startswith(args.only):continue
  car={'nova80_rt':'nova','rav4_47_rt':'rav4','willys_mb_rt':'willys','supra27_rt':'supra'}[p.stem]
  print(car,flush=True)
  a=Asset(p)
  if car=='rav4':recover(a,Asset(w/'cad'/p.name))
  sc=o3d.t.geometry.RaycastingScene(nthreads=4)
  for g,m,q,x,n,f in read(p)[2]:
   if not g.startswith('Wheel'):sc.add_triangles(np.ascontiguousarray(x),f)
  items=defaultdict(list)
  design(car)
  if car=="supra":formed_finisher(a)
  assert all('Filament'+str(i) in items for i in [0,1,2,4,5,6,7])
  commit(a)
  if car=='supra':
   from vehicle_lens_profile import reflector_finish
   reflector_finish(a.d,a.b)
  target=args.destination/p.name
  if target.exists():raise FileExistsError(target)
  raw=target.with_suffix('.source.tmp')
  a.save(raw)
  bake(raw,target)
  raw.unlink()
