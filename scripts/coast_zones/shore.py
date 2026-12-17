"""Shore sections follow the existing recesses and surveyed intertidal sand."""
from math import sin, cos, tau, hypot
import numpy as np
from scipy.ndimage import maximum_filter1d, gaussian_filter1d
from .mesh import grade, select, face, member, join, tube, place, groups, bevel, floor, ribbon
from .survey import block_faces, Surface, probe

SITES = [('Camino',21,66,81.4,88),('East',223,93,108.1,114),('West',-16,70,78.9,98)]


def lip_profile(rock,xs):
    # Envelope of the imported cliff, including its irregular wave-cut toe.
    p=rock.reshape(-1,3)
    idx=np.rint((p[:,0]-xs[0])/(xs[1]-xs[0])).astype(int).clip(0,len(xs)-1)
    def edge(mask):
        v=np.full(len(xs),-np.inf)
        np.maximum.at(v,idx[mask],p[mask,2])
        good=np.isfinite(v)
        v=np.interp(xs,xs[good],v[good])
        return gaussian_filter1d(maximum_filter1d(v,5),2)
    return edge(p[:,1]>-1.5),edge(p[:,1]<-8)


def bluff(point,rock):
    select('Point' if point else 'Bluff')
    rng=np.random.default_rng(118+int(point))
    xs=np.linspace(540,920,1361) if point else np.linspace(-85,260,2465)
    if point:
        lips=222+.74*np.sin(xs*.19)+.7*np.sin(xs*.13)
        toes=lips+6.8+1.3*np.cos(xs*.24)
    else:
        lips,toes=lip_profile(rock,xs)
    rills=np.zeros(len(xs))
    for a in rng.uniform(xs[0],xs[-1],125):
        rills+=rng.uniform(.16,.72)*np.exp(-((xs-a)/rng.uniform(.21,.93))**2)
    # Drift the runoff channels laterally between beds. Hard sandstone
    # benches project over softer, undercut siltstone and fan out at the toe.
    if not point:
        for a in rng.uniform(-82,257,270):
            rills+=rng.uniform(.06,.29)*np.exp(-((xs-a)/rng.uniform(.10,.44))**2)
    previous=None
    materials=['sward','ochre','dg','stone','ochre','stone','dg','stone','ochre','dg','stone','dg','dg']
    for i,(x,lip,toe) in enumerate(zip(xs,lips,toes)):
        ripple=.21*sin(1.4*x)+.1*cos(3.1*x)+rng.uniform(-.08,.08)
        run=.24*sin(.39*x)+.17*sin(.93*x)
        cap=lip+.43+ripple*.45
        wall=toe+.63+.09*sin(x*2.2)
        if not point:
            for _,cx,_,cz,_ in SITES:
                if abs(x-cx)<8:
                    wall=min(wall,cz+1.89+max(0,abs(x-cx)-5)*1.1)
        def bed(h,t,relief):
            return (x,h+run*(.38+abs(h)*.065)+.13*ripple,
                    cap+(wall-cap)*t+relief+(.17< t <.96)*(ripple-.77*rills[i]))
        section=[(x,grade,220 if point else lip-2.2),
                 (x,grade+.025*sin(x),cap),(x,-.72+.08*run,cap+.15),
                 bed(-1.03,.06,-.38),bed(-2.46,.21,.16),bed(-2.68,.25,-.16),
                 bed(-4.16,.38,.12),bed(-4.51,.42,.35),bed(-5.82,.57,.15),
                 bed(-6.11,.58,-.13),bed(-6.39,.6,.36),bed(-7.78,.73,.13),
                 (x,-9.08+.18*run,wall-.12),(x,-10.97,wall+(9 if point else 1.24))]
        if not point:
            detail=[section[0]]
            strata=[]
            for k,m in enumerate(materials):
                a,b=section[k:k+2]
                cuts=(2,2,2,6,2,6,2,5,2,2,6,5,3)[k]
                for step in range(1,cuts+1):
                    f=step/cuts
                    h=a[1]+f*(b[1]-a[1])
                    z=a[2]+f*(b[2]-a[2])
                    if 1<=k<=11:
                        phase=1.18*h+.36*sin(x*.48)
                        shift=1.35*sin(phase+x*.62)+.55*cos(2.4*h-x*.31)
                        channel=np.interp(i+shift,np.arange(max(i-4,0),min(i+5,len(xs))),
                                          rills[max(i-4,0):i+5])
                        band=.058*sin(x*1.45+h*.45)+.028*cos(2.8*x+1.3*h)
                        h+=min(.55,abs(b[1]-a[1]))*.28*band
                        z+=.24+(.58*rills[i] if 3<=k<=10 else 0)-min(.65,channel)*.52
                        # Smooth undulating Monterey-shale strata shelves (eliminates harsh sawtooth shadow teeth!)
                        z+=band+.055*sin(2.6*h+.55*sin(x*.75))+.032*cos(1.9*x-2.1*h)
                        if k in (3,6,9):z+=.085*sin(f*3.14159)
                        if k in (4,7,10):z-=.095*(1-f)
                        if k==11:z-=.16*f
                        for _,cx,_,cz,_ in SITES:
                            if abs(x-cx)<6:z=min(z,cz-1.19+max(0,abs(x-cx)-4.5))
                    drift=.024*sin(1.8*h+.55*x) if 1<=k<=11 else 0
                    detail.append((x+drift,h,z))
                    strata.append('granite' if m=='stone' else m)
            section=detail
        else:strata=materials
        if previous:
            for j,m in enumerate(strata):
                face(m,previous[j],previous[j+1],section[j+1],section[j])
            # Authentic coastal soldier-pile timber lagging seawall (stacked beveled horizontal planks + galvanized steel H-piles!)
            stride=2 if point else 6
            if i%stride:
                previous=section
                continue
            a,b=xs[i-stride],x
            top_base=-8.52+.065*run
            # 4 stacked horizontal weathered coastal timber lagging planks with recessed shadow reveals
            for pl in range(4):
                ph = -10.35 + pl * 0.45
                if ph > top_base: break
                member('crib', (a, ph, last-.02), (b, ph, wall-.02), .22, .41)
            # Continuous top cap waler & bolted mid waler
            member('cedar', (a, top_base+.24, last+.06), (b, top_base+.24, wall+.06), .26, .12)
            member('cedar', (a, -9.45, last+.10), (b, -9.45, wall+.10), .12, .16)
            # Vertical galvanized steel H-pile soldier beam + tieback plate & hex nuts every span
            if i%(3*stride)==0:
                member('iron', (b, -10.65, wall+.09), (b, top_base+.30, wall+.09), .16, .04)
                member('iron', (b, -10.65, wall+.01), (b, top_base+.28, wall+.01), .05, .14)
                member('bronze', (b, -9.55, wall+.16), (b, -9.35, wall+.16), .16, .16)
                tube('zinc', [(b, -9.45, wall+.16), (b, -9.45, wall+.22)], .028, sides=6)
        previous,last=section,wall
        if i%(3 if point else 6)==0 and (point or all(abs(x-cx)>5 for _,cx,*_ in SITES)):
            place('iceplant',x,cap-.16,x,rng.uniform(.94,1.8),grade-.06)
            if rills[i]>.1:
                place('sage',x,cap-.52,-x,1.16,grade-.05)


