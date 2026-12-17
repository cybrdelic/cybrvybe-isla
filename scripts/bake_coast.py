"""Bake the coastal district. Coordinates are world metres, Y up."""
from collections import defaultdict
from math import sin, cos, tau, hypot, atan2
from pathlib import Path
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
groups = defaultdict(list)
placements = defaultdict(list)
grade = -.35
palette = {
    'precast': (.58,.55,.48,0), 'kerb': (.61,.58,.55,0), 'mulch': (.16,.11,.06,0), 'iron': (.08,.08,.08,0), 'oak': (.45,.28,.14,9),
    'cedar': (.38,.21,.105,9), 'stone': (.58,.53,.43,0),
    'zinc': (.31,.34,.34,0), 'sward': (.145,.275,.068,42),
    'dg': (.51,.37,.215,41), 'bitumen': (.067,.071,.075,0),
    'stripe': (.98,.65,.044,0), 'surf': (.86,.84,.73,0),
    'water': (.052,.21,.19,27), 'clay': (.5,.16,.075,9),
    'bark': (.45,.33,.22,10), 'brick': (.42,.19,.105,41),
    'granite': (.39,.345,.29,2), 'ochre': (.41,.32,.19,2),
    'chaparral': (.25,.26,.145,40), 'ridge': (.31,.275,.16,43),
    'bronze': (.19,.114,.044,0), 'pane': (.048,.117,.14,0),
    'leaf': (.082,.18,.058,0), 'sage': (.24,.34,.16,0),
    'tread': (.42,.25,.14,9), 'crib': (.47,.38,.26,0), 'cast': (.58,.55,.48,0)
}

def face(m,a,b,c,d=None):
    groups[zone,m].append((a,b,c))
    if d is not None:
        groups[zone,m].append((a,c,d))

def ribbon(m,points,width):
    rows=[]
    sampled=[points[0]]
    for a,b in zip(points,points[1:]):
        steps=1+int(hypot(b[0]-a[0],b[2]-a[2])/12)
        sampled.extend(tuple(u+(v-u)*j/steps for u,v in zip(a,b)) for j in range(1,steps+1))
    points=sampled
    for i,(x,y,z) in enumerate(points):
        a,b=points[max(0,i-1)],points[min(i+1,len(points)-1)]
        angle=atan2(b[2]-a[2],b[0]-a[0])
        rows.append([(x-s*sin(angle)*width/2,y,z+s*cos(angle)*width/2) for s in (-1,1)])
    for (a,b),(c,d) in zip(rows,rows[1:]):
        face(m,a,b,d,c)

def floor(m,x,z,X,Z,y=grade):
    face(m,(x,y,z),(x,y,Z),(X,y,Z),(X,y,z))

def join(m,a,b):
    for i in range(len(a)):
        face(m,a[i-1],a[i],b[i],b[i-1])

