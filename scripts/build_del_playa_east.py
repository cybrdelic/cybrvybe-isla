"""Rebuild the Del Playa extension offline from the workspace survey."""
from pathlib import Path
from district_evidence import ARCHIVE
import json,struct,math
from collections import defaultdict
import numpy as np
import shapely as sh
from shapely.geometry import Polygon,LineString,Point
from shapely.geometry.polygon import orient
t=Path('../isla-63/world/block/tour')
a=Path('assets/isla_vista')
site=json.loads((t/'site.json').read_text())
d=json.loads((t/'district.json').read_text())
o=json.loads((t.parents[2]/'survey/openstreetmap.json').read_text())['elements']
def geo(b):return np.array([[p['lon'],p['lat']] for p in b['geometry']])
by={n['id']:n for n in o if 'geometry' in n}
pairs=[(geo(by[b['id']])[:-1],np.asarray(b['ring'])) for b in d['buildings'] if b['id'] in by and len(b['ring'])==len(geo(by[b['id']]))-1]
X,Y=[np.array([x.mean(0) for x in a1]) for a1 in zip(*pairs)]
M=np.linalg.lstsq(np.c_[X,np.ones(len(X))],Y,rcond=None)[0]
def project(v):return np.c_[v,np.ones(len(v))]@M*[1,-1]

assert np.max(np.linalg.norm(project(X)-Y*[1,-1],axis=1))<.003
grid=np.load(t.parents[2]/'survey/surface-grid.npz')
grid={k:grid[k] for k in ['surface','ground']}
def sample(x,z,key='ground'):
 e,n=(np.stack([x,-z],axis=-1)@site['basis']+site['origin']).T
 return grid[key][(3813460-n).astype(int),(e-234520).astype(int)]
# way suffix : wall, roof, ridge fraction, pitch, facade schedule (e=entrance,
# d=deck bay, p=picture light, s=paired sash, f=frosted), stair side, room breaks.
# The two rear wings take a side entrance clear of their attached front wing.
cameraMarks={study['photo'].split('-')[0]:study['marks'] for study in json.loads(ARCHIVE.read_text())['cameras']}
plans={
 179:('Render / Cameo','Shingle',.47,.24,'speps',1,[.37,.69]),
 180:('Render / Dune','Roof sand',.42,.06,'des',-1,[.46]),
 181:('Render / Bone','Roof taupe',.61,.21,'epds',1,[.39,.72]),
 # 6528 opens on the west side. Put the stair and landing along the
 # opposite party wall so the through aisle and door swing stay clear.
 182:('White render','Roof frost',.65,.11,'sef',1,[.66]),
 183:('Render / Lime','Roof shale',.4,.09,'pse',1,[.44]),
 184:('Render / White render','Roof smoke',.53,.20,'depp',-1,[.34,.65]),
 185:('Render / Sand dollar','Shingle',.38,.28,'sdep',1,[.47]),
 186:('Render / Cameo','Roof sand',.52,.12,'ped',-1,[.39,.63]),
 187:('Marine blue','Shingle',.30,.42,'dse',1,[.44,.71]),
 189:('Render / White render','Roof basalt',.72,.15,'ep',-1,[.56]),
 195:('Render / Dune','Roof smoke',.36,.26,'sed',-1,[.43]),
 196:('Render / Lime','Roof frost',.51,.08,'efp',1,[.4,.62]),
 197:('Render / Bone','Roof sand',.42,.04,'peds',-1,[.25,.5,.76]),
 199:('White render','Roof smoke',.54,.16,'edps',1,[.3,.57,.77]),
 200:('Marine blue','Shingle',.55,.39,'ep',-1,[.3,.69]),
 201:('White render','Roof shale',.5,.37,'se',1,[.34,.58]),
 202:('Render / Sand dollar','Roof smoke',.46,.31,'pe',-1,[.32,.62]),
 203:('Render / Sand dollar','Roof pearl',.49,.16,'psedp',1,[.27,.54,.72]),
 204:('Marine blue','Roof silver',.41,.05,'depds',-1,[.35,.67]),
 205:('Render / Dune','Shingle',.51,.19,'sedd',1,[.24,.56,.78]),
 206:('White render','Roof silver',.63,.08,'pefsp',-1,[.26,.52,.73]),
 207:('Render / Lime','Roof taupe',.44,.27,'de',1,[.38,.69]),
 251427482:('Surf white','Shingle',.48,.35,'es',1,[.27,.56]),
 584113786:('Render / Bone','Roof shale',.39,.15,'epss',-1,[.51]),
 584113787:('White render','Roof frost',.56,.12,'spep',1,[.4]),
 782269255:('Render / Cameo','Roof sand',.57,.22,'espd',-1,[.33,.67])}
plans={42753000+k if k<1000 else k:v for k,v in plans.items()}
# Use distinct way ids for all wings, never join by house number alone.
parts=defaultdict(list);meta=[];owner='East';lots=[]
def face(mat,*pts):
 for j in range(1,len(pts)-1):parts[owner,mat].append((pts[0],pts[j],pts[j+1]))
def ring(poly):
 for loop in [poly.exterior,*poly.interiors]:
  p=np.asarray(loop.coords)
  yield from zip(p,p[1:])
def polygons(geom):
 for p in sh.get_parts(geom):
  if p.geom_type=='Polygon' and p.area>1e-6:yield orient(p)
def sheet(mat,shape,func,reverse=False):
 for p in polygons(shape):
  for tr in sh.get_parts(sh.constrained_delaunay_triangles(p)):
   pts=list(orient(tr).exterior.coords)[:3]
   face(mat,*[func(x,y) for x,y in (pts[::-1] if reverse else pts)])
def top(mat,shape,h,reverse=True):
 sheet(mat,shape,lambda x,z:(x,h(x,z) if callable(h) else h,z),reverse)
def skin(mat,shape,base,cap):
 for p in polygons(shape):
  for u,v in ring(p):
   def pt(x,h):return x[0],h(*x) if callable(h) else h,x[1]
   face(mat,pt(u,base),pt(u,cap),pt(v,cap),pt(v,base))
def sweep(mat,fn,section,length,*,caps=False,omit=()):
 # Closed, mitred profile along an arbitrary local construction axis.
 if caps:
  # Orient each return against the adjacent strip, including mirrored flights.
  cross=Polygon(section)
  for t in (0,length):
   sheet(mat,cross,lambda x,y:fn(t,x,y),cross.exterior.is_ccw==(t==length))
 for i,(a1,b1) in enumerate(zip(section,section[1:]+section[:1])):
  if i in omit:continue
  face(mat,fn(0,*a1),fn(length,*a1),fn(length,*b1),fn(0,*b1))
def outline(x0,z0,x1,z1):
 return Polygon([(x0,z0),(x1,z0),(x1,z1),(x0,z1)])
trim='Surf white';glass='IV2_ClearGlass';metal='Anodized white';wood='Ash deck'
def window(q,l,b,r,h,kind):
 # The reveal is part of the wall. Window joinery sits inside the reveal.
 for u,v in [((l,b),(r,b)),((r,b),(r,h)),((r,h),(l,h)),((l,h),(l,b))]:
  face(trim,q(*u,-.16),q(*v,-.16),q(*v,0),q(*u,0))
 section=[(-.022,-.12),(.044,-.12),(.044,-.04),(.024,-.04),(.024,.013),(.012,.022),(-.022,.022)]
 for x in [l,r]:
  sweep(trim,lambda t,w,d:q(x+w*(1 if x==l else -1),b+t,d),section,h-b)
 for y in [b,h]:
  sweep(trim,lambda t,w,d:q(l+t,y+w*(1 if y==b else -1),d),section,r-l)
 if kind=='e':return
 if kind=='slider':
  # Fixed inner light. The outer sash travels parallel in a separate channel.
  x=l+max(.938,(r-l)*.5)
  face(glass,q(x,b+.03,-.12),q(r-.03,b+.03,-.12),q(r-.03,h-.03,-.12),q(x,h-.03,-.12))
  sweep(metal,lambda t,w,d:q(x+w*.72,b+t,d-.060),section,h-b)
  return
 count=3 if kind=='p' and r-l>2 else 2 if kind!='f' else 1
 for k in range(count):
  x=l+(r-l)*k/count;end=l+(r-l)*(k+1)/count
  if k:sweep(metal,lambda t,w,d:q(x+w*.64,b+t,d),section,h-b)
  face(glass if kind!='f' else 'Frosted',q(x+.012,b+.025,-.069),q(end-.012,b+.025,-.069),q(end-.012,h-.025,-.069),q(x+.012,h-.025,-.069))
 if kind in 'sd':
  sweep(trim,lambda t,w,d:q(l+t,h-.38+w*.6,d),section,r-l)
def rail(q,width,y,mat):
 def lip(a):return [(-a,0),(-a,.036),(-a*.74,.048),(a*.74,.048),(a,.036),(a,0)]
 for z in [y+.085,y+1.037]:
  sweep(mat,lambda t,d,h:q(t,z+h,d),lip(.047),width)
 count=math.ceil(width/.132)
 for j in range(count+1):
  r=.033 if j%10==0 or j==count else .012
  section=[(r*math.cos(i*math.pi/4),r*math.sin(i*math.pi/4)) for i in range(8)]
  sweep(mat,lambda t,x,d:q(width*j/count+x,y+t,d),section,1.051)
def deck(q,l,r,y,depth,finish=trim):
 sweep(wood,lambda t,d,h:q(l+t,y+h,d),[(0,-.18),(depth-.025,-.18),(depth,-.145),(depth,-.02),(depth-.02,0),(0,0)][::-1],r-l,caps=True)
 rail(lambda t,h,d:q(l+t,h,depth-.06+d),r-l,y,finish)
 for x in [l+.052,r-.052]:
  rail(lambda t,h,d:q(x+d,h,t),depth-.12,y,finish)

def turned(mat,x,y,z,profile,steps=24):
 # Each pair is the actual radius and height along the lathed section.
 def v(i,j):
  r,h=profile[i];angle=j*2*math.pi/steps
  return x+r*math.cos(angle),y+h,z+r*math.sin(angle)
 for i in range(len(profile)-1):
  for j in range(steps):face(mat,v(i,j),v(i+1,j),v(i+1,j+1),v(i,j+1))
