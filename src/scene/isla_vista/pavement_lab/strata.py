"""Cross-lane breakup, metric texture charts and deposited mineral fragments."""
import numpy as np
from scipy.spatial import cKDTree,ConvexHull
from scipy.ndimage import map_coordinates
from fracture_uv import unwrap,metric
from pathlib import Path
import json,time
from numba import njit

# Six different failures in the near and middle ground of the original cameras.
# Nominal centre, damaged length, shear angle, strength, lateral migration.
bands=[(-128,8,.19,1.0,.52),(-45,8.8,-.27,.87,.8),(-14.8,7,.24,.81,.6),
       (16.,6.8,-.23,.95,.32),(107.4,9.2,.16,1.,.72),(175,7.7,-.25,.94,.38)]
def smooth(v):
    v=np.clip(v,0,1);return v*v*(3-2*v)
def breakup(index,s,d):
    c,length,skew,strength,delta=bands[index]
    rng=np.random.default_rng(728323+index)
    def field(dx,dy):
        mat=rng.normal(size=(int(9/dy)+6,int(15/dx)+6)).astype('f')
        return map_coordinates(mat,[d/dy+2,(s-c+7.5)/dx+2],order=3)
    wide=field(1.6,1.9);medium=field(.74,.46);scar=field(.14,.095)
    grain=field(.027,.018);fine=field(.013,.012)
    u=s-c-skew*(d-3.8)-delta*field(1.6,1.1)-.117*scar-.03*grain
    mask=smooth((length*.50-abs(s-c))/.72)*smooth((length*.48-abs(u))/.89)
    # Irregular slab boundaries. Coarse material stays level until locally
    # unsupported. Split, settle or shed a plate instead of rounding its top.
    pts=rng.uniform([-7,-1],[7,9],(int(140/[.15,.27,.1,.18,.33,.14][index]),2))
    query=np.c_[s-c+.08*medium+.019*scar+.007*grain,d+.09*wide+.029*scar+.009*fine]
    ds,ids=cKDTree(pts).query(query,k=2)
    gap=(ds[:,1]-ds[:,0])*.5
    plate=rng.normal(size=len(pts))[ids[:,0]]
    trough=np.exp(-(u/(.34+delta))**2)
    load=np.exp(-((np.minimum(d,7.615-d)-1.56-.22*wide)/.65)**2)
    stress=np.clip(.47+.12*medium+.12*wide+.34*trough+.33*load,0,1)
    joint=smooth((.018+.021*stress+.008*scar-gap)/.026)*stress
    # Two regimes: continuous transversely sheared wearing course and scattered
    # block spalls in the wheel paths. Correlate material loss within a plate.
    bias=[.51,.29,.16,.41,.51,.34][index]
    weakness=.32+.18*medium+.09*wide+trough*bias+.25*load+.15*plate+.04*scar+.016*grain
    gone=smooth((weakness-.85)/.082)
    lip=smooth((weakness-.72)/.13)*(1-gone)
    shear=smooth((.065+.017*scar-abs(u))/.051)
    line=np.maximum(joint,shear)
    top=-.008*stress-.003*plate-.023*line-.006*lip+.0012*grain
    bed=-.053-.009*wide+.0027*scar+.003*grain+.0018*fine
    h=(top*(1-gone)+bed*gone)*strength
    v=(1-.066*stress-.72*line-.19*lip+.057*plate+.025*grain)
    mineral=np.clip(1.15+.18*medium+.21*grain+.25*fine,.46,1.92)
    tint=v[:,None]*(1-gone[:,None])+mineral[:,None]*gone[:,None]*np.array([1.31,1.08,.88])
    return np.clip(h,-.078,.003),np.clip(tint,.13,2.3),mask
def across(a,s,d,z,protect,interp,width):
    for j,(c,ln,*_) in enumerate(bands):
        ix=np.flatnonzero((abs(s-c)<ln*.5)&(d>0)&(d<width))
        if not len(ix):continue
        h,t,m=breakup(j,s[ix],d[ix])
        cover=interp(protect,s[ix],d[ix])*smooth((a[ix,1]+.541)/.029)
        gate=m*cover*smooth((np.minimum(d[ix],width-d[ix])-.043)/.11)
        # Prefer the lower of competing losses. Avoid superimposing two beds.
        blend=gate*np.where(z[ix]==0,1.,smooth((z[ix]-h+.008)/.016))
        z[ix]+=blend*(h-z[ix])
        a[ix,8:11]*=1+blend[:,None]*(t-1)
