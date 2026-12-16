"""Metric UV charts for torn wearing course. Does not move geometry or change materials."""
from pathlib import Path
import numpy as np
from numba import njit
from front_install import ROOT, stage, live, lab, digest, read, manifest, exclusive
from profile6570 import get
import json,sys,time
from ready_pour import remaining
work=lab/'fracture-uv'
work.mkdir(exist_ok=True)
def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-18)

def metric(p,uv):
    # Texture cycles per real metre along the two principal tangent directions.
    a=p[:,1]-p[:,0]; b=p[:,2]-p[:,0]
    cross=np.cross(a,b); normal=unit(cross)
    u=uv[:,1]-uv[:,0]; v=uv[:,2]-uv[:,0]
    x=unit(a); y=np.cross(normal,x)
    dx=u/np.linalg.norm(a,axis=1,keepdims=True)
    dy=(v-dx*(b*x).sum(1,keepdims=True))/(b*y).sum(1,keepdims=True)
    l=np.hypot(dx[:,0]+dy[:,1],dx[:,1]-dy[:,0])
    r=np.hypot(dx[:,0]-dy[:,1],dx[:,1]+dy[:,0])
    # Ordered edges on the road face have negative UV winding (X,Z plane).
    return normal,(r-l)*.5,(l+r)*.5

@njit(cache=True)
def grow(adj,normals,order):
    # Flood only across shared edges. Bounding each normal to a 22 degree
    # cone around a fixed axis bounds the inverse projection by 1/.93.
    labels=np.full(len(adj),-1,np.int32)
    seeds=np.empty(len(adj),np.int32)
    queue=np.empty(len(adj),np.int32)
    k=0
    for root in order:
        if labels[root]>=0:continue
        seeds[k]=root
        labels[root]=k
        queue[0]=root
        head=0;tail=1
        while head<tail:
            a=queue[head];head+=1
            for b in adj[a]:
                if b<0 or labels[b]>=0:continue
                dp=0.
                for j in range(3):dp+=normals[root,j]*normals[b,j]
                if dp<.93:continue
                labels[b]=k
                queue[tail]=b;tail+=1
        k+=1
    return labels,seeds[:k]

def charts(f,n,area,nvert):
    sides=np.stack((f,np.roll(f,-1,axis=1)),axis=2).reshape(-1,2).astype('i8')
    key=sides.min(1)*nvert+sides.max(1)
    order=np.argsort(key)
    pairs=np.flatnonzero(np.diff(key[order])==0)
    a=order[pairs];b=order[pairs+1]
    adj=np.full(len(key),-1,'i4')
    adj[a]=b//3; adj[b]=a//3
    return grow(adj.reshape(-1,3),n,np.argsort(-area))

def project(p,n):
    # Shortest rotation of chart normal to +Y followed by horizontal projection.
    # Applied to positions relative to a local origin to retain precision.
    q=n[:,[0,2]]
    plan=p[:,[0,2]]
    return plan-q*(p[:,1:2]+(plan*q).sum(1,keepdims=True)/(1+n[:,1:2]))

def unwrap(x,u,f,j):
    chosen=[]; normals=[];areas=[]
    for start in range(0,len(f),120000):
        part=f[start:start+120000];p=x[part].astype(float)
        n,small,big=metric(p,u[part].astype(float))
        # Include the lips and distorted parts of the recessed bed. Keep the
        # existing texture coordinates on the intact road outside the fracture.
        steep=n[:,1]<.84
        bent=(small<.62)|(big>1.60)
        bed=(p[:,:,1].mean(1)<-.486) if j else False
        active=steep|(small<=0)|(((n[:,1]<.955)|bed)&bent)
        chosen.append(np.flatnonzero(active)+start)
        normals.append(n[active])
        tri=p[active]
        areas.append(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1))
    ids=np.concatenate(chosen);n=np.vstack(normals); area=np.concatenate(areas)
    assert len(ids) and (n[:,1]>0).all()
    sub=f[ids]
    group,seeds=charts(sub,n,area,len(x))
    # Duplicate only attribute records required by a chart seam. The original
    # indexed positions remain bit-identical, even at material boundaries.
    keys,idx=np.unique(group[:,None].astype('i8')*len(x)+sub,return_inverse=True)
    label,source=np.divmod(keys,len(x))
    ref=sub[seeds,0][label]
    axis=n[seeds[label]]
    flat=project(x[source].astype(float)-x[ref],axis)
    t=.17665 if j else 0.
    rot=np.array([[1,-t],[t,1]])/np.hypot(1,t)
    # Least-squares translation keeps the chart as close as possible to the
    # original aggregate phase. Integer offsets are immaterial for repeat maps.
    q=flat@rot
    offsets=u[source]-q
    mean=np.column_stack([np.bincount(label,weights=c) for c in offsets.T])/np.bincount(label)[:,None]
    uv=(q+mean[label]).astype('f')
    # Retain all old vertices that are still in use, and only those.
    other=np.ones(len(f),bool);other[ids]=False
    keep=np.flatnonzero(np.bincount(f[other].ravel(),minlength=len(x)))
    lookup=np.zeros(len(x),'I');lookup[keep]=np.arange(len(keep))
    remap=lookup[f];remap[ids]=idx.reshape(-1,3)+len(keep)
    origin=np.r_[keep,source]
    out=np.vstack((u[keep],uv))
    assert np.array_equal(origin[remap],f)
    assert np.array_equal(out[:len(keep)],u[keep])
    print(j,len(ids),'faces',len(seeds),'charts',len(origin)-len(x),'extra records',flush=True)
    return origin,out,remap,ids,len(seeds)

