"""Open real edges in a welded, common material coordinate mesh, then
build exposed fracture walls, the granular layer and supported loose clasts."""
from grow import *
from rest import sample
from scipy.spatial import ConvexHull,cKDTree
from scipy.sparse.csgraph import connected_components
from numba import njit
steps=(0,2,4,9,14,28)
def noise(x,d,p,seed):
    rng=np.random.default_rng(seed)
    a=rng.standard_normal((int(3/p)+4,int(4.3/p)+4),dtype='f')
    return map_coordinates(a,[d/p+1,(x+2.1)/p+1],order=1,mode='nearest')
def edges(f,n):
    path=out/'pairs.npy'
    if not path.exists():
        a=f.ravel();b=np.roll(f,-1,axis=1).ravel()
        code=np.minimum(a,b).astype('i8')*n+np.maximum(a,b)
        order=np.argsort(code)
        i=np.flatnonzero(np.diff(code[order])==0)
        np.save(path,np.c_[order[i],order[i+1]].astype('i'))
    return np.load(path,mmap_mode='r')
def store(tag,k,p,f,u,rgb,wear=None):
    assert len(f) and f.max()<len(p) and np.isfinite(p).all() and np.isfinite(u).all() and np.isfinite(rgb).all()
    attrs=dict(p=p.astype('f'),f=f.astype('i'),uv=u.astype('f'),rgb=rgb.astype('f'))
    if wear is not None:attrs.update(wear=wear.astype('f'))
    np.savez(out/f'{tag}-{k}.npz',**attrs)
