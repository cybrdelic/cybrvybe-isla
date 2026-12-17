"""Bake the coastal district. Coordinates are world metres, Y up."""
from collections import defaultdict, Counter
from math import sin, cos, tau, hypot, atan2
import struct
import numpy as np
import shapely as shp
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from coast_zones import shore, campus, horizon
from coast_zones.mesh import (ROOT, groups, placements, grade, palette, face, ribbon,
    floor, join, member, rail, place, ring, tube, bevel, select)

shore.build()
horizon.terrain()
horizon.neighborhood()
campus.build()

select('Camino')
floor('stone',16.59,64,19.39,66)
place('bench',23,63)
# Legacy bare rinse_post removed: museum-grade iv_beach_shower_fixture.glb placed via micro_craft.inl!
select('bench')
for i in range(5):
    member('oak',(-.97,.46,.11*i),(.97,.46,.11*i),.102,.052)
for i in range(3):
    member('oak',(-.97,.64+.13*i,-.03*i),(.97,.64+.13*i,-.03*i),.053,.117)
for x in (-.7,.7):
    member('iron',(x,0,.44),(x,.43,.37),.068,.081,.87)
    member('iron',(x,0,-.07),(x,.41,.084),.083,.082,.84)
    member('iron',(x,.39,.07),(x,.97,-.113),.068,.063,.75)
    member('iron',(x,.45,.38),(x,.68,.34),.048)
    member('oak',(x,.695,.42),(x,.72,-.02),.088,.046)
    member('iron',(x,.397,-.05),(x,.397,.48),.07)
select('picnic')
for i in range(-3,4):
    member('cedar',(-1,.78,i*.115),(1,.78,i*.115),.11,.056)
for s in (-1,1):
    member('cedar',(-1,.46,s*.76),(1,.46,s*.76),.29,.07)
    for x in (-.68,.68):
        member('cedar',(x,0,s*.72),(x,.75,-s*.26),.088,.12)
        member('cedar',(x,.37,0),(x,.37,.9*s),.085,.11)
def bicycle(x,z,m):
    def pt(u,y,s=0):
        return (x+s,y,z+u)
    def pipe(mat,r,*points):
        tube(mat,[pt(*p) for p in points],r,sides=6)
    for u in (-.51,.51):
        def rim(r):
            return [pt(u+r*cos(a),.345+r*sin(a)) for a in np.arange(32)*tau/32]
        tube('iron',rim(.323),.022,closed=True)
        tube('zinc',rim(.296),.012,closed=True)
        pipe('zinc',.026,(u,.345,-.08),(u,.345,.08))
        for i in range(16):
            a=i*tau/16
            pipe('zinc',.0026,(u,.345,.037*(-1)**i),(u+.29*cos(a),.345+.29*sin(a),0))
    for side in (-.055,.055):
        pipe(m,.012,(-.16,.79),(-.51,.345,side),(-.055,.29))
        pipe(m,.014,(.37,.695,side),(.45,.44,side),(.51,.345,side))
    pipe(m,.019,(-.2,.94),(-.055,.29),(.37,.695),(.33,.89),(-.16,.79))
    pipe('bronze',.016,(.33,.89),(.3,1.01),(.4,1.04))
    tube('iron',[pt(.29,1.07,-.28),pt(.34,1.05,-.14),pt(.4,1.04),
                 pt(.34,1.05,.14),pt(.29,1.07,.28)],.017,axis=(0,1,0))
    member('iron',pt(-.32,.96),pt(-.055,.954),.16,.058,.36)
    tube('bronze',[pt(-.055+.087*cos(a),.29+.087*sin(a),.065)
                   for a in np.arange(16)*tau/16],.011,closed=True)
    for s in (-1,1):
        pipe('iron',.009,(-.51,.345+s*.034,.065),(-.055,.29+s*.087,.065))
        pipe('zinc',.012,(-.055,.29,s*.07),(-.055,.29+s*.15,s*.07),(-.055,.29+s*.15,s*.17))

select('rack')
for i in range(5):
    x=i*.68
    line=[(x,0,-.33)]+[(x,.54+.33*sin(j*tau/16),-.33*cos(j*tau/16)) for j in range(9)]+[(x,0,.33)]
    tube('zinc',line,.023)
    # Realistic campus occupancy (~60%) with colorful Santa Barbara beach cruisers (not cloned black rows!)
    if i in (0, 2, 4):
        bicycle(x+.14+0.03*(i-2), .14*(-1)**i, ('clay','water','ochre','precast','bronze')[i])

select('fence')
rail((0,0,0),(3,0,0))

# Botanical kinds carry poses only. Groundcover stays local to this bake.
botanical=('oak','gum','sycamore','pine','cypress','palm','rosette','hedge')

def triangles(m,poly,y):
    for t in shp.constrained_delaunay_triangles(poly).geoms:
        pts=list(shp.orient_polygons(t,exterior_cw=True).exterior.coords)[:3]
        face(m,*[(x,y,z) for x,z in pts])

