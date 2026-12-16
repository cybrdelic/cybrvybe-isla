"""Sea-level clear-sky transport for Del Playa. Distances in km, unit incident beam.
Single scatter follows curved rays. Higher orders use a plane-parallel discrete
ordinate solve, retaining the angular mean for each successive source.
"""
from pathlib import Path
import json, time
import os
import cv2
import numpy as np
from scipy.ndimage import map_coordinates
from numpy.polynomial.legendre import leggauss

OUT = Path(__file__).resolve().parents[3]/'renders/6570/afternoon'
LUT = Path(__file__).resolve().parents[3]/'assets/isla-air-v1.hdr'
R, TOP = 6360., 60.
RAY = np.array([.005802,.013558,.0331])
OZONE = np.array([.00065,.001881,.000085])
AER = .032  # assumed aerosol optical depth .0384, not local weather observations
ALBEDO = np.array([.16,.145,.115])
OMEGA = .90
G = .79
N, H, W = 32, 96, 128

def density(h):
    return np.exp(-h/8), np.exp(-h/1.2), np.maximum(0,1-abs(h-25)/15)

def optical(h):
    r,m,o = density(h)
    return r[...,None]*RAY + m[...,None]*AER + o[...,None]*OZONE

def distance(h,mu):
    b = (R+h)*mu
    return np.sqrt(b*b+(TOP-h)*(2*R+TOP+h))-b

def transmission(h,mu,steps=80):
    """Sun visibility at a sample. Exclude paths intercepted by the planet."""
    t = distance(h,mu)
    z,w = leggauss(steps)
    tau = np.zeros(np.broadcast(h,mu).shape+(3,))
    for x,k in zip((z+1)/2,w/2):
        a = np.sqrt((R+h)**2+(t*x)**2+2*(R+h)*mu*t*x)-R
        tau += k*optical(a.clip(0))
    lit = (mu>=0) | ((R+h)**2*(1-mu*mu)>R*R)
    return np.exp(-tau*t[...,None])*lit[...,None]

def phase(c):
    return 3*(1+c*c)/(16*np.pi), (1-G*G)/(4*np.pi*(1+G*G-2*G*c)**1.5)

def diffuse(suns,layers=120,streams=12,orders=14):
    """Integrate incoming radiance from both hemispheres and reflect ground flux.
    Explicit direct source in order one. Subsequent orders use the previous
    angular mean and ground irradiance, never the direct beam again.
    """
    edges=TOP*np.linspace(0,1,layers+1)**2
    h=(edges[:-1]+edges[1:])/2
    dz=np.diff(edges)
    ext=optical(h)
    r,m,_=density(h)
    br=r[:,None]*RAY
    bm=m[:,None]*AER*OMEGA
    direct=transmission(h[:,None],suns[None,:])
    up=transmission(np.array(0.),suns)*suns[:,None]*ALBEDO/np.pi
    ground=up.copy()
    mean=np.zeros_like(direct)
    total=np.zeros_like(direct)
    mu,wt=leggauss(2*streams)
    phi=(np.arange(48)+.5)*np.pi/48
    c=mu[:,None,None]*suns[None,:,None]+np.sqrt((1-mu[:,None,None]**2)*(1-suns[None,:,None]**2))*np.cos(phi)
    pr,pm=[p.mean(axis=2) for p in phase(c)]
    half=np.exp(-.5*dz[None,:,None]*ext[None,:,:]/abs(mu[:,None,None]))
    residual=[]
    for order in range(orders):
        incoming=np.zeros_like(mean)
        flux=np.zeros_like(up)
        for i,u in enumerate(mu):
            # u denotes direction from receiver toward source.
            if order==0:
                src=direct*(br[:,None,:]*pr[i,:,None]+bm[:,None,:]*pm[i,:,None])/ext[:,None,:]
            else:
                src=mean*((br+bm)/ext)[:,None,:]
            ray=up if u<0 else np.zeros_like(up)
            for j in (range(layers) if u<0 else reversed(range(layers))):
                mid=src[j]+(ray-src[j])*half[i,j]
                incoming[j]+=mid*(.5*wt[i])
                ray=src[j]+(mid-src[j])*half[i,j]
            if u>0:
                flux+=ray*(2*wt[i]*u)
        up=flux*ALBEDO
        ground+=up
        total+=incoming
        mean=incoming
        residual.append(float(incoming.max()))
    return h,total,ground,residual

def bake():
    start=time.perf_counter()
    OUT.mkdir(parents=True,exist_ok=True)
    suns=np.linspace(0,1,N)**2
    h,J,ground,residual=diffuse(suns)
    print('Scattering order maxima',residual,flush=True)
    assert residual[-1]<residual[0]*.001
    # Precompute curved solar transmittance independently of the look direction.
    heights=TOP*np.linspace(0,1,193)**2
    mu=np.linspace(-.16,1,581)
    T=transmission(heights[:,None],mu[None,:])
    elev=np.linspace(0,1,H-1)**2*np.pi/2
    view=np.sin(elev)[:,None]
    az=np.linspace(0,np.pi,W)
    dist=distance(0,view)
    atlas=np.empty((N,H,W,3))
    for i,s in enumerate(suns):
        c=view*s+np.cos(elev)[:,None]*np.sqrt(1-s*s)*np.cos(az)
        pr,pm=phase(c)
        trans=np.ones((H-1,1,3))
        L=np.zeros((H-1,W,3))
        # Short intervals near the observer resolve the aerosol layer at grazing angles.
        steps=96
        for j in range(steps):
            a,b=(j/steps)**2,((j+1)/steps)**2
            t=dist*(a+b)*.5
            alt=np.sqrt(R*R+t*t+2*R*view*t)-R
            sunmu=(R*s+t*c)/(R+alt)
            coords=np.array(np.broadcast_arrays(np.sqrt(alt/TOP)*192,(sunmu+.16)*500))
            beam=np.stack([map_coordinates(T[:,:,k],coords,order=1,mode='nearest') for k in range(3)],axis=-1)
            local=np.stack([np.interp(alt,h,J[:,i,k]) for k in range(3)],axis=-1)
            r,m,_=density(alt)
            br=r[...,None]*RAY
            bm=m[...,None]*AER*OMEGA
            extinction=optical(alt)
            fraction=-np.expm1(-extinction*(dist*(b-a))[...,None])
            scatter=beam*(br*pr[...,None]+bm*pm[...,None])+(br+bm)*local
            L+=trans*fraction*scatter/extinction
            trans*=1-fraction
        atlas[i,:-1]=L
        atlas[i,-1]=ground[i]
    assert np.isfinite(atlas).all() and atlas.min()>=0, (atlas.min(),atlas.max())
    packed=atlas.reshape(4,8,H,W,3).transpose(0,2,1,3,4).reshape(4*H,8*W,3)
    temp=LUT.with_name(f'isla-air-{os.getpid()}.tmp.hdr')
    if not cv2.imwrite(str(temp),packed[:,:,::-1].astype('f')):
        raise IOError(temp)
    temp.replace(LUT)
    info=dict(seconds=time.perf_counter()-start,orders=residual,maximum=float(atlas.max()),shape=list(packed.shape))
    (OUT/'air.json').write_text(json.dumps(info,indent=2))
    print(info)
if __name__=='__main__':
    bake()
