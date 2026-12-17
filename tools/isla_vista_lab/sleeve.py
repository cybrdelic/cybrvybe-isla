"""Reconstruct decaying basal sheath tissue in the interstices of retained nodes.
Preserve the source stem and leaf-base arrays. Sample coverage in the original
unwrapped material chart, not from the color of a beauty render.
"""
from growth import lab,unit
from tissue import grid_mesh
from fringe import trace
from scipy.ndimage import gaussian_filter,map_coordinates
import numpy as np,json,sys
def weave(tag):
    m=np.load(lab/(tag+'.npz'))
    data=np.load(lab/(tag+'-mesh.npz'))
    if not (lab/(tag+'-fringe.npz')).exists():return
    b=np.load(lab/(tag+'-mantle.npz'))['bootP']
    seed=int(m['seed']);n=384 if seed==70 else 208
    skin=data['stemP'].reshape(-1,n+1,3).astype(float)
    week={'mid':131}.get(tag,len(m['history']))
    z=skin[:,:-1,2].mean(1)
    events=[(i,item) for i,item in enumerate(m['events']) if item[2]>=.066 and 0<=m['shed'][i]<week]
    if not events:return
    rows=np.searchsorted(z,events[-1][1][2]+.35)
    h=z[:rows,None];theta=np.arange(n)[None,:]*(2*np.pi/n)
    skin=skin[:rows]
    factor=(float(m['r'])/.247)**.65
    mass=np.zeros((rows,n));contact=mass.copy();occupied=mass.astype(bool)
    cursor=0;seeds=[]
    for idx,(_,angle,level) in reversed(events):
        rng=np.random.default_rng(17000*seed+idx)
        span=round(rng.uniform(.95,1.38)*n/(2*np.pi))
        count=29*(2*span+1)
        P=b[cursor:cursor+count].reshape(29,-1,3);cursor+=count*2
        cols=(round(angle*n/(2*np.pi))+np.arange(-span,span+1))%n
        occupied[:,cols]|=(h>=P[0,:,2])&(h<=P[-1,:,2])
        # Leaf margins extend beyond the woody keel, encircling the stem.
        # Axial extent and thickness decrease after release. A persistent
        # network of stronger vascular strands outlasts softer parenchyma.
        age=week-m['shed'][idx]
        phi=np.abs(np.angle(np.exp(1j*(theta-angle))))
        start=level+(.085*factor)*(1-np.cos(phi))
        run=(h-start)/(.168*factor+.042)
        cohesion=np.exp(-age/92)*(.72+.28*np.cos(phi*.64))
        mass+=cohesion*np.clip(1-abs(run-.16)/.92,0,1)
        contact+=np.exp(-((run+.12)/.18)**2)*np.maximum(0,np.cos(.86*phi))
        for direction in [-1,1]:
            # Adjacent strands start just below the side of their own leaf.
            amount=round(128*factor)
            j=rng.integers(0,max(2,span//2),amount)
            if direction>0:j=2*span-j
            startH=P[0,j,2]
            t=np.linspace(0,1,26)[None]
            a=cols[j,None]+direction*n/(2*np.pi)*t*rng.uniform(.71,1.77,(amount,1))
            d=startH[:,None]+factor*(t*rng.uniform(-.119,.131,(amount,1))+.018*np.sin(t*np.pi))
            seeds.append((d,a,rng.uniform(.00031,.00134,amount)*factor,direction))
    assert cursor==len(b)
    rng=np.random.default_rng(3761+seed)
    def field(s):
        f=gaussian_filter(rng.normal(size=mass.shape),s,mode=('nearest','wrap'))
        return f/f.std()
    decay=field((9,3));fracture=field((5,.72))
    # Compact at the contact line. Vary cohesion across the woven sheet.
    cohesion=mass*(1+.19*decay+.124*fracture)
    bond=np.clip((cohesion-.093)*5.4,0,1)
    exposed=(~occupied)&(h>.044)
    # Keep a narrow intact selvedge where sheaths continue underneath a base.
    bound=gaussian_filter(occupied.astype(float),(.87,1),mode=('nearest','wrap'))
    thick=(.0003+.010*factor*bond**.68*(1+.13*fracture)+.005*factor*contact)
    thick*=np.clip(1-1.27*bound,.014,1.)
    radial=unit(skin*[1,1,0])
    sleeve=skin+np.c_[thick,thick[:,0]][:,:,None]*radial
    # A mesh for connected tissue only, plus loose bands in opened gaps.
    alive=(cohesion>.135)&(h>.022)&(bound<.76)
    faces=grid_mesh(sleeve)
    faces=faces[np.c_[alive,alive[:,0]].ravel()[faces].sum(1)>=3]
    uv=np.stack(np.broadcast_arrays(np.arange(n+1)[None]/n,z[:rows,None]/.33),axis=2)
    tint=np.clip(.52+.124*fracture+.089*decay-.12*contact,.15,.94)
    color=np.c_[tint,tint[:,0]][:,:,None]*[.56,.331,.165]
    # Consolidate connected sheet and free bundles into a single material.
    P=[sleeve.reshape(-1,3)];F=[faces];U=[uv.reshape(-1,2)];C=[color.reshape(-1,3)]
    count=len(P[0])
    for d,a,width,sign in seeds:
        row=np.interp(d,z[:rows],np.arange(rows))
        col=a%n
        path=trace(sleeve,row,col)
        radial=unit(path*[1,1,0])
        t=np.linspace(0,1,row.shape[1])[None]
        attached=map_coordinates(bound,[row,col],order=1,mode='grid-wrap')
        bow=(.001+.004*rng.random((len(width),1)))*np.sin(t*np.pi)*(1-np.clip(attached*2,0,1))
        path+=radial*bow[:,:,None]
        along=unit(np.gradient(path,axis=1))
        across=unit(np.cross(radial,along))
        ribbon=path[:,:,None]+(across[:,:,None]*np.array([-.5,0,.5])[None,None,:,None]+radial[:,:,None]*np.array([0,.54,0])[None,None,:,None])*width[:,None,None,None]
        tint=rng.uniform(.26,.91,(len(width),1,1,1))*[.76,.51,.289]
        uv=np.zeros((*ribbon.shape[:-1],2))
        uv[...,0]=np.array([0,.003,.006]);uv[...,1]=t[...,None]
        F.append(grid_mesh(ribbon)+count);P.append(ribbon.reshape(-1,3));count+=len(P[-1])
        C.append(np.broadcast_to(tint,ribbon.shape).reshape(-1,3));U.append(uv.reshape(-1,2))
    out={k:np.vstack(v).astype('i' if k=='sleeveF' else 'f') for k,v in [('sleeveP',P),('sleeveC',C),('sleeveU',U),('sleeveF',F)]}
    assert out['sleeveF'].max()<count and np.isfinite(out['sleeveP']).all()
    mid=(h>=events[0][1][2])&(h<=events[-1][1][2])
    stats=dict(chartBefore=float(exposed[mid[:,0]].mean()),chartAfter=float((exposed&~alive)[mid[:,0]].mean()),wovenStrands=sum(len(v[0])for v in seeds))
    print(tag,stats,flush=True)
    np.savez(lab/(tag+'-sleeve.npz'),**out)
    (lab/(tag+'-sleeve.json')).write_text(json.dumps(stats,indent=1))
if __name__=='__main__':
    for tag in sys.argv[1:]:weave(tag)
