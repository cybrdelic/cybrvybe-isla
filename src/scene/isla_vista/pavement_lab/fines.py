"""Smaller, settled clasts with a local metric texture basis on every face."""
from edge_failure import *
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from mineral_hull import facets
from scipy.spatial import cKDTree
from fracture_uv import metric
from pathlib import Path
import shutil
src=work/'strata'
folder=work/'fines'
target=folder/'district/assets/isla_vista'
rng=np.random.default_rng(657011)
def reshape(a,f,sizes):
    u=f.ravel();v=np.roll(f,1,1).ravel()
    count,ids=connected_components(coo_matrix((np.ones(len(u),'u1'),(u,v)),shape=(len(a),len(a))),directed=False)
    assert count==len(sizes)
    p=a[:,:3].astype(float)
    center=np.stack([np.bincount(ids,weights=c) for c in p.T],1)/np.bincount(ids)[:,None]
    low=np.full(count,np.inf);np.minimum.at(low,ids,p[:,1])
    factor=np.clip(.88-.425*sizes/.04,.44,.86)
    flat=factor*rng.uniform(.49,.82,count)
    bottom=low+.19*(center[:,1]-low)
    # Keep the lower part embedded. The weighted blend preserves the old contact.
    center[:,1]=bottom
    p=center[ids]+(p-center[ids])*np.stack([factor,flat,factor],1)[ids]
    color=np.clip(a[:,8:11].mean(1)*.68+.16,.24,1.44)
    return p,f,sizes*factor,center,ids,color
