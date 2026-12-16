"""Alternative on the real installed topology, in a private output.
Estimate supply along a broken edge, then carry fines down the low side.
Keep original silhouette outside cavities and welded seams exactly closed."""
from pathlib import Path
import numpy as np,cv2,json
from scipy.ndimage import gaussian_filter,maximum_filter,map_coordinates
root=Path(__file__).resolve().parents[4]/'renders/6570/growth/pavement-lab'
data=dict(np.load(root.parent/'pavement-life/baseline.npz'))
p=data['p'];x,y,z=p.T
s=.004
ix=(x-x.min())/s;iy=(y-y.min())/s
u,v=np.rint(ix).astype(int),np.rint(iy).astype(int)
h=np.full((v.max()+1,u.max()+1),-1.,'f')
np.maximum.at(h,(v,u),z)
# The envelope follows crossfall. Areas with little data get no fill.
def get(a):return map_coordinates(a,[iy,ix],order=1,mode='nearest')
sat=lambda a:np.clip(a,0,1)
high=gaussian_filter(maximum_filter(h,41),7)
field=maximum_filter(h,5)
field=gaussian_filter(np.where(field<-.5,high,field),1.5)
depth=high-field
# Deposits preferentially collect where a wide depression has a low,
# unsupported margin. Fissures thinner than several stones are protected.
loose=gaussian_filter((depth>.014).astype('f'),4)
wide=gaussian_filter(loose,12)
direction=gaussian_filter(depth,10)
supply=sat((wide-.09)*2.15)*sat((loose-.10)*2.0)
drift=np.roll(supply,9,axis=0)
support=(.27+.67*drift)*supply
coarse=get(high)
dz=coarse-z
limit=sat((dz-.008)/.022)
change=limit*get(support)*np.minimum(.024,np.maximum(0,get(direction)*.79))
change=np.minimum(change,.68*np.maximum(0,dz-.01))
assert np.isfinite(change).all() and np.array_equal(change[dz<=.01],np.zeros_like(change[dz<=.01]))
# Only alter Z. The original face winding in plan and all UV charts
# remain unchanged, including vertices shared by multiple chart seams.
z+=change
gain=sat(change/.014)
data['rgb']*=1+gain[:,None]*np.array([.95,.93,.86],'f')
data['rgb']+=gain[:,None]*np.array([.16,.157,.147],'f')
f=data['f']
a,b,c=p[f,:2].transpose(1,0,2)
area=.5*np.abs((b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0]))
record=dict(affected_vertices=int((change>.0001).sum()),max_mm=float(change.max()*1000),added_litres=float(1000*np.sum(change[f].mean(1)*area,dtype=float)))
print(record)
assert record['affected_vertices']>0 and record['max_mm']<24.01
np.savez(root/'toe.npz',**data)
(root/'toe.json').write_text(json.dumps(record,indent=2))
