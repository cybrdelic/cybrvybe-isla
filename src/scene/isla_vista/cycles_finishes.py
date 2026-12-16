"""Carry the same linear G maps onto Cycles shaders and pack them in a new blend."""
import os,sys,bpy as b,json
from pathlib import Path
root=Path(__file__).resolve().parents[3]
base=root/'renders/relief/assets/isla_vista'
src=(root/'../isla-63/world/block/tour').resolve()
os.chdir(src)
b.ops.wm.open_mainfile(filepath=str(src/'6570 Palms.blend'))
s=b.context.scene
catalog=json.loads((base/'finishes.json').read_text())
images={};used={};missing=[];original={}
def bind(m):
 name=m.name
 if name in used:return used[name]
 entry=catalog[name]
 r=m.copy();r.name='Surface / '+name
 r['finish_source']=name
 r['roughness_origin']=entry['origin']
 if not r.use_nodes:r.use_nodes=True
 nt=r.node_tree
 def node(kind,x,y):
  n=nt.nodes.new('ShaderNode'+kind);n.location=(x,y);n.label='Isla Vista / '+entry['family']
  return n
 uri=entry['uri']
 if uri not in images:
  im=b.data.images.load(str(base/uri),check_existing=False)
  im.colorspace_settings.name='Non-Color'
  im.pack();im.filepath='//roughness/'+Path(uri).name
  images[uri]=im
 geo=node('NewGeometry',-1420,-1100)
 scale=node('VectorMath',-1190,-1100);scale.operation='SCALE'
 scale.inputs['Scale'].default_value=1/entry['scale']
 nt.links.new(geo.outputs['Position'],scale.inputs[0])
 tex=node('TexImage',-940,-1100);tex.image=images[uri];tex.projection='BOX';tex.projection_blend=.22;tex.extension='REPEAT'
 nt.links.new(scale.outputs[0],tex.inputs['Vector'])
 split=node('SeparateColor',-630,-1100);split.mode='RGB'
 nt.links.new(tex.outputs['Color'],split.inputs['Color'])
 sockets=[n.inputs['Roughness'] for n in list(nt.nodes) if n.type.startswith('BSDF_') and n.inputs.get('Roughness') is not None]
 if not sockets:missing.append((name,[n.type for n in nt.nodes if 'BSDF' in n.type]))
 for i,port in enumerate(sockets):
  mul=node('Math',-423+i*66,-1130-i*217);mul.operation='MULTIPLY';mul.use_clamp=True
  nt.links.new(split.outputs[1],mul.inputs[0])
  if port.is_linked:
   # Preserve the site's previously connected scan and position-specific wear signal.
   old=port.links[0].from_socket
   mix=node('MixRGB',-152,-1120-i*210);mix.blend_type='MIX';mix.inputs[0].default_value=.18
   nt.links.new(old,mix.inputs[1])
   nt.links.new(mul.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],port)
  else:nt.links.new(mul.outputs[0],port)
  mul.inputs[1].default_value=entry['factor']
 # Mix energy between the original cuticle and diffuse transmission.
 if name.startswith('Tiller ') or name in ('6570 canopy','6570 spring','6570 backlit','6570 spear','6570 wax','6570 tip','6570 shade','Myrtle','Salt sage','Sheath','Frond','Sun leaf','New leaf','Sage','Lanceolate','Fescue','Oxalis','Sedge','Oat','Wax','Lime tip'):
  bs=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
  output=next((n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
  if bs and output and output.inputs[0].is_linked:
   leaf=node('BsdfTranslucent',180,-440)
   mix=node('MixShader',520,-220)
   back=.19 if name in ('Tiller straw','Tiller moss') else .38 if name.startswith('Tiller ') else .28
   mix.inputs[0].default_value=back/(1+back)
   col=bs.inputs['Base Color']
   if col.is_linked:nt.links.new(col.links[0].from_socket,leaf.inputs[0])
   else:leaf.inputs[0].default_value=col.default_value
   nt.links.new(output.inputs[0].links[0].from_socket,mix.inputs[1])
   nt.links.new(leaf.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],output.inputs[0])
 used[name]=r
 if entry['family'].startswith('palm70-'):
  # The ring envelopes carry their own seam and pigment data in both engines.
  coords=node('TexCoord',-1580,380)
  tex.projection='FLAT';nt.links.new(coords.outputs['UV'],tex.inputs['Vector'])
  def tissue(channel,cs,yy):
   file=base/'maps'/(entry['family']+'-'+channel+'.png')
   if file not in images:
    im=b.data.images.load(str(file),check_existing=False);im.colorspace_settings.name=cs;im.pack();im.filepath='//palms/'+file.name
    images[file]=im
   im=images[file]
   texel=node('TexImage',-1060,yy);texel.image=im
   nt.links.new(coords.outputs['UV'],texel.inputs['Vector'])
   return texel.outputs['Color']
  bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
  stain=node('Attribute',-815,390);stain.attribute_name='pigment'
  multiply=node('MixRGB',-445,230);multiply.blend_type='MULTIPLY';multiply.inputs[0].default_value=1.
  bs.inputs['IOR'].default_value=entry['ior']
  bounded=node('VectorMath',-640,470);bounded.operation='MINIMUM';bounded.inputs[1].default_value=(1,1,1)
  nt.links.new(stain.outputs['Vector'],bounded.inputs[0])
  nt.links.new(tissue('color','sRGB',180),multiply.inputs[1]);nt.links.new(bounded.outputs[0],multiply.inputs[2])
  tint=node('MixRGB',-180,240);tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1.
  tint.inputs[2].default_value=entry['tint'];nt.links.new(multiply.outputs[0],tint.inputs[1])
  nt.links.new(tint.outputs[0],bs.inputs['Base Color'])
  for backlit in [n for n in nt.nodes if n.type=='BSDF_TRANSLUCENT']:nt.links.new(tint.outputs[0],backlit.inputs[0])
  nm=node('NormalMap',-470,-190);nm.inputs['Strength'].default_value=.98
  normal=tissue('normal','Non-Color',-260)
  flip=node('MixRGB',-780,-310);flip.blend_type='DIFFERENCE';flip.inputs[0].default_value=1.;flip.inputs[2].default_value=(0,1,0,1)
  nt.links.new(normal,flip.inputs[1]);nt.links.new(flip.outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],bs.inputs['Normal'])
  nt.links.new(split.outputs[1],bs.inputs['Roughness'])
 return r
