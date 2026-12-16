"""Rebuild the XA30 quarter, bumper transition, glazing and rear optics.
Use the pre-refit asset, never an already refitted GLB. Run from cybrvybe-isla.
Source positions are converted from the 47 master into driving metres, +Z forward.
"""
import sys
from pathlib import Path
sys.path[:0]=['scripts','src/scene/isla_vista']
from rebuild_vehicle_coachwork import Asset,array,np
from build_vehicles_rt import classify_rav4,skip_rav4
from collections import defaultdict
import argparse
from vehicle_finish import read,unit,bake,o3d as o
import copy
if __name__ != '__main__':
    raise ImportError('Run the RAV4 exporter as a script')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('base',type=Path,help='Pre-refit RAV4 GLB from out/rav-fit/before')
parser.add_argument('destination',type=Path,help='New GLB path outside live assets')
args=parser.parse_args()
target=args.destination
if target.exists():raise FileExistsError(target)
target.parent.mkdir(exist_ok=True,parents=True)
a=Asset(Path('../output/rav4-engine/checkpoints/47/RAV4-47.glb'))
parts=defaultdict(list)
for m,q,node in a.parts():
 n=node['name']
 if skip_rav4(n,1):continue
 g=classify_rav4(n,m,None,None,None,None)
 parts[g+'__'+m].append((n,q,node))


from scipy.spatial import cKDTree
from scipy.interpolate import PchipInterpolator as Curve
from vehicle_finish import bake
base=args.base
car=Asset(base)
for _,prim,_ in car.parts():prim['attributes'].pop('COLOR_0',None)
R=np.array([-1,1,-1])
shift=np.array([0,.2115,1.489])
def arrays(q,doc):
 return [array(doc,q['attributes'][k]).astype(float) for k in ('POSITION','NORMAL')]+[array(doc,q['indices']).astype(int)]
def replace(q,p,n,f):
 assert np.isfinite(p).all() and np.isfinite(n).all()
 assert len(p)==len(n) and f.max()<len(p)
 q['attributes']=dict(POSITION=car.add(p),NORMAL=car.add(n))
 q['indices']=car.add(f,True)
def master(group,subset=lambda n:True):
 pp=[];nn=[];ff=[];offset=0
 for key,q,node in parts[group]:
  if not subset(key):continue
  p,n,f=arrays(q,a)
  v=p*R+shift
  if group.startswith('Glass_Side'):v[:,0]-=.0015*np.sign(v[:,0])
  pp.append(v);nn.append(n*R);ff.append(f+offset);offset+=len(p)
 return np.vstack(pp),np.vstack(nn),np.vstack(ff)
def compress(p,n,f,budget):
 if len(f)<budget:return p,n,f
 m=o.geometry.TriangleMesh(o.utility.Vector3dVector(p),o.utility.Vector3iVector(f))
 m=m.simplify_quadric_decimation(budget,boundary_weight=120)
 pts=np.asarray(m.vertices);faces=np.asarray(m.triangles)
 sc=o.t.geometry.RaycastingScene(nthreads=4)
 sc.add_triangles(p.astype('f'),f.astype('uint32'))
 cp=sc.compute_closest_points(pts.astype('f'))
 idx=cp['primitive_ids'].numpy();uv=cp['primitive_uvs'].numpy()
 nn=unit((n[f[idx]]*np.column_stack([1-uv.sum(1),uv])[:,:,None]).sum(1))
 return pts,nn,faces

def union(groups):
 pp=[];nn=[];ff=[];offset=0
 for p,n,f in groups:
  pp.append(p);nn.append(n);ff.append(f+offset);offset+=len(p)
 return np.vstack(pp),np.vstack(nn),np.vstack(ff)
