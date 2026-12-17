"""Cycles photographs of the same measured crop at different simulated service states."""
import bpy,numpy as np,json,math,sys,time,gc
from mathutils import Vector
from pathlib import Path
lab=Path(__file__).resolve().parents[4]/'renders/6570/growth'
dest=lab/'avenue/course'
assets=lab/'assets/isla_vista'
g=json.loads((assets/'block.gltf').read_text())
road=json.loads((dest/'course.gltf').read_text())
args=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.render.threads_mode='FIXED'
scene.render.threads=8
scene.cycles.samples=12
scene.cycles.use_denoising=True
scene.cycles.denoiser='OPENIMAGEDENOISE'
scene.cycles.denoising_use_gpu=False
scene.render.use_persistent_data=False
scene.cycles.max_bounces=4
scene.cycles.diffuse_bounces=3
scene.cycles.glossy_bounces=2
scene.cycles.adaptive_threshold=.008
scene.cycles.seed=6570
scene.cycles.use_adaptive_sampling=False
scene.render.resolution_percentage=100
scene.render.resolution_x,scene.render.resolution_y=(1024,672)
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
    n=int(k)
    desc=road['materials'][n-1000] if n>=1000 else g['materials'][n]
    pbr=desc['pbrMetallicRoughness']
    m=bpy.data.materials.new(k);m.use_nodes=True;cache[k]=m
    nodes=m.node_tree.nodes;new=nodes.new;link=m.node_tree.links.new
    bs=nodes['Principled BSDF']
    def tex(ref,cs='Non-Color'):
        if n>=1000:path=dest/road['images'][ref['index']]['uri']
        elif isinstance(ref,dict):path=assets/g['images'][g['textures'][ref['index']]['source']]['uri']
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
    if regime=='wet':
        bs.inputs['Coat Weight'].default_value=.78
        bs.inputs['Coat IOR'].default_value=1.333
        bs.inputs['Coat Roughness'].default_value=.135
        link(tint(tint(color,surface),(.54,.54,.54,1)),bs.inputs['Base Color'])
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
    m.polygons.foreach_set('use_smooth',np.full(len(f),True,bool))
    m.update(calc_edges=True)
    m.uv_layers.new(do_init=False).data.foreach_set('uv',uv.ravel())
    attr=m.attributes.new('tint','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.ascontiguousarray(rgb,'f').ravel())
    if 'wear' in z:m.attributes.new('wear','FLOAT','POINT').data.foreach_set('value',z['wear'].ravel())
    m.materials.append(material(name))
    m.normals_split_custom_set_from_vertices(z["n"].tolist())
    z.close()
    return add(m)
def capture(label,key,regime,context):
    global cache
    cache={}
    job=json.loads((dest/(label+'.json')).read_text())[key]
    objects=job['objects'][:]
    if context:
        objects+=json.loads((dest/'block.json').read_text())[key]['objects']
    objs=[mesh(str(mat),dest/path) for path,mat in objects]
    x,y,z,a,b,c,l=job['camera']
    pose((x,-z,y),(a,-c,b),l)
    scene.render.filepath=str(dest/(regime+'-'+label+'-'+key+'.png'))
    t=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    print('CPU',key,label,regime,round(time.perf_counter()-t,3),flush=True)
    for o in objs:
        data=o.data
        bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.meshes.remove(data)
    gc.collect()
if args[0]=='dry':
    regime='dry'
    for key in args[1:]:capture('course',key,regime,False)
elif args[0]=='clay':
    regime='clay'
    scene.view_layers[0].material_override=bpy.data.materials.new('Geometry inspection')
    scene.view_layers[0].material_override.diffuse_color=(.29,.29,.29,1)
    scene.render.resolution_percentage=65;scene.cycles.samples=6
    for key in args[1:]:
        for label in ('before','course'):capture(label,key,regime,True)
else:
    labels=['course'] if '--after' in args else ['before','course']
    for regime in [s for s in args if s!='--after']:
        scene.view_settings.exposure=4.6 if regime=='night' else .2
        scene.render.resolution_percentage=54
        scene.cycles.samples=8
        sun.data.energy=dict(cloud=0.,grazing=6.,night=0.,wet=3.,reference=6.)[regime]
        w.nodes['Background'].inputs[1].default_value=dict(cloud=.62,grazing=.27,night=.016,wet=.41,reference=.47)[regime]
        sun.rotation_euler=Vector((.92,-.42,-.15 if regime=='grazing' else -.56)).to_track_quat('-Z','Y').to_euler()
        if regime=='night':
            lamp=add(bpy.data.lights.new('Sodium fixture photometry study','POINT'))
            lamp.location=(46.18,-19.51,3.8)
            lamp.data.energy=128.;lamp.data.color=(1.,.54,.27);lamp.data.shadow_soft_size=.13
        if regime=='reference':
            sun.rotation_euler=Vector((.84,-.4,-.56)).to_track_quat('-Z','Y').to_euler()
            scene.cycles.samples=64
            scene.cycles.use_denoising=False
        for label in labels:capture(label,'Lip',regime,True)
        if regime=='night':bpy.data.objects.remove(lamp,do_unlink=True)


