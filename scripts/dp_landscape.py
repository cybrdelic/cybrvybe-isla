"""Use local canopy returns in the front yards, skipping roof overhangs,
driveways, underground entrances, existing trees and the cliff reserve."""
def front_landscape():
    global owner
    xx,zz=np.meshgrid(np.arange(282.5,446,1.),np.arange(32.,117.,1.))
    x=xx.ravel();z=zz.ravel()
    heights=sample(x,z,'surface')-sample(x,z)
    occupied=sh.union_all([p for p,*_ in lots])
    clear=sh.union_all([occupied.buffer(3.22),access.buffer(1.34),reserve.buffer(.84),walk.buffer(1.25)])
    sh.prepare(clear)
    delta=(z-center(x))
    candidates=(~sh.contains_xy(clear,x,z))&(heights>4.7)&(heights<17.4)&(abs(delta)<24)&(abs(delta)>6.5)
    trees[:]=[t for t in trees if not (t[1]>27 and (access.distance(Point(*t[:2]))<1 or reserve.distance(Point(*t[:2]))<.49))]
    n0=len(trees)
    for h,u,v in sorted(zip(heights[candidates],x[candidates],z[candidates]),reverse=True):
        if any((u-a)**2+(v-b)**2<33 for a,b,_ in trees):continue
        trees.append([float(u),float(v),float(min(1.68,h/7.4))])
    print('DP additional crown returns',len(trees)-n0)
    # A second, low story under the canopy. Keep beds clear of drive sightlines.
    owner='East foliage garden'
    blocked=sh.union_all([occupied.buffer(.91),access.buffer(.74),reserve.buffer(.29),walk.buffer(.9)])
    sh.prepare(blocked)
    yard=np.random.default_rng(652113)
    def clump(u,v,r,angle):
        # Radiating blade fans with folded shoulders and hanging, dry tips.
        for j in range(15):
            az=angle+j*2.4
            run=r*yard.uniform(.34,.81);rise=r*yard.uniform(.4,1.16)
            def vertex(t,k):
                dist=run*t**1.57
                w=k*.057*r*(1-t**3)
                return (u+dist*math.sin(az)+w*math.cos(az),-.396+rise*(1.64*t-.96*t*t)-abs(w)*.58,v+dist*math.cos(az)-w*math.sin(az))
            material=('Sage','Salt sage','Lime tip','New leaf','Sage')[j%5]
            for step in range(4):
                t=step*.25
                for k in (-1,0):face(material,vertex(t,k),vertex(t+.25,k),vertex(t+.25,k+1),vertex(t,k+1))
    for treeX,treeZ,h in trees:
        if treeZ<28 or treeX<282:continue
        angle=yard.uniform(0,6.28)
        for j in range(int(yard.integers(4,10))):
            a1=angle+j*.63
            u=treeX+yard.uniform(.57,1.53)*math.sin(a1);v=treeZ+yard.uniform(.53,1.21)*math.cos(a1)
            if not sh.contains_xy(blocked,u,v):clump(u,v,yard.uniform(.52,1.09),a1)
    for i,(p,door,outside,south) in enumerate(lots[:26]):
        if p.bounds[0]<282:continue
        row=p.bounds[1]-.98 if south else p.bounds[3]+1.21
        for u in np.arange(p.bounds[0]-.21,p.bounds[2]+.12,.54):
            v=row+yard.uniform(-.28,.27)
            if sh.contains_xy(blocked,u,v) or yard.random()<.32:continue
            clump(u,v,yard.uniform(.67,1.36),i*.73)
front_landscape()