def member(m,a,b,w,h=None,end=1):
    # Loft along the sawn member axis. The vertical offsets keep plumb cuts on stringers.
    x,y,z=a
    dx,dy,dz=b[0]-x,b[1]-y,b[2]-z
    l=hypot(dx,dz)
    u,v=(dz/l,-dx/l) if l else (1,0)
    def section(p,r):
        return [(p[0]+u*s*w*r/2,p[1]+(t*(h or w)*r/2 if l else 0),
                 p[2]+(v*s*w if l else t*(h or w))*r/2)
                for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    lo,hi=section(a,1),section(b,end)
    if not l and dy>0:lo.reverse();hi.reverse()
    join(m,lo,hi)
    face(m,*lo[::-1])
    face(m,*hi)

def rail(a,b,material='cedar'):
    x,y,z=a
    X,Y,Z=b
    count=max(1,round(hypot(X-x,Z-z)/1.45))
    def pt(t,h):
        return x+(X-x)*t,y+(Y-y)*t+h,z+(Z-z)*t
    for i in range(count+1):
        member('cedar',pt(i/count,-.15),pt(i/count,1.06),.098)
    for h in (.46,1.05):
        if zone=='West':
            for i in range(count):
                for j in range(6):
                    def knot(u):
                        return pt((i+u)/count,h-.105*sin(u*tau/2))
                    member('dg',knot(j/6),knot((j+1)/6),.037)
        else:
            member(material,pt(0,h),pt(1,h),.087,.075)

def place(name,x,z,angle=0,scale=1,y=grade):
    if name=='palm':
        scale=min(1.48,max(.95,scale*1.12))
    placements[name].append((x,y,z,angle,scale))

def ring(x,z,rx,rz,y,n=72,wiggle=0):
    def pt(t):
        f=1+wiggle*(sin(3*t)+cos(5*t))
        return x+rx*cos(t)*f,y,z+rz*sin(t)*f
    return [pt(i*tau/n) for i in range(n)]

def stair(name,x,start,z,toe,finish):
    global zone
    zone=name
    y=grade
    left=x-2.61
    floor('stone',left-1.8,start,left+1,z-.96,y)
    floor('stone',left-1.8,z-.96,left,z+.96,y)
    for X in (left-1.8,left+1):
        rail((X,y,start),(X,y,z-1))
    # Pile-supported cap and knee braces beneath the upper landing.
    for k in (z-.86,z+.82):
        member('cedar',(left-1.8,y-.18,k),(left+.12,y-.18,k),.22,.34)
        u=left-1.63
        member('cedar',(u,-10.64,k),(u,y-.32,k),.21)
        member('cedar',(u,y-1.63,k),(left-.27,y-.31,k),.17,.21)
    for u in (left-1.64,left-.18):
        member('cedar',(u,y-.19,z-4),(u,y-.19,z+.96),.17,.31)
    for flight,n in enumerate((18,17,18)):
        sign=(-1)**flight
        X=left if flight!=1 else left+5.22
        A=X+sign*n*.29
        B=y-n*9.5/53
        # A continuous load-bearing deck is the walking collider.
        ribbon('cedar',[(X,y,z),(A,B,z)],1.92)
        for j in range(n):
            u=X+sign*(j+.5)*.29
            h=y-j*9.5/53-.037
            member({'Camino':'tread','East':'cast','West':'crib'}[name],(u,h,z-.97),(u,h,z+.97),.286,.074)
        for s in (-1,1):
            k=z+s*.89
            rail((X,y,k),(A,B,k),'cedar' if name=='West' else 'zinc')
            member('cedar',(X,y-.15,k),(A,B-.15,k),.14,.32)
            for u,h in ((X,y),(A,B)):
                member('cedar',(u,-10.64,k),(u,h-.18,k),.17)
            if flight<2:
                member('zinc',(X,-9.77,k),(A,B-.4,k),.054)
                member('zinc',(A,-9.77,k),(X,y-.4,k),.054)
        y=B
        edge=A+sign*1.77
        if flight<2:
            back=left+5.22 if flight==0 else left
            floor('cedar',min(edge,A),z-1,max(edge,A),z+1,y)
            floor('cedar',min(edge,back),z+1,max(edge,back),z+3,y)
            rail((edge,y,z-1),(edge,y,z+3))
            for k in (z-.86,z+2.86):
                member('cedar',(edge,-10.6,k),(edge,y,k),.18)
            z+=2
        else:
            floor('cedar',A,z-1,edge,z+1,y)
            ribbon('cedar',[(A+.88,y,z+1),(A+.88,finish,toe)],1.75)
            for j in range(1,int((toe-z-1)/.22)):
                k=z+1+j*.22
                h=y+(finish-y)*(k-z-1)/(toe-z-1)
                member('cedar',(A+.02,h-.024,k),(edge-.02,h-.024,k),.212,.054)
            # Preserve the requested toe datum. A side apron continues to the
            # surveyed intertidal surface, which falls away below that datum.
            end={'Camino':-10.52,'East':-10.52,'West':-11.26}[name]
            floor('cedar',A,toe,edge,toe+1.55,y)
            ribbon('cedar',[(A,y,toe+.775),(A-4.8,end,toe+.775)],1.55)
            for k in np.arange(z+1,toe+1.54,2.4):
                for u in (A+.13,edge-.13):
                    member('cedar',(u,-11.6,k),(u,y,k),.115)
            assert abs(y+9.85)<1e-5
        assert 1/hypot(1,9.5/53/.29)>.7

stair('Camino',21,66,81.4,88,-9.85)
stair('East',223,93,108.1,114,-9.85)
stair('West',-16,70,78.9,98,-9.85)
zone='Camino'
floor('stone',16.59,64,19.39,66)
place('bench',23,63)
member('cedar',(26,-10.55,87),(26,-7.38,87),.16)
member('zinc',(26,-7.46,87),(25.55,-7.54,87),.046)
join('zinc',ring(25.55,87,.026,.026,-7.54,12),ring(25.55,87,.107,.107,-7.65,12))
member('zinc',(26,-8.88,87),(25.82,-8.88,87),.053)
for i in range(8):
    x=13+i*1.34
    member('cedar',(x,-10.18,86+sin(i)),(x+.97,-10.23,86.4+sin(i)),.18,end=.47)
    ribbon('leaf',[(x+.17*j,-10.14,86+.24*cos(i+j)) for j in range(8)],.061)

zone='bench'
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
zone='picnic'
for i in range(-3,4):
    member('cedar',(-1,.78,i*.115),(1,.78,i*.115),.11,.056)
for s in (-1,1):
    member('cedar',(-1,.46,s*.76),(1,.46,s*.76),.29,.07)
    for x in (-.68,.68):
        member('cedar',(x,0,s*.72),(x,.75,-s*.26),.088,.12)
        member('cedar',(x,.37,0),(x,.37,.9*s),.085,.11)
# Sweep circular sections through bends with a fixed plane normal. This
# keeps rack hoops, wheels and curved handrails continuous at the joints.
def tube(m,path,r,axis=(1,0,0),sides=7,closed=False):
    pts=np.asarray(path,float)
    tangent=np.roll(pts,-1,axis=0)-np.roll(pts,1,axis=0)
    if not closed:
        tangent[0]=pts[1]-pts[0]
        tangent[-1]=pts[-1]-pts[-2]
    def unit(v):
        return v/np.linalg.norm(v,axis=1)[:,None]
    tangent=unit(tangent)
    across=np.cross(tangent,axis)
    parallel=np.linalg.norm(across,axis=1)<1e-6
    across[parallel]=np.cross(tangent[parallel],(0,1,0))
    across=unit(across)
    normal=np.cross(tangent,across)
    rows=[[(p+r*(a*cos(t)+b*sin(t))).tolist() for t in np.arange(sides)*tau/sides]
          for p,a,b in zip(pts,across,normal)]
    for a,b in zip(rows,rows[1:]+rows[:int(closed)]):
        join(m,a,b)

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

zone='rack'
for i in range(5):
    x=i*.68
    line=[(x,0,-.33)]+[(x,.54+.33*sin(j*tau/16),-.33*cos(j*tau/16)) for j in range(9)]+[(x,0,.33)]
    tube('zinc',line,.023)
    if i!=2:
        bicycle(x+.14,.11*(-1)**i,('bronze','zinc','iron','iron','bronze')[i])

zone='fence'
rail((0,0,0),(3,0,0))

# Botanical kinds carry poses only. Groundcover stays local to this bake.
botanical=('oak','gum','sycamore','pine','cypress','palm','grass','rosette','hedge')

import shapely as shp
from matplotlib.textpath import TextPath

def triangles(m,poly,y):
    for t in shp.constrained_delaunay_triangles(poly).geoms:
        pts=list(shp.orient_polygons(t,exterior_cw=True).exterior.coords)[:3]
        face(m,*[(x,y,z) for x,z in pts])

def label(text,x,y,z,width):
    path=TextPath((0,0),text,size=1)
    bounds=path.get_extents()
    geom=shp.Polygon()
    for line in path.to_polygons():
        geom=geom.symmetric_difference(shp.Polygon(line).buffer(0))
    for t in shp.constrained_delaunay_triangles(geom).geoms:
        face('surf',*[(x-(u-bounds.xmin)*width/bounds.width,y+v*width/bounds.width,z)
                      for u,v in list(t.exterior.coords)[:3]])

def sign(x,z,text):
    for dx in (-.78,.78):
        member('cedar',(x+dx,-.48,z),(x+dx,1.46,z),.12)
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
    def ground(u,v):
        h=grade+.013 if zone=='Lookout' else grade-.025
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
zone='Lookout'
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

def ground_area(*surfaces):
    # Project the actual walkway triangles, including bends and landings.
    return shp.union_all([shp.Polygon([(x,z) for x,_,z in tri])
                          for key in surfaces for tri in groups[key]])

grass_rng=np.random.default_rng(6570)
def lawn(target,allowed,y=grade):
    # Stagger the rows and jitter both ground axes independently. The loader
    # normalizes each tiller mesh to this side length without scaling height.
    x,z,X,Z=target.bounds
    tiles=[]
    shp.prepare(allowed)
    def sow(u,v,scale):
        yaw=grass_rng.uniform(0,tau)
        side=scale*1.38
        # Round just as the packet writer does before testing rotated corners.
        u,v,yaw,side=map(float,np.float32([u,v,yaw,side]))
        a,b=.5*side*cos(yaw),.5*side*sin(yaw)
        tile=shp.Polygon([(u+i*a+j*b,v-i*b+j*a) for i,j in ((1,1),(-1,1),(-1,-1),(1,-1))])
        if not allowed.covers(tile):return False
        placements['grass'].append((u,y,v,yaw,side))
        tiles.append(tile)
        return True

    pitch=1.10
    for j,v in enumerate(np.arange(z+.45,Z+.1,.94)):
        for u in np.arange(x+.27+(j%2)*pitch/2,X+.1,pitch):
            dx,dz=grass_rng.uniform(-.24,.24,2)
            if shp.contains_xy(target,u+dx,v+dz):
                sow(u+dx,v+dz,1.18)

    # Offset edge tiles into the lawn so they overlap the next row. Only
    # trim a patch when the full square cannot fit against a tight bend.
    boundary=allowed.boundary
    gaps=target-shp.union_all(tiles)
    while gaps.area>1e-6:
        previous_area=gaps.area
        added=len(tiles)
        for part in shp.get_parts(gaps):
            if part.area<1e-10:continue
            p=part.representative_point()
            edge=shp.shortest_line(boundary,p)
            clearance=edge.length
            nx,nz=(np.array(p.coords[0])-edge.coords[0])/clearance
            for scale in (1.18,.9,.65,.45):
                offset=.61*scale
                jitter=.05*scale
                dx,dz=grass_rng.uniform(-jitter,jitter,2)
                if sow(p.x+nx*offset+dx,p.y+nz*offset+dz,scale):break
            else:
                # The diagonal, including jitter, must fit inside the clearance.
                jitter=min(.24,clearance*.18)
                dx,dz=grass_rng.uniform(-jitter,jitter,2)
                scale=min(1.18,(clearance-hypot(dx,dz))*.99)
                if not sow(p.x+dx,p.y+dz,scale):
                    raise ValueError(f'Cannot cover lawn at {p}')
        gaps-=shp.union_all(tiles[added:])
        if gaps.area>=previous_area:
            raise ValueError(f'Grass coverage stalled at {gaps.bounds}')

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
place('palm',24.4,55.5,.8,1.33,grade+.013)
place('palm',14.2,36,2,1.21,grade+.013)
for x,z,scale in [(36.5,33.5,1.05),(44,35,1.02),(32,8,1.12),(24,6,1.2)]:
    place('palm',x,z,x,scale)
for i in range(45):
    place('sage',13.2+.5*sin(i),25+i,i,.73)
    place('iceplant',28.7+.48*cos(i),25+i,-i,.94)
for i in range(14):
    place('iceplant',21+i*.57,72+.4*sin(i),i,1.2)
zone='Capps'
path=ring(-40,46,30,21,0)
loop('dg',[(x,grade+.025+.28*sin((x+76)*.15)**2*sin((z-20)*.12)**2,z) for x,_,z in path],2.15)
sign(-56,25,'WALTER CAPPS PARK')
place('cypress',-61,56)
place('picnic',-36,63)
zone='Edge'
ribbon('dg',[(221,grade,67),(221,grade,93)],2.5)
zone='Anisq'
loop('stone',ring(180,-75,18,15,.5),1.7)
ribbon('cedar',[(175,.49,-60),(180,.54,-60),(185,.49,-60)],2.1)
for k in (-59,-61):
    rail((175,.49,k),(185,.49,k))
for i in range(4):
    ribbon('stone',ring(180,-75,8+i*1.7,8+i*1.7,-.12+i*.15)[:32],1.4)

# A shared radial parameter keeps the shallow beach, eroded lip and
# elevated trail nested even at the narrow inlets.
zone='Lagoon'
shore,shallows,shelf,rim,trail=[],[],[],[],[]
samples=320
for i in range(samples):
    a=i*tau/samples
    swell=.057*(sin(3*a)+cos(5*a))+.025*sin(9*a)
    ripple=.95*sin(17*a)+.56*cos(31*a)+.31*sin(49*a)
    def bank(rx,rz,y,jitter):
        return (722+(rx*(1+swell)+jitter*ripple)*cos(a),y,
                164+(rz*(1+swell)+jitter*ripple)*sin(a))
    shore.append(bank(154,37,-2.2,1))
    shallows.append(bank(155.4,38.15,-1.93+.11*cos(19*a),.93))
    shelf.append(bank(159,40.6,-1.11+.24*sin(13*a),.68))
    rim.append(bank(163,44,grade,.26))
    trail.append(bank(168,47,grade+.024,.07))
join('ochre',shore,shallows)
join('dg',shallows,shelf)
join('sward',shelf,rim)
loop('dg',trail,2.7)
for offset in (-1.36,1.36):
    edge=shp.LinearRing([(x,z) for x,_,z in trail])
    path=shp.Polygon(edge).buffer(offset,quad_segs=2).exterior.coords
    for a,b in zip(path,path[1:]):
        member('cedar',(a[0],grade+.024,a[1]),(b[0],grade+.024,b[1]),.075,.105)
# Triangulate in local cells. A fan from the centre produces hundreds of
# long, thin water triangles which otherwise split into separate chunks.
waterline=shp.Polygon([(x,z) for x,_,z in shore])
assert waterline.is_valid
for x in range(540,900,40):
    for z in range(100,220,40):
        triangles('water',waterline.intersection(shp.box(x,z,x+40,z+40)),-2.2)
for i,p in enumerate(shore):
    a=i*tau/samples
    x,y,z=trail[i]
    if abs(x-618.5)<6:continue
    u,v=x+4.8*cos(a),z+4.8*sin(a)
    if i%3==0 and 104<v<219:
        place(('gum','oak','pine','palm','cypress')[i//3%5],u,v,a,.86+.18*sin(i))
    if i%11==0 and 110<v<215 and abs(u-618.5)>12:
        place('hedge',u,v,atan2(47*cos(a),168*sin(a)),.57)
        place('rosette',u+1.2*cos(a),v+1.2*sin(a),atan2(47*cos(a),168*sin(a)),.75)
    if abs(p[0]-618.5)<3:continue
    for j in range(1+int(sin(11*a)>.05)*2):
        w=(j+.28)/3
        x,y,z=np.array(p)*(1-w)+np.array(shore[i-1])*w
        place('reed',x,z,a+j,.96+.28*sin(i+j),y-.055)
        if cos(13*a)>.15:
            place('rock',x+.45*cos(a),z+.45*sin(a),a+j,.79+.35*cos(i+j),y+.04)
    x,y,z=shelf[i]
    place('sage',x,z,a,.94+.21*sin(i),y-.04)
    if i%2==0:place('iceplant',x+.36*cos(a),z+.36*sin(a),a,1.32,y+.01)
for i in range(45):
    k=113+i*2.3
    for j in range(10):
        t=k-.23*4.5+.23*j
        member('cedar',(617,grade+.065,t),(620,grade+.065,t),.225,.15)
for x in (617,620):
    member('cedar',(x,grade-.17,112),(x,grade-.17,215),.19,.34)
    rail((x,grade+.14,112),(x,grade+.14,215))
    for z in range(121,214,6):
        member('cedar',(x,-3.1,z),(x,grade,z),.24)
# Tie the trail rim to the south lip. Recess the weak layer beneath the cap
# and fan the toe outward into sediment at the Pacific datum.
zone='Point'
previous=None
for j in range(181):
    x=540+2*j
    swell=1.8*sin(j*.22)+1.3*cos(j*.09)+.35*sin(j*1.41)
    toe=229+swell
    section=[(x,grade,220),(x,-.56,221+.32*swell),(x,-1.24,221.4+.32*swell),
             (x,-1.5,220.9+.32*swell),(x,-3.84+.23*cos(j),222.4+.6*swell),
             (x,-4.1+.23*cos(j),223.1+.6*swell),(x,-6.5+.5*sin(j),224+swell),
             (x,-7.14+.5*sin(j),225+swell),(x,-9.86,toe),(x,-10.94,toe+9)]
    if previous:
        for k in range(len(section)-1):
            face(('sward','dg','stone','dg','stone','dg','stone','dg','dg')[k],
                 previous[k],previous[k+1],section[k+1],section[k])
    previous=section
zone='Campus'
plaza=shp.box(726,-15,760,25)
land=shp.box(448,-160,920,220)-shp.Polygon([(x,z) for x,_,z in rim])-plaza-shp.box(448,87,455,96)
for x in range(448,920,24):
    for z in range(-160,220,24):
        triangles('sward',land.intersection(shp.box(x,z,x+24,z+24)),grade)
for x in range(595,878,14):
    if x>600:
        u=x+3 if min(abs(x-c) for c in (604,706,782))<3 else x
        place('palm',u,83,x,1.22)
    if abs(x-618)>4:place('palm',x,99,-x,1.1)
# Cienaga, Tecolote, Jalama, Arguello and Miranda already exist in IVE4.
# Bend the carriageway inland of their measured footprints.
ocean=[(448,-.46,91.77),(456,-.30,91.77),(467,-.30,88),(474,-.30,80),
       (476,-.30,61),(482,-.30,52),(491,-.30,48),(563,-.30,48),
       (573,-.30,51),(580,-.30,59),(586,-.30,79),(596,-.30,89),
       (607,-.30,91.77),(880,-.30,91.77)]
ribbon('bitumen',ocean,9)
ribbon('stripe',[(x,y+.008,z) for x,y,z in ocean],.14)
zone='Cycleways'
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
zone='Henley'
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

def pier(x,z,y,top,r=.31):
    # Bush-hammered chamfered shaft, battered foot and splayed capital.
    prev=None
    for h,s in [(y,1.18),(y+.18,1.18),(y+.28,1),(top-.39,.89),(top-.11,1.12),(top,1.12)]:
        row=[(x+r*u*s,h,z+r*v*s) for u,v in
             [(-1,-.78),(-.78,-1),(.78,-1),(1,-.78),(1,.78),(.78,1),(-.78,1),(-1,.78)]]
        if prev:join('precast',row,prev)
        prev=row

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

def facade(x,z,X,Z,stories,dorm):
    base=grade+.45
    roof=base+stories*3.42
    corners=[(x,z),(X,z),(X,Z),(x,Z)]
    floor('surf',x,z,X,Z,base)
    for i,(u,v) in enumerate(corners):
        a,b=corners[i-1]
        length=hypot(u-a,v-b)
        count=round(length/3.65)
        def pt(t,y,d=0):
            return (a+((u-a)*t+(v-b)*d)/length,y,b+((v-b)*t-(u-a)*d)/length)
        def strip(m,h,d,H,D):
            face(m,pt(-D,H,D),pt(length+D,H,D),pt(length+d,h,d),pt(-d,h,d))
        strip('precast',grade-.12,0,base,0)
        for j in range(count):
            p,_,q=pt(j*length/count,base)
            pier(p,q,base,base+3.31)
        for k in range(stories):
            y=base+k*3.42
            arcade=1.88 if k==0 else 0
            sill=.12 if k==0 else .78
            for j in range(count):
                step=(length-2*arcade)/count
                l=arcade+j*step
                r=l+step
                def panel(m,h,d,H,D):
                    face(m,pt(l,y+H,D-arcade),pt(r,y+H,D-arcade),
                         pt(r,y+h,d-arcade),pt(l,y+h,d-arcade))
                panel('stone',0,0,sill,0)
                panel('precast',sill,0,sill,-.205)
                panel('pane',sill,-.205,2.91,-.205)
                panel('iron',sill,-.63,2.91,-.63)
                panel('precast',2.91,-.205,2.91,0)
                panel('stone',2.91,0,3.42,0)
                for f in ([l,r] if j==count-1 else [l]):
                    face('precast',pt(f,y+sill,-arcade),pt(f,y+sill,-arcade-.205),
                         pt(f,y+2.91,-arcade-.205),pt(f,y+2.91,-arcade))
                bars=[l,l+step/3,l+2*step/3]
                if j==count-1:bars.append(r)
                for f in bars:
                    member('bronze',pt(f,y+sill,-arcade-.16),pt(f,y+2.91,-arcade-.16),.058,.106)
                for h in (sill+.035,2.33,2.875):
                    member('bronze',pt(l,y+h,-arcade-.16),pt(r,y+h,-arcade-.16),.097,.052)
                if k:
                    member('precast',pt(l,y+.03),pt(l,y+3.33),.245,.245)
                    if zone in ('Library','Cheadle','NorthHall','NorthWing') and j%3!=1:
                        for offset in (.11,.89):
                            f=l+step*offset
                            member('precast',pt(f,y+.64,.18),pt(f,y+3.17,.18),.119,.48,.87)
                    if dorm:
                        member('cedar',pt(l,y+2.92,.27),pt(r,y+2.92,.27),.57,.132)
            if k==0:
                # Mitred soffits close the corners without double faces.
                face('surf',pt(-.52,base+3.29,.52),pt(length+.52,base+3.29,.52),
                     pt(length-1.88,base+3.29,-1.88),pt(1.88,base+3.29,-1.88))
                strip('precast',base+3.29,.52,base+3.505,.52)
                strip('surf',base+3.505,.52,base+3.505,0)
            if k>1:
                strip('precast',y-.13,0,y-.13,.51)
                strip('stone',y-.13,.51,y+.085,.51)
                strip('surf',y+.085,.51,y+.085,0)
        strip('surf',roof-.18,0,roof-.18,1.03)
        strip('precast',roof-.18,1.03,roof,1.03)
        if not dorm:strip('surf',roof,1.03,roof,0)
        if dorm:
            for f in np.arange(.2,length,.58):
                member('cedar',pt(f,roof-.12),pt(f,roof-.43,1.04),.105,.158,.74)
        else:
            strip('stone',roof,0,roof+.59,0)
            strip('stone',roof+.59,-.24,roof,-.24)
            member('zinc',pt(0,roof+.59,-.11),pt(length,roof+.59,-.11),.34,.081)
    # Wide entrance flight with nosings, two returns and paired rails.
    cx=(x+X)/2
    for j in range(3):
        y=base-.15*j
        v=Z+.19+j*.38
        member('precast',(cx-3,y-.08,v),(cx+3,y-.08,v),.38,.16)
        member('surf',(cx-3,y-.02,v+.195),(cx+3,y-.02,v+.195),.045,.038)
    for s in (-1,1):
        u=cx+s*2.78
        for v,y in [(Z-.36,base),(Z+1.46,grade)]:
            tube('bronze',[(u,y,v),(u,y+.91,v)],.028)
        tube('bronze',[(u,base+.91,Z-.65),(u,base+.91,Z-.05),
                       (u,grade+.91,Z+1.23),(u,grade+.91,Z+1.74)],.031)
        bed(cx+s*(X-x)*.34,Z+1.55,(X-x)*.27,2.18,grade)
    if dorm:
        # Four planes meeting a short ridge, with rolled tile hip starters.
        mid=(z+Z)/2
        a,b,c,d=[(u,roof,v) for u,v in [(x-1.04,z-1.04),(X+1.04,z-1.04),
                                           (X+1.04,Z+1.04),(x-1.04,Z+1.04)]]
        p,q=(x+(Z-z)*.43,roof+2.8,mid),(X-(Z-z)*.43,roof+2.8,mid)
        for pts in [(a,p,q,b),(b,q,c),(c,q,p,d),(d,p,a)]:
            face('clay',*pts)
        for start,end,left in [(a,b,p),(d,c,p),(a,d,p),(b,c,q)]:
            length=hypot(end[0]-start[0],end[2]-start[2])
            for dist in np.arange(.13,length,.255):
                # Barrel crowns end at the hip line on the two triangular skirts.
                span=abs(left[0]-start[0]) if start[2]==end[2] else length*.5
                t=min(1,dist/span,(length-dist)/span)
                foot=np.array(start)+(np.array(end)-start)*dist/length
                shift=np.array([0.,2.8,0.])
                axis=2 if start[2]==end[2] else 0
                shift[axis]=left[axis]-start[axis]
                tube('clay',[foot,foot+shift*t],.058,axis=(0,1,0),sides=6)
        for u,v in [(a,p),(d,p),(b,q),(c,q),(p,q)]:
            tube('clay',[u,v],.119,axis=(0,1,0),sides=10)
    else:
        floor('precast',x,z,X,Z,roof)
        for side in (-1,1):
            for j in range(9):
                h=roof+.14+j*.17
                v=(z+Z)/2+side*2.95
                member('zinc',(cx-4.75,h,v),(cx+4.75,h,v),.12,.142)
                u=cx+side*4.75
                member('zinc',(u,h,v),(u,h,v-side*5.9),.12,.142)
            for u in (cx-4.69,cx,cx+4.69):
                member('bronze',(u,roof,v),(u,roof+1.59,v),.13)

zone='Manzanita'
for x,z,stories in [(458,106,2),(461,128,3),(533,106,2)]:
    facade(x,z,x+18,z+14,stories,True)
    ribbon('stone',[(x+20,-.309,z+6),(x+20,-.309,84)],2.8)
    for k in range(3):
        place('palm',x+22,z+4-8*k,x+k,.9)
zone='Library'
facade(792,-38,819,19,6,False)
zone='UCen'
facade(660,-24,697,21,3,False)
# Vault intrados, spandrels and the raised outer archivolt. A shared
# coordinate system serves both the podium walk and the bell openings.
def arcade(point,width,bays,base,spring,top,depth):
    step=width/bays
    radius=step*.384
    for i in range(bays):
        mid=(i+.5)*step-width/2
        for side in (-1,1):
            l,r=mid+side*radius,mid+side*step/2
            for d in (0,-depth):
                face('precast',point(l,base,d),point(r,base,d),point(r,top,d),point(l,top,d))
            face('stone',point(l,base,0),point(l,spring,0),point(l,spring,-depth),point(l,base,-depth))
        for j in range(20):
            a,b=j*tau/40,(j+1)*tau/40
            def arch(t,d,dr=0):
                return point(mid+(radius+dr)*cos(t),spring+(radius+dr)*sin(t),d)
            face('stone',arch(a,0),arch(b,0),arch(b,-depth),arch(a,-depth))
            for d in (0,-depth):
                face('precast',arch(a,d),arch(b,d),point(mid+radius*cos(b),top,d),point(mid+radius*cos(a),top,d))
            face('stone',arch(a,0),arch(a,.08),arch(b,.08),arch(b,0))
            face('stone',arch(a,.08),arch(a,.08,.16),arch(b,.08,.16),arch(b,.08))
            face('stone',arch(a,.08,.16),arch(a,0,.16),arch(b,0,.16),arch(b,.08,.16))

zone='Plaza'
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
    place('palm',u,1,u,1.39,-2.07)
    place('bench',u+2,3.7,y=-2.45)
    place('bench',u-2,3.7,y=-2.45)
    place('bollard',u-6,4,y=-2.45)
    place('rack',u-1.36,12,y=-2.45)

zone='Storke'
for direction in (-1,1):
    mid=5+direction*12.5
    for u in (716,722):
        arcade(lambda t,y,d:(u+d,y,mid+t),15,3,grade,2.43,5.02,.69)
    member('stone',(718.655,5.21,mid-7.5),(718.655,5.21,mid+7.5),6.98,.38)
    for u in (715.38,721.93):
        member('surf',(u,5.44,mid-7.5),(u,5.44,mid+7.5),.28,.13)
# Fluted shaft and three arched openings on each belfry face.
for side in range(4):
    a=side*tau/4
    def wall(u,h,d=0):
        return 719+u*cos(a)-(5+d)*sin(a),h,5+u*sin(a)+(5+d)*cos(a)
    arcade(wall,10,3,39.8,48.98,50.8,.78)
    for j in range(28):
        l=-5+j*10/28
        r=l+10/28
        for bottom,top in [(grade,39.8),(50.8,52.65)]:
            for u,v,d,e in [(l,l+.057,0,.086),(l+.057,r-.057,.086,.086),(r-.057,r,.086,0)]:
                face('precast',wall(u,bottom,d),wall(v,bottom,e),wall(v,top,e),wall(u,top,d))
    for y in (10.4,20.2,30,39.8,50.8,52.65):
        member('stone',wall(-5,y,.074),wall(5,y,.074),.098,.11)
for h in (39.8,52.65):
    floor('stone',714,0,724,10,h)
for y in (41,45,48.5):
    for x in (716,719,722):
        member('bronze',(x,y+1.5,1),(x,y+1.5,9),.11)
        for z in (2,5,8):
            prev=None
            for r,h in [(.7,0),(.69,.09),(.48,.27),(.34,.93),(.23,1.12),(.07,1.16),(.07,1.5)]:
                row=ring(x,z,r,r,y+h,16)
                if prev:join('bronze',row,prev)
                prev=row

zone='Pacific'
# Continue the existing animated nearshore strip, with a submerged overlap.
for x in range(-400,1300,50):
    X=min(1300,x+50)
    def edge(u):
        return min(222,87+.13*max(0,u)+min(1,max(0,(u-280)/240))*68)
    for j in range(24):
        def sea(u,i):
            return (u,-10.5,edge(u)+(1100-edge(u))*i/24)
        face('water',sea(x,j),sea(x,j+1),sea(X,j+1),sea(X,j))

zone='Ynez'
# Two overlapping watersheds with broad saddles and foothill spurs.
previous=None
for j in range(25):
    row=[]
    d=700*j/24
    for i in range(65):
        x=-650+2300*i/64
        front=(63+19*sin(x*.014)+9*cos(x*.029))*np.exp(-((d-214-46*sin(x*.009))/131)**2)
        back=(139+17*cos(x*.011)+10*sin(x*.023))*np.exp(-((d-478-55*cos(x*.007))/166)**2)
        row.append((x,(front+back)*min(1,d/90)-1,-520-d))
        if previous and i:
            face('ridge',previous[i-1],previous[i],row[i],row[i-1])
    previous=row
zone='Plain'
for x in range(-650,1650,62):
    for z in range(-550,-160,65):
        floor('chaparral',x,z,min(x+62,1650),z+65,-.44)

zone='rock'
last=None
for y,r in [(-.43,.63),(.04,1),(.42,.81),(.58,.49),(.63,.015)]:
    row=ring(y*.2,0,r,.71*r,y,11,.115)
    if last:join('granite',row,last)
    last=row
for zone in ('iceplant','reed','sage'):
    for i in range(38):
        a=i*2.4
        r=.53+.23*sin(i*7)
        w=.014 if zone=='reed' else .042 if zone=='sage' else .054
        def blade(t,s):
            h=r*(1.72*t-.43*t*t if zone=='reed' else 1.42*t-.63*t*t if zone=="sage" else .68*t-.47*t*t)
            reach=r*(.57*t+.22*sin(i) if zone=='reed' else t)
            return (reach*cos(a)-w*s*sin(a),h+.03*(1-abs(s)),reach*sin(a)+w*s*cos(a))
        for s in (-1,1):
            mat='sage' if i%3 else 'leaf'
            for k in range(8):
                t,u=k/8,(k+1)/8
                quad=(blade(t,0),blade(u,0),blade(u,s*sin(3.07*u+.05)),blade(t,s*sin(3.07*t+.05)))
                face(mat,*(quad if s<0 else quad[::-1]))

for zone,profile in [('lamp',[(0,.18),(.12,.18),(.19,.11),(.58,.09),(3.8,.057),(3.92,.18),(4.12,.32),(4.16,.34),(4.25,.025)]),
                     ('bollard',[(0,.135),(.09,.135),(.12,.096),(.8,.096),(.85,.11),(.91,.085),(.94,.004)])]:
    last=None
    for h,r in profile:
        row=ring(0,0,r,r,h,12)
        if last:join('surf' if h in (4.12,.85) else 'bronze',row,last)
        last=row
for zone,x,z,w,d,h in [('StudentResource',615,-15,31,27,3),('Campbell',626,-85,42,30,2),
                        ('Corwin',651,34,39,20,2),('Cheadle',704,-84,55,19,5),
                        ('NorthHall',793,-83,21,39,3),('NorthWing',814,-83,38,18,3)]:
    facade(x,z,x+w,z+d,h,zone=='Corwin')
zone='Promenade'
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
for x,z,X,Z in [(710,-17,726,26),(726,-22,760,-15),(760,-22,776,30),(726,25,760,30)]:
    floor('brick',x,z,X,Z,grade+.029)
    for u in range(x+1,X,6):
        floor('surf',u,z,u+.44,Z,grade+.035)
    for v in range(z+2,Z,6):
        floor('surf',x,v,X,v+.42,grade+.041)
for x in (715,731,754,765):
    for z in (-19.16,28):
        bed(x,z,9.25 if x==765 else 10.6,3.85,grade+.029)
        place('palm',x,z,x,1.44,grade+.409)
        place('bench',x+2,z+2.12,y=grade+.029)
for z in (-10,5,19):
    bed(765,z,8.15,4,grade+.029)
    place('palm',765,z,z,1.48,grade+.409)
    place('bench',763,z+2.17,y=grade+.029)
    place('lamp',769,z+2.1,y=grade+.029)
lookout=shp.box(12,24,30,74)
path=ground_area(('Lookout','dg'),('Camino','stone'))
lawn(lookout-path-ground_area(('Lookout','cedar')),lookout.buffer(.14)-path.buffer(.003),grade+.013)

# Plant both sides of each boardwalk approach, stopping at the curved
# lagoon trail and the sloping shoreline. Leave the raised deck clear.
paving=ground_area(('Promenade','stone'),('Promenade','brick'),('Cycleways','bitumen'),
                   ('Lagoon','dg'),('Campus','bitumen'))
campus=land-paving.buffer(.025)-shp.box(616.84,111.8,620.16,215.2)
plantable=campus.buffer(-.35)
for limits in [(711,-34,715,-23),(755,-35,760,-23),(700,1,705,19),
               (746,30,769,52),(750,52,777,60),
               (611,111,626,139),(611,187,626,215),
               (626,109,652,113),(682,110,705,114),(715,106,751,110),(757,104,780,108)]:
    patch=shp.box(*limits).intersection(plantable)
    if not patch.is_empty:lawn(patch,campus)
for x in range(621,841,14):
    place('lamp',x,-41)
    place('lamp',x,59)
for x in (653,690,787,823):
    place('rack',x,21 if x>780 else 28)
for x in (733,747,762):
    place('rack',x,-16.04,y=grade+.029)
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
        if z==127 and x<485:continue
        if z==106 and x<560:continue
        if z==75 and 557<x<568:v=70
        place(('gum','pine','oak','palm')[u%7%4],x,v,u,.79+.21*sin(x*.4))

def split(tris):
    extent=np.ptp(tris.reshape(-1,3),axis=0)
    if np.linalg.norm(extent)<94 and len(tris)<=19000:
        yield tris
        return
    if len(tris)==1:
        t=tris[0]
        i=np.argmax(np.linalg.norm(t-np.roll(t,-1,axis=0),axis=1))
        a,b,c=np.roll(t,-i,axis=0)
        tris=np.array([(a,(a+b)/2,c),((a+b)/2,b,c)])
    centers=tris.mean(1)
    order=centers[:,np.argmax(np.ptp(centers,axis=0))].argsort()
    for part in np.array_split(tris[order],2):
        yield from split(part)

def bake():
    chunks=[]
    def packet(label,m,rgb,group,poses):
        values=np.asarray(poses,dtype='<f4')
        assert 0<len(poses)<=500 and values.shape==(len(poses),5)
        assert np.isfinite(values).all() and abs(values).max()<=2500 and np.all(values[:,4]>0)
        assert len(label)<48 and len(m)<16
        chunks.append(struct.pack('<48s16s3f3I',label.encode(),m.encode(),*rgb,len(group),len(poses))+
                      group.tobytes()+values.tobytes())
    for (name,m),faces in groups.items():
        poses=placements.get(name,[(0,0,0,0,1)])
        rgb=palette[m]
        tris=np.asarray(faces,dtype='<f4')
        assert np.isfinite(tris).all() and abs(tris).max()<=2500,(name,m)
        normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        tris=tris[np.linalg.norm(normal,axis=1)>1e-8]
        if not len(tris):continue
        cells=defaultdict(list)
        cell=60 if name in ('Ynez','Pacific') else 40
        for i,key in enumerate(np.floor(tris.mean(1)[:,[0,2]]/cell).astype(int)):
            if name=='Plain':
                key=(i//2,)
            elif name=='Ynez':
                key=(i//256,(i//4)%32)
            cells[tuple(key) if name not in placements else ()].append(i)
        for ids in cells.values():
            for group in split(tris[ids]):
                assert 0<len(group)<=19000
                for start in range(0,len(poses),500):
                    tag=f'{name}.{len(chunks)}'
                    packet(tag,m,rgb,group,poses[start:start+500])
    for kind in botanical:
        poses=placements[kind]
        for start in range(0,len(poses),500):
            # Grass tag 1 uses (x, soilY, z, yaw, side) instead of depth and width.
            packet(kind+'.poses','botanical',(0,0,0,int(kind=='grass')),np.empty(0),poses[start:start+500])
    assert 0<len(chunks)<=4096
    data=struct.pack('<4sI',b'IVC2',len(chunks))+b''.join(chunks)
    (ROOT/'assets/isla_vista/coast.ivc').write_bytes(data)
    print(len(chunks),'chunks',len(data),'bytes,',len(placements['grass']),'grass poses')

if __name__=='__main__':
    bake()