def dust(m,buf,j,center,radii):
    pr=m['meshes'][m['nodes'][2973]['mesh']]['primitives'][j]
    def get(k,t):
        view=m['bufferViews'][m['accessors'][k]['bufferView']]
        return np.frombuffer(buf,t,count=view['byteLength']//4,offset=view['byteOffset']).reshape(-1,3)
    x=get(pr['attributes']['POSITION'],'f');f=get(pr['indices'],'I')
    z=np.load(src/f'pos{j}.npz')['delta']
    pools=[];tree=cKDTree(center[:,[0,2]])
    for ff in np.array_split(f,90):
        eligible=ff[z[ff].mean(1)<-.018]
        if not len(eligible):continue
        t=x[eligible].astype(float);h=t.mean(1);s,d=coords(h)
        close=np.minimum.reduce([abs(s-v) for v in [-60,-32,42,64,175,16,-13]])<1.32
        n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        w=np.linalg.norm(n,axis=1);n/=np.maximum(w[:,None],1.e-12)
        # Windrows of gritty fines in pockets, with far less in open traffic.
        deep=np.clip((-z[eligible].mean(1)-.018)*43,0,1)
        plume=np.clip(.41+.33*np.cos(37*s-19*d)+.27*np.sin(23*s+73*d)+.12*np.sin(172*s),0,1)
        density=(deep*plume**2)*np.where(close,5700,185)*(n[:,1]>.89)
        pick=np.repeat(np.arange(len(w)),np.floor(w*.5*density+rng.random(len(w))).astype(int))
        if not len(pick):continue
        a,b=rng.random((2,len(pick)));a=np.sqrt(a)
        loc=(t[pick]*np.c_[1-a,a*(1-b),a*b][:,:,None]).sum(1)
        dist0,ix=tree.query(loc[:,[0,2]],k=5)
        pools.append(loc[np.all(dist0>radii[ix]+.002,1)])
    loc=np.vstack(pools)
    if len(loc)>32000:loc=loc[rng.choice(len(loc),32000,replace=False)]
    near=cKDTree(loc[:,[0,2]]).query(loc[:,[0,2]],k=2)[0][:,1]
    sizes=np.minimum(rng.uniform(.00085,.004,len(loc)),near*.89)
    loc=loc[sizes>.00072];sizes=sizes[sizes>.00072]
    pts=rng.normal(size=(len(loc),8,3));pts[:,:,1]*=.65
    pts-=pts.mean(1)[:,None]
    pts*=.49*sizes[:,None,None]/np.linalg.norm(pts,axis=2).max(1)[:,None,None]
    pts[:,:,1]-=.65*pts[:,:,1].min(1)[:,None]
    f=facets(pts)
    pos=(pts+loc[:,None,:]).reshape(-1,3)
    levels=rng.uniform(.46,1.88,len(loc))
    return pos,f,sizes,np.repeat(levels,8)
def charts(p,f,val):
    # Each facet gets an orthonormal frame from its longest side. The island
    # origin is independent of the world projection, including on vertical faces.
    chunks=[];stats=[]
    for ff in np.array_split(f,max(1,len(f)//100000)):
        tri=p[ff].astype('f').astype(float)
        t=tri[:,1]-tri[:,0];b=tri[:,2]-tri[:,0]
        n=np.cross(t,b);mag=np.linalg.norm(n,axis=1)
        good=mag>1e-12
        n=n[good]/mag[good,None];t=t[good];b=b[good];tri=tri[good];ff=ff[good]
        t/=np.linalg.norm(t,axis=1)[:,None]
        across=np.cross(t,n)
        dis=tri-tri[:,:1]
        uv=np.stack(((dis*t[:,None]).sum(2),(dis*across[:,None]).sum(2)),2)
        uv=(uv+rng.uniform(.03,.97,(len(ff),1,2))).astype('f')
        _,small,big=metric(tri,uv.astype(float))
        stats.append(1/np.maximum(small,.0001))
        # Facet breaks show the cleavage of the grain. Tint toward local binder.
        rgb=val[ff,None]*np.array([1.035,1.,.945])
        chunks.append(np.column_stack([tri.reshape(-1,3),np.repeat(n,3,axis=0),uv.reshape(-1,2),rgb.reshape(-1,3)]).astype('f'))
    return np.vstack(chunks),np.percentile(np.concatenate(stats),[50,95,99,100]).tolist()
def export():
    disk=src/'district/assets/isla_vista'
    m=json.loads((disk/'block.gltf').read_text())
    buf=np.memmap(disk/'block.bin',mode='r',dtype='u1')
    parts=m['meshes'][m['nodes'][2973]['mesh']]['primitives']
    meta=json.loads((src/'mesh.json').read_text());stats=[]
    with (target/'block.bin').open('r+b') as stream:
        stream.seek(min(m['bufferViews'][m['accessors'][k]['bufferView']]['byteOffset'] for pr in parts[3:] for k in [pr['indices'],*pr['attributes'].values()]))
        for j,pr in enumerate(parts[3:]):
            cache=np.load(src/f'deposit{j}.npz')
            p,f,size,center,ids,color=reshape(cache['a'],cache['f'],cache['sizes'])
            q,g,sizes,levels=dust(m,buf,j,center,size*.5)
            a,scale=charts(np.vstack([p,q]),np.vstack([f,g+len(p)]),np.r_[color,levels])
            assert scale[2]<1.01 and np.isfinite(a).all()
            ff=np.arange(len(a),dtype='I')
            row=dict(fragments=len(size),dust=len(sizes),texture=scale,triangles=len(a)//3)
            print(row,flush=True);stats.append(row)
            np.savez(folder/f'deposit{j}.npz',sizes=np.r_[size,sizes],f=ff.reshape(-1,3))
            for k,h in zip([*[pr['attributes'][key] for key in ['POSITION','NORMAL','TEXCOORD_0','COLOR_0']],pr['indices']],[*np.split(a,[3,6,8],1),ff]):
                h=np.ascontiguousarray(h);acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
                v.update(byteOffset=stream.tell(),byteLength=h.nbytes);acc['count']=len(h)
                if h.ndim==2:acc.update(min=h.min(0).tolist(),max=h.max(0).tolist())
                h.tofile(stream)
            del a;gc.collect()
        m['buffers'][0]['byteLength']=stream.tell();stream.truncate()
    (target/'block.gltf').write_text(json.dumps(m,separators=(',',':')))
    meta.update(new=digest(target/'block.gltf'),particle_stats=stats)
    (folder/'mesh.json').write_text(json.dumps(meta,indent=2))
    for name in ['audit.json','uv0.json','uv1.json','uv2.json','Crossings.jpg']:shutil.copyfile(src/name,folder/name)
def capture():
    exe=folder/'host/cybrvybe_studio.exe'
    with (folder/'cook.log').open('w') as log:subprocess.run([exe,'--isla-cook'],cwd=folder/'district',stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1200)
    assert str(target) in (folder/'cook.log').read_text()
    import strata_checks
    strata_checks.out=folder
    shots.work=folder
    # Render the previous sequence followed by the four low shots in one run.
    from avenue_shots import shot
    shots.views.update({'Lip':shot((-31.47,.62,.19),(-32,.47,-.014),42),
                        'Base':shot((42.44,.75,.16),(42.01,.51,-.042),47),
                        'Outer':shot((175.65,5.93,.27),(175.08,6.15,-.032),42),
                        'Band':shot((18.63,3.68,1.29),(15.8,3.53,0),24)})
    shots.capture('severe',list(shots.views))
    (folder/'micro').mkdir(exist_ok=True)
    for k in ['Lip','Base','Outer','Band']:
        for ext in ['.png','.jpg']:shutil.copyfile(folder/'severe'/(k+ext),folder/'micro'/(k+ext))
    strata_checks.board()
if __name__=='__main__':
    export();capture()
