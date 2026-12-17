"""Synthesize a clear coastal light probe. The engine supplies the solar disc."""
from pathlib import Path
import cv2, numpy as np,json
root=Path(__file__).resolve().parents[3]
dest=root/'renders/relief/assets/isla_vista/maps'
dest.mkdir(parents=True,exist_ok=True)
v,u=np.mgrid[:512,:1024].astype('f')
phi=((u+.5)/1024-.5)*2*np.pi
el=(.5-(v+.5)/512)*np.pi
y=np.sin(el);x=np.cos(el)*np.cos(phi);z=-np.cos(el)*np.sin(phi)
survey=dict(direction=[.257,.784,.565],color=[1,.955,.87],sun=123000,sky=17000)
(root/'renders/6570/light.json').write_text(json.dumps(survey,indent=1))
mu=np.clip(.257*x+.784*y+.565*z,-1,1)
# Rayleigh angular profile and a low aerosol layer near the horizon.
blue=np.array([.004,.082,.366])
air=np.array([.120,.202,.293])
sky=(blue*(1+.54*mu**2)[...,None]+air*np.exp(-np.maximum(0,y)*10.2)[...,None])
sky+=np.array([.55,.54,.52])*np.exp(-8*(1-mu))[...,None]
sky+=np.array([.63,.52,.4])*np.exp(-57*(1-mu))[...,None]
sky=sky*np.exp(-np.maximum(0,y-.32)*.88)[...,None]
ground=np.array([.106,.100,.092])
sky=ground+(sky-ground)*np.clip((y+.052)/.054,0,1)[...,None]
assert np.isfinite(sky).all()
assert cv2.imwrite(str(dest/'coastal.hdr'),sky[:,:,::-1].astype('f'))
