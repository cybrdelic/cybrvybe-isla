"""6570 reconstruction from site photograph. Author in local architectural coordinates."""
import bpy as b,bmesh,os,json,random,math
from mathutils import Vector as V, Matrix
from pathlib import Path
import numpy as np
from math import pi,cos,sin,sqrt,exp
engine=Path(__file__).resolve().parents[3]
tour=(engine/'../isla-63/world/block/tour').resolve()
os.chdir(tour)
b.ops.wm.open_mainfile(filepath=str(tour/'Courtyard 6570.blend'))
s=b.context.scene
u=next(a for a in json.load(open('units.json'))if a['address']=='6570')
XH,YH=[V((*v,0))for v in u['axes']]
O=V((*u['o'],-.31))+XH*min(x[0]for x in u['xy'])
def at(x,y,z):return O+XH*x+YH*y+Z*z
def local(q):
 d=q-O
 return d.dot(XH),d.dot(YH),d.z
t=Path('src/build.py').read_text('utf8')
exec(t[t.index('def obj('):t.index("mat('Plaster'")])
exec(t[t.index('random.seed'):t.index('def facade')])
mats={m.name:m for m in b.data.materials}
random.seed(657042)
def free(ob):
 assert s.collection.objects.get(ob.name)
 s.collection.objects.unlink(ob)
def ink(n,lo,hi,rough=.74,scale=7):
 return mat('6570 '+n,lo,hi,scale,rough,.00085)
palette=['75442a','995e38','865338','aa774d','a26941','bc8354','68432f','c69867']
for j,c in enumerate(palette):ink('cedar '+str(j),c,'dab88a',.79,31)
for k,a,c,r in [('spring','62902b','8da741',.42),('spear','466817','a1ad3a',.48),('canopy','314815','739042',.45),('backlit','99a73a','e1d774',.58),('skirt','765132','c8ae60',.58),('ring','a38d7e','d2c6bb',.8),('bole','938076','deb69e',.83),('crown','573322','965e38',.78),('shade','213808','5b7623',.57),('wax','426413','89a530',.38),('tip','669233','adbb65',.43),('lawn','688724','9cb542',.66),('enamel','f4efdd','fcfcf5',.45),('runner','68442a','c38648',.75)]:
 ink(k,a,c,r,24)
# Only retire the sampled front crowns and low hedge. Keep the trees at the edges of the frame.
for ob in list(s.objects):
 if ob.name.startswith('6574 / custom masonry') and any(ob.material_slots[f.material_index].material.name=='Coal' for f in ob.data.polygons):
  # Four cable ends had been extended down through the 6570 garden. Retain the
  # neighbor's span to the previous station instead of placing a fictitious attachment.
  if ob.library:
   new=ob.copy();s.collection.objects.link(new);free(ob);ob=new
  ob.data=ob.data.copy()
  bm=bmesh.new();bm.from_mesh(ob.data)
  ends={v for f in bm.faces if ob.material_slots[f.material_index].material.name=='Coal' for v in f.verts if v.co.x>85}
  assert len(ends)==20,(ob.name,len(ends))
  bmesh.ops.delete(bm,geom=list(ends),context='VERTS');bm.to_mesh(ob.data);bm.free();ob.data.update()
 if '6570 /' not in ob.name:continue
 if any(tag in ob.name for tag in ['West palm /','Middle palm /','Small palm /','Narrow path palm /','East court palm /','6570 / Low hedge']):
  free(ob);continue
 if ob.name.startswith('6570 / custom masonry') and 'Render / Tangerine' in [sl.material.name for sl in ob.material_slots]:
  assert not ob.library
  bm=bmesh.new();bm.from_mesh(ob.data)
  def finish(f):return ob.material_slots[f.material_index].material.name
  old=[f for f in bm.faces if finish(f) in ('Shake','Walnut','Bungalow','Roof silver') and local(f.calc_center_median())[2]>5.98]
  print('Retiring old eave faces',len(old),flush=True)
  assert len(old)>800
  bmesh.ops.delete(bm,geom=old,context='FACES')
  # Recess the right return and adjust rail breaks, keeping each column in its shoe.
  for v in bm.verts:
   x,y,z=local(v.co)
   if 16.41<x<18.31 and -1.2<y<.36 and z>7.26 and z<7.6:
    v.co.z=O.z+7.236
   if 12<x<22.7 and y<-1.067 and z<4.61:
    dx=float(np.interp(x,[12.5,13.15,17.72,18.14,22.1],[.19,.2,-.40,-.40,0]))
    v.co+=XH*dx
    if z<2.95 and y< -1.7 and abs(x-18.01)<.19:v.co+=XH*.08
   if x<9.45 and .83<y<2.02 and z<4.47:
    dx=float(np.interp(x,[0,3.97,4.6,8.9,9.44],[0,-.425,-.425,-.55,-.55]))
    v.co+=XH*dx
  bm.to_mesh(ob.data);bm.free();ob.data.update()
 if ob.name.startswith('6570 / Fescue'):
  for slot in ob.material_slots:
   if slot.material.name=='Fescue':slot.link='OBJECT';slot.material=mats['6570 lawn']