def restore_trim(pr,key):
 # Identify complete glazing trim islands in the old batch by proximity
 # to the matching master. Keep interior and running gear unchanged.
 from scipy.sparse import coo_matrix
 from scipy.sparse.csgraph import connected_components
 wanted=lambda k:any(z in k for z in ['roof_drain','roof_lip_gasket','gate_glass_channel','quarter_rubber','stationary_quarter_divider','rear_door_window_channel','rear_door_belt_weatherstrip','rear_door_weatherstrip','rear_lens','tail47','rear_door_upper','rear_side_glass'])
 if not any(wanted(n) for n,q,v in parts[key]):return
 P,N,F=master(key,wanted)
 p,n,f=arrays(pr,car)
 _,ids=np.unique(p.round(6),axis=0,return_inverse=True)
 u=ids.ravel()[f]
 k,c=connected_components(coo_matrix((np.ones(u.size),(u.ravel(),u[:,[1,2,0]].ravel())),shape=(u.max()+1,)*2),directed=False)
 dist=cKDTree(P).query(p)[0]
 label=c[ids.ravel()]
 near=np.bincount(label,dist<.009,minlength=k)/np.maximum(1,np.bincount(label,minlength=k))
 i,j=np.unique(f[near[label[f[:,0]]]<.62],return_inverse=True)
 print(key,len(f),len(j.ravel())//3,len(F))
 replace(pr,*union([(p[i],n[i],j.reshape(-1,3)),(P,N,F)]))
def update():
 for k,q,node in list(car.parts()):
  if k in ['Chassis_Body__XA30 ink','Chassis_Body__XA30 seal']:
   restore_trim(q,k)
  if k in ('Chassis_Body__XA30 mica','Chassis_Rear__XA30 mica','Chassis_Rear__XA30 ink','Chassis_Rear__XA30 seal','Glass_Rear__glass','Glass_Side__glass','Lights_Tail__lens','Lights_Tail__XA30 ruby','Door_FR__XA30 ink','Door_FL__XA30 ink','Door_FR__XA30 seal','Door_FL__XA30 seal'):
   groups=[]
   for key,pr,nd in parts[k]:
    p,n,f=arrays(pr,a)
    p,n=p*R+shift,n*R
    if k=='Glass_Side__glass':p[:,0]-=.0015*np.sign(p[:,0])

    if k.startswith('Door_'):p-=np.array(node['matrix'][12:15])
    if len(f)>2300:
     frac=.45 if any(t in key for t in ('outer_quarter','door_outside','rear_bumper','tailgate_lower','roof_','spare_shell')) else .21
     if k.endswith(('lens','glass')) or any(t in key for t in ('roof_crown','roof_lip','quarter_shoulder','handle','rear_post')):frac=1
     p,n,f=compress(p,n,f,max(1800,int(len(f)*frac)))
    groups.append((p,n,f))
   replace(q,*union(groups))

from scipy.interpolate import CubicSpline
from collections import defaultdict
from math import comb
# Cross sections in X and rearward depth at the roof, rocker, shoulder and sill.
H=[.42,.51,.60,.70,.755,.785,.85,.91,.96,1,1.045,1.105,1.15,1.19,1.245,1.32,1.40,1.49,1.55,1.59,1.62,1.64]
X=Curve(H,[.925,.925,.919,.904,.886,.88,.87,.866,.868,.867,.859,.842,.826,.812,.792,.763,.73,.69,.661,.64,.616,.596])
D=Curve(H,[2.128,2.126,2.113,2.094,2.077,2.068,2.068,2.069,2.07,2.067,2.061,2.048,2.034,2.012,1.974,1.907,1.839,1.75,1.68,1.633,1.592,1.56])
def ease(t,a,b):
 u=np.clip((t-a)/(b-a),0,1);return u*u*(3-2*u)
def form(t,h,off=0):
 t,h=np.broadcast_arrays(t,h)
 x=X(h);z=D(h)
 # Match the side stamping with a shallow tangent leaving the wheel arch.
 end=.635-.031*ease(h,1.18,1.63)
 z0=1.576-.11*ease(h,1.47,1.64)
 length=z-z0
 dx=x-end
 dx1=np.minimum(.018,.18*dx)
 a=1-t
 px=x-dx1*(4*t*a**3+6*t*t*a*a)-.20*dx*4*t**3*a-dx*t**4
 pz=z0+length*(.31*4*t*a**3+.746*6*t*t*a*a+.98*4*t**3*a+t**4)
 return np.stack([px,h,-pz],2)
def skin(t,h,off):
 p=form(t,h)
 tx=form(t+.0001,h)-form(t-.0001,h)
 ty=form(t,h+.0001)-form(t,h-.0001)
 n=np.cross(tx,ty);n/=np.maximum(1.e-10,np.linalg.norm(n,axis=2,keepdims=True))
 return p+n*np.asarray(off)[...,None]
meshes=defaultdict(list)
def grid(k,t,h,off,uv=False,sign=0,points=None):
 t,h=np.broadcast_arrays(t,h)
 p=skin(t,h,off) if points is None else points;nr,nc=t.shape
 j=np.arange(nr*nc).reshape(nr,nc)[:-1,:-1].ravel()
 f=np.vstack([np.stack([j,j+1,j+nc],1),np.stack([j+1,j+nc+1,j+nc],1)])
 if h[-1,0]<h[0,0]: f=f[:,::-1]
 nn=np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0))
 if h[-1,0]<h[0,0]:nn=-nn
 n=unit(nn.reshape(-1,3))
 coords=np.stack(np.meshgrid(np.linspace(0,1,nc),np.linspace(0,1,nr)),2).reshape(-1,2)
 for side in ([sign] if sign else [-1,1]):
  r=[side,1,1]
  meshes[k].append((p.reshape(-1,3)*r,n*r,f if side==1 else f[:,::-1],coords if uv else None))
