"""Render the generated architectural surfaces in isolation using CPU Cycles."""
import bpy,numpy as np,struct,json
from mathutils import Matrix,Vector
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'out/blocks'
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.device='CPU'
s.cycles.samples=5
s.cycles.use_denoising=True
s.render.threads_mode='FIXED'
s.render.threads=6
s.world=bpy.data.worlds.new('Sky')
s.world.color=(.55,.6,.7)
sun=bpy.data.lights.new('Key','SUN')
sun.energy=2.8
sun.angle=.13
obj=bpy.data.objects.new('Key',sun)
s.collection.objects.link(obj)
obj.rotation_euler=(.46,-.38,.32)
with open(root/'assets/isla_vista/del_playa_east.ivm','rb') as f:
 ver,n=struct.unpack('<4sI',f.read(8));assert ver==b'IVE4'
 for i in range(n):
  key,m,k=struct.unpack('<48s48sI',f.read(100))
  v=np.fromfile(f,'<f4',k*9).reshape(-1,3)
  if not key.startswith((b'EN ',b'ST ',b'EE ',b'DP ',b'El Nido',b'Del Playa',b'Sabado')):continue
  if m.startswith(b'IV2_ClearGlass'):continue
  mesh=bpy.data.meshes.new('shell')
  mesh.vertices.add(k*3);mesh.vertices.foreach_set('co',np.ascontiguousarray(v[:,[0,2,1]]*[1,-1,1],dtype='f').ravel())
  mesh.loops.add(k*3);mesh.loops.foreach_set('vertex_index',np.arange(3*k,dtype='i'))
  mesh.polygons.add(k);mesh.polygons.foreach_set('loop_start',np.arange(0,3*k,3,dtype='i'))
  mesh.update()
  s.collection.objects.link(bpy.data.objects.new(key.rstrip(b'\0').decode(),mesh))
cam=bpy.data.cameras.new('Fit')
s.camera=bpy.data.objects.new('Fit',cam);s.collection.objects.link(s.camera)
cam.sensor_fit='HORIZONTAL';cam.sensor_width=36;cam.clip_end=1000
s.render.resolution_percentage=100
def render(name,w,h):
 s.render.resolution_x=w;s.render.resolution_y=h
 s.render.filepath=str(out/(name+'.jpg'));s.render.image_settings.file_format='JPEG'
 bpy.ops.render.render(write_still=True)
for row in json.loads((out/'fit.json').read_text()):
 r=row['tilt'];w,h=row['size']
 T=np.array([[1,0,0],[0,0,-1],[0,1,0]])
 M=Matrix((T@np.array(r['frame'])@np.diag([1,1,-1])).tolist()).to_4x4()
 M.translation=Vector(T@r['params'][:3])
 s.camera.matrix_world=M
 cam.lens=36*r['params'][-1]/w
 render(row['photo'][:-4]+'-clay',550,round(h/2))
for name,eye,look,lens in [('aerial',(334,217,78),(334,0,4),28),('reverse',(444,12,13),(330,0,9),27)]:
 def xyz(a):return Vector((a[0],-a[2],a[1]))
 s.camera.location=xyz(eye)
 s.camera.rotation_euler=(xyz(look)-xyz(eye)).to_track_quat('-Z','Y').to_euler()
 cam.lens=lens
 render(name,920,520)
