"""SI units. Conditional material estimates, not fitted palm measurements.
Profiles have a ventral groove and folded outer lips. Both mesher and solver
consume these coordinates. The baseline in growth.py remains available.
"""
import numpy as np

RIB=np.array([[-1,.08],[-.93,-.22],[-.56,-.47],[0,-.54],[.56,-.47],[.93,-.22],[1,.08],[.64,.36],[0,.14],[-.64,.36],[-1,.08]])
def moments(boundary):
    # Green's theorem on a closed polygon. Area and first two moments about x.
    x,y=boundary[:-1].T
    u,v=boundary[1:].T
    a=x*v-u*y
    return np.array([a.sum()/2,((y+v)*a).sum()/6,((y*y+y*v+v*v)*a).sum()/12])

def laminate(profile,w,depth,inner,core,rim):
    a,b,c=moments(profile)
    assert a>0
    # Sum a softer homothetic core and a denser outer fibre band.
    def weighted(k):
        return rim+(core-rim)*inner**k
    EA=a*w*depth*weighted(2)
    neutral=b*w*depth**2*weighted(3)/EA
    EI=c*w*depth**3*weighted(4)-EA*neutral**2
    return a*w*depth,neutral,EI

def tissue(water,age,fraction):
    # Longitudinal iso-strain estimate. Hardening and senescence are distinct.
    maturity=.55+.45*(1-np.exp(-age/11))
    aging=1-.34*np.clip((age-44)/46,0,1)
    matrix=22e6*(.52+.48*water)
    bundle=3.1e9*maturity*aging*(1.15-.21*water)
    return matrix*(1-fraction)+bundle*fraction

def rachis(length,age,opened,water,s):
    # Dimensions change with available water during extension and local taper.
    W=(.0107*length[:,None])*(.87+.21*water[:,None])*(1-.856*s)**.84
    depth=W*(1.03-.22*s)
    hydration=water[:,None]
    days=age[:,None]
    core=tissue(hydration,days,.041+.026*s)
    outer=tissue(hydration,days,.31+.14*s)
    area,_,EI=laminate(RIB,W,depth,.76,core,outer)
    # Fresh density follows local water fraction. Leaf burden from two ranks
    # of cuticle and mesophyll per metre, reduced near the frond tip.
    bladeArea=(.031+.52*np.sin(s*np.pi)**.85)*(1-.77*s**5)*opened[:,None]*(length[:,None]/3.3)
    mass=area*(340+490*hydration)+bladeArea*(.115+.164*hydration)
    drag=bladeArea*.43+W*1.16
    return W,depth,EI,mass,drag

def tip_work(direction,candidates,radius,wet,hard,occupied,advance,scale=1.):
    # Candidate work at an elongating tip. The stele is stiffer than the
    # hydrated cortex. A tip can reorient over several elongation increments.
    area=np.pi*radius**2
    ratio=.48
    stele=86e6*(1.1-.25*wet)
    cortex=11e6*(.82+.36*wet)
    EI=scale*np.pi*radius[:,None]**4/4*(cortex+(stele-cortex)*ratio**4)
    bend=np.arccos(np.clip((direction[:,None]*candidates).sum(2),-1,1))
    curvature=bend/np.maximum(.028,advance[:,None]+radius[:,None]*4)
    pressure=12000+95000*hard+315000*occupied
    bendJ=.5*EI*curvature**2*advance[:,None]
    soilJ=pressure*area[:,None]*advance[:,None]
    driveJ=(85000+89000*wet)*area[:,None]*advance[:,None]
    return driveJ-soilJ-bendJ,EI,pressure

