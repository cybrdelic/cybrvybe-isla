"""Coupled reduced plate, wheel exposure, surface water and mobile bed. SI units.
The survey is the initial-condition mesh. No image or camera inputs to this solver."""
from network_wear import work,parts,stage,get,roads,src,draw
from wear_cut import paint
from pathlib import Path
import numpy as np, cv2, json,time,sys
from numba import njit
from scipy.ndimage import gaussian_filter as blur, map_coordinates
from scipy.fft import rfft2,irfft2
from scipy.interpolate import CubicSpline
out=work/'course'
out.mkdir(exist_ok=True)
cv2.setNumThreads(2)
dx=.10
x0,y0=-78.,-100.
shape=(1700,3520)
def inv(x,y):return (y-y0)/dx,(x-x0)/dx
def sample(im,x,y):return map_coordinates(im,inv(x,y),order=1,mode='nearest')
def sat(x):return np.clip(x,0,1)
def raster():
    # Use pre-scatter geometry, before the network trial's synthetic wear fields.
    m,r=get(src)
    rr=np.zeros(shape,'u1');h=np.full(shape,np.nan,'f')
    for i,j in roads:
        pr=parts(m,i)[j];p=r(pr['attributes']['POSITION']).reshape(-1,3);f=r(pr['indices']).reshape(-1,3)
        v,u=inv(p[:,0],p[:,2]);base=-.314 if i==2976 else -.482
        paint(h,u,v,p[:,1]-base,f)
        draw(rr,np.ascontiguousarray(p[:,::2]),f,x0,y0,1/dx,2 if i==2976 else 3 if i==2979 or j==2 else 1)
    rr[~np.isfinite(h)]=0
    return rr,np.nan_to_num(h).clip(-.072,.008)
def paths(rr,seed):
    rng=np.random.default_rng(seed)
    from skimage.morphology import skeletonize
    # Wheel tracks follow a surveyed medial line, split into curved
    # longitudinal runs including the two cross streets.
    d=cv2.distanceTransform((rr>0).astype('u1'),cv2.DIST_L2,5)*dx
    ridge=skeletonize((rr!=0)&(rr!=2))
    from scipy.spatial import cKDTree
    v,u=np.nonzero(ridge)
    sel=d[v,u]>2.
    v=v[sel];u=u[sel]
    coords=np.c_[u,v].astype(float)*dx
    tree=cKDTree(coords)
    _,ii=tree.query(coords,k=45)
    a=coords[ii]-coords[:,None]
    ang=.5*np.arctan2((2*a[:,:,0]*a[:,:,1]).mean(1),(a[:,:,0]**2-a[:,:,1]**2).mean(1))
    # Lateral wander and correlated axle track spacing at each station.
    turns=sat((d[v,u]-3.98)/1.1)
    contact=np.zeros(shape,'f');braking=contact.copy()
    for lane in (-1,1):
        for k in range(48):
            offsets=cv2.resize(rng.normal(0,.24,(31,64)).astype('f'),shape[::-1],interpolation=cv2.INTER_CUBIC)[v,u]
            gauge=rng.uniform(1.39,1.83)
            axis=lane*(1.76+offsets+rng.normal(0,.22))+.42*turns*rng.normal()
            load=rng.uniform(.71,1.28)**3.2
            for sign in (-1,1):
                shift=(axis+sign*.5*gauge)/dx
                rows=np.rint(v+np.cos(ang)*shift).astype(int);cols=np.rint(u-np.sin(ang)*shift).astype(int)
                np.add.at(contact,(rows,cols),load)
                np.add.at(braking,(rows,cols),turns*load)
    contact=blur(contact,1.55);braking=blur(braking,7.)
    exposure=sat(contact/7.8+.13*blur(contact,6.)+.12*braking)
    court=rr==2
    exposure[court]=.24*sat(d[court]/1.45)
    return d,exposure,braking
@njit(cache=True)
def transport(height,valid,water,bed,traffic,opened,cell,steps):
    """Open drains at the mask edge. Flux-limited, simultaneous mass transfers."""
    ids=np.flatnonzero(valid.ravel())
    cols=valid.shape[1]
    H=height.ravel();M=valid.ravel();Q=water.ravel();L=traffic.ravel();O=opened.ravel()
    b=bed.reshape(3,-1);dq=np.zeros_like(Q);db=np.zeros_like(b)
    soak=np.zeros_like(Q);drained=0.;exported=0.;crushed=0.
    neighbors=(-cols,cols,-1,1)
    for t in range(steps):
        for i in ids:
            intake=Q[i]*(.0018+.034*O[i])
            soak[i]+=intake;dq[i]-=intake
            head=H[i]+Q[i]
            diff=0.;j=i
            for step in neighbors:
                k=i+step
                gap=head-(H[k]+Q[k]) if M[k] else Q[i]+.0006
                if gap>diff:diff=gap;j=k
            flux=min(.36*diff,.65*Q[i])
            if flux>0:
                dq[i]-=flux
                if M[j]:dq[j]+=flux
                else:drained+=flux
            # Represent crushing and displacement by repeated passes
            # following the storm. Preserve mass in all three size bins.
            if t==0:
                c=b[2,i]*L[i]*.22
                db[2,i]-=c;db[1,i]+=c*.63;db[0,i]+=c*.37;crushed+=c
            for k in range(3):
                if b[k,i]<=0.:continue
                diameter=(.00016,.0012,.0075)[k]
                shields=Q[i]*diff/cell/(1.65*diameter)
                adv=min(.56,max(0.,(shields-.048)*.76))*flux/max(Q[i],1e-10)
                mass=b[k,i]*adv
                if mass>0:
                    db[k,i]-=mass
                    if M[j]:db[k,j]+=mass
                    else:exported+=mass
                if t==0 and L[i]>.04:
                    # Rolling tire expels particles into the closest low-load pocket.
                    best=i;score=L[i]+6*H[i]
                    for direction in neighbors:
                        m=i+direction
                        if M[m] and L[m]+6*H[m]<score:
                            best=m;score=L[m]+6*H[m]
                    mass=.26*L[i]*b[k,i]
                    db[k,i]-=mass;db[k,best]+=mass
        for i in ids:
            Q[i]+=dq[i];dq[i]=0.
            for k in range(3):
                b[k,i]+=db[k,i];db[k,i]=0.
    return soak.reshape(valid.shape),drained,exported,crushed