# Double coverage, split butts, a water check under the nose, staggered laps and a folded cap.
su=batch('6570 / Cedar apron')
for start,end,depth,baseZ,rise,insetL,insetR in [(-.43,9.13,2.106,6.137,.921,.46,.49),(12.357,16.86,-1.038,6.21,1.311,.52,0),(16.82,18.06,-.935,6.205,1.09,0,0),(18.06,22.218,-1.018,6.205,1.212,0,.57)]:
 def left(v):return start+insetL*v
 def right(v):return end-insetR*v
 def q(x,v,off):return at(x,depth+v*1.086-off,baseZ+rise*v+off*.83)
 # Continuous underlay and fascia returns at clipped hips.
 su.loft('Shake',[[q(left(v),v,-.009),q(right(v),v,-.009)] for v in (0,1)])
 for edge,sign in [(left,1),(right,-1)]:
  su.loft('6570 runner',[[q(edge(v)+sign*.033,v,-.065),q(edge(v),v,-.059),q(edge(v),v,.025),q(edge(v)+sign*.014,v,.031)]for v in np.linspace(0,1,12)])
 for j in range(6):
  x=left(j/6)-(.128 if j%2 else .0)
  while x<right(j/6):
   endx=x+rand(.156,.304)
   col='6570 cedar '+str(random.choice([0,1,1,2,2,3,4,4,5,6,7]))
   offset=rand(.025,.04);skew=rand(-.006,.006)
   rows=[]
   for v,h in [(0,.002),(.012,offset*.92),(.026,offset),(.69,offset*.54),(1.034,.008)]:
    t=(j+v)/6
    a=max(x,left(t));c=min(endx-.006,right(t))
    if c-a<.008:break
    rows.append([q(a+(c-a)*u,t+skew*(u-.5),h+(.0032*sin(4.3*u)+rand(-.0009,.0009))) for u in [0,.11,.47,.76,.971,1]])
   if len(rows)>1:
    su.loft(col,rows)
    for ix in [0,-1]:
     su.loft('6570 runner',[[row[ix],row[ix]+YH*.021-Z*.024] for row in rows])
   x=endx
 su.loft('6570 enamel',[[q(t,1,h)+Z*v for h,v in [(.032,-.031),(.036,.008),(.029,.022),(-.047,.026),(-.054,-.04)]] for t in [left(1),right(1)]])
