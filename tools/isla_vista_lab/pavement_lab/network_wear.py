"""World-space fracture and spall bake on the existing survey. Metres, Y up."""
from avenue_plan import work,draw
from numba import njit
from pathlib import Path
import numpy as np, cv2,json,time,sys,os,copy
from profile6570 import get
from front_install import stage,live,digest,ROOT,manifest
from fracture_uv import metric,project
from scipy.spatial import cKDTree

src=work/'detail/district/assets/isla_vista'
out=work/'network'
dest=out/'district/assets/isla_vista'
previous='6c2fa74aa82cf8370ebcbaf28578eb1fd03e108a5b38fa49d7edea874f72843a'
detail='14e2d6ea69dca4bf93ef2734ee0c6a09d94ab9071fd133560bac68a730a42929'
roads=[(2973,0),(2973,1),(2973,2),(2976,0),*((2979,j) for j in range(4))]
def parts(m,i):return m['meshes'][m['nodes'][i]['mesh']]['primitives']
def guard(m,r,court):
    # Boundary mask from actual asphalt, excluding independent surface layers.
    image=np.zeros((4250,8800),'u1')
    for i,j,v in ([(2976,0,1)] if court else [(2973,0,1),(2973,1,1),(2973,2,0),(259,0,0),(278,4,0),(278,5,0),(276,0,0)]+[(2979,k,0) for k in range(4)]):
        p=parts(m,i)[j]
        draw(image,np.ascontiguousarray(r(p['attributes']['POSITION']).reshape(-1,3)[:,::2]),r(p['indices']).reshape(-1,3),-78.,-100.,25.,v)
    dist=cv2.distanceTransform(image,cv2.DIST_L2,5)
    if not court:
        # Protect existing deep repairs and eroded floors, including the
        # neighbouring wearing course. A local depth test alone can fold a rim.
        for j in (0,1):
            pr=parts(m,2973)[j]
            x=r(pr['attributes']['POSITION']).reshape(-1,3)
            q=(x[x[:,1]<-.494,::2]+[78,100])*25
            ix=np.rint(q).astype('i')
            image[ix[:,1],ix[:,0]]=0
        dist=np.minimum(dist,cv2.distanceTransform(image,cv2.DIST_L2,5)*.71)
    return dist

@njit(cache=True)
def cell(x,y,seed):
    k=(x*73856093+y*19349663+seed*83492791)&4294967295
    k=((k^(k>>16))*0x7feb352d)&4294967295
    k=((k^(k>>15))*0x846ca68b)&4294967295
    return (k^(k>>16))/2147483648.-1.
@njit(cache=True)
def field(x,y,size,seed,angular=False):
    u=(x*.823+y*.568)/size;v=(y*.823-x*.568)/size
    i=int(np.floor(u));j=int(np.floor(v))
    a=u-i;b=v-j
    if not angular:a=a*a*(3-2*a);b=b*b*(3-2*b)
    return (1-a)*((1-b)*cell(i,j,seed)+b*cell(i,j+1,seed))+a*((1-b)*cell(i+1,j,seed)+b*cell(i+1,j+1,seed))
@njit(cache=True)
def ramp(t):
    t=min(1.,max(0.,t))
    return t*t*(3-2*t)
