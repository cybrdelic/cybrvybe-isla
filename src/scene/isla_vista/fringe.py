"""Exposed sheath bundles attached to the actual triangles of retained leaf bases."""
import numpy as np,json
from growth import lab,unit
from biomechanics import tissue,strips
from tissue import grid_mesh

def trace(mesh,row,col):
    # Same diagonal as glTF, barycentric coordinates in tissue space.
    r=np.minimum(np.floor(row).astype(int),len(mesh)-2)
    c=np.minimum(np.floor(col).astype(int),mesh.shape[1]-2)
    x=(col-c)[...,None];y=(row-r)[...,None]
    return (mesh[r,c]*(1-np.maximum(x,y))+mesh[r+1,c+1]*np.minimum(x,y)
            +mesh[r+1,c]*np.maximum(0,y-x)+mesh[r,c+1]*np.maximum(0,x-y))

def tracks(P,age,seed,factor):
    rng=np.random.default_rng(seed)
    n=P.shape[1]-1
    # Neighbour strands of a bundle share one delamination front. Each
    # continues obliquely from a lower part of the sheath to its lateral
    # margin or its torn upper edge. Age exposes more of the sleeve.
    decayed=1-np.exp(-age/21)
    count=round((51+41*decayed)*factor)
    upper=rng.random(count)<.42
    sign=rng.choice([-1,1],count)
    edge=np.where(upper,rng.uniform(.06,.94,count),np.where(sign==1,.996,.004))
    end=np.where(upper,1.,rng.uniform(.22,.99,count))
    drift=np.where(upper,rng.uniform(.015,.12,count),rng.uniform(.08,.29,count))
    rise=rng.uniform(.26,.58,count)
    classSize=rng.integers(4,9,count)
    group=np.repeat(np.arange(count),classSize)
    size=len(group)
    aux=lambda:rng.normal(size=size)
    radius=rng.uniform(.00014,.00056,count)[group]*rng.uniform(.61,1.29,size)*np.sqrt(factor)
    slope=sign[group]
    s=np.linspace(0,1,9)[None]
    j=np.clip(edge[group]+.007*aux(),0,1)
    i=np.clip(end[group]+.023*aux(),.21,1.)
    col=j[:,None]-slope[:,None]*drift[group,None]*(1-s)**1.16
    row=i[:,None]-(1-s)*np.minimum(.95*i,rise[group])[:,None]
    col+=.005*aux()[:,None]*np.sin(s*np.pi)
    anchor=trace(P,28*row,n*np.clip(col,0,1))
    outward=unit(anchor*[1,1,0])
    # Shrinking connective tissue releases length between attachment sites.
    slack=rng.uniform(.001,.012,count)[group]*(.21+.79*decayed)*factor
    lift=(slack[:,None]*np.sin(.94*np.pi*s)**1.4+(.001+radius[:,None])*s)
    bound=anchor+outward*lift[...,None]
    direction=unit(bound[:,-1]-bound[:,-3])
    side=unit(np.cross([0,0,1],outward[:,-1]))
    azimuth=side*(.32*aux()+slope*.14)[:,None]
    heading=unit(direction+outward[:,-1]*rng.uniform(.18,.71,size)[:,None]+azimuth)
    length=factor*(.017+.091*rng.beta(1.35,2.4,count)[group])*rng.uniform(.42,1.34,size)
    dry=np.clip(decayed+.11*aux(),0,1)
    return bound,heading,length,radius,dry,side

def finish(traces,tag):
    if not traces:return
    bound,heading,L,r,dry,side=map(np.concatenate,zip(*traces))
    # Mechanical estimate for a bundle with imperfect inter-fiber bonding.
    # The loose end tapers as filaments separate. Its roots remain bonded.
    g=0 if tag=='weightless' else 9.81
    wind=5 if tag=='wind' else 0
    E=tissue(1-dry,45,.61)
    B=np.pi*r**4/4*E*(.088-.066*dry)
    load=np.pi*r[:,None]**2*610*[0.,0.,-g]+r[:,None]*[.75*wind**2,0,0]
    # The intrinsic bend remains in no gravity. Use a vanishing plane
    # reference to parameterize the curvature for that control.
    if not g:load[:,2]=-1.e-13
    t=np.linspace(0,1,11)
    free=strips(bound[:,-1],heading,L,B[:,None]*(1-.74*t[1:])**3,load,(.15+.014*dry*L/r)[:,None].clip(0,2.15),links=10)
    path=np.concatenate([bound,free[:,1:]],1)
    # Flattened vascular bundles. Transport the cross section without
    # camera-facing geometry, so each fiber remains visible edge-on.
    tangent=unit(np.gradient(path,axis=1))
    e=np.empty_like(tangent)
    e[:,0]=unit(np.cross(tangent[:,0],unit(path[:,0]*[1,1,0])))
    for i in range(1,path.shape[1]):
        v=tangent[:,i]
        e[:,i]=unit(e[:,i-1]-v*(v*e[:,i-1]).sum(1,keepdims=True))
    v=unit(np.cross(tangent,e))
    taper=np.r_[np.linspace(.45,1,9),(.016+.984*(1-t[1:]))**.78]
    shape=np.array([[1,0],[0,.58],[-1,0],[0,-.58],[1,0]])
    surface=path[:,:,None]+(r[:,None]*taper)[:,:,None,None]*(e[:,:,None]*shape[:,0,None]+v[:,:,None]*shape[:,1,None])
    color=([.26,.117,.045]+dry[:,None,None,None]*[.64,.48,.29])*(.48+.52*np.sqrt(np.linspace(0,1,19)))[None,:,None,None]
    uv=np.zeros((*surface.shape[:-1],2),'f')
    uv[...,0]=(np.arange(len(L))*.618%1)[:,None,None]+np.arange(5)*.001
    uv[...,1]=np.linspace(0,.23,19)[None,:,None]
    assert np.isfinite(surface).all() and np.max(abs(surface[:,0,:4].mean(1)-bound[:,0]))<1.e-7
    out=dict(fringeP=surface.reshape(-1,3).astype('f'),fringeF=grid_mesh(surface),fringeU=uv.reshape(-1,2),fringeC=np.broadcast_to(color,surface.shape).reshape(-1,3).astype('f'))
    np.savez(lab/(tag+'-fringe.npz'),**out)
    stats=dict(bases=len(traces),filaments=len(r),freeLengthMM=np.percentile(L*1000,[5,50,95]).tolist(),vertices=len(out['fringeP']))
    (lab/(tag+'-fringe.json')).write_text(json.dumps(stats,indent=1))
    print(tag,stats,flush=True)
