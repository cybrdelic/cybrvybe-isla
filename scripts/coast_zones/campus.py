"""Campus construction. Each building sets its own plan and section."""
from math import sin, cos, tau, hypot
import numpy as np
from .mesh import grade, select, face, member, floor, pier, arcade, tube, place, join, ring, bevel


def slab(outline,y,projection=.74,depth=.29):
    x,z,X,Z=outline
    x,z,X,Z=x-projection,z-projection,X+projection,Z+projection
    floor('surf',x,z,X,Z,y)
    floor('precast',X,z,x,Z,y-depth)
    pts=[(x,z),(X,z),(X,Z),(x,Z)]
    for i,(u,v) in enumerate(pts):
        a,b=pts[i-1]
        face('precast',(a,y,b),(u,y,v),(u,y-depth,v),(a,y-depth,b))


def gallery(plan,y,h,pitch,fins=0,sill=.71,louvers=0):
    x,z,X,Z=plan
    # Daylit ribbon bays with concrete spandrels, inset glass and deep returns.
    corners=[(x,z),(X,z),(X,Z),(x,Z)]
    for i,(u,v) in enumerate(corners):
        a,b=corners[i-1]
        L=hypot(u-a,v-b)
        def p(t,r,d=0):
            return (a+((u-a)*t+(v-b)*d)/L,y+r,b+((v-b)*t-(u-a)*d)/L)
        for mat,lo,hi,d,e in [('stone',0,sill,0,0),('precast',sill,sill,0,-.19),
                              ('pane',sill,h-.36,-.19,-.19),('stone',h-.36,h,0,0),
                              ('surf',h-.36,h-.36,-.19,0)]:
            face(mat,p(0,lo,d),p(L,lo,d),p(L,hi,e),p(0,hi,e))
        for h,w,thickness in [(sill-.11,.38,.16),(h-.24,.46,.19)]:
            member('stone',p(0,h,.09),p(L,h,.09),w,thickness)
        count=max(2,round(L/pitch))
        for j in range(count+1):
            f=L*j/count
            member('bronze',p(f,sill,-.13),p(f,h-.36,-.13),.09,.18)
            if fins and (i%2 or j%2==0):
                member('stone',p(f,.02,fins*.42),p(f,h-.16,fins*.42),.235,fins+.19,.91)
            if j%3==1:
                pier(*p(f,0,-1.6)[::2],y,y+h,.215)
        for j in range(louvers):
            r=h-.53-.31*j
            member('precast',p(0,r,.38),p(L,r,.38),.93,.102)


def steps(cx,z,width,n):
    for j in range(n):
        h=grade+.154*(n-j)
        bevel('precast',(cx-width/2,h,z+j*.38),(cx+width/2,h,z+j*.38),.38,h-grade,.014)
    for x in (cx-width*.46,cx+width*.46):
        for k,h in [(0,grade+n*.154),(n,grade)]:
            tube('bronze',[(x,h,z+k*.38),(x,h+.94,z+k*.38)],.033)
        tube('bronze',[(x,grade+.94+n*.154,z-.4),(x,grade+.94+n*.154,z),
                       (x,grade+.94,z+.38*n),(x,grade+.94,z+.38*n+.45)],.034)


def roof_plant(plan,y,screen,height):
    # Continuous coping and recessed shadow line. Folded blades ventilate
    # the enclosure between vertical frames supporting a cantilevered lid.
    def edges(rect):
        x,z,X,Z=rect
        pts=[(x,z),(X,z),(X,Z),(x,Z)]
        return zip(pts,pts[1:]+pts[:1])
    for (x,z),(X,Z) in edges(plan):
        for m,h,w,d in [('stone',.17,.29,.34),('bronze',.36,.27,.04),('precast',.425,.41,.09)]:
            member(m,(x,y+h,z),(X,y+h,Z),w,d)
    for (x,z),(X,Z) in edges(screen):
        for q in np.linspace(0,1,2+int(hypot(X-x,Z-z)/1.84))[:-1]:
            a,b=x+q*(X-x),z+q*(Z-z)
            member('precast',(a,y,b),(a,y+height,b),.15,.19)
        for h in np.arange(.13,height-.05,.205):
            u,v=(Z-z)/hypot(X-x,Z-z)*.13,(x-X)/hypot(X-x,Z-z)*.13
            face('bronze',(x,y+h,z),(X,y+h,Z),(X+u,y+h-.14,Z+v),(x+u,y+h-.14,z+v))
            member('stone',(x+u,y+h-.145,z+v),(X+u,y+h-.145,Z+v),.063,.064)
    slab(screen,y+height,.24,.12)


