"""Re-author the four 6570 palms at the survey stations. All dimensions are metres."""
from pathlib import Path
src=Path(__file__).with_name('survey6570.py').read_text('utf8')
exec(src.split('def ink(')[0].replace('Courtyard 6570.blend','6570 Fabric.blend'))
from mathutils.bvhtree import BVHTree
import mathutils
lab=engine/'renders/6570/palms'
for name,a,c,r in [('Cortex','776358','b59f89',.71),('Sheath','653518','bf8752',.55),('Filament','77573a','c7a274',.76),('Leaf rib','53601d','a3ae42',.52)]:
 mat('Palm 70 '+name,a,c,16,r,.00065)
for ob in list(s.objects):
 if ob.name in ['6570 / West specimen','6570 / Court left','6570 / Court right','6570 / Path specimen']:free(ob)
def unit(t):return cos(t)*XH+sin(t)*YH
def payload(ob,uv,tint):
 mesh=ob.data
 assert len(uv)==len(mesh.vertices)==len(tint)
 for label,vals in [('tissue',uv),('pigment',tint)]:
  field=mesh.attributes.new(label,'FLOAT_VECTOR','POINT')
  field.data.foreach_set('vector',np.asarray(vals,'f').ravel())
 tex=mesh.uv_layers.new(name='Natural')
 ind=np.empty(len(mesh.loops),np.int32);mesh.loops.foreach_get('vertex_index',ind)
 tex.data.foreach_set('uv',np.asarray(uv,'f')[ind,:2].ravel())
 mesh.update()
report={}
low={k:np.load(lab/'maps'/(k+'.npy')) for k in ['cortex','sheath']}
def sample(a,u,v):
 x=u*a.shape[1]-.5;y=-v*a.shape[0]-.5
 i=np.floor(x).astype(int);j=np.floor(y).astype(int)
 f=x-i;g=y-j
 def px(dx,dy):return a[(j+dy)%a.shape[0],(i+dx)%a.shape[1]]
 return (1-g)*((1-f)*px(0,0)+f*px(1,0))+g*((1-f)*px(0,1)+f*px(1,1))
