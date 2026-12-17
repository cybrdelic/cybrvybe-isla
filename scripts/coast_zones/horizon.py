"""Regional relief, coastal water and the neighborhood skyline, in metres."""
from math import cos, sin, tau
import numpy as np
from .mesh import select, face, floor, member, place, ribbon


def relief():
    rng = np.random.default_rng(412)
    x, d = np.meshgrid(np.linspace(-4600,6600,340), np.linspace(1600,6300,112))

    def noise(u,v,scale):
        table = rng.normal(size=(128,128))
        i,j = np.floor(u/scale).astype(int), np.floor(v/scale).astype(int)
        a,b = u/scale-i, v/scale-j
        a,b = a*a*(3-2*a), b*b*(3-2*b)
        def row(k):
            return (1-a)*table[k%128,i%128]+a*table[k%128,(i+1)%128]
        return (1-b)*row(j)+b*row(j+1)

    # Trace the divide through saddles. Warp the tributaries upstream,
    # then subtract nested sharp V sections, broadening each mouth downstream.
    crest = np.interp(x,[-4600,-3600,-2450,-1600,-620,440,1620,2500,4100,5340,6600],
                      [5190,5800,5020,5360,4910,5600,5780,5250,5840,5400,5980])
    crest += 155*noise(x,0*d,590)
    u = x+185*noise(x,d,920)+78*noise(x,d,385)+26*noise(x,d,155)
    # Sweeping Santa Ynez Front Range (authentic La Cumbre / Santa Ynez Peak ~7-8 deg silhouette, never spiky Alps cones!)
    run=np.clip((d-1940)/(crest-1940),0,1)
    spine=0
    gain=1
    for scale,weight in ((1180,96),(580,72),(285,48),(142,28),(72,15),(40,7)):
        n=noise(u+.22*d,d*.74,scale)
        # Broad-shouldered sandstone ridge creases (exponent 1.48 gives natural chaparral ridges without spiky cones)
        ridge=np.maximum(0,1-abs(n)*.78)**1.48
        spine+=gain*weight*(ridge-.36)
        gain=np.clip(.48+ridge*1.12,.42,1.15)
    amp=np.interp(x,[-4600,-3220,-2160,-1080,45,1270,2060,3400,4810,5450,6600],
                  [655,785,630,745,650,805,675,775,648,780,665])
    phase=(d-crest+.18*(u-x)+72*noise(u,d,275))/620
    dip=phase-np.floor(phase+.22)
    ledge=78*np.where(dip<0,-dip*.78/.22,dip)-28
    spur=np.abs(np.cos(.0105*u-.0025*d+1.25*noise(x,d,660)))**1.45
    foot=np.maximum(0,1-abs(d-2660-.22*(u-x)-215*noise(x,d,780))/890)
    main=amp*run**1.28-.58*np.maximum(0,d-crest)
    cut=np.zeros_like(x)
    for mouth in np.arange(-4950,7150,760):
        axis=mouth+rng.uniform(-165,165)+rng.uniform(-.18,.18)*(d-1940)
        for sign in (-1,1):
            fork=rng.uniform(2420,3640)
            branch=axis+sign*np.maximum(d-fork,0)*rng.uniform(.19,.41)
            for line,start,w,k in [(axis,1820,235,.44),(branch,fork,142,.48),
                                  (branch-sign*.21*(d-fork-720),fork+720,92,.30)]:
                notch=np.maximum(0,1-abs(u-line)/w)**1.22
                cut+=k*notch*np.clip((d-start)/300,0,1)
    ramp=np.clip((d-1600)/840,0,1)
    y=main+ramp*(spine*(.54+.46*run)+ledge+foot*(62+92*spur)-cut*(52+82*run))
    y=np.maximum(y,ramp*(18+16*spur))
    # Authentic broad Santa Ynez summit ridge profile (~820m peaks)
    ceiling=np.minimum(855,d*.156)-18*abs(noise(x,d,230))
    y=ceiling-28*np.logaddexp(0,(ceiling-y)/28)
    y[0]=0
    return np.stack([x,y-.44,-d],axis=-1), cut