def library():
    select('Library')
    base=grade+.462
    podium=(791,-39,825,20)
    slab(podium,base,.96,.51)
    steps(808,21.15,14,3)
    for k in range(8):
        plan=podium if k<2 else (796,-31,821,-1)
        h=3.97 if k<2 else (29-.462-7.94)/6
        gallery(plan,base,h,2.21 if k<2 else 1.78,.42 if k<2 else 1.18,.16 if k<2 else .75)
        base+=h
        slab(plan,base,1.09 if k<2 else .83)
    roof_plant(plan,base,(798,-28,811,-24),1.66)
    for s in (-1,1):
        for j in range(12):
            y=base+.13+j*.187
            member('zinc',(800,y,-16+s*6),(817,y,-16+s*6),.21,.147)
            member('zinc',(808.5+s*8.5,y,-22),(808.5+s*8.5,y,-10),.21,.147)
    slab((800,-22,817,-10),base+2.32,.25,.16)


def ucen():
    select('UCen')
    y=grade+.616
    slab((652,-23,696,22),y,1,.69)
    steps(672,23.17,11,4)
    for k,(front,retreat) in enumerate([(16,1),(13,3),(5,8)]):
        plan=(652+retreat,-22,696-retreat,front)
        gallery(plan,y,4.11,1.74,0,.16,2)
        for x in np.linspace(plan[0],plan[2],10-k):
            pier(x,front+3.24,y,y+4.02,.32)
        y+=4.11
        slab((plan[0],-22,plan[2],front+3.65),y,1.21,.41)
        if k==0:
            for x in (659,667,681,690):
                place('picnic',x,17.4,y=y-4.11)
                place('bench',x,18.1,y=y)
    roof_plant((660,-22,688,8.65),y,(665,-17,681,-10),1.85)


def villa(x,z,w,d,n):
    roof=grade+3.64*n
    for j in range(n):
        y=grade+j*3.64
        gallery((x,z,x+w,z+d-2.17),y,3.64,3.1,0,.34)
        slab((x,z,x+w,z+d),y+3.64,.22,.24)
        if j==0:
            arcade(lambda t,h,r:(x+w/2+t,h,z+d+r),w,round(w/3.8),grade,1.56,3.27,.55)
        else:
            for u in np.linspace(x,x+w,round(w/1.1)+1):
                member('cedar',(u,y,z+d),(u,y+1,z+d),.08)
            for h in (.33,.62,.99):
                member('cedar',(x,y+h,z+d),(x+w,y+h,z+d),.104,.092)
            for u in np.linspace(x,x+w,round(w/4)+1):
                pier(u,z+d,y,y+3.53,.19)
    # Hip rafters, ridge and clipped courses of rounded barrel tiles.
    for u in np.arange(x,x+w,.59):
        for v,s in ((z,-1),(z+d,1)):
            member('cedar',(u,roof-.14,v),(u,roof-.36,v+s),.115,.163,.77)
    mid=z+d*.5
    a,b,c,e=[(u,roof,v) for u,v in [(x-1,z-1),(x+w+1,z-1),(x+w+1,z+d+1),(x-1,z+d+1)]]
    p,q=(x+d*.41,roof+2.65,mid),(x+w-d*.41,roof+2.65,mid)
    for pts in [(a,p,q,b),(b,q,c),(c,q,p,e),(e,p,a)]:
        face('clay',*pts)
    for first,end,target in [(a,b,p),(e,c,p),(a,e,p),(b,c,q)]:
        length=hypot(end[0]-first[0],end[2]-first[2])
        axis=2 if first[2]==end[2] else 0
        span=abs(target[2-axis]-first[2-axis])
        for dist in np.arange(.12,length,.28):
            foot=np.array(first)+(np.array(end)-first)*dist/length
            shift=np.array([0.,2.65,0.])
            shift[axis]=target[axis]-first[axis]
            tube('clay',[foot,foot+shift*min(1,dist/span,(length-dist)/span)],.068,axis=(0,1,0),sides=6)
    for u,v in [(a,p),(e,p),(b,q),(c,q),(p,q)]:
        tube('clay',[u,v],.145,axis=(0,1,0),sides=10)


