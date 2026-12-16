"""Matched real-time test. Render the exact same subset, without changing global Studio options."""
import subprocess as sp,sys,shlex,json,shutil
from pathlib import Path
from PIL import Image
import numpy as np
engine=Path(__file__).resolve().parents[3]
new=engine
base=engine/'renders/scalar'
assets=Path('assets/isla_vista')
poses=[shlex.split(l) for l in (new/'assets/isla_vista/cameras.txt').read_text().splitlines()]
output=engine/'renders/matching';output.mkdir(exist_ok=True)
def cam(j):
 _,*v=poses[j];return 'cam '+','.join(v[:3])+' '+','.join(v[3:6])+' '+v[6]
modes={'base':base,'new':new}
for k in sys.argv[1:] or ['base','new']:
 folder=modes[k]
 if k=='base':
  # Use the same effective mean per material. Keep all other image indices and UVs.
  dest=folder/assets
  dest.mkdir(parents=True,exist_ok=True)
  shutil.copytree(new/assets/'maps',dest/'maps',dirs_exist_ok=True)
  for item in ('block.bin','cameras.txt','interior.txt'):
   shutil.copyfile(new/assets/item,dest/item)
  scene=json.loads((new/assets/'block.gltf').read_text())
  means={}
  for mat in scene['materials']:
   p=mat['pbrMetallicRoughness']
   idx=p.pop('metallicRoughnessTexture')['index']
   uri=scene['images'][scene['textures'][idx]['source']]['uri']
   if uri not in means:
    with Image.open(dest/uri) as im:means[uri]=float(np.mean(im.convert('RGB').getchannel('G')))/255
   p['roughnessFactor']*=means[uri]
  (dest/'block.gltf').write_text(json.dumps(scene,separators=(',',':')))
 commands=['scale 0.67',cam(0)]+['bench 36']*4+['scale 1']
 for j in (0,3,13,14,15,16):
  commands.extend([cam(j),f'shot static 42 {output.relative_to(engine).as_posix() if k=="new" else "../matching"}/{k}{j}.png'])
 commands+=['quit']
 with (output/(k+'.log')).open('w')as log:
  sp.run([engine/'build-fast/cybrvybe_engine.exe','--scene','isla-vista','--daemon','--realtime','--width','1280','--height','720','--dlss','rr'],input='\n'.join(commands)+'\n',text=True,cwd=folder,stdout=log,stderr=sp.STDOUT,check=True)
 t=(output/(k+'.log')).read_text(errors='replace')
 assert 'ERROR' not in t and t.count('OK shot')==6 and 'DLAA' in t
 print(k,[l[:137]for l in t.splitlines()if 'Loaded showcase' in l])
 for j in (0,3,13,14,15,16):
  im=Image.open(output/f'{k}{j}.png')
  assert im.size==(1280,720) and np.asarray(im.convert('L')).std()>10