@njit(cache=True)
def wear(a,dist,kind):
    # Column meanings: signed potential, strength, depth lost, severity.
    z=np.empty((len(a),4),np.float32)
    for i in range(len(a)):
        x,h,y=float(a[i,0]),float(a[i,1]),float(a[i,2])
        v=(y+100)*25;u=(x+78)*25
        ii=int(u);jj=int(v);u-=ii;v-=jj
        bound=((1-u)*dist[jj,ii]+u*dist[jj,ii+1])*(1-v)+((1-u)*dist[jj+1,ii]+u*dist[jj+1,ii+1])*v
        pin=ramp((bound-1.3)/3.9)
        if kind==1:pin*=.75
        if kind==2:pin=0.
        exposure=field(x,y,10.3,186)+.51*field(y,-x,4.35,87)
        moisture=field(x,y,1.82,405)
        wear=ramp(.682+.58*exposure+.34*moisture+.18*ramp((23-bound)/16))
        broken=field(y,x,.57,735,True)
        grit=field(x,y,.098,71,True)
        grain=field(x,y,.029,13)
        w=x+.218*moisture+.073*broken+.024*grit
        t=y+.23*field(x,y,.96,65)+.031*field(x,y,.145,56)
        # Two families of tensile splits. Termination occurs as the
        # independent second stress field or local support arrests the tip.
        g=field(w,t,.893,456,True)+.246*field(t,-w,.264,344,True)+.048*grit+.017*grain
        g2=field(t,-w,1.31,21,True)+.32*field(w,t,.325,38,True)
        fail=.77*broken+.44*moisture+.48*field(t,w,.268,118,True)+.14*grit
        threshold=.43+.75*(1-wear)
        loss=ramp((fail-threshold+.11)/.16)
        shoulder=ramp((fail-threshold+.38)/.28)
        base=.314 if kind==1 else .482
        old=max(0.,-h-base)
        safe=pin*(1-ramp((old-.005)/.015))
        severity=wear*safe
        strength=ramp((wear-.19)/.55)*safe
        depth=severity*(.002+.004*(moisture+.8)+.004*shoulder+.0021*grit+.00084*grain+.003*max(0.,-g))
        depth+=severity*loss*(.032+.009*field(x,y,.47,915)+.004*grit)
        # A thin fracture skin gives way to a lower aggregate bed. Narrow
        # the transition on the original eroded rims without lowering the bed.
        sharpen=ramp((old-.008)/.009)*(1-ramp((old-.033)/.016))*(ramp((old-.017+.002*grit)/.014)-.42)*(.004+.0024*grain) if kind==0 else 0.
        a[i,1]-=depth+sharpen
        shade=1+(.056*moisture+.038*grit+.049*broken-.041*shoulder)*wear
        if kind==2:shade=1+.105*grit+.094*moisture-.07*wear
        shade+=severity*(.21*loss-.19*(shoulder-loss)-.23*ramp((.076-abs(g2))/.075))
        for k in range(3):
            a[i,8+k]*=shade+severity*loss*(.095-k*.087)
        z[i,0]=g
        z[i,1]=strength*(.62+.36*ramp(.5+fail)+.22*grit)*(1-.73*loss)
        z[i,2]=max(0.,base*-1-a[i,1])
        z[i,3]=wear
    return z

@njit(cache=True)
def cuts(f,z):
    mask=np.zeros(len(f),np.bool_)
    for l in range(len(f)):
        i,j,k=f[l]
        mask[l]=max(z[i,1],z[j,1],z[k,1])>.12 and ((z[i,0]<0)!=(z[j,0]<0) or (z[j,0]<0)!=(z[k,0]<0))
    return mask
def sample(m,r,i,j):
    p=parts(m,i)[j]
    return np.column_stack([r(p['attributes'][k]).reshape(-1,n) for k,n in zip(('POSITION','NORMAL','TEXCOORD_0','COLOR_0'),[3,3,2,3])]),r(p['indices']).reshape(-1,3).astype('i')
def test():
    m,r=get(src)
    for i,j in roads[:4]:
        if j==0:d=guard(m,r,i==2976)
        a,f=sample(m,r,i,j)
        t=time.monotonic()
        z=wear(a,d,1 if i==2976 else 2 if j==2 else 0)
        cut=cuts(f,z);print(i,j,len(f),cut.sum(),time.monotonic()-t,flush=True)
        sel=f[::31]
        tri=a[sel,:3].astype(float)
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        print('areas',np.histogram(z[sel,3].mean(1),[0,.28,.62,1.01],weights=n[:,1]*15.5)[0],flush=True)
if __name__=='__main__' and 'test' in sys.argv:test()

