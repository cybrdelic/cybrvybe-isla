"""Cycles photographs of the same measured crop at different simulated service states."""
import bpy,numpy as np,json,math,sys,time,gc
from mathutils import Vector
from pathlib import Path
lab=Path(__file__).resolve().parents[3]/'renders/6570/growth'
root=lab/'pavement-life';assets=lab/'assets/isla_vista'
meta=json.loads((root/'context.json').read_text())
g=json.loads((assets/'block.gltf').read_text())
args=sys.argv[sys.argv.index('--')+1:]
preview=args[0]=='test'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
prefs.get_devices()
for dev in prefs.devices:dev.use=dev.type=='OPTIX'
gpu=any(dev.use for dev in prefs.devices)
scene.cycles.device='GPU' if gpu else 'CPU'
print('DEVICE',[(d.name,d.type) for d in prefs.devices if d.use],flush=True)
scene.cycles.samples=6 if preview else 24
scene.cycles.use_denoising=True
scene.cycles.denoiser='OPTIX' if gpu else 'OPENIMAGEDENOISE'
scene.render.use_persistent_data=True
scene.cycles.max_bounces=4
scene.cycles.diffuse_bounces=3
scene.cycles.glossy_bounces=2
scene.cycles.adaptive_threshold=.008
scene.cycles.seed=6570
scene.render.resolution_percentage=100
scene.render.resolution_x,scene.render.resolution_y=(864,576) if preview else (1536,1024)
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=.2
scene.world=bpy.data.worlds.new('Isla Vista sky')
scene.world.use_nodes=True
w=scene.world.node_tree
env=w.nodes.new('ShaderNodeTexEnvironment')
env.image=bpy.data.images.load(str(assets/'maps/qwantani_noon_puresky_2k.hdr'))
w.links.new(env.outputs[0],w.nodes['Background'].inputs[0])
w.nodes['Background'].inputs[1].default_value=.47
def add(data):
    obj=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(obj)
    return obj
sun=add(bpy.data.lights.new('Late afternoon','SUN'))
sun.data.energy=6.0;sun.data.angle=.014
sun.data.color=(1,.86,.70)
sun.rotation_euler=Vector((.84,-.4,-.56)).to_track_quat('-Z','Y').to_euler()
camera=add(bpy.data.cameras.new('Road study'))
scene.camera=camera
camera.data.clip_start=.015
def pose(p,t,lens):
    camera.location=p
    camera.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=lens
def material(k,index):
    desc=g['materials'][index]
    pbr=desc['pbrMetallicRoughness']
    road=index==meta['materials']['asphalt']
    m=bpy.data.materials.new(k);m.use_nodes=True
    tree=m.node_tree;node=tree.nodes.new;link=tree.links.new
    bs=tree.nodes['Principled BSDF']
    def tex(ref,cs):
        path=assets/g['images'][g['textures'][ref['index']]['source']]['uri']
        image=bpy.data.images.load(str(path),check_existing=True)
        image.colorspace_settings.name=cs
        q=node('ShaderNodeTexImage');q.image=image
        return q.outputs[0]
    def mul(left,right,amount=1.):
        q=node('ShaderNodeMixRGB');q.blend_type='MULTIPLY';q.inputs[0].default_value=amount
        link(left,q.inputs[1])
        if isinstance(right,list):q.inputs[2].default_value=right
        else:link(right,q.inputs[2])
        return q.outputs[0]
    data=node('ShaderNodeAttribute');data.attribute_name='mix'
    col=data.outputs[0]
    if 'baseColorTexture' in pbr:
        source=tex(pbr['baseColorTexture'],'sRGB')
        if road:
            # A fresh film of binder obscures color contrast in the same mix.
            q=node('ShaderNodeMixRGB');q.inputs[0].default_value=[.34,.64,.82,.9,.98,1,1][int(k)]
            q.inputs[1].default_value=(.064,.069,.075,1)
            link(source,q.inputs[2]);source=q.outputs[0]
        col=mul(col,source)
    link(mul(col,pbr.get('baseColorFactor',[1,1,1,1])),bs.inputs['Base Color'])
    if 'normalTexture' in desc:
        ref=desc['normalTexture']
        q=node('ShaderNodeNormalMap')
        q.inputs[0].default_value=ref.get('scale',1)*([.49,.68,.75,.82,.9,.95,.82][int(k)] if road else .85)
        link(tex(ref,'Non-Color'),q.inputs[1]);link(q.outputs[0],bs.inputs['Normal'])
    if 'metallicRoughnessTexture' in pbr:
        q=node('ShaderNodeSeparateColor');link(tex(pbr['metallicRoughnessTexture'],'Non-Color'),q.inputs[0])
        rough=node('ShaderNodeMath');rough.operation='MULTIPLY'
        rough.inputs[1].default_value=pbr.get('roughnessFactor',1)*([.76,.9,.97,1.,1.02,1.04,1][int(k)] if road else 1.)
        link(q.outputs[1],rough.inputs[0]);link(rough.outputs[0],bs.inputs['Roughness'])
    return m
def mesh(name,filename,material_index,isroad=False):
    z=np.load(root/(filename+'.npz'))
    p,f,uv,rgb=[z[i] for i in ['p','f','uv','rgb']]
    if uv.ndim==2:uv=uv[f]
    m=bpy.data.meshes.new(name);m.vertices.add(len(p));m.vertices.foreach_set('co',p.ravel())
    m.loops.add(f.size);m.loops.foreach_set('vertex_index',f.ravel())
    m.polygons.add(len(f));m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    m.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    m.update(calc_edges=True)
    m.uv_layers.new(do_init=False).data.foreach_set('uv',uv.ravel())
    attr=m.attributes.new('mix','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.ascontiguousarray(rgb,'f').ravel())
    m.materials.append(material(name,material_index))
    z.close()
    return add(m)
for name,i in meta['materials'].items():
    if name.startswith('edge-'):mesh(name,name,i)
def shoot(label):
    scene.render.filepath=str(root/(args[0]+'-'+label+'.png'))
    start=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    print('CAPTURE',label,round(time.perf_counter()-start,3),flush=True)
for number in args[1:]:
    o=mesh(number,'baseline' if number=='6' else 'step-'+number,meta['materials']['asphalt'],True)
    pose((.12,-3.28,2.52),(0,-1.14,-.015),43)
    shoot(number)
    if args[0]=='final':
        pose((.38,-2.49,.59),(-.18,-1.61,-.02),44)
        shoot(number+'-low')
        if number=='5':
            clay=bpy.data.materials.new('Neutral');clay.diffuse_color=(.45,.45,.45,1)
            scene.view_layers[0].material_override=clay
            shoot('relief')
            scene.view_layers[0].material_override=None
    m=o.data;bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(m);gc.collect()
