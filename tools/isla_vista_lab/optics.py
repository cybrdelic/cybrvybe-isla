"""Write the Blender camera rig and light diagnostics without re-exporting geometry."""
import bpy as b,os,sys,math,json
from pathlib import Path
from mathutils import Vector as V
folder=Path(__file__).resolve().parent
if 's' not in globals():
 out=folder.parents[2]/'assets/isla_vista'
 src=Path(sys.argv[sys.argv.index('--')+1]).resolve()
 b.ops.wm.open_mainfile(filepath=str(src/'6570 Survey Source.blend'))
 s=b.context.scene
def xyz(p):return [p[0],p[2],-p[1]]
cams=[('Del Playa promenade','Coast / Inland'),('6598 corner',next(o.name for o in s.objects if 'Reference 6598' in o.name)),('6570 balconies','6570 / Photomatch'),('6570 quarter','6570 / Quarter'),('6570 window','6570 / Reveal detail'),('6560 passage','6560 / Reveal street'),('6560 ironwork','6560 / Reveal detail'),('Sabado Tarde','Coast / Tarde'),('Porches','Coast / Porches'),('Bluff','Coast / Bluff'),('6570 kitchen','6570 / Kitchen'),('Pacific','Coast / Pacific'),('6554 terrace','6554 / Terrace')]
cams.extend(('6570 '+k,'6570 / '+k) for k in ['Wicker','Binding','Lawn','From door'])
with (out/'cameras.txt').open('w') as f:
 for label,name in cams:
  o=s.objects[name];p=o.matrix_world.translation;d=-o.matrix_world.col[2].xyz
  right=d.cross(V((0,0,1))).normalized();up=right.cross(d).normalized();x=o.matrix_world.col[0].xyz
  roll=math.degrees(math.atan2(x.dot(up),x.dot(right)))
  print(json.dumps(label),*xyz(p),*xyz(p+12*d),o.data.lens*36/o.data.sensor_width,roll,file=f)
with (out/'cameras.txt').open('a') as f:
 print(json.loads((folder.parents[2]/'renders/6570/camera.json').read_text())['pose'],file=f)
 for row in (folder.parents[2]/'renders/6570/fabric/views.txt').read_text().splitlines():
  name,_,*args=row.split()
  print(json.dumps('6570 '+name),*args,0,file=f)
 palms=folder.parents[2]/'renders/6570/palms/presets.txt'
 if palms.is_file():f.write(palms.read_text())
with (out/'interior.txt').open('w') as f:
 for o in s.objects:
  if o.type=='LIGHT' and not o.hide_render and o.data.type=='AREA' and 'Galley daylight' in o.name:
   print(*xyz(o.matrix_world.translation),*o.data.color,o.data.energy,o.data.size,file=f)