def terrain():
    select('Ynez')
    grid, cut = relief()
    rng = np.random.default_rng(528)
    for j in range(len(grid)-1):
        for i in range(grid.shape[1]-1):
            a,b = grid[j,i:i+2]
            d,c = grid[j+1,i:i+2]
            if abs(a[1]-c[1]) < abs(b[1]-d[1]):
                face('ridge',a,b,c,d)
            else:
                face('ridge',b,c,d,a)
            # Cluster foothill oaks strictly in lower canyon mouths & alluvial toe (zero isolated dots on bare slopes!)
            if j<8 and abs(a[0])<3600 and a[1]<34 and cut[j,i]>0.18 and rng.random()<.048:
                tri=np.array([a,b,c] if abs(a[1]-c[1])<abs(b[1]-d[1]) else [b,c,d])
                for _ in range(5):
                    x,y,z=rng.dirichlet([1.6]*3)@tri
                    place(rng.choice(['oak','gum']),x,z,i,rng.uniform(1.30,2.05),y-.6)

    select('Plain')
    for a,b in zip(grid[0],grid[0,1:]):
        for z in range(-1600,-130,98):
            floor('chaparral',a[0],z,b[0],z+98,-.44)
        if -450<a[0]<448:
            floor('chaparral',a[0],-130,b[0],-105,-.44)

    select('Pacific')
    def edge(x):
        return min(222,87+.13*max(0,x)+min(1,max(0,(x-280)/240))*68)
    xs = sorted(set(range(-5500,7501,100)) | set(range(-90,541,10)))
    def sea(x,j):
        return (x,-10.5,edge(x)+(8500-edge(x))*j/32)
    for x,X in zip(xs,xs[1:]):
        for j in range(32):
            face('water',sea(x,j),sea(x,j+1),sea(X,j+1),sea(X,j))


def apartments(rng,x,v,half,depth,side):
    stories=int(rng.choice([2,2,2,3,3,4]))
    wall=rng.choice(['ochre','stone','precast','precast','stone'])
    style=int(rng.integers(8))
    flat=style<3
    roof=['crib','stone','crib','cedar','clay','crib','crib','stone'][style]
    eave=stories*3.14+rng.uniform(-.18,.46)
    rise=rng.uniform(.21,.38)*depth
    hip=depth*rng.uniform(.49,1.04)
    bays=round(half/3.1)
    step=2*half/bays
    wing=rng.choice([0,1,2]) if flat else 0
    projection=rng.uniform(2.1,4.1)
    inset=rng.uniform(.21,.45)
    def panel(mat,p,l,r,y,h,d=0,e=0):
        face(mat,p(l,y,d),p(r,y,d),p(r,h,e),p(l,h,e))
    for s in (-1,1):
        def p(u,y,d=0):
            return x+u,y,v+s*(depth+d)
        offsets=[projection if s==-side and (wing and j==0 or wing==2 and j==bays-1) else 0
                 for j in range(bays)]
        for j,d in enumerate(offsets):
            l=j*step-half
            r=l+step
            if j and offsets[j-1]!=d:
                a=offsets[j-1]
                face(wall,p(l,-.55,a),p(l,eave+.54,a),p(l,eave+.54,d),p(l,-.55,d))
            if flat:
                floor(roof,x+l,v,x+r,v+s*(depth+d),eave)
                member(wall,p(l,eave+.23,d),p(r,eave+.23,d),.23,.6)
            for k in range(stories):
                low=-.55 if not k else k*3.14-.26
                high=eave if k==stories-1 else (k+1)*3.14-.26
                balcony=k and (j+style)%3!=(1 if s==side else 0) and (s==-side or j%2==0)
                w=step*(.34 if balcony else .21+.029*((style+j)%4))
                left,right=l+step/2-w,l+step/2+w
                sill=low+(.14 if balcony else .87)
                head=low+2.56
                back=d-(1.43 if balcony else inset)
                panel(wall,p,l,r,low,sill,d,d)
                panel(wall,p,l,r,head,high,d,d)
                panel(wall,p,l,left,sill,head,d,d)
                panel(wall,p,right,r,sill,head,d,d)
                panel('pane',p,left,right,sill,head,back,back)
                for u in (left,right):
                    face(wall,p(u,sill,d),p(u,head,d),p(u,head,back),p(u,sill,back))
                for h in (sill,head):
                    panel(wall,p,left,right,h,h,d,back)
                if v>-279:
                    mid=left+(right-left)*(.34 if style%2 else .58)
                    panel('crib',p,mid-.053,mid+.053,sill,head,back+.044,back+.044)
                    panel('stone',p,left-.08,right+.08,sill-.098,sill,d+.095,d+.095)
                    panel('stone',p,left-.08,right+.08,sill,sill,d+.095,d)
                    if k and (j+style)%3==1:
                        panel('cedar',p,l+.18,r-.18,head,head+.12,d+.76,d+.76)
                        panel(roof,p,l+.18,r-.18,head+.12,head+.41,d+.76,d)
                if balcony:
                    panel('cedar',p,left,right,sill,sill+.76,d-.08,d-.08)
                    member('crib',p(left,sill+1,d),p(right,sill+1,d),.084)
        t=s*half
        # End walls include the courtyard returns on either street frontage.
        ext=projection if wing==2 or wing and s<0 else 0
        a,b=depth+ext*(side<0),depth+ext*(side>0)
        H=eave+(.54 if flat else 0)
        face(wall,(x+t,-.55,v-b),(x+t,H,v-b),(x+t,H,v+a),(x+t,-.55,v+a))
        if not flat:
            def ridge(q):return x+q*(half+.65-hip),eave+rise,v
            face(roof,p(-half-.65,eave,.65),p(half+.65,eave,.65),ridge(1),ridge(-1))
            face(roof,p(t+s*.65,eave,.65),ridge(s),p(t+s*.65,eave,-2*depth-.65))
            member('crib',p(-half-.65,eave-.08,.65),p(half+.65,eave-.08,.65),.14,.23)
    if flat:
        # Roof curbs, folded louver faces and projecting weather caps.
        for j in range(1+int(half>16)):
            a=x+(-.42 if j else .36)*half
            b=v+rng.uniform(-2.3,2.3)
            for h,w,d in [(.14,2.33,.3),(.73,1.94,.95),(1.26,2.22,.14)]:
                member('crib' if h==.73 else 'stone',(a-1.62,eave+h,b),(a+1.62,eave+h,b),w,d)
            for h in (.55,.76,.97):
                member('stone',(a-1.42,eave+h,b+1),(a+1.42,eave+h,b+1),.18,.064)
    return roof


