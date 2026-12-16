"""Reduced surface model. A linked crack network cuts the wearing course.
Resistance includes the same stones used to shade the surface. Distances in metres.
"""
import cv2,numpy as np,json
from scipy.ndimage import map_coordinates, gaussian_filter
from skimage.graph import route_through_array
from tooling import field
from road_survey import basepath
def uv(s,d):
    # Continuous deformation disturbs the phase of the mineral texture.
    return np.stack((s+.047*field(s,d,.42,.63,72)+.014*field(s,d,.19,.20,73),
                     d+.046*field(s,d,.65,.43,74)+.015*field(s,d,.17,.21,75)),axis=-1)
def profile(s,d):
    h=np.load(basepath/'mm.npy',mmap_mode='r')
    u=uv(s,d)
    return map_coordinates(h,[u[...,1]*2048-.5,u[...,0]*2048-.5],mode='grid-wrap',order=1)
S0=8.26
D0=1.32
res=.002
def fracture():
    rng=np.random.default_rng(29736570)
    Y,X=np.mgrid[:565,:1360]
    s=S0+X*res;d=D0+Y*res
    # Prefer mortar and existing weak interfaces. Add correlated variability
    # in bond strength instead of straight lines between seed locations.
    rock=profile(s,d)
    micro=gaussian_filter(rng.standard_normal(s.shape),2.1)
    meso=gaussian_filter(rng.standard_normal(s.shape),8.)
    cost=.22+np.clip(.9+rock*1.8+.28*micro/micro.std()+.46*meso/meso.std(),0,3.2)
    damage=np.zeros(s.shape,np.uint8)
    def trace(start,stop,w):
        x0,y0=start;x1,y1=stop
        l=max(0,min(x0,x1)-35);r=min(s.shape[1],max(x0,x1)+36)
        t=max(0,min(y0,y1)-35);b=min(s.shape[0],max(y0,y1)+36)
        dev=np.abs((X[t:b,l:r]-x0)*(y1-y0)-(Y[t:b,l:r]-y0)*(x1-x0))/max(1,np.hypot(x1-x0,y1-y0))
        weight=cost[t:b,l:r]+(dev/25)**2
        path,_=route_through_array(weight,(y0-t,x0-l),(y1-t,x1-l))
        pts=np.array([(x+l,y+t) for y,x in path],np.int32)
        cv2.polylines(damage,[pts],False,255,w)
        return pts
    # Longitudinal failure develops around a pre-existing repaired seam.
    paths=[]
    for j,(y0,left,right) in enumerate([(143,271,931),(226,33,1275),(340,110,1175),(428,422,1014)]):
        controls=[(x,int(y0+28*np.sin(x*.012+j)+rng.uniform(-34,34))) for x in range(left,right,109)]
        paths.append(np.vstack([trace(a,b,2 if j in (1,2) else 1) for a,b in zip(controls,controls[1:])]))
    def pick(k,x):
        p=paths[k];return tuple(p[np.argmin(abs(p[:,0]-x))])
    for j,positions in enumerate([[333,442,600,743,861],[231,354,493,605,724,831,979,1093],[468,574,694,811,955]]):
        for x in positions:trace(pick(j,x+rng.integers(-39,40)),pick(j+1,x+rng.integers(-73,73)),1)
    for j,x,dx,dy in [(1,190,-111,-58),(2,245,-132,71),(2,810,64,46),(3,698,43,89),(0,541,-110,-55),(2,1023,93,66),(1,1059,96,-107),(0,785,47,-75)]:
        a=pick(j,x);trace(a,(a[0]+dx,min(548,a[1]+dy)),1)
    # Failure is eligible only on enclosed pieces. Release one weakened
    # fragment, then let the unbound floor grade back to the broken lip.
    count,regions,stats,centers=cv2.connectedComponentsWithStats(255-damage,connectivity=4)
    dist=cv2.distanceTransform(255-damage,cv2.DIST_L2,5)
    pool=[]
    for j in range(1,count):
        x,y,w,h,area=stats[j]
        if 6200<area<24500 and 155<centers[j,1]<368:
            radius=dist[regions==j].max()
            if radius>38:pool.append((np.linalg.norm(centers[j]-[672,283]),j))
    assert pool,'No fully separated piece'
    j=min(pool)[1]
    release=(regions==j).astype('f')
    wear=gaussian_filter(rng.standard_normal(s.shape).astype('f'),3.7);wear/=wear.std()
    weak=gaussian_filter(rng.standard_normal(s.shape).astype('f'),15);weak/=weak.std()
    width=np.clip(.0026+.0009*wear+.0007*weak,.001,.0065)
    opening=np.exp(-np.square(dist*res/width))
    lip=np.clip(1-dist*res/.027,0,1)*np.clip(.19+.31*weak+.21*wear,0,1)
    # Wind down terminal cracks. Signed distance permits a steep but
    # continuous loss face with a more gradually varying broken floor.
    edge=cv2.distanceTransform((1-release).astype('uint8'),cv2.DIST_L2,5)*res
    release=np.maximum(release,(edge<np.clip(.006+.007*wear+.009*weak,0,.037)).astype('f'))
    rim=cv2.distanceTransform(release.astype('uint8'),cv2.DIST_L2,5)*res
    wall=gaussian_filter(release,1.5)
    dish=wall*(.019+.018*np.minimum(rim/.076,1)+.0024*wear+.002*weak)
    fade=np.clip(np.minimum(np.minimum(X,1359-X),np.minimum(Y,564-Y))/59,0,1)
    cut=fade*np.maximum(dish,opening*(.009+.002*wear)+lip*.009)
    shade=fade*np.maximum(wall*(.32+.08*wear),.75*opening+.22*lip)
    np.savez(basepath/'fatigue.npz',depth=cut.astype('f'),shade=shade.astype('f'),broken=wall)
    summary=dict(connectedPieces=len(pool),area_m2=float(release.sum()*res*res),inscribed_mm=float(2000*rim.max()),maxDepth_mm=float(cut.max()*1000),center=[S0+float(centers[j,0])*res,D0+float(centers[j,1])*res])
    print(summary)
    (basepath/'fracture.json').write_text(json.dumps(summary,indent=2))
    cv2.imwrite(str(basepath/'depth.png'),np.clip(cut*5400,0,255).astype('uint8'))
if __name__=='__main__':fracture()
