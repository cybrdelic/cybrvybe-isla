"""CPU-only clay views and pivot checks for the current driving assets."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import trimesh

root = Path(__file__).resolve().parents[1]
assets = root / 'assets/isla_vista/vehicles'
sheet = Image.new('RGB', (1500, 990), '#e3e5e9')
draw = ImageDraw.Draw(sheet)
for row, (name, spec) in enumerate(json.loads((assets/'vehicles_rig.json').read_text()).items()):
    scene = trimesh.load_scene(assets / (name+'.glb'))
    for wheel, info in spec['wheels'].items():
        nodes = [n for n in scene.graph.nodes_geometry if n.startswith(wheel)]
        assert nodes, (name,wheel)
        for node in nodes:
            matrix, geom = scene.graph[node]
            assert np.linalg.norm(matrix[:3,3]-info['pivot']) < .001, (name,node,matrix[:3,3])
    mesh = scene.to_geometry()
    assert np.isfinite(mesh.vertices).all() and len(mesh.faces)==spec['tris']
    print(name,len(mesh.faces),'triangles, all wheel pivots within 1 mm',flush=True)
    xyz = mesh.vertices - mesh.bounds.mean(axis=0)
    for col,(yaw,elev) in enumerate([(90,0),(37,17),(-141,24)]):
        rot = trimesh.transformations.euler_matrix(*np.radians([elev,yaw,0]), axes='rxyz')[:3,:3]
        pos = xyz @ rot.T
        scale = min(470/np.ptp(pos[:,0]),285/np.ptp(pos[:,1]))
        pixels = np.rint(pos[:,:2]*[scale,-scale]+[250+500*col,168+330*row]).astype(int)
        normals = mesh.face_normals @ rot.T
        light = np.clip(103 + normals @ [-39,89,48],35,230).astype(int)
        depth = pos[mesh.faces,2].mean(axis=1)
        for i in depth.argsort():
            if normals[i,2] <= 0: continue
            v = int(light[i])
            draw.polygon(pixels[mesh.faces[i]].reshape(-1).tolist(),(v,v+3,v+6))
    draw.text((12,330*row+8),name,fill='#252932')
sheet.save(root/'out/resume-clay.png')