def academic():
    select('Cheadle')
    for x in np.linspace(706,757,12):
        for z in (-82,-67):pier(x,z,grade,3.56,.47)
    gallery((712,-80,750,-69),grade,4,2.4)
    for k in range(4):
        y=grade+4+k*3.48
        plan=(704,-84,759,-65)
        slab(plan,y)
        gallery(plan,y,3.48,2.45,1.03)
    slab(plan,y+3.48,1.51)
    roof_plant(plan,y+3.48,(714,-81,738,-71),2.31)
    select('NorthHall')
    for k in range(3):
        y=grade+k*3.7
        for plan in [(793,-83,815,-45),(816,-83,852,-65)]:
            gallery(plan,y,3.7,3.3,0,.94,3)
            slab(plan,y+3.7,1.19)
    arcade(lambda t,h,r:(833+t,h,-62+r),35,9,grade,1.77,3.59,.64)
    slab((815,-65,851,-62),3.65,.45)
    roof_plant((793,-83,815,-45),y+3.7,(797,-73,808,-54),1.74)
    select('StudentResource')
    for k,plan in enumerate([(616,-14,644,11),(615,-15,645,12),(618,-12,636,6)]):
        y=grade+k*4
        gallery(plan,y,4,2.65,.58,.3)
        slab(plan,y+4,1.52)
    for i in range(6):
        x=617+3.3*i
        face('precast',(x,y+4,-13),(x,y+4,7),(x+3.3,y+5.2,7),(x+3.3,y+5.2,-13))
        face('pane',(x+3.3,y+4,-13),(x+3.3,y+5.2,-13),(x+3.3,y+5.2,7),(x+3.3,y+4,7))
    roof_plant((615,-15,645,12),grade+8,(638,-8,643,4),2.09)
    select('Campbell')
    # Folded fan roof spanning a faceted auditorium and recessed foyer.
    for i in range(48):
        def pt(j,y,s):
            a=tau*j/48
            return (647+19.6*s*cos(a),y,-70+13.7*s*sin(a))
        for mat,lo,hi,r,R in [('pane',grade,3.22,.85,.85),('precast',3.22,3.47,.85,1.03),
                              ('stone',3.47,8.43,1,1),('precast',8.43,8.83,1,1.09)]:
            face(mat,pt(i,lo,r),pt(i+1,lo,r),pt(i+1,hi,R),pt(i,hi,R))
        pier(*pt(i,0,.99)[::2],grade,8.6,.23)
        face('surf',pt(i,8.83,1.09),pt(i+1,8.83,1.09),(647,10.5,-70))
        if i%2==0:member('precast',pt(i,8.9,1.09),(647,10.53,-70),.24,.19)


def storke():
    select('Storke')
    for direction in (-1,1):
        mid=5+direction*12.5
        for u,s in [(715.8,-1),(722.2,1)]:
            arcade(lambda t,y,d:(u+s*d,y,mid+t),15,3,grade,2.43,5.02,.69)
        slab((715.8,mid-7.5,722.2,mid+7.5),5.39,.28,.4)
        for j in range(3):
            bevel('brick',(714.92+j*.19,grade+.12*(j+1),mid-7.5),
                  (714.92+j*.19,grade+.12*(j+1),mid+7.5),.2,.12*(j+1),.012)
        floor('brick',715.39,mid-7.5,722.2,mid+7.5,grade+.36)
    for side in range(4):
        a=side*tau/4
        def wall(u,h,d=0):
            return 719+u*cos(a)-(5+d)*sin(a),h,5+u*sin(a)+(5+d)*cos(a)
        arcade(wall,10,3,39.8,48.98,50.8,.78)
        for bay in (-1,0,1):
            for j in range(7):
                h=40.12+j*.35
                member('bronze',wall(bay*10/3-1.3,h,-.39),wall(bay*10/3+1.3,h-.05,-.39),.39,.113)
        for low,high in zip([grade]+[grade+j*4.2 for j in range(1,10)]+[50.8],
                            [grade+j*4.2 for j in range(1,10)]+[39.8,53.15]):
            for j in range(24):
                l=-5+j*10/24
                r=l+10/24
                def rib(u,h,d):
                    k=max(0,1-h/39.8)*.31
                    return wall(u*(1+k/5),h,k+d)
                for u,v,d,e in [(l,l+.067,0,.086),(l+.067,r-.067,.086,.086),(r-.067,r,.086,0)]:
                    face('precast',rib(u,low,d),rib(v,low,e),rib(v,high-.016,e),rib(u,high-.016,d))
            # Subtle 1.6cm x 2.0cm architectural precast expansion reveal (zero pitch-black shadow trenches!)
            for h,H,b,c in [(high-.016,high-.016,.086,.064),(high-.016,high,.064,.064),(high,high,.064,.086)]:
                face('precast',rib(-5,h,b),rib(5,h,b),rib(5,H,c),rib(-5,H,c))
        pier(*wall(4.93,0)[::2],grade,39.82,.36)
    for h in (39.8,53.15):floor('stone',714,0,724,10,h)
    for x in (715.3,722.7):
        for z in (1.3,8.7):member('iron',(x,39.8,z),(x,51,z),.21)
    for y in (41,45,48.5):
        for z in (1.3,8.7):member('iron',(715,y+1.5,z),(723,y+1.5,z),.21,.25)
        for x in (716,719,722):
            member('iron',(x,y+1.5,1),(x,y+1.5,9),.14)
            for z in (2,5,8):
                prev=None
                for r,h in [(.62,.04),(.72,0),(.69,.09),(.48,.27),(.34,.93),(.23,1.12),(.07,1.16),(.07,1.5)]:
                    row=ring(x,z,r,r,y+h,16)
                    if prev:join('bronze',row,prev)
                    prev=row


