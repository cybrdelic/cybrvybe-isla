"""Finite-resolution failure and maintenance history in street coordinates (metres)."""
import numpy as np,cv2,json
from skimage.graph import route_through_array
from scipy.ndimage import map_coordinates
from scipy.spatial import Voronoi
from wheel_paths import wheel
from road_survey import basepath,lab
from PIL import Image
from numba import njit
work=lab/'distress'
pitch=.004
W,H=6020,1925
cv2.setNumThreads(3)
def sample(im,s,d):
    return map_coordinates(im,[d/pitch,s/pitch],order=1,mode='constant')
def dist(q):
    return cv2.distanceTransform(q.astype('uint8'),cv2.DIST_L2,5)
def grow():
    rng=np.random.default_rng(6570018)
    def vein(mm):
        b=mm/(1000*pitch)
        return cv2.resize(rng.standard_normal((round(H/b),round(W/b)),dtype='f'),(W,H),interpolation=cv2.INTER_CUBIC)
    # Resistance follows the actual graded aggregate envelope and moisture-
    # susceptible pockets. Use a coarse proxy for the multiyear axle loading.
    from road_failure import profile
    S,D=np.meshgrid(np.arange(0,W,5)*pitch,np.arange(0,H,5)*pitch)
    traffic=cv2.resize(wheel(S,D),(W,H))
    stone=np.empty((H,W),'f')
    for y in range(0,H,65):
        s,d=np.meshgrid(np.arange(W)*pitch,np.arange(y,min(H,y+65))*pitch)
        stone[y:y+len(s)]=profile(s,d)
    fine=vein(12);bonds=vein(49);bed=vein(235)
    weakness=.56*traffic+.10*bed+.14*bonds+.112*fine
    # The four existing cutbacks are extended where neighboring fragments
    # failed. Distinguish a feathered throw-and-roll, a saw cut and older
    # repairs by edge retreat, extent, fill and substrate exposure.
    patch=np.zeros((H,W),'uint8')
    surface=np.load(basepath/'surface.npz')
    from road_survey import local,axes
    s,d,_=axes(local({'matrix':np.eye(4).ravel()},surface['pos']))
    ids=surface['faces'][np.load(basepath/'repairs.npy')]
    coords=np.rint(np.c_[s,d]/pitch).astype('int32')
    for tri in coords[ids]:cv2.fillConvexPoly(patch,tri,1)
    original=patch.copy()
    num,cc,stats,centers=cv2.connectedComponentsWithStats(patch)
    assert num==5
    repair=np.zeros_like(patch)
    contexts=[]
    for i in range(1,num):
        a,b=centers[i]*pitch
        k=int(np.argmin(abs(np.array([3.32,6.07,10.9,20.94])-a)))
        x,y,w,h=stats[i,:4]
        t=max(0,y-155);l=max(0,x-200)
        sel=np.s_[t:y+h+155,l:x+w+200]
        mask=(cc[sel]==i).astype('uint8')
        yy,xx=np.mgrid[:mask.shape[0],:mask.shape[1]]
        u=(xx+l)*pitch-a;v=(yy+t)*pitch-b
        # Residual bond strength erodes the outline unevenly. Extend the
        # compacted course preferentially along the failed construction joint.
        reach=[.13,.068,.135,.113][k]
        coarse=(.73*bed[sel]+.27*bonds[sel]+.10*fine[sel])
        edge=(dist(1-mask)-dist(mask))*pitch
        side=[.28*np.exp(-((v+.21)/.19)**2)*np.clip(-u*2,0,1),
              .25*np.exp(-((v-.21)/.23)**2)*np.clip(u*2,0,1),
              .49*np.exp(-((v-.14)/.165)**2)*np.clip(u*3,0,1),
              .21*np.exp(-((u+.21)/.17)**2)*np.clip(-v*3,0,1)][k]
        raw=(edge<.38*reach+side+reach*.65*coarse).astype('uint8')
        raw=cv2.morphologyEx(raw,cv2.MORPH_CLOSE,np.ones((7,7),'uint8'))
        n,cl,area,cent=cv2.connectedComponentsWithStats(raw)
        raw=(cl==1+area[1:,4].argmax()).astype('uint8')
        cv2.drawContours(raw,cv2.findContours(raw,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],-1,1,-1)
        repair[sel][raw>0]=k+1
        contexts.append([float(a),float(b),k,float(raw.sum()*pitch**2)])
    # Uncracked binder, large stone and newer pavement resist extension.
    seam=dist(repair==0)+dist(repair!=0)
    cost=np.clip(1.6+1.36*stone-1.56*weakness-.51*np.exp(-seam/6),.15,3.9)
    cost+=np.array([0,.38,4.,.69,1.8],'f')[repair]
    cut=np.zeros_like(cost)
    def edgepath(p,q):
        x0,y0=p;x1,y1=q
        l=max(0,min(x0,x1)-29);r=min(W,max(x0,x1)+30)
        t=max(0,min(y0,y1)-29);b=min(H,max(y0,y1)+30)
        yy,xx=np.ogrid[t:b,l:r]
        dev=((xx-x0)*(y1-y0)-(yy-y0)*(x1-x0))/max(1,np.hypot(x1-x0,y1-y0))
        path,_=route_through_array(cost[t:b,l:r]+.004*dev**2,(y0-t,x0-l),(y1-t,x1-l))
        return np.asarray(path,dtype='i')[:,::-1]+[l,t]
    length=0.
    def trace(pts,amp,tip=True):
        nonlocal length
        if len(pts)<2:return np.array(pts)
        path=np.vstack([edgepath(a,b) for a,b in zip(pts,pts[1:])])
        x,y=path.T; length+=float(np.hypot(np.diff(x),np.diff(y)).sum()*pitch)
        w=np.minimum(1,np.linspace(4,.04,len(x))) if tip else 1.
        np.maximum.at(cut,(y,x),amp*w*np.clip(.96+.19*bonds[y,x]+.15*fine[y,x],.47,1.24))
        return path
    def walk(p,theta,L,amp,branch):
        a=[p];heading=theta
        for j in range(max(1,int(L/.13))):
            heading+=.23*(theta-heading)+rng.normal(0,.25)
            q=a[-1]+np.rint(rng.uniform(.087,.174)/pitch*np.array([np.cos(heading),np.sin(heading)])).astype(int)
            if not(90<q[0]<W-100 and 34<q[1]<H-48) or np.hypot(q[0]*pitch-14.61,q[1]*pitch-1.22)<.46:break
            if repair[tuple(q[::-1])]==2:break
            a.append(q)
        path=trace(a,amp)
        if branch and len(path)>45:
            for j in range(1+len(path)//116):
                pt=path[int(len(path)*rng.uniform(.07,.86))]
                walk(pt,theta+rng.choice((-1,1))*rng.uniform(.6,1.65),rng.uniform(.22,.91),amp*rng.uniform(.4,.8),False)
    for a,b,k,area in contexts:
        y,x=np.where((repair==k+1)&(seam<=1.2))
        for m in rng.choice(len(x),[6,3,7,4][k],replace=False):
            walk(np.array([x[m],y[m]]),np.arctan2(y[m]*pitch-b,x[m]*pitch-a),rng.uniform(.32,1.8),rng.uniform(.59,1.05),True)
    # Shrinkage splits are independent of the wheel direction.
    for i in range(14):
        x,y=rng.uniform(.83,23.1),rng.uniform(.6,7.1)
        p=np.rint(np.array([x,y])/pitch).astype(int)
        theta=rng.uniform(-.42,.42)+(np.pi/2 if i%3==0 else 0)
        for a in [theta,theta+np.pi]:walk(p,a,rng.uniform(.52,2.24),rng.uniform(.61,1.06),True)
    # Local fatigued islands. Cracks link weak grain clusters. Only fully
    # detached pieces can collapse in the final material loss pass.
    hubs=[]
    for a,b,rx,ry,num in [(4.6,1.98,1.51,.57,34),(8.74,4.61,.92,.46,19),(14.4,5.89,1.65,.62,41),(19.48,2.62,1.29,.48,32),(10.53,2.16,.9,.38,21),(2.58,5.74,.68,.41,13),(20.79,5.48,.75,.35,12)]:
        points=[]
        for j in range(2400):
            v=rng.uniform(-1,1,2)
            if v@v>1:continue
            q=np.rint(([a,b]+v*[rx,ry])/pitch).astype(int)
            if repair[q[1],q[0]] or weakness[q[1],q[0]]<rng.uniform(-.18,.49):continue
            if points and np.min(np.linalg.norm(np.asarray(points)-q,axis=1))<24:continue
            points.append(q)
            if len(points)==num:break
        # Competing load zones meet at boundaries. Trace these interfaces
        # through the local bond field, dropping weakly loaded links.
        cells=Voronoi(np.asarray(points));pts=np.rint(cells.vertices).astype(int)
        for i,j in cells.ridge_vertices:
            if min(i,j)<0:continue
            r=(pts[[i,j]]*pitch-[a,b])/[rx,ry]
            if (r*r).sum(1).max()>1.27 or np.linalg.norm(pts[i]-pts[j])>148:continue
            if rng.random()<.86:trace([pts[i],pts[j]],rng.uniform(.51,1.09),False)
            if rng.random()<.12:walk(pts[i],rng.uniform(-3.14,3.14),rng.uniform(.24,.72),.71,False)
        hubs.append([a,b,rx,ry])
    cut[repair==2]=0
    # Limit release to small, enclosed fragments under recurring traffic.
    opened=cv2.dilate((cut>.26).astype('uint8'),np.ones((3,3),'uint8'))
    n,labels,areas,centers=cv2.connectedComponentsWithStats(1-opened,connectivity=4)
    release=np.zeros_like(cut);pieces=[]
    for j in range(1,n):
        x,y,w,h,area=areas[j]
        if not (240<area<5950 and 0.31<w/h<3.2):continue
        u,v=np.rint(centers[j]).astype(int)
        if repair[v,u] or traffic[v,u]<.14 or rng.random()>.29:continue
        sel=np.s_[y:y+h,x:x+w]
        mask=(labels[sel]==j)
        release[sel][mask]=rng.uniform(.009,.032)
        pieces.append(float(area*pitch**2))
    release=cv2.GaussianBlur(cv2.dilate(release,np.ones((4,4),'uint8')),(9,9),1.44)
    # Nearest fracture strength. Avoid hard cutoff at the end of a branch.
    distance,ls=cv2.distanceTransformWithLabels((cut==0).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    force=np.r_[np.float32(0),cut[cut>0]][ls]
    width=np.clip(.58+1.14*force+.31*fine+.17*bed,.49,2.95)
    core=force*np.exp(-(distance/width)**2)
    lip=np.maximum(1-distance/12,0)*force*np.clip(.34+.35*bonds+.26*fine+.3*traffic,0,1)
    ravel=np.clip(weakness+.35*traffic-.59,0,1)*np.clip(.5-stone,.04,1.45)
    depth=.012*core+.006*lip+.0045*ravel+release
    shade=np.clip(.65*core+.29*lip+.22*ravel+release*11,0,.83)
    fade=np.clip((np.hypot(np.arange(W,dtype='f')[None,:]*pitch-14.61,np.arange(H,dtype='f')[:,None]*pitch-1.22)-.42)/.08,0,1)
    for key,a in [('depth',depth*fade),('shade',shade*fade),('seam',(dist(repair!=0)-dist(repair==0))*pitch),('repair',repair),('prior',dist(original==0)*pitch),('refine',np.minimum(distance,seam)*pitch)]:
        np.save(work/(key+'.npy'),a.astype('f'))
    result=dict(network_m=length,loss_m2=sum(pieces),released=len(pieces),patches=contexts,openArea_m2=float(np.sum(core>.24)*pitch**2))
    print(result,flush=True);(work/'history.json').write_text(json.dumps(result,indent=2))
    small=lambda x:cv2.resize(x,(1505,481),interpolation=cv2.INTER_AREA)
    preview=np.clip(194-166*small(shade)-1800*small(depth)-12*small(repair)-np.exp(-small(seam)**2/.0004)*64,0,255)
    Image.fromarray(preview.astype('uint8')).save(work/'Damage.jpg',quality=96)
if __name__=='__main__':grow()
