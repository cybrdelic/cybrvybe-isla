"""Calculate the outward facets of each small clast without a Qhull call per grain."""
import numpy as np
from numba import njit
@njit(cache=True)
def facets(clouds):
    # For noncoplanar samples a triangle belongs to the hull iff the remaining
    # samples lie strictly to one side of its plane. Orient the face outward.
    count,n,_=clouds.shape
    buf=np.empty((count*(2*n-4),3),np.int32)
    t=0
    for i in range(count):
        p=clouds[i]
        for a in range(n-2):
            for b in range(a+1,n-1):
                x=p[b,0]-p[a,0];y=p[b,1]-p[a,1];z=p[b,2]-p[a,2]
                for c in range(b+1,n):
                    u=p[c,0]-p[a,0];v=p[c,1]-p[a,1];w=p[c,2]-p[a,2]
                    nx=y*w-z*v;ny=z*u-x*w;nz=x*v-y*u
                    s=0
                    for j in range(n):
                        if j==a or j==b or j==c:continue
                        d=nx*(p[j,0]-p[a,0])+ny*(p[j,1]-p[a,1])+nz*(p[j,2]-p[a,2])
                        if d>0:s|=1
                        elif d<0:s|=2
                        else:raise ValueError('coplanar cloud')
                        if s==3:break
                    if s==3:continue
                    buf[t,0]=i*n+a
                    buf[t,1]=i*n+(c if s==1 else b)
                    buf[t,2]=i*n+(b if s==1 else c)
                    t+=1
    return buf[:t].copy()
if __name__=='__main__':
    from scipy.spatial import ConvexHull
    import time
    p=np.random.default_rng(11235).normal(0,.003,(512,14,3))
    facets(p[:1])
    for _ in range(3):
        start=time.perf_counter();f=facets(p)
        print('512 grains, warm seconds',time.perf_counter()-start)
    t=p.reshape(-1,3)[f]
    assert ((np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])*(t[:,0]-p.mean(1)[f[:,0]//14])).sum(1)>0).all()
    start=time.perf_counter()
    ref=np.vstack([ConvexHull(v).simplices+14*i for i,v in enumerate(p)])
    assert set(map(tuple,np.sort(f,axis=1)))==set(map(tuple,np.sort(ref,axis=1)))
    print(len(f),'oriented facets match Qhull exactly, reference and check seconds',time.perf_counter()-start)
