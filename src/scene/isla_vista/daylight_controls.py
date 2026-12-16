from pathlib import Path
import json,subprocess as sp,shlex
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[3]
lab=root/'renders/6570'
folder=lab/'daylight';folder.mkdir(exist_ok=True)
assert json.loads((root/'assets/isla_vista/block.gltf').read_text())['asset']['extras']['optics']==1
poses=[shlex.split(line) for line in (root/'assets/isla_vista/cameras.txt').read_text().splitlines()]
args=[root/'build-fast/cybrvybe_engine.exe',*'--scene isla-vista --realtime --daemon --dlss rr --width 1120 --height 630 --scale 1'.split()]
cmds=['scale 1','daylight 1 -1 0']
def take(pose,key,fill=17000,sun=123000,clouds=-1):
 _,*v=poses[pose]
 cmds.extend([f'daylight {fill} {sun} {clouds}','cam '+','.join(v[:3])+' '+','.join(v[3:6])+' '+v[6],f'shot static 22 {folder.as_posix()}/{key}.png'])
take(21,'Porch')
take(21,'Reduced',5100)
take(21,'Sky',17000,0)
take(21,'Sun',0)
take(3,'Clear')
take(3,'Cloudy',17000,123000,.77)
take(3,'Repeat')
take(18,'Sash')
take(19,'Drip')
take(22,'Grass')
with open(folder/'shots.log','w') as f:
 sp.run(args,cwd=root,text=True,input='\n'.join(cmds+['quit'])+'\n',stdout=f,stderr=sp.STDOUT,check=True)
log=(folder/'shots.log').read_text(errors='replace')
assert log.count('OK shot')==10 and log.count('OK daylight')==10 and log.count('ERR daylight')==1
def read(k):return np.asarray(Image.open(folder/(k+'.png')).convert('RGB'),dtype=float)
def mad(a,b):return abs(read(a)-read(b)).mean()
stats={k:float(read(k).mean())for k in ['Porch','Reduced','Sun','Sky','Clear','Cloudy','Repeat']}
for a,b in [('Porch','Reduced'),('Porch','Sky'),('Clear','Repeat'),('Clear','Cloudy')]:stats[a+' vs '+b]=mad(a,b)
print(stats)
(folder/'test.json').write_text(json.dumps(stats,indent=2))
assert stats['Clear vs Cloudy']>stats['Clear vs Repeat']*2
assert stats['Porch']>stats['Reduced']>stats['Sun'] and stats['Porch']>stats['Sky']
