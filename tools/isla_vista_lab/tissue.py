"""Reconstruct a continuous epidermis from growth and detachment history.
One indexed surface per tissue, no library meshes. Coordinates are local metres."""
from growth import *
from scipy.ndimage import gaussian_filter1d
from skimage.measure import marching_cubes
from biomechanics import RIB,tissue,strips,moments
from palm_surface import bark,fibers,lateral_density
import sys
def baseline_skin(m,week):
 # Material rows travel with the apical growth front. Each new node has a
 # distribution of attachment times around the circumference. Only shed nodes
 # contract and heal. The remaining sheaths retain the green pigment.
 r=float(m['r']);H=m['history'][week-1,0]
 births,az,z=m['events'].T
 a=np.linspace(0,2*np.pi,224)[None]
 h=np.linspace(-.043,H,round(H/.002))[:,None]
 t=np.interp(h,m['history'][:,0],np.arange(len(m['history'])))
 carbon=np.interp(t,np.arange(len(m['history'])),m['history'][:,1])
 rad=r*(.57+.39*np.exp(-h/.51)+.17*carbon)
 strain=np.zeros((len(h),a.size));tint=np.ones_like(strain);living=np.zeros_like(strain)
 for birth,angle,level,lost in zip(births,az,z,m['shed']):
  if birth>=week:break
  theta=a-angle
  force=(1+np.cos(theta))/2
  # Uneven attachment pressure and fracture around the spiral insertion.
  fibre=np.random.default_rng(732+int(birth)).standard_normal(a.shape)
  fibre=gaussian_filter1d(fibre,1.35,mode='wrap')
  fibre[0,-1]=fibre[0,0]
  distance=h-level-.008*np.cos(theta)-.004*np.sin(3*theta)-.0013*np.cos(11*theta+birth)-.002*fibre
  if 0<=lost<week:
   age=week-lost
   healing=1-np.exp(-age/23)
   stress=np.clip(.62+.39*force+.32*fibre,.08,1.15)*(.15+.85*np.exp(-age/78))
   strain+=stress*(.006*np.exp(-((distance-.006)/.006)**2)-(.006-.002*healing)*np.exp(-((distance+.003)/.004)**2))
   tint-=stress*.53*np.exp(-((distance+.002)/.0055)**2)
  else:
   p=np.exp(-((distance-.031)/.07)**2)
   strain+=p*force*.009
   living+=p*.66
 # Implicit circumferential membrane smoothing with a periodic seam.
 strain=gaussian_filter(strain,(.95,.72),mode=('nearest','wrap'))
 strain[:,-1]=strain[:,0]
 low=np.load(lab.parent/'palms/maps/cortex.npy')
 u=np.broadcast_to(a/(2*np.pi),strain.shape);v=np.broadcast_to(h/1.41,strain.shape)
 depth=map_coordinates(low,[(-v%1)*2048-.5,u*2048-.5],order=1,mode='grid-wrap')
 R=rad+strain+depth
 R*=np.clip(1-((h-H+.091).clip(0)/.092)**2,.02,1)
 pigment=tint[:,:,None]*((1-np.minimum(1,living)[:,:,None])*np.array([.86,.88,.89])+np.minimum(1,living)[:,:,None]*np.array([.38,.51,.18]))
 return np.stack([R*np.cos(a),R*np.sin(a),np.broadcast_to(h,R.shape)],2),np.stack((u,v),2),pigment
def grid_mesh(points):
 ids=np.arange(np.prod(points.shape[:-1]),dtype=np.int32).reshape(points.shape[:-1])
 return np.stack([ids[...,:-1,:-1],ids[...,:-1,1:],ids[...,1:,1:],ids[...,1:,:-1]],-1).reshape(-1,4)
def store_mesh(out,key,points,uv,col,faces=None):
 out[key+'P']=points.reshape(-1,3).astype('f')
 out[key+'F']=grid_mesh(points) if faces is None else faces
 out[key+'U']=np.broadcast_to(uv,points.shape[:-1]+(2,)).reshape(-1,2).astype('f')
 out[key+'C']=np.broadcast_to(col,points.shape).reshape(-1,3).clip(.004,1.).astype('f')
