"""Measured marks in local 1100px inspection photographs, last two held out."""
from pathlib import Path
import numpy as np,json
from scipy.optimize import least_squares
from PIL import Image
out=Path('out/blocks')
def frame(p):
 x,y,z,yaw,pitch,roll,f=p
 direction=np.array([np.sin(yaw)*np.cos(pitch),np.sin(pitch),-np.cos(yaw)*np.cos(pitch)])
 r=np.array([np.cos(yaw),0,np.sin(yaw)])
 up=np.cross(r,direction)
 return np.stack([r*np.cos(roll)+up*np.sin(roll),up*np.cos(roll)-r*np.sin(roll),direction],axis=1)
def match(name,guess,marks):
 w,h=Image.open(out/(name+'-1.jpg')).size
 a=np.array(marks)
 def residual(p):
  q=(a[:,:3]-p[:3])@frame(p)
  return q[:,:2]*[p[-1],-p[-1]]/np.maximum(.25,q[:,2:])+[w/2,h/2]-a[:,3:]
 def solve(level):
  limits=np.array([7,.46,7,.72,.00001 if level else .46,.00001 if level else .115,435])
  def objective(p):
   return np.r_[residual(p)[:-2].ravel(),(p-guess)/limits*6]
  r=least_squares(objective,guess,bounds=(guess-limits,guess+limits),loss='soft_l1',f_scale=19)
  e=np.linalg.norm(residual(r.x),axis=1)
  return dict(params=r.x.tolist(),frame=frame(r.x).tolist(),rms=float(np.mean(e[:-2]**2)**.5),holdout=e[-2:].tolist())
 fits=[solve(True),solve(False)]
 print(name,[(round(r['rms'],1),np.round(r['holdout'],1).tolist()) for r in fits])
 return dict(photo=name+'-1.jpg',size=[w,h],marks=marks,level=fits[0],tilt=fits[1])
rows=[
 match('6516ElNido',np.array([391,1.25,11,.85,0.,0.,790]),[
 [395.68,-.32,3.6,384,584],[395.68,5.82,3.6,383,140],[407.7,5.82,3.6,741,280],
 [395.7,6.52,-16.3,54,354],[395.05,5.97,4.24,356,56],[395.7,-.32,-16.3,55,522],
 [398,2.78,4.78,530,332],[399.92,5.09,3.6,568,225]]),
 match('6520ElNido',np.array([382,1.24,11,-.86,0.,0.,770]),[
 [377.2,-.32,3.3,624,698],[377.2,5.82,3.3,626,274],[365.9,5.82,3.1,196,388],
 [377.83,5.98,3.94,642,242],[365.26,5.98,3.74,148,392],[377.5,6.6,-16.7,942,446],
 [375.22,2.78,4.44,496,449],[373,5.09,3.2,454,345]]),
 match('6501ElNido',np.array([450,1.24,15,-2.68,0.,0.,805]),[
 [447.7,-.31,23.52,486,523],[443.6,-.3,23.52,744,500],[449.4,-.31,24.4,315,514],
 [449.4,5.82,24.4,325,98],[447.7,5.82,23.52,475,97],[445.9,6.74,23.52,558,65],
 [446.4,2.79,22.45,550,291],[444.7,.64,23.52,668,405]]),
 match('6511SabadoTarde',np.array([410,1.2,-55,2.8,0.,0.,742]),[
 [413.20,-.31,-49.2,212,474],[413.20,5.82,-49.2,212,179],
 [422.5,5.82,-49.,42,242],[412.8,5.82,-38.6,560,281],[405.6,5.82,-38.8,800,250],
 [405.8,5.82,-45.2,805,150],[412.95,2.79,-43.9,416,333],[413.,-.31,-48.4,255,471]])]
(out/'fit.json').write_text(json.dumps(rows,indent=1))
