"""Local mass exchange on welded mesh cells, before mobile clast extraction.
A degraded bank yields only above a cohesive angle of repose. Equal and
opposite transfers preserve the projected volume on a triangular mesh."""
import numpy as np, cv2,json
from numba import njit
from pathlib import Path
out=Path(__file__).resolve().parents[4]/'renders/6570/growth/avenue/course'
@njit(cache=True)
def dual(p,f):
    area=np.zeros(len(p))
    marked=np.zeros(len(f),np.bool_)
    for t in range(len(f)):
        a,b,c=f[t]
        xa=p[a,0]-p[c,0];za=p[a,2]-p[c,2]
        xb=p[b,0]-p[c,0];zb=p[b,2]-p[c,2]
        da=abs(xa*zb-za*xb)/6
        area[a]+=da;area[b]+=da;area[c]+=da
        hi=max(p[a,1],p[b,1],p[c,1])
        lo=min(p[a,1],p[b,1],p[c,1])
        marked[t]=hi-lo>.0018 and lo<-.492 and da>1.e-12 and da<.00011
    return marked,area
@njit(cache=True)
def exchange(p,capacity,edges,resist,rounds):
    h=p[:,1].copy()
    vols=np.zeros(len(p))
    for n in range(rounds):
        vols[:]=0.
        for i,j in edges:
            gap=h[i]-h[j]
            if gap<0:i,j=j,i;gap=-gap
            r=np.hypot(p[i,0]-p[j,0],p[i,2]-p[j,2])
            failure=gap-.71*r-resist[i]
            if failure<=0:continue
            # At most 7 percent of the local imbalance crosses one edge.
            volume=.07*failure*min(capacity[i],capacity[j])
            vols[i]-=volume;vols[j]+=volume
        h+=vols/np.maximum(capacity,1.e-15)
    return h-p[:,1]
def relax(a,f,z,tag):
    m,area=dual(a,f)
    selected=f[m]
    if not len(selected):return np.zeros(len(a),'f')
    # Include seam duplicates in the finite area even if the adjacent
    # triangle on the other side of the seam remains perfectly flat.
    def key(p):return p[:,:3].copy(order='C').view('V12').flatten()
    active=np.unique(key(a[np.unique(selected)]))
    where=np.concatenate([u[np.isin(key(a[u]),active)] for u in np.array_split(np.arange(len(a)),7)])
    _,first,weld=np.unique(key(a[where]),return_index=True,return_inverse=True)
    weld=weld.ravel()
    p=a[where[first],:3].astype(float)
    cap=np.bincount(weld,weights=area[where])
    w=np.zeros(len(a),np.int32);w[where]=weld
    ff=w[selected].astype('i8')
    edges=np.concatenate([ff[:,[0,1]],ff[:,[1,2]],ff[:,[2,0]]])
    pairs=np.unique(edges.min(1)*len(p)+edges.max(1))
    edges=np.stack(divmod(pairs,len(p)),1).astype('i')
    xyz=np.floor(p[:,::2]/.00048).astype(int)%2048
    # The local volume's measured relief after stripping is a proxy for
    # resistance of the remaining contact. Include surrounding stone support.
    h=cv2.imread(str(out/'split-height.png'),-1).astype('f')/4e6
    rock=cv2.GaussianBlur(h,(21,21),4.8)[xyz[:,1],xyz[:,0]]
    low,high=np.percentile(rock,[18,83])
    strength=np.clip((rock-low)/(high-low),0,1)
    wet=z[where[first],3]
    cohesion=.00065+.019*strength**2*(1-.65*wet)
    shift=exchange(p,cap,edges,cohesion,9)
    actual=(p[:,1]+shift).astype('f').astype(float)-p[:,1]
    moved=float(np.maximum(0,actual)@cap)
    err=float(actual@cap)
    assert abs(err)<1.e-6 and np.isfinite(actual).all()
    a[where,1]+=actual[weld].astype('f')
    stock=np.zeros(len(a),'f');stock[where]=actual[weld]
    print('Slump',tag,len(p),moved,err,flush=True)
    (out/('slump-'+tag+'.json')).write_text(json.dumps(dict(points=len(p),moved_m3=moved,residual_m3=err)))
    return stock