def neighborhood():
    select('NorthIV')
    rng = np.random.default_rng(207)
    canopy=np.random.default_rng(558)
    roofs=[]
    # Two opposing frontages per street, with setbacks for tree courts.
    for row,z in enumerate((-156,-246,-337,-434,-540)):
        for a in range(-220,620 if row else 440,60):
            floor('bitumen',a,z-4.6,a+60,z+4.6,-.403)
            for offset in (-5.65,4.6):
                floor('precast',a,z+offset,a+60,z+offset+1.05,-.395)
        for side in (-1,1):
            for col in range(14):
                x = -194+60*col+rng.uniform(-6,6)
                v = z+side*rng.uniform(19,24)
                if row==0 and side==1:
                    v = -137.5
                half,depth = rng.uniform(12,21),rng.uniform(6.2,9.5)
                roofs.append(apartments(rng,x,v,half,depth,side))
                for k in range(10):
                    s=(-1)**k
                    if k<6:
                        u=x+s*(half+canopy.uniform(2.5,6.8))
                        w=v+7.4*(k//2-1)+canopy.uniform(-2,2)
                    else:
                        u=x+half*((k-7.5)*.55+canopy.uniform(-.1,.1))
                        w=z+side*canopy.uniform(6.4,8.5)
                    place(canopy.choice(['gum','gum','pine','oak','palm']),u,w,u,canopy.uniform(1.3,2.39),-.44)
                if row==0 and side>0:
                    for j in range(3):
                        u=x+half*(-.84+.74*j+canopy.uniform(-.12,.12))
                        place(('oak','gum','palm')[j],u,v+depth+5.22,j+x,canopy.uniform(1.32,1.93),-.44)
    assert roofs.count('clay')<=len(roofs)/4
    print('North IV roofs', {m:roofs.count(m) for m in sorted(set(roofs))})
    # Inland groves follow the drainage swale and the two field margins.
    for edge in (-233,-392,-574):
        path=[]
        for x in range(622,1399,9):
            z=edge+22*sin(x*.024)+9*cos(x*.053)
            path.append((x,-.401,z))
            for s in (-1,1):
                if canopy.random()<.72:
                    place(canopy.choice(['gum','oak','cypress']),x+canopy.uniform(-3,3),z+s*canopy.uniform(7,24),
                          x,canopy.uniform(1.27,2.21),-.44)
        ribbon('sward',path,27)
    for _ in range(66):
        x,z = rng.uniform(-425,1380),rng.uniform(-1530,-625)
        for i in range(5):
            place(rng.choice(['gum','oak','cypress']),x+7*i,z+rng.uniform(-12,12),i,rng.uniform(.95,1.75),-.44)
