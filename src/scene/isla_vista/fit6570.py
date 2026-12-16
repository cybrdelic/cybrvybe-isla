"""Independent 6570 camera pass. Coordinates measured in the 1100 x 825 site photo."""
import numpy as np,json,math
from pathlib import Path
from scipy.optimize import least_squares
engine=Path(__file__).resolve().parents[3]
src=engine/'../isla-63/world/block/tour'
folder=engine/'renders/6570';folder.mkdir(exist_ok=True)
unit=next(x for x in json.load(open(src/'units.json')) if x['address']=='6570')
axes=np.eye(3);axes[:2,:2]=unit['axes']
origin=np.r_[unit['o'],-.31]+min(q[0]for q in unit['xy'])*axes[0]
# Corners of glazing, eave and balcony breaks. West wing set back 3.1 m.
marks=np.array([
[14.83,0,2.534,658,442],[16.61,0,1.157,744,505],[14.83,0,5.674,654,303],
[18.43,0,2.582,823,447],[20.04,0,2.582,899,447],
[16.648,-1.026,7.442,745,232],[18.093,-1.026,7.442,817,232],
[12.358,-1.026,6.22,543,269],[22.201,-1.026,6.22,977,279],
[12.56,-1.23,3.20,575,420],[17.86,-1.23,3.2,788,419],
[18.01,-2.061,0,818,557],[22.10,-2.061,0,1032,540],
[4.78,3.1,2.464,230,462],[6.76,3.1,1.087,311,512],[1.07,3.1,2.512,73,468],
[3.38,2.074,6.19,151,320],[8.72,3.1,2.35,365,461],[12.68,1.063,2.24,569,460],
[0,2.106,6.14,18,322],[4.31,1.039,0,156,554],[9.03,1.039,0,367,549]])
hold=[1,4,6,11,14,18,21]
fit=[i for i in range(len(marks))if i not in hold]
def frame(p):
 x,y,z,a,b,r,f=p
 F=np.array([np.sin(a)*np.cos(b),np.cos(a)*np.cos(b),np.sin(b)])
 R=np.array([np.cos(a),-np.sin(a),0]);U=np.cross(R,F)
 return np.stack([R*np.cos(r)+U*np.sin(r),U*np.cos(r)-R*np.sin(r),F])
def project(p,pts):
 v=(pts-p[:3])@frame(p).T
 return v[:,:2]/v[:,2:]*[p[6],-p[6]]+[550,412.5]
def solve(level):
 def vec(q):return np.r_[q[:4],0,0,q[4]] if level else q
 def err(q):
  p=vec(q)
  return np.r_[(project(p,marks[fit,:3])-marks[fit,3:]).ravel(),(p[2]-1.82)*18,p[5]*500,(p[6]-800)*.014]
 q=least_squares(err,[11,-17,1.8,0,820] if level else [11,-17,1.8,0,.09,0,820],bounds=([6,-23,1.3,-.3,560],[16,-12,2.46,.3,1100])if level else ([6,-23,1.3,-.3,-.1,-.04,560],[16,-12,2.46,.3,.22,.04,1100]),loss='soft_l1',f_scale=7.)
 p=vec(q.x)
 dif=project(p,marks[:,:3])-marks[:,3:]
 rmse=[float(np.sqrt(np.mean(np.sum(dif[ix]**2,axis=1)))) for ix in [fit,hold]]
 print('Level' if level else 'Tilt',p.round(4),'fit and withheld RMS px',np.round(rmse,2))
 return dict(p=p.tolist(),rmse=rmse,residuals=dif.round(2).tolist())
results=[solve(z)for z in [True,False]]
p=np.array(results[1]['p']);R,U,F=frame(p)@axes
eye=origin+p[:3]@axes
def rotate(x):return [x[0],x[2],-x[1]]
# The engine has a 20.25 mm vertical gate, use identical vertical field at 4:3.
pose='"6570 survey 4x3" '+' '.join(map(str,[*rotate(eye),*rotate(eye+12*F),p[-1]*20.25/825,np.degrees(p[5])]))
(folder/'camera.json').write_text(json.dumps(dict(eye=eye.tolist(),rotation=np.stack([R,U,-F],axis=1).tolist(),lens=p[-1]*36/1100,solutions=results,landmarks=marks.tolist(),held=hold,pose=pose),indent=1))
print(pose)
print(np.round(np.array(results[1]['residuals'])).astype(int).tolist())
cam=engine/'assets/isla_vista/cameras.txt'
lines=cam.read_text().splitlines()
assert len(lines)==17 or len(lines)==18 and 'survey' in lines[-1]
cam.write_text('\n'.join(lines[:17]+[pose])+'\n')