def plate(E,h,K,load,cell):
    # Infinite plate on an elastic foundation. Unit pressure patch sampled
    # on a padded periodic domain. Return peak bending tensile strain.
    n=128
    a=np.arange(n);v,u=np.meshgrid(a-n//2,a-n//2)
    contact=sat((np.sqrt(load/(530000*np.pi))/cell+.5)-np.hypot(u,v))
    p=contact*load/(cell**2*contact.sum())
    f=4*np.sin(np.pi*a/n)**2/cell**2
    lam=f[:,None]+f[None,:n//2+1]
    D=E*h**3/(12*(1-.34**2))
    w=irfft2(rfft2(p)/(K+D*lam**2))
    eps=-np.gradient(np.gradient(w,cell,axis=1),cell,axis=1)*h*.5
    assert abs(K*w.sum()*cell**2/load-1)<1e-7
    return eps.max(),w.max()
def solve():
    start=time.perf_counter();rr,h=raster();d,track,brake=paths(rr,713)
    mask=rr>0;edge=sat(1-d/.73)
    patch=rr==3
    joint=cv2.dilate(patch.astype('u1'),np.ones((5,5),'u1')).astype('f')-patch
    rng=np.random.default_rng(8821)
    # Spatial construction variation in compacted thickness and soil stiffness.
    z=lambda a,b:cv2.resize(rng.standard_normal((a,b)).astype('f'),shape[::-1],interpolation=cv2.INTER_CUBIC)
    thick=np.clip(.068+.005*z(112,197)+.003*z(375,718),.048,.094)
    K=np.clip(89+21*z(44,87)+11*z(103,265),35,158)
    grade=.016*np.minimum(d,3.7)+h+.0015*z(44,85)
    fatigue=np.zeros_like(h);rut=fatigue.copy();wet=fatigue.copy();strip=fatigue.copy()
    bed=np.zeros((3,*shape),'f')
    opening=sat(-h/.035)
    log=[];mass=0.;leak=0.
    for n in range(12):
        temp,rain,load=[(14,.009,9100),(28,.002,12100),(36,0.,13800),(16,.018,14200)][n%4]
        film=mask.astype('f')*rain
        intake,drained,loss,crushed=transport(grade-rut,mask,film,bed,track,opening,dx,14)
        leak+=loss
        err=abs(intake.sum(dtype=float)+drained+film.sum(dtype=float)-mask.sum()*rain)
        wet=sat(.28*wet+intake/.021)
        E=1e9*(.65+3.9*np.exp(-.02/(.042*np.exp(-.081*(temp-20)))))
        # Interpolate exact wheel solutions for different support, thickness.
        a=(K*(1-.51*wet)*(1-.37*edge)).clip(20,160)
        t=(thick*(1-.17*strip-.16*opening)).clip(.034,.094)
        lut=np.array([[plate(E,b*.001,k*1e6,load,.04) for k in range(20,161,20)] for b in range(34,95,10)],'f')
        where=[(t*1000-34)/10,(a-20)/20]
        eps,w=[map_coordinates(lut[:,:,k],where,order=1,mode='nearest') for k in range(2)]
        cycles=7200.*(track+.035*edge+.09*sat(brake))
        fatigue+=sat(mask*cycles/291000.*(eps/.00041)**3.65*(1+.45*wet+.84*joint)) * (1-sat(fatigue*.34))
        rut+=mask*cycles*w*.00029*np.exp(-rut/.007)*np.exp(.025*(temp-22))
        strip=sat(strip+wet*(.08+.32*track+.23*edge+.19*joint))
        opening=np.maximum(opening,sat(fatigue-.53)*.61+strip*.33)
        generated=mask*(.00005*track+.00026*strip*(.18+track+edge)+.00018*opening*wet)
        mass+=generated.sum(dtype=float)
        for k,fraction in enumerate([.32,.39,.29]):bed[k]+=generated*fraction
        log.append([n,float(np.percentile(fatigue[mask],80)),float(err),float(crushed*dx**2)])
    balance=abs(bed.sum(dtype=float)+leak-mass)/mass
    assert balance<1e-5 and bed.min()>=-1e-8 and max(t[2] for t in log)<.01
    data=dict(active=int(mask.sum()),waterErrorM3=max(t[2] for t in log)*dx**2,generatedM3=mass*dx**2,exportedM3=leak*dx**2,massError=balance,steps=log,seconds=time.perf_counter()-start)
    print(data,flush=True)
    (out/'history.json').write_text(json.dumps(data,indent=2))
    for name,im in dict(track=track,brake=brake,wet=wet,strip=strip,fatigue=fatigue,rut=rut,edge=edge,joint=joint,fine=bed[0],sand=bed[1],coarse=bed[2],rr=rr).items():
        np.save(out/(name+'.npy'),im.astype('f2') if name!='rr' else im)
        print(name,np.percentile(im[mask],[25,50,90,99,100]),flush=True)
if __name__=='__main__':solve()
