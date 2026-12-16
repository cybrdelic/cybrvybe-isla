"""Reduce cured composite to render geometry in the survey coordinate frame."""
from course_bonds import *
from network_wear import shear,geometry,sample as attributes,metric,project
from scipy.spatial import cKDTree
from scipy.ndimage import uniform_filter
from mineral_hull import facets
import gc
from course_slump import relax
def state():
    rr=grid('rr')
    pin=sat((cv2.distanceTransform((rr==1).astype('u1'),cv2.DIST_L2,5)-.9)/1.48)
    pin+=sat((cv2.distanceTransform((rr==2).astype('u1'),cv2.DIST_L2,5)-.98)/2.14)
    # Evaluate closest broken cohesive interface on a spatial hash.
    lines=np.load(out/'bonds.npy')
    center=(lines[:,:2]+lines[:,2:4])*.5
    cols=shape[1]//3+2
    code=((center[:,1]-y0)/.3).astype('i')*cols+((center[:,0]-x0)/.3).astype('i')
    order=np.argsort(code)
    ptr=np.searchsorted(code[order],np.arange(cols*(shape[0]//3+2)+1))
    pars=np.stack([pin,*[grid(k) for k in ['track','wet','strip','fatigue','rut','edge','joint','fine','sand','coarse']]],axis=2)
    return pars,lines[order],ptr,cols
@njit(cache=True)
def at(field,x,y):
    u=(x-x0)/dx;v=(y-y0)/dx
    i=int(v);j=int(u);s=u-j;t=v-i
    return ((1-t)*((1-s)*field[i,j]+s*field[i,j+1])+t*((1-s)*field[i+1,j]+s*field[i+1,j+1]))
@njit(cache=True)
def nearest(lines,ptr,cols,x,y):
    code=int((y-y0)/.3)*cols+int((x-x0)/.3)
    best=.098**2;signed=.098;width=0.
    for row in (-cols,0,cols):
        for k in range(ptr[code+row-1],ptr[code+row+2]):
            a,b,c,d,w=lines[k,:5]
            u=c-a;v=d-b;det=u*u+v*v
            t=((x-a)*u+(y-b)*v)/max(det,1e-10)
            r=max(0.,min(1.,t))
            delta=(x-a-u*r)**2+(y-b-v*r)**2
            if delta>=best:continue
            best=delta
            signed=np.sqrt(best)*(-1 if (x-a)*v-(y-b)*u<0 else 1.)
            width=w*max(0.,1.-abs(t-r)*2.6)
    return signed,width
@njit(cache=True)
def modify(a,kind,maps,lines,ptr,cols):
    z=np.empty((len(a),4),np.float32)
    for i in range(len(a)):
        x,H,y=a[i,:3];base=-.314 if kind==1 else -.482
        pin,track,wet,strip,fatigue,rut,edge,joint,dust,sand,grit=at(maps,x,y)
        if kind==2:pin=0.
        old=max(0.,base-H)
        depth=old
        # Pressure compacts wheel corridors. Near seams the existing repair
        # remains rigid. Hydraulic undermining grows with stripped bond area.
        if pin>.0:
            s,w=nearest(lines,ptr,cols,x,y)
            dam=min(1.,fatigue*.45)
            unsupported=min(1.,strip*(.65+wet*.43)+edge*.38+joint*.24)
            fracture=max(0.,1.-abs(s)/.067)*w/.009
            erosion=.0011*strip+.0038*unsupported*dam+.0045*edge*wet
            # Only connected split zones with exhausted bonds lose the course.
            loss=max(0.,min(1.,(unsupported*dam+.18*fracture-.74)*4.5))
            depth+=pin*(rut*.64+erosion+loss*.021+min(1.,fracture)*.0035)*max(0.,1-old/.054)
            depth-=min(depth*.31,pin*(dust+sand+grit)*.82)
            a[i,1]=base-depth
            z[i,0]=s;z[i,1]=pin*max(0.,1-old/.026)*min(.92,w*85+.085)
        else:
            z[i,0]=.10;z[i,1]=0.
        z[i,2]=depth;z[i,3]=wet
        # Remove baked contrast from the old trial. Accumulation and
        # polishing now modulate a physically separate matrix / bed.
        residue=min(1.,(dust+sand)*260.)
        exposure=min(1.,depth/.038)
        tone=(.78+.22*strip-.105*track-.17*wet+.057*residue)
        if kind==2:tone*=.69
        for k in range(3):
            a[i,8+k]=tone*(1+(.07-k*.08)*residue)*max(.54,min(1.16,a[i,8+k]/.78))**.38
    return z
def facecharts(a,f,first,kind,maps,stock):
    # Map old fractured surfaces in a new local orthonormal frame after
    # lateral material retreat. Remove cap smoothing on freshly torn walls.
    wall,n,bad,area=geometry(a,f,first)
    if bad:raise ValueError(('invalid new triangles',bad))
    H=-.314 if kind==1 else -.482
    if kind==0:retreat(a,f,wall,H)
    types=np.zeros(len(f),'u1')
    for ix in np.array_split(np.arange(len(f),dtype='i'),1+len(f)//125000):
        depth=H-a[f[ix],1].mean(1)
        center=a[f[ix],:3].mean(1)
        v,u=inv(center[:,0],center[:,2])
        state=maps[np.rint(v).astype(int),np.rint(u).astype(int)]
        cover=(state[:,8]+state[:,9])*(1-.69*state[:,1])
        trapped=stock[f[ix]].mean(1)
        types[ix]=np.where(wall[ix],1,np.where((cover+np.maximum(0,trapped)*.47>.00127)&(depth>.010),2,0))
    # Smooth only within the fracture strip. Accumulate the actual 3-D
    # face normals at coincident positions across the old texture seams.
    wf=f[wall]
    if len(wf):
        unique,reverse=np.unique(wf,return_inverse=True)
        pos,weld=np.unique(a[unique,:3],axis=0,return_inverse=True)
        ids=weld[reverse.reshape(-1,3)]
        acc=np.zeros((len(pos),3))
        for subset in np.array_split(ids,1+len(ids)//85000):
            q=pos[subset].astype(float)
            nrm=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
            nrm/=np.maximum(np.linalg.norm(nrm,axis=1)[:,None],1.e-12)**.61
            for col in subset.T:np.add.at(acc,col,nrm)
        acc/=np.maximum(1.e-9,np.linalg.norm(acc,axis=1)[:,None])
        a[unique,3:6]=acc[weld]
        del pos,weld,ids,acc,unique,reverse
    # Convert metres to texture periods. Use existing smooth UVs on the
    # bearing surface, with new charts wherever the old projection is steep.
    a[:,6:8]/=.98304
    ids=np.flatnonzero(wall)
    if not len(ids):return a,f,types
    updated=[];err=[]
    for ix in np.array_split(ids,len(ids)//70000+1):
        v=a[f[ix]].copy()
        p=v[:,:,:3].astype(float)
        normal=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        # Separate shaded fracture from adjacent surface.
        orig=v[:,:,3:6]
        w=np.clip(((orig*normal[:,None]).sum(2)+.08)*1.3,0,.95)
        axis=normal[:,None,:]*(1-w[:,:,None])+orig*w[:,:,None]
        v[:,:,3:6]=axis/np.linalg.norm(axis,axis=2)[:,:,None]
        tangent=np.cross(normal,[.085,.98,.19])
        tangent/=np.maximum(1.e-9,np.linalg.norm(tangent,axis=1)[:,None])
        bitangent=np.cross(tangent,normal)
        basis=np.stack((tangent,bitangent),axis=2)
        local=((p-p.mean(1,keepdims=True))@basis).reshape(-1,2)
        # Centre each cut independently of the old flat projection. Anchor
        # texture coordinates on the tangent plane including the depth.
        center=p.mean(1)
        along_z=np.abs(normal[:,0])>np.abs(normal[:,2])
        anchor=np.stack((np.where(along_z,center[:,2]*np.sign(normal[:,0]),-center[:,0]*np.sign(normal[:,2])),center[:,1]),1)
        uv=(local.reshape(-1,3,2)/.98304)+(anchor[:,None,:]/.98304%1.)
        v[:,:,6:8]=uv
        _,sm,bg=metric(p,v[:,:,6:8].astype(float)*.98304)
        err.append(np.maximum(abs(sm-1),abs(bg-1)))
        updated.append(v.reshape(-1,a.shape[1]))
    print('metric p99',np.percentile(np.concatenate(err),99),flush=True)
    keep=np.flatnonzero(np.bincount(f[~wall].ravel(),minlength=len(a)))
    lut=np.zeros(len(a),'i');lut[keep]=np.arange(len(keep))
    f=lut[f];f[ids]=np.arange(len(ids)*3).reshape(-1,3)+len(keep)
    return np.vstack((a[keep],*updated)),f,types,np.r_[stock[keep],stock[wf].ravel()]
def retreat(a,f,wall,H):
    # The fractured layer loses support from below. Smooth the plan normal
    # over several granules, then integrate lateral retreat by depth. This
    # moves a whole piece of the surface material, including UV duplicates.
    parts=f[wall]
    if not len(parts):return
    centers=[];flux=[]
    for t in np.array_split(parts,1+len(parts)//90000):
        p=a[t,:3].astype('d');c=p.mean(1)
        n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        active=(H-c[:,1]>.010)&(n[:,1]>0)
        centers.append(c[active,::2]);flux.append(n[active,::2])
    sites=np.vstack(centers);norm=np.vstack(flux)
    step=.011
    x=np.rint((sites-[x0,y0])/step).astype('i8')
    keys,inv=np.unique(x[:,0]*40000+x[:,1],return_inverse=True)
    xy=np.stack(divmod(keys,40000),1)*step+[x0,y0]
    values=np.stack([np.bincount(inv,weights=t) for t in norm.T],1)
    kd=cKDTree(xy)
    for idx in np.array_split(np.arange(len(a),dtype='i'),1+len(a)//210000):
        h=H-a[idx,1];idx=idx[(h>.008)&(h<.064)]
        if not len(idx):continue
        xy=a[idx,:3:2]
        dist,near=kd.query(xy,k=7,distance_upper_bound=.044)
        vec=(values[np.minimum(near,len(values)-1)]*np.maximum(0.,1-dist[:,:,None]/.044)**2).sum(1)
        slope=vec/(.000115+np.linalg.norm(vec,axis=1)[:,None])
        h=H-a[idx,1]
        debond=np.exp(-((h-.029)/.010)**2)
        cap=np.exp(-((h-.012)/.0032)**2)
        offset=.00145*cap-.0074*debond
        a[idx,0]+=offset*slope[:,0];a[idx,2]+=offset*slope[:,1]
    under=0
    for t in np.array_split(parts,len(parts)//90000+1):
        p=a[t,:3].astype('d')
        under+=int((np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])[:,1]<0).sum())
    print('reentrant walls',under,len(parts),flush=True)
def reservoirs(a,f,typ,maps,kind,rng,stock):
    samples=[]
    base=-.314 if kind else -.482
    for ix in np.array_split(np.arange(len(f),dtype='i'),1+len(f)//120000):
        tri=a[f[ix],:3].astype('d')
        c=tri.mean(1)
        depth=base-c[:,1]
        consider=(depth>.009)|(typ[ix]==1)
        tri=tri[consider];c=c[consider];depth=depth[consider]
        if not len(c):continue
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);area=np.linalg.norm(n,axis=1)
        n/=np.maximum(1.e-12,area[:,None])
        bank=(n[:,1]<.74)&(depth>.007)
        # Only a supported exposed bank may carry embedded grains. Loose
        # grains need low local slope, a positive coarse stock and shelter.
        v,u=inv(c[:,0],c[:,2])
        state=maps[np.rint(v).astype(int),np.rint(u).astype(int)]
        track=state[:,1];fines=state[:,8]+state[:,9];grit=state[:,10]
        bed=sat((depth-.011)/.027)
        # Downslope traps collect fines in indentations against intact lips.
        # A particle's local reservoir and slope govern its probability of arrest.
        hydraulic=sat((grit+fines-.00028)/.0027)
        density=3100*bed**2*sat(grit/.00028)*sat(fines/.0012)*(.13+.87*(1-track))*(n[:,1]>.88)*(.22+1.55*hydraulic**2)
        # A bed exposed to local slumping holds part of the released mineral
        # volume. Resolve the coarsest portion of this deposit as individual grains.
        gain=stock[f[ix[consider]]].mean(1)
        density+=15000*sat(gain/.003)*(n[:,1]>.61)
        density+=bank*sat(depth/.022)*2450
        quota=.5*area*density
        ids=np.repeat(np.arange(len(tri)),np.floor(quota+rng.random(len(quota))).astype('i'))
        if not len(ids):continue
        q,r=rng.random((2,len(ids)));q=np.sqrt(q)
        p=(tri[ids]*np.c_[1-q,q*r,q*(1-r)][:,:,None]).sum(1)
        samples.append(np.c_[p,n[ids],bank[ids],grit[ids],fines[ids],bed[ids]])
    return np.vstack(samples) if samples else np.empty((0,10))
def clasts(p,rng,max_count):
    # Size distribution follows the local post-storm inventory. The 3-D
    # cleavage cells are clipped by neighbouring mineral faces, creating
    # unique asymmetric bodies instead of using repeated rocks.
    from scipy.spatial import Voronoi
    from fines import charts
    if len(p)>max_count:
        p=p[rng.choice(len(p),max_count,replace=False)]
    embedded=p[:,6]>0
    sizes=np.clip(rng.lognormal(np.log(.0047),.64,len(p))*(.76+sat(p[:,7]/.00030)*.61),.0014,.021)
    sizes[embedded]=np.clip(sizes[embedded]*1.28,.004,.0145)
    # Keep the coarsest fragments first. A contact sphere encloses the
    # footprint for spacing tests only, and is never sent to the renderer.
    tree=cKDTree(p[:,:3])
    bad=np.zeros(len(p),bool)
    for i in np.argsort(-sizes):
        if bad[i]:continue
        near=np.asarray(tree.query_ball_point(p[i,:3],sizes[i]*1.14))
        delta=np.linalg.norm(p[near,:3]-p[i,:3],axis=1)
        bad[near[delta<.55*(sizes[i]+sizes[near])]]=True
        bad[i]=False
    p=p[~bad];sizes=sizes[~bad];embedded=embedded[~bad]
    n=len(p)
    print('mineral cells',n,'embedded',int(embedded.sum()),flush=True)
    if not n:return
    # Volumetric fracture of a randomly packed parent mineral. Use the
    # vertices where several cleavage planes meet, then triangulate hulls.
    blocks=[];palette=[]
    for start in range(0,n,6000):
        q=p[start:start+6000];d=sizes[start:start+len(q)]
        vv=Voronoi(rng.uniform(-1.,1.,(int(len(q)*1.8+90),3)))
        group={}
        for i in rng.permutation(len(vv.points)):
            region=vv.regions[vv.point_region[i]]
            if -1 in region or len(region)<10 or len(region)>42:continue
            group.setdefault(len(region),[]).append(region)
        ordered=[]
        for k,arr in group.items():
            cells=vv.vertices[np.array(arr)]
            cells-=cells.mean(1)[:,None,:]
            # Keep extremal points in independent cleavage directions.
            dirs=rng.normal(size=(len(arr),3,30))
            dots=cells@dirs
            chosen=np.argsort(-(dots==dots.max(1)[:,None,:]).sum(2),axis=1)[:,:10]
            ordered.append(cells[np.arange(len(cells))[:,None],chosen])
        cloud=np.vstack(ordered)[:len(q)].copy()
        assert len(cloud)==len(q)
        cloud-=cloud.mean(1)[:,None,:]
        cloud+=rng.normal(0,.0024,cloud.shape)
        cloud[:,:,1]*=rng.uniform(.46,.9,len(q))[:,None]
        cloud*=d[:,None,None]*.5/np.linalg.norm(cloud,axis=2).max(1)[:,None,None]
        ff=facets(cloud)
        up=q[:,3:6]
        across=np.cross(up,[.06,.01,1.]);across/=np.linalg.norm(across,axis=1)[:,None]
        fwd=np.cross(across,up)
        cloud[:,:,1]-=np.where(q[:,6]>0,.13,.51)[:,None]*cloud[:,:,1].min(1)[:,None]
        xyz=(q[:,None,:3]+cloud@np.stack((across,up,fwd),1)).reshape(-1,3)
        albedo=np.clip(rng.lognormal(.06,.32,len(q)),.37,2.3)
        attrs,scale=charts(xyz,ff,np.repeat(albedo,10))
        # The loose mineral has its own fracture-face roughness.
        blocks.append(attrs)
    return np.vstack(blocks)
def bake():
    start=time.monotonic()
    m,r=get(src);pars=state()
    rng=np.random.default_rng(73501)
    asset=dict(asset=dict(version='2.0',generator='Isla Vista course study'),scene=0,
        scenes=[dict(nodes=[0])],nodes=[dict(name='Isla Vista | Asphalt',mesh=0)],meshes=[dict(primitives=[])],
        buffers=[dict(uri='course.bin')],bufferViews=[],accessors=[],images=[],textures=[],materials=[])
    for name in ('course','split','dust'):
        k=len(asset['images'])
        for typ in ['color','mr','normal']:
            asset['textures'].append(dict(source=len(asset['images'])))
            asset['images'].append(dict(uri=name+'-'+typ+'.png'))
        asset['materials'].append(dict(name=name,pbrMetallicRoughness=dict(baseColorTexture=dict(index=k),metallicRoughnessTexture=dict(index=k+1),metallicFactor=0.,roughnessFactor=1.),normalTexture=dict(index=k+2,scale=.55 if name=='course' else .54)))
    sizes={};sed=[]
    with (out/'course.bin').open('wb') as stream:
        def record(x,index=False):
            x=np.ascontiguousarray(x,'I' if index else 'f')
            assert np.isfinite(x).all()
            v=len(asset['accessors'])
            asset['bufferViews'].append(dict(buffer=0,byteOffset=stream.tell(),byteLength=x.nbytes,target=34963 if index else 34962))
            rec=dict(bufferView=v,count=len(x),componentType=5125 if index else 5126,type='SCALAR' if index else 'VEC'+str(x.shape[1]))
            if not index:rec.update(min=x.min(0).tolist(),max=x.max(0).tolist())
            asset['accessors'].append(rec);x.tofile(stream)
            return v
        def write(a,f,typ,tag):
            for mat in np.unique(typ):
                part=f[typ==mat]
                assert part.max()<len(a)
                keep=np.flatnonzero(np.bincount(part.ravel(),minlength=len(a)))
                lut=np.zeros(len(a),'I');lut[keep]=np.arange(len(keep))
                p=a[keep]
                attrs={k:record(v) for k,v in zip(('POSITION','NORMAL','TEXCOORD_0','COLOR_0'),np.split(p,[3,6,8],axis=1))}
                asset['meshes'][0]['primitives'].append(dict(material=int(mat),indices=record(lut[part].ravel(),True),attributes=attrs,extras=dict(source=tag)))
                sizes[tag+'-'+str(mat)]=[len(keep),len(part)]
        for i,j in roads:
            tag=f'{i}-{j}';kind=1 if i==2976 else (0 if i==2973 and j<2 else 2)
            a,f=attributes(m,r,i,j)
            a[:,6:8]=a[:,[0,2]]
            if kind==1:
                t=a[f,:3].astype('d')
                side=np.unique(f[np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,1]<=.0003+np.linalg.norm(np.roll(t,1,axis=1)-t,axis=2).max(1)*.013])
                fixed=a[side].copy()
            z=modify(a,kind,*pars)
            if kind==1:
                a[side]=fixed;z[side,1]=0.
            if kind!=2:
                stock=relax(a,f,z,tag) if not kind else np.zeros(len(a),'f')
                a,f,first=shear(a,f,z)
                stock=np.pad(stock,(0,len(a)-len(stock)))
                del z
                a,f,typ,stock=facecharts(a,f,first,kind,pars[0],stock)
                sed.append(reservoirs(a,f,typ,pars[0],kind,rng,stock))
                print(tag,len(a),len(f),len(sed[-1]),round(time.monotonic()-start,2),flush=True)
            else:
                a[:,6:8]/=.98304;typ=np.zeros(len(f),'u1')
            write(a,f,typ,tag)
            del a,f,typ
        q=clasts(np.vstack(sed),rng,127000)
        if q is not None:
            write(q,np.arange(len(q),dtype='i').reshape(-1,3),np.ones(len(q)//3,dtype='u1'),'deposits')
        asset['buffers'][0]['byteLength']=stream.tell()
    (out/'course.gltf').write_text(json.dumps(asset,separators=(',',':')))
    print('done',sum(v[1] for v in sizes.values()),time.monotonic()-start,flush=True)
    (out/'sizes.json').write_text(json.dumps(sizes,indent=2))
if __name__=='__main__':bake()

