"""Test installed vehicle shading, including a negative control without crevice data."""
import json, re, struct, sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src/scene/isla_vista'))
import vehicle_finish as vf
def check(path):
    data=path.read_bytes()
    assert struct.unpack_from('<4sII',data)==(b'glTF',2,len(data))
    size=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+size])
    count=0
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            attrs=prim['attributes']
            name=doc['materials'][prim['material']]['name']
            if 'COLOR_0' not in attrs:continue
            assert not name.startswith(('Glass_','Lights_')),name
            a=doc['accessors'][attrs['COLOR_0']]
            assert a['count']==doc['accessors'][attrs['POSITION']]['count']
            assert a['normalized'] and a['type']=='VEC4' and a['componentType']==5121
            view=doc['bufferViews'][a['bufferView']]
            rgba=np.frombuffer(data,np.uint8,a['count']*4,28+size+view['byteOffset']).reshape(-1,4)
            assert (rgba[:,3]==255).all() and rgba[:,:3].min()>=142
            count+=np.count_nonzero(rgba[:,0]<245)
    if count==0:raise ValueError('vehicle lacks cavity response')
    print(path.name,count,'shaded vertices below 245/255')
if __name__=='__main__':
    shader=(root/'shaders/gbuffer_body.glsl').read_text()
    loader=(root/'src/gameplay/vehicle_sim.cpp').read_text()
    reserved=set(map(int,re.findall(r'optTag != (\d+)u',shader)))
    assigned=set(map(int,re.findall(r'\btag\((\d+)\);',loader)))
    assert assigned=={27,28,29,30} and not assigned.intersection(reserved)
    folder=root/'assets/isla_vista/vehicles'
    for p in sorted(folder.glob('*_rt.glb')):check(p)
    old=root/'out/vehicle-look/before/supra27_rt.glb'
    if old.exists():
        try:check(old)
        except ValueError:pass
        else:raise AssertionError('unshaded baseline was accepted')
    # Independent visibility control. Probe towards and away from one boundary
    # at 15 mm. The analytical distance for direction theta is d/cos(theta).
    sc=vf.o3d.t.geometry.RaycastingScene()
    sc.add_triangles(np.array([[-2,-2,0],[2,-2,0],[0,2,0]],'f'),np.array([[0,1,2]],'uint32'))
    p=np.array([[0,0,.015],[0,0,.015]],'f')
    normals=np.array([[0,0,-1],[0,0,1]],'f')
    result=vf.cavity(sc,p,normals,16)
    u=(np.arange(16)+.5)/16
    expected=np.maximum(0,1-(.015-.0012)/(.065*np.sqrt(1-u)))**2
    # float32 origins, directions and accumulation, no sampling error here.
    np.testing.assert_allclose(result,[expected.mean(),0],rtol=0,atol=1e-6)
    print('PASS visibility, opacity, accessor counts and range',result)

