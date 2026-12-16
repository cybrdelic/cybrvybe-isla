"""Offline screen for overlapping instance bounds in the cooked street. No device or scene writes."""
import json
from pathlib import Path
import struct
import numpy as np

base=Path(__file__).resolve().parents[1]
pack=base/'renders/6570/growth/assets/isla_vista/block.gltf.authored.aether'
dest=base/'out/gi-audit'

def readpack():
    with pack.open('rb') as f:
        def take(fmt):
            return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))
        def name():
            n,=take('I')
            assert n<1<<20
            return f.read(n).decode(errors='replace')
        hdr=take('8sIIQq4f4I6f')
        assert hdr[:3]==(b'AETHPACK',1,1) and hdr[5:9]==(0.,0.,0.,1.)
        tex,mat,mesh,ent=hdr[9:13]
        for _ in range(tex):
            name()
            f.seek(take('IIIBBQ')[-1],1)
        mats=[(name(),take('76xf64x')[0]) for _ in range(mat)]
        shapes=[]
        for _ in range(mesh):
            label=name()
            dyn,alpha,*bounds,nv,ni=take('BB6fII')
            assert ni%3==0 and nv<50_000_000
            shapes.append((label,dyn,alpha,bounds,ni//3,f.tell(),nv))
            f.seek(64*nv+4*ni,1)
        entities=[take('40x16f4I') for _ in range(ent)]
        assert not f.read(1)
    world=np.array([e[:16] for e in entities]).reshape(-1,4,4).transpose(0,2,1)
    assert np.allclose(world[:,3,:],[0,0,0,1])
    info=np.array([e[16:] for e in entities])
    mid,matid,shadow,flags=info.T
    bbox=np.array([s[3] for s in shapes])[mid]
    center=(bbox[:,:3]+bbox[:,3:])*.5
    half=(bbox[:,3:]-bbox[:,:3])*.5
    assert (half>=0).all()
    rotation=world[:,:3,:3]
    c=(rotation@center[...,None])[...,0]+world[:,:3,3]
    h=(np.abs(rotation)@half[...,None])[...,0]
    # Independently transform every corner to validate the extent formula.
    for bits in range(8):
        sign=[1 if bits&(1<<i) else -1 for i in range(3)]
        corner=(rotation@(center+sign*half)[...,None])[...,0]+world[:,:3,3]
        assert (np.abs(corner-c)<=h+1e-9).all()
    visible=(flags&1)>0
    non_glass=np.array([m[1] for m in mats])[matid]<=.70
    masks={'primary':visible&((flags&2)==0),'diffuse':visible&non_glass&((flags&4)==0),
           'shadow':visible&non_glass&(shadow!=0)}
    return shapes,mid,c-h,c+h,masks,world,mats,matid


def partitions(shapes,mid,world,ids):
    # Keep triangle identity and every vertex, vary only the enclosing bounds.
    tests={s:[] for s in (0,32,16,8)}
    detail=[]
    with pack.open('rb') as f:
        for idx in ids:
            label,dyn,alpha,bounds,nt,offset,nv=shapes[mid[idx]]
            assert not dyn and 0<nt<=2_000_000
            f.seek(offset)
            xyz=np.fromfile(f,'<f4',nv*16).reshape(-1,16)[:,:3]
            tri=np.fromfile(f,'<u4',nt*3).reshape(-1,3)
            v=xyz.astype(float)@world[idx,:3,:3].T+world[idx,:3,3]
            center=v[tri].mean(axis=1)
            # Check the pack bounds against the actual indexed vertices.
            assert (xyz[tri].min((0,1))>=np.array(bounds[:3])-1.e-5).all()
            assert (xyz[tri].max((0,1))<=np.array(bounds[3:])+1.e-5).all()
            detail.append(dict(entity=int(idx),mesh=int(mid[idx]),label=label,triangles=nt,
                               extent=np.round(np.ptp(v[tri].reshape(-1,3),axis=0),3).tolist()))
            for tile in tests:
                cell=np.floor(center[:,[0,2]]/tile).astype(int) if tile else np.zeros((nt,2),int)
                order=np.lexsort(cell.T)
                starts=np.r_[0,1+np.where((np.diff(cell[order],axis=0)!=0).any(1))[0]]
                vertices=v[tri[order]]
                lo=np.minimum.reduceat(vertices.min(1),starts,axis=0)
                hi=np.maximum.reduceat(vertices.max(1),starts,axis=0)
                count=np.diff(np.r_[starts,nt])
                assert np.array_equal(np.sort(order),np.arange(nt)) and count.sum()==nt
                assert (vertices>=np.repeat(lo,count,axis=0)[:,None,:]).all()
                assert (vertices<=np.repeat(hi,count,axis=0)[:,None,:]).all()
                tests[tile].append(np.hstack((lo,hi)))
    return {k:np.vstack(v) for k,v in tests.items()},detail

def main():
    shapes,mid,lo,hi,masks,world,*_=readpack()
    meta=dict(meshes=len(shapes),instances=len(mid),triangles=sum(x[4] for x in shapes),
              alpha=sum(x[4] for x in shapes if x[2]),masks={k:int(v.sum()) for k,v in masks.items()})
    meta['diffuse_alpha_instances']=int(np.count_nonzero(masks['diffuse'] & np.array([s[2] for s in shapes])[mid].astype(bool)))
    print(meta)
    origin=np.array([88.94,2.17,31.61])
    forward=np.array([90.4,2.85,19.75])-origin
    forward/=np.linalg.norm(forward)
    side=np.cross(forward,[0,1,0])
    side/=np.linalg.norm(side)
    up=np.cross(side,forward)
    y,x=np.mgrid[0:48,0:64]
    directions=forward+((x.reshape(-1,1)-31.5)*side+(23.5-y.reshape(-1,1))*up)*(20.25/(48*19.15))
    directions/=np.linalg.norm(directions,axis=1,keepdims=True)
    # Deterministic directions spanning the sphere, for locality probes only.
    i=np.arange(2048)+.5
    phi=i*2.399963229728653
    z=1.-i/1024
    r=np.sqrt(1-z*z)
    sphere=np.stack((r*np.cos(phi),z,r*np.sin(phi)),1)
    assert np.all(np.abs(sphere)>1.e-12)
    samples=[('camera',origin,directions,'primary',20),
             ('approach',[90.312,1.9292,24.4096],sphere,'diffuse',5),
             ('wall',[92.17,1.5074,17.2748],sphere,'diffuse',5)]
    common=masks['diffuse'] & masks['primary']
    for _,o,*_ in samples:
        common &= (lo<=o).all(1)&(hi>=o).all(1)
    parts,meta['always']=partitions(shapes,mid,world,np.flatnonzero(common))
    for label,o,d,kind,dist in samples:
        o=np.array(o)
        ix=np.where(masks[kind]&(lo<=o+dist).all(1)&(hi>=o-dist).all(1))[0]
        mins=lo[ix]-o
        maxs=hi[ix]-o
        def test(ds,mins=mins,maxs=maxs):
            starts=np.zeros((len(ds),len(mins)))
            ends=np.full_like(starts,float(dist))
            for k in range(3):
                a=mins[None,:,k]/ds[:,None,k]
                b=maxs[None,:,k]/ds[:,None,k]
                starts=np.maximum(starts,np.minimum(a,b))
                ends=np.minimum(ends,np.maximum(a,b))
            return starts<=ends
        blocks=[test(d[j:j+32]) for j in range(0,len(d),32)]
        hits=np.vstack(blocks)
        # Reference slab clip using a scalar ray and an explicit interval.
        for k in (0,len(d)//3,len(d)-1):
            def ref(i):
                a,b=0.,dist
                for j in range(3):
                    v,w=sorted([mins[i,j]/d[k,j],maxs[i,j]/d[k,j]])
                    a,b=max(v,a),min(w,b)
                return a<=b
            assert np.array_equal([ref(i) for i in range(len(ix))],hits[k])
        overlap=hits.sum(1)
        freq=hits.mean(0)
        top=[(int(ix[j]),int(mid[ix[j]]),shapes[mid[ix[j]]][0],shapes[mid[ix[j]]][4],round(float(freq[j]),4))
             for j in np.argsort(-freq)[:24]]
        quant=[float(x) for x in np.percentile(overlap,[0,50,95,100])]
        inside=ix[(mins<=0).all(1)&(maxs>=0).all(1)]
        meta[label]=dict(bounds_min_med_p95_max=quant,inside=len(inside),rays=len(d),length=dist,top=top)
        trials={}
        for tile,b in parts.items():
            accepted=np.concatenate([test(d[j:j+32],b[:,:3]-o,b[:,3:]-o).sum(1) for j in range(0,len(d),32)])
            trials[tile]=dict(bounds=len(b),mean=round(float(accepted.mean()),4),
                              p95=float(np.percentile(accepted,95)),maximum=int(accepted.max()))
        meta[label]['trials']=trials
        print(label,quant,'inside',len(inside),trials)
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'overlap.json').write_text(json.dumps(meta,indent=2))

if __name__=='__main__':
    main()
