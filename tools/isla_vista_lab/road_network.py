"""Cost-guided fracture propagation in overlapping supports along the street.
A retained breakout is the central defect. Fissures can terminate freely.
"""
from road_failure import *
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
def networks():
    rng=np.random.default_rng(906571)
    first=np.load(basepath/'first/fatigue.npz')
    center=json.loads((basepath/'first/fracture.json').read_text())['center']
    seeds=[(*center,.0025,3.9,2.2),(6.58,2.32,.004,5.15,2.61),(13.18,4.43,.0037,4.51,3.12),
           (18.73,1.56,.004,6.42,2.9),(3.08,5.32,.0047,5.,3.8),(19.14,6.45,.005,7.6,2.55),
           (12.33,.96,.003,3.92,1.98)]
    info=[]
    for i,(sx,dy,scale,w,h) in enumerate(seeds):
        Y,X=np.mgrid[:int(h/scale),:int(w/scale)].astype('f')
        s=(X-X.shape[1]//2)*scale+sx;d=(Y-X.shape[0]//2)*scale+dy
        def grain(n):
            a=gaussian_filter(rng.standard_normal(X.shape).astype('f'),n)
            return a/a.std()
        a=grain(2.2);b=grain(10);c=grain(36)
        resistance=.32+np.clip(.92+profile(s,d)*1.8+.34*a+.49*b+.22*c,0,2.75)
        opened=np.zeros_like(X);missing=opened.copy();floor=opened.copy()
        def pixel(x,y):
            return np.clip(np.rint([x/scale+X.shape[1]//2,y/scale+X.shape[0]//2]),[6,6],[X.shape[1]-7,X.shape[0]-7]).astype(int)
        def advance(start,stop):
            x0,y0=start;x1,y1=stop
            l=max(0,min(x0,x1)-63);r=min(X.shape[1],max(x0,x1)+64)
            t=max(0,min(y0,y1)-63);bot=min(X.shape[0],max(y0,y1)+64)
            dev=np.abs((X[t:bot,l:r]-x0)*(y1-y0)-(Y[t:bot,l:r]-y0)*(x1-x0))/max(1,np.hypot(x1-x0,y1-y0))
            p,_=route_through_array(resistance[t:bot,l:r]+(dev/42)**2,(y0-t,x0-l),(y1-t,x1-l))
            return np.array([(x+l,y+t) for y,x in p])
        def run(anchors,force,taper=True):
            line=np.vstack([advance(p,q) for p,q in zip(anchors,anchors[1:])])
            xx,yy=line.T
            end=np.linspace(0,1,len(xx))
            strength=force*np.clip(1+.12*a[yy,xx]+.19*b[yy,xx],.43,1.2)
            if taper:strength*=np.minimum(1.,(1-end)*3.4)
            np.maximum.at(opened,(yy,xx),strength)
            return line
        def twig(p,theta,length,force):
            anchor=[p];n=max(2,round(length/.186))
            for _ in range(n):
                theta+=rng.normal(0,.29)
                q=anchor[-1]+np.rint(length/(n*scale)*np.array([np.cos(theta),np.sin(theta)])).astype(int)
                if min(*q)<20 or q[0]>X.shape[1]-20 or q[1]>X.shape[0]-20:break
                anchor.append(q)
            return run(anchor,force) if len(anchor)>1 else np.array(anchor)
        if not i:
            co=[(d-D0)/res,(s-S0)/res]
            missing=map_coordinates(first['broken'],co,order=1)
            floor=map_coordinates(first['depth'],co,order=1)*np.clip(missing*3,0,1)
            perimeter=np.column_stack(np.where((missing>.28)&(missing<.72)))[:,::-1]
            tree=cKDTree(perimeter)
            for angle,L,force in [(-2.81,1.79,1.),(-1.98,.68,.74),(-.96,.88,.73),(-.37,1.72,.94),(.69,1.03,.81),(1.95,.39,.61),(2.67,1.38,.88)]:
                p=perimeter[tree.query(pixel(.17*np.cos(angle),.17*np.sin(angle)))[1]]
                line=twig(p,angle,L,force)
                if len(line)<30:continue
                for k in range(1+int(L>.83)):
                    root=line[int(rng.uniform(.12,.71)*len(line))]
                    twig(root,angle+(-1 if k else 1)*rng.uniform(.58,1.42),rng.uniform(.14,.59),force*rng.uniform(.32,.71))
            # A few isolated pieces between radial splits. No periodic ties.
            for theta,radius,span in [(2.9,.24,.62),(-.75,.27,.81),(-2.31,.38,.53)]:
                pts=[pixel(radius*np.cos(t),radius*np.sin(t)) for t in np.linspace(theta-span,theta+span,5)]
                run(pts,.68)
        else:
            theta=rng.uniform(-.46,.44)
            if i in [2,4]:theta+=.69
            seed=pixel(0,0)
            for direction in (theta,theta+np.pi):
                line=twig(seed,direction,w*rng.uniform(.34,.57),rng.uniform(.52,.92))
                if len(line)<28:continue
                for _ in range(rng.integers(2,6)):
                    f=rng.uniform(.045,.86)
                    root=line[int(f*len(line))]
                    t=direction+rng.choice([-1,1])*rng.uniform(.6,1.53)
                    branch=twig(root,t,rng.uniform(.12,.91),rng.uniform(.24,.76))
                    if len(branch)>52:twig(branch[len(branch)//2],t+.82,.27,.37)
        dist,near=distance_transform_edt(opened==0,return_indices=True)
        force=opened[tuple(near)]
        span=(.0017+.0033*force)*np.clip(1+.21*b+.16*a,.4,1.65)
        split=np.exp(-np.square(dist*scale/span))*force
        lip=np.maximum(0,1-dist*scale/.035)*np.clip(.21+.24*c+.32*b+.18*a,0,1)*force
        depth=np.maximum(floor,.010*split+.005*lip)
        shade=np.maximum(missing*(.28+.08*a),.64*split+.23*lip)
        name='network'+str(i)+'.npz'
        np.savez(basepath/name,depth=depth.astype('f'),shade=shade.astype('f'),broken=missing)
        info.append([name,float(s[0,0]),float(d[0,0]),scale,w,h])
        if i==0:cv2.imwrite(str(basepath/'branches.png'),np.clip(depth[::2,::2]*11700,0,255).astype('uint8'))
        print(i,np.count_nonzero(opened),flush=True)
    (basepath/'clusters.json').write_text(json.dumps(info))
def evaluate(s,d):
    values=[np.zeros_like(s,dtype='f') for _ in range(3)]
    for name,x,y,spacing,w,h in json.loads((basepath/'clusters.json').read_text()):
        ids=np.flatnonzero((s>x)&(s<x+w)&(d>y)&(d<y+h))
        grid=np.load(basepath/name)
        coords=[(d[ids]-y)/spacing,(s[ids]-x)/spacing]
        for a,key in zip(values,['depth','shade','broken']):
            a[ids]=np.maximum(a[ids],map_coordinates(grid[key],coords,order=1))
    return values
if __name__=='__main__':networks()
