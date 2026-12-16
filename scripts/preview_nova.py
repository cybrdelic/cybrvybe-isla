import bpy as b,os
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=os.path.abspath('assets/isla_vista/vehicles/nova80_rt.glb'))
s=b.context.scene
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=4;s.cycles.use_denoising=True
s.render.resolution_x=800;s.render.resolution_y=420;s.render.resolution_percentage=100
w=s.world=b.data.worlds.new('Sky');w.use_nodes=True
bg=w.node_tree.nodes['Background']
sky=w.node_tree.nodes.new('ShaderNodeTexSky');sky.sun_elevation=.37
w.node_tree.links.new(sky.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=.35
cam=b.data.objects.new('Check',b.data.cameras.new('Check'));s.collection.objects.link(cam);s.camera=cam
for n,pos in [('front',(5,-7,2.2)),('rear',(-5,7,2.4)),('clay',(7,2,2.1))]:
 if n=='clay':s.view_layers[0].material_override=b.data.materials.new('Grey')
 cam.location=pos;cam.rotation_euler=(Vector((0,0,.54))-cam.location).to_track_quat('-Z','Y').to_euler()
 s.render.filepath=os.path.abspath('out/nova80/'+n+'.png');b.ops.render.render(write_still=True)