def debris(tag,mask,bed,mesh,free_volume,wear):
    # Draw angular rock fractures from irregular cleavage envelopes.
    # Settle the lower hull against the actual piecewise planar surface.
    rng=np.random.default_rng(317)
    p,f,z=mesh
    h,w=mask.shape
    margin=cv2.distanceTransform(mask.astype('u1'),cv2.DIST_L2,5)*pitch
    risk=cv2.distanceTransform((1-mask).astype('u1'),cv2.DIST_L2,5)*pitch
    sites=np.argwhere((margin>.008)&(margin<.22))
    fringe=np.argwhere((risk>.013)&(risk<.14)&(wear>.19))
    if not len(sites):return 0.,0
    sites=sites[rng.choice(len(sites),min(len(sites),round(mask.sum()*.012)),replace=False)]
    if len(fringe):
        sites=np.vstack((sites,fringe[rng.choice(len(fringe),min(len(fringe),len(sites)//7),replace=False)]))
    positions=[];faces=[];colors=[];tex=[];count=0
    radius=[];centers=[];volume=0
    # A conservative broad phase prevents overlap even for the tilted chips.
    buckets={}
    for j,i in sites:
        cavity=mask[j,i]
        reach=margin[j,i] if cavity else risk[j,i]
        r=min(reach*.55,(.0028+(.025 if cavity else .0085)*rng.random()**3))
        if r<.0028:continue
        a=i*pitch+left;b=-j*pitch
        ia=int((a+3)*16);ib=int((b+4)*16)
        candidates=[k for I in range(ia-1,ia+2) for J in range(ib-1,ib+2) for k in buckets.get((I,J),())]
        if any((a-centers[k][0])**2+(b-centers[k][1])**2<(r+radius[k]+.00045)**2 for k in candidates):continue
        centers.append((a,b));radius.append(r)
        buckets.setdefault((ia,ib),[]).append(len(centers)-1)
        if len(centers)>4300:break
    if not centers:return 0.,0
    tri=p[f,:2]
    tree=cKDTree(tri.mean(axis=1))
    near=tree.query_ball_point(centers,np.asarray(radius)+.014)
    for (a,b),r,close in zip(centers,radius,near):
        # Scattered minerals have graded aspect ratios, cleavage fractures
        # and stable resting facets. No primitive templates or instancing.
        points=rng.normal(size=(rng.integers(14,30),3))
        points/=np.linalg.norm(points,axis=1)[:,None]
        points*=rng.uniform(.56,1,(len(points),1))*[1,rng.uniform(.48,.95),rng.uniform(.25,.74)]
        hull=ConvexHull(points)
        low=hull.equations[np.argmin(hull.equations[:,2]),:3]
        tx=np.cross(low,[rng.normal(),rng.normal(),0.]);tx/=np.linalg.norm(tx)
        pts=points@np.stack([tx,np.cross(-low,tx),-low],axis=1)*r
        local=f[close];support=np.where(mask[round(-b/pitch),round((a-left)/pitch)],bed[local],z[local])
        surface=np.dstack((tri[close]-[a,b],support))
        hh=hull.simplices.copy()
        A,B,C=pts[hh].transpose(1,0,2)
        flip=(np.cross(B-A,C-A)*(A-pts.mean(0))).sum(1)<0
        hh[flip]=hh[flip,::-1]
        shift=settle(pts[hh],surface)
        if shift<-.5:continue
        pts+=np.array([a,b,shift+.00002])
        amount=hull.volume*r**3
        if volume+amount>free_volume:break
        volume+=amount
        value=rng.uniform(.24,.97)
        col=np.array([1,.90,.76])*value if rng.random()<.58 else np.array([.19,.18,.166])*value
        positions.append(pts);faces.append(hh+count);count+=len(pts)
        colors.append(np.tile(col,(len(pts),1)))
        tex.append((pts[:,[0,1]]+pts[:,2:3]*[.55,.37])/.18)
    if positions:store(tag,'clasts',np.vstack(positions),np.vstack(faces),np.vstack(tex),np.vstack(colors))
    return volume,len(positions)
@njit(cache=True)
def settle(hull,floor):
    # Exact vertical separation of linear triangles. The intersection
    # polygon reaches its maximum at a vertex or projected edge crossing.
    best=-1e9
    for a in hull:
        if (a[1,0]-a[0,0])*(a[2,1]-a[0,1])>(a[1,1]-a[0,1])*(a[2,0]-a[0,0]):continue
        for b in floor:
            for h in range(2):
                one=a if h==0 else b;two=b if h==0 else a
                dx=two[1]-two[0];dy=two[2]-two[0]
                det=dx[0]*dy[1]-dx[1]*dy[0]
                if abs(det)<1e-18:continue
                for j in range(3):
                    p=one[j]-two[0]
                    u=(p[0]*dy[1]-p[1]*dy[0])/det
                    v=(p[1]*dx[0]-p[0]*dx[1])/det
                    if u>=0 and v>=0 and u+v<=1:
                        best=max(best,(dx[2]*u+dy[2]*v-p[2])*(1-2*h))
            for j in range(3):
                for k in range(3):
                    x=a[(j+1)%3]-a[j];y=b[(k+1)%3]-b[k];p=b[k]-a[j]
                    det=x[0]*y[1]-x[1]*y[0]
                    if abs(det)<1e-18:continue
                    u=(p[0]*y[1]-p[1]*y[0])/det
                    v=(p[0]*x[1]-p[1]*x[0])/det
                    if 0<=u<=1 and 0<=v<=1:best=max(best,p[2]+y[2]*v-x[2]*u)
    return best
def make(idx,compact=False):
    tag=('tight' if compact else '')+str(idx)
    z=np.load(out/f'cycle-{steps[idx]}.npz')
    raw=np.load(out/'rest.npz')
    p,f,u,stone,beduv,bed,area=[raw[k] for k in ('p','f','u','stone','beduv','bed','area')]
    x=p[:,0];d=-p[:,1]
    def coarse(k):return interp(z[k],x,d,float(z['x0']),float(z['y0']),float(z['dx'])).astype('f')
    def fine(a):return interp(a.astype('f'),x,d,left,0,pitch)
    rut=coarse('rut');fat=coarse('fatigue');th=coarse('thick')
    fade=sat((d-.001)/.043);grain=noise(x,d,.0063,408)
    density=coarse('density')
    age=1-np.exp(-steps[idx]*.097)
    polish=1-np.exp(-coarse('wear')*2.4)
    oxide=sat(age*(1.11-.19*density)+polish*.45)
    coating=sat(.065+oxide*.9+.14*polish)
    g=z['gone'];ap=z['aperture'];rv=z['ravel'];ravel=fine(rv)
    # Filter narrow tips below the stone spacing into recesses. Open the
    # remaining fracture down to the granular course, with a real boundary.
    if ap.max():
        dist,labels=cv2.distanceTransformWithLabels((ap==0).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        width=np.r_[np.float32(0),ap[ap>0]][labels]
        near=fine(dist)*pitch
        slot=fine(width)
    else:near=1.;slot=0.
    removed=fine(g)
    reach=fine(cv2.distanceTransform(1-g,cv2.DIST_L2,5))*pitch
    lip=sat(1-reach/.022)
    fracture=(.54*slot-near)+ravel*(grain*.00091-stone*.0015)
    if compact:
        # Deteriorated zone includes both shoulders. Interlocked material
        # leaves only a small core open between them.
        slot=.0038*np.log1p(slot/.005)
        fracture=.50*slot-near+ravel*(grain*.00065-stone*.0009)
    slotcut=(fracture[f].mean(1)>0) if idx else np.zeros(len(f),bool)
    lost=removed[f].mean(1)>.48
    void=lost|slotcut
    # Weld loose sample islands to the granular bed if they are narrower
    # than a stone and entirely isolated by real openings.
    pairs=edges(f,len(p))
    a=pairs[:,0]//3;b=pairs[:,1]//3
    nb=(~void[a])&(~void[b])
    matrix=sp.coo_matrix((np.ones(int(nb.sum()),'u1'),(a[nb],b[nb])),shape=(len(f),len(f)))
    _,component=connected_components(matrix,directed=False)
    sizes=np.bincount(component,weights=area)
    void|=(sizes[component]<.000073)
    ids=np.unique(component[~void]);separate=ids[sizes[ids]<.12]
    # Stabilized residual blocks settle and tilt about their remaining
    # support. A rotation of the bearing plane gives a rigid, linear ramp.
    adjust=np.zeros(len(p),'f')
    for n in separate:
        vertices=np.unique(f[component==n])
        q=p[vertices]
        angle=np.array([.029,-.057])
        adjust[vertices]=np.clip((q-q.mean(0))@angle-.004*fat[vertices].mean()/8,-.013,.002)
    mineral=stone*(.00085+.00076*coating)
    rawgrade=coarse('grade')
    grade=(rawgrade-rut)*fade
    notch=np.maximum(.0,1-near/(.004+slot))**1.3*np.minimum(slot,.007)
    chip=(.00041*grain+.00035*noise(x,d,.035,423))
    top=grade+fade*(mineral+chip*(.56+.86*oxide)+adjust-notch-.003*ravel*sat(.7+grain)-lip*(.002+.004*sat(.57+grain)))
    base=grade-th-fine(z['erosion'])+np.clip(.0027*bed+.0021*grain+.0013*noise(x,d,.024,103),-.008,.008)
    assert (top-base).min()>.015
    tint=.76+.17*coating+.09*noise(x,d,.172,217)+.038*noise(x,d,.047,23)-.085*polish
    color=np.clip(tint[:,None]*[1,.983,.954],.28,1.4)
    if compact:
        line=sat(1-near/(.003+slot))*sat(slot/.002)
        top-=line*(.0012+.0013*sat(.45+grain))
        color*=1-line[:,None]*.56
    store(tag,'mix',np.c_[p,top],f[~void],u,color,coating)
    # Each open perimeter has its own vertical texture span. A short
    # inward return under the lip exposes a rough, partially undercut face.
    diff=void[a]!=void[b]
    if diff.any():
        pick=np.where(void[a[diff]],pairs[diff,1],pairs[diff,0])
        e=np.c_[f[pick//3,pick%3],f[pick//3,(pick+1)%3]]
        boundary,emap=np.unique(e,return_inverse=True);emap=emap.reshape(-1,2)
        # Follow the left-hand normal of the retained, CCW surface.
        axis=p[e[:,1]]-p[e[:,0]]
        length=np.linalg.norm(axis,axis=1)
        inward=np.zeros((len(boundary),2))
        for k in emap.T:np.add.at(inward,k,np.c_[-axis[:,1],axis[:,0]])
        inward/=np.maximum(1e-8,np.linalg.norm(inward,axis=1,keepdims=True))
        limit=np.full(len(boundary),.0042)
        for k in emap.T:np.minimum.at(limit,k,length*.28)
        high=top[boundary];low=base[boundary]
        ps=[];fs=[];cs=[];uvs=[]
        u0=np.mod(p[e[:,0]]@[.87,.46],1.)
        for k,v in enumerate([0,.043,.13,.22,.32,.44,.58,.73,.88,1]):
            rng=np.random.default_rng(k+12345)
            t=v+rng.uniform(-.023,.023,len(high)) if 0<v<1 else v
            depth=(high-low)*t
            offset=limit*(np.sin(v*np.pi)**.8)*rng.uniform(-.23,1,len(limit))
            ps.append(np.c_[p[boundary]+inward*offset[:,None],high-depth])
            col=np.clip(.49+.13*grain[boundary]+rng.normal(0,.125,len(high)),.18,.93)
            cs.append(col[:,None]*[.98,.916,.828])
            if k:
                j=(k-1)*len(high);m=j+len(high);a0,b0=emap.T
                fs.extend([np.c_[a0+j,a0+m,b0+j],np.c_[b0+j,a0+m,b0+m]])
                A=np.c_[u0,old[a0]];B=np.c_[u0+length,old[b0]]
                C=np.c_[u0,depth[a0]];D=np.c_[u0+length,depth[b0]]
                uvs.extend([np.stack([A,C,B],1),np.stack([B,C,D],1)])
            old=depth
        store(tag,'walls',np.vstack(ps),np.vstack(fs),np.vstack(uvs),np.vstack(cs))
        color=np.clip(.62+bed*.085+.10*noise(x,d,.046,933),.24,.98)
        store(tag,'bed',np.c_[p,base],f[void],beduv,color[:,None]*[.56,.455,.342])
    # Removed volume is separated from downward displacement. Export is
    # the unresolved material outside the retained chip inventory.
    removed_m3=float(np.sum(area[void]*th[f[void]].mean(1)))
    floor_m3=float(np.sum(area[void]*fine(z['erosion'])[f[void]].mean(1)))
    if compact:
        initial=json.loads((out/f'surface-{idx}.json').read_text())
        kept,count=initial['retained_m3'],initial['clasts']
    else:
        kept,count=debris(tag,g,base,(p,f,top),removed_m3+floor_m3,rv) if g.any() else (0.,0)
    use=((abs(x)<1.33)&(d>.06)&(d<2.13))[f].all(1)
    info=dict(stage=idx,step=steps[idx],fragments=len(separate),clasts=count,topFaces=int(sum(~void)),exposedFaces=int(sum(void)),opened=float(area[void&use].sum()/area[use].sum()),released=float(area[lost&use].sum()/area[use].sum()),removed_m3=removed_m3,scour_m3=floor_m3,retained_m3=float(kept),unresolved_m3=removed_m3+floor_m3-float(kept),peakRut_mm=float(rut.max()*1000))
    assert info['unresolved_m3']>=0 and info['topFaces']+info['exposedFaces']==len(f)
    (out/f'surface-{tag}.json').write_text(json.dumps(info,indent=2))
    print(info,flush=True)
if __name__=='__main__':
    for key in sys.argv[1:]:make(int(key))