def shear(a,f,z):
    sel=cuts(f,z)
    ff=f[sel]
    neg=z[ff,0]<0
    lone=(neg!=np.logical_xor.reduce(neg,axis=1)[:,None]).argmin(1)
    # A is the isolated sign. AB and AC are the only intersected edges.
    A,B,C=ff[np.arange(len(ff))[:,None],(lone[:,None]+np.arange(3))%3].T
    assert ((z[A,0]<0)!=(z[B,0]<0)).all() and ((z[A,0]<0)!=(z[C,0]<0)).all()
    lo=np.minimum(A[:,None],np.c_[B,C]).astype('i8')
    hi=np.maximum(A[:,None],np.c_[B,C])
    keys,inv=np.unique(lo*len(a)+hi,return_inverse=True)
    i,j=np.divmod(keys,len(a))
    # Evaluate each edge from the negative bank even at a UV seam.
    i,j=np.where(z[i,0]<0,i,j),np.where(z[i,0]<0,j,i)
    t=np.clip(z[i,0].astype(float)/(z[i,0]-z[j,0]),.119,.881)
    l=np.linalg.norm(a[j,::2][:,:2].astype(float)-a[i,::2][:,:2],axis=1)
    force=np.minimum(z[i,1],z[j,1])
    active=(force>.245)&(l>.004)
    weight=np.clip((force-.245)*4,0,1)
    width=np.minimum((.003+.012*force)/np.maximum(l,.001),np.minimum(t,1-t)*.68)
    depth=np.minimum((.004+.026*force)*weight,l*1.36)
    faces=[]
    idx=np.full((len(keys),3),-1,'i')
    idx[active]=np.arange(3*active.sum()).reshape(-1,3)+len(a)
    sides=idx[inv.reshape(-1,2)]
    sides[z[A,0]>0]=sides[z[A,0]>0,:,::-1]
    p=sides[:,0];q=sides[:,1]
    left=p[:,0]>=0;right=q[:,0]>=0
    def face(mask,x,y,w):
        faces.append(np.column_stack([x[mask],y[mask],w[mask]]))
    # Tip fans end at a whole, uncut edge. No T junctions.
    face(~left&~right,A,B,C)
    for u,mask,b,c in [(p,left&~right,B,C),(q,right&~left,C,B)]:
        row=[A,*u.T,b]
        for s,e in zip(row,row[1:]):
            if u is p:face(mask,s,e,c)
            else:face(mask,e,s,c)
    k=left&right
    face(k,A,p[:,0],q[:,0])
    for h in range(3):
        pb=p[:,h+1] if h<2 else B
        qc=q[:,h+1] if h<2 else C
        face(k,p[:,h],pb,q[:,h])
        face(k,q[:,h],pb,qc)
    w=t[active,None]+width[active,None]*np.array([-1.,0.,1.])
    v=a[i[active],None,:].astype(float)*(1-w[:,:,None])+a[j[active],None,:].astype(float)*w[:,:,None]
    v[:,:,1]-=depth[active,None]*[.087,1.,.052]
    v[:,:,8:11]*=1-weight[active,None,None]*np.array([.10,.78,.07])[None,:,None]
    aa=np.vstack([a,v.astype('f').reshape(-1,a.shape[1])])
    extra=np.vstack(faces)
    print('banks',active.sum(),'added triangles',len(extra)-len(ff),flush=True)
    return aa,np.vstack((f[~sel],extra)),len(f)-len(ff)

@njit(cache=True)
def geometry(a,f,first):
    sums=np.zeros((len(a),3),np.float32)
    wall=np.zeros(len(f),np.bool_)
    steep=0;bad=0;area=0.
    for l in range(len(f)):
        i,j,k=f[l]
        x=a[j,0]-a[i,0];y=a[j,1]-a[i,1];z=a[j,2]-a[i,2]
        u=a[k,0]-a[i,0];v=a[k,1]-a[i,1];w=a[k,2]-a[i,2]
        nx=y*w-z*v;ny=z*u-x*w;nz=x*v-y*u
        size=(nx*nx+ny*ny+nz*nz)**.5
        area+=ny*.5
        if ny<=0:
            if l>=first:bad+=1
            continue
        wall[l]=ny<.842*size and ny>1.e-11
        if wall[l]:
            steep+=1
            continue
        for h in (i,j,k):
            sums[h,0]+=nx;sums[h,1]+=ny;sums[h,2]+=nz
    for i in range(len(a)):
        ln=np.sqrt((sums[i]**2).sum())
        if ln>1.e-12:
            for j in range(3):a[i,j+3]=sums[i,j]/ln
    return wall,steep,bad,area
