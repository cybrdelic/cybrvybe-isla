"""Exercise the exporter on numeric fixtures only. Does not write any GLBs."""
from pathlib import Path
import runpy
import numpy as np
from PIL import Image
import trimesh
source=Path(__file__).resolve().parents[1]/'src/scene/isla_vista/build_vehicles_rt.py'
api=runpy.run_path(str(source))
x,y=np.meshgrid(np.linspace(0,1,9),np.linspace(0,1,9))
uv=np.stack((x.ravel(),y.ravel()),axis=-1)
v=np.column_stack((uv,np.zeros(len(uv))))
f=[]
for j in range(8):
    for i in range(8):
        k=j*9+i
        f.extend([[k,k+1,k+9],[k+1,k+10,k+9]])
f=np.asarray(f,dtype=np.int32)
a,b,n,u=api['decimate_part_clean'](v,f,uv,48)
assert len(b)>0 and np.isfinite(n).all() and np.max(np.abs(a[:,:2]-u))<1.e-5
maps=dict.fromkeys(['normalTexture','metallicRoughnessTexture','emissiveTexture','occlusionTexture'],Image.new('RGB',(4,4)))
pbr=trimesh.visual.material.PBRMaterial(name='sample',baseColorTexture=Image.new('RGBA',(4,4),(1,2,3,127)),alphaMode='MASK',alphaCutoff=.4,**maps)
props=api['extract_pbr_props'](pbr,preserve_texture=True)
assert props['mode']=='MASK' and props['tex'].getpixel((0,0))[3]==127
mesh=trimesh.Trimesh(vertices=v,faces=f,process=False)
for base in (True,False):
    if not base: props['tex']=None
    parts=api['merge_and_decimate_bucket']([(mesh,uv,props)],180,'sample')
    visual=parts[0][1].visual
    assert visual.uv is not None and visual.material.alphaMode=='MASK'
    assert all(getattr(visual.material,k) is not None for k in maps)
for vehicle,name,expected in [('rav4','xa_wheel_tub','Chassis_Body'),('rav4','xa_windscreen_glass','Glass_Windshield'),('rav4','xa_l_driver_door','Door_FL'),('willys','controls_rotating_rim','Steering_Wheel'),('willys','column_fixed_controls_dark','Chassis_Body')]:
    result=api['classify_'+vehicle](name,'',*([np.zeros(3)]*4))
    assert result==expected,(name,result)
print('PASS  UV interpolation, alpha, PBR channels with/without base map, five routing cases')
