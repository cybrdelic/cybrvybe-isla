"""Drive the stock real-time recording path in one renderer session."""
import subprocess as sp,sys,shlex,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[3])
poses=[shlex.split(l)for l in Path('assets/isla_vista/cameras.txt').read_text().splitlines()]
mode=sys.argv[1] if len(sys.argv)>1 else 'show'
def cam(i):
 label,*p=poses[i]
 return 'cam '+','.join(p[:3])+' '+','.join(p[3:6])+' '+p[6]
commands=[]
w,h=1600,900
args=['--scale','0.75','--dlss','rr']
if mode=='study':
 w,h=1280,720
 args+=['--exp-comp','1.05','--sky-exposure','1.48','--sun-intensity','118000']
 commands=[cam(2),'shot static 32 renders/trial.png',cam(0),'shot static 32 renders/drive.png',cam(1),'shot static 32 renders/corner.png','dlss native','scale 1',cam(2),'shot static 32 renders/tsr.png']
elif mode=='bench':
 w,h=1280,720
 commands=[cam(0),'bench 36','bench 36','bench 36','bench 36','scene cornell','scene isla-vista',cam(1),'shot static 32 renders/return.png']
else:
 commands.append('scale 1')
 for i in range(len(poses)):
  if poses[i][0].endswith('4x3'):continue
  commands.extend([cam(i),f'shot static 40 renders/dp-{i:02d}.png'])
 commands.extend(['scale 0.75',cam(0),'shot promenade 150 renders/Del-Playa.mp4'])
commands.append('quit')
with open('renders/'+mode+'.log','w') as log:
 result=sp.run(['build-fast/cybrvybe_engine.exe','--realtime','--daemon','--scene','isla-vista','--width',str(w),'--height',str(h),*args],input='\n'.join(commands)+'\n',text=True,stdout=log,stderr=sp.STDOUT)
lines=Path('renders/'+mode+'.log').read_text(errors='replace').splitlines()
print(result.returncode, sum(l.startswith('OK shot')for l in lines),'shots')
print('\n'.join(l[:170] for l in lines if l.startswith(('ERR','READY','OK scene')) or 'ERROR' in l)[:550])
assert result.returncode==0 and sum(l.startswith('OK shot')for l in lines)==sum(l.startswith('shot ')for l in commands)
