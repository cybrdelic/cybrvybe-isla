"""Geometric revision of the street envelope, modeled in local construction coordinates."""
from pathlib import Path
src=Path(__file__).with_name('survey6570.py').read_text('utf8')
exec(src.split('def ink(')[0].replace('Courtyard 6570.blend','6570 Survey Source.blend'))
from mathutils import noise
t0=Path('src/porch.py').read_text('utf8')
exec(t0[t0.index('def line('):t0.index('def S(')])
from mathutils.bvhtree import BVHTree
import collections
out=engine/'renders/6570/fabric'
out.mkdir(exist_ok=True)
for tag,a,c,r,w in [('shell','e39a61','f3bc84',.77,.0012),('soffit','dbd3bb','f9f7ee',.66,.00052),('primer','b9b19c','ded9c6',.76,.00076),('satin','e9e4d7','f8faf4',.43,.00026),('return','b07447','da9868',.85,.0012),('chalk','e2dbce','f6f3eb',.66,.00056),('oak','78452d','ac8055',.64,.00099),('flashing','b3b0a4','ede8de',.37,.00014),('gasket','181714','383531',.59,.00014),('track','555654','97968e',.31,.00006),('linen','d9d5c6','ebe9dc',.78,.00032),('stop','a9a092','d8ccba',.56,.00054),('shade','848c8b','dacdbf',.63,.00015)]:
 mat('IV70 '+tag,a,c,6.3,r,w,.82 if tag in ('track','flashing') else 0.)
# Retain the return walls, kitchen, roof, rear rooms and the rest of the block.
# Drop entire connected parts for joinery. Never cut the face of a retained object.
for ob in list(s.objects):
 if ob.name.startswith('6570 / custom masonry') and 'Render / Tangerine' in [sl.material.name for sl in ob.material_slots] or ob.name=='Joinery / 6570':
  bm=bmesh.new();bm.from_mesh(ob.data)
  removing=[]
  for f in bm.faces:
   x,y,z=local(f.calc_center_median())
   if .95<y<1.16 and 8.6<x<12.83 and z<2.42:
    removing.append(f);continue
   Y=3.10 if x<10.5 else 0.
   if y>Y+.265 or y<Y-2.42:continue
   if max(local(v.co)[1]for v in f.verts)>Y+.269:continue
   k=ob.material_slots[f.material_index].material.name
   if z>5.66 and k=='Enamel' and y<Y-.22:continue
   if k in ('Slate','Shake','Walnut'):continue
   removing.append(f)
  print('Retire',ob.name,len(removing),'of',len(bm.faces),flush=True)
  bmesh.ops.delete(bm,geom=removing,context='FACES')
  for v in bm.verts:
   x,y,z=local(v.co)
   dy=y-(3.1 if x<10.5 else 0)
   if -.004<dy<.008:v.co+=YH*(.009-dy)
  if ob.library:
   new=ob.copy();s.collection.objects.link(new);free(ob);ob=new
  ob.data=ob.data.copy();bm.to_mesh(ob.data);bm.free();ob.data.update()
# Cut the roof skin and supporting fascia to the actual chase outline.
for label in ('6570 / Cedar apron','6570 / custom masonry.001'):
 ob=s.objects[label];bm=bmesh.new();bm.from_mesh(ob.data)
 for left,right,y in [(3.38,4.79,3.1),(16.648,18.093,0)]:
  def apron(f):
   x0,y0,z0=local(f.calc_center_median())
   return z0>5.80 and (label.endswith('apron') or (y0<y-.08 and y0>y-1.18 and ob.material_slots[f.material_index].material.name=='Enamel'))
  for cut in (left-.001,right+.001):
   fs=[f for f in bm.faces if apron(f)]
   edges={e for f in fs for e in f.edges}
   bmesh.ops.bisect_plane(bm,geom=fs+list(edges)+list({v for e in edges for v in e.verts}),dist=.000005,plane_co=at(cut,0,0),plane_no=XH)
  inside=[f for f in bm.faces if apron(f) and left-.00099<local(f.calc_center_median())[0]<right+.00099]
  bmesh.ops.delete(bm,geom=inside,context='FACES')
 bm.to_mesh(ob.data);bm.free();ob.data.update()
# Articulated sections. Each length follows a fabrication profile rather than a solid proxy.
objects=[]
def finish(su):
 ob=su.bake()
 if ob:
  if 'Float coat' in ob.name:
   bm=bmesh.new();bm.from_mesh(ob.data)
   bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000018)
   bm.to_mesh(ob.data);bm.free();ob.data.update()
  objects.append(ob)