lamps=[];upper=[];balconies=[]
def pendant(x,y,z,drop):
 lamps.append((x,y-drop-.31,z))
 turned('Brass',x,y,z,[(.074,0),(.074,-.018),(.056,-.036),(.012,-.051),(.005,-.068),(.005,-drop),(.041,-drop-.045)],12)
 # Keep the emitter 96 mm below the rim for each spun shade.
 profile=[(.031,-.022),(.104,-.051),(.169,-.095),(.204,-.157),(.212,-.205),(.209,-.214),(.187,-.205),(.136,-.16),(0,-.139)]
 if drop<.2:profile=[(.031,-.022),(.092,-.04),(.112,-.07),(.129,-.18),(.13,-.211),(.123,-.214),(.113,-.20),(.105,-.101),(0,-.092)]
 elif int(x+z)%2:profile=[(.031,-.022),(.078,-.031),(.108,-.084),(.162,-.193),(.182,-.204),(.181,-.214),(.169,-.209),(.126,-.16),(0,-.13)]
 turned('IV2_LampShadeWarm',x,y-drop,z,profile,20)
def furnishing(x,z,fl,side,width,bed,cloth):
 # The bed / dining settle is built around its bent plywood shell. The
 # perimeter is sampled through the rolled corners at every upholstery seam.
 def local(u,v,h):return x+side*u,fl+h,z+v
 def pad(mat,u,v,h,w,d,size,puff):
  prev=None
  for height,inset in [(0,.048),(.14,.012),(.27,.004),(.30,.008),(.72,0),(.86,.009),(.96,.03),(1,.085)]:
   ring=[]
   for i in range(24):
    a=math.pi*i/12
    c,s=math.cos(a),math.sin(a)
    px=math.copysign(abs(c)**.38,c)*(w*.5-inset)
    pz=math.copysign(abs(s)**.38,s)*(d*.5-inset)
    ring.append(local(u+px,v+pz,h+height*size))
   if prev:
    for i in range(24):face(mat,prev[i-1],ring[i-1],ring[i],prev[i])
   else:
    for i in range(24):face(mat,local(u,v,h),ring[i-1],ring[i])
   prev=ring
  for i in range(24):face(mat,local(u,v,h+size+puff),prev[i],prev[i-1])
 depth=1.99 if bed else .84
 sweep('Walnut',lambda t,v,h:local(t,v,h),
       [(.02,.012),(.037,.79),(.064,.88),(.093,.87),(.122,.306),(depth-.023,.306),(depth,.295),(depth,.225),(depth-.105,.206),(depth-.12,.012)],width,caps=True)
 if bed:
  pad('IV2_SofaLinen',width/2,depth/2+.053,.306,width-.034,depth-.12,.216,.008)
  pad(cloth,width/2,1.302,.524,width+.004,1.39,.082,.024)
  for u in [width*.253,width*.747]:pad('Bay linen',u,.372,.522,width*.47,.45,.128,.04)
 else:
  n=max(2,int(width/.72))
  for i in range(n):
   u=(i+.5)*width/n
   pad(cloth,u,.486,.306,width/n-.009,.687,.146,.012)
   pad('Clay linen',u,.22,.459,width/n-.025,.214,.375,.035)
 # Floating joinery above the upholstery, with inset bevels at the sight edge.
 mid=width/2
 def edge(inset,offset):
  return [local(mid+u*(width*.34-inset),offset,1.54+h*(.36-inset)) for u,h in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 a1=edge(0,.006)
 for inset,offset in [(.002,.043),(.012,.054),(.036,.054),(.043,.033),(.072,.032)]:
  b1=edge(inset,offset)
  for i in range(4):face('Oak' if inset<.06 else 'Bay linen',a1[i-1],a1[i],b1[i],b1[i-1])
  a1=b1
 # Windward cove print. Adjacent colour fields share their whole boundary.
 for j in range(14):
  span=width*.34-.072
  def ink(k,h):
   return local(mid+span*(k/7-1),.032,1.54+h)
  def tide(k):return .03+.064*math.sin(.43*k)+.016*math.sin(.9*k)
  for mat,lo,hi in [('IV2_CoastalArtBlue',lambda k:-.288,tide),('IV2_PillowSeafoam',tide,lambda k:.288)]:
   face(mat,ink(j,lo(j)),ink(j+1,lo(j+1)),ink(j+1,hi(j+1)),ink(j,hi(j)))
 # Chamfered edge on the headrail bears against the upholstery, clear of the wall.
 sweep('Oak',lambda t,v,h:local(t,v,h),[(.009,.77),(.022,.888),(.077,.905),(.104,.886),(.091,.822)],width)
exec(Path('scripts/district_joinery.py').read_text(encoding='utf-8-sig'))
exec(Path('scripts/study_corner.py').read_text(encoding='utf-8-sig'))
def interior(poly,fl,stair,breaks,floor,sign,floors,sid):
 # Longitudinal stairwell and passage on one side of every cross partition.
 x0,z0,x1,z1=poly.bounds
 sx,sz=stair
 space=poly.buffer(-.167,join_style='mitre')
 cut=outline(sx-.56,sz-.06,sx+.56,sz+4.74)
 if floor:
  space=space.difference(cut)
 top('Ash deck' if floor else 'Crema',space,fl)
 skin('Interior',space,fl-.176,fl)
 top('Interior',space,fl-.176,False)
 for index,pct in enumerate(breaks):
  z=z0+pct*(z1-z0)
  for line in sh.get_parts(LineString([(x0,z),(x1,z)]).intersection(space)):
   if line.length<2.3:continue
   l,_,r,_=line.bounds
   l,r=(l,min(r,sx-.65)) if sign>0 else (max(l,sx+.65),r)
   if r-l<1.6:continue
   post=r-1.36 if sign>0 else l+.26
   q=lambda x,h,d:(x,h,z+d)
   ceiling=fl+3-(.18 if floor==floors-1 else .176)
   field=outline(l,fl,r,ceiling).difference(outline(post,fl-.1,post+1.08,fl+2.21))
   for depth in [-.052,.052]:
    sheet('Interior',field,lambda x,h:q(x,h,depth),depth<0)
   for x in [l,r]:
    face('Interior',q(x,fl,-.052),q(x,fl,.052),q(x,ceiling,.052),q(x,ceiling,-.052))
   for x in [post,post+1.08]:
    face('Oak',q(x,fl,-.052),q(x,fl,.052),q(x,fl+2.21,.052),q(x,fl+2.21,-.052))
   face('Oak',q(post,fl+2.21,-.052),q(post+1.08,fl+2.21,-.052),q(post+1.08,fl+2.21,.052),q(post,fl+2.21,.052))
   # A recessed run of quarter-sawn cabinets with a nosed counter.
   length=min(3.15,r-l-1.9)
   if length<1.2 or z-z0<1.4:continue
   x=l+.12 if sign>0 else r-length-.12
   if not space.contains(outline(x,z-.72,x+length,z-.04)):continue
   if not floor:
    pendant(x+length*.54,fl+2.821,z-1.01,.45)
   else:
    pendant(x+length*.5,fl+2.819,z-.96,.21)
   # The tile island and recessed kick face appear in the 6515 Sabado,
   # 6518 and 6520 El Nido interior photos. Keep a metre of clear aisle.
   if sid in (161,162,164) and not floor and length>2.3 and z-z0>3.5:
    island=outline(x+.94,z-2.58,x+2.78,z-1.72)
    if space.contains(island.buffer(.52)) and island.distance(cut)>1:
     for band,bottom,height,material in [(.088,0,.12,'Oak'),(.045,.12,.746,'Crema'),(0,.866,.06,'Crema')]:
      shape=island.buffer(-band,join_style='mitre').buffer(.015)
      skin(material,shape,fl+bottom,fl+bottom+height)
      top(material,shape,fl+bottom+height)
   desk=floor and (sid+index)%4!=1
   if desk:study_corner(x,z,fl,length,sid,index)
   else:
    # Counter end panels continue the toe recess. Never bridge the opening.
    for xx in [x,x+length]:
     sheet('Oak',Polygon([(.06,.009),(.54,.009),(.54,.12),(.629,.12),(.629,.86),(.06,.86)]),
           lambda d,h:(xx,fl+h,z-d),xx==x)
    wet=not floor and index==0
    tiled=sid in (161,162,164,195,199,203,205) and not floor
    counter='Crema' if tiled else 'Soapstone'
    shaker='Oak' if tiled and sid not in (199,203,205) else 'IV2_ShakerCabinet'
    variant=sid+index
    sweep('Oak',lambda t,d,h:(x+t,fl+h,z-d),[(.06,.009),(.54,.009),(.54,.12),(.629,.12),(.629,.86),(.06,.86)],length,omit=(4,) if wet else ())
    sweep(counter,lambda t,d,h:(x+t,fl+h,z-d),[(.054,.86),(.659,.86),(.672,.875),(.672,.9),(.663,.909),(.054,.909)],length,caps=True,omit=(0,4) if wet else ())
    if wet:wet_counter(x,z,fl,length,variant,counter)
    if tiled:
     # Tile returns and a clear band between the two runs of oak uppers.
     for row in range(7):
      for col in range(math.ceil(length/.293)):
       a=x+.293*col;b=min(x+length,a+.293)
       if b-a<.014:continue
       y=fl+.911+row*.214
       face('Crema',(a,y,z-.055),(a,y+.21,z-.055),(b-.004,y+.21,z-.055),(b-.004,y,z-.055))
   # Fit the opposite side of this partition only if it leaves a full
   # passage at the doorway, stair run and neighbouring counter.
   room=((breaks[index+1] if index+1<len(breaks) else 1)-pct)*(z1-z0)
   depth=2.2 if floor else 1.15
   wide=min(length,1.86 if floor else 2.58)
   # Keep the upper west return landing at 6516 clear of the daybed.
   seatX=x
   if sid==160 and floor and z< -2.21 <z+depth+.6:
    seatX=max(seatX,x0+1.64)
   # Respect the actual pull-side swing below the west court landing.
   if sid==158 and not floor and z< -40.6 <z+depth+1 and seatX<405.63:
    seatX=min(seatX,404.22-wide)
   zone=outline(seatX,z+.055,seatX+wide,z+depth)
   if wide>1.28 and room>depth+1.21 and space.contains(zone) and zone.distance(cut)>.55:
    # A close-mounted shade over the opposite bay keeps the partition
    # from leaving this side in shadow. Stay inside the verified clear zone.
    pendant(seatX+wide*.5,fl+2.82,z+(.91 if not floor else 1.53),.123)
    furnishing(seatX,z+.058,fl,1,wide,floor,['Flax','Bay linen','Clay linen'][index%3])
    if floor:
     for end,left in [(seatX-.02,True),(seatX+wide+.02,False)]:
      x2=end+(-.41 if left else .41)
      zone=outline(min(end,x2),z+.055,max(end,x2),z+.55)
      if space.contains(zone) and zone.distance(cut)>.65 and (max(end,x2)<post or min(end,x2)>post+1.08):
       bedside(end,fl,z+.058,left)
   if not desk:
    if not wet and (variant+floor)%3:
     radius=.75+.105*(variant%4)
     turned('IV2_TerracottaPot' if variant%2 else 'Porcelain',x+length*(.22+.16*(variant%5)),fl+.909,z-.35,[(r*radius,h*(.72+.15*(sid%5))) for r,h in
            [(0,0),(.088,0),(.095,.018),(.128,.128),(.114,.18),(.066,.211),(.05,.245),(.055,.271),(.046,.274),(.041,.251),(.082,.117),(0,.052)]],18)
    # Rail and panel doors on the overhead storage, short of the opening.
    if not floor:
     count=math.ceil(length/(.47+.056*(sid%4)))
     columns=[j for j in range(count) if not tiled or j<2 or j>=count-2]
     for j in columns:
      sweep(shaker,lambda t,d,h:(x+j*length/count+t,fl+h,z-d),
        [(.056,1.61),(.397,1.61),(.407,1.623),(.407,2.39),(.423,2.427),(.414,2.451),(.057,2.451)],length/count)
      for k in [j,j+1]:
       if k-1 in columns and k in columns:continue
       sheet(shaker,outline(.056,1.61,.407,2.424),lambda d,h:(x+k*length/count,fl+h,z-d),k==j)
      def frame(p,d):
       return [(x+(j+u)*length/count+p*(1-2*u),fl+h+p*(1-2*k),z-d) for u,k,h in [(0,0,1.632),(1,0,1.632),(1,1,2.387),(0,1,2.387)]]
      prev=frame(.004,.408)
      for inset,dist in [(.01,.43),(.043,.43),(.055,.416)]:
       nxt=frame(inset,dist)
       for k in range(4):face(shaker,prev[k-1],prev[k],nxt[k],nxt[k-1])
       prev=nxt
      face(shaker,*prev)
      sweep('Brass',lambda t,d,h:(x+(j+.5)*length/count+t-.058,fl+1.709+h,z-d),[(.416,0),(.447,0),(.447,.013),(.416,.013)],.116)
    count=math.ceil(length/(.51+.062*(sid%4)))
    for i in range(count):
     l1=x+i*length/count
     sweep('Milled',lambda t,d,h:(l1+t,fl+h,z-d),[(.63,.132),(.64,.142),(.64,.84),(.63,.85)],length/count-.006)
     sweep('Brass',lambda t,d,h:(l1+.1+t,fl+h,z-d),[(.64,.77),(.677,.77),(.677,.785),(.64,.795)],.145)
 if floor:
  for k in [-1,1]:rail(lambda t,y,d:(sx+k*.62+d,y,sz+t),4.42,fl,wood)
  if floor==floors-1:rail(lambda t,y,d:(sx-.61+t,y,sz-.09+d),1.22,fl,wood)
 if floor+1<floors:
  for j in range(17):
   h=fl+3*(j+1)/17
   sweep('Oak',lambda t,d,b:(sx-.554+t,h+b,sz+4.72*j/17+d),[(.014,-3/17),(.014,-.043),(-.009,-.039),(-.012,-.007),(.003,0),(4.72/17+.015,0),(4.72/17+.015,-.045),(.055,-.045),(.055,-3/17)],1.108,caps=True,omit=(8,) if j==0 else ())
  sweep('Interior',lambda t,d,b:(sx-.556+t,fl+b,sz+d),[(0,0),(4.72,2.9),(4.72,2.65),(.4,0)],1.112,caps=True,omit=(3,))
  for k in [-1,1]:
   sweep(wood,lambda t,d,b:(sx+k*.524+d,fl+.87+t*3/4.72+b,sz+t),[(.034*math.cos(i*.785398),.034*math.sin(i*.785398)) for i in range(8)],4.72)
   for j in range(5):
    sweep(wood,lambda t,d,b:(sx+k*.524+d,fl+j*.71+t,sz+.12+j*1.115+b),[(.021,.021),(.021,-.021),(-.021,-.021),(-.021,.021)],.965)
exec(Path('scripts/el_nido.py').read_text(encoding='utf-8-sig'))
exec(Path('scripts/ocean_frontages.py').read_text(encoding='utf-8-sig'))
def building(way,plan):
 global owner
 wall,roof,ridge,pitch,pattern,sign,breaks=plan
 row=by[way];num=row['tags']['addr:housenumber']
 sid=way-42753000
 street=row['tags']['addr:street']
 key={'Sabado Tarde Road':'ST','El Nido Lane':'EN','El Embarcadero Road':'EE'}.get(street,'DP')
 owner=f'{key} {num} way {way}'
 floors=int(row['tags'].get('building:levels',2))
 poly=orient(Polygon(project(geo(row))).buffer(0))
 if way in (42753182,42753183,584113786,584113787):
  poly=orient(poly.buffer(-.065,join_style='mitre'))
 x0,z0,x1,z1=poly.bounds
 south=int(num)%2==1
 front=-1 if south else 1
 if key!='DP':front=1 if key=='EN' and z1<12 else -1
 peak=x0+(x1-x0)*ridge
 fl=-.208
 # Compare the roof envelope with the LiDAR returns in the inner footprint.
 xx,zz=np.meshgrid(np.arange(x0+.5,x1,.65),np.arange(z0+.5,z1,.65))
 mask=sh.contains_xy(poly.buffer(-.35),xx,zz)
 heights=sample(xx[mask],zz[mask],'surface')-sample(xx[mask],zz[mask])
 heights=heights[(heights>3*floors-1.35)&(heights<3*floors+4)]
 peakHeight=float(np.percentile(heights,84)) if len(heights)>10 else floors*3+1.12
 rise=min(max(.18,peakHeight-floors*3-.13),pitch*min(peak-x0,x1-peak))
 eaves=fl+floors*3+.03+min(.43,max(0,peakHeight-floors*3-.25-rise))
 ridges=[peak]
 heights=[eaves,eaves+rise,eaves]
 if sid in (160,161,164):
  # The front is a continuous horizontal eave over the stone returns.
  # Pitch from a transverse ridge, with the street edge at the low end.
  ridges=[]
  heights=[eaves,eaves]
 if sid in (175,158):
  ridges=[x0+5.09,(x0+x1)/2,x1-4.91]
  heights=[eaves,eaves+rise,eaves+.035,eaves+rise*.94,eaves]
 if sid in (186,195,170):
  ridges=[x0+(x1-x0)*v for v in ([.23,.4,.68] if sid==186 else [.31,.57,.76])]
  heights=[eaves,eaves+1.18,eaves+.42,eaves+1.51,eaves]
 if way==42753187:
  # 6518 has a projecting low front gable and a higher rear gable.
  ridges=[368.23,372.18,375.09]
  heights=[eaves,eaves+1.31,eaves+.12,eaves+1.61,eaves]
 # Compare each ordinary gable with a fitted longitudinal and transverse
 # section. Never regress the address-specific multi-ridge and photo work.
 axis=0
 profile=None
 if len(ridges)==1 and sid not in (193,203):
  from district_roofs import fit_section
  # Sample the interior of the footprint, avoiding trees and eave returns.
  i,j=np.meshgrid(np.arange(x0+.8,x1-.7,1.),np.arange(z0+.8,z1-.7,1.))
  inside=sh.contains_xy(poly.buffer(-.55),i,j)
  i,j=i[inside],j[inside]
  if len(i):
   # Neighbouring world-space points can address the same raster cell
   # after rotation. A return must not appear in both training and holdout.
   cells=np.floor(np.stack([i,-j],axis=1)@site['basis']+site['origin'])
   _,unique=np.unique(cells,axis=0,return_index=True)
   i,j=i[unique],j[unique]
   # Transform ground-relative returns into the model's local elevation datum.
   alt=sample(i,j,'surface')-sample(i,j)-.38
   profile=fit_section(poly.bounds,i,j,alt,fl+floors*3+.155,
                       lambda x,z:np.interp(x,[x0,peak,x1],heights)+.155)
   if profile:
    axis=profile['axis']
    ridges=[profile['ridge']]
    eaves=profile['eave']-.155
    rise=profile['rise']
    heights=[eaves,eaves+rise,eaves]
 # Address-specific surveyed roof anchors from the fitted photo studies.
 # The last two points of each study are held out and never used here.
 if sid in (160,164,193,158):
  marks=cameraMarks[num+('SabadoTarde' if sid==158 else 'ElNido')][:-2]
  eaves=marks[{160:1,164:1,193:3,158:1}[sid]][1]
  if sid in (160,164):
   rise=marks[3 if sid==160 else 5][1]-eaves
   assert .3<rise<1.3
  elif sid==193:
   peak=marks[5][0]
   rise=marks[5][1]-eaves
   assert x0<peak<x1 and .3<rise<1.3
   ridges=[peak];heights=[eaves,eaves+rise,eaves]
  else:
   heights=[v+(eaves-heights[0]) for v in heights]
 # From the ocean, the 6521-00 aerial shows the broad shed roof and the
 # narrow red return, followed by three blue gable ends, then the long hip.
 # Heights are constrained by the survey, not recovered from a single image.
 if key=='DP' and sid in (199,200,201,202,203,204,205,206,251427482-42753000):
  if sid in (200,201,202):
   wall='Marine blue';roof='Roof silver';axis=0
   ridges=[(x0+x1)*.5]
   rise=max(1.18,rise)
   heights=[eaves,eaves+rise,eaves]
  else:
   axis=1
   if sid==203:
    ridges=[];heights=[eaves+.32,eaves]
   elif sid==204:
    wall='Render / Breeze';roof='Roof frost'
    ridges=[];heights=[eaves,eaves+.17]
   elif sid==199:
    roof='Roof sienna';ridges=[z1-4.48];heights=[eaves+.29,eaves+1.24,eaves]
   elif sid==205:
    roof='Roof basalt';ridges=[z0+3.91,z1-3.86];heights=[eaves,eaves+.81,eaves+.9,eaves]
   elif sid==206:
    roof='Roof taupe';ridges=[z1-3.78];heights=[eaves+.37,eaves+1.03,eaves]
   else:
    wall='Render / Wine stucco';roof='Roof sienna'
    ridges=[];heights=[eaves+.65,eaves]
 if sid==164:axis=1;ridges=[z1-.54*(z1-z0)]
 sectionMin,sectionMax=(z0,z1) if axis else (x0,x1)
 sectionAxis=axis
 def cap(x,z):
  if sid==164:
   # Preserve the continuous low street eave and bring the upper plane
   # forward at the shallow ridge visible behind it.
   return eaves+rise*min(1.,(z1-z)/max(1.,(z1-z0)*.54))
  if sid in (160,161):return eaves+rise*(z1-z)/(z1-z0)
  return float(np.interp(z if sectionAxis else x,[sectionMin,*ridges,sectionMax],heights))
 # Reserve a continuous stair run with top and bottom landing clearance.
 options=[(x,z) for x in np.arange(x0+.91,x1-.9,.42) for z in np.arange(z0+1.6,z1-6,.45)]
 sx,sz=min((p for p in options if poly.contains(outline(p[0]-.83,p[1]-1.15,p[0]+.83,p[1]+5.94))),
            key=lambda p:abs(p[0]-(x1 if sign>0 else x0))+.2*abs(p[1]-(z0+z1-4.72)*.5))
 for level in range(floors):interior(poly,fl+3*level,(sx,sz),breaks,level,sign,floors,sid)
 # Finish the perimeter strip between the mitred wall returns and floorboards.
 for y in [fl+3*i for i in range(floors)]:
  top('Oak',poly.difference(poly.buffer(-.167,join_style='mitre')),y-.001)
 top('Interior',poly.buffer(-.16),fl+floors*3-.18,False)
 skin('Concrete',poly,-.72,fl-.004)
 edges=list(ring(poly))
 def rank(edge):
  a,b=edge;v=b-a;L=np.linalg.norm(v)
  return -front*v[0]/L*10+L*.43+front*(a[1]+b[1]-z0-z1)*.23 if L>2.25 else -100
 if sid==193:
  entry=max(range(len(edges)),key=lambda j:edges[j][0][0] if edges[j][1][0]-edges[j][0][0]>1.52 else -1)
 elif sid in (160,164,177):
  target=1 if sid==164 else -1
  entry=max(range(len(edges)),key=lambda j:target*(edges[j][1]-edges[j][0])[1])
 elif way in (42753182,42753183):entry=max(range(len(edges)),key=lambda j:abs((edges[j][1]-edges[j][0])[1]))
 else:entry=max(range(len(edges)),key=lambda j:rank(edges[j]))
 door=None
 for j,(u,v) in enumerate(edges):
  w=np.linalg.norm(v-u);dx,dz=(v-u)/w
  def q(x,h,d):
   return u[0]+dx*x+dz*d,h,u[1]+dz*x-dx*d
  chart=[(0,fl),(w,fl),(w,cap(*v))]
  for crease in (ridges if v[sectionAxis]<u[sectionAxis] else ridges[::-1]):
   if min(u[sectionAxis],v[sectionAxis])<crease<max(u[sectionAxis],v[sectionAxis]):
    fraction=(crease-u[sectionAxis])/(v[sectionAxis]-u[sectionAxis])
    chart.append((w*fraction,cap(*(u+fraction*(v-u)))))
  chart.append((0,cap(*u)))
  openings=[]
  if j==entry:
   code=pattern
   if w/len(code)<1.67:code='ep' if w>3.5 else 'e'
  elif w<2.05:code=''
  elif abs(dx)>.8 and south and dx<0:
   # Use the internal stair side to separate stair lights from living bays.
   nBays=max(1,int(w/2.65))
   code='p'*nBays
   if key=='DP' and nBays>1:
    stairBay=int(np.clip((sx-u[0])/dx/w*nBays,0,nBays-1))
    code=code[:stairBay]+'s'+code[stairBay+1:]
  else:code=('sf' if w>6 else 's')*max(1,int(w/7.5))
  parking=way==42753203 and j==entry
  ocean=way==42753203 and dx<-.95 and w>10
  rear=ocean_sections.get(sid) if key=='DP' and dx<-.9 and w>4.9 and min(u[1],v[1])>z1-1.45 else None
  if rear:
   gallery(q,w,fl,rear,floors)
   if sid in (200,201,202):
    # Stainless cap over the white casings and deeply shadowed gable barge.
    sweep(trim,lambda t,d,h:q(t,fl+5.64+h,d),[(0,0),(.064,0),(.064,.126),(.035,.143),(0,.143)],w,caps=True)
    for pos in (.024,w-.144):
     sweep(trim,lambda t,b,d:q(pos+b,fl+t,d),[(0,.001),(.116,.001),(.116,.043),(.098,.057),(0,.057)],5.64,caps=True)
    for pos in np.arange(.19,w-.19,.172):
     length=cap(*[q(pos,0,0)[a] for a in (0,2)])-fl-5.788
     if length>.12:sweep(wall,lambda t,b,d:q(pos+b,fl+5.788+t,d),[(-.017,0),(-.013,.024),(.013,.024),(.017,0)],length-.02,caps=True)

  if parking:
   # Ref 6521-01. Cantilever with drop beams and slim fluted bearing posts.
   deck(q,.04,w-.04,fl+2.986,2.91,'IV2_DarkBronze')
   for at in [.23,w*.325,w*.667,w-.23]:
    sweep('IV2_DarkBronze',lambda t,b,h:q(at+b,fl+2.795+h,t),[(-.084,0),(-.073,-.189),(-.049,-.23),(.064,-.23),(.084,0)],2.883)
    post_profile=[(-.066,.054),(-.054,.066),(.054,.066),(.066,.054),(.066,-.054),(.054,-.066),(-.054,-.066),(-.066,-.054)]
    sweep('IV2_DarkBronze',lambda t,b,d:q(at+b,-.33+t,2.725+d),post_profile,2.70)
   code='fef'
  if ocean:
   # Project the actual ocean-side patio way onto the rear wall frame.
   patio=project(geo(by[627434723]))[:-1]
   depth=float(np.mean(patio[1:3,1])-np.mean(patio[[0,3],1]))
   deck(q,.04,w-.04,fl,depth,wood)
   deck(q,.04,w-.04,fl+3,depth-.47,wood)
   exposed_frame(q,.04,w-.04,fl+3,depth-.47,wood,fl)
   code='ppp'
  # Select faces from the measured exterior normal, independent of vertex order.
  facade=abs(dx)>.86 and -front*dx>.86
  stone=sid in (160,164) and facade
  if sid==195 and facade and w>3:
   stepped_hood(q,-.14,w+.14,fl+2.865,.85,roof)
  if sid==187 and facade and w>4:
   # White horizontal trim beneath blue board and batten gable, ref 6518-00.
   sweep(trim,lambda t,d,h:q(t,fl+5.69+h,d),[(.029,0),(.074,0),(.074,.124),(.029,.137)],w,caps=True)
  if sid==185 and facade and w>5:
   rain_goods(q,w,min(cap(*u),cap(*v)))
  if stone:
   rain_goods(q,w,cap(*u))
   # Street front at 6520 returns to the walk with a low plaster privacy wall.
   if sid==164:
    for at in [1.18,w-.19]:
     sweep(wall,lambda t,d,h:q(at+d,h,t),[(-.08,-.52),(-.08,1.19),(-.064,1.216),(.065,1.216),(.08,1.19),(.08,-.52)],2.84)
    sweep(wall,lambda t,d,h:q(t+1.1,h,d+2.93),[(-.09,-.52),(-.09,1.192),(-.067,1.216),(.065,1.216),(.09,1.193),(.09,-.52)],w-1.21)
   else:
    # Woven diamond runs terminated at the two end standards.
    span=w-1.73
    woven_return(q,w-1.37)
    for pos in np.linspace(0,span,6):
     turned('IV70 flashing',*q(pos+.36,-.395,2.735),[(.034,0),(.034,1.78),(.042,1.8),(.041,1.85),(.026,1.87),(0,1.88)],10)
    for ybar in [-.305,1.396]:
     sweep('IV70 flashing',lambda t,d,h:q(t+.36,h+ybar,d+2.735),[(.024*math.cos(i*.7854),.024*math.sin(i*.7854)) for i in range(8)],span)
    for sign1 in (-1,1):
     for pos in np.arange(-1.72,span+1.72,.132):
      l=max(0,pos);r=min(span,pos+1.68)
      if r-l<.01:continue
      def strand(t,d,h):return q(t+l+.36,(-.296 if sign1>0 else 1.385)+sign1*(t+l-pos)+h,2.735+sign1*.002+d)
      sweep('IV70 flashing',strand,[(-.002,0),(0,.003),(.002,0),(0,-.003)],r-l)
   ends=(['Siltstone','Slate light','Siltstone','Bedrock'] if sid==160 else ['Brick b','Siltstone','Brick a','Bedrock'])
   for at in [.01,w-1.03]:
    ledgestone(q,at,fl,1.02,ends,sid*2+int(at>1))
    side=1 if at<1 else -1
    ledgestone(lambda x,h,d:q(-d if side==1 else w+d,h,-x),0,fl,.38,ends,sid*7+side)
  if sid in (160,164) and j==entry:
   # West return at 6516, mirrored east stair at 6520.
   first=(dz>0)
   return_stair(q,w-.41 if first else .41,4.54,fl,-1 if first else 1,landing=5.17 if sid==160 else 2.45)
  courtyard=sid==158 and abs(dz)>.96 and 404<u[0]<414 and w>6
  if courtyard:
   # The short wing has a second facade jog. Extend the flight into
   # the court so both landings meet the back gallery without overlap.
   start=.8 if w>9 else w-7.08
   return_stair(q,start if dz>0 else w-start,4.54,fl,1 if dz>0 else -1,True,2.45 if w>9 else 1.26)
  if sid==158 and 405<u[0]<414 and 405<v[0]<414 and abs(dx)>.95 and w>6:
   # Link both flight landings across the recessed rear of the court.
   sweep('Concrete',lambda t,b,h:q(t,fl+3+h,b),[(0,-.172),(1.26,-.172),(1.28,-.134),(1.28,0),(0,0)][::-1],w)
   rail(lambda t,h,d:q(t+1.25,h,d+1.23),w-2.5,fl+3,'IV2_DarkBronze')
  if sid==190 and facade and w>6:
   deck(q,.18,w-.18,fl+2.985,2.21,'Cedar')
  if sid in (205,206) and j==entry and w>5:
   deck(q,.12,w-.12,fl+2.998,2.73,'Surf white')
   for offset in [.21,w-.21]:
    sweep(trim,lambda t,b,d:q(offset+b,t-.32,2.57+d),[(-.06,-.08),(.06,-.08),(.08,-.06),(.08,.08),(-.08,.08),(-.08,-.06)],2.92)
  if sid==193 and j==entry:
   # Painted jamb returns under a sheltered entry, independent of the leaf.
   for off in [.052,w-.052]:
    sweep(trim,lambda t,b,d:q(off+b,fl-.09+t,d),
          [(-.05,-.02),(.05,-.02),(.05,.765),(.038,.78),(-.038,.78),(-.05,.765)],2.764,caps=True)
   sweep(trim,lambda t,d,h:q(t,fl+2.674+h,d),[(0,0),(.78,0),(.802,.042),(.805,.156),(0,.178)],w,caps=True)
  if sid==193 and facade and w>3:
   deck(q,w*.21,w*.77,fl+3,1.24,trim)
   for at in [.25,.5,.72]:
    sweep(trim,lambda t,d,h:q(w*at+t,fl+2.82+h,d),[(0,-.34),(.86,-.09),(.91,0),(0,0)],.073,caps=True,omit=(2,))
  if sid==186 and j==entry:
   # Solid board-faced gallery and folded metal cap across the covered entry.
   sweep('Slate light',lambda t,d,h:q(t+.14,fl+3+h,d),[(0,-.21),(2.17,-.21),(2.17,1.01),(2.07,1.01),(2.07,0),(0,0)][::-1],w-.28,caps=True)
   sweep('IV70 flashing',lambda t,d,h:q(t+.11,fl+4+h,d),[(2.043,-.034),(2.043,.03),(2.193,.036),(2.193,-.046),(2.176,-.046),(2.17,.011),(2.06,.011),(2.06,-.034)],w-.22)
   for at in [.15,w-.23]:
    sweep('Slate light',lambda t,d,h:q(at+d,fl+3+h,t),[(0,-.02),(.084,-.02),(.084,1.01),(0,1.01)],2.07)
   for at in np.arange(.28,w-.23,.36):
    sweep('Slate',lambda t,b,d:q(at+b,fl+3+t,2.17+d),[(-.006,0),(.006,0),(.004,.008),(-.004,.008)],.96)
   for at in [.24,w*.60,w-.26]:
    sweep('Slate light',lambda t,b,d:q(at+b,t-.32,1.84+d),[(-.069,-.069),(.069,-.069),(.069,.069),(-.069,.069)],2.93)
  if sid==170 and j==entry:
   sweep('Roof smoke',lambda t,d,h:q(t,fl+2.65+h,d),[(0,.48),(1.85,.04),(1.85,-.104),(0,.285)],w)
   for at in [.12,w-.12]:
    sweep(trim,lambda t,b,d:q(at+b,t-.32,1.69+d),[(-.056,-.056),(.056,-.056),(.056,.056),(-.056,.056)],2.84)
  if sid==170 and dz>.92 and w>7:
   # Hipped chimney cap and battered shoulder on the driveway return.
   sweep('Render / Bone',lambda t,d,h:q(1.72+t,h,d),[(0,-.42),(.52,-.42),(.52,3.57),(.35,4.03),(.35,7.96),(.46,8.03),(.46,8.15),(-.27,8.15),(-.27,8.03),(-.18,7.96),(-.18,-.42)],.93)
  if sid==158 and abs(dz)>.96 and 404<u[0]<414 and w>9:
   # Continue landing to rear gallery, leaving the stair throat open.
   remain=w-7.79-1.28
   if remain>0:
    def landing(t,y,d):return q(7.79+t if dz>0 else w-7.79-t,y,d)
    sweep(wood,lambda t,b,h:landing(t,fl+3+h,b),[(0,-.14),(1.27,-.14),(1.27,0),(0,0)][::-1 if dz>0 else 1],remain)
    rail(lambda t,h,d:landing(t,h,1.19+d),remain,fl+3,'IV2_DarkBronze')
  for level in range(floors):
   if courtyard:code='sf' if w<9 else 'ssf'
   if courtyard and w<9 and not level:code='fs'
   if sid==193 and j==entry:code='s' if level else 'e'
   elif sid==193 and facade and w>3:code='s'
   if sid==186 and j==entry:code='s' if level else 'pe'
   if sid==185 and j==entry:code='ds' if level else 'es'
   if stone:code='sf' if sid==164 else 'fs'
   if j==entry and sid in (160,164):
    code=('sse' if sid==160 else 'ess') if not level else ('ssf' if sid==160 else 'fss')
   if parking and level:code='dd'
   if rear:code=rear[min(level,1)]
   y=fl+level*3
   for k,c in enumerate(code):
    if c=='e' and level:c='s'
    if c=='d' and not level:c='p'
    mid=w*(k+.5)/len(code)
    if courtyard and w<9:mid=(1.03 if k==0 else w-1.92) if dz>0 else (w-1.03 if k==0 else 1.92)
    if stone and c=='s':mid=w-.279*w if sid==160 else .279*w
    if j==entry and sid in (160,164) and k==(2 if sid==160 else 0):
     mid=w-5.84 if dz>0 else 5.84
    size=1.15 if c=='e' else min({'s':1.64,'f':.84,'d':2.46,'p':2.94}[c],w/len(code)-.52)
    if rear and c=='s' and sid in (200,201,202):size=w/len(code)-.55
    if sid==193 and facade and w>3:size=1.42
    if stone and c=='s':size=2.31
    if sid==193 and j==entry and level:size=.81
    l,r=mid-size/2,mid+size/2
    low=y+(.035 if ocean or (parking and level) else dict(e=.002,s=.85,d=.19,p=.57,f=1.37)[c])
    landingDoor=level==1 and ((j==entry and sid in (160,164) and k==(2 if sid==160 else 0)) or (courtyard and k==1))
    courtDoor=courtyard and not level and k==1
    if landingDoor or courtDoor:
     if courtyard:
      at=w-1.92 if w<9 else 5.98
      mid=at if dz>0 else w-at
     c='e';l=mid-.575;r=mid+.575;low=y+.002
    if stone and c=='s':
     low=y+.055
     if level:deck(q,l-.33,r+.33,y-.018,1.17,'IV2_DarkBronze')
    if courtyard and level and k==1:low=y+.002
    if sid==193 and facade and w>3 and level:low=y+.041
    if sid==186 and j==entry and level:low=y+.046
    high=y+2.31
    kind=c
    if rear and sid in (200,201,202) and c=='s':
     low=y+.39;high=y+2.39;kind='pair'
    if sid==193 and (facade or j==entry) and c=='s':
     kind='pair'
     if not level:low=y+1.01;high=y+2.07
     elif j==entry:low=y+1.14; high=y+2.21
    # Keep a full masonry return beside each transverse partition.
    # Resolve in facade coordinates on both orientations of the side wall.
    intervals=[(l,r)]
    if abs(dz)>.2 and c not in ('e','d'):
     for pct in breaks:
      z=z0+pct*(z1-z0)
      at=(z-u[1]-.167*dx)/dz
      edgeX=u[0]+at*dx-.167*dz
      if sign*(edgeX-sx)>-.64:continue
      margin=.156/abs(dz)
      intervals=[(a,b) for left,right in intervals for a,b in
                 [(left,min(right,at-margin)),(max(left,at+margin),right)] if b-a>.36]
    sliding=(rear is not None and c=='p') or (stone and c=='s') or (level and c=='d') or (ocean and c=='p') or (sid==193 and level and facade and w>3) or (sid==186 and level and j==entry)
    if sliding and r-l>=1.41:
     low=y+.012
     kind='slider'
     balconies.append(dict(key=key,address=num,way=way,hinge=q(l+.039,low,.082 if r-l<1.876 else -.039),axis=[dx,dz],width=round(max(.938,(r-l)/2)-.027,3)))
    for left,right in intervals:
     openings.append(outline(left,low,right,high))
     window(q,left,low,right,high,kind if right-left>.83 or kind in ('slider','e') else ('pair' if kind=='pair' else 'f'))
    if landingDoor or courtDoor:
     upper.append(dict(key=key,address=num,way=way,hinge=q(l+.055,y+.012,-.08),axis=[dx,dz]))
    elif c=='e':
     door=q(mid,fl,0);outside=q(mid,fl,1.15);hinge=q(l+.055,fl+.012,-.08);axis=[dx,dz]
    if c=='d' and sid not in (205,206) and not parking and not (sid==190 and facade):
     dep=1.18 if way!=42753187 else 1.61
     deck(q,max(.08,l-.36),min(w-.08,r+.36),y-.026,dep)
  field=Polygon(chart).difference(sh.union_all(openings))
  if (j==entry or (sid==158 and facade)) and w>.85:
   from matplotlib.textpath import TextPath
   from matplotlib.font_manager import FontProperties
   lettering=TextPath((0,0),num,size=.165,prop=FontProperties(family='DejaVu Sans',weight='bold'))
   mark=Polygon()
   for contour in lettering.to_polygons():mark=mark.symmetric_difference(Polygon(contour).buffer(0))
   for anchor in [.17,w-.62,w*.49]:
    if field.contains(outline(anchor,fl+1.48,anchor+.49,fl+1.71)):
     for glyph in polygons(mark):
      sheet('IV2_DarkBronze',glyph,lambda x,h:q(anchor+x,fl+1.52+h,.043),True)
      for a,b in ring(glyph):
       face('IV2_DarkBronze',*[q(anchor+p[0],fl+1.52+p[1],d1) for p,d1 in [(a,0),(b,0),(b,.043),(a,.043)]])
     break
  sheet(wall,field,lambda x,y:q(x,y,0),True)
  sheet('Interior',field,lambda x,y:q(x,y,-.16))
  # The base course stops at the opening, avoiding a raised entry strip.
  for h in [fl+3*i-.14 for i in range(1,floors)]:
   if sid in (160,164,158,193):continue
   sweep(trim,lambda t,b,d:q(t,h+b,d),[(0,.002),(0,.029),(.014,.046),(.124,.046),(.145,.026),(.15,.002)],w)
  # Shaped apron and sill below the glazed opening, returning into the jambs.
  for aperture in openings:
   left,base,right,head=aperture.bounds
   if (base-fl+.00001)%3<.03:continue
   sweep(trim,lambda t,b,d:q(left-.035+t,base+b,d),
    [(0,-.021),(.014,.044),(.006,.103),(-.026,.113),(-.041,.081),(-.034,.068),(-.059,.039),(-.059,.001)],right-left+.07)
  if j==entry:
   # Cast reveal above the portal, a bronze backplate and turned lamp hood.
   mid=w*(code.index('e')+.5)/len(code) if 'e' in code else w*.5
   if not parking:
    sweep(trim,lambda t,b,d:q(mid-.78+t,fl+2.35+b,d),
      [(.001,.001),(.001,.253),(-.016,.278),(-.01,.31),(.085,.304),(.143,.001)],1.56)
   at=mid-.806
   if at>.16:
    def lamp(k,j):
     radius,y=[(.119,.004),(.121,.021),(.09,.033),(.084,.04),(.08,.069),(.068,.086),(.001,.105)][k]
     theta=j*math.pi/9
     return q(at+radius*math.cos(theta),fl+1.93+radius*math.sin(theta),y)
    for i in range(6):
     for j1 in range(18):face('IV2_DarkBronze' if i<4 else 'Porcelain',lamp(i,j1),lamp(i+1,j1),lamp(i+1,j1+1),lamp(i,j1+1))
  if key=='DP' and south and dx<-.88 and not ocean and not rear:
   # Individual ocean-side weather hoods with a hemmed drip and stepped return.
   for aperture in openings:
    l,b,r,h=aperture.bounds
    if r-l<1.28:continue
    projection=min(.41,.12+.11*(r-l))
    sweep('IV70 flashing',lambda t,d,h1:q(l-.055+t,h+.086+h1,d),
          [(0,.075),(projection,.012),(projection,-.026),(projection-.014,-.032),(projection-.026,0),(0,.045)],r-l+.11,caps=True)
  if sid in (193,189,172):
   for h in np.arange(fl+.105,cap(*u)+2,.152):
    for line in sh.get_parts(LineString([(.01,h),(w-.01,h)]).intersection(field)):
     l,_,r,_=line.bounds
     if r-l>.05:sweep(wall,lambda t,b,d:q(l+t,h+b,d),[(-.031,.001),(-.031,.017),(-.024,.017),(.026,.001)],r-l)
  if sid in (186,187) and abs(dx)>.88:
   for x in np.arange(.15,w-.07,.39):
    for line in sh.get_parts(LineString([(x,fl+.16),(x,cap(*u)+2)]).intersection(field)):
     _,lo,_,hi=line.bounds
     if hi-lo>.12:sweep(wall,lambda t,b,d:q(x+b,lo+t,d),[(-.022,.001),(-.018,.031),(.018,.031),(.022,.001)],hi-lo)
 # Split the surveyed roof outline at its ridge, with a recessed soffit and drip return.
 eave=poly.buffer(.63 if sid in (160,164) else .41 if sid in (199,200,201,202,203,204,205,206) else .24 if way not in (42753182,42753183,584113786,584113787) else .05,join_style='mitre')
 for l,r in zip([sectionMin-2,*ridges],[*ridges,sectionMax+2]):
  half=eave.intersection(outline(x0-2,l,x1+2,r) if sectionAxis else outline(l,z0-2,r,z1+2))
  top(roof,half,lambda x,z:cap(x,z)+.155)
  top('IV70 soffit',half,cap,False)
 for u,v in ring(orient(eave)):
  pts=[u,v]
  for crease in (ridges if v[sectionAxis]<u[sectionAxis] else ridges[::-1]):
   if min(u[sectionAxis],v[sectionAxis])<crease<max(u[sectionAxis],v[sectionAxis]):pts.insert(1,u+(v-u)*(crease-u[sectionAxis])/(v[sectionAxis]-u[sectionAxis]))
  for a1,b1 in zip(pts,pts[1:]):
   def rf(t,h,d):
    pt=a1+t*(b1-a1);delta=(b1-a1)/np.linalg.norm(b1-a1)
    return pt[0]+d*delta[1],cap(*pt)+h,pt[1]-d*delta[0]
   sweep('IV2_DarkBronze' if sid==160 else trim,rf,[(0,0),(.12,0),(.158,.031),(.171,.027),(.17,-.027),(-.008,-.027)],1)
 assert door is not None
 lots.append((poly,door,outside,south))
 meta.append(dict(way=way,street=street,key=key,levels=floors,address=num,door=list(door),hinge=hinge,axis=axis,stair=[sx,sz],pitch=rise,profile=profile,roofSample=peakHeight,reference='survey only',rooms='inferred'))
for way,plan in plans.items():building(way,plan)

# The surveyed centreline continues beyond the old cul-de-sac cap.
road=project(geo(by[50978848]))[::-1]
def center(x):return np.interp(x,road[:,0],road[:,1])
def line_at(x,side,width):return center(x)+side*width*1.016
paths=[];cuts=[];links=[]
# Wider shared parking court photographed across the 6521 facade.
paths.append(Polygon([(350.1,86.1),(352.9,84.1),(359.6,84.17),(361.1,85.6),(361.3,94.1),(349.55,94.1)]))
cuts.append((356.8,1,3.34))
for b in by.values():
 tags=b.get('tags',{})
 if tags.get('highway') not in ('service','footway','cycleway'):continue
 xy=project(geo(b))
 if not any(246<x<446 and abs(z-center(x))<1 for x,z in xy):continue
 width=1.06 if tags['highway']=='footway' else 1.65 if tags['highway']=='cycleway' else 2.09
 links.append(dict(way=b['id'],width=width))
 paths.append(LineString(xy).buffer(width,quad_segs=6))
 for v,w in [(xy[0],xy[1]),(xy[-1],xy[-2])]:
  if abs(v[1]-center(v[0]))<1:cuts.append((v[0],1 if w[1]>v[1] else -1,width))
for poly,door,outside,south in lots:
 x,y,z=outside
 dest=(x,line_at(x,1 if south else -1,5.28))
 path=LineString([(door[0],door[2]),(x,z),dest])
 if any(path.intersects(p.buffer(-.01)) for p,*_ in lots):
  # Route shared-wing passages around the adjacent surveyed building.
  routes=[]
  for via in [poly.bounds[0]-1.05,poly.bounds[2]+1.05,x-1.7,x+1.7]:
   route=LineString([(door[0],door[2]),(x,z),(via,z),(via,line_at(via,1 if south else -1,5.28))])
   if not any(route.intersects(p.buffer(-.01)) for p,*_ in lots):routes.append(route)
  if routes:path=min(routes,key=lambda v:v.length)
 paths.append(path.buffer(.81,quad_segs=5))
exec(Path('scripts/dp_access.py').read_text(encoding='utf-8-sig'))
# Retain mapped tree locations only in open planting beds.
trees=[]
for obj in o:
 if obj['type']!='node' or obj.get('tags',{}).get('natural')!='tree':continue
 x,z=project(np.array([[obj['lon'],obj['lat']]]))[0]
 if not(244<x<445 and 27<z<130 and abs(z-center(x))>6.66):continue
 pt=Point(x,z)
 if not any(v.distance(pt)<.54 for v in paths) and not any(v.distance(pt)<2.8 for v,*_ in lots):
  trees.append([x,z,float(np.clip((sample(np.array([x]),np.array([z]),'surface')[0]-sample(np.array([x]),np.array([z]))[0])/8,.73,1.7))])
# Salt-tolerant architectural planting. Each curled blade has a midrib,
# two widening shoulders and a recurved distal tip. Reject paths and jambs.
rng=np.random.default_rng(6518)
owner='East foliage'
def rosette(x,z,size):
 for j in range(19):
  angle=j*2.399963
  lift=(.39+.55*j/19)*size
  spread=(.66-.48*j/19)*size
  mat=['Sage','Lime tip','New leaf','Salt sage'][j%4]
  def blade(i,k):
   u=i/7
   az=angle+u*.18
   r=spread*(u+.15*u*u)
   w=k*.087*size*(.36+.64*math.sin(math.pi*u))*(1-u**5)
   return x+r*math.sin(az)+w*math.cos(az),-.394+lift*(1.59*u-.78*u*u)-abs(w)*.47,z+r*math.cos(az)-w*math.sin(az)
  for i in range(7):
   for k in [-1,0]:face(mat,blade(i,k),blade(i+1,k),blade(i+1,k+1),blade(i,k+1))
for poly,door,outside,south in lots:
 x0,z0,x1,z1=poly.bounds
 for frac in [.11,.25,.69,.89]:
  x=x0+(x1-x0)*frac
  section1=LineString([(x,z0-1),(x,z1+1)]).intersection(poly)
  if section1.is_empty:continue
  z=section1.bounds[1]-.82 if south else section1.bounds[3]+.82
  if abs(z-center(x))<6.6 or any(p.distance(Point(x,z))<.97 for p in paths):continue
  for h1 in range(3):
   rosette(x+.36*(h1-1),z+(-1 if south else 1)*rng.uniform(0,.49),rng.uniform(.57,1.12))
owner='Del Playa east' 
stations=np.linspace(257,448,765)
def strip(xs,f,g):
 return Polygon([(x,f(x)) for x in xs]+[(x,g(x)) for x in xs[::-1]])
reserve=strip(np.linspace(232,449.46,219),lambda x:line_at(x,-1,5.76),lambda x:line_at(x,1,5.76))
access=sh.union_all(paths).difference(reserve).difference(sh.union_all([p for p,*_ in lots])).simplify(.006)
pour(access)
def section(x,side):
 fall=min([max(0,min(1,(abs(x-q)-w)/1.11)) for q,s,w in cuts if s==side]+[1])
 t=fall*fall*(3-2*fall)
 sill=-.444+.124*t
 def point(d,y):return (x,y,line_at(x,side,d))
 grooved=.004 if int(round((x-257)*4))%7==0 else 0
 return [point(d,y) for d,y in [(0,-.479),(3.81,-.514),(4.19,-.47),(4.208,sill-.022),(4.23,sill),(4.4,sill+.002),(4.41,sill-.002-grooved),(4.425,sill+.003-grooved),(5.76,-.317-grooved),(5.76,-.58)]]
for side in [-1,1]:
 prev=section(stations[0],side)
 for x in stations[1:]:
  cur=section(x,side)
  for j,mat in enumerate(['6570 asphalt','Drain pan','6570 rolled','6570 rolled','6570 rolled','Ash','6570 broom','6570 broom','6570 rolled']):
   strippts=[prev[j],cur[j],cur[j+1],prev[j+1]]
   face(mat,*(strippts[::-1] if side==1 else strippts))
  prev=cur
# Grade and escarpment. Connect to original transect at 282 m. Use the
# ground grid to find the landward break and reserve the surveyed foundations.
xs=np.linspace(282,456,175)
def shore(x):
 z=np.arange(104,185,.5)
 ground=sample(np.full_like(z,x),z)
 candidates=z[ground<np.nanmedian(ground[:5])-1.75]
 bank=candidates[0] if len(candidates) else 110+.27*(x-282)
 clearance=max([p.bounds[3]+2.5 for p,*_ in lots if p.bounds[0]-1<x<p.bounds[2]+1]+[109])
 return max(bank,clearance)
coast=np.array([shore(x) for x in xs])
coast=np.convolve(np.pad(coast,3,mode='edge'),np.ones(7)/7,mode='valid')
coast[:9]=np.linspace(110.37,coast[8],9)
for i,x in enumerate(xs):
 coast[i]=max(coast[i],max([p.bounds[3]+1.9 for p,*_ in lots if p.bounds[0]-1<x<p.bounds[2]+1]+[110.37]))
coast[(xs>=348)&(xs<=363)]=np.maximum(132.3,coast[(xs>=348)&(xs<=363)])
owner='Campus bluff'
# 6521-00 aerial. Irregular bare scarps between mats of trailing vegetation.
# Separate profiles for slope retreat, plant extent and the toe of the bank.
coast_stream=np.random.default_rng(652100)
def rough_line(scale):
 knots=np.arange(279,468,scale);values=coast_stream.uniform(-1,1,len(knots))
 return lambda x:float(np.interp(x,knots,values))
scar,ledge,fault,matEdge,matFold,runout=[rough_line(step) for step in (6.4,1.43,.39,3.4,.86,4.28)]
def transect(x,z):
 r=(.84*runout(x)+.21*ledge(x)+.08*fault(x))*min(1,(x-282)/5)
 return [(x,y,z+d) for d,y in [(0,-.38),(.35,-.69),(.88+r*.16,-1.79),(1.51+r*.23,-3.5), (1.5+r*.37,-4.06),(2.3+r*.46,-5.68),(2.72+r*.51,-6.11),(3.87+r*.55,-8.31),(5.9+r,-10.09),(8+r,-10.24),(17+r,-10.66),(26.6+r,-11.42),(39,-12.3)]]
# Keep all original profile vertices and sample intervening ledges and
# fractures in the continuous along-shore frame. Top and toe stay welded.
def escarpment(x,z):
 base=np.array(transect(x,z))
 band=[]
 for k in range(12):
  for f in np.arange(4 if k<8 else 1)/(4 if k<8 else 1):
   point=base[k]*(1-f)+base[k+1]*f
   depth=-point[1]
   if k<8:
    exposure=min(1,(x-282)/3,depth-.38,(10.09-depth)*2)
    strata=np.sin(depth*5.6+.61*np.sin(x*.37))
    tx=x+.14*depth+.31*scar(x)*depth
    joints=ledge(tx)+.36*fault(tx)
    retreat=.49*scar(x)+.31*joints+.091*strata-.31*max(0,joints-.46)**2
    point[2]+=max(0,exposure)*retreat
    point[1]+=.115*max(0,exposure)*math.sin(x*.89+depth*.76)+.041*max(0,exposure)*fault(x+.57*depth)
   band.append(point)
 return band+[base[-1]]
pr=escarpment(282,110.37)
for x in np.linspace(282,456,697)[1:]:
 cur=escarpment(x,np.interp(x,xs,coast))
 for k in range(36):
  if k<32:
   # Keep the exposed stone continuous. Vegetation is separate from
   # the bank and hangs from individual joints, never tinted wall quads.
   m='Siltstone'
   coverDepth=10.3+9.2*matEdge(x+.08*k)+3.9*matFold(x+.06*k)+2.4*fault(x+.04*k)
   if k+.1<coverDepth and coast_stream.random()<.44:
    owner='Bluff groundcover'
    stem=cur[k]+(pr[k]-cur[k])*coast_stream.random()
    side=coast_stream.choice([-1.,1.])
    width=coast_stream.uniform(.091,.232)
    drop=coast_stream.uniform(.29,.73)
    # Folded trailing shoot with an offset spine and a turned tip.
    ridge=stem+np.array([.05*side,-drop*.36,.24])
    tip=stem+np.array([.16*side,-drop,.29])
    tint=coast_stream.choice(['Cypress green','Salt sage','New leaf','Sage'],p=[.34,.12,.25,.29])
    for wing in [-1,1]:
     edge=stem+np.array([width*wing,-drop*.49,.16])
     face(tint,*([edge,stem,ridge,tip] if wing>0 else [edge,tip,ridge,stem]))
    owner='Campus bluff'
  else:m='Sand' if k<34 else 'Damp'
  face(m,pr[k],pr[k+1],cur[k+1],cur[k])
 pr=cur
# Continuous seaward timber screen visible in 6521-00. Each stave follows the
# next station so there is no overlap or large butt gap on changes of heading.
owner='Del Playa beach revetment'
def revetment(x):
 z=np.interp(x,xs,coast)
 base=transect(x,z)[9]
 return np.array([x,base[2]+.27])
for x in np.arange(282.4,455.8,.171):
 u=revetment(x);delta=revetment(x+.171)-u
 normal=np.array([-delta[1],delta[0]])/np.linalg.norm(delta)
 h=1.23+.11*fault(x)+coast_stream.uniform(-.096,.096)
 def stave(t,s,d):
  p=u+delta*s+normal*(d+t*.014)
  return p[0],-10.39+t,p[1]
 sweep('Weathered',stave,[(.025,-.042),(.958,-.042),(.977,.003),(.83,.046),(.37,.056),(.024,.044)],h,caps=True)
owner='Bluff groundcover'
# Interlock ragged lobes at the top of the slope. Keep deck access clear.
for x in np.arange(283,443,.32):
 z=np.interp(x,xs,coast)
 breadth=.81+1.08*(1+matEdge(x))+.46*matFold(x)
 clearance=min([z-p.bounds[3]-2.19 for p,*_ in lots if p.bounds[0]-.58<x<p.bounds[2]+.58]+[4.8])
 breadth=min(breadth,clearance)
 if breadth<.32:continue
 for c in range(3):
  zc=z-coast_stream.uniform(.06,breadth)
  size=coast_stream.uniform(.095,.36)
  angle=coast_stream.uniform(0,6.28)
  for j in range(4):
   az=angle+j*2.4
   def leafpt(f,w,h):
    return (x+size*(math.sin(az)*f+math.cos(az)*w),-.394+size*h,
            zc+size*(math.cos(az)*f-math.sin(az)*w))
   mat='Salt sage' if c==0 else 'Sage' if j%3==0 else 'New leaf'
   stem=leafpt(0,0,0);tip=leafpt(.94,0,.25+.13*j);fold=leafpt(.53,0,.45+.078*j)
   for direction in [-1,1]:
    edge=leafpt(.51,direction*.183,.29+.084*j)
    face(mat,*([edge,stem,fold,tip] if direction>0 else [edge,tip,fold,stem]))
for suffix,schedule in inland.items():building(42753000+suffix,schedule)
walk=campus_roads()
exec(Path('scripts/dp_landscape.py').read_text(encoding='utf-8-sig'))
exec(Path('scripts/dp_furnishings.py').read_text(encoding='utf-8-sig'))
owner='Sabado courtyard planting'
# Keep the low courtyard screen clear of the central entrance path.
for x0,x1 in [(405.76,408.17),(410.26,412.76)]:
 for h in [-.21,.47]:
  sweep('Ash deck',lambda t,d,b:(x0+t,h+b,-52.2+d),[(-.024,0),(-.024,.08),(.018,.08),(.024,.073),(.024,0)],x1-x0,caps=True)
 for x in np.arange(x0,x1-.06,.134):
  sweep('Surf white',lambda t,u,d:(x+u,-.345+t,-52.24+d),[(0,0),(.006,-.005),(.121,-.005),(.128,0),(.128,.021),(0,.021)],.926,caps=True)
for pos in np.linspace(-48.6,-45.7,7):rosette(411.58,pos,.74)
for pos in np.linspace(1.9,5.5,9):rosette(379.43,pos,1.21)
for x,z,h in trees:
 if x>300 and abs(z-center(x))>8 and (int(x*7)%3==0):
  rosette(x+.36,z+.22,.75);rosette(x-.23,z-.38,.61)
top('Bedrock',outline(443.63,20.06,447.62,23.51),-.373)
for i,(x,z) in enumerate([(447.24,23.04),(447.06,22.96),(444.08,20.53),(444.47,20.76)]):
 rings=[]
 for k,(r,h) in enumerate([(1,-.394),(.95,-.285),(.68,-.172),(.35,-.131),(.01,-.112)]):
  row=[(x+r*.245*math.cos(a)*(1+.17*math.sin(3*a+i)),h+.024*math.cos(a+i)*r,z+r*.173*math.sin(a)) for a in np.arange(9)*2*math.pi/9]
  if k:
   for j in range(9):face('Siltstone',rings[-1][j-1],row[j-1],row[j],rings[-1][j])
  rings.append(row)
for x,z,scale in [(408.46,-44.7,1.21),(409.23,-45.74,1.11),(409.76,-44.31,1.22),(408.81,-43.23,.93),(408.22,-46.32,.8),(410.18,-45.23,.83)]:
 rosette(x,z,scale)
# Tie the road to the surveyed terminus and the campus terrain beyond.
owner='Del Playa east'
endZ=center(448)
for d0,d1,h0,h1,m in [(0,.105,-.479,-.43,'Drain pan'),(.105,.195,-.43,-.323,'6570 rolled'),
                        (.195,.26,-.323,-.317,'6570 rolled'),(.26,1.4,-.317,-.317,'6570 broom'),(1.4,1.45,-.317,-.38,'6570 rolled')]:
 face(m,(448+d0,h0,endZ-5.76),(448+d0,h0,endZ+5.76),(448+d1,h1,endZ+5.76),(448+d1,h1,endZ-5.76))
# Bridge the edge of the street reserve to the mapped east cycleway.
campusLink=LineString(project(geo(by[1192221642]))).buffer(1.52,quad_segs=5).intersection(outline(449.45,88,456,96))
top('Chip seal',campusLink,-.38)
owner='Campus bluff'
# Anchor the seam to the built district and retain measured relative elevation.
gx,gz=np.meshgrid(np.arange(456,610,2.),np.arange(-76,142,2.))
terrain=sample(gx.ravel(),gz.ravel()).reshape(gx.shape)
ground=-.38+np.clip(terrain-terrain[:,:1],-4,2)*np.minimum(1,(gx-456)/12)
owner='Ocean Road campus'
exec(Path('scripts/ocean_road.py').read_text(encoding='utf-8-sig'))
owner='Campus bluff'
# Only isolated tall returns outside mapped structures and pavement qualify.
exclusions=[]
for obj in by.values():
 tags=obj.get('tags',{})
 if not ('highway' in tags or 'building' in tags):continue
 pts=project(geo(obj))
 if len(pts)<2 or pts[:,0].max()<451 or pts[:,0].min()>613:continue
 exclusions.append(Polygon(pts).buffer(2) if 'building' in tags and len(pts)>3 else LineString(pts).buffer(4))
exclude=sh.union_all(exclusions)
canopy=sample(gx.ravel(),gz.ravel(),'surface').reshape(gx.shape)-terrain
context=[]
for j,i in zip(*np.unravel_index(np.argsort(-canopy,axis=None),gx.shape)):
 x,z,h=gx[j,i],gz[j,i],canopy[j,i]
 if h<8 or len(context)>=56:break
 if x<460 or x>594 or z>136 or z< -70 or exclude.contains(Point(x,z)):continue
 if all(math.hypot(x-a,z-c)>8.5 for a,b,c,s in context):
  context.append((x,ground[j,i],z,min(h/7.55,1.85)))
with open('src/scene/isla_vista/east_canopy.inl','w') as f:
 for item in context:print('        {'+', '.join(f'{v:.5f}f' for v in item)+'},',file=f)
land=Polygon([(282,8),(456,8),*zip(xs[::-1],coast[::-1])])
top('Dune grass',land.union(outline(257,47,282,82)).difference(reserve).difference(walk).difference(campusLink),-.38)
# Concrete footing below the two raised curb faces spans the vertical returns.
for side in [-1,1]:
 top('6570 rolled',strip(stations,lambda x:line_at(x,side,4.17),lambda x:line_at(x,side,4.41)),-.483)
top('Concrete',land.intersection(reserve),-.58)
# Underlay from the old street grade to the land boundary.
top('Concrete',reserve.intersection(outline(257,45,282,94)),-.59)
for x in np.arange(282,456,2):
 for z in np.arange(126,782,4):
  if z<np.interp(x,xs,coast)+15:continue
  face('Pacific water',(x,-11.06,z),(x,-11.06,z+4),(x+2,-11.06,z+4),(x+2,-11.06,z))
# The original export has coincident coordinates at seams. Store triangle
# positions only; runtime builds stable tangent frames using world metres.
def trim_gallery():
 # Trim the gallery top to the oblique timber landing.
 key='ST 6511 way 42753158'
 def surface(t):return Polygon([(p[0],p[2]) for p in t])
 def at_top(t):return all(abs(p[1]-2.792)<1.e-6 for p in t)
 landing=sh.union_all([surface(t) for t in parts[key,'Ash deck'] if at_top(t)])
 kept=[]
 for t in parts[key,'Concrete']:
  if not at_top(t) or not landing.intersects(surface(t)):
   kept.append(t);continue
  for piece in polygons(surface(t).difference(landing)):
   for tri in sh.get_parts(sh.constrained_delaunay_triangles(piece)):
    kept.append(tuple((x,2.792,z) for x,z in list(orient(tri).exterior.coords)[:3][::-1]))
 parts[key,'Concrete']=kept
trim_gallery()
def bake():
 from district_evidence import attach_evidence
 attach_evidence(meta)
 records=[]
 for (key,mat),tris in parts.items():
  v=np.array(tris,'<f4')
  assert np.isfinite(v).all()
  v=v[np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)>1e-8]
  if key=='Ocean Road campus':
   # A make_valid intersection may introduce sub-ULP vertices whose
   # XZ collapse leaves a vertical sliver in an otherwise single-valued bed.
   e=v[:,1:].astype('f8')-v[:,:1]
   v=v[np.cross(e[:,0],e[:,1])[:,1]!=0.]
  if not len(v):continue
  if mat=='IV2_DarkBronze' or key=='Bluff groundcover':
   # Shared gallery end standards can coincide. Only weld within a material
   # and owner and require the folded succulent faces to be distinct.
   corners=np.ascontiguousarray(v).view('V12').reshape(-1,3)
   stamp=np.sort(corners,axis=1).view('V36').ravel()
   _,first=np.unique(stamp,return_index=True)
   if key=='Bluff groundcover' and len(first)!=len(v):raise ValueError('folded leaf overlap')
   v=v[np.sort(first)]
  records.append((key,mat,v))
 from manzanita import halls
 records.extend(halls(by,project,geo,gx,gz,ground,sample))
 covered=0.
 for key,mat,v in records:
  if key!='Ocean Road campus':continue
  e=v[:,1:].astype('f8')-v[:,:1]
  ny=np.cross(e[:,0],e[:,1])[:,1]
  if np.any(ny<0):raise ValueError((mat,'inverted campus triangles'))
  covered+=ny.sum()*.5
 if abs(covered-152*216)>.02:raise ValueError(('campus coverage',covered))
 target=a/'del_playa_east.ivm'
 with target.with_suffix('.tmp').open('wb') as f:
  f.write(struct.pack('<4sI',b'IVE4',len(records)))
  for key,mat,v in records:
   f.write(struct.pack('<48s48sI',key.encode(),mat.encode(),len(v)));f.write(v.tobytes())
  f.write(struct.pack('<II',len(meta)+len(upper)+len(balconies),len(trees)))
  for b in meta+upper+balconies:
   code=b['key']+b['address']
   if 'width' in b:code+=f"S{round(b['width']*1000):04d}"
   assert len(code)<=11
   f.write(struct.pack('<12s5f',code.encode(),*b['hinge'],*b['axis']))
  for tree in trees:f.write(struct.pack('<3f',*tree))
  f.write(struct.pack('<I',len(lamps)))
  for lamp in lamps:f.write(struct.pack('<3f',*lamp))
  manifest=json.dumps(dict(credit='OpenStreetMap contributors, ODbL, https://www.openstreetmap.org/copyright',streetWay=50978848,source='isla-63 survey, site.json local axes, surface-grid.npz; unphotographed features inferred',wings=meta,upperEntries=upper,sliders=balconies,trees=trees,lamps=lamps,access=links,shore=coast.tolist()),indent=1)
 if len(records)>2048 or sum(len(v) for _,_,v in records)>1920000 or max(len(v) for _,_,v in records)>300000:
  raise ValueError("District exceeds the Studio mesh reader limits")
 sidecar=a/'del_playa_east.json'
 sidecar.with_suffix('.json.tmp').write_text(manifest)
 # A watcher may be holding the old asset open during a concurrent read.
 import time
 for attempt in range(81):
  try:
   target.with_suffix('.tmp').replace(target)
   break
  except PermissionError:
   if attempt==80:raise
   time.sleep(.25)
 sidecar.with_suffix('.json.tmp').replace(sidecar)
 print(len(meta),'wings',len(lamps),'lights',len(records),'groups',sum(len(v) for _,_,v in records),'triangles',len(links),'links')
bake()
with open('src/editor/east_lots.inl','w') as f:
 for p,*_ in lots:
  print('            {'+', '.join(f'{v:.3f}f' for v in p.bounds)+'},',file=f)