def leaf(m,out,wind,gravity):
 # Sweep the actual elastic neutral axis with a grooved, tapering cross section.
 p=m['lines'];A=m['angle'];D=m['opened'];S=float(m['span']);ages=m['ages']
 tan=unit(np.gradient(p,axis=1))
 side=unit(np.cross([0,0,1],tan))
 n=unit(np.cross(tan,side))
 arc=np.linspace(0,1,37)[None,:,None,None]
 width=m['W'][:,:,None,None];depth=m['D'][:,:,None,None]
 prof=RIB
 rib=p[:,:,None]+width*side[:,:,None]*prof[:,0,None]+depth*n[:,:,None]*prof[:,1,None]
 uv=np.zeros((*rib.shape[:-1],2));uv[...,0]=np.arange(len(prof))*.021;uv[...,1]=arc[...,0]*S
 store_mesh(out,'rib',rib,uv,[.46,.55,.17])
 # Unfold paired pinnae from the midrib according to that leaf's history.
 idx,j,face=np.indices((len(p),int(26*S),2)).reshape(3,-1)
 sign=2*face-1
 # Individual blade expansion varies with the resources available at emergence.
 rng=np.random.default_rng(6570)
 q=.14+.849*(j+.25+.41*face+rng.uniform(-.18,.18,len(j)))/int(26*S)
 def lerp(data):
  x=q*36;k=x.astype(int);return data[idx,k]+(data[idx,k+1]-data[idx,k])*(x-k)[:,None]
 u=lerp(side)*sign[:,None];v=lerp(tan);up=lerp(n)
 joint=lerp(p)+u*lerp(m['W'][:,:,None])*.91
 spread=(D[idx]**.57*(1.45-.79*q**2+rng.normal(0,.043,len(j))))[:,None]
 forward=unit(u*np.sin(spread)+v*np.cos(spread)+(.18+.14*np.sin(21*q))[:,None]*up)
 L=(.062+.208*np.sin(q*np.pi)**.69)*S*(1-.73*q**6)*(.29+.71*D[idx])*rng.uniform(.84,1.08,len(j))
 # Each strip flexes separately under self-weight and drag.
 w=.012*S/3*(.68+.32*D[idx])
 s=np.linspace(0,1,13)
 fold=np.array([[-1,-.13],[-.2,.14],[0,.33],[.2,.14],[1,-.13]])
 hydration=m['waterIndex'][idx]
 thickness=.00024*(.75+.4*hydration)
 # Parallel axis sum over the actual folded lamina, per unit length.
 seg=np.linalg.norm(np.diff(fold,axis=0),axis=1)
 heights=(fold[1:,1]+fold[:-1,1])*.5
 I=np.sum(seg*((heights-np.average(heights,weights=seg))**2+np.diff(fold[:,1])**2/12))
 EI=tissue(hydration,ages[idx],.48)*I*thickness*w**3
 load=np.stack([.28*wind*abs(wind)*w,np.zeros_like(w),-gravity*(680+210*hydration)*thickness*w*seg.sum()],1)
 path=strips(joint,forward,L,EI[:,None]*(1-.68*s[1:])**2,load,0.)
 direction=unit(np.gradient(path,axis=1))
 across=unit(np.cross(up[:,None],direction))
 norm=unit(np.cross(direction,across))
 width=w[:,None,None,None]*(.015+np.sin(.23+(np.pi-.23)*s)[None,:,None,None]**.59)
 blade=path[:,:,None]+width*(fold[:,0,None]*across[:,:,None]+fold[:,1,None]*norm[:,:,None])
 uv=np.zeros((*blade.shape[:-1],2));uv[...,0]=fold[:,0]*.095+j[:,None,None]*.27;uv[...,1]=L[:,None,None]*s[None,:,None]/.69
 dry=np.clip((ages[idx,None,None]-63)/26,0,1)*s[None,:,None]**4
 color=([.132,.32,.041]+dry[...,None]*np.array([.3,-.15,.013]))*(.67+.32*np.cos(2*j)[:,None,None,None]**2)
 store_mesh(out,'leaf',blade,uv,color)
