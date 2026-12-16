"""Physical-growth experiment. Build the actual surfaces and test the same frame
against mechanical controls. Blender 4.5 background."""
import bpy as b,numpy as np
from mathutils import Vector
from pathlib import Path
import sys,math
root=Path(__file__).resolve().parents[3]
lab=root/'renders/6570/growth'
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
prefs=b.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
s.cycles.device='GPU';s.cycles.use_denoising=True;s.cycles.samples=12;s.cycles.max_bounces=5
s.render.use_persistent_data=True
s.render.resolution_percentage=100;s.render.resolution_x=960;s.render.resolution_y=640
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.world=b.data.worlds.new('Overcast');s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.69,.82,1,1);bg.inputs[1].default_value=.53
def obj(key,data):
 o=b.data.objects.new(key,data);s.collection.objects.link(o);return o
sun=obj('Slant light',b.data.lights.new('Solar','SUN'));sun.data.energy=4.1;sun.data.angle=.0093
sun.rotation_euler=Vector((.84,.3,-.49)).to_track_quat('-Z','Y').to_euler()
cam=obj('Station',b.data.cameras.new('Station'));s.camera=cam
def pose(eye,at,lens):
 cam.location=eye;cam.rotation_euler=(Vector(at)-cam.location).to_track_quat('-Z','Y').to_euler()
 cam.data.lens=lens;cam.data.clip_start=.002
def render(name):
 if '--save' in sys.argv:return
 if '--mantle' in sys.argv and name.split('-')[0] not in {'plates','oblique','column','flared'}:return
 s.render.filepath=str(lab/(name+'.png'));b.ops.render.render(write_still=True);print('Solved',name,flush=True)
gray=b.data.materials.new('Clay');gray.use_nodes=True;gray.node_tree.nodes.get('Principled BSDF').inputs[0].default_value=(.39,.39,.39,1)
def material(tag,family,ior):
 m=b.data.materials.new(tag);m.use_nodes=True
 nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
 bs.inputs['IOR'].default_value=ior
 def node(t):return nt.nodes.new('ShaderNode'+t)
 a=node('Attribute');a.attribute_name='pigment'
 def tex(channel):
  file=root/'assets/isla_vista/maps'/('palm70-'+family+'-'+channel+'.png')
  im=b.data.images.load(str(file),check_existing=True)
  if channel!='color':im.colorspace_settings.name='Non-Color'
  if not im.packed_file:im.pack()
  t=node('TexImage');t.image=im;return t.outputs[0]
 if family:
  c=node('MixRGB');c.blend_type='MULTIPLY';c.inputs[0].default_value=1
  nt.links.new(a.outputs['Vector'],c.inputs[1]);nt.links.new(tex('color'),c.inputs[2])
  nt.links.new(c.outputs[0],bs.inputs[0])
  split=node('SeparateColor');nt.links.new(tex('mr'),split.inputs[0]);nt.links.new(split.outputs[1],bs.inputs['Roughness'])
  inv=node('MixRGB');inv.blend_type='DIFFERENCE';inv.inputs[0].default_value=1;inv.inputs[2].default_value=(0,1,0,1)
  nt.links.new(tex('normal'),inv.inputs[1])
  normal=node('NormalMap');nt.links.new(inv.outputs[0],normal.inputs[1]);nt.links.new(normal.outputs[0],bs.inputs['Normal'])
  if tag=='Leaflet':
   back=node('BsdfTranslucent');nt.links.new(c.outputs[0],back.inputs[0])
   mix=node('MixShader');mix.inputs[0].default_value=.235;nt.links.new(bs.outputs[0],mix.inputs[1]);nt.links.new(back.outputs[0],mix.inputs[2])
   nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
 else:
  nt.links.new(a.outputs['Vector'],bs.inputs[0]);bs.inputs['Roughness'].default_value=.83
 return m
mats=dict(stem=material('Cortex','cortex',1.47),rib=material('Rachis','sheath',1.45),leaf=material('Leaflet','leaf',1.43),root=material('Adventitious root','cortex',1.47),soil=material('Earth',None,1.48))
def make(d,key):
 p=d[key+'P'];faces=d[key+'F'];col=d[key+'C'];uv=d[key+'U']
 me=b.data.meshes.new(key);me.vertices.add(len(p));me.vertices.foreach_set('co',p.ravel())
 me.loops.add(faces.size);me.loops.foreach_set('vertex_index',faces.astype('i').ravel())
 me.polygons.add(len(faces));me.polygons.foreach_set('loop_start',np.arange(len(faces),dtype='i')*faces.shape[1])
 me.polygons.foreach_set('use_smooth',np.ones(len(faces),bool));me.update(calc_edges=True)
 assert not me.validate(verbose=False),key
 me.attributes.new('pigment','FLOAT_VECTOR','POINT').data.foreach_set('vector',np.ascontiguousarray(col,'f').ravel())
 me.uv_layers.new(name='Tissue').data.foreach_set('uv',uv[faces.ravel()].ravel())
 me.materials.append(mats[key]);return obj(key,me)
