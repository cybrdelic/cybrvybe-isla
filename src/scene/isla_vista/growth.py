"""A separate reduced-order palm experiment. SI lengths. Weekly growth,
quasi-static elastic equilibrium, no calibrated field data."""
from pathlib import Path
import json, numpy as np
from biomechanics import rachis,tip_work
from scipy.ndimage import laplace,gaussian_filter,gaussian_filter1d,map_coordinates
from scipy.fft import dctn,idctn
lab=Path(__file__).resolve().parents[3]/'renders/6570/growth'
lab.mkdir(exist_ok=True,parents=True)
def unit(a):return a/np.maximum(1e-12,np.linalg.norm(a,axis=-1,keepdims=True))
def rod(length,start,azimuth,slope,EI,weight,drag,wind=0.,gravity=9.81,N=36,taper=.956):
 # Fixed point solve, distal force/moment balance followed by inextensible
 # integration from the clamped end. Wind is projected onto normal plane.
 n=len(start);ds=length[:,None,None]/N
 t=(np.arange(N)[None,:,None]+.5)/N
 base=np.c_[np.cos(azimuth)*np.cos(slope),np.sin(azimuth)*np.cos(slope),np.sin(slope)]
 d=np.repeat(base[:,None],N,axis=1)
 if EI.ndim==1:
  inv=1/(EI[:,None,None]*(1-taper+taper*(1-t)**2))
  area=drag[:,None,None]*(1-t**2);linear=weight[:,None,None]*(1-t**2)
 else:
  inv=1/EI[:,:,None]
  area=drag[:,:,None];linear=weight[:,:,None]
 def back(x):return np.cumsum(x[:,::-1],axis=1)[:,::-1]
 for it in range(300):
  v=np.array([wind,0,0])-wind*d*d[:,:,:1]
  f=(.5*1.21*area*np.linalg.norm(v,axis=2,keepdims=True)*v-np.array([0,0,gravity])*linear)*ds
  cell=np.cross(d*ds,back(f)-.5*f)
  M=back(cell)-.5*cell
  # Bending rotates the tangent perpendicular to the local bending moment.
  turn=np.cross(M*inv,d)*ds
  cand=unit(base[:,None,:]+np.cumsum(turn,axis=1)-.5*turn)
  err=float(abs(cand-d).max())
  d=unit(.84*d+.16*cand)
  if err<1e-8:break
 return start[:,None]+np.concatenate([np.zeros((n,1,3)),np.cumsum(d*ds,axis=1)],axis=1),err
size=67;dx=.032;mid=size//2
grid=np.arange(size)
X,Y=np.meshgrid((grid-mid)*dx,(grid-mid)*dx,indexing='ij')
def equilibrium(depth,shear=.046):
 # Vertical column spring and lateral shear energy. Neumann sides,
 # spectral solution to (I - l^2 Laplace) z = excess root volume / area.
 k=4*np.sin(np.pi*grid/(2*size))**2
 return idctn(dctn(depth)/(1+(shear/dx)**2*(k[:,None]+k)))
def at(a,p):
 return map_coordinates(a,(p/dx+np.array([mid,mid,0])).T,order=1,mode='nearest')
