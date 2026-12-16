"""Matched CPU Cycles test of the actual exported 6570 triangles."""
import bpy as b
from mathutils import Vector
from pathlib import Path
import numpy as np,sys
lab=Path(__file__).resolve().parents[3]/'renders/6570/growth/frontage'
work=lab/'mineral'
def proof(tag):
    data=np.load(work/(tag+'.npz'))
    b.ops.wm.read_factory_settings(use_empty=True)
    sc=b.context.scene
    sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=6
    sc.cycles.use_denoising=True;sc.cycles.max_bounces=2
    sc.render.threads_mode='FIXED';sc.render.threads=5
    sc.render.resolution_x=752;sc.render.resolution_y=456;sc.render.resolution_percentage=100
    sc.render.use_persistent_data=True
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=b.data.worlds.new('Indirect');sc.world.use_nodes=True
    sc.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.27
    def add(d):
        o=b.data.objects.new(d.name,d);sc.collection.objects.link(o);return o
    sun=add(b.data.lights.new('Raking daylight','SUN'))
    sun.data.energy=7.3;sun.data.angle=.014
    sun.rotation_euler=Vector((1,.34,-.43)).to_track_quat('-Z','Y').to_euler()
    cam=add(b.data.cameras.new('Inspection'));sc.camera=cam;cam.data.clip_start=.01
    gray=b.data.materials.new('Mineral only');gray.use_nodes=True
    gray.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.38,.38,.38,1.)
    for k in ('broom','rolled','ochre'):
        if (work/'selected').exists() and (work/'selected').read_text().strip()=='curb' and k=='ochre':continue
        p=data[k+'P'];uv=data[k+'U'];c=data[k+'C'];f=data[k+'F']
        m=b.data.meshes.new(k);o=add(m)
        m.vertices.add(len(p));m.vertices.foreach_set('co',p.ravel())
        m.loops.add(f.size);m.loops.foreach_set('vertex_index',f.ravel())
        m.polygons.add(len(f));m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
        m.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
        m.update()
        layer=m.uv_layers.new();layer.data.foreach_set('uv',uv[f.ravel()].ravel())
        colors=m.color_attributes.new(name='Albedo',type='FLOAT_COLOR',domain='POINT')
        colors.data.foreach_set('color',np.column_stack([c,np.ones(len(c),'f')]).ravel())
        mat=b.data.materials.new(k);mat.use_nodes=True;m.materials.append(mat)
        nodes=mat.node_tree.nodes;link=mat.node_tree.links.new
        bs=nodes.get('Principled BSDF')
        def tex(kind):
            im=b.data.images.load(str((lab if tag=='first' else work)/f'{k}-{kind}.png'))
            if kind!='color':im.colorspace_settings.name='Non-Color'
            # Flip pixels, leaving UV derivatives and the tangent basis intact.
            pixels=np.empty(2048*2048*4,'f');im.pixels.foreach_get(pixels)
            im.pixels.foreach_set(pixels.reshape(2048,-1)[::-1].copy().ravel());im.update()
            node=nodes.new('ShaderNodeTexImage');node.image=im
            return node.outputs[0]
        attr=nodes.new('ShaderNodeVertexColor');attr.layer_name='Albedo'
        mul=nodes.new('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1
        link(attr.outputs[0],mul.inputs[1]);link(tex('color'),mul.inputs[2]);link(mul.outputs[0],bs.inputs['Base Color'])
        n=nodes.new('ShaderNodeNormalMap');link(tex('normal'),n.inputs['Color']);link(n.outputs[0],bs.inputs['Normal'])
        sep=nodes.new('ShaderNodeSeparateColor');link(tex('mr'),sep.inputs[0]);link(sep.outputs[1],bs.inputs['Roughness'])
    chips=(work/'selected').exists() and (work/'selected').read_text().strip()=='breaks'
    views=[('cap',(8.49,-7.93,.322),(8.16,-7.295,.098),42),('joint',(8.87,-9.66,.08),(8.67,-9.18,-.306),45),('nose',(8.74,-10.72,-.134),(8.27,-10.20,-.364),40)]
    if not chips:views=[('wall',(8.58,-8.02,.13),(8.25,-7.31,-.066),47),('walk',(8.35,-9.47,.10),(8.14,-8.93,-.312),41),('curb',(8.74,-10.72,-.134),(8.33,-10.22,-.371),40)]
    for kind,eye,aim,lens in views:
        if not chips and (work/'selected').exists() and kind!=(work/'selected').read_text().strip():continue
        cam.location=eye;cam.rotation_euler=(Vector(aim)-Vector(eye)).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
        for flat in [False,True]:
            if flat and (tag=='first' or kind in ('curb','joint')):continue
            b.context.view_layer.material_override=gray if flat else None
            sc.render.filepath=str(work/f'{kind}-{"gray" if flat else tag}.png')
            b.ops.render.render(write_still=True)
for tag in (['second'] if (work/'selected').exists() else ['second','first']):proof(tag)
if (work/'selected').exists():(work/'selected').replace(work/'last-selection.txt')