mats['fiber']=material('Detached sheath fibres','sheath',1.45)
mats['boot']=material('Retained leaf bases','sheath',1.47);mats['tow']=mats['fiber']
mats['fringe']=material('Exposed vascular bundles',None,1.47)
mats['sleeve']=material('Dry interlaced sheath','sheath',1.46)
def channels(study):
 data=dict(np.load(lab/(study+'-mesh.npz')))
 path=lab/(study+'-mantle.npz')
 if path.exists():data.update(dict(np.load(path)))
 if (lab/(study+'-fronds.npz')).exists():data.update(dict(np.load(lab/(study+'-fronds.npz'))))
 if (lab/(study+'-fringe.npz')).exists():data.update(dict(np.load(lab/(study+'-fringe.npz'))))
 if (lab/(study+'-sleeve.npz')).exists():data.update(dict(np.load(lab/(study+'-sleeve.npz'))))
 return data
for study in (['tree70'] if '--mantle' in sys.argv or '--save' in sys.argv else ('young','mid','weightless','wind','tree70')):
 d=channels(study)
 tree={k:make(d,k)for k in ('stem','rib','leaf','fiber','boot','tow','fringe','sleeve') if k+'P' in d}
 if '--mantle' in sys.argv:
  layer=s.view_layers[0]
  for name,eye,target,lens in [('plates',(.74,-.87,1.14),(0,0,1.157),65),('oblique',(-.58,-.63,1.58),(0,0,1.32),51),('column',(1.57,-2.52,1.12),(0,0,1.45),37)]:
   pose(eye,target,lens);render(name);layer.material_override=gray;render(name+'-clay');layer.material_override=None
 pose((6,-13.7,3.04),(0,0,3.48),48)
 render(study)
 if study!='tree70':
  for o in tree.values():
   mesh=o.data;b.data.objects.remove(o,do_unlink=True);b.data.meshes.remove(mesh)
  continue
 layer=s.view_layers[0]
 pose((.74,-.87,1.14),(0,0,1.157),65)
 render('scar');layer.material_override=gray;render('scar-clay')
 pose((.96,-1.82,2.073),(0,0,2.31),47);render('release-clay');layer.material_override=None
 render('release')
 # Capture the actual detachment zone from the side at a 12 cm field width.
 tips=d['fiberP'].reshape(-1,10,3,3)
 ends=tips[:,0,1]
 pick=np.argmax((np.linalg.norm(tips[:,-1,1]-ends,axis=1))*(ends[:,2]>1.26))
 p=Vector(ends[pick]);axis=Vector((p.x,p.y,0)).normalized()
 eye=p+axis*.21+Vector((-axis.y,axis.x,0))*.16+Vector((0,0,.041))
 pose(eye,p,78)
 render('fibers');layer.material_override=gray;render('fibers-clay');layer.material_override=None
 tree['root']=make(d,'root')
 pose((1.18,-1.74,-.49),(0,0,-.112),51);render('rhizosphere')
 layer.material_override=gray;pose((-.79,-.81,-.28),(0,0,-.087),42);render('roots-clay')
 layer.material_override=None
 tree['soil']=make(d,'soil')
 mats['grass']=mats['leaf']
 tree['grass']=make(d,'grass')
 pose((.79,-.85,.23),(0,0,.053),57);render('grade')
 if '--mantle' in sys.argv:
  pose((.74,-1.12,.32),(0,0,.256),55);render('flared');layer.material_override=gray;render('flared-clay');layer.material_override=None
 for k in ('leaf','rib','fiber','stem','boot','tow','fringe','sleeve'):
  if k not in tree:continue
  ob=tree[k];ob.shape_key_add(name='Still air')
  for label,frame in [('wind',48),('weightless',144)]:
   key=ob.shape_key_add(name='5 m per s' if label=='wind' else 'Gravity off')
   data=np.load(lab/(label+('-fronds.npz' if k in ('rib','leaf') else '-'+k+'.npz' if k in ('fringe','sleeve') else '-mantle.npz')))
   if k+'P' not in data:data=np.load(lab/(label+'-mesh.npz'))
   key.data.foreach_set('co',data[k+'P'].ravel())
   for f,val in [(frame-47,0.),(frame,1.),(frame+47,0.)]:
    key.value=val;key.keyframe_insert('value',frame=f)
 pose((6,-13.7,3.04),(0,0,3.48),48)
 s.frame_start=1;s.frame_end=191;s.frame_set(1)
 for name,frame in [('No wind',1),('Steady crosswind',48),('Still air',96),('Gravity disabled',144),('Still air again',191)]:s.timeline_markers.new(name,frame=frame)
 b.context.preferences.filepaths.save_version=0
 b.ops.wm.save_as_mainfile(filepath=str(lab/'Palm mechanics.blend'),compress=True)
print('Complete',flush=True)