def footing(x,z,base,head):
    # Battered cast plinth with 40 mm chamfers and a sloping shoulder.
    prev=None
    for h,r in [(base-.82,.258),(head-.058,.226),(head,.177)]:
        row=[(x+r*u,h,z+r*v) for u,v in
             [(-1,-.8),(-.8,-1),(.8,-1),(1,-.8),(1,.8),(.8,1),(-.8,1),(-1,.8)]]
        if prev:join('precast',row,prev)
        else:
            for j in range(1,7):face('precast',row[0],row[j],row[j+1])
        prev=row
    for j in range(1,7):face('precast',row[0],row[j+1],row[j])


def rinse_post(x,z):
    y=Surface(block_faces('14 · Tide line')).level(x,z)
    footing(x,z,y,y+.23)
    member('cedar',(x,y+.23,z),(x,-7.38,z),.155)


def guard(a,b,approach=False):
    x,y,z=a
    X,Y,Z=b
    length=hypot(X-x,Z-z)
    def p(t,h):
        return (x+t*(X-x),y+t*(Y-y)+h,z+t*(Z-z))
    cuts=np.arange(.4,length-.199,2.6)/length if approach else np.linspace(0,1,1+int(np.ceil(length/1.65)))
    for t in cuts:
        tube('zinc',[p(t,-.12),p(t,1.05)],.034,axis=(0,0,1))
    axis=(Z-z,0,x-X)
    tube('zinc',[p(0,.48),p(1,.48)],.024,axis)
    tube('zinc',[p(0,.48),p(0,1),p(.05/length,1.05),p(1-.05/length,1.05),
                 p(1,1),p(1,.48)],.032,axis,9)