for ob in list(s.objects):
 if ob.hide_render or ob.type not in ('MESH','FONT','CURVE','SURFACE'):continue
 if not any(sl.material and sl.material.name in catalog for sl in ob.material_slots):continue
 new=ob
 if ob.library:
  new=ob.copy();s.collection.objects.link(new);s.collection.objects.unlink(ob)
 for slot in new.material_slots:
  if slot.material and slot.material.name in catalog:
   repl=bind(slot.material);slot.link='OBJECT';slot.material=repl
print('Coverage',len(used),'maps',len(images),'absent',list(set(catalog)-set(used))[:12],'unsupported',missing[:12],flush=True)
assert len(used)==len(catalog) and not missing
b.context.preferences.filepaths.save_version=0
dest=src/'6570 Survey.blend'
b.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
b.ops.wm.open_mainfile(filepath=str(dest))
verified=set()
for m in b.data.materials:
 if not m.get('finish_source'):continue
 targets=[n for n in m.node_tree.nodes if n.type.startswith('BSDF_') and n.inputs.get('Roughness') is not None]
 def linked(port):
  for wire in port.links:
   n=wire.from_node
   if n.type=='TEX_IMAGE' and n.label.startswith('Isla Vista / ') and n.image.packed_file and n.image.colorspace_settings.name=='Non-Color':return True
   if any(linked(i)for i in n.inputs if i.is_linked):return True
  return False
 assert targets and all(linked(n.inputs['Roughness'])for n in targets),m.name
 verified.add(m['finish_source'])
assert verified==set(catalog)
print('Reopened and verified',len(verified),'materials',flush=True)
(src/'check/finishes.json').write_text(json.dumps(sorted(verified)))
