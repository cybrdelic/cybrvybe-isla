import json,subprocess as sp
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parents[3]
pack=root/'renders/6570/weather/assets/isla_vista'
out=root/'renders/6570/weather/coast/leaf'
out.mkdir(exist_ok=True,parents=True)
g=json.loads((pack/'block.gltf').read_text())
def array(idx):
    a=g['accessors'][idx]
    b=g['bufferViews'][a['bufferView']]
    dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
    return np.memmap(pack/g['buffers'][b['buffer']]['uri'],dtype,'r',offset=a.get('byteOffset',0)+b.get('byteOffset',0),shape=(a['count'],3 if a['type']=='VEC3' else 1))
crowns=[m for m in g['meshes'] if m['name'].startswith('6570 / ') and m['name'].endswith(' crown')]
for m in crowns:
    p=m['primitives'][0]
    faces=array(p['indices']).reshape(-1,3)
    assert ((faces//85)==(faces[:,:1]//85)).all()
m=max(crowns,key=lambda m:g['accessors'][m['primitives'][0]['attributes']['POSITION']]['count'])
p=m['primitives'][0]
v=array(p['attributes']['POSITION'])
n=len(v)//23
v[:n].tofile(out/'leaf.bin')
ninja=(root/'build-fast/build.ninja').read_text()
includes=next(l.split(' = ',1)[1] for l in ninja.split('module.cpp.obj: CXX_COMPILER__aether_core',1)[1].splitlines() if l.strip().startswith('INCLUDES ='))
flags='/std:c++20 /EHsc /O2 /DNOMINMAX /DGLM_ENABLE_EXPERIMENTAL /DGLM_FORCE_RADIANS /DGLM_FORCE_DEPTH_ZERO_TO_ONE'
cmd=r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul && cl /nologo '+flags+' '+includes+' "'+str(root/'tests/coast_leaves.cpp')+'"'
with (out/'compile.log').open('w') as f:sp.run(cmd,cwd=out,shell=True,stdout=f,stderr=sp.STDOUT,check=True)
r=sp.run([out/'coast_leaves.exe'],cwd=out,capture_output=True,text=True)
print(r.stdout,r.returncode)
(out/'metrics.txt').write_text(r.stdout)
r.check_returncode()
a=np.fromfile(out/'leaf.bin',dtype='<f4').reshape(-1,17,5,3)
b=np.fromfile(out/'bent.bin',dtype='<f4').reshape(a.shape)
sheet=Image.new('RGB',(1300,780),'#162029')
draw=ImageDraw.Draw(sheet)
for j,axes in enumerate([[0,2],[0,1]]):
    lo=a[...,axes].reshape(-1,2).min(0)
    hi=a[...,axes].reshape(-1,2).max(0)
    scale=min(600/(hi[0]-lo[0]),330/(hi[1]-lo[1]))
    for i,mesh in enumerate([a,b]):
        xy=(mesh[...,axes]-(lo+hi)/2)*[scale,-scale]+[325+650*i,195+390*j]
        for blade in xy:
            for k in range(16):
                draw.polygon([tuple(q) for q in (blade[k,0],blade[k+1,0],blade[k+1,4],blade[k,4])],fill='#cbd0d3')
            draw.line([tuple(q) for q in blade[:,2]],fill='#758797')
        draw.text((18+650*i,12+390*j),('Rest' if i==0 else 'Breeze')+('  /  plan' if not j else '  /  elevation'))
sheet.save(out/'profile.png')
