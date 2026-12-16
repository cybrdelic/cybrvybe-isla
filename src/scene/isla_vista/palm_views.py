"""Fixed local cameras, recorded in engine metres with the same sensor and focal lengths."""
from pathlib import Path
import numpy as np,json,sys,subprocess as sp
root=Path(__file__).resolve().parents[3]
out=root/'renders/6570/palms'
out.mkdir(exist_ok=True)
site=root/'../isla-63/world/block/tour'
u=next(a for a in json.load(open(site/'units.json')) if a['address']=='6570')
X,Y=np.array(u['axes'])
origin=np.array(u['o'])+X*min(x[0]for x in u['xy'])
def world(p):
 x,y,z=p;a,b=origin+x*X+y*Y
 return [a,z-.31,-b]
views=[
 ('Bark',(7.93,-6.41,1.37),(7.535,-5.59,1.42),54),
 ('Scars',(7.105,-5.953,1.56),(7.442,-5.71,1.63),59),
 ('Collar',(8.39,-6.81,2.67),(7.52,-5.56,2.77),61),
 ('Canopy',(8.04,-7.69,1.188),(7.44,-5.48,4.635),22),
 ('Twin',(12.54,-5.08,1.55),(10.857,-2.62,2.38),21),
 ('Path',(2.32,-6.97,1.064),(3.72,-4.33,2.14),24),
 ('Grove',(5.15,-12.58,1.54),(8.62,-3.43,3.195),25),
 ('Roots',(8.19,-6.26,.334),(7.698,-5.805,.139),56),
 ('Grade',(6.67,-6.28,.42),(7.526,-5.59,.248),38)]
(out/'cameras.json').write_text(json.dumps(views,indent=1))
lines=[];commands=['scale 1'];folder=out/sys.argv[1];folder.mkdir(exist_ok=True)
for name,a,b,lens in views:
 if sys.argv[1]=='grade-before' and name not in ('Roots','Grade'):continue
 e,t=world(a),world(b)
 lines.append('"6570 Palm '+name+'" '+' '.join(map(str,[*e,*t,lens,0])))
 cam='cam '+','.join(map(str,e))+' '+','.join(map(str,t))+' '+str(lens)
 commands.extend([cam,'shot static 28 '+(folder/(name+'.png')).as_posix()])
if sys.argv[1]!='grade-before':(out/'presets.txt').write_text('\n'.join(lines)+'\n')
if sys.argv[1]=='cameras':sys.exit()
args=[root/'build-fast/cybrvybe_engine.exe',*'--scene isla-vista --realtime --daemon --dlss rr --width 1280 --height 720 --scale 1'.split()]
if sys.argv[1]=='sunset':args+='--sun-dir -0.828,0.33,0.46 --sun-intensity 101000 --sun-color 1,0.788,0.554 --env-intensity 13800'.split()
with open(folder/'shots.log','w')as f:
 sp.run(args,input='\n'.join(commands+['quit'])+'\n',text=True,cwd=root,stdout=f,stderr=sp.STDOUT,check=True)
assert (folder/'shots.log').read_text(errors='replace').count('OK shot')==len(lines)
print('Captured',sys.argv[1],len(lines))