def filaments(start,direction,length,ei,load,curl,links=9):
    """Inextensible 3D strands. Drying curvature persists at zero external force.
    Integrate rotations with a transported material frame and update distal
    moments to equilibrium. Refuse a bake if the tangent field does not settle.
    """
    ds=length[:,None,None]/links
    intrinsic=np.cross(direction,[0.,0.,-1.])
    intrinsic*=curl[:,None]/np.linalg.norm(intrinsic,axis=1,keepdims=True)/links
    d=np.repeat(direction[:,None],links,axis=1)
    force=load[:,None]*ds*(links-.5-np.arange(links)[None,:,None])
    def rotate(v,omega):
        a=np.linalg.norm(omega,axis=-1,keepdims=True)
        cross=np.cross(omega,v)
        return v+np.sinc(a/np.pi)*cross+.5*np.sinc(a/(2*np.pi))**2*np.cross(omega,cross)
    for _ in range(160):
        torque=np.cumsum(np.cross(d*ds,force)[:,::-1],axis=1)[:,::-1]
        torque-=d*np.sum(d*torque,axis=2,keepdims=True)
        turns=torque*ds/ei[:,None,None]
        v=direction;axis=intrinsic
        new=np.empty_like(d)
        for i in range(links):
            om=axis+turns[:,i]
            if i==0:om=om*.5
            v=rotate(v,om);axis=rotate(axis,om)
            new[:,i]=v
        if np.max(abs(new-d))<1e-7:break
        d=.72*d+.28*new
        d/=np.linalg.norm(d,axis=-1,keepdims=True)
    else:raise ValueError('Fiber load did not converge')
    return np.concatenate((start[:,None],start[:,None]+np.cumsum(new*ds,axis=1)),axis=1)

def strips(start,direction,length,ei,load,rest,links=12):
    """Quasi-static discrete elastica for strip bundles in a fixed load plane.
    Angle measured toward load. Distributed load is per unit original length.
    Backward moments, then exact tangent rotations. Handles very soft fibres
    by minimizing a convex angle energy with a tridiagonal Newton solve.
    """
    count=len(start);ds=length[:,None]/links
    force=np.linalg.norm(load,axis=1,keepdims=True)
    axis=load/np.maximum(force,1e-14)
    proj=(direction*axis).sum(axis=1,keepdims=True)
    side=axis-proj*direction
    orth=np.linalg.norm(side,axis=1,keepdims=True)
    side/=np.maximum(orth,1.e-14)
    alpha=np.arctan2(orth,proj)
    pulled=force*ds**2*(links-.5-np.arange(links)[None])
    k=ei/ds
    k=k*np.ones((1,links));k[:,0]*=2
    trailing=np.zeros_like(k);trailing[:,:-1]=k[:,1:]
    ref=np.broadcast_to(rest,(count,links))/links
    angle=np.cumsum(ref,axis=1).copy()
    def delta(a):
        d=a.copy();d[:,1:]-=a[:,:-1]
        return d
    for _ in range(18):
        # A positive majorizer avoids an indefinite Hessian for upright tips.
        diff=k*(delta(angle)-ref)
        rhs=pulled*np.sin(alpha-angle)-diff
        rhs[:,:-1]+=diff[:,1:]
        diag=k+trailing+pulled*np.maximum(.05,np.cos(alpha-angle))
        for i in range(1,links):
            ratio=k[:,i]/diag[:,i-1]
            diag[:,i]-=ratio*k[:,i]
            rhs[:,i]+=ratio*rhs[:,i-1]
        rhs[:,-1]/=diag[:,-1]
        for i in range(links-2,-1,-1):
            rhs[:,i]=(rhs[:,i]+trailing[:,i]*rhs[:,i+1])/diag[:,i]
        angle+=np.clip(rhs,-.36,.36)
        if np.max(np.abs(rhs))<1.e-7:break
    tangent=direction[:,None]*np.cos(angle[...,None])+side[:,None]*np.sin(angle[...,None])
    fixed=(orth[:,0]<1e-9)
    tangent[fixed]=direction[fixed,None]
    return np.concatenate((start[:,None],start[:,None]+np.cumsum(tangent*ds[...,None],axis=1)),axis=1)