def start(name):return batch('6570 | '+name)
def profile(su,m,pts,sections,closed=True,caps=True):
 su.loft(m,[[at(*fn(u,v)) for u,v in sections]for fn in pts],closed,caps)
def horiz(su,m,a,b,y,z,path):
 profile(su,m,[lambda u,v,x=x:(x,y+u,z+v) for x in (a,b)],path)
def vertical(su,m,x,y,a,b,path):
 profile(su,m,[lambda u,v,z=z:(x+u,y+v,z)for z in (a,b)],path)
def soft(w,h,r):
 # Rolled timber arris, including mill scale corner radii
 return [(u*(w/2-r)+r*cos(t+i*pi/6),v*(h/2-r)+r*sin(t+i*pi/6))for u,v,t in [(1,1,0),(-1,1,pi/2),(-1,-1,pi),(1,-1,pi*1.5)]for i in range(4)]
def panel(su,m,x0,x1,y,z0,z1):
 # An uninterrupted floated surface with real relief. The edge band has zero displacement.
 if min(x1-x0,z1-z0)<.0001:return
 nx=max(2,math.ceil((x1-x0)/.022));nz=max(2,math.ceil((z1-z0)/.022))
 rows=[]
 for i in range(nx+1):
  x=x0+i*(x1-x0)/nx
  row=[]
  for j in range(nz+1):
   z=z0+j*(z1-z0)/nz
   d=0.
   if 0<i<nx and 0<j<nz:
    d=.00345*noise.noise((x*2.83,9.4,z*3.76))+.00235*noise.noise((x*21,2.19,z*24))+.00094*noise.noise((x*73,1.7,z*89))
   row.append(at(x,y+d,z))
  rows.append(row)
 su.loft(m,rows,False,False,True)
def ring(su,m,a,b,y,low,high,section):
 # Mitred reveal or sash, including the weather stop on the outboard edge.
 rows=[]
 for d,p in section:
  rows.append([at(x,y+p,z)for x,z in [(a+d,low+d),(b-d,low+d),(b-d,high-d),(a+d,high-d)]])
 su.loft(m,rows+[rows[0]],True)
def screw(su,x,y,z,r):
 # Countersunk flange with a recessed hex drive. Positive y points into the wall.
 rows=[]
 for rad,d in [(1,0),(.998,-.0014),(.83,-.0023),(.44,-.00255),(.33,-.00226),(.31,-.00026)]:
  rows.append([at(x+r*rad*cos(a),y+d,z+r*rad*sin(a))for a in [k*pi/3 for k in range(6)]])
 su.loft('IV70 track',rows,True,True,True)
def opening(a,b,y,low,high,slider,index):
 su=start('Sliding joinery '+str(index))
 # Flashing, water stop, interlocking sash extrusions, and glass all have disjoint sections.
 ring(su,'IV70 satin',a,b,y,low,high,[(.002,.002),(.002,.168),(.048,.168),(.048,.145),(.035,.14),(.035,.043),(.052,.04),(.052,.023),(.043,.013),(.024,.013),(.022,.002),(.018,-.008),(.008,-.008)])
 m=(a+b)/2
 for side,(l,r) in enumerate(((a+.054,m+.011),(m-.011,b-.054))):
  d=.047+side*.048
  ring(su,'IV70 chalk',l,r,y+d,low+.054,high-.054,[(0,.002),(.004,0),(.011,0),(.014,.003),(.042,.003),(.046,.006),(.046,.037),(.041,.04),(.0,.04)])
  ring(su,'IV70 gasket',l,r,y+d,low+.054,high-.054,[(.047,.011),(.052,.011),(.056,.015),(.056,.024),(.047,.024)])
  # 5 mm float glass. CCW looking from the room. Surface.loft reverses
  # the first cap, so air enters on the front and exits on the rear.
  su.loft('IV70 pane',[[at(x,y+d+p,z)for x,z in [(l+.057,low+.111),(l+.057,high-.111),(r-.057,high-.111),(r-.057,low+.111)]] for p in (.0165,.0215)],True,True)
  for x in (l+.022,r-.022):
   for z in (low+.077,high-.077):screw(su,x,y+d+.0026,z,.0037)
  if not slider:
   length=high-low-.214
   count=int(length/.038*(.87 if index in [4,0] else .68))
   for j in range(count):
    z=high-.119-j*.038
    section=[(-.014,-.0048),(-.009,-.001),(.004,.004),(.013,.006),(.014,.007),(.003,.005),(-.012,-.001)]
    horiz(su,'IV70 shade' if index%3==1 else 'IV70 linen',l+.012,r-.012,y+.195,z,section)
  else:
   rows=[]
   for j in range(14):
    q=j/13
    rows.append([at(l+.013+t*(r-l-.026),y+.235+.027*sin(38*t+.46*q)+.005*cos(66*t)+.004*sin(12*q),low+.09+(high-low-.176)*q+.008*sin(22*t)*(1-q))for t in np.linspace(0,1,84)])
   su.loft('IV70 linen' if index in [3,7] else 'IV70 shade',rows,False,False,True)
 if not slider:
  horiz(su,'IV70 flashing',a-.044,b+.044,y,low,[(-.104,-.013),(-.012,-.006),(-.006,-.009),(-.006,-.043),(-.085,-.052),(-.089,-.06),(-.096,-.06),(-.099,-.05),(-.11,-.048),(-.11,-.02)])
  horiz(su,'IV70 satin',a-.036,b+.036,y,high,[(-.006,.011),(-.049,.007),(-.054,.004),(-.059,.006),(-.057,.014),(-.015,.022),(-.013,.043),(-.006,.043)])
 else:
  x=m-.019
  # Cast recessed pull returns through its own mount points on the near stile.
  line(su,'IV70 track',[at(x,y+p,low+q)for p,q in [(.048,.907),(.023,.91),(.008,.93),(.004,.992),(.004,1.132),(.008,1.152),(.023,1.168),(.048,1.169)]],.0082,12)
 finish(su)
