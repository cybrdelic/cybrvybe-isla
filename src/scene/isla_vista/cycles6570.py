"""Cycles survey and linear lighting diagnostics on the editable model."""
import bpy as b, json, math, os,sys
from mathutils import Matrix,Vector
from pathlib import Path
root=Path(__file__).resolve().parents[3]
tour=(root/'../isla-63/world/block/tour').resolve()
lab=root/'renders/6570'
study=sys.argv[-1]
out=lab/study;out.mkdir(exist_ok=True)
os.chdir(tour)
b.ops.wm.open_mainfile(filepath=str(tour/('Isla Vista Finishes.blend' if study=='before' else '6570 Survey.blend')))
s=b.context.scene
cam=json.loads((lab/'camera.json').read_text())
camera=b.data.objects.new('6570 | survey match',b.data.cameras.new('Photo 4x3'))
s.collection.objects.link(camera)
camera.matrix_world=Matrix.Translation(Vector(cam['eye']))@Matrix(cam['rotation']).to_4x4()
camera.data.lens=cam['lens'];camera.data.clip_start=.025;camera.data.clip_end=1500
s.camera=camera
s.render.engine='CYCLES'
prefs=b.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
s.cycles.device='GPU';s.cycles.use_denoising=True;s.cycles.denoiser='OPTIX'
s.cycles.use_adaptive_sampling=False;s.cycles.max_bounces=8;s.cycles.diffuse_bounces=4
s.render.use_persistent_data=True
s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
s.render.resolution_x=1120;s.render.resolution_y=840
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=.08
s.render.film_transparent=False
for obj in s.objects:
 if obj.type=='LIGHT' and obj.data.type=='SUN':obj.hide_render=True
