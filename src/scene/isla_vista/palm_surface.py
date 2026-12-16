"""Elastic cortex, detached leaf-base fibres and continuous tissue around roots.
Only local geometry is resolved. All inputs are inferred in SI units."""
import numpy as np
from scipy.ndimage import gaussian_filter,gaussian_filter1d,map_coordinates
from biomechanics import filaments,tissue
from growth import unit,lab

def membrane(force,k,axial,hoop,dz,ds):
    # Finite-volume force balance on a periodic cylindrical material chart.
    # k is a foundation stiffness in Pa/m. In-plane tensions are in N/m.
    x=(hoop+np.roll(hoop,-1,1))*.5/ds**2
    y=(axial+np.roll(axial,-1,0))*.5/dz**2
    y[-1]=0
    xl=np.roll(x,1,1);yb=np.roll(y,1,0)
    diag=k+x+xl+y+yb
    u=np.zeros_like(force)
    scale=max(1,np.max(abs(force)))
    for step in range(420):
        residual=force+x*np.roll(u,-1,1)+xl*np.roll(u,1,1)+y*np.roll(u,-1,0)+yb*np.roll(u,1,0)-diag*u
        if step%6==0:
            err=np.max(abs(residual))/scale
            if err<2.e-5:break
        u+=residual/diag
    if err>2.e-5:raise ValueError(('cortex equilibrium',err))
    return u,err,step

def bark(m,week,signal=1.,N=None):
    r=float(m['r']);H=m['history'][week-1,0]
    seed=int(m['seed']);rng=np.random.default_rng(seed+972)
    N=N or (384 if seed==70 else 208)
    h=np.linspace(-.052,H,round(H/.002))[:,None]
    a=np.arange(N)[None]*(np.pi*2/N);dz=h[1,0]-h[0,0]
    resource=np.interp(h,m['history'][:,0],m['history'][:,1])
    rad=r*(.57+.39*np.exp(-h/.51)+.17*resource)
    # Root initiation causes localized radial expansion close to the grade.
    start=np.r_[0,np.cumsum(m['count'])[:-1]]
    roots=m['root'][start[m['parent']<0]]
    az=np.arctan2(roots[:,1],roots[:,0])
    density=np.exp(62*(np.cos(a-az[:,None])-1))*(m['radius'][m['parent']<0,None]**2)
    area=density.sum(0)
    expansion=area/(np.sqrt(2*np.pi/62)*r)*np.exp(-np.maximum(h,0)/.12)
    # Material domains are tied to long-lived vascular strands. They determine
    # both surface strength and which attachments can pull fibres free.
    bands=gaussian_filter(rng.normal(size=(len(h),N)),(27,1.05),mode=('nearest','wrap'))
    bands=np.clip(bands/bands.std(),-2.75,2.75)
    fraction=np.clip(.16+.045*bands,.04,.36)
    stiffness=signal*tissue(resource,65,fraction)
    thickness=.00125*(1+.16*bands)
    k=stiffness*.00041/.018
    axial=stiffness*thickness*.00019
    hoop=stiffness*thickness*.000099
    pressure=np.zeros_like(bands);wound=np.zeros_like(bands);green=np.zeros_like(bands)
    anchors=[]
    for (birth,angle,z),lost in zip(m['events'],m['shed']):
        if birth>=week:break
        i=np.searchsorted(h[:,0],z)
        rows=slice(max(0,i-35),min(len(h),i+69))
        theta=a-angle
        # Attachment follows the distribution of hard fibres and local
        # attachment width. Elastic release transmits a pair of opposing loads.
        width=.0048+.0022*(1+np.cos(theta))+.001*bands[i]
        height=z+.009*np.cos(theta)+.003*bands[i]+.0022*np.sin(3*theta)
        d=h[rows]-height
        contact=np.clip(.56+.33*np.cos(theta)+.095*bands[i],.09,1.)
        if 0<=lost<week:
            age=week-lost
            tension=340*contact*np.exp(-age/86)
            pull=tension*(1+.19*bands[i])
            adhesion=117*(1+.32*bands[i])
            damage=np.clip((pull-adhesion)/90,0,1)
            # Interface tractions on the torn faces, distributed over the
            # surviving attachment width. Relaxation follows time since release.
            pressure[rows]+=pull/width*np.clip(1-abs(d/width-.62),0,1)
            pressure[rows]-=pull/width*(.94-.53*damage)*np.clip(1-abs(d/width+.58),0,1)
            wound[rows]+=np.clip(1-abs(d/width+.42),0,1)*(.2+.51*damage)
            mask=(rng.random(N)<.31*damage[0])&(height[0]>.044)
            for j in np.flatnonzero(mask):
                anchors.append((j,height[0,j]+width[0,j]*.39,damage[0,j],age))
        else:
            collar=np.clip(1-np.abs(d-.033)/.071,0,1)
            green[rows]+=collar
            pressure[rows]+=collar*contact*47000
    disp,err,steps=membrane(pressure,k,axial,hoop,dz,rad*2*np.pi/N)
    u=np.broadcast_to(a/(2*np.pi),bands.shape);v=np.broadcast_to(h/1.41,bands.shape)
    low=np.load(lab.parent/'palms/maps/cortex.npy')
    micro=map_coordinates(low,[(-v%1)*2048-.5,u*2048-.5],order=1,mode='grid-wrap')
    radius=rad+disp+micro+expansion
    radius*=np.clip(1-((h-H+.091).clip(0)/.092)**2,.02,1)
    assert radius.min()>0 and abs(disp).max()<.025
    points=np.stack([radius*np.cos(a),radius*np.sin(a),np.broadcast_to(h,radius.shape)],2)
    color=(1-np.clip(wound,0,.77))*(1+.034*bands)
    transition=np.minimum(1,green[...,None])
    color=color[...,None]*((1-transition)*[.86,.88,.89]+transition*[.38,.51,.18])
    def close(q):return np.concatenate((q,q[:,:1]),axis=1)
    uv=close(np.stack([u,v],2));uv[:,-1,0]=1
    report=dict(residual=float(err),iterations=steps,detached=len(anchors),rmsMM=float(np.std(disp)*1000),peakMM=float(abs(disp).max()*1000))
    return (close(points),uv,close(color)),anchors,report

