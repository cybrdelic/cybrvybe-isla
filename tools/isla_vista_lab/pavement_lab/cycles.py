"""Cycles photographs of the same measured crop at different simulated service states."""
import bpy,numpy as np,json,math,sys,time,gc
from mathutils import Vector
from pathlib import Path
lab=Path(__file__).resolve().parents[4]/'renders/6570/growth'
root=lab/'pavement-life';assets=lab/'assets/isla_vista'
meta=json.loads((root/'context.json').read_text())
g=json.loads((assets/'block.gltf').read_text())
args=sys.argv[sys.argv.index('--')+1:]
dest=lab/'pavement-lab'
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
scene.cycles.samples=6 if preview else 32
scene.cycles.use_denoising=True
scene.cycles.denoiser='OPTIX' if gpu else 'OPENIMAGEDENOISE'
scene.render.use_persistent_data=True
scene.cycles.max_bounces=4
scene.cycles.diffuse_bounces=3
scene.cycles.glossy_bounces=2
scene.cycles.adaptive_threshold=.008
scene.cycles.seed=6570
scene.cycles.use_adaptive_sampling=False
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
cache={}
def material(k):
    if k in cache:return cache[k]
    desc=g['materials'][meta['materials'].get(k,meta['materials']['asphalt'])]
    pbr=desc['pbrMetallicRoughness']
    m=bpy.data.materials.new(k);m.use_nodes=True;cache[k]=m
    nodes=m.node_tree.nodes;new=nodes.new;link=m.node_tree.links.new
    bs=nodes['Principled BSDF']
    def tex(ref,cs='Non-Color'):
        if isinstance(ref,dict):path=assets/g['images'][g['textures'][ref['index']]['source']]['uri']
        elif isinstance(ref,str):path=assets/'maps'/ref
        else:path=ref
        a=bpy.data.images.load(str(path),check_existing=True)
        a.colorspace_settings.name=cs
        q=new('ShaderNodeTexImage');q.image=a
        if k=='walls':
            q.projection='BOX';q.projection_blend=.34
            link(new('ShaderNodeTexCoord').outputs['Object'],q.inputs[0])
        return q.outputs[0]
    def connect(src,port):
        if isinstance(src,(float,tuple,list,int)):port.default_value=src
        else:link(src,port)
    def tint(a,b,f=1.,kind='MULTIPLY'):
        q=new('ShaderNodeMixRGB');q.blend_type=kind
        for i,x in enumerate([f,a,b]):connect(x,q.inputs[i])
        return q.outputs[0]
    def scale(a,b,plus=False):
        q=new('ShaderNodeMath');q.operation='ADD' if plus else 'MULTIPLY'
        connect(a,q.inputs[0]);connect(b,q.inputs[1]);return q.outputs[0]
    def green(image):
        q=new('ShaderNodeSeparateColor');link(image,q.inputs[0]);return q.outputs[1]
    data=new('ShaderNodeAttribute');data.attribute_name='tint'
    color=data.outputs['Vector']
    if k=='mix':
        wear=new('ShaderNodeAttribute');wear.attribute_name='wear';wear=wear.outputs['Fac']
        # Coating and exposed crowns refer to exactly the same mineral locations.
        stone=tex('asphalt-color.png','sRGB')
        coated=tint((.022,.025,.030,1),stone,.24,'MIX')
        surface=tint(coated,stone,wear,'MIX')
        normal=tex(dest/'grain-normal.png')
        strength=scale(.48,scale(wear,.52),True)
        raw=green(tex('asphalt-mr.png'))
        rough=scale(.15,scale(raw,scale(.45,scale(wear,.36),True)),True)
    elif k in ['bed','walls','clasts']:
        grit=tex('grit-Diffuse.jpg','sRGB')
        if k=='walls':
            surface=tint(tex('asphalt-color.png','sRGB'),grit,.055,'MIX')
            normal=None
            bump=new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=.00175
            bump.inputs['Strength'].default_value=.73
            link(surface,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
            rough=scale(.25,scale(green(tex('asphalt-mr.png')),.78),True)
        else:
            surface=tint(grit,(.255,.245,.23,1))
            normal=tex('grit-nor_gl.jpg');strength=.83 if k=='bed' else .50
            rough=scale(.57,scale(green(tex('grit-Rough.jpg')),.38),True)
    else:
        surface=pbr.get('baseColorFactor',[1,1,1,1])
        if 'baseColorTexture' in pbr:surface=tint(tex(pbr['baseColorTexture'],'sRGB'),surface)
        normal=tex(desc['normalTexture']) if 'normalTexture' in desc else None
        strength=.85*desc.get('normalTexture',{}).get('scale',1)
        rough=scale(green(tex(pbr['metallicRoughnessTexture'])),pbr.get('roughnessFactor',1)) if 'metallicRoughnessTexture' in pbr else .8
    link(tint(color,surface),bs.inputs['Base Color'])
    if normal is not None:
        q=new('ShaderNodeNormalMap')
        connect(strength,q.inputs[0]);link(normal,q.inputs[1]);link(q.outputs[0],bs.inputs['Normal'])
    connect(rough,bs.inputs['Roughness'])
    return m
def mesh(name,path):
    z=np.load(path)
    p,f,uv,rgb=[z[i] for i in ['p','f','uv','rgb']]
    if uv.ndim==2:uv=uv[f]
    # All coordinates on disk are measured downward from image row zero.
    uv[:,:,1]=1-uv[:,:,1]
    m=bpy.data.meshes.new(name);m.vertices.add(len(p));m.vertices.foreach_set('co',p.ravel())
    m.loops.add(f.size);m.loops.foreach_set('vertex_index',f.ravel())
    m.polygons.add(len(f));m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    m.polygons.foreach_set('use_smooth',np.full(len(f),name!='clasts',bool))
    m.update(calc_edges=True)
    m.uv_layers.new(do_init=False).data.foreach_set('uv',uv.ravel())
    attr=m.attributes.new('tint','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.ascontiguousarray(rgb,'f').ravel())
    if 'wear' in z:m.attributes.new('wear','FLOAT','POINT').data.foreach_set('value',z['wear'].ravel())
    m.materials.append(material(name))
    z.close()
    return add(m)
for name in meta['materials']:
    if name.startswith('edge-'):mesh(name,root/(name+'.npz'))
def shoot(label):
    scene.render.filepath=str(dest/(args[0]+'-'+label+'.png'))
    start=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    print('CAPTURE',label,round(time.perf_counter()-start,3),flush=True)
for number in args[1:]:
    if number in ('installed','toe'):
        o=mesh('asphalt',root/'baseline.npz' if number=='installed' else dest/'toe.npz')
        pose((.12,-3.28,2.52),(0,-1.14,-.015),43)
        shoot(number)
        pose((.38,-2.49,.59),(-.18,-1.61,-.02),44)
        shoot(number+'-low')
        if number=='installed':shoot(number+'-repeat')
        else:
            clay=bpy.data.materials.new('Relief');clay.use_nodes=True
            clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.16,.16,.16,1.)
            scene.view_layers[0].material_override=clay
            shoot('toe-relief')
            scene.view_layers[0].material_override=None
            pose((-.57,-.64,.355),(-.21,-1.5,-.033),47)
            shoot('toe-reverse')
        continue
    objects=[]
    for key in ['mix','walls','bed','clasts']:
        path=dest/(('graded' if int(number)>=3 else '')+number+'-'+key+'.npz')
        if key=='mix':assert path.exists(),path
        if path.exists():objects.append(mesh(key,path))
    assert objects
    pose((.12,-3.28,2.52),(0,-1.14,-.015),43)
    shoot(number)
    if not preview or number=='5':
        pose((.38,-2.49,.59),(-.18,-1.61,-.02),44)
        shoot(number+'-low')
        if number=='5':
            clay=bpy.data.materials.new('Neutral');clay.use_nodes=True
            clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.16,.16,.16,1.)
            scene.view_layers[0].material_override=clay
            shoot('relief')
            scene.view_layers[0].material_override=None
            if not preview:
                pose((-.57,-.64,.355),(-.21,-1.5,-.033),47)
                shoot('reverse')
        if number=='3' and not preview:
            scene.cycles.samples=96
            shoot('reference')
            scene.cycles.samples=32
    for o in objects:
        m=o.data;bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(m)
    gc.collect()
