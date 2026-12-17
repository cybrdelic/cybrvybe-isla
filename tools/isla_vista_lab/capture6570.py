from pathlib import Path
import subprocess as sp,sys
root=Path(__file__).resolve().parents[3]
out=root/'renders/6570'
for k in sys.argv[1:]:
 stage,_,mode=k.partition(':')
 cwd=root if stage in ('before','after','live') else root/'renders'/stage
 target=out/('relief' if stage=='live' else stage);target.mkdir(exist_ok=True)
 args=[root/'build-fast/cybrvybe_engine.exe','--scene','isla-vista','--cam-preset','17','--width','1120','--height','840','--scale','1']
 file=target/(mode+'.png')
 if mode.startswith('grade') or mode=='light':
  if mode!='grade1':args+='--sun-dir 0.286,0.795,0.535 --sun-color 1,0.954,0.869 --sun-intensity 123000 --env-intensity 15900'.split()
  if mode!='light':args+='--contrast 1.155 --saturation 1.32 --exp-comp 2.22'.split()
 if mode.startswith('ref'):
  args+=['--headless','--reference','--samples',mode[3:],'--render-frame',file]
  commands=''
 else:
  args+=['--realtime','--daemon','--dlss','rr']
  if mode in ('albedo','normals','depth','raw'):args+=['--debug-view',dict(albedo='1',normals='2',depth='3',raw='6')[mode]]
  commands=f'scale 1\nshot static 64 {file.as_posix()}\nquit\n'
 with open(target/(mode+'.log'),'w') as log:
  sp.run(args,input=commands,cwd=cwd,text=True,stdout=log,stderr=sp.STDOUT,check=True)
 assert file.stat().st_size>3000
 print(k,file.stat().st_size,flush=True)