def verify(x,u,f,out,ix,ids,j):
    # Independent SVD using the two 3D surface derivatives with respect
    # to actual stored UVs. Test the matched baseline, flat projection and charts.
    rows=[];steep=[];bad=[0,0,0]
    for start in range(0,len(ids),60000):
        selected=ids[start:start+60000]
        v=f[selected];p=x[v].astype(float)
        dp=p[:,1:]-p[:,:1];n=unit(np.cross(dp[:,0],dp[:,1]))
        steep.append(n[:,1]<.6)
        values=[]
        for k,a in enumerate((u[v].astype(float),p[:,:,[0,2]],out[ix[selected]].astype(float))):
            du=a[:,1:]-a[:,:1]
            det=np.linalg.det(du)
            bad[k]+=int((det>=0).sum())
            inv=np.linalg.pinv(du)
            s=np.linalg.svd(inv@dp,compute_uv=False)
            if k==2:
                assert (det<0).all() and s.min()>.99 and s.max()<1.09,(j,s.min(),s.max())
            values.append(s[:,0])
        rows.append(np.stack(values,axis=1))
    v=np.vstack(rows);s=np.concatenate(steep)
    def stats(a):
        return np.round(np.percentile(a,[50,95,99],axis=0).T,4).tolist() if len(a) else None
    return dict(changed=len(ids),wrongWinding=bad,all=stats(v),steepCount=int(s.sum()),steep=stats(v[s]))

def bake():
    g,r=get(stage)
    prev=digest(stage/'block.gltf')
    assert prev==read(work,'before.json')['scene']==digest(live/'block.gltf')
    offset=g['buffers'][0]['byteLength']
    assert offset==(stage/'block.bin').stat().st_size
    info=read(stage,'export.json')
    measures={}
    with (work/'uv.bin').open('wb') as stream:
        def write(a):
            index=a.ndim==1
            a=np.ascontiguousarray(a,'<u4' if index else '<f4')
            assert len(a)>0 and np.isfinite(a).all()
            v=len(g['bufferViews'])
            g['bufferViews'].append(dict(buffer=0,byteOffset=offset+stream.tell(),byteLength=a.nbytes,target=34963 if index else 34962))
            rec=dict(bufferView=v,count=len(a),componentType=5125 if index else 5126,type='SCALAR' if index else 'VEC'+str(a.shape[1]))
            if not index:rec.update(min=a.min(0).tolist(),max=a.max(0).tolist())
            a.tofile(stream);g['accessors'].append(rec)
            return len(g['accessors'])-1
        for j,p in enumerate(g['meshes'][g['nodes'][2973]['mesh']]['primitives']):
            attr=p['attributes']
            assert g['materials'][p['material']]['name']==['Chip seal','6570 asphalt','6570 repair'][j]
            x=r(attr['POSITION']).reshape(-1,3);u=r(attr['TEXCOORD_0']).reshape(-1,2)
            f=r(p['indices']).reshape(-1,3)
            origin,out,ix,ids,count=unwrap(x,u,f,j)
            res=verify(x,u,f,out,ix,ids,j)
            res.update(charts=count,extraRecords=len(origin)-len(x))
            measures[j]=res;print(res,flush=True)
            for key,old in list(attr.items()):
                attr[key]=write(out if key=='TEXCOORD_0' else r(old).reshape(len(x),-1)[origin])
            p['indices']=write(ix.ravel())
            np.save(work/f'faces-{j}.npy',ids)
        info['bytes']=g['buffers'][0]['byteLength']=offset+stream.tell()
    assert max(v['byteOffset']+v['byteLength'] for v in g['bufferViews'])==offset+(work/'uv.bin').stat().st_size==info['bytes']
    for k,obj in [('block.gltf',g),('export.json',info),('response.json',dict(scene=prev,offset=offset)),('metrics.json',measures)]:
        (work/k).write_text(json.dumps(obj,separators=(',',':') if k=='block.gltf' else None,indent=None if k=='block.gltf' else 2))
    (work/'finishes.json').write_bytes((stage/'finishes.json').read_bytes())
if __name__=='__main__':
    if '--publish' in sys.argv:
        from pavement_restore import publish
        from studio_queue import reserve,GPU,PUBLISH
        while remaining()<7.3:time.sleep(3)
        with reserve(ROOT/'build-fast',[PUBLISH,GPU],label='Asphalt texture coordinates'),exclusive(ROOT/'build-fast/publish-assets.lock'):
            publish(work,'uv.bin')
    else:bake()
