"""Choose a measured roof section only when independent returns support it.
All coordinates are metres. Existing multi-ridge sections and photo studies
take precedence. Roof samples constrain profiles, never become render geometry.
"""
import numpy as np

def fit_section(bounds, xx, zz, surface, base, previous):
    x0,z0,x1,z1=bounds
    ok=np.isfinite(surface)&(surface>base-.7)&(surface<base+3.75)
    x,z,height=xx[ok],zz[ok],surface[ok]
    if len(x)<42:
        return None
    # Use whole two-metre tiles for validation to avoid random adjacent samples.
    hold=(np.floor(x/2).astype(int)+3*np.floor(z/2).astype(int))%5==0
    if min(hold.sum(),(~hold).sum())<10:
        return None
    def error(h,select):
        return float(np.mean(np.minimum(abs(h[select]-height[select]),1.5)))
    reference=error(previous(x,z),hold)
    winner=None
    for axis,(coord,lo,hi) in enumerate(((x,x0,x1),(z,z0,z1))):
        if hi-lo<4:continue
        for f in np.arange(.25,.76,.05):
            ridge=lo+(hi-lo)*f
            span=min(hi-ridge,ridge-lo)
            shape=np.minimum((coord-lo)/(ridge-lo),(hi-coord)/(hi-ridge))
            train=~hold
            if min((coord[train]<ridge).sum(),(coord[train]>ridge).sum())<8:continue
            a=np.stack([np.ones_like(shape),shape],axis=1)
            weight=train.astype(float)
            for _ in range(4):
                v=np.linalg.lstsq(a*weight[:,None],height*weight,rcond=None)[0]
                weight=np.sqrt(np.minimum(1,.17/np.maximum(.001,abs(a@v-height))))*train
            edge,rise=map(float,v)
            if not (base-.05<=edge<=base+.67 and .24<=rise<=min(2.45,.51*span)):continue
            cost=error(a@v,train)
            if winner is None or cost<winner[0]:
                winner=cost,axis,float(ridge),edge,rise,error(a@v,hold)
    if winner is None:return None
    cost,axis,ridge,edge,rise,test=winner
    # Reject ambiguous roofs or an improvement smaller than the roof build-up.
    if test>.32 or test+.155>reference or test>.7*reference:return None
    return dict(axis=axis,ridge=ridge,eave=edge,rise=rise,heldOut=int(hold.sum()),
                referenceMAE=reference,profileMAE=test)
