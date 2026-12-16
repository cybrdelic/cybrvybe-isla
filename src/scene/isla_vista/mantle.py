"""Retained palm leaf bases, reconstructed on the deformed material chart.
Run after stem_load. No added placements. The retention history is inferred.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d, gaussian_filter
from growth import lab,unit
from biomechanics import filaments,tissue
from tissue import grid_mesh
import json,sys

def cantilever(x,L,B,q,k):
    # Clamped delamination front. A uniform opening load and drying strain.
    # B = EI per unit width. Closed form small-slope displacement predictor.
    return k*x*x/2+q*x*x*(6*L*L-4*L*x+x*x)/(24*B)

def build(tag,rigidity=1.,save=True):
    import fringe
    traces=[]
    m=dict(np.load(lab/(tag+'.npz')))
    model=np.load(lab/(tag+'-mesh.npz'))
    seed=int(m['seed'])
    n=384 if seed==70 else 208
    skin=model['stemP'].astype(float).reshape(-1,n+1,3)[:,:n]
    week={'young':89,'mid':131}.get(tag,len(m['history']))
    height=skin[:,:,2].mean(1)
    rad=np.linalg.norm(skin[:,:,:2],axis=2)
    coat=rad.copy()
    factor=(float(m['r'])/.247)**.69
    week={'young':89,'mid':131}.get(tag,len(m['history']))
    faces=[];points=[];colors=[];tex=[];offset=0;peak=[];tips=[];ages=[];lengths=[];normals=[]
    # Each remnant attaches at an actual node. Younger bases sit beneath
    # earlier ones. The contact envelope follows those already integrated.
    for idx in reversed(range(len(m['shed']))):
        birth,az,z=m['events'][idx]
        lost=m['shed'][idx]
        if lost<0 or lost>=week or z<.066:continue
        age=week-lost
        rng=np.random.default_rng(17000*seed+idx)
        dry=1-np.exp(-age/7)
        survival=np.exp(-age/144)
        a=round(az*n/(2*np.pi))
        span=round(rng.uniform(.95,1.38)*n/(2*np.pi))
        cols=np.arange(a-span,a+span+1)%n
        u=np.linspace(-1,1,len(cols))[None,:]
        theta=cols*(2*np.pi/n)
        radial=np.stack([np.cos(theta),np.sin(theta),np.zeros_like(theta)],1)
        def field(s):
            v=gaussian_filter1d(rng.standard_normal(u.shape),s,axis=1)
            return v/max(.01,v.std())
        bundles=field(.74)
        density=field(3.1)
        # Insertion flares down into a keel. The central rib is stronger
        # than either wing. Damage progresses longitudinally along weak bands.
        seat=z+factor*(.087*abs(u)**1.24+.004*density-.022)
        rib=np.maximum(0,1-abs(u))**.72
        depth=factor*(.002+.028*rib**1.12)*(.61+.48*survival)
        depth*=np.clip(1+.067*density+.084*bundles,.57,1.43)
        stress=.36+(.44+.17*dry)*rib
        resistance=np.clip(.73+.092*density+.052*bundles,.32,1.25)
        # Tear propagates toward the attachment until remaining bending
        # moment drops below local failure moment. Split at weak interfaces.
        cut=.035*factor+factor*rib*rng.uniform(.235,.328)*(.5+.55*survival)
        cut*=np.minimum(1.,np.sqrt(resistance/stress))
        fracture=np.ones_like(cut)
        for _ in range(rng.integers(3,8)):
            j=rng.integers(3,len(cols)-3)
            width=rng.uniform(.6,2.8)
            fracture-=rng.uniform(.12,.49)*np.maximum(0.,1-abs(np.arange(len(cols))-j)/width)
        cut*=np.maximum(.32,fracture)
        cut+=factor*.0047*bundles
        cut=np.clip(cut,.016*factor,None)
        released=np.clip(.42+.42*dry+.05*density,.32,.92)
        free=released*cut
        E=rigidity*tissue(1-dry,age,.11+.025*np.clip(density,-2,2))
        B=E*depth**3/12
        # Residual mismatch pressure and drying curvature are assumptions.
        q=(7300+3500*dry)*rib**1.65
        k=(.027+.038*dry)/depth
        t=np.linspace(0,1,29)[:,None]
        s=t*cut
        x=np.maximum(0,s-(cut-free))
        delta=cantilever(x,free,B,q,k)
        # Integrate normalized tangents. Avoid stretching the detached lip.
        dr=np.diff(delta,axis=0);ds=np.diff(s,axis=0)
        step=ds/np.hypot(dr,ds)
        def integrate(x):return np.vstack([np.zeros((1,len(cols))),np.cumsum(x,axis=0)])
        opening=integrate(dr*step)
        h=seat+integrate(ds*step)
        raw=np.stack([np.interp(h[:,i],height,coat[:,j]) for i,j in enumerate(cols)],1)
        # An opening part bridges short furrows. Contact is unilateral.
        origin=raw[:1]
        smooth=gaussian_filter(raw,(3.,1.7))
        blend=np.minimum(t*4,1)
        inner=np.maximum(raw,origin*(1-blend)+smooth*blend+opening)+.00022*blend
        # Thick load-bearing keel, thinning wings, scored longitudinal grain.
        wall=depth*(.025+.975*np.minimum(1,t*6)**.75)*(1-.46*t**2)
        outside=inner+wall
        for i,j in enumerate(cols):
            mask=(height>=h[0,i])&(height<=h[-1,i])
            coat[mask,j]=np.maximum(coat[mask,j],np.interp(height[mask],h[:,i],outside[:,i]))
        def xyz(r):
            out=r[:,:,None]*radial[None];out[:,:,2]=h
            return out
        P=xyz(outside);Q=xyz(inner)
        if save:traces.append(fringe.tracks(P,age,seed*47281+idx,factor))
        peak.append(float(np.max(opening+wall)))
        # Closed torn rim and reverse face. Bottom bonds to the load surface.
        pair=np.stack([P,Q])
        indices=np.arange(2*h.size).reshape(pair.shape[:-1])+offset
        exterior=grid_mesh(P)+offset
        front=indices[0]
        edge=np.r_[front[0,:-1],front[:-1,-1],front[-1,:0:-1],front[:0:-1,0]]
        nxt=np.roll(edge,-1)
        rim=np.stack([nxt,edge,edge+h.size,nxt+h.size],1)
        faces.extend([exterior,exterior[:,::-1]+h.size,rim])
        points.append(pair.reshape(-1,3));offset+=2*h.size
        # Oxidation bleaches the exposed tissue. The undersides stay darker.
        weather=np.clip(1-survival+.045*bundles,.0,1.)
        tint=(1-weather[...,None])*[.43,.228,.111]+weather[...,None]*[.85,.78,.68]
        pigment=tint*(.54+.46*np.sqrt(t))[...,None]*np.clip(1+.093*bundles+.08*density,.46,1.25)[...,None]
        pigment[-1]=np.array([.94,.69,.38])*(1+.072*bundles.T)
        colors.append(np.stack([pigment,pigment*[.49,.45,.43]]).reshape(-1,3))
        uv=np.stack([np.broadcast_to(u*.45+idx*.33,h.shape),s/(.39*factor)],2)
        tex.append(np.tile(uv.reshape(-1,2),(2,1)))
        # Fiber bridges remain at the broken edge. Their longitudinal
        # direction is continuous with the terminal tangent of the scar.
        select=np.flatnonzero((rng.random(len(cols))<.24)&(rib[0]>.075))
        tips.extend(P[-1,select]);normals.extend(unit(P[-1,select]-P[-2,select]))
        ages.extend([age]*len(select));lengths.extend(rng.uniform(.004,.026,len(select))*factor)
    if not points:return {}
    out=dict(bootP=np.vstack(points),bootU=np.vstack(tex),bootF=np.vstack(faces),bootC=np.vstack(colors))
    start=np.asarray(tips);L=np.asarray(lengths)
    rng=np.random.default_rng(seed*87)
    water=np.exp(-np.asarray(ages)/21)
    w=rng.uniform(.00024,.00127,len(L));d=rng.uniform(.000105,.00032,len(L))
    EI=tissue(water,np.asarray(ages),.56)*w*d**3/12
    side=unit(np.cross([0,0,1],start))
    axial=unit(np.asarray(normals)+side*rng.normal(0,.21,len(L))[:,None])
    load=w[:,None]*d[:,None]*700*[0,0,0 if tag=='weightless' else -9.81]
    if tag=='wind':load[:,0]+=.61*25*w
    shaft=filaments(start,axial,L,EI,load,(.004+.012*(1-water))*L/d)
    edge=unit(np.cross(np.gradient(shaft,axis=1),side[:,None]))
    texcoord=np.linspace(0,1,10)[None,:,None,None]
    ends=shaft[:,:,None]+(1-.985*texcoord)*w[:,None,None,None]*(side[:,None,None]*np.array([-.5,0,.5])[None,None,:,None]+edge[:,:,None]*np.array([0,.16,0])[None,None,:,None]*texcoord)
    uv=np.zeros((*ends.shape[:-1],2));uv[...,1]=texcoord[...,0];uv[...,0]=[0,.006,.012]
    out.update(towP=ends.reshape(-1,3),towU=uv.reshape(-1,2),towF=grid_mesh(ends),towC=np.broadcast_to([.9,.61,.31],ends.shape).reshape(-1,3))
    for name,v in out.items():
        assert np.isfinite(v).all()
        out[name]=v.astype('i' if name.endswith('F') else 'f')
    for c in ('boot','tow'):
        assert out[c+'F'].max()<len(out[c+'P'])
    stats=dict(bases=len(peak),frayed=len(L),medianMM=float(np.median(peak)*1000),maxMM=float(max(peak)*1000))
    if save:
        fringe.finish(traces,tag)
        archived=lab/'retained'/(tag+'-mantle.npz')
        if archived.exists():
            for k,v in np.load(archived).items():np.testing.assert_array_equal(out[k],v)
        np.savez(lab/(tag+'-mantle.npz'),**out)
        (lab/(tag+'-mantle.json')).write_text(json.dumps(stats,indent=2))
    return stats
if __name__=='__main__':
    for tag in sys.argv[1:]:print(tag,build(tag),flush=True)