def sheet():
 from scipy.ndimage import gaussian_filter
 # Lay the return onto the original pressing along its local radial normal.
 # Collapse the transition at the arch and roof so no new silhouette floats.
 sc=o.t.geometry.RaycastingScene(nthreads=3)
 for k,q,node in car.parts():
  if k not in ('Chassis_Body__XA30 mica','Chassis_Rear__XA30 mica'):continue
  p,n,f=arrays(q,car)
  sc.add_triangles(p.astype('f'),f.astype('uint32'))
 def fit(t,y):
  t,y=np.broadcast_arrays(t,y)
  p=skin(t,y,.002)
  org=np.stack([t*0+.39,y,t*0-1.415],2)
  v=p-org;rad=np.linalg.norm(v,axis=2)
  u=v/rad[:,:,None]
  r=1-sc.cast_rays(np.concatenate([org+u,-u],2).astype('f'))['t_hit'].numpy()
  residual=np.clip(r-rad,-.058,.044)
  sm=gaussian_filter(residual,(1.6,1.6))
  fold=.78-.037*(1-t)**2
  arch=.05+.19*ease(y,.84,.55)
  w=ease(t,arch,arch+.28)*ease(y,.51,.823)*ease(y,1.611,1.492)
  # Below the shoulder stay on the bumper, instead of extending the
  # quarter panel through its top. Maintain the lens bed at full width.
  w=np.maximum(w,ease(y,.865,.983)*ease(y,1.565,1.42)*ease(t,.035,.172))
  # Suppress spikes at the opening left by the old wraparound lens.
  residual=np.where((y>1.04)&(y<1.19)&(t<.25),np.maximum(residual,-.014),residual)
  sm=gaussian_filter(residual,(2,2))
  d=(1-w)*(.8*sm+.2*residual)-.006*(1-ease(t,arch,arch+.15))
  d-=.009*(1-ease(y,fold-.007,fold+.012))+.009*ease(y,1.536,1.604)
  d=np.maximum(d,-.012*ease(t,.93,.81)-.003) * ease(y,.748,.84) + d*(1-ease(y,.748,.84))
  d-=.019*(1-ease(t,0,.13))
  d-=.036*ease(y,1.53,1.61)
  d=gaussian_filter(d,(1.45,1.75))
  d-=.004*np.exp(-((y-fold)/.005)**2)
  d+=.0019
  return p+u*d[:,:,None]
 t=np.linspace(0,1,91)[None,:]
 y=np.linspace(.726,1.612,149)[:,None]
 p=fit(t,y)
 # Match shading derivatives at the overlap with the unchanged steel.
 grid('Chassis_Body__XA30 mica',t,y,0,points=p)
 shade=o.t.geometry.RaycastingScene(nthreads=3)
 src=[]
 for k,q,node in car.parts():
  if k not in ('Chassis_Body__XA30 mica','Chassis_Rear__XA30 mica'):continue
  pos,norm,tri=arrays(q,car);src.append((norm,tri))
  shade.add_triangles(pos.astype('f'),tri.astype('uint32'))
 for pos,norm,tri,_ in meshes['Chassis_Body__XA30 mica']:
  near=shade.compute_closest_points(pos.astype('f'))
  for i,(N,F) in enumerate(src):
   take=near['geometry_ids'].numpy()==i
   uv=near['primitive_uvs'].numpy()[take]
   a=F[near['primitive_ids'].numpy()[take]]
   ref=unit((N[a]*np.column_stack([1-uv.sum(1),uv])[:,:,None]).sum(1))
   diff=np.linalg.norm(near['points'].numpy()[take]-pos[take],axis=1)
   b=(1-ease(diff,.001,.008))*ease((ref*norm[take]).sum(1),.5,.9)
   norm[take]=unit(norm[take]+b[:,None]*(ref-norm[take]))
 a=np.linspace(0,1,8)[None,:]
 lip=p[:,-1:,:]+np.stack(np.broadcast_arrays(-.017*a,y*0,.033*a**1.6),2)
 grid('Chassis_Body__XA30 mica',a,y,0,points=lip)
 # Match bumper crease to the same surface interpolant.
 from scipy.interpolate import RegularGridInterpolator
 interp=RegularGridInterpolator((y[:,0],t[0]),p)
 tx=np.linspace(.30,.994,78)[None,:];h=.78-.037*(1-tx)**2+np.linspace(-.002,.002,4)[:,None]
 pts=interp(np.stack(np.broadcast_arrays(h,tx),2))
 pts[:,:,2]-=.0014
 grid('Chassis_Rear__reveal',tx,h,0,points=pts)
 # Recessed black edge following the hatch return.
 edge=np.linspace(.997,1.024,6)[None,:]
 sy=np.linspace(1.18,1.545,52)[:,None]
 grid('Chassis_Rear__reveal',edge,sy,.004-.004*ease(edge,1.01,1.024))
