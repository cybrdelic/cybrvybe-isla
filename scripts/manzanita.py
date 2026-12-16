"""West Manzanita Village exteriors. OSM way outlines, surveyed DSM heights.
Window schedules, colours and roof details inferred from the Manzanita gallery
https://www.housing.ucsb.edu/housing-options/options-filter/manzanita-village
and https://conferences.ucsb.edu. No photographic textures.
"""
from collections import defaultdict
import numpy as np, shapely as sh
from shapely.geometry import Polygon,Point
from shapely.geometry.polygon import orient
from scipy.interpolate import RegularGridInterpolator

# Per-wing module, storeys, courtyard focus, facade finish and stair cladding
schedule={
221406715:(3.53,4,(524,91),'Render / Bone','Render / Lime'),
221406719:(3.38,3,(525,101),'Render / Sand dollar','Render / Cameo'),
221407232:(3.58,4,(516,91),'Render / White render','Render / Lime'),
221407234:(3.49,4,(550,91),'Render / Bone','Render / Sand dollar'),
221407228:(3.62,3,(534,104),'Render / White render','Render / Cameo')}
trim='IV70 flashing'
metal='IV2_DarkBronze'
def halls(by,project,geo,gx,gz,ground,sample):
 field=ground.copy()
 field[:,:2]=-.38
 terrain=RegularGridInterpolator((gz[:,0],gx[0]),field)
 for way,(pitch,n,focus,wall,clad) in schedule.items():
  label='UCSB '+by[way]['tags']['name']+' '+str(way)
  outline=orient(Polygon(project(geo(by[way]))).simplify(.035,preserve_topology=True))
  assert outline.is_valid
  ring=np.asarray(outline.exterior.coords)
  levels=terrain(ring[:,::-1])
  datum=np.median(levels)+.12
  lo=min(levels)-datum-.36
  xx,zz=np.mgrid[outline.bounds[0]:outline.bounds[2],outline.bounds[1]:outline.bounds[3]]
  mask=sh.contains_xy(outline.buffer(-1),xx,zz)
  xx,zz=xx[mask],zz[mask]
  h=sample(xx,zz,'surface')-sample(xx,zz)
  height=round(float(np.median(h)),2)
  assert 2.9<height/n<3.6
  rise=(height-.32)/n
  peak=h>height+2.6
  shaft=np.array([np.median(xx[peak]),np.median(zz[peak])]) if peak.sum()>5 else None
  parts=defaultdict(list)
  def face(m,*points):
   for i in range(1,len(points)-1):parts[m].append((points[0],points[i],points[i+1]))
  def cap(poly,m,fn,down=False):
   for tri in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
    pts=list(orient(tri).exterior.coords)[:3]
    face(m,*[(x,datum+fn(x,z),z) for x,z in (pts if down else pts[::-1])])
  def edges(poly):
   pts=np.asarray(poly.exterior.coords)
   return zip(pts,pts[1:])
  # Shallow folded roof with an overhanging hem and recessed soffit.
  axis=ring[1:]-ring[:-1]
  along=axis[np.argmax(np.linalg.norm(axis,axis=1))]
  along=along/np.linalg.norm(along)
  cross=np.array([-along[1],along[0]])
  lateral=ring@cross
  center=(lateral.min()+lateral.max())*.5
  slopePitch=min(.065,.43/max(1,(lateral.max()-lateral.min())*.5))
  roof=lambda x,z:height+.34-slopePitch*abs(x*cross[0]+z*cross[1]-center)
  eave=orient(outline.buffer(.52,join_style=2,mitre_limit=2))
  ridge=sh.LineString([cross*center-along*1200,cross*center+along*1200])
  from shapely.ops import split
  for slope in sh.get_parts(split(eave,ridge)):cap(slope,'Roof silver',roof)
  for slope in sh.get_parts(split(eave.difference(outline),ridge)):
   cap(slope,'IV70 soffit',lambda x,z:roof(x,z)-.155,True)
  for a,b in edges(eave):
   def edge(q,v):return q[0],roof(*q)+datum+v,q[1]
   face(trim,edge(a,0),edge(b,0),edge(b,-.155),edge(a,-.155))
  scores=[]
  for j,(a,b) in enumerate(edges(outline)):
   delta=b-a
   length=np.linalg.norm(delta)
   if length<8:continue
   normal=np.array([delta[1],-delta[0]])/length
   centerline=(a+b)/2
   score=(focus-centerline)@normal + length*.4
   scores.append((score,j))
  lobby=max(scores)[1]
  for j,(a,b) in enumerate(edges(outline)):
   length=np.linalg.norm(b-a)
   u=(b-a)/length
   outward=np.array([u[1],-u[0]])
   def point(x,y,d=0):
    q=a+x*u+d*outward
    return (q[0],datum+y,q[1])
   def panel(m,x0,x1,y0,y1,d=0):
    face(m,point(x0,y0,d),point(x0,y1,d),point(x1,y1,d),point(x1,y0,d))
   def link(m,one,two):
    for k in range(len(one)):
     face(m,one[k-1],one[k],two[k],two[k-1])
   def opening(x,y,w,h,entry,awning,bay):
    # Continuous masonry return, anodized mitres, shadow gasket and glazing.
    def rim(r,d):
     return [point(x+dx,y+dy,d) for dx,dy in [(-w/2+r,r),(-w/2+r,h-r),(w/2-r,h-r),(w/2-r,r)]]
    for m,r0,d0,r1,d1 in [(wall,0,0,0,-.132),(trim,0,-.132,.049,-.127),(metal,.049,-.127,.065,-.165)]:
     link(m,rim(r0,d0),rim(r1,d1))
    face('IV2_ClearGlass',*rim(.065,-.165))
    # Opaque lining behind the reveal avoids a sightline through an unbuilt room.
    face('Bay linen' if bay%3 else 'Slate',*rim(0,-.20))
    if w>1.05:
     count=max(2,round(w/.91))
     for k in range(1,count):
      cx=x+w*(k/count-.5)
      panel(trim,cx-.02,cx+.02,y+.06,y+h-.06,-.14)
     if not entry:panel(trim,x-w/2+.05,x+w/2-.05,y+.73*h,y+.73*h+.038,-.14)
    # Projecting folded sill with a sloped wash and a drip return.
    if not entry:
     for d0,h0,d1,h1 in [(-.13,.003,.087,-.024),(.087,-.024,.087,-.062),(.087,-.062,0,-.063)]:
      xl=x-.5*w;xr=x+.5*w
      face('Anodized white',point(xl,y+h0,d0),point(xl,y+h1,d1),point(xr,y+h1,d1),point(xr,y+h0,d0))
    if awning:
     # Cantilevered bent sheet with a folded drip and two triangular stays.
     def fold(at):
      return [point(at,y+h+v,d) for d,v in [(0,.115),(.54,.065),(.55,.006),(.526,.005)]]
     left,right=fold(x-w*.56),fold(x+w*.56)
     for k in range(3):face(trim,left[k],left[k+1],right[k+1],right[k])
     for dx in (-.46*w,.46*w):
      at=x+dx
      face(metal,point(at,y+h-.23),point(at,y+h+.095),point(at,y+h+.064,.47))
   # Floor edges and apertures share the same jamb/sill coordinates.
   bays=max(1,round(length/pitch))
   width=length/bays
   panel('Concrete',0,length,lo,0)
   for f in range(n):
    base=rise*f
    for i in range(bays):
     l,r=i*width,(i+1)*width
     isHall=j==lobby and i==bays//2
     stair=j==lobby and i==max(0,bays//2-1)
     material=clad if stair else wall
     if width<2.05 or length<2.8:
      panel(material,l,r,base,base+rise)
      continue
     entry=isHall and not f
     small=not (stair or isHall) and (i+way)%4==0
     x=(l+r)*.5
     w=min(width-.65,width*.83 if isHall else .79 if stair else .54 if small else 1.28)
     y=base+(.04 if entry else .33 if isHall or stair else 1.72 if small else .87)
     top=base+rise-.39 if isHall or stair else base+2.28
     x0,x1=x-w*.5,x+w*.5
     panel(material,l,x0,base,base+rise)
     panel(material,x1,r,base,base+rise)
     panel(material,x0,x1,base,y)
     panel(material,x0,x1,top,base+rise)
     opening(x,y,w,top-y,entry,(isHall and f==n-1) or (not small and not stair and not isHall and f<n-1 and (outward[1]>.05 or outward[0]<-.55)),i+f)
     if isHall and f==2:
      # Seven individual aluminum solar blades spanning the common-room glazing.
      for dz in np.linspace(.06,.94,7):
       for side in (-1,1):
        panel(metal,l-.16,r+.16,top-.15,top-.098,dz+.016*side)
       face(trim,point(l-.16,top-.098,dz-.016),point(l-.16,top-.098,dz+.016),point(r+.16,top-.098,dz+.016),point(r+.16,top-.098,dz-.016))
      for cx in (l+.1,x,r-.1):
       face(metal,point(cx,top-.24),point(cx,top-.24,1),point(cx,top-.15,1),point(cx,top-.15))
     if isHall and f==1:
      # Wraparound gallery edge with folded nosing, stanchions and wire infill.
      L,R=l-.6,r+.6
      line=[(L,0),(L,1.52),(R,1.52),(R,0)]
      for y0,y1,d in [(-.16,0,0),(.99,1.046,.01),(.27,.285,0),(.51,.525,0),(.75,.765,0)]:
       for (px,pz),(qx,qz) in zip(line,line[1:]):
        face(trim,point(px,base+y0,pz+d),point(qx,base+y0,qz+d),point(qx,base+y1,qz+d),point(px,base+y1,pz+d))
      deck=[point(px,base,pz) for px,pz in line]
      face('Concrete',*deck)
      face('IV70 soffit',*[point(px,base-.16,pz) for px,pz in line[::-1]])
      for cx in np.linspace(L,R,6):panel(trim,cx-.025,cx+.025,base,base+1.04,1.51)
      # Load-bearing folded channel posts under the two outer corners.
      for cx in (L+.155,R-.155):
       section=[(-.055,-.05),(-.055,.05),(.055,.05),(.055,-.05),(.036,-.05),(.036,.03),(-.036,.03),(-.036,-.05)]
       link(trim,*[[point(cx+dx,level,1.36+dz) for dx,dz in section] for level in (lo,base-.16)])
   if length>8:
    for cx in (.22,length-.22):
     section=[(-.042,0),(-.053,.036),(-.045,.091),(-.017,.108),(.017,.108),(.045,.091),(.053,.036),(.042,0)]
     link(trim,*[[point(cx+dx,v,d) for dx,d in section] for v in (.14,roof(*(a+u*cx))-.155)])
    # Recessed score shadow at each cast slab line.
    for floor in range(1,n):
     panel('Soapstone',0,length,rise*floor-.016,rise*floor-.005,.005)
   breaks=[0,length]
   if (a@cross-center)*(b@cross-center)<0:breaks.insert(1,(center-a@cross)/(u@cross))
   for left,right in zip(breaks,breaks[1:]):
    face(wall,point(left,n*rise),point(left,roof(*(a+u*left))-.155),point(right,roof(*(a+u*right))-.155),point(right,n*rise))
  # A measured tall return marks the lift overrun. Follow its actual survey contour.
  if shaft is not None:
   footprint=sh.MultiPoint(np.stack((xx[peak],zz[peak]),axis=1)).convex_hull.buffer(.42,join_style=2).intersection(outline.buffer(-.12))
   if footprint.geom_type=='Polygon' and 2<footprint.area<45:
    footprint=orient(footprint.simplify(.22))
    limit=min(height+4.1,float(np.percentile(h[peak],65)))
    for a,b in edges(footprint):
     def at(p,y):return (p[0],datum+y,p[1])
     for s,t,m in [(height-1,limit-.12,clad),(limit-.12,limit,trim)]:
      face(m,at(a,s),at(a,t),at(b,t),at(b,s))
    cap(footprint,'Roof pearl',lambda x,z:limit)
  for mat,tris in parts.items():
   v=np.array(tris,dtype='<f4')
   assert np.isfinite(v).all()
   e=v[:,1:]-v[:,:1]
   assert np.all(np.linalg.norm(np.cross(e[:,0],e[:,1]),axis=1)>1.e-8),label
   yield label,mat,v

