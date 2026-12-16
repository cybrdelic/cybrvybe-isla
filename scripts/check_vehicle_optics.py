"""Verify exported light groups against rig signs, emission channels and UV masks."""
from pathlib import Path
import struct,json,sys,hashlib
import numpy as np

def inspect(path):
    b=path.read_bytes()
    size=struct.unpack_from('<I',b,12)[0]
    d=json.loads(b[20:20+size])
    def arr(i):
        a=d['accessors'][i]
        v=d['bufferViews'][a['bufferView']]
        n={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        off=28+size+v.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(b,{5125:'<u4',5126:'<f4'}[a['componentType']],a['count']*n,off).reshape(-1,n)
    found={}
    for node in d['nodes']:
        if not node.get('name','').startswith('Filament'):continue
        key=node['name']
        index=int(key[8:])
        mesh=d['meshes'][node['mesh']]
        assert mesh['name']==key and index not in found
        q,=mesh['primitives']
        assert d['materials'][q['material']]['name']==key
        p,n,uv=(arr(q['attributes'][i]) for i in ('POSITION','NORMAL','TEXCOORD_0'))
        assert len(p)==len(n)==len(uv)
        assert 0<=uv.min() and uv.max()<=1
        side=1 if index in (0,4,5) else -1
        assert np.all(p[:,2]*side>1.25)
        assert np.all(n[:,2]*side>0)
        np.testing.assert_allclose(np.linalg.norm(n,axis=1),1,rtol=0,atol=1e-5)
        if index>=4:assert np.all(p[:,0]*(1 if index%2==0 else -1)>.25)
        else:assert p[:,0].min()<-.25 and p[:,0].max()>.25
        t=p[arr(q['indices']).reshape(-1,3)]
        assert (np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2]*side>0).all()
        found[index]=len(t)
    assert set(found)==set(range(8))-({3} if 'willys' in path.name else set())
    print(path.name,hashlib.sha256(b).hexdigest()[:12],len(found),'channels',sum(found.values()),'facets')
if __name__=='__main__':
    files=sorted(Path('assets/isla_vista/vehicles').glob('*_rt.glb'))
    assert len(files)==4
    for file in files:inspect(file)