su.bake()
def unit(a):return cos(a)*XH+sin(a)*YH
# Individually curved trunk, raised petiole scars, folded rachis and asymmetric drooping leaflets.
def feather(label,x,y,h,lean,r,span,count):
 su=batch('6570 / '+label)
 def stem(t):return at(x+lean*(.63*t+.37*t*t)+.035*sin(5*t),y+.1*t*t,h*t-.044)
 def ring(t,lip):
  z=r*(.63+.67*(1-t)**3+.31*t**12+.044*sin(47*t)+.19*max(1-13*t,0))+lip
  return [stem(t)+unit(i*pi/14)*(z+rand(-.002,.002))+Z*(.008*sin(i*pi/7+17*t)+.003*cos(i*1.12))for i in range(28)]
 last=ring(0,0);steps=int(h/.11)
 for j in range(steps):
  t=(j+1)/steps;v=ring(t,.001)
  su.loft('6570 bole' if t<.63 else '6570 crown',[last,ring(t-.004,.002)],True,False,True)
  su.loft('6570 ring' if t<.659 else '6570 runner',[ring(t-.005,.002),ring(t-.002,.009),v],True,False,True)
  last=v
 for j in range(count):
  i=(j+.2)/count;ang=2.39996*j+rand(-.18,.18)+.18
  axis=unit(ang);side=unit(ang+pi/2)
  reach=span*rand(.887,1.1)*(.745+.31*sin(i*pi)-.87*i**7)
  sky=span*(.77+i*.98);gravity=span*(1.03-.75*i)
  twist=rand(-.22,.22);root=stem(.949+i*.059)
  def blade(t):return root+axis*(reach*(t+.089*sin(pi*t)))+Z*(sky*t-gravity*t*t)+side*twist*t*t
  rows=[]
  for t in np.linspace(0,1,25):
   w=(.074*(1-t)**1.53+.003)*span/3
   rows.append([blade(t)+side*w*u+Z*w*d for u,d in [(-1,.16),(-.78,-.42),(0,-.72),(.78,-.42),(1,.16),(.55,.38),(0,.12),(-.55,.38)]])
  su.loft('6570 spear' if j>1 else '6570 skirt',rows,True,False,True)
  color='6570 '+random.choice(['canopy','spear','canopy','spring'] if j<count*.72 else ['spear','spring','backlit'])
  for sign in (-1,1):
   num=int(28*span)
   for l in range(num):
    t=.132+.865*(l+rand(.05,.97))/num
    start=blade(t);L=span*(.105+.192*sin(t*pi)**.68)*(1-.56*t**6)*rand(.88,1.13)
    lift=.55*i+.16*cos(19*t)+rand(-.16,.16)
    bias=.23+.67*t*t+rand(-.09,.09)
    droop=rand(.57,.91)*(1.28-.72*i)
    width=rand(.009,.0165)*span/2.65
    cross=(axis-side*sign*bias+Z*.21).normalized()
    rows=[]
    for u in [0,.205,.478,.745,.919,1]:
     v=start+L*(side*sign*(u-.32*u*u)+axis*bias*u+Z*(lift*u-droop*u*u))
     w=width*(.052+sin(pi*(.107+.893*u))**.54)
     rows.append([v-w*cross,v+Z*w*.53,v+w*cross])
    su.loft(color if random.random()<.84 else '6570 '+random.choice(['canopy','spear','spring','backlit']),rows,False,False,True)
 su.bake()
feather('West specimen',7.52,-5.59,4.02,-.008,.247,3.04,23)
feather('Court left',10.67,-2.85,3.71,-.32,.115,1.63,15)
feather('Court right',11.05,-2.64,3.88,.65,.071,1.36,14)
feather('Path specimen',3.93,-4.45,2.79,-.17,.137,1.92,24)
# Broad, cupped leaves clustered on arching shoots. Leave the chair access open.
su=batch('6570 / Coprosma border')
for a,c,y in [(.18,2.23,-.67),(3.94,8.46,-.84),(8.53,10.02,-1.34),(12.77,16.01,-2.66),(18.35,22.18,-2.7)]:
 for x in np.arange(a,c,.204):
  p=at(x,y+rand(-.16,.16),.039)
  height=rand(.42,.78)
  for j in range(19):
   ang=j*2.39996+rand(-.23,.23);axis=unit(ang);side=unit(ang+pi/2)
   L=rand(.147,.626);h=height*(1.11-L*.687)
   path=[p+axis*L*t**1.37+Z*h*(1.09*t-.09*t*t)for t in np.linspace(0,1,8)]
   su.loft('6570 shade',[[q-side*.004,q+side*.004]for q in path])
   for k,q in enumerate(path[1:]):
    for sign in (-1,1):
     d=unit(ang+sign*rand(.57,1.44));across=d.cross(Z)
     span=rand(.092,.209);width=span*rand(.21,.365);slope=rand(.38,1.34)
     rows=[]
     for t in [0,.3,.616,.849,1]:
      mid=q+span*(d*t+Z*(t*slope-.59*t*t));w=width*(.018+sin(pi*t)**.68)
      rows.append([mid+across*w*u+Z*w*(u*u*.31+.11*u) for u in [-1,0,1]])
     su.loft('6570 '+random.choice(['wax','tip','wax','shade'] if k>2 else ['shade','wax','shade']),rows,False,False,True)
su.bake()
exec(Path(__file__).with_name('porch_details.py').read_text('utf8'))
cam=json.load(open(engine/'renders/6570/camera.json'))
s.camera=obj('6570 / Survey 4x3',b.data.cameras.new('Site photo'))
s.camera.matrix_world=Matrix.Translation(V(cam['eye']))@Matrix(cam['rotation']).to_4x4()
s.camera.data.lens=cam['lens'];s.camera.data.clip_end=1500
s.render.resolution_x=1120;s.render.resolution_y=840
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(tour/'6570 Survey Source.blend'),compress=True)