exec(Path(__file__).with_name('palm_roots.py').read_text())
def tree(label,x,y,h,lean,r,span,count,seed,shaft,height,base):
 random.seed(seed);rng=np.random.default_rng(seed)
 su=batch('6570 / '+label+' stem')
 def atStem(t):return at(x+lean*(.63*t+.37*t*t)+.028*sin(5*t),y+.1*t*t,h*t-.044)
 def radius(t):
  return r*(.574+base*(1-min(t,1))**2.7+.17*max(0,1-11*t)**2+.046*cos(13*t+.26)+.132*math.exp(-((t-.766)/.17)**2)-.28*max(0,(t-.878)/.122)**1.7)
 # A single monotone envelope. Randomized scar intervals, thicker sheltered
 # heel, delaminating upper edge, and shallow longitudinal vascular grooves.
 N=352 if seed==70 else 156
 th=np.linspace(0,2*pi,N+1)+pi/2;ca=np.cos(th);sa=np.sin(th)
 def angular(terms):
  return sum(np.sin(th*k+rng.uniform(0,2*pi))*s for k,s in terms)
 ridges=angular([(3,.011),(7,.007),(14,.003),(30,.003),(41,.002)])
 roots=angular([(7,.024),(12,.013),(19,.016),(25,.008)])
 countScars=round(shaft*h/height)
 levels=np.r_[0,np.cumsum(rng.uniform(.65,1.33,countScars))]
 levels*=shaft*h/levels[-1]
 levels=np.r_[levels,np.linspace(shaft*h,h,28)[1:]]
 knots=[]
 for j,a in enumerate(levels):
  knots.append(a+angular([(1,.0052),(3,.0028),(6,.0013),(19,.0008),(37,.00069)])*(1 if 0<j<len(levels)-1 else 0))
 uv=[];tint=[];prev=None;anchor=None;offsets=[]
 scale=1.41 if seed==70 else 1.03
 U=np.linspace(0,1,N+1)
 for j,(z0,z1) in enumerate(zip(knots,knots[1:])):
  upper=j>=countScars
  center=rng.uniform(0,2*pi)
  arc=np.maximum(0.,np.cos(th-center))**6
  healed=np.clip(.66+angular([(2,.18),(7,.154),(23,.093),(51,.081)]),.09,1)
  mottling=angular([(4,.035),(9,.025),(27,.044),(48,.025)])
  # For the upper sheath the scar fades into sloping organic ribs.
  path=[(.0,0,1),(.24,.0004,1),(.52,.0002,.99),(.76,-.00031,1)] if upper else [
   (0,.0022,.84),(.045,.00345,.97),(.135,.0023,1.04),(.29,.0008,1),(.46,.0001,.97),(.64,0.,.96),(.797,-.0006,.98),(.88,-.00158,.86),(.929,-.0026,.58),(.96,-.0019,.52),(.982,.0003,.78)]
  if not upper:
   path=sorted(path+[(phase,.0001+.00048*cos(6*phase),.97) for phase in (.206,.384,.557,.714)])
  if j==len(knots)-2:path.append((1,0,.8))
  for phase,lip,pig in path:
   zz=z0+(z1-z0)*phase
   t=zz/h
   rad=r*(.574+base*(1-t)**2.7+.17*np.maximum(0,1-11*t)**2+.046*np.cos(13*t+.26)+.132*np.exp(-((t-.766)/.17)**2)-.28*np.maximum(0,(t-.878)/.122)**1.7)
   rad*=1+ridges+roots*np.exp(-t*14)+.003*np.sin(th*33+zz*3)
   if not upper:
    rad+=lip*healed-.0024*arc*sin(pi*phase)**2+.0013*mottling
   else:
    rad+=lip+.0022*np.sin(7*th-zz*4)+.004*arc
    # A healed shoulder gradually peels away from the vascular core.
   if not upper:
    damage=np.clip(.82*np.cos(th*17-j)+.54*np.cos(th*31+2*j)+.35*np.sin(th*76+j),0,1)
    rad+=damage*(.0027*np.exp(-((phase-.045)/.101)**2)-.0017*np.exp(-((phase-.94)/.054)**2))
   disp=sample(low['sheath' if upper else 'cortex'],U,zz/scale)
   offsets.extend(disp)
   rad+=disp
   if upper:
    val=np.minimum(.99,.72+.13*np.sin(5*th-zz*4)+.16*mottling)
    green=np.clip((t-.817)*6,0,1)
    rgb=np.stack([val*(1-.52*green),val*(.63+.25*green),val*.45],1)
   else:
    val=pig*(.832+.15*np.sin(zz*1.2)+.06*ca+.066*np.cos(th*15+zz*6)+mottling*.77)
    val*=1-.26*arc*np.sin(pi*phase)**2
    val*=1-.41*np.exp(-zz/.21)
    warm=np.maximum(0,t-shaft+.13)*3.5
    rgb=np.stack([val,val*(.96-.4*warm),val*(.973-.65*warm)],1)
   tone=np.clip(rgb,.035,1.)
   centers=np.asarray(O)+np.outer(x+lean*(.63*t+.37*t**2)+.028*np.sin(5*t)+ca*rad,XH)+np.outer(y+.1*t*t+sa*rad,YH)+np.outer(zz-.044,Z)
   row=su.points(centers)
   uv.extend(zip(U,zz/scale,np.zeros_like(zz)))
   tint.extend(tone)
   if prev:
    for k in range(N):su.face((prev[k],prev[k+1],row[k+1],row[k]),'Palm 70 Sheath' if upper else 'Palm 70 Cortex',True)
   else:anchor=row
   prev=row
 su.face(prev[:-1],'Palm 70 Sheath');su.face(anchor[-2::-1],'Palm 70 Cortex')
 trunk=su.bake();payload(trunk,uv,tint)
 # Check each growth band in its own parameter space and verify triangle normals
 # point outwards. The UV cut deliberately has coincident terminal vertices.
 coords=np.asarray([tuple(v.co)for v in trunk.data.vertices]).reshape(-1,N+1,3)
 assert np.diff(coords[:,:,2],axis=0).min()>.0001
 assert np.max(np.abs(coords[:,0]-coords[:,-1]))<.00002
 P=coords[:,:-1,:];normals=np.cross(np.roll(P,-1,axis=1)-P,np.diff(coords[:,:-1],axis=0,append=coords[-1:,:-1]))
 outward=(normals[:-1]@np.asarray(XH))*ca[:-1]+(normals[:-1]@np.asarray(YH))*sa[:-1]
 assert np.min(outward)>0
 report[label]=dict(scars=countScars,minRingHeight=float(np.min(np.diff(levels[:countScars+1]))),maxRingHeight=float(np.max(np.diff(levels[:countScars+1]))),stemVertices=len(trunk.data.vertices),outwardFaces=int(outward.size),crown=count)
 report[label]['rmsDisplacementMM']=float(np.std(offsets)*1000)
 def surface(az,t):
  a=((az-pi/2)/(2*pi)%1)*N;i=int(a);f=a-i
  curve=coords[:,i,:]*(1-f)+coords[:,i+1,:]*f
  z=O.z+h*t-.044
  j=max(1,min(len(curve)-1,int(np.searchsorted(curve[:,2],z))))
  return V(curve[j-1]+(curve[j]-curve[j-1])*np.clip((z-curve[j-1,2])/(curve[j,2]-curve[j-1,2]),0,1))
 grow(label,x,y,r,seed,h,surface)
 print('Trunk',label,report[label],flush=True)
 # Torn sheath edges only at the transition. Their attachment follows the actual trunk surface.
 su=batch('6570 / '+label+' sheath margins')
 uv=[];tint=[]
 for j in range(13):
  a=j*2.399963+.44;z=shaft+.014*j
  W=rand(.27,.645)
  def seam(v,u):
   az=a+W*u+v*.166
   rip=.009*sin(16*u+j)+.005*sin(33*u+4*j)+.003*sin(64*u-j)
   t=z+(.118-.003*j)*v+.008*u+.009*sin(4*u)*v+rip*(.43+.57*v)
   dr=-.001+.016*v*(1-u*u)+.004*sin(16*u+v)*v+.003*sin(29*u)*v+.004*sin(pi*v)
   return surface(az,t)+unit(az)*dr
  us=np.linspace(-1,1,57);vs=np.linspace(0,1,16)
  su.loft('Palm 70 Sheath' if j<10 else '6570 spear',[[seam(v,u)for u in us]for v in vs],False,False,True)
  uv.extend((u*.094+.31*j,v*.28+.123*j,0) for v in vs for u in us)
  tint.extend((.5+.45*v,.36+.49*v,.28+.45*v) for v in vs for u in us)
  for k in range(23):
   u=random.choice(us[4:-4]);ang=a+W*u
   q=seam(1,u);l=rand(.023,.124);w=rand(.00049,.00192)
   side=unit(ang+pi/2);pull=unit(ang);bend=rand(-.37,.37)
   su.loft('Palm 70 Filament',[[q+pull*(.034*s+.006*sin(pi*s))+Z*l*(.23*s-1.07*s*s)+side*(l*bend*s+sign*w*(1-.94*s))for sign in [-1,1]]for s in np.linspace(0,1,8)],False,False,True)
   uv.extend((u*.094+.31*j+sign*w,v*l,0) for v in np.linspace(0,1,8) for sign in [-1,1])
   tint.extend([(.91,.8,.65)]*16)
 payload(su.bake(),uv,tint)
 exec(foliage,dict(globals(),**locals()))
foliage=Path(__file__).with_name('pinnae6570.py').read_text('utf8')
tree('West specimen',7.52,-5.59,4.02,-.008,.247,3.04,23,70,.624,.088,.588)
tree('Court left',10.67,-2.85,3.71,-.32,.115,1.63,15,71,.703,.071,.55)
tree('Court right',11.05,-2.64,3.88,.65,.071,1.36,14,72,.735,.064,.49)
tree('Path specimen',3.93,-4.45,2.79,-.17,.137,1.92,21,73,.711,.079,.58)
settle()
(lab/'audit.json').write_text(json.dumps(report,indent=1))
for name,eye,look,lens in json.loads((lab/'cameras.json').read_text()):
 cam=obj('Palm 70 '+name,b.data.cameras.new(name));cam.data.lens=lens;cam.data.clip_start=.009
 cam.location=at(*eye);cam.rotation_euler=(at(*look)-cam.location).to_track_quat('-Z','Y').to_euler()
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(tour/'6570 Palms.blend'),compress=True)
