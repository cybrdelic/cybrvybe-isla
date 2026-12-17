"""Fixed asset and view comparisons. All image and log payloads stay on disk."""
from pathlib import Path
import subprocess as sp, os, sys, json, re
import numpy as np
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[3]
LAB=ROOT/'renders/6570/weather'
EXE=ROOT/'build-fast/cybrvybe_engine.exe'
def capture(name):
    out=LAB/name
    out.mkdir(exist_ok=True)
    env=os.environ.copy()
    env['IV_WEATHER_TEST']=name
    args=[EXE,*'--scene isla-vista --cam-preset 32 --width 960 --height 720 --scale 1 --realtime --daemon --dlss rr'.split()]
    cmds=['scale 1']
    for shot,cam in [('street',None),('porch','94.45,1.08,19.96 95.55,1.02,15.3 21.5'),('edge','91.52,.41,25.72 87.52,-.04,23 20'),('tree','83.54,1.23,26.92 87.05,2.88,17.78 25'),('again',None),('last',None)]:
        if cam:cmds+=['cam '+cam]
        cmds+=[f'shot static 40 {out.as_posix()}/{shot}.png']
    with (out/'log.txt').open('w') as log:
        sp.run(args,input='\n'.join(cmds+['quit','']),text=True,cwd=LAB,env=env,stdout=log,stderr=sp.STDOUT,check=True,timeout=480)
    text=(out/'log.txt').read_text(errors='replace')
    assert text.count('OK shot')==6 and 'ERR ' not in text
    def read(shot):return np.array(Image.open(out/(shot+'.png')).convert('RGB'),float)
    a=read('street')
    stat=dict(times_ms=list(map(int,re.findall(r'OK shot .*?wall_ms=(\d+)',text))),
              repeated_rgb_mad=float(abs(read('again')-read('last')).mean()),
              sky=a[15:110,440:595].mean((0,1)).tolist(),shade=a[402:452,516:551].mean((0,1)).tolist(),
              clip=float((a>=254).all(axis=2).mean()))
    (out/'stats.json').write_text(json.dumps(stat,indent=2))
    print(name,stat,flush=True)

if __name__=='__main__':
    for name in sys.argv[1:]: capture(name)