def limb(material,points,radii,sides=7):
    # Tapered bole or rachis. Parallel-transport the section around bends.
    axis=np.array([1.,0.,0.])
    previous=None
    for i,(p,r) in enumerate(zip(points,radii)):
        t=np.subtract(points[min(i+1,len(points)-1)],points[max(i-1,0)])
        t=t/np.linalg.norm(t)
        across=np.cross(t,axis)
        across/=np.linalg.norm(across)
        axis=np.cross(across,t)
        row=[p+r*(axis*cos(a)+across*sin(a)) for a in np.arange(sides)*tau/sides]
        if previous:join(material,previous,row)
        previous=row


def date_palm():
    select('DatePalm')
    # Stout stem, swollen crown collar and helical cut leaf-base scars.
    prev=None
    for h,r in [(-.16,.48),(.21,.44),(.94,.33),(4.7,.308),(5.46,.49),(5.94,.37),(6.22,.17)]:
        row=ring(0,0,r,r,h,19)
        if prev:join('bark',row,prev)
        prev=row
    for j in range(412):
        a=j*2.4
        h=.18+j*.0136
        r=np.interp(h,[.18,.94,4.7,5.46,5.94],[.44,.33,.308,.49,.37])
        def scar(u,v,d):
            return (r+d)*cos(a+u),h+v,(r+d)*sin(a+u)
        edge=[scar(-.35,0,-.015),scar(0,.146,0),scar(.35,0,-.015),scar(0,-.115,-.013)]
        for k in range(4):face('bark',edge[k-1],edge[k],scar(0,.047,.062))
    up=np.array([0,1.,0])
    for j in range(56):
        a=j*2.4
        s=j/55
        radial=np.array([cos(a),0,sin(a)])
        side=np.cross(up,radial)
        def stem(t):
            return radial*(.15+(1.05+3.23*sin(2.47*s))*t)+up*(6.06-.55*s+(3.2-2.2*s)*t-(.71+2.58*s*s)*t*t)
        limb('bark' if j>49 else 'sage',[stem(t) for t in np.linspace(0,1,10)],np.linspace(.073,.009,10),5)
        for i in range(28):
            t=.173+i*.029
            for sign in (-1,1):
                start=stem(t)
                length=.68*sin(t*3.1)**.61
                mid=start+length*(sign*side*.57+radial*.29+up*(.28-.26*s))
                tip=start+length*(sign*side*.92+radial*(.54+t*.26)-up*(.69*s+.09*cos(i)))
                w=.049*radial
                m='bark' if j>51 else 'sage' if (i+j)%5==0 else 'leaf'
                face(m,start,mid+w,tip,mid-w)