def label(text,x,y,z,width,raised=False):
    path=TextPath((0,0),text,size=1,prop=FontProperties(weight='bold' if raised else 'normal'))
    bounds=path.get_extents()
    geom=shp.Polygon()
    for line in path.to_polygons():
        geom=geom.symmetric_difference(shp.Polygon(line).buffer(0))
    for t in shp.constrained_delaunay_triangles(geom).geoms:
        def glyph(u,v,d=0):
            return (x-(u-bounds.xmin)*width/bounds.width,y+v*width/bounds.width,z+d)
        face('iron' if raised else 'surf',*[glyph(u,v) for u,v in
             list(shp.orient_polygons(t).exterior.coords)[:3]])
    if raised:
        for poly in shp.get_parts(geom):
            for ring in [poly.exterior,*poly.interiors]:
                for a,b in zip(ring.coords,ring.coords[1:]):
                    face('iron',glyph(*a),glyph(*b),glyph(*b,.014),glyph(*a,.014))

def sign(x,z,text):
    for dx in (-.78,.78):
        member('cedar',(x+dx,-.48,z),(x+dx,1.46,z),.12)
    if text.startswith('CAUTION'):
        member('cedar',(x-1.27,1.2,z),(x+1.27,1.2,z),.15,.84)
        member('surf',(x-1.205,1.2,z-.084),(x+1.205,1.2,z-.084),.025,.72)
        for h in (.81,1.59):
            bevel('cedar',(x-1.29,h+.034,z-.064),(x+1.29,h+.034,z-.064),.11,.068,.009)
        label('CAUTION:',x+.82,1.24,z-.109,1.64,True)
        label('UNSTABLE BLUFFS',x+1.135,.935,z-.109,2.27,True)
        return
    member('bronze',(x-1.17,1.19,z),(x+1.17,1.19,z),.15,.63)
    label(text,x+1.07,1.1,z-.078,2.14)

def loop(m,pts,w):
    rows=[]
    for i,(x,y,z) in enumerate(pts):
        a,b=pts[i-1],pts[(i+1)%len(pts)]
        angle=atan2(b[2]-a[2],b[0]-a[0])
        rows.append([(x-s*sin(angle)*w/2,y,z+s*cos(angle)*w/2) for s in (-1,1)])
    for (a,b),(c,d) in zip(rows,rows[1:]+rows[:1]):
        face(m,a,b,d,c)

