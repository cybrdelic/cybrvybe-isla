"""Sun transmission at y=1 m, along wind horizontally and across wind vertically."""
from cloud_check import column, out, np, d, Image, sun
out.mkdir(exist_ok=True,parents=True)
# One metre per pixel. A uniform wind is a rigid translation of the projected field.
x,z=np.meshgrid(np.arange(-128,57),np.arange(-34,35))
p=np.stack([90+.8*x+.6*z,16-.6*x+.8*z],axis=-1).reshape(-1,1,2)
for name,mode in [('old',dict(broad=True)),('new',{}),('fine',dict(n=256))]:
    values=np.concatenate([column(np.zeros(len(chunk)),.53,d,origin=chunk,**mode)
                           for chunk in np.array_split(p,24)]).reshape(x.shape)
    if name=='old':assert abs(values[34,128]-sun(9,.53)[0])<1e-6
    print(name,values[34,128],values.min(),values.max(),flush=True)
    low=np.array([20,31,44])
    high=np.array([255,232,180])
    Image.fromarray(np.uint8(np.rint(low+(high-low)*values[...,None]))).save(out/(name+'.png'))

