"""Blender 4.5, run from Isla root against NOVA-West.blend."""
import bpy as b, bmesh, math
from pathlib import Path
from mathutils import Matrix, Vector
from collections import defaultdict
s=b.context.scene
s.frame_set(1)
car=b.data.objects['N80 shell']
lamp=b.data.objects['N80 lids']
lamp.animation_data_clear()
lamp.rotation_euler.y=.467
# Cut openings under the original glazing in canopy parameter space.
roof=b.data.objects['Canopy surround']
bm=bmesh.new()
bm.from_mesh(roof.data)
def opening(f):
 i,j=divmod(f.index,80)
 x=-1.31+3.27*(i+.5)/104
 y=abs((j+.5)/40-1)
 u=max(0,min(1,(x+1.192)/.988))
 for _ in range(6):
  t=y/(.977-.262*u)
  u=max(0,min(1,(x+1.192-.32*t*t)/max(.1,.988-.578*t*t)))
 if t<.997 and -1.192+.32*t*t<x<-.204-.258*t*t:return True
 v=(.991-y)/.239
 for _ in range(4):
  u=max(0,min(1,(x+.856-.488*v)/max(.1,1.508-.66*v)))
  v=(.991-y)/(.239+.026*math.sin(math.pi*u))
 return 0<v<1 and -.856+.488*v<x<.652-.172*v
assert len(bm.faces)==104*80
bmesh.ops.delete(bm,geom=[f for f in bm.faces if opening(f)],context='FACES')
bm.to_mesh(roof.data);bm.free()
b.context.view_layer.update()
dep=b.context.evaluated_depsgraph_get()
rot=Matrix.Rotation(math.pi/2,4,'Z')
body=rot@car.matrix_world.inverted()
parts=defaultdict(list)
for o in list(s.objects):
 if o.hide_render: continue
 if o.name.startswith('N80 wheel'):
  i=int(o.name[-1]);g='Wheel_'+('FL','FR','RL','RR')[i]
  center=Vector(((-.884,.884,-.877,.877)[i],0,0))
  center=Vector((-center.x,(-1.43 if i<2 else 1.43),.37))
  M=rot
 elif o.parent==car:
  g='Chassis_Body'
  if o.name.startswith('Panoramic screen'):g='Glass_Windshield'
  if o.name.startswith('Door glass'):g='Glass_Side'
  if o.name.startswith('Fluted light'):g='Lights_Tail'
  if o.name.startswith('Running light'):g='Lights_Head'
  center=Vector((0,0,0));M=Matrix.Translation((0,-.01,.001))@body@o.matrix_world
 else:continue
 m=b.data.meshes.new_from_object(o.evaluated_get(dep),depsgraph=dep)
 if not m.polygons:continue
 m.transform(M)
 a=b.data.objects.new('export',m);s.collection.objects.link(a);a.location=center
 for mat in m.materials:
  if not mat:continue
  if mat.name.startswith('Argento') and '__paint' not in mat.name:mat.name+='__paint'
  if mat.name.startswith('Graphite rubber') and '__rubber' not in mat.name:mat.name+='__rubber'
  if g.startswith('Glass'):
   clear=mat.copy();clear.name=g+'__glass';m.materials[0]=clear;break
 parts[g].append(a)
out=[]
for g,obs in parts.items():
 b.ops.object.select_all(action='DESELECT')
 for a in obs:a.select_set(True)
 b.context.view_layer.objects.active=obs[0]
 if len(obs)>1:b.ops.object.join()
 a=obs[0];a.name=g;a.data.name=g
 out.append(a)
 print('RIG',g,len(a.data.polygons),tuple(a.location))
b.ops.object.select_all(action='DESELECT')
for a in out:a.select_set(True)
path=Path('assets/isla_vista/vehicles/nova80_rt.glb').resolve()
b.ops.export_scene.gltf(filepath=str(path),use_selection=True,export_animations=False,export_yup=True,export_cameras=False,export_lights=False,export_texcoords=False)