sun=b.data.objects.new('Survey sun',b.data.lights.new('Solar disc','SUN'));s.collection.objects.link(sun)
cfg=dict(direction=[-.497,.63,.605],color=[1,.936,.84],sun=123000,sky=19100)
if study!='before':cfg.update(json.loads((lab/'light.json').read_text()))
x,h,z=cfg['direction']
sun.rotation_euler=Vector((-x,z,-h)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=cfg['sun']*.45/9500;sun.data.color=cfg['color'];sun.data.angle=math.radians(.53)
w=b.data.worlds.new('Matched coastal radiance');s.world=w;w.use_nodes=True
nt=w.node_tree;bg=nt.nodes.get('Background')
tex=nt.nodes.new('ShaderNodeTexEnvironment')
tex.image=b.data.images.load(str(root/('assets' if study=='before' else 'renders/relief/assets')/'isla_vista/maps/coastal.hdr'))
if study!='before':tex.image.pack()
co=nt.nodes.new('ShaderNodeTexCoord');flip=nt.nodes.new('ShaderNodeVectorMath');flip.operation='MULTIPLY';flip.inputs[1].default_value=(1,-1,1)
nt.links.new(co.outputs['Generated'],flip.inputs[0]);nt.links.new(flip.outputs[0],tex.inputs[0]);nt.links.new(tex.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=cfg['sky']/9500
if study!='before':
 b.context.preferences.filepaths.save_version=0
 s.cycles.samples=128
 b.ops.wm.save_as_mainfile(filepath=str(tour/'6570 Survey.blend'),compress=True)
layer=s.view_layers[0]
layer.use_pass_diffuse_direct=True;layer.use_pass_diffuse_indirect=True;layer.use_pass_diffuse_color=True
layer.use_pass_glossy_direct=True;layer.use_pass_glossy_indirect=True;layer.use_pass_glossy_color=True
layer.use_pass_normal=True;layer.use_pass_z=True
aov=layer.aovs.add();aov.name='PerceptualR';aov.type='VALUE'
def visit(port,seen):
 for link in port.links:
  n=link.from_node
  if n in seen:continue
  seen.add(n)
  if n.type.startswith('BSDF_') and n.inputs.get('Roughness') is not None:return n.inputs['Roughness']
  for i in n.inputs:
   if i.is_linked:
    q=visit(i,seen)
    if q is not None:return q
bound=[];unbound=[]
for m in b.data.materials:
 if m.library or not m.use_nodes or not m.get('finish_source'):continue
 t=m.node_tree;dest=next((n for n in t.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
 if not dest:continue
 port=visit(dest.inputs['Surface'],set())
 if port is None:unbound.append(m.name);continue
 node=t.nodes.new('ShaderNodeOutputAOV');node.aov_name=aov.name
 if port.is_linked:t.links.new(port.links[0].from_socket,node.inputs['Value'])
 else:node.inputs['Value'].default_value=port.default_value
 bound.append(m.name)
print('Active roughness',len(bound),'unbound',len(unbound),unbound[:15],flush=True)
s.use_nodes=True;t=s.node_tree;t.nodes.clear()
rl=t.nodes.new('CompositorNodeRLayers');com=t.nodes.new('CompositorNodeComposite')
t.links.new(rl.outputs['Image'],com.inputs[0])
def mathnode(op,a,b):
 n=t.nodes.new('CompositorNodeMixRGB');n.blend_type=op;n.inputs[0].default_value=1.
 t.links.new(a,n.inputs[1]);t.links.new(b,n.inputs[2]);return n.outputs[0]
def light(key):
 return mathnode('ADD',*[mathnode('MULTIPLY',rl.outputs[k+key],rl.outputs[k+'Col']) for k in ['Diff','Gloss']])
def save(key,port):
 dest=t.nodes.new('CompositorNodeOutputFile');dest.base_path=str(out)
 dest.format.file_format='OPEN_EXR';dest.format.color_mode='RGB';dest.format.color_depth='16'
 dest.file_slots[0].path=key
 t.links.new(port,dest.inputs[0])
save('direct',light('Dir'));save('indirect',light('Ind'))
for key in ['PerceptualR','DiffCol','Normal','Depth','Image']:save(key,rl.outputs[key])
def run(name,n):
 s.cycles.samples=n;s.render.filepath=str(out/(name+'.png'));b.ops.render.render(write_still=True)
 print('Survey',name,n,flush=True)
if study=='palms':
 s.use_nodes=False
 # Isolate the 6570 lot for independent geometry checks. Only the diagnostic
 # render uses this mask, after saving the full scene. Batch by shader.
 for ob in s.objects:
  if ob.type in ('MESH','FONT','CURVE','SURFACE') and '6570' not in ob.name:ob.hide_render=True
 for attr in ['diffuse_direct','diffuse_indirect','diffuse_color','glossy_direct','glossy_indirect','glossy_color','normal','z']:setattr(layer,'use_pass_'+attr,False)
 mat=b.data.materials.new('Palm geometry check');mat.use_nodes=True
 mat.node_tree.nodes.get('Principled BSDF').inputs[0].default_value=(.38,.38,.38,1)
 s.render.resolution_y=630
 for key in ['Bark','Collar','Canopy','Twin','Grove','Roots']:
  s.camera=s.objects['Palm 70 '+key];layer.material_override=mat
  run(key+'-clay',16)
 layer.material_override=None
 for key in ['Bark','Collar','Grove','Roots']:
  s.camera=s.objects['Palm 70 '+key]
  run(key+'-cycles',64)
 print('Palm study completed',flush=True)
 raise SystemExit(0)
run('cycles',128)
s.use_nodes=False
mat=b.data.materials.new('Neutral survey clay');mat.use_nodes=True
mat.node_tree.nodes.get('Principled BSDF').inputs[0].default_value=(.46,.46,.46,1)
layer.material_override=mat
run('clay',20)
if study=='optics':
 layer.material_override=None
 s.render.resolution_y=630
 for name in ['Grass','Sash']:
  s.camera=s.objects['IV70 '+name];run(name,64)
 b.ops.wm.quit_blender()
 raise SystemExit(0)
s.camera=s.objects['6570 / Quarter'];s.render.resolution_y=630
run('clay-quarter',16)
layer.material_override=None
run('quarter',24)
if study=='after':
 for name in ['Drip','Court','Grass','Crown']:
  s.camera=s.objects['IV70 '+name]
  layer.material_override=mat
  run(name+'-clay',16)
  layer.material_override=None
  if name=='Grass':
   s.cycles.use_denoising=False
   run(name+'-4',4)
   run(name+'-192',192)
   s.cycles.use_denoising=True
  run(name,48)
