from edge_failure import *
from road_survey import axes
from profile6570 import local
def audit():
    meta=json.loads((out/'mesh.json').read_text())
    model=json.loads((dest/'block.gltf').read_text())
    prior=json.loads((dist/'block.gltf').read_text())
    assert digest(dest/'block.gltf')==meta['new']
    assert model['nodes']==prior['nodes'] and model['materials']==prior['materials']
    buf=np.memmap(dest/'block.bin',mode='r',dtype='u1')
    def fetch(i):
        a=model['accessors'][i];v=model['bufferViews'][a['bufferView']]
        return np.frombuffer(buf,'I' if a['type']=='SCALAR' else 'f',count=v['byteLength']//4,offset=v['byteOffset']).reshape(-1,3)
    regions=list(zones)
    if variant=='strata':
        regions.extend((c,0,length,width,0,0) for c,length,*_ in strata.bands)
    surf=np.zeros((len(regions),4))
    lane=np.zeros((6,8))
    total=0;flips=0;outside=0;bound=0
    node=model['nodes'][2973]
    for j,pr in enumerate(model['meshes'][node['mesh']]['primitives']):
        p=fetch(pr['attributes']['POSITION']);f=fetch(pr['indices'])
        n=fetch(pr['attributes']['NORMAL']);col=fetch(pr['attributes']['COLOR_0'])
        assert np.isfinite(p).all() and np.isfinite(n).all() and np.isfinite(col).all() and f.max()<len(p)
        if j>=3:
            assert np.array_equal(p,np.load(out/f'deposit{j-3}.npz')['a'][:,:3])
            continue
        t=np.load(out/f'pos{j}.npz');s,d,z=t['s'],t['d'],t['delta']
        # Double precision inverse of the street basis from the original map.
        u,v,_=axes(local(node,p[::13]))
        bound=max(bound,float(abs(s[::13]-u).max()),float(abs(d[::13]-v+cross(u)).max()))
        assert bound<.00005
        outside+=int(np.count_nonzero(z[(d<.034)|(d>width-.034)]))
        for ff in np.array_split(f,60):
            a,b,c=p[ff].astype(float).transpose(1,0,2)
            area=np.cross(b-a,c-a)[:,1]*.5
            flips+=int(np.sum(area< -1e-10))
            move=z[ff].mean(1)
            sel=abs(move)>.0001
            if not sel.any():continue
            x=s[ff[sel]].mean(1);y=d[ff[sel]].mean(1)
            total+=area[sel].sum()
            labeled=np.zeros(len(x),bool)
            if variant=='strata':
                for h,(st,ln,*_) in enumerate(strata.bands):
                    use=(abs(x-st)<ln*.5)&(move[sel]<-.005)
                    lane[h]+=np.histogram(y[use],np.linspace(0,width,9),weights=area[sel][use])[0]
            for i,(st,other,ln,span,_,__) in enumerate(regions):
                use=(abs(x-st)<ln*.5+.1)&((width-y if other else y)<span+.1)
                use&=~labeled
                labeled|=use
                delta=move[sel][use]
                if not len(delta):continue
                weight=area[sel][use]
                surf[i,:3]+=[weight.sum(),weight[delta<-.02].sum(),weight[delta<-.05].sum()]
                surf[i,3]=max(surf[i,3],-delta.min()*1000)
            assert np.all(labeled)
    proof=dict(total=total,over20=surf[:,1].sum(),over50=surf[:,2].sum(),by_zone=surf.tolist(),flips=flips,offedge=outside,max_err=bound)
    if variant=='strata':proof['cross_lane_m2']=lane.tolist()
    (out/'audit.json').write_text(json.dumps(proof,indent=2))
    print(round(total,2),surf[:,:3].sum(0).round(2),flips,outside,bound,flush=True)
    assert not flips and not outside and surf[:,0].min()>0
if __name__=='__main__':audit()