for zone,x,z,X,Z in [('Lookout',12,24,30,74),('Capps',-76,20,-4,72),
                     ('Edge',212,67,268,99),('Anisq',150,-95,210,-55)]:
    select(zone)
    def ground(u,v):
        h=grade+.013 if zone=='Lookout' else grade-.025
        if zone=='Lookout' and u in (12,30):
            u+=(1 if u==12 else -1)*(.38+.34*sin(v*.89)+.22*cos(v*1.83))
            h-=.058
        if zone=='Capps':
            h+=.28*sin((u+76)*.15)**2*sin((v-20)*.12)**2
        if zone=='Anisq':
            h+=min(.85,max(0,(hypot(u-180,v+75)-6)*.082))
        return (u,h,v)
    for i in range(x,X,2):
        for j in range(z,Z,2):
            face('sward',ground(i,j),ground(i,j+2),ground(i+2,j+2),ground(i+2,j))
    if zone!='Anisq':
        for i in range(x,X-2,3):
            if i+3<{'Lookout':16,'Capps':-21,'Edge':218}[zone] or i>{'Lookout':21,'Capps':-15,'Edge':225}[zone]:
                place('fence',i,Z-.5)
    for j in range(6):
        u=x+3+(X-x-6)*(j%3)/2
        v=z+5+(Z-z-14)*(j//3)
        if zone=='Lookout' and (j%3==1 or j==3):continue
        if zone=='Lookout' and j==0:u=13.6
        if zone=='Capps':
            if u< -30:v=min(v,59)
            if j==1:v=29
        if zone=='Edge' and j==3:continue
        kind=('sycamore' if zone=='Anisq' else 'palm') if j%2 else 'gum' if zone!='Lookout' else 'cypress'
        # Use the interpolated height of the emitted ground triangle.
        ll=x+2*((u-x)//2)
        bb=z+2*((v-z)//2)
        dx,dz=(u-ll)/2,(v-bb)/2
        corner=ground(ll+2,bb) if dx>dz else ground(ll,bb+2)
        y=(1-max(dx,dz))*ground(ll,bb)[1]+min(dx,dz)*ground(ll+2,bb+2)[1]+abs(dx-dz)*corner[1]
        place(kind,u,v,j*1.3,(1.12 if kind=='palm' else .78)+.09*(j%3),y)
    for i in range(12):
        place('sage',x+1+i*.58,z+10+sin(i),i)
    place('bench',X-8,Z-5,y=.47 if zone=='Anisq' else grade)
select('Lookout')
for edge,s in [(12,1),(30,-1)]:
    for j in range(115):
        v=25+j*.415
        u=edge+s*(.53+.34*sin(v*.89)+.22*cos(v*1.83)+.26*sin(3*j))
        place('iceplant' if j%3 else 'sage',u,v,j,.94+.28*cos(j),grade-.047)
        if sin(v*1.14)>.43 and j%2:
            place('scree',u+.2*s,v,-j,.41+.12*sin(j),grade-.11)
place('picnic',23,36)
place('picnic',25,48)
place('rack',14,27)
sign(24,65,'CAUTION: UNSTABLE BLUFFS')
# Ease into the centre of the Camino landing, flaring at the approach.
trail=[]
for t in np.linspace(0,1,85):
    x=18+2.62*sin(t*tau)*sin(t*tau/2)**2
    z=24+42*t
    half=1.19+.08*sin(13*t)+.23*t**9
    if z>64:break
    blend=max(0,(z-62)/2)
    trail.append([((1-blend)*(x+side*(half+.042*sin(2.3*z+side)))+blend*(17.99+side*1.40),
                   grade+.028,z) for side in (-1,1)])
for (a,b),(c,d) in zip(trail,trail[1:]):
    face('dg',a,c,d,b)

for side in (0,1):
    outward=2*side-1
    # Continuous bevelled timber, with shared cuts at every change of bearing.
    previous=None
    for row in trail:
        x,y,z=row[side]
        section=[(x+outward*d,y+h,z) for d,h in
                 [(-.004,-.06),(.157,-.06),(.157,.044),(.145,.056),(.008,.056),(-.004,.044)]]
        if not side:section.reverse()
        if previous:join('cedar',previous,section)
        previous=section
    # Continue the curb past the concrete apron to the end of the lawn.
    edge=19.39 if side else 16.59
    member('cedar',(edge+outward*.065,grade+.02,64),(edge+outward*.065,grade+.02,74),.14,.104)
for z in (32,48,64):
    place('hedge',28.53,z,tau/4,.62,grade+.013)
    place('rosette',27.85,z,tau/4,.81,grade+.013)
# Relocated palm clear of CAUTION: UNSTABLE BLUFFS sign sightline (sign sits at 24, 65!)
place('palm',13.6,58.5,.8,1.28,grade+.013)
place('palm',14.2,36,2,1.21,grade+.013)
for x,z,scale in [(36.5,33.5,1.05),(44,35,1.02),(32,8,1.12),(24,6,1.2)]:
    place('palm',x,z,x,scale)
for i in range(45):
    place('sage',13.2+.5*sin(i),25+i,i,.73)
    place('iceplant',28.7+.48*cos(i),25+i,-i,.94)
for i in range(14):
    place('iceplant',21+i*.57,72+.4*sin(i),i,1.2)
select('Capps')
path=ring(-40,46,30,21,0)
loop('dg',[(x,grade+.025+.28*sin((x+76)*.15)**2*sin((z-20)*.12)**2,z) for x,_,z in path],2.15)
sign(-56,25,'WALTER CAPPS PARK')
place('cypress',-61,56)
place('picnic',-36,63)
select('Edge')
ribbon('dg',[(221,grade,67),(221,grade,93)],2.5)
select('Anisq')
loop('stone',ring(180,-75,18,15,.5),1.7)
ribbon('cedar',[(175,.49,-60),(180,.54,-60),(185,.49,-60)],2.1)
for k in (-59,-61):
    rail((175,.49,k),(185,.49,k))
for i in range(4):
    ribbon('stone',ring(180,-75,8+i*1.7,8+i*1.7,-.12+i*.15)[:32],1.4)

# A shared radial parameter keeps the shallow beach, eroded lip and
# elevated trail nested even at the narrow inlets.
select('Lagoon')
shoreline,shallows,shelf,rim,trail=[],[],[],[],[]
samples=480
lagoon_rng=np.random.default_rng(722)
for i in range(samples):
    a=i*tau/samples
    swell=.057*(sin(3*a)+cos(5*a))+.025*sin(9*a)
    ripple=.95*sin(17*a)+.56*cos(31*a)+.31*sin(49*a)
    def bank(rx,rz,y,jitter):
        return (722+(rx*(1+swell)+jitter*ripple)*cos(a),y,
                164+(rz*(1+swell)+jitter*ripple)*sin(a))
    # Preserve the planted outer rim while cutting deeper coves into the shoreline.
    inlet= (.5+.5*cos(7*a+.6*sin(11*a)))**3+.48*(.5+.5*sin(13*a))**4
    shoreline.append(bank(153-16*inlet,36-8*inlet,-2.2,1))
    shallows.append(bank(155-15*inlet,37.7-7.8*inlet,-1.93+.11*cos(19*a),.93))
    shelf.append(bank(158-7*inlet,40-4*inlet,-1.11+.24*sin(13*a),.68))
    rim.append(bank(162.5,43.5,grade,0))
    trail.append(bank(168,47,grade+.024,.07))
join('ochre',shoreline,shallows)
join('ochre',shallows,shelf)
join('sward',shelf,rim)
loop('dg',trail,2.7)
for offset in (-1.36,1.36):
    edge=shp.LinearRing([(x,z) for x,_,z in trail])
    path=shp.Polygon(edge).buffer(offset,quad_segs=2).exterior.coords
    for a,b in zip(path,path[1:]):
        member('cedar',(a[0],grade+.024,a[1]),(b[0],grade+.024,b[1]),.075,.105)
# Triangulate in local cells. A fan from the centre produces hundreds of
# long, thin water triangles which otherwise split into separate chunks.
waterline=shp.Polygon([(x,z) for x,_,z in shoreline])
assert waterline.is_valid
# Grade the bed from the reed shelf down to the boardwalk pile seats.
bedline=[(722+.95*(x-722),-3.17,164+.93*(z-164)) for x,_,z in shoreline]
bedshape=shp.Polygon([(x,z) for x,_,z in bedline])
assert bedshape.is_valid and waterline.covers(bedshape)
join('ochre',bedline,shoreline)
for x in range(500,940,40):
    for z in range(84,244,40):
        triangles('ochre',bedshape.intersection(shp.box(x,z,x+40,z+40)),-3.17)
        triangles('water',waterline.intersection(shp.box(x,z,x+40,z+40)),-2.2)
for i,p in enumerate(shoreline):
    a=i*tau/samples
    x,y,z=trail[i]
    u,v=x+4.8*cos(a),z+4.8*sin(a)
    if abs(u-618.5)>6 and i%3==0 and 104<v<219 and not (554<u<574 and v<130):
        place(('gum','oak','pine','palm','cypress')[i//3%5],u,v,a,.86+.18*sin(i))
    if i%11==0 and 110<v<215 and abs(u-618.5)>12:
        place('hedge',u,v,atan2(47*cos(a),168*sin(a)),.57)
        place('rosette',u+1.2*cos(a),v+1.2*sin(a),atan2(47*cos(a),168*sin(a)),.75)
    if abs(p[0]-618.5)<1.65:continue
    # Plant in staggered natural bands (rich lush shoreline + hero MicroCraft cattails, compact TLAS footprint)
    for j in range(3):
        if j>=2 and sin(11*a)<-.35:continue
        f=lagoon_rng.uniform(.05,.95)
        low,high=(shoreline,shallows) if j<2 else (shallows,shelf)
        w=lagoon_rng.uniform(.02,.98)
        # Diagonal runs from low[i-1] to high[i].
        x,y,z=(np.array(low[i-1])*(1-max(f,w))+np.array(high[i])*min(f,w)
               +np.array(low[i] if f>w else high[i-1])*abs(f-w))
        if abs(x-618.5)<1.94:continue
        kind='reed' if j<2 else ('sage' if i%2 else 'iceplant')
        place(kind,x,z,a+j,lagoon_rng.uniform(.92,1.82)*(.94+.23*sin(23*a)),y-.057)
    x,y,z=shelf[i]
    if abs(x-618.5)>2:
        place('sage',x,z,a,1.23+.26*sin(i),y-.06)

for i in range(0,samples,16):
    if abs(shoreline[i][0]-618.5)<10:continue
    for b in range(8):
        k=(i+int(lagoon_rng.integers(-2,3)))%samples
        w=lagoon_rng.uniform(-.32,.91)
        x,y,z=(1-w)*np.array(shoreline[k])+w*np.array(shallows[k])
        size=lagoon_rng.uniform(.49,1.38)*(1.27 if b<3 else .87)
        place(('rock','scree','outcrop')[b%3],x,z,i+b,size,y-.13*size)

for z in np.linspace(112.115,214.885,448):
    bevel('cedar',(617,grade+.14,z),(620,grade+.14,z),.226,.14,.009)
for x in (617,620):
    for z,Z in zip(range(112,215,6),range(118,221,6)):
        Z=min(Z,215)
        member('cedar',(x,grade-.17,z),(x,grade-.17,Z),.22,.34)
        bevel('crib',(x,grade+.29,z),(x,grade+.29,Z),.18,.15,.015)
        if x==620 and z==154:continue
        for h in (.68,1.2):
            bevel('cedar',(x,grade+h,z),(x,grade+h,Z),.115,.102,.012)
    for z in [*range(112,215,2),215]:
        if x==620 and 154<z<160:continue
        member('crib',(x,-3.55 if (z-112)%6==0 else grade-.24,z),(x,grade+1.18,z),.172)
        for h in (.51,1.02):
            tube('zinc',[(x-.11,h,z),(x+.11,h,z)],.021,axis=(0,0,1))
# Flush side landing between the two bridge bents at Z 154 and 160.
for i in range(36):
    x=620+(i+.5)*.225
    bevel('cedar',(x,grade+.14,154),(x,grade+.14,160),.221,.14,.009)
for z in (154,157,160):
    member('cedar',(620,grade-.17,z),(628.1,grade-.17,z),.18,.34)
for x in (623.9,627.84):
    member('crib',(x,grade-.46,153.86),(x,grade-.46,160.14),.24,.28)
    for z in (154,160):
        member('crib',(x,-3.67,z),(x,grade-.57,z),.26)
        member('cedar',(x,-1.89,z),(x,grade-.56,z+(1 if z==154 else -1)*1.21),.134)
for a,b,num in [((620,154),(628,154),5),((628,154),(628,160),4),((628,160),(620,160),5)]:
    for x,z in np.linspace(a,b,num+1)[1:]:
        if x!=620:member('crib',(x,grade-.13,z),(x,grade+1.2,z),.16)
    for h in (.39,.77,1.2):
        bevel('cedar',(a[0],grade+h,a[1]),(b[0],grade+h,b[1]),.16,.093,.009)
select('Campus')
plaza=shp.box(726,-15,760,25)
land=shp.box(448,-160,920,220)-shp.Polygon([(x,z) for x,_,z in rim])-plaza-shp.box(448,87,455,96)
for x in range(448,920,24):
    for z in range(-160,220,24):
        triangles('sward',land.intersection(shp.box(x,z,x+24,z+24)),grade)
# Stitch the island shelf west to the raised bluff edge. Turn the
# exposed margin down past Pacific datum, including the return to Point.
margin=[(406,137),(412,159),(421,182),(429,196),(435,212),(448,220)]
triangles('sward',shp.Polygon(margin+[(448,137)]),grade-.012)
for (x,z),(X,Z) in zip(margin,margin[1:]):
    face('ochre',(x,grade-.012,z),(X,grade-.012,Z),(X-4,-11,Z+3),(x-4,-11,z+3))
for x in range(448,540,2):
    face('ochre',(x,grade,220),(x+2,grade,220),(x+2,-11,225+sin(x+2)),(x,-11,225+sin(x)))
for x in range(595,878,14):
    if x>600:
        u=x+3 if min(abs(x-c) for c in (604,706,782))<3 else x
        place('DatePalm',u,83,x,1.65+.19*sin(x))
    if abs(x-618)>4:place('DatePalm',x,99,-x,1.61+.16*cos(x))
# Cienaga, Tecolote, Jalama, Arguello and Miranda already exist in IVE4.
# Bend the carriageway inland of their measured footprints.
ocean=[(448,-.46,91.77),(456,-.30,91.77),(467,-.30,88),(474,-.30,80),
       (476,-.30,61),(482,-.30,52),(491,-.30,48),(563,-.30,48),
       (573,-.30,51),(580,-.30,59),(586,-.30,79),(596,-.30,89),
       (607,-.30,91.77),(880,-.30,91.77)]
ribbon('bitumen',ocean,9)
ribbon('stripe',[(x,y+.008,z) for x,y,z in ocean],.14)
select('Cycleways')
cycleAreas=[]
mouths=[]
def bike(points):
    route=shp.LineString(points)
    cycleAreas.append(route.buffer(1.8,cap_style="flat"))
    mouths.extend((points[0],points[-1]))
    for offset,w,m,h in [(0,3.6,'bitumen',-.295),(-1.65,.095,'surf',-.286),(1.65,.095,'surf',-.286),(0,.1,'stripe',-.283)]:
        path=route.offset_curve(offset)
        ribbon(m,[(x,h,z) for x,z in path.coords],w)
for x in (604,706,782):
    cycleAreas.append(shp.Point(x,65).buffer(8.8,quad_segs=18)-shp.Point(x,65).buffer(5.2,quad_segs=18))
    for r,w,m,h in [(7,3.6,'bitumen',-.29),(7,.1,'stripe',-.277),(5.35,.09,'surf',-.28),(8.65,.09,'surf',-.28)]:
        loop(m,ring(x,65,r,r,h),w)
bike([(448,40),(556,40),(567,43),(573,50),(583,61),(597,65)])
for a,b in [(611,699),(713,775),(789,880)]:
    bike([(a,65),(b,65)])
for x in (604,706,782):
    bike([(x,72),(x,91.77)])
bike([(448,-59),(532,-59),(546,-55),(604,-17),(604,58)])
bike([(706,58),(706,40),(714,32),(741,32),(741,25)])
bike([(782,58),(782,32),(782,-56)])
# Sweep a rolled kerb profile around the union of the paths and islands.
# Removing the open ends keeps the curbs out of crossings and entrances.
network=shp.orient_polygons(shp.union_all(cycleAreas).simplify(.018),exterior_cw=True)
for polygon in shp.get_parts(network):
    for border in [polygon.exterior,*polygon.interiors]:
        pts=list(border.coords)[:-1]
        rows=[]
        for i,(x,z) in enumerate(pts):
            u,v=pts[i-1]
            X,Z=pts[(i+1)%len(pts)]
            first,second=atan2(z-v,x-u),atan2(Z-z,X-x)
            # Miter the two offset lines instead of using the chord across
            # unequal segments, which folds the profile at small fillets.
            mx,mz=-sin(first)-sin(second),cos(first)+cos(second)
            denom=max(.6,1+cos(second-first))
            rows.append([(x+d*mx/denom,grade+h,z+d*mz/denom)
                         for d,h in [(-.052,.046),(-.045,.106),(-.006,.157),(.035,.166),(.164,.166),(.19,-.02)]])
        for i,(a,b) in enumerate(zip(rows,rows[1:]+rows[:1])):
            if any(hypot((a[0][0]+b[0][0])/2-u,(a[0][2]+b[0][2])/2-v)<.3 for u,v in mouths):
                continue
            for j in range(5):
                face('kerb',a[j],a[j+1],b[j+1],b[j])
select('Henley')
for z in (-119,-105):
    ribbon('bitumen',[(448,-.321,z),(899,-.321,z)],10)
    ribbon('surf',[(448,-.31,z),(899,-.31,z)],.13)
    for x in range(570,700,10):
        place('palm',x,z+(-7 if z<-110 else 7),x,1.22)
for i in range(11):
    for j in range(12):
        x=605+j*2.65+.43*(i%2)
        member('stone' if i%3 else 'dg',(x,grade+.15+i*.31,-112),(x+2.63,grade+.15+i*.31,-112),1.66-.06*i,.303)
member('pane',(607,1.4,-112.82),(635,1.4,-112.82),.16,1.9)
label('UNIVERSITY OF CALIFORNIA   SANTA BARBARA',634,1,-112.91,26)

def bed(x,z,width,depth,base):
    # Rounded precast retaining wall, projecting coping, soil and drip line.
    def row(offset,h):
        pts=[]
        radius=min(1.2,depth*.36)
        for j,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for a in np.linspace(j*tau/4,(j+1)*tau/4,7):
                pts.append((x+sx*(width/2-radius)+(radius+offset)*cos(a),base+h,
                            z+sz*(depth/2-radius)+(radius+offset)*sin(a)))
        return pts
    prev=row(-.055,-.11)
    for inset,h in [(0,.36),(.04,.39),(.04,.47),(.015,.495),(-.29,.495),(-.31,.38)]:
        edge=row(inset,h)
        join('precast' if h>.36 else 'stone',edge,prev)
        prev=edge
    for j,p in enumerate(prev):
        face('mulch',(x,base+.38,z),p,prev[j-1])
    for kind,span in [('hedge',23.26),('rosette',14.21)]:
        scale=min((width-.9)/span,(depth-.85)/(3.73 if kind=='hedge' else 3.14))
        place(kind,x,z,0 if kind=='hedge' else tau/2,scale,base+.38)
    for j in range(int(width)-2):
        place('sage',x-width/2+1.25+j,z+depth*.28,j,.75,base+.38)

select('Plaza')
floor('brick',726,-15,760,25,-2.45)
for u in range(728,759,6):
    floor('surf',u,-15,u+.39,25,-2.442)
for v in range(-5,16,5):
    floor('surf',726,v,760,v+.42,-2.438)
for direction in (-1,1):
    for i in range(12):
        z=5+direction*(19.605-i*.79)
        member('precast',(726,grade-.175*i-.1,z),(760,grade-.175*i-.1,z),.79,.2)
for x in (726,760):
    member('stone',(x,-1.4,-15),(x,-1.4,25),.41,2.12)
for u in (734,752):
    bed(u,1,12,4.3,-2.45)
    place('DatePalm',u,1,u,1.65,-2.07)
    place('bench',u+2,3.7,y=-2.45)
    place('bench',u-2,3.7,y=-2.45)
    place('bollard',u-6,4,y=-2.45)
    for dx in (-4.86,-1.36,2.14):
        for z in (-3.4,12):
            place('rack',u+dx,z,y=-2.45)

for n,kind in enumerate(('rock','scree','outcrop')):
    select(kind)
    last=None
    for h,r in [(-2.05,.47),(-.43,.79),(.04,1),(.42,.81),(.58,.49),(.63,.015)]:
        row=[]
        for i in range(11):
            a=tau*i/11
            dr=r*(1+.15*sin(3*a+2*n)+.09*cos(5*a+3*h))
            row.append((dr*cos(a)+.17*h,h*(1-.17*n)+.061*sin(a+n)*r if h>0 else h,
                        (.66+.14*n)*dr*sin(a)+.16*h))
        if last:join('granite',row,last)
        last=row
    for j in range(1,10):face('granite',row[0],row[j+1],row[j])
for zone in ('iceplant','reed','sage'):
    select(zone)
    if zone=='reed':
        for dx in (-.12,.15):
            tube('sage',[(dx,0,0),(dx,1.18,.11)],.011,sides=5)
            tube('mulch',[(dx,.94,.09),(dx,1.16,.11)],.029,sides=6)
    for i in range(26):
        a=i*2.4
        r=.56+.24*sin(i*7)
        w=.018 if zone=='reed' else .052 if zone=='sage' else .064
        def blade(t,s):
            h=r*(1.72*t-.43*t*t if zone=='reed' else 1.42*t-.63*t*t if zone=="sage" else .68*t-.47*t*t)
            reach=r*(.57*t+.22*sin(i) if zone=='reed' else t)
            return (reach*cos(a)-w*s*sin(a),h+.03*(1-abs(s)),reach*sin(a)+w*s*cos(a))
        mat='leaf' if zone=='iceplant' else 'sage'
        for s in (-1,1):
            for k in range(4):
                t,u=k/4,(k+1)/4
                quad=(blade(t,0),blade(u,0),blade(u,s*sin(3.07*u+.05)),blade(t,s*sin(3.07*t+.05)))
                face(mat,*(quad if s<0 else quad[::-1]))

for zone,profile in [('lamp',[(0,.18),(.12,.18),(.19,.11),(.58,.09),(3.8,.057),(3.92,.18),(4.12,.32),(4.16,.34),(4.25,.025)]),
                     ('bollard',[(0,.135),(.09,.135),(.12,.096),(.8,.096),(.85,.11),(.91,.085),(.94,.004)])]:
    select(zone)
    last=None
    for h,r in profile:
        row=ring(0,0,r,r,h,12)
        if last:join('surf' if h in (4.12,.85) else 'bronze',row,last)
        last=row
select('Promenade')
walks=[[(475,83),(558,83),(589,32),(632,25),(702,25),(711,21),(725,21)],
       [(632,25),(632,12)],[(708,25),(708,-38),(708,-65)],
       [(615,-38),(845,-38)],[(646,-55),(646,-38),(646,25)],
       [(771,-38),(771,48),(799,48),(799,19)],[(743,-15),(743,-38)],
       [(743,25),(743,65)],[(690,45),(706,45)],[(699,-10),(713,-10)]]
for n,pts in enumerate(walks):
    h=grade+.014+n*.001
    ribbon('stone',[(x,h,z) for x,z in pts],4.6)
    for s in (-2,2):
        ribbon('brick',[(x,h+.0006,z) for x,z in shp.LineString(pts).offset_curve(s).coords],.32)
# Paving joints and shaded planting pockets around the upper plaza.
for x,z,X,Z in [(695,-24,726,27),(726,-24,760,-15),(760,-24,785,27),(726,25,760,27),(695,27,785,58)]:
    floor('brick',x,z,X,Z,grade+.026)
    for u in range(x+1,X,6):
        floor('surf',u,z,u+.44,Z,grade+.03)
    for v in range(z+2,Z,6):
        floor('surf',x,v,X,v+.42,grade+.034)
for x in (715,731,754,765):
    for z in (-19.16,28):
        bed(x,z,9.25 if x==765 else 10.6,3.85,grade+.026)
        place('DatePalm',x,z,x,1.68+.16*sin(x+z),grade+.406)
        place('bench',x+2,z+2.12,y=grade+.026)
for z in (-10,5,19):
    bed(765,z,8.15,4,grade+.026)
    place('DatePalm',765,z,z,1.75,grade+.406)
    place('bench',763,z+2.17,y=grade+.026)
    place('lamp',769,z+2.1,y=grade+.026)
# Shaded courts and connecting walks on both sides of Tecolote.
select('Manzanita')
for x in (482.8,529.4):
    ribbon('stone',[(x,-.309,84),(x,-.309,146)],2.75)
    for u,z in ((x-4,123),(x+4,116),(x+4,142)):
        if u>530 and z<121:continue
        place('palm',u,z,x+z,1.22)
for a,b,z in [(458,484,124),(526,552,125),(470,543,146)]:
    ribbon('stone',[(a,-.307,z),(b,-.307,z)],2.34)
for u,v in [(465,126),(474,126),(535,127),(543,127)]:
    place('bench',u,v)
    place('lamp',u-1.5,v)
for x in range(621,841,14):
    place('lamp',x,-41)
    place('lamp',x,59)
for x in (653,690,787,823):
    place('rack',x,21 if x>780 else 28)
for x in (728,731.6,735.2,747,750.6,754.2,762,765.6):
    place('rack',x,-16.15,y=grade+.026)
for x in (720,723.6,727.2,730.8,748,751.6,755.2,758.8,762,765.6,773.6,777.2):
    place('rack',x,41.6,y=grade+.026)
for x,z in [(701.5,-18),(701.5,1),(701.5,20),(724,-29),(758,-29),(776.7,-9),(776.7,17)]:
    width=5.6 if x>770 else 7.6
    bed(x,z,width,4.6,grade)
    bed(x,z,width-1.8,2.9,grade+.38)
    place('DatePalm',x,z,z,1.78,grade+.76)
for x in (705,710,768,774):
    for z in (-35,22):
        place('bollard',x,z)
for x in (701,769):
    for z in (-28,-5,14,37):
        place('bench',x,z)
for a,b,z in [(499,571,75),(560,870,106),(610,875,-93),(618,874,-31),
              (699,878,54),(451,575,31),(480,548,127),(477,545,151),(590,890,-143)]:
    for u in range(a,b,8):
        x=u+2*sin(u)
        v=z+2.6*cos(u*.47)
        if min(abs(x-c) for c in (604,618,646,706,743,771,782))<4:continue
        if z==54 and (x<720 or abs(x-799)<7):continue
        if z==127:continue
        if z==75 and (490<x<504 or 536<x<565):continue
        if z==-31 and 789<x<827:continue
        if z==106 and x<560:continue
        if z==75 and 557<x<568:v=70
        place(('gum','pine','oak','palm')[u%7%4],x,v,u,.79+.21*sin(x*.4))



# Irregular mixed-age groves, with openings through to the carillon.
lagoon_exclusion=shp.Polygon(edge).buffer(3.1)
trees=np.random.default_rng(1071)
for x,z in [(458,158),(480,179),(510,161),(526,194),(550,183),(538,151),
            (569,112),(597,107),(640,107),(679,107),(710,106),(778,109),
            (813,106),(848,109),(878,118),(902,163),(872,203),(841,211),
            (809,214),(773,215),(728,214),(679,215),(646,211),(592,201),
            (559,184),(560,143),(633,42),(644,53),(686,29),(699,52),
            (697,-30),(770,-54),(778,-29),(794,34),(850,44),(825,75)]:
    for j in range(10):
        u,v=trees.normal([x,z],[7.4,3.8])
        if v>219 or u<449 or (v>96 and abs(u-618.5)<6):continue
        if v>96 and lagoon_exclusion.covers(shp.Point(u,v)):continue
        if 696<u<745 and 100<v<119:continue
        if 86<v<101 or (v<96 and (network.distance(shp.Point(u,v))<2.1
            or min(shp.LineString(p).distance(shp.Point(u,v)) for p in walks)<3.7
            or (695<u<785 and -24<v<58) or (649<u<692 and 32<v<52)
            or (u>790 and v<24) or (u<697 and v<24) or (u<762 and v<0))):continue
        if 96<v<148 and u<553:continue
        if j<5:
            gumKind = ('BlueGum', 'BlueGumB', 'BlueGumC')[(int(x) + j) % 3]
            place('Monterey' if j==1 else gumKind,u,v,x+j*1.7,trees.uniform(1.65,2.35),grade-.055)
        else:place(trees.choice(['gum','pine','oak']),u,v,x+j,trees.uniform(1.41,2.24),grade-.07)


# Understory at the sheltered western return, clear of the village walks.
for i in range(19):
    x=450.8+1.73*sin(i*2.32)
    z=151+3.27*i
    place('gum' if i%3 else 'oak',x,z,i,1.48+.24*cos(i),grade-.06)
    for j in range(6):
        place('sage',x+2.5*sin(j+i),z+cos(i+j)*1.53,i+j,1.69+.32*sin(j),grade-.06)


def split(tris):
    if len(tris)<=19000:
        yield tris
        return
    centers=tris.mean(1)
    order=centers[:,np.argmax(np.ptp(centers,axis=0))].argsort(kind='stable')
    for part in np.array_split(tris[order],2):
        yield from split(part)

def bake():
    chunks=[]
    def packet(label,m,rgb,group,poses):
        values=np.asarray(poses,dtype='<f4')
        assert 0<len(poses)<=500 and values.shape==(len(poses),5)
        assert np.isfinite(values).all() and abs(values).max()<=14000 and np.all(values[:,4]>0)
        assert len(label)<48 and len(m)<16
        chunks.append(struct.pack('<48s16s3f3I',label.encode(),m.encode(),*rgb,len(group),len(poses))+
                      group.tobytes()+values.tobytes())
    for (name,m),faces in groups.items():
        poses=placements.get(name,[(0,0,0,0,1)])
        rgb=palette[m]
        tris=np.asarray(faces,dtype='<f4')
        assert np.isfinite(tris).all() and abs(tris).max()<=14000,(name,m)
        normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        tris=tris[np.linalg.norm(normal,axis=1)>1e-8]
        if not len(tris):continue
        cells=defaultdict(list)
        # Origin at each zone's first occupied cell avoids sliver packets at zero.
        centers=tris.mean(1)[:,[0,2]]
        size={'Pacific':(2600,1700),'Ynez':(1750,980),'Plain':(1934,735),
              'NorthIV':(280,490)}.get(name,(96,96))
        if name in placements:
            cells[()]=np.arange(len(tris))
        else:
            # Restart the short axis at the first occupied point in each
            # strip so sparse diagonal paths don't emit mostly empty packets.
            def partition(axis):
                result=defaultdict(list)
                a,b=centers[:,axis],centers[:,1-axis]
                strips=np.floor((a-a.min())/size[axis]).astype(int)
                for i in np.unique(strips):
                    ids=np.flatnonzero(strips==i)
                    rows=np.floor((b[ids]-b[ids].min())/size[1-axis]).astype(int)
                    for j in np.unique(rows):
                        result[i,j]=ids[rows==j]
                return result
            cells=min((partition(0),partition(1)),key=len)
        for ids in cells.values():
            for group in split(tris[ids]):
                assert 0<len(group)<=19000
                for start in range(0,len(poses),500):
                    tag=f'{name}.{len(chunks)}'
                    packet(tag,m,rgb,group,poses[start:start+500])
    for kind in botanical:
        poses=placements[kind]
        for start in range(0,len(poses),500):
            packet(kind+'.poses','botanical',(0,0,0,0),np.empty(0),poses[start:start+500])
    print(Counter(c[:48].split(b'.')[0].decode() for c in chunks))
    assert 0<len(chunks)<=480
    assert sum(struct.unpack_from('<I',c,80)[0] for c in chunks)<=1100000
    data=struct.pack('<4sI',b'IVC2',len(chunks))+b''.join(chunks)
    target=ROOT/'assets/isla_vista/coast.ivc'
    staged=target.with_suffix('.ivc.tmp')
    staged.write_bytes(data)
    staged.replace(target)
    print(len(chunks),'chunks',len(data),'bytes,',len(placements['grass']),'grass poses')

if __name__=='__main__':
    bake()
