"""Check the runtime asset in metres without loading the renderer."""
from pathlib import Path
import json, struct, hashlib
import numpy as np
import trimesh
root=Path(__file__).resolve().parents[1]
path=root/'assets/isla_vista/vehicles/nova80_rt.glb'
data=path.read_bytes()
assert struct.unpack_from('<4sII',data)==(b'glTF',2,len(data))
doc=json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
nodes={doc['meshes'][n['mesh']]['name']:n for n in doc['nodes'] if 'mesh' in n}
assert {'Glass_Windshield','Glass_Side','Lights_Head','Lights_Tail','Chassis_Body'}<=nodes.keys()
scene=trimesh.load_scene(path)
assert np.isfinite(scene.bounds).all()
assert abs(scene.bounds[0,1])<1e-4
assert np.allclose(scene.extents,[2.1501,1.161,4.881],atol=.001)
for i,k in enumerate(['Wheel_FL','Wheel_FR','Wheel_RL','Wheel_RR']):
    pivot=nodes[k]['translation']
    assert np.allclose(pivot,[(1 if i%2==0 else -1)*(.884 if i<2 else .877),.37,1.43 if i<2 else -1.43],atol=1e-5)
    radius=max(m.extents[1]/2 for n,m in scene.geometry.items() if n.startswith(k))
    assert abs(radius-pivot[1])<1e-4
    print(k,pivot,radius)
print('SHA256',hashlib.sha256(data).hexdigest())
print('Metres',scene.extents,'triangles',sum(len(g.faces) for g in scene.geometry.values()))