def simulate(seed,r,span,steps,compete=True,stiffness=1.,legacy=False):
 rng=np.random.default_rng(seed);shape=(size,size,16)
 strength=gaussian_filter(rng.normal(size=shape),2.2)
 strength=np.clip(.54+.17*strength/strength.std(),.05,.95)
 water=np.full(shape,.54);vol=np.zeros(shape)
 grass=np.ones_like(X);shade=np.exp(-(X**2+Y**2)/(.35*span)**2)
 reference=water.copy();grassRef=grass.copy()
 h=0.;carbon=.6;phase=.97;events=[];angles=np.arange(720)*np.pi/360
 paths=[];width=[];live=[];direction=[];log=[];damage=[];abscission=[];parent=[]
 branchRng=np.random.default_rng(seed+1194)
 trials=unit(rng.normal(size=(6,3)));rigid=[];pressureLog=[]
 forcing=rng.normal(size=(steps,3))
 for week in range(steps):
  season=np.sin(2*np.pi*week/52)
  # Finite-volume water budget, sealed outer boundaries, discrete rain pulses.
  water+=.083*laplace(water)
  rain=.042+.024*season+.017*forcing[week,0]
  water[:,:,:3]+=max(0,rain)*(1-.36*shade[:,:,None])
  water[:,:,-1]+=.003
  np.clip(water,.02,.97,out=water)
  bulk=np.clip(1-vol*1.84,.12,1)
  demand=np.minimum(water*.16,vol*.82)
  if compete:water-=demand
  available=demand.sum()/max(.01,vol.sum())
  grassUse=np.minimum(.013*grass,water[:,:,0]*.22)
  water[:,:,0]-=grassUse
  stress=np.clip((water[:,:,:3].mean(2)-.1)*2.4,0,1)*(1-.42*shade)*bulk[:,:,0]
  grass+=.12*(stress-grass)
  # Paired counterfactual, identical occupancy, illumination and water input.
  # Root geometry remains exactly that of the coupled run.
  reference+=.083*laplace(reference)
  reference[:,:,:3]+=max(0,rain)*(1-.36*shade[:,:,None])
  reference[:,:,-1]+=.003
  np.clip(reference,.02,.97,out=reference)
  reference[:,:,0]-=np.minimum(.013*grassRef,reference[:,:,0]*.22)
  grassRef+=.12*(np.clip((reference[:,:,:3].mean(2)-.1)*2.4,0,1)*(1-.42*shade)*bulk[:,:,0]-grassRef)
  carbon+=.17*(np.clip(.34+.79*available+.08*season,.12,1.)-carbon)
  # Initiate adventitious roots in cohorts. Advance only viable tips.
  if week%2==0:
   for k in range(max(1,int(15*r))):
    a=rng.uniform(0,2*np.pi);vec=np.array([np.cos(a),np.sin(a),0])
    paths.append([vec*r*.85+[0,0,rng.uniform(-.014,.035)]])
    parent.append(-1)
    live.append(len(paths)-1);width.append(rng.uniform(.003,.0059))
    direction.append(unit(vec+[0,0,rng.uniform(.12,.74)]))
  if live:
   p=np.stack([paths[j][-1] for j in live]);d=np.stack([direction[j] for j in live])
   cand=unit(d[:,None]+.46*trials[None]+[0,0,.047]+rng.normal(0,.092,(len(d),6,3)))
   radius=np.array(width)[live]
   dl=.052*(1-.63*at(strength,p))*(.32+.68*carbon)
   if not legacy:
    cand=np.concatenate([cand,d[:,None]],1)
    cand[:,:,2]=np.maximum(cand[:,:,2],np.clip((.018-p[:,2])/.041,-1,.81)[:,None])
    cand=unit(cand)
   q=(p[:,None]+cand*(.043 if legacy else dl[:,None,None])).reshape(-1,3)
   wet,hard,occ=[at(field,q).reshape(len(p),-1)for field in (water,strength,vol)]
   if legacy:
    score=wet-.65*hard-1.7*occ+.57*(cand*d[:,None]).sum(2)
   else:
    score,ei,pressure=tip_work(d,cand,radius,wet,hard,occ,dl,stiffness)
   choice=(np.arange(len(p)),score.argmax(1))
   v=cand[choice]
   if not legacy:
    rigid.extend(ei[choice]);pressureLog.extend(pressure[choice])
    # Stall in compacted cells when no orientation admits positive work.
    dl*=np.clip(score[choice]/(np.pi*radius**2*dl*62000),0,1)
   # An active tip cannot keep elongating through air. At the dry surface
   # restore downward growth until the whole root section is buried.
   v[:,2]=np.maximum(v[:,2],np.clip((.018-p[:,2])/.041,-1,.81))
   v=unit(v)
   new=p+dl[:,None]*v
   for f in (.25,.75):
    idx=np.rint((p+f*dl[:,None]*v)/dx+[mid,mid,0]).astype(int)
    np.add.at(vol,tuple(idx.clip(0,[size-1,size-1,15]).T),np.pi*radius**2*dl/(2*dx**3))
   keep=[]
   for i,j in enumerate(live):
    if dl[i]<1.e-5:continue
    paths[j].append(new[i]);direction[j]=v[i]
    if abs(new[i,:2]).max()<.99 and -.025<new[i,2]<.44 and len(paths[j])<46:keep.append(j)
   if not legacy:
    # A lateral emerges behind an established tip. Its own material and
    # diameter enter the subsequent bending, uptake and soil solves.
    for j in live:
     if parent[j]!=-1 or len(paths[j]) not in (6,14,24) or branchRng.random()>.71:continue
     origin=paths[j][-4]
     if origin[2]<.012 or origin[2]>.37 or abs(origin[:2]).max()>.94:continue
     axis=unit(paths[j][-3]-paths[j][-5])
     side=unit(np.cross(axis,branchRng.normal(size=3)))
     keep.append(len(paths));paths.append([origin.copy()]);parent.append(j)
     width.append(width[j]*branchRng.uniform(.39,.57))
     direction.append(unit(.31*axis+side+[0,0,.18]))
   live=keep
  # Bud initiation responds to inhibition from neighboring young primordia.
  phase+=(.152+.153*carbon)*max(.8,1+.085*season)
  if phase>=1:
   phase-=1
   inhib=sum(np.exp((np.cos(angles-ang)-1)*1.6-(week-birth)/7.6) for birth,ang,z in events[-9:])
   theta=angles[np.argmin(inhib+rng.uniform(0,.002,len(angles)))]
   events.append((week,theta,h));damage.append(0.);abscission.append(-1)
  h+=(.009+.016*carbon)*(.94+.14*season)*np.clip(1+.042*forcing[week,1],.86,1.13)
  for i,(birth,ang,z) in enumerate(events):
   # Lost hydraulic function accumulates faster under water stress.
   if abscission[i]<0:
    damage[i]+=(.008+.008*(1-carbon)+.004*max(0,(week-birth-29)/29))
    if damage[i]>=1:abscission[i]=week
  log.append([h,carbon,grass.mean(),water.mean(),len(events),sum(x>=0 for x in abscission)])
 # Attenuation by depth approximates how much volume escapes compaction.
 source=(vol*np.exp(-dx*np.arange(16)/.085)).sum(2)*dx*.63
 lift=equilibrium(source)
 assert np.max(abs(lift-(.046/dx)**2*laplace(lift)-source))<1.e-10
 assert abs(lift.sum()-source.sum())<1.e-8
 # Rasterize root swept volume as a single implicit tissue surface.
 return dict(events=np.asarray(events),damage=np.array(damage),shed=np.array(abscission),history=np.array(log),rootEI=np.array(rigid),pressure=np.array(pressureLog),seed=seed,parent=np.array(parent),
  lift=lift,source=source,grass=grass,grassRef=grassRef,root=np.vstack(paths),count=np.array(list(map(len,paths))),radius=np.array(width),r=r,span=span)