def rechart(a,f,j,out):
    # Use existing surface charts only after all geometry changes. Quantify
    # distortion independently using the singular values of dP/dUV.
    x,u=a[:,:3],a[:,6:8]
    if j==2 and min(metric(x[f].astype(float),u[f].astype(float))[0][:,1])>.84:
        return a,f,np.arange(len(a))
    origin,uv,faces,ids,count=unwrap(x,u,f,j)
    b=a[origin];b[:,6:8]=uv
    samples=[]
    for selected in np.array_split(ids,max(1,len(ids)//60000)):
        p=x[f[selected]].astype(float)
        dp=p[:,1:]-p[:,:1]
        n=np.cross(dp[:,0],dp[:,1]); area=np.linalg.norm(n,axis=1)
        steep=(n[:,1]<.7*area)&(area>1e-10)
        if not steep.any():continue
        sets=[]
        for tex in (u[f[selected]],uv[faces[selected]]):
            tex=tex.astype(float)
            du=(tex[:,1:]-tex[:,:1])[steep]
            vals=np.linalg.svd(np.linalg.pinv(du)@dp[steep],compute_uv=False)
            sets.append(vals[:,0])
        samples.append(np.column_stack(sets))
    stats={'charts':int(count),'faces':len(ids)}
    if samples:
        v=np.vstack(samples); stats.update(steep=len(v),percentiles=np.percentile(v,[50,95,99,100],axis=0).tolist())
        assert np.percentile(v[:,1],99)<1.10
    print('UV',j,stats,flush=True)
    (out/f'uv{j}.json').write_text(json.dumps(stats,indent=2))
    return b,faces,origin
def deposits(a,f,s,d,z,j,out):
    """Sample the eroded surface by area. Bias loose fines into the lows and
    collect coarser chips around the fracture lip. Each is a unique mineral hull."""
    rng=np.random.default_rng(28617+j)
    pools=[]
    for ff in np.array_split(f,60):
        select=ff[z[ff].min(1)<-.004]
        if not len(select):continue
        tri=a[select,:3].astype(float)
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        area=np.linalg.norm(n,axis=1)
        norm=n/np.maximum(area[:,None],1e-13)
        loss=-z[select].mean(1)
        sd=s[select].mean(1);v=d[select].mean(1)
        # Microdebris remains in sheltered pockets and at loading transitions.
        patch=.28+.72*smooth(.55+.32*np.sin(sd*5.72+v*3.18)+.37*np.cos(v*16.43-sd*10.84)+.26*np.sin(sd*39.07+v*23.03))
        close=np.minimum.reduce([abs(sd-k) for k in [-60,-32,42,64,-13,10,109,82]])<2.3
        prob=area*.5*patch*(.12+.88*smooth(loss/.042))*np.where(close,2600,470)*smooth((norm[:,1]-.75)/.19)
        inds=np.repeat(np.arange(len(select)),np.floor(prob+rng.random(len(prob))).astype(int))
        if not len(inds):continue
        u,vv=rng.random((2,len(inds)))
        u=np.sqrt(u)
        pos=(tri[inds]*np.stack((1-u,u*(1-vv),u*vv),axis=1)[:,:,None]).sum(1)
        pools.append(np.c_[pos,norm[inds],loss[inds]])
    if not pools:return
    p=np.vstack(pools)
    # Diameters from coarse sand to small pieces of failed pavement. Avoid
    # overlapping circumscribed footprints using a spatial hash.
    size=np.clip(rng.lognormal(np.log(.0085),.91,len(p)),.0012,.065)
    keep=[];grid={}
    for i in np.argsort(-size):
        x,_,y=p[i,:3];r=size[i]*.5
        cx=int(np.floor(x/.066));cy=int(np.floor(y/.066))
        if any((x-u)**2+(y-v)**2<(r+w)**2 for a0 in range(cx-1,cx+2) for b0 in range(cy-1,cy+2) for u,v,w in grid.get((a0,b0),())):continue
        keep.append(i);grid.setdefault((cx,cy),[]).append((x,y,r))
    p=p[keep];size=size[keep];N=len(p)
    print('deposits',j,N,flush=True)
    # Mineral grain outlines arise from the extreme points of a heterogeneous
    # clast cloud. Local cleavage compresses one axis. Orient the largest
    # footprint on the sampled tangent and seat the base into the surface.
    clouds=rng.normal(size=(N,14,3))
    clouds/=np.linalg.norm(clouds,axis=2)[:,:,None]**rng.uniform(.34,.89,(N,1,1))
    clouds*=rng.uniform([.63,.29,.58],[1,.81,1],(N,1,3))
    clouds-=.5*(clouds.min(1)+clouds.max(1))[:,None,:]
    clouds*=size[:,None,None]*.49/np.linalg.norm(clouds,axis=2).max(1)[:,None,None]
    clouds[:,:,1]-=clouds[:,:,1].min(1)[:,None]*.78
    up=p[:,3:6]
    right=np.cross(up,[0,0,1]);right/=np.linalg.norm(right,axis=1)[:,None]
    forward=np.cross(right,up)
    import os
    if os.environ.get('DP_HULL')=='qhull':
        faces=[]
        for i,c in enumerate(clouds):
            hull=ConvexHull(c);ff=hull.simplices.copy()
            t=c[ff];side=(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])*hull.equations[:,:3]).sum(1)<0
            ff[side]=ff[side,::-1];faces.append(ff+14*i)
        F=np.vstack(faces).astype('i')
    else:
        from mineral_hull import facets
        F=facets(clouds)
    xyz=(p[:,:3][:,None,:]+clouds@np.stack((right,up,forward),axis=1)).reshape(-1,3).astype('f')
    shade=rng.choice([.24,.5,.9,1.45,2.05,2.7],size=N,p=[.13,.2,.18,.21,.17,.11])
    rgb=np.repeat(rng.uniform([.89,.79,.68],[1.18,1.05,1.02],(N,3))*shade[:,None],14,axis=0)
    from frontage import normal
    uv=np.repeat(rng.random((N,2)),14,axis=0)+clouds[:,:,[0,2]].reshape(-1,2)
    attrs=np.column_stack((xyz,normal(xyz,F),uv,rgb)).astype('f')
    used,inv=np.unique(F,return_inverse=True);attrs=attrs[used];F=inv.reshape(-1,3).astype('i');assert np.isfinite(attrs).all()
    np.savez(out/f'deposit{j}.npz',a=attrs,f=F,sizes=size)
    print('aggregate',N,len(F),flush=True)