def chart(a,f,first):
    # Break normal interpolation at the shear. Preserve the grain phase at
    # each facet centre and reconstruct both tangent axes after displacement.
    wall,n,bad,area=geometry(a,f,first)
    print('walls',n,'nonpositive added',bad,'plan',area,flush=True)
    assert not bad
    # Keep already metric charts in the old beds if their normals remain
    # within the same steep group. Avoid millions of redundant seam vertices.
    for ids in np.array_split(np.flatnonzero(wall[:first]),20):
        if len(ids):
            v=a[f[ids]]
            normal,sm,bg=metric(v[:,:,:3].astype(float),v[:,:,6:8].astype(float))
            close=(v[:,:,4]<.79).all(1)&(sm>.94)&(bg<1.06)
            wall[ids[close]]=False
    n=int(wall.sum())
    updates=[];observed=[]
    wallids=np.flatnonzero(wall)
    for ix in np.array_split(wallids,1+len(wallids)//75000):
        if not len(ix):continue
        v=a[f[ix]].copy()
        tri=v[:,:,:3].astype(float);dp=tri-tri.mean(1,keepdims=True)
        nn=np.cross(dp[:,1]-dp[:,0],dp[:,2]-dp[:,0])
        nn/=np.linalg.norm(nn,axis=1)[:,None]
        if ix[0]<first:
            orig=v[:,:,3:6].astype(float)
            blend=np.clip(((orig*nn[:,None,:]).sum(2)-.29)*.92,0,.63)*(ix[:,None]<first)
            blended=nn[:,None,:]+blend[:,:,None]*(orig-nn[:,None,:])
            v[:,:,3:6]=blended/np.linalg.norm(blended,axis=2)[:,:,None]
        else:v[:,:,3:6]=nn[:,None,:]
        uv=project(dp.reshape(-1,3),np.repeat(nn,3,0)).reshape(-1,3,2)
        mean=v[:,:,6:8].mean(1,keepdims=True)
        phase=mean-np.floor(mean)
        phase[np.linalg.norm(np.cross(dp[:,1]-dp[:,0],dp[:,2]-dp[:,0]),axis=1)<1.e-8]=0.
        v[:,:,6:8]=uv+phase
        _,sm,bg=metric(tri,v[:,:,6:8].astype(float))
        observed.append(np.maximum(abs(sm-1),abs(bg-1)))
        updates.append(v.reshape(-1,a.shape[1]))
    if not n:return a,f,[]
    keep=np.flatnonzero(np.bincount(f[~wall].ravel(),minlength=len(a)))
    lut=np.zeros(len(a),'i');lut[keep]=np.arange(len(keep))
    f=lut[f]
    f[wallids]=np.arange(n*3).reshape(-1,3)+len(keep)
    stats=np.percentile(np.concatenate(observed),[50,99,100])
    print('wall metric error',stats,flush=True)
    assert stats[1]<.002
    return np.vstack([a[keep],*updates]),f,stats.tolist()
def traps(a,f,kind,rng):
    # Integrate over real triangle areas. Mesh refinement never multiplies
    # sediment density. Gather a proposal pool near the lower side of steps.
    pools=[]
    for chunk in np.array_split(f,1+len(f)//140000):
        v=a[chunk,:3].astype(float)
        n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
        area=np.linalg.norm(n,axis=1)
        n/=np.maximum(1.e-12,area[:,None])
        h=v[:,:,1]
        dep=(-.314 if kind else -.482)-h.mean(1)
        exposed=(dep>.009)&(n[:,1]>.87)
        if not exposed.any():continue
        # More potential sites in deep eroded pockets. Lower density on courts.
        density=np.minimum(1.,(dep-.007)/.029)**2 * (600 if kind else 5400)
        ids=np.repeat(np.arange(len(v)),np.floor(.5*area*density*exposed+rng.random(len(area))).astype(int))
        if not len(ids):continue
        u,w=rng.random((2,len(ids)));u=np.sqrt(u)
        sites=(v[ids]*np.c_[1-u,u*(1-w),u*w][:,:,None]).sum(1)
        pools.append(np.c_[sites,n[ids],dep[ids]].astype('f'))
    return np.vstack(pools) if pools else np.empty((0,7),'f')
def mineral(sites,rng,nmax,tag):
    from mineral_hull import facets
    from fines import charts
    from avenue_mesh import coords
    s,d=coords(sites[:,:3])
    # Parent deposits prefer sheltered material. Use independent variation in
    # length, axis and packing density rather than a repeating speckle.
    p=sites
    deep=np.clip((p[:,6]-.008)/.041,0,1)
    # Additional weight on the high-resolution failures, across both
    # curbs and the washouts through the lane. Fade before the next reach.
    focus=np.minimum.reduce([abs(s-v) for v in [-32,175,16,-13,42,64,-60,109]])
    weight=1.+np.exp(-(focus/1.21)**2)*np.exp(-((d-3.8)/5.1)**6)*13.
    prob=(.035+deep**1.55)*weight
    centers=rng.choice(len(p),min(len(p),nmax//12),p=prob/prob.sum(),replace=False)
    c=p[centers]
    xy=p[:,::2][:,:2]
    tree=cKDTree(xy[centers])
    radius,idx=tree.query(xy)
    vec=xy-xy[centers[idx]]
    theta=rng.uniform(0,np.pi,len(c))[idx]
    along=vec[:,0]*np.cos(theta)+vec[:,1]*np.sin(theta)
    across=vec[:,1]*np.cos(theta)-vec[:,0]*np.sin(theta)
    width=rng.uniform(.033,.118,len(c))[idx]
    pack=np.exp(-((along*.51)**2+(across*1.44)**2)/width**2)
    # Priority sampling without replacement, maintain scattered background.

    score=(.0015+pack**1.66)*(.3+.7*deep)*weight
    order=np.argsort(-np.log(np.maximum(1.e-10,rng.random(len(sites))))/score)[:2*nmax]
    size=np.clip(rng.lognormal(np.log(.0074),.71,len(order)),.0018,.028)
    size*=.79+.35*pack[order]
    # Reject intersecting circumscribed footprints, then seat each clast
    # on the tangent of its own supporting face.
    from collections import defaultdict
    grid=defaultdict(list);take=[]
    for k,ix in enumerate(order):
        x,y=map(float,xy[ix]);r=size[k]*.52
        i=int(x//.036);j=int(y//.036)
        if any((x-u)**2+(y-v)**2<(r+w)**2 for ii in range(i-1,i+2) for jj in range(j-1,j+2) for u,v,w in grid.get((ii,jj),())):continue
        grid[i,j].append((x,y,r));take.append(k)
        if len(take)>=nmax:break
    ids=order[take];N=len(ids)
    q=sites[ids].astype(float);size=size[take]
    count=9
    cloud=rng.normal(size=(N,count,3))
    cloud/=np.linalg.norm(cloud,axis=2)[:,:,None]**rng.uniform(.34,.89,(N,1,1))
    cloud*=rng.uniform([.63,.24,.58],[1,.64,1],(N,1,3))
    cloud-=.5*(cloud.min(1)+cloud.max(1))[:,None,:]
    cloud*=size[:,None,None]*.46/np.linalg.norm(cloud,axis=2).max(1)[:,None,None]
    cloud[:,:,1]-=cloud[:,:,1].min(1)[:,None]*.72
    up=q[:,3:6];right=np.cross(up,[0,0,1]);right/=np.linalg.norm(right,axis=1)[:,None]
    forward=np.cross(right,up)
    xyz=(q[:,:3][:,None,:]+cloud@np.stack((right,up,forward),axis=1)).reshape(-1,3)
    f=facets(cloud)
    color=np.clip(rng.lognormal(-.12,.49,N),.28,2.16)
    a,err=charts(xyz,f,np.repeat(color,count))
    assert err[2]<1.004
    nn=cKDTree(xy[ids]).query(xy[ids],k=2)[0][:,1]
    result=dict(count=N,within30mm=float((nn<.03).mean()),median_mm=float(np.median(nn)*1000),scale=err)
    print('pockets',tag,result,flush=True)
    np.save(out/f'sites{tag}.npy',q)
    return a,np.arange(len(a),dtype='I').reshape(-1,3),result
def bake():
    assert not (out/"installed.json").exists()
    assert digest(src/'block.gltf')==detail
    dest.mkdir(exist_ok=True,parents=True)
    m,r=get(src)
    rng=np.random.default_rng(20261213)
    for path in [stage/'cameras.txt',stage/'finishes.json',stage/'interior.txt',*(stage/'maps').glob('*')]:
        q=dest/path.relative_to(stage)
        q.parent.mkdir(exist_ok=True,parents=True)
        if not q.exists():__import__("shutil").copy2(path,q)
        assert path.samefile(q) or digest(path)==digest(q)
    targets=roads+[(2973,3),(2973,4)]
    special={k for i,j in targets for pr in [parts(m,i)[j]] for k in [*pr['attributes'].values(),pr['indices']]}
    meta={};sed=[[],[]]

    start=time.monotonic()
    with (dest/'next.bin').open('wb') as stream:
        def save(k,data):
            acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
            assert not acc.get('byteOffset')
            if k in special:
                assert np.isfinite(data).all()
                acc['count']=len(data)
                if data.ndim==2:acc.update(min=data.min(0).tolist(),max=data.max(0).tolist())
            v.update(byteOffset=stream.tell(),byteLength=data.nbytes)
            data.tofile(stream)
        views=[a['bufferView'] for a in m['accessors']]
        assert len(views)==len(set(views))==len(m['bufferViews'])
        # Read original buffer offsets separately, including on second builds.
        _,reader=get(src)
        for k in range(len(views)):
            if k not in special:save(k,reader(k))
        for i,j in targets:
            tag=f'{i}-{j}';pr=parts(m,i)[j]
            if (i,j) in roads:
                a,f=sample(m,reader,i,j)
                kind=1 if i==2976 else 0 if i==2973 and j<2 else 2
                if j==0 and kind!=2:dist=guard(get(src)[0],reader,kind==1)
                if kind==1:
                    tri=a[f,:3].astype(float)
                    side=np.unique(f[np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,1]<=.0003+np.linalg.norm(np.roll(tri,1,axis=1)-tri,axis=2).max(1)*.013])
                    fixed=a[side].copy()
                z=wear(a,dist,kind)
                if kind==1:
                    a[side]=fixed
                    z[side,1]=0.
                area=np.zeros(3);deep=0.
                for t in np.array_split(f,1+len(f)//140000):
                    tri=a[t,:3].astype(float)
                    ar=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,1]*.5
                    area+=np.histogram(z[t,3].mean(1),[0,.28,.62,1.01],weights=ar)[0]
                    deep+=ar[z[t,2].mean(1)>.02].sum()
                print(tag,'areas',area,'deep',deep,flush=True)
                rec=dict(inputFaces=len(f),severity=area.tolist(),deep=float(deep))
                if kind!=2:
                    a,f,first=shear(a,f,z)
                    del z
                    pool=traps(a,f,kind,rng)
                    print('sites',len(pool),flush=True)
                    sed[kind].append(pool)
                    a,f,err=chart(a,f,first)
                    rec.update(uv=err)
                else:
                    del z
                meta[tag]=rec
            else:
                a,f,meta[tag]=mineral(np.vstack(sed[j-3]),rng,[63400,9800][j-3],j)
            assert f.max()<len(a) and f.min()>=0
            meta[tag].update(faces=len(f),vertices=len(a))
            for key,values in zip(('POSITION','NORMAL','TEXCOORD_0','COLOR_0'),np.split(a,[3,6,8],axis=1)):
                save(pr['attributes'][key],np.ascontiguousarray(values,dtype='f'))
            save(pr['indices'],np.ascontiguousarray(f.ravel(),dtype='I'))
            print('wrote',tag,len(a),len(f),time.monotonic()-start,flush=True)
            del a,f
        m['buffers'][0]['byteLength']=stream.tell()
    os.replace(dest/'next.bin',dest/'block.bin')
    (dest/'block.gltf').write_text(json.dumps(m,separators=(',',':')))
    meta['seconds']=time.monotonic()-start
    (out/'bake.json').write_text(json.dumps(meta,indent=2))
    print('prepared',m['buffers'][0]['byteLength'],flush=True)
if __name__=='__main__' and 'build' in sys.argv:bake()