def canopy(model,week,wind=0.,gravity=9.81,stiffness=1.,legacy=False):
 births,angles,z=model['events'].T;age=week-births;shed=model['shed']
 use=(age>0)&((shed<0)|(shed>week));a=angles[use];age=age[use];z=z[use]
 # Unfurling is a turgor-dependent process. Carbon integrates over leaf life.
 history=model['history'][:week];energy=np.r_[0,np.cumsum(history[:,1])]
 tau=energy[-1]-energy[births[use].astype(int)]
 opened=1-np.exp(-(tau/10)**2)
 L=model['span']*(1.15+.095*np.cos(a))*(1-np.exp(-tau/5))
 b=model['r']*.657
 # Extension of the encircling leaf base raises the joint above the node.
 collar=np.minimum(.192*model['span']*opened,np.maximum(history[-1,0]-z,0)*.85)
 start=np.c_[b*np.cos(a),b*np.sin(a),z+collar]
 slope=1.512-opened*(.408+.0056*age)
 water=np.clip(tau/age,.1,1.)
 W,D,_,_,_=rachis(L,age,opened,water,np.linspace(0,1,37)[None])
 _,_,EI,mass,drag=rachis(L,age,opened,water,(np.arange(36)[None]+.5)/36)
 if legacy:
  mass=.19*(L/3)**1.6
  EI=12.5*(L/3)**3.6*(1-.004*age)
  drag=.093*opened*L/3
 lines,err=rod(L,start,a,slope,EI*stiffness,mass,drag,wind,gravity)
 assert np.max(np.abs(np.linalg.norm(np.diff(lines,axis=1),axis=2)-L[:,None]/36))<1e-8
 return dict(lines=lines,angle=a,opened=opened,ages=age,error=err,EI=EI,W=W,D=D,waterIndex=water)
def run():
 summary={}
 for seed,r,span,n in [(70,.247,3.04,183),(71,.115,1.63,171),(72,.071,1.36,176),(73,.137,1.92,126)]:
  data=simulate(seed,r,span,n)
  result=canopy(data,n)
  np.savez(lab/f'tree{seed}.npz',**data,**result)
  summary[seed]=dict(height=data['history'][-1,0],initiated=len(data['events']),shed=int((data['shed']>=0).sum()),live=len(result['lines']),roots=len(data['radius']),laterals=int((data['parent']>=0).sum()),peakMM=1000*data['lift'].max(),residual=result['error'])
  if seed==70:
   control={'grass':data['grassRef']}
   for study,w,g,week in [('wind',5,9.81,n),('weightless',0,0,n),('young',0,9.81,89),('mid',0,9.81,131)]:
    model=canopy(data,week,w,g)
    np.savez(lab/(study+'.npz'),**data,**model)
    summary[study]=dict(residual=model['error'],meanTipZ=model['lines'][:,-1,2].mean())
   summary['grass']=dict(withUptake=data['grass'].mean(),noUptake=control['grass'].mean())
   np.savez(lab/'control.npz',**control)
   summary['tipZ']=result['lines'][:,-1,2].mean()
 (lab/'model.json').write_text(json.dumps(summary,indent=2))
 print(summary)
if __name__=='__main__':run()
