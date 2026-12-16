"""Same lens and ground-level eye for baseline, rebuild, and directional light."""
from pathlib import Path
import subprocess as sp,sys,time
root=Path(__file__).resolve().parents[3]
base=root/'renders/6570/fabric'
for key in sys.argv[1:]:
 stage=key=='stage'
 folder=base/key;folder.mkdir(exist_ok=True)
 args=[root/'build-fast/cybrvybe_engine.exe','--scene','isla-vista','--width','1440','--height','810','--scale','1','--realtime','--daemon','--dlss','rr']
 if 'west' in key:args+='--sun-dir -0.848,0.366,0.384 --sun-color 1,0.83,0.665 --sun-intensity 134000 --env-intensity 16500 --exp-comp 2.12'.split()
 commands=['scale 1']
 if key=='neutral':
  args[0]=root/'build-fast/cybrvybe_before_leaf.exe'
  args+='--contrast 1 --saturation 1'.split()
 for row in (base/'views.txt').read_text().splitlines():
  name,_,*v=row.split()
  if key in ('neutral','repeat') and name not in ('Court','Grass'):continue
  commands+=['cam '+','.join(v[:3])+' '+','.join(v[3:6])+' '+v[6],f'shot static 48 {folder.as_posix()}/{name}.png']
 now=time.perf_counter()
 with open(folder/'shots.log','w') as f:sp.run(args,input='\n'.join(commands+['quit'])+'\n',cwd=root/'renders/relief' if stage else root,text=True,stdout=f,stderr=sp.STDOUT,check=True)
 print(key,len(commands)//2,'shots',round(time.perf_counter()-now,2),'s',flush=True)
 assert (folder/'shots.log').read_text(errors='replace').count('OK shot')==len(commands)//2