def earth(m,out):
 # Fused iso-surface from tip trajectories at 2.4 mm pitch.
 pitch=.0024;shape=(485,485,136);center=np.array([242,242,18])
 paths=np.split(m['root'],np.cumsum(m['count'])[:-1])
 value=lateral_density(paths,m['radius'],pitch,center,shape)
 density=gaussian_filter(value,.42)
 del value
 from scipy.ndimage import label
 groups,n=label(density>0)
 start=np.rint(m['root'][np.r_[0,np.cumsum(m['count'])[:-1]]]/pitch+center).astype(int)
 keep=np.unique(groups[tuple(start[m['parent']<0].T)])
 allowed=np.zeros(n+1,bool);allowed[keep]=True;allowed[0]=True
 density[~allowed[groups]]=-pitch
 verts,faces,_,_=marching_cubes(density,0.,allow_degenerate=False)
 verts=(verts-center)*pitch;verts[:,2]*=-1
 store_mesh(out,'root',verts,verts[:,[0,2]]/.27,[.22,.117,.051],faces)
 ground=np.stack((X,Y,m['lift']),2)
 store_mesh(out,'soil',ground,ground[:,:,:2],np.array([.098,.061,.028])*(.4+m['grass'][:,:,None]),grid_mesh(ground)[:,::-1])
 # Grass biomass scales blade length and density on the deformed grade.
 rng=np.random.default_rng(885)
 xy=rng.uniform(-1.045,1.045,(38000,2))
 def sample(a):return map_coordinates(a,(xy/dx+mid).T,order=1)
 biomass=sample(m['grass'])
 xy=xy[(np.linalg.norm(xy,axis=1)>float(m['r'])*1.04)&(rng.random(len(xy))<biomass)]
 biomass=sample(m['grass']);alt=sample(m['lift'])
 angle=rng.uniform(0,6.28,len(xy));u=np.c_[np.cos(angle),np.sin(angle),np.zeros_like(angle)]
 w=np.cross([0,0,1],u);t=np.linspace(0,1,6)[None,:,None]
 tilt=rng.uniform(.19,.96,len(xy))[:,None,None]
 length=rng.uniform(.057,.136,len(xy))*biomass
 midrib=np.c_[xy,alt-.001][:,None]+length[:,None,None]*(u[:,None]*tilt*t*t+[0,0,1]*(t-tilt*.83*t**3))
 sheet=midrib[:,:,None,:]+(.0021*(1-.94*t*t))[:,:,None,:]*(w[:,None,None,:]*np.array([-1,0,1])[None,None,:,None]+np.array([[0,0,0],[0,0,.36],[0,0,0]]))
 uv=np.zeros((*sheet.shape[:-1],2));uv[...,1]=t;uv[...,0]=np.array([0,.017,.034])
 store_mesh(out,'grass',sheet,uv,np.stack([.18-.064*biomass,.068+.24*biomass,.044+.012*biomass],1)[:,None,None])
def build(key):
 m=dict(np.load(lab/(key+'.npz')));out={}
 step={'mid':131,'young':89}.get(key,len(m['history']))
 skin,anchors,report=bark(m,step)
 store_mesh(out,'stem',*skin)
 if anchors:
  store_mesh(out,'fiber',*fibers(skin[0],anchors,int(m['seed']),5 if key=='wind' else 0,0 if key=='weightless' else 9.81))
 (lab/(key+'-cortex.json')).write_text(json.dumps(report,indent=1))
 leaf(m,out,5 if key=='wind' else 0,0 if key=='weightless' else 9.81)
 if key.startswith('tree'):earth(m,out)
 for k,v in out.items():assert np.isfinite(v).all(),k
 np.savez(lab/(key+'-mesh.npz'),**out)
 print(key,sum(len(v)for k,v in out.items()if k.endswith('F')),flush=True)
def refresh_fibers(key):
 # A fiber-only edit does not change the loads on the bulk stem. Require
 # the exact same deformed surface before reusing the other mesh channels.
 from stem_load import solve
 m=dict(np.load(lab/(key+'.npz')))
 path=lab/(key+'-mesh.npz')
 old=dict(np.load(path))
 week={'mid':131,'young':89}.get(key,len(m['history']))
 skin,anchors,report=bark(m,week)
 if not anchors:
  assert 'fiberP' not in old
  return
 out=dict(leafP=m['lines'].reshape(-1,3),ribP=m['lines'].reshape(-1,3))
 store_mesh(out,'stem',*skin)
 store_mesh(out,'fiber',*fibers(skin[0],anchors,int(m['seed']),5 if key=='wind' else 0,0 if key=='weightless' else 9.81))
 solve(m,out,key)
 np.testing.assert_array_equal(out['stemP'],old['stemP'])
 old.update({k:v for k,v in out.items() if k.startswith('fiber')})
 np.savez(path,**old)
 print(key,len(anchors),flush=True)
if __name__=='__main__':
 if '--fibers' in sys.argv:
  for k in sys.argv[2:]:refresh_fibers(k)
 else:
  for k in sys.argv[1:]:build(k)