def lamp():
 U=np.linspace(0,1,57)[None,:]
 # Laid out on the same stamping as the receiver. Shape narrows smoothly
 # to a corner at its inboard lower end. Upper prism runs around the side.
 left=Curve([.877,.886,.91,.96,1.016,1.076,1.128,1.15,1.167,1.178,1.182],[.906,.827,.733,.61,.475,.339,.223,.197,.205,.236,.28])
 right=Curve([.877,.886,.91,.96,1.016,1.076,1.128,1.15,1.167,1.178,1.182],[.942,.974,.981,.982,.982,.982,.971,.952,.934,.911,.873])
 def band(k,lo,hi,depth,l=0,r=1,count=12,s=0):
  y=np.linspace(lo,hi,count)[:,None];u=l+(r-l)*U
  t=left(y)+(right(y)-left(y))*u
  flutes=.00012*np.cos(U*32*np.pi)*np.sin((y-lo)*np.pi/(hi-lo))
  # The reverse reflector is a matrix of small prismatic facets.
  if k.endswith("ice"):
   flutes+=.00094*np.cos(U*26*np.pi)*np.cos((y-lo)*9*np.pi/(hi-lo))
  if k.endswith("ruby"):
   flutes+=.00035*np.cos(U*28*np.pi)*np.cos((y-lo)*23*np.pi/(hi-lo))
  grid(k,t,y,depth+flutes,k.startswith('Filament'),s)
 tail='Lights_Tail__XA30 '
 band('Lights_Tail__lens',.877,1.182,.005,count=55)
 band(tail+'plate',.877,1.182,.007,count=55)
 band(tail+'ruby',.882,1.178,.010,.017,.98,49)
 band(tail+'ice',.91,.989,.012,.12,.925,25)
 band(tail+'frost',1.149,1.162,.012,.047,.94,6)
 band(tail+'polished',.992,.997,.012,.038,.953,4)
 for i in range(4):
  lo=.92+i*.017
  band(tail+'polished',lo,lo+.002,.013,.17,.89,3)
 for i in [1,2]:
  band('Filament'+str(i),1.012,1.049,.014,.055,.95)
  band('Filament'+str(i),1.066,1.123,.014,.49,.95)
 band('Filament3',.928,.98,.015,.22,.85)
 for side in (-1,1):band('Filament'+str(6 if side>0 else 7),1.147,1.163,.0145,.055,.95,7,side)
