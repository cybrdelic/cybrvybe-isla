"""Static secondary deflection of the growing axis from eccentric crown loads.
One-way coupling. Grade is clamped, no soil pull-out or wind dynamics."""
from growth import *
from biomechanics import rachis,tissue
from scipy.integrate import cumulative_trapezoid

def solve(m,d,key):
    n=385 if int(m['seed'])==70 else 209
    skin=d['stemP'].reshape(-1,n,3).astype('d')
    z=skin[:,0,2]
    # Complete angular sections all the way up to the highest leaf insertion.
    start=np.searchsorted(z,0.)
    end=np.searchsorted(z,min(z.max()-.09,m['lines'][:,0,2].max()))+1
    z=z[start:end]-z[start]
    radii=np.linalg.norm(skin[start:end,:-1,:2],axis=2)
    water=np.interp(z,m['history'][:,0],m['history'][:,1])
    age=len(m['history'])-np.searchsorted(m['history'][:,0],z)
    # Integrate E(r) = E0 + (Es-E0)*(r/R)^3 in polar coordinates.
    core=tissue(water,age,.061);outer=tissue(water,age,.51)
    integrated=core/4+(outer-core)/7
    theta=np.arange(n-1)*2*np.pi/(n-1)
    basis=np.array([np.cos(theta),np.sin(theta)])
    EI=np.einsum('ni,ai,bi,n->nab',radii**4,basis,basis,integrated*2*np.pi/(n-1))
    lines=m['lines'];p=.5*(lines[:,1:]+lines[:,:-1])
    ds=np.linalg.norm(np.diff(lines,axis=1),axis=2)
    L=ds.sum(axis=1)
    wind=5. if key=='wind' else 0.
    g=0. if key=='weightless' else 9.81
    _,_,_,mass,drag=rachis(L,m['ages'],m['opened'],m['waterIndex'],(np.arange(36)[None]+.5)/36)
    t=unit(np.diff(lines,axis=1))
    v=np.array([wind,0,0])-t*t[:,:,:1]*wind
    f=(.605*drag[...,None]*np.linalg.norm(v,axis=2,keepdims=True)*v-mass[...,None]*[0,0,g])*ds[...,None]
    joint=lines[:,0,2]
    # Centreline moment plus lateral force lever arm. Only transmit below each joint.
    moment=(f[:,:,:2]*p[:,:,2:3]-p[:,:,:2]*f[:,:,2:3]).sum(axis=1)
    reactions=(joint[None]>z[:,None])
    total=reactions@moment-z[:,None]*(reactions@f[:,:,:2].sum(axis=1))
    total[:,0]+=.605*wind**2*2*radii.mean(1)*(z[-1]-z)**2/2
    curvature=np.linalg.solve(EI,total[...,None])[...,0]
    slope=cumulative_trapezoid(curvature,z,axis=0,initial=0.)
    drift=cumulative_trapezoid(slope,z,axis=0,initial=0.)
    assert abs(slope).max()<.18
    def shift(p,h):
        q=p.copy()
        for c in range(2):
            a=np.interp(h,z,slope[:,c])
            q[...,c]+=np.interp(h,z,drift[:,c])+a*(p[...,2]-h)
            q[...,2]-=a*p[...,c]
        return q
    d['stemP']=shift(d['stemP'],d['stemP'][:,2])
    for name in ('rib','leaf'):
        pts=d[name+'P'].reshape(len(joint),-1,3)
        d[name+'P']=shift(pts,joint[:,None]).reshape(-1,3)
    if 'fiberP' in d:
        pts=d['fiberP'].reshape(-1,30,3)
        d['fiberP']=shift(pts,pts[:,1:2,2]).reshape(-1,3)
    return dict(baseRigidityNm2=float(EI[0,0,0]),topBendMM=(drift[-1]*1000).tolist(),maxSlope=float(abs(slope).max()))
def finish(key):
    m=dict(np.load(lab/(key+'.npz')))
    path=lab/(key+'-mesh.npz')
    d=dict(np.load(path))
    if 'applied' in d:return
    stats=solve(m,d,key)
    print(key,stats,flush=True)
    np.savez(path,**d,applied=1)
    (lab/(key+'-stem.json')).write_text(json.dumps(stats,indent=1))
if __name__=='__main__':
    import sys
    for k in sys.argv[1:]:finish(k)
