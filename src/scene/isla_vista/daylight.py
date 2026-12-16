"""Matched scene tests under controlled daylight."""
from pathlib import Path
import shlex, subprocess, sys
root=Path(__file__).resolve().parents[3]
poses=[shlex.split(l)for l in (root/'assets/isla_vista/cameras.txt').read_text().splitlines()]
settings = {
 'coast': ['--env-map',str(root/'renders/relief/assets/isla_vista/maps/coastal.hdr'),*'--env-intensity 19100 --env-rot 0 --sun-dir -0.497,0.63,0.605 --sun-intensity 123000 --sun-color 1,0.936,0.84 --exp-comp 2.02'.split()],
 'clear':'--env-intensity 0 --sun-dir -0.50,0.63,0.59 --sun-intensity 117000 --sun-color 1,0.92,0.805 --sky-exposure 1.18 --exp-comp 2.02'.split(),
 'south':'--env-intensity 15400 --env-rot -149 --sun-dir -0.497,0.63,0.605 --sun-intensity 123000 --sun-color 1,0.936,0.84 --exp-comp 2.02'.split(),
 'noon':[],
 'west':'--env-intensity 25000 --env-rot -126 --sun-dir -0.858,0.416,0.302 --sun-intensity 108000 --sun-color 1,0.812,0.628 --sky-exposure 1.12 --exp-comp 1.91'.split(),
 'rake':'--env-intensity 26200 --env-rot -127 --sun-dir -0.848,0.366,0.384 --sun-intensity 134000 --sun-color 1,0.83,0.665 --sky-exposure 1.25 --exp-comp 1.85'.split(),
}
for key in sys.argv[1:]:
 mode,_,scene=key.partition('+')
 cwd=root/'renders'/scene if scene else root
 out=root/'renders'/('light-'+key);out.mkdir(exist_ok=True)
 commands=['scale 1']
 for j in [0,2,1,13,4,15,3,10]:
  _,*v=poses[j]
  commands+=['cam '+','.join(v[:3])+' '+','.join(v[3:6])+' '+v[6],f'shot static 38 {out.as_posix()}/{j:02d}.png']
 with (out/'capture.log').open('w') as log:
  subprocess.run([root/'build-fast/cybrvybe_engine.exe','--scene','isla-vista','--realtime','--daemon','--width','1280','--height','720','--dlss','rr',*settings[mode]],input='\n'.join(commands+['quit'])+'\n',text=True,cwd=cwd,stdout=log,stderr=subprocess.STDOUT,check=True)
 assert (out/'capture.log').read_text(errors='replace').count('OK shot')==8
 print(key,flush=True)
