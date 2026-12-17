"""Elastic spring network under differential settlement and restrained contraction."""
from course_flow import *
from scipy.spatial import Delaunay
def grid(k):return np.load(out/f'{k}.npy').astype('f')
@njit(cache=True)
def cycles(xy,edges,axis,span,stretch,limit,foundation,eps,rounds):
    n=len(xy)
    u=np.zeros((n,2));force=np.zeros_like(u)
    active=np.ones(len(edges),np.bool_)
    residual=np.zeros(len(edges))
    for step in range(rounds):
        factor=(step+1.)/rounds
        for iteration in range(20):
            force[:]=0.
            for e in range(len(edges)):
                if not active[e]:continue
                i,j=edges[e]
                delta=stretch[e]*factor
                for k in (0,1):delta+=axis[e,k]*(u[j,k]-u[i,k])
                residual[e]=delta/span[e]
                for k in (0,1):
                    force[i,k]+=delta*axis[e,k]
                    force[j,k]-=delta*axis[e,k]
            for i in range(n):
                for k in (0,1):
                    u[i,k]+=.081*(force[i,k]-foundation[i]*u[i,k])
        for e in range(len(edges)):
            if active[e]:
                if residual[e]>limit[e]:active[e]=False
                else:limit[e]*=1.-eps*min(1.,max(0.,residual[e]/limit[e]))**3
    return ~active,residual
def run():
    rng=np.random.default_rng(200753)
    rr=grid('rr');y,x=np.where(rr>0);pick=rng.choice(len(x),len(x)//4,replace=False)
    points=(np.c_[x[pick],y[pick]]+rng.uniform(-.46,.46,(len(pick),2)))*dx+[x0,y0]
    tri=Delaunay(points)
    faces=tri.simplices
    e=faces.ravel();v=np.roll(faces,1,axis=1).ravel()
    codes=np.minimum(e,v).astype('i8')*len(points)+np.maximum(e,v)
    order=np.argsort(codes);q=np.flatnonzero(np.diff(codes[order])==0)
    edges=np.c_[e[order[q]],v[order[q]]]
    t1,t2=order[q]//3,order[q+1]//3
    center=points[faces].mean(1)
    vec=points[edges[:,1]]-points[edges[:,0]];span=np.linalg.norm(vec,axis=1)
    ok=(span<.57)&(span>.048)&(np.linalg.norm(center[t1]-center[t2],axis=1)<.35)
    ok&=sample(rr,*center[t1].T)>.48
    ok&=sample(rr,*center[t2].T)>.48
    ok&=(sample(rr,*points.T)[edges].min(1)>.47)
    edges,t1,t2,span=edges[ok],t1[ok],t2[ok],span[ok]
    A,B=edges.T
    def val(name):return sample(grid(name),*points.T)
    def avg(x):return .5*(x[A]+x[B])
    rut=val('rut');track=val('track');joint=val('joint')
    fatigue=val('fatigue');strip=val('strip')
    foundation=1.25-.84*strip
    # Geometric axial extension of a bond bridging two different settlements.
    strain=np.hypot(rut[A]-rut[B],span)-span
    shrink=.00049+.00023*avg(strip)+.00035*avg(joint)
    limit=rng.weibull(4.6,len(A))*.00185/(1.+.71*avg(fatigue)+.52*avg(strip)+.32*avg(joint))
    failed,res=cycles(points,edges,vec[ok]/span[:,None],span,shrink*span+strain,limit,foundation,.034,10)
    # Broken bonds expose their shared dual interface, including Y junctions.
    width=np.clip(res*span*20+.003*avg(strip),.0006,.023)
    data=np.c_[center[t1],center[t2],width,avg(fatigue),avg(joint)][failed]
    np.save(out/'bonds.npy',data)
    print('broken',failed.sum(),len(A),'length m',np.linalg.norm(data[:,2:4]-data[:,:2],axis=1).sum(),'width',np.percentile(data[:,4],[15,50,90]))
if __name__=='__main__':run()