def grove_tree(pine, variant=0):
    name = 'Monterey' if pine else ('BlueGum', 'BlueGumB', 'BlueGumC')[variant]
    select(name)
    rng=np.random.default_rng(530 + (100 if pine else 0) + variant * 37)
    up=np.array([0.,1.,0.])
    def axis(a):return np.array([cos(a),0,sin(a)])
    lean_ang = (0.67, 2.35, 4.42)[variant]
    lean_mag = (1.15, 1.55, 0.85)[variant] if not pine else 0.95
    height_scale = (1.0, 1.12, 0.90)[variant] if not pine else 1.0
    def trunk(t):
        return up*(9.6*height_scale*t)+axis(lean_ang)*(lean_mag*t*t)+axis(lean_ang+1.9)*(.34*sin(t*6.2+variant))
    limb('bark',[trunk(t) for t in np.linspace(-.016,1,15)],
         [.40,.27,.225,.205,.185,.166,.152,.142,.128,.112,.092,.076,.060,.036,.018],11)
    # For Blue Gum Eucalyptus, add a gnarled secondary co-dominant leader fork so silhouettes break out of spheres!
    if not pine and variant > 0:
        fork_ang = lean_ang + (2.2 if variant == 1 else -2.0)
        f0 = trunk(0.38)
        f_pts = [f0 + up*(5.8*height_scale*s) + axis(fork_ang)*(2.2*s**1.2) + axis(fork_ang+1.4)*(.35*sin(s*4))
                 for s in np.linspace(0, 1, 9)]
        limb('bark', f_pts, np.linspace(.165, .024, 9), 7)
    # Irregular asymmetrical coastal boughs with genuine open negative-space gaps between sub-crowns
    n_boughs = 17 if pine else (9, 10, 8)[variant]
    for j in range(n_boughs):
        # Uneven clustered azimuth angles (breaks radial pom-pom symmetry!)
        a = j * (2.4 if pine else 2.15) + rng.uniform(-0.42, 0.42)
        t = (0.33 + j * 0.038) if pine else (0.42 + (j / max(1, n_boughs - 1)) * 0.56)
        radial=axis(a)
        asym = 1.0 if pine else rng.uniform(0.55, 1.48)
        reach=((1-t)**.48 * 3.55 if pine else (0.55 + 0.65 * sin(t * 2.8)) * 4.35 * asym)
        rise=(.38 if pine else (1-t)*5.2 + rng.uniform(-0.8, 1.8))
        p=trunk(min(t, 0.98))
        b=p+radial*reach*.54+up*rise*.38+axis(a+1.5)*rng.uniform(-0.5, 0.5)
        c=p+radial*reach+up*rise
        limb('bark',[p,b,c],[.115,.064,.022])
        sub_count = 5 if pine else 4
        for k in range(sub_count):
            u=(k+1)/sub_count
            base=(1-u)*b+u*c
            f=axis(a+(-1)**k*rng.uniform(.52,1.75))
            tip=base+f*rng.uniform(.45,1.25)+up*rng.uniform(.20,1.25)
            limb('bark',[base,tip],[.045,.010],4)
            # Weeping pendulous sickle-leaf streamers for Eucalyptus; open windswept plates for Monterey Pine
            n_sprays = 20 if pine else 18
            for l in range(n_sprays):
                q=axis(rng.uniform(0,tau))
                spread = rng.uniform(.35, 1.35) if not pine else rng.uniform(.28, 1.05)
                end=tip+q*spread+up*(rng.uniform(-.68, .42) if not pine else rng.uniform(-.25, .45))
                mid=.5*(tip+end)+up*(.12 if pine else .08)
                face('sage' if (l%3==0 and not pine) else 'leaf',tip,mid+.055*q,end,mid-.055*q)
                for n in range(6):
                    start=mid+(end-mid)*(n/5)
                    spray=axis(a+l*2.4+n*2.4)
                    w=np.cross(up,spray)*rng.uniform(.038,.082)
                    drop=up*(rng.uniform(.08,.30) if pine else rng.uniform(-1.18,-.38))
                    knee=start+spray*.20+drop*.28
                    face('sage' if (n%2==0 and not pine) or n==1 else 'leaf',start,knee+w,start+spray*.24+drop,knee-w)


def build():
    date_palm()
    grove_tree(False, 0)
    grove_tree(False, 1)
    grove_tree(False, 2)
    grove_tree(True, 0)
    storke()
    library()
    ucen()
    select('Manzanita')
    for x,z,w,d,n in [(458,106,18,14,2),(461,128,19,13,3),(533,106,18,14,2),(526,130,23,11,2)]:
        villa(x,z,w,d,n)
    select('Corwin')
    villa(651,34,23,17,2)
    villa(677,36,13,12,1)
    academic()