def stair(name,x,start,z,toe,survey):
    select(name)
    local=Surface(survey.near(x,z,24))
    def support(u,v,top):
        near=local.near(u,v)
        base=max(probe(near,u,v))
        high=max(max(probe(near,u+dx,v+dz),default=base)
                 for dx in (-.11,0,.11) for dz in (-.11,0,.11))
        head=min(top,high+.24)
        assert base<top,(name,u,v,base,top)
        footing(u,v,base,head)
        if top>head+.001:
            member('cedar',(u,head,v),(u,top,v),.155)
        return head
    y=grade
    left=x-2.61
    # Lift concrete beach-access approach apron +3.5cm proud of Sea Lookout sward lawn (zero turf bleed!)
    floor('stone',left-1.8,start,left+1,z-.96,y+.035)
    floor('stone',left-1.8,z-.96,left,z+.96,y+.035)
    for X in (left-1.8,left+1):
        guard((X,y,start),(X,y,z-1),True)
    guard((left-1.8,y,z-.96),(left-1.8,y,z+.96))
    guard((left-1.8,y,z+.96),(left,y,z+.96))
    for k in (z-.86,z+.82):
        member('cedar',(left-1.8,y-.18,k),(left+.12,y-.18,k),.22,.34)
        for u in (left-1.63,left-.18):
            support(u,k,y-.32)
        member('cedar',(left-1.63,y-1.63,k),(left-.27,y-.31,k),.105,.167)
    for u in (left-1.64,left-.18):
        member('cedar',(u,y-.19,z-5),(u,y-.19,z+.96),.17,.31)
    for flight,n in enumerate((18,17,18)):
        sign=(-1)**flight
        X=left if flight!=1 else left+5.22
        A=X+sign*n*.29
        B=y-n*9.5/53
        ribbon('cedar',[(X,y,z),(A,B,z)],1.92)
        for j in range(n):
            u=X+sign*(j+.5)*.29
            h=y-j*9.5/53
            bevel('tread',(u,h,z-sign*.97),(u,h,z+sign*.97),.286,.074,.009,True)
        for s in (-1,1):
            k=z+s*.89
            guard((X,y,k),(A,B,k))
            member('cedar',(X,y-.145,k),(A,B-.145,k),.09,.28)
            for j in range(n):
                u=X+sign*j*.29
                h=y-j*9.5/53
                face('cedar',(u,h-.07,k),(u+sign*.29,h-.07,k),(u+sign*.29,h-.205,k))
            first=support(X,k,y-.18) if flight else y
            last=support(A,k,B-.18) if flight<2 else B
            if flight<2:
                if not flight:
                    # Upper flight ties into the inboard cap bearing.
                    start_u=left-.18
                    start_z=z+(-.86 if s<0 else .82)
                    first=min(y-.8,max(probe(local.near(start_u,start_z),start_u,start_z))+.6)
                else:
                    start_u,start_z=X,k
                for u,v,h,U,V,H in [(start_u,start_z,first+.14,A,k,B-.46),
                                     (A,k,last+.14,start_u,start_z,y-.53)]:
                    tube('iron',[(u,h,v),(U,H,V)],.018,axis=(0,0,1))
                    for q,r,t in [(u,h,v),(U,H,V)]:
                        member('iron',(q,r-.105,t+s*.083),(q,r+.105,t+s*.083),.14,.012)
                        tube('zinc',[(q,r,t+s*.079),(q,r,t+s*.113)],.027,sides=6)
        y=B
        edge=A+sign*1.77
        floor('cedar',min(edge,A),z-1,max(edge,A),z+1,y)
        if flight<2:
            back=left+5.22 if flight==0 else left
            floor('cedar',min(edge,back),z+1,max(edge,back),z+3,y)
            guard((edge,y,z-1),(edge,y,z+3))
            for k in (z-.86,z+2.86):
                member('cedar',(edge,y-.128,k),(A,y-.128,k),.17,.256)
                support(edge,k,y-.23)
            for k in (z-1,z+3):
                guard((edge,y,k),(A,y,k))
            z+=2
        else:
            floor('cedar',A,z+1,edge,toe+1.55,y)
            for j in range(1,int((toe-z-1)/.22)):
                k=z+1+j*.22
                bevel('cedar',(A+.02,y+.003,k),(edge-.02,y+.003,k),.212,.054,.006)
            end={'Camino':-10.52,'East':-10.52,'West':-11.26}[name]
            ribbon('cedar',[(A,y,toe+.775),(A-4.8,end,toe+.775)],1.55)
            for k in np.linspace(z+.9,toe+1.36,2+int((toe-z)/2.4)):
                for u in (A+.13,edge-.13):
                    support(u,k,y)
            assert abs(y+9.85)<1e-5


