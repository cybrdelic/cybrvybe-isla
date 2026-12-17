"""Bake the coastal district. Coordinates are world metres, Y up."""
from collections import defaultdict
from math import sin, cos, tau, hypot, atan2
from pathlib import Path
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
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
    'bronze': (.19,.114,.044,0), 'pane': (.019,.028,.043,0),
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

def pier(x,z,y,top,r=.31):
    # Bush-hammered chamfered shaft, battered foot and splayed capital.
    prev=None
    for h,s in [(y,1.18),(y+.18,1.18),(y+.28,1),(top-.39,.89),(top-.11,1.12),(top,1.12)]:
        row=[(x+r*u*s,h,z+r*v*s) for u,v in
             [(-1,-.78),(-.78,-1),(.78,-1),(1,-.78),(1,.78),(.78,1),(-.78,1),(-1,.78)]]
        if prev:join('precast',row,prev)
        prev=row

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


def select(name):
    global zone
    zone=name

def bevel(m,a,b,w,h,r,groove=False):
    # Constant-depth decking profile, cut across the span.
    x,y,z=a
    X,Y,Z=b
    d=hypot(X-x,Z-z)
    u,v=(Z-z)/d,(x-X)/d
    l=w/2
    edges=[(-l+r,-h),(l-r,-h),(l,-h+r),(l,-r),(l-r,0)]
    if groove:
        for c in (.34*w,.22*w):
            edges.extend([(c+.007,0),(c,-.006),(c-.007,0)])
    edges.extend([(-l+r,0),(-l,-r),(-l,-h+r)])
    def row(p):
        return [(p[0]+u*t,p[1]+k,p[2]+v*t) for t,k in edges]
    lo,hi=row(a),row(b)
    join(m,lo,hi)
    for points in (lo[::-1],hi):
        for j in range(1,len(points)-1):
            face(m,points[0],points[j],points[j+1])