# Blade and facade form one continuous plan. Floor skins stop at the recessed edge.
def envelope(a,c,y,base,window,door,blade,idx):
 su=start('Float coat '+str(idx))
 for j in range(2):
  l=base+3.14*j
  bot=(.080 if not j else l-.041)
  top=l+3.095 if not j else base+5.856
  edges=sorted([(window[0],window[1],l+1.045,l+2.422,False),(door[0],door[1],l+.037,l+2.47,True)])
  last=a
  for k,(left,right,z0,z1,slider) in enumerate(edges):
   if left>last:
    panel(su,'IV70 shell',last,left,y,bot,top)
   z0=max(z0,bot+.001)
   panel(su,'IV70 shell',left+.00009,right-.00009,y,bot,z0)
   panel(su,'IV70 shell',left+.00009,right-.00009,y,z1,top)
   def lip(d,o):return [at(x,y+d,z) for x,z in [(left-o,z0-o),(right+o,z0-o),(right+o,z1+o),(left-o,z1+o)]]
   su.loft('IV70 return',[lip(.0001,0),lip(.177,0)],True)
   opening(left,right,y,z0,z1,slider,idx*4+j*2+k)
   last=right
  panel(su,'IV70 shell',last,c,y,bot,top)
 # Furred chase with rounded two-stage weather return and sheet-metal head.
 # Rear edge of the roof fascia returns into a separate folded soffit pan.
 for startX,endX in [(a,blade[0]-.001),(blade[1]+.001,c)]:
  horiz(su,'IV70 soffit',startX,endX,y,base+5.857,[(-.274,0),(-.019,0),(-.016,.002),(-.015,.004),(-.015,.028),(-.027,.028),(-.027,.013),(-.274,.013)])
 x0,x1=blade
 head=7.208 if idx else 7.052
 horiz(su,'IV70 flashing',x0-.0005,x1+.0005,y,head,[(-1.055,.002),(-.01,.002),(-.01,.018),(-1.011,.022),(-1.049,.019)])
 for xa,xb in [(x0+.014,x1-.014)]:
  panel(su,'IV70 shell',xa,xb,y-1.026,.08,head)
 for side,x in [(-1,x0),(1,x1)]:
  path=[(0,-.006),(0,-1.012)]+[(-side*(.014-.014*cos(t)),-1.012-.014*sin(t))for t in np.linspace(.26,pi/2,6)]
  z0=.08;z1=head
  profile(su,'IV70 shell',[lambda u,v,z=z:(x+u,y+v,z) for z in np.linspace(z0,z1,math.ceil((z1-z0)/.022)+1)],path,False,False)
 finish(su)
 return blade
pane=b.data.materials.new('IV70 pane');pane.use_nodes=True;mats[pane.name]=pane
bs=pane.node_tree.nodes.get('Principled BSDF')
for key,value in [('IOR',1.52),('Roughness',.025),('Transmission Weight',1.),('Base Color',(.976,.994,.99,1))]:bs.inputs[key].default_value=value
sections=[(0.,8.72,3.1,.042,(4.86,6.76),(1.07,3.12),(3.38,4.79),3.772),(12.78,21.79,0.,.112,(14.83,16.56),(18.43,20.04),(16.648,18.093),17.46)]
for idx,params in enumerate(sections):envelope(*params[:-1],idx)
exec(Path(__file__).with_name('balcony6570.py').read_text('utf8'))
