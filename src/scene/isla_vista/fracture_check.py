"""Check installed, expanded triangles, not the in-memory bake."""
from fracture_uv import get,read,work,stage,live,manifest,digest,np,json
def validate():
    g,r=get(stage)
    old=read(work/'desktop','block.gltf')
    assert digest(stage/'block.gltf')==digest(live/'block.gltf')==digest(work/'block.gltf')
    assert digest(work/'desktop'/'block.gltf')==read(work,'before.json')['scene']
    assert (stage/'block.bin').stat().st_size==(live/'block.bin').stat().st_size==g['buffers'][0]['byteLength']
    assert g['materials']==old['materials'] and g['nodes']==old['nodes']
    node=g['nodes'][2973]['mesh']
    assert all(a==b for i,(a,b) in enumerate(zip(old['meshes'],g['meshes'])) if i!=node)
    totals=[]
    for j,(a,b) in enumerate(zip(old['meshes'][node]['primitives'],g['meshes'][node]['primitives'])):
        f,t=[r(p['indices']).reshape(-1,3) for p in [a,b]]
        assert f.shape==t.shape and a['material']==b['material']
        mask=np.zeros(len(f),bool);mask[np.load(work/f'faces-{j}.npy')]=True
        for key in a['attributes']:
            uv=key=='TEXCOORD_0'
            v,u=[r(p['attributes'][key]).reshape(-1,2 if uv else 3) for p in [a,b]]
            assert t.max()<len(u) and np.isfinite(u).all()
            for k in range(0,len(f),100000):
                sl=slice(k,k+100000)
                m=v[f[sl]];n=u[t[sl]]
                if uv:
                    assert np.array_equal(m[~mask[sl]],n[~mask[sl]])
                    d=n[:,1:].astype(float)-n[:,:1]
                    assert (d[:,0,0]*d[:,1,1]<d[:,0,1]*d[:,1,0]).all()
                else:assert np.array_equal(m,n),key
        totals.append([len(f),int(mask.sum())])
    print('Checked all corner attributes, no texture inversions',totals,flush=True)
    (work/'checked.json').write_text(json.dumps(totals))
if __name__=='__main__':validate()