def fibers(pts,anchors,seed,wind,gravity):
    # Vascular strands emerge at the actual torn edge of the solved surface.
    rng=np.random.default_rng(seed+143)
    j,h,damage,age=np.asarray(anchors).T
    j=j.astype(int);levels=pts[:,0,2]
    i=np.searchsorted(levels,h).clip(1,len(levels)-1)
    blend=(h-levels[i-1])/(levels[i]-levels[i-1])
    base=pts[i-1,j]*(1-blend[:,None])+pts[i,j]*blend[:,None]
    radial=unit(base*[1,1,0]);side=np.cross([0,0,1],radial)
    width=rng.uniform(.00022,.00093,len(j))
    thickness=rng.uniform(.00009,.00024,len(j))
    hydrated=np.exp(-age/24)
    length=(.004+.024*damage)*(.21+.79*hydrated)*rng.uniform(.46,1.43,len(j))
    longitudinal=tissue(hydrated,age,.52)
    resistance=longitudinal*width*thickness**3/12
    # Drying mismatch across the lamina creates a bending moment. The
    # transverse load also includes gravity and normal crosswind drag.
    # Sheath fibers leave in oblique ranks. A partly released bundle
    # retains the axial lay of the sheath close to its clamped end.
    skew=rng.normal(0,.53,len(j))+.55*np.sin(h*17+j*2*np.pi/(pts.shape[1]-1))
    peel=.28+.36*damage+.18*rng.random(len(j))
    heading=unit(radial*peel[:,None]+side*skew[:,None]+[0,0,.82])
    load=thickness[:,None]*width[:,None]*730*[0,0,-gravity]+width[:,None]*[.61*wind*abs(wind),0,0]
    curl=(.003+.015*(1-hydrated))*length/thickness*rng.uniform(.44,1.42,len(j))
    line=filaments(base,heading,length,resistance,load,curl)
    taper=np.linspace(1,.047,10)[None,:,None,None]**.68
    local=unit(np.cross(np.gradient(line,axis=1),side[:,None]))
    cross=side[:,None,None]*np.array([-.5,0,.5])[None,None,:,None]+local[:,:,None]*np.array([0,.17,-.08])[None,None,:,None]
    patch=line[:,:,None]+width[:,None,None,None]*taper*cross
    # Bond the first row to the adjacent triangles of the scar, including
    # the periodic seam. The folded profile starts on the next row.
    patch[:,0,1]=base
    for step,col in [(-1,0),(1,2)]:
        neighbor=(j+step)%(pts.shape[1]-1)
        edge=pts[i-1,neighbor]-pts[i-1,j]
        t=np.minimum(1.,width*.5/np.linalg.norm(edge,axis=1))
        # Quad split (lower left to upper right) matches the GLTF exporter.
        upper=np.minimum(t,blend) if step==1 else np.maximum(0.,blend+t-1)
        patch[:,0,col]=base+(t-upper)[:,None]*edge+upper[:,None]*(pts[i,neighbor]-pts[i,j])
    uv=np.zeros((*patch.shape[:-1],2));uv[...,0]=j[:,None,None]*.117+np.arange(3)*.003
    uv[...,1]=np.linspace(0,.021,10)[None,:,None]
    colors=(.46+.51*hydrated[:,None,None,None])*[.83,.54,.27]
    return patch,uv,colors

def lateral_density(paths,radii,pitch,center,shape):
    # Distance to the continuous growth trajectory, with no voxel snapping
    # of the tip. Compact narrow bands around individual integration steps.
    from numba import njit
    @njit(cache=True)
    def trace(points,counts,width,budget,origin,out):
        begin=0
        for j in range(len(counts)):
            radius=width[j]
            stop=begin+counts[j]
            for k in range(begin+1,stop):
                a=points[k-1]/budget+origin
                b=points[k]/budget+origin
                if np.any(b<5) or np.any(b>=np.array(out.shape)-5):break
                v=b-a
                vv=np.dot(v,v)
                if vv<1e-12:continue
                n=int(np.ceil(np.sqrt(vv)/3))
                for t in range(n):
                    lo=np.floor(np.minimum(a+v*t/n,a+v*(t+1)/n)-radius/budget-1).astype(np.int64)
                    hi=np.ceil(np.maximum(a+v*t/n,a+v*(t+1)/n)+radius/budget+1).astype(np.int64)
                    for x in range(max(0,lo[0]),min(out.shape[0],hi[0]+1)):
                     for y in range(max(0,lo[1]),min(out.shape[1],hi[1]+1)):
                      for z in range(max(0,lo[2]),min(out.shape[2],hi[2]+1)):
                        u=min(1.,max(0.,((x-a[0])*v[0]+(y-a[1])*v[1]+(z-a[2])*v[2])/vv))
                        d2=(x-a[0]-u*v[0])**2+(y-a[1]-u*v[1])**2+(z-a[2]-u*v[2])**2
                        out[x,y,z]=max(out[x,y,z],radius-budget*np.sqrt(d2))
            begin=stop
    field=np.full(shape,-pitch,'f')
    trace(np.vstack(paths),np.array(list(map(len,paths))),radii,pitch,center,field)
    return field