def write():
 sheet();lamp()
 for k,q,node in list(car.parts()):
  if k in ('Chassis_Body__XA30 ink','Chassis_Body__XA30 polished','Chassis_Body__XA30 ruby'):
   p,n,f=arrays(q,car)
   x,y,z=p[f].mean(1).T
   buried=(abs(x)>.639)&(z< -1.635)&(y>.852)&(y<1.201)
   q['indices']=car.add(f[~buried],True)
  if k not in meshes:continue
  p,n,f=arrays(q,car);preserve=[]
  if k=='Chassis_Body__XA30 mica':preserve=[(p,n,f)]
  if k=='Chassis_Rear__reveal':
   # Remove cosmetic strokes from the earlier pass. Retain the actual sill seals.
   ff=f[(p[f,1].mean(1)>.515)&(np.abs(p[f,0]).mean(1)<.656)]
   preserve=[(p,n,ff)]
  coords=[]
  if k=='Filament2':
   # Keep the high-mounted stop light intact.
   chosen=f[(p[f,1]>1.4).all(1)]
   ids,j=np.unique(chosen,return_inverse=True)
   preserve=[(p[ids],n[ids],j.reshape(-1,3))]
   ac=car.d['accessors'][q['attributes']['TEXCOORD_0']];v=car.d['bufferViews'][ac['bufferView']]
   coords.append(np.frombuffer(car.b,'<f4',ac['count']*2,v.get('byteOffset',0)).reshape(-1,2)[ids].copy())
  groups=meshes[k]
  replace(q,*union(preserve+[m[:3] for m in groups]))
  if k.startswith('Filament'):
   coords.extend(m[3] for m in groups)
   data=np.ascontiguousarray(np.vstack(coords),dtype='<f4')
   car.d['bufferViews'].append(dict(buffer=0,byteOffset=len(car.b),byteLength=data.nbytes,target=34962))
   car.b.extend(data.tobytes())
   q['attributes']['TEXCOORD_0']=len(car.d['accessors'])
   car.d['accessors'].append(dict(bufferView=len(car.d['bufferViews'])-1,componentType=5126,count=len(data),type='VEC2'))
  if k.startswith('Lights_Tail'):
   mat=car.d['materials'][q['material']]['pbrMetallicRoughness']
   mat['baseColorFactor']={'ruby':[.49,.007,.009,1],'ice':[.32,.35,.36,1],'plate':[.025,.011,.014,1],'frost':[.6,.51,.42,1]}.get(k.split()[-1],mat['baseColorFactor'])
if __name__=='__main__':
 update()
 # Use area-weighted geometric normals where the reduced CAD samples
 # accidentally inherit the opposite normal from the panel back.
 for k,q,node in car.parts():
  if k in ('Chassis_Body__XA30 mica','Chassis_Rear__XA30 mica'):
   p,n,f=arrays(q,car)
   face=p[f];geo=np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0])
   avg=np.zeros_like(n)
   for i in range(3):np.add.at(avg,f[:,i],geo)
   avg=unit(avg)
   bad=((avg*n).sum(1)<.55)&(np.linalg.norm(avg,axis=1)>.9)
   n[bad]=avg[bad]
   # Stabilize broad roof highlights without welding the spoiler or gutters.
   upper=(p[:,1]>1.53)&(p[:,2]<-.48)
   if upper.any():
    ids=np.flatnonzero(upper)
    near=ids[cKDTree(p[ids]).query(p[ids],k=24)[1]]
    z=n[near]
    w=ease((z*n[ids,None]).sum(2),.84,.986)*np.exp(-((p[near]-p[ids,None])**2).sum(2)/.00075)
    n[ids]=unit((z*w[:,:,None]).sum(1))
   # Filter short-wavelength normal oscillations across the folded
   # bumper. Respect material splits, hard creases and mounting faces.
   if k.startswith('Chassis_Rear'):
    sel=(abs(p[:,0])>.659)&(p[:,1]<.807)&(p[:,1]>.386)&(p[:,2]<-1.6)
    weight=ease(abs(p[:,0]),.656,.70)*ease(p[:,1],.385,.49)*ease(p[:,1],.815,.745)
    ids=np.flatnonzero(sel)
    nn=cKDTree(p[sel]).query(p[sel],k=34)[1]
    near=ids[nn];z=n[near]
    w=ease((z*n[ids,None]).sum(2),.78,.98)*np.exp(-((p[near]-p[ids,None])**2).sum(2)/.0011)
    n[ids]=unit(n[ids]+weight[ids,None]*(unit((z*w[:,:,None]).sum(1))-n[ids]))
   q['attributes']['NORMAL']=car.add(n)
 write()

 raw=target.with_suffix('.uncolored.tmp')
 colored=target.with_suffix('.colored.tmp')
 if raw.exists() or colored.exists():raise FileExistsError('Existing scratch export')
 car.save(raw)
 bake(raw,colored)
 a=Asset(colored)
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
print(len(a.b),len(b.b))
b.save(target)

raw.unlink()
colored.unlink()