def wrack(sand):
    select('Wrack')
    rng=np.random.default_rng(191)
    for x,z in [(10,84),(13,85.2),(26.8,87.8),(28,85),(-26,88),(211,111),(231,115)]:
        local=Surface(sand.near(x,z,4))
        prev=None
        for j in range(14):
            t=j/13
            u,v=x+2*t,z+.41*t+.19*sin(t*5)
            y=local.level(u,v)
            r=.122*(1-.73*t)
            row=[(u+.031*sin(a*4+j),y+r*(.5+cos(a)),v+r*sin(a)*(1+.14*cos(3*a+j)))
                 for a in np.arange(9)*tau/9]
            if prev:join('crib',row,prev)
            if j in (0,13):
                for k in range(1,8):face('crib',row[0],row[k],row[k+1])
            prev=row
        for j in range(14):
            u=x+rng.uniform(-.94,2)
            v=z+rng.uniform(-1,1)
            pts=[]
            for t in np.linspace(0,1,13):
                a,b=u+.45*t,v+.084*sin(8*t+j)
                pts.append((a,local.level(a,b)+.012+.023*sin(t*8)**2,b))
            ribbon('sage' if j%3==0 else 'mulch',pts,rng.uniform(.02,.068))
        for j in range(4):
            u,v=x+rng.uniform(-1.8,-.5),z+rng.uniform(-.8,.2)
            place('rock',u,v,j,rng.uniform(.28,.75),local.level(u,v)-.075)


def beach(sand):
    select('Berm')
    # Follow the source tide transects, burying the perimeter beneath the
    # original beach. Preserve the surveyed structure seats and apron runouts.
    v=np.unique(sand.reshape(-1,3),axis=0).reshape(-1,32,3)
    v=np.take_along_axis(v,np.argsort(v[:,:,2])[:,:,None],axis=1)
    v=v[(v[:,0,0]>-75)&(v[:,0,0]<258)][::2,:20].astype(float)
    x,y,z=v.transpose(2,0,1)
    d=z-z[:,:1]
    toe=1.7+.48*np.sin(.64*x)+.34*np.cos(1.35*x)
    fan=(.31+.18*np.sin(.73*x)+.23*np.sin(.28*x)**6)*np.maximum(0,1-d/(toe+2.7))**1.32
    berm=.19*np.exp(-((d-6.7-.61*np.sin(x*.48)-.23*np.cos(x*.96))/1.24)**2)
    ripple=.038*np.sin(3.8*d+.57*x)+.022*np.cos(2.4*x-1.67*d)
    height=.058+fan+berm+ripple
    mask=np.minimum.reduce([d/1.1,(d[:,-1:]-d)/3,(x+75)/3,(258-x)/3])
    for _,cx,_,cz,t in SITES:
        mask=np.minimum(mask,(abs(x-cx)-5.25)/1.7)
    y+=np.clip(mask,0,1)*(height+.14)-.14
    for a,b in zip(v,v[1:]):
        for j in range(len(a)-1):
            face('dg',a[j],a[j+1],b[j+1],b[j])
    rng=np.random.default_rng(331)
    surface=Surface(np.concatenate([sand,np.array(groups['Berm','dg'])]))
    clusters=[*np.arange(-67,255,8.6),*(x+7*s for _,x,*_ in SITES for s in (-1,1))]
    for cx in clusters:
        row=v[np.argmin(abs(x[:,0]-cx))]
        cz=row[0,2]+rng.uniform(2.1,4.6)
        local=Surface(surface.near(cx,cz,6))
        for j in range(13):
            u,w=rng.normal([cx,cz],[1.15,.86])
            if any(abs(u-X)<5.4 for _,X,*_ in SITES):continue
            h=max(probe(local.near(u,w),u,w),default=None)
            if h is None:continue
            size=rng.uniform(.48,1.19) if j<3 else rng.uniform(.09,.41)
            place(('rock','scree','outcrop')[j%3],u,w,j*2.4,size,h-.15*size)
    return surface


def build():
    rock=block_faces('14 · Recesses')
    sand=block_faces('14 · Tide line')
    bluff(False,rock)
    bluff(True,None)
    surface=Surface(np.concatenate([rock,sand]+[np.asarray(t) for (k,m),t in groups.items() if k=='Bluff' and m in ('sward','ochre','stone','dg','granite')]))
    for site in SITES:stair(*site,surface)
    wrack(beach(sand))
    select('Lookout')
    def ground(x,z):
        return (x,grade+.012+.028*sin((x+4)*.39)*sin(z*.43),z)
    for x in range(-4,12):
        for z in range(40,73):
            face('sward',ground(x,z),ground(x,z+1),ground(x+1,z+1),ground(x+1,z))

