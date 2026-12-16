"""Blender 4.5. Keep instancing and object material overrides, no facade photography.
Source metres (east, north, height) become engine (east, height, -north).
"""
import bpy as b, numpy as np, os,sys,json,shutil
from pathlib import Path
from mathutils import Vector as V
out=Path(__file__).resolve().parents[3]/'assets/isla_vista'
if '--stage' not in sys.argv:
 raise RuntimeError('Export with --stage, then run roughness.py and install.ps1')
else:
 target=out.parent.parent/'renders/candidate/assets/isla_vista'
 if '--roof-stage' in sys.argv:target=out.parent.parent/'renders/roof-stage/assets/isla_vista'
 (target/'maps').mkdir(exist_ok=True,parents=True)
 for family in ('lime','timber','fabric','grit'):
  for f in (out/'maps').glob(family+'-*.jpg'):shutil.copyfile(f,target/'maps'/f.name)
 out=target
src=Path(sys.argv[sys.argv.index('--')+1]).resolve()
os.chdir(src);b.ops.wm.open_mainfile(filepath=str(src/'6570 Palms.blend'))
s=b.context.scene;dg=b.context.evaluated_depsgraph_get()
shutil.copyfile(src/'../../../street/photos/qwantani_noon_puresky_2k.hdr',out/'maps/qwantani_noon_puresky_2k.hdr')
g=dict(asset=dict(version='2.0',generator='Isla Vista / architectural survey'),scene=0,scenes=[{'nodes':[]}],nodes=[],meshes=[],materials=[],images=[],textures=[],accessors=[],bufferViews=[],extensionsUsed=['KHR_materials_transmission'])
def add(k,v):
 i=len(g[k]);g[k].append(v);return i
R=np.eye(4);R[:3,:3]=[[1,0,0],[0,0,1],[0,-1,0]]
exec(Path(__file__).with_name('optics.py').read_text('utf8'))
def surface(k):
 if k in ('IV70 shell','IV70 return'):return ('lime',1.74,.9)
 if k in ('IV70 linen','IV70 shade'):return ('fabric',.285,.6)
 if k.startswith('6570 cedar') or k=='6570 runner':return ('timber',.668,.9)
 if k in ('6570 bole','6570 ring','6570 crown'):return ('lime',.44,1.03)
 if k=='Lawn turf':return ('sparse_grass',1.69,.78)
 if k in ('Seat linen','Welt flax','Pacific dye','Boucle','Cotton','Linen','Blind','Clay linen','Bay linen','Linen white slat','Cool porcelain slat'):return ('fabric',.285,.66)
 if k in ('Honey cane','Split cane','Dark cane','Fiber shadow'):return ('timber',.39,.58)
 if k in ('Chip seal','Court tar','Cold patch'):return ('clean_asphalt' if k=='Chip seal' else 'asphalt_01',2.94 if k=='Chip seal' else 1.92,.87)
 if k.startswith('Cast ') or k in ('Kerb','Fire lane','Drain pan','Concrete','Concrete.001','Walk','Beach gravel'):return ('concrete_floor_01',1.49,.84)
 if k in ('Dune grass','Turf','Lawn'):return ('sparse_grass',2.47,.93)
 if k in ('Palm fibre','Plane bark','Bark'):return ('eucalyptus_bark',1.14,.86)
 if k.startswith('Render / ') or k.endswith(' finish') or k in ('Interior','Rear white','Plaster','Enamel','Stair paint'):return ('lime',1.74,.87)
 if k.startswith('Roof ') or k in ('Shingle','Slate','Slate light','Slate dark','Shake'):return ('grit',2.56,.94)
 if k in ('Weathered','Drift','Ash deck','Alder','Cedar','Heartwood','Walnut','Sawn hickory','Chalk oak','Beam','Toprail','Rosewood','Redwood door'):return ('timber',1.23,.73)
 return None
textures={};materials={}
def tex(asset,channel):
 name=asset+'-'+channel+'.jpg';path=out/'maps'/name
 if name not in textures:
  if asset=='eucalyptus_bark':shutil.copyfile(src/'../../../street/photos'/name.replace('Diffuse','diff').replace('Rough','rough'),path)
  elif asset not in ['grit','timber','lime','fabric']:shutil.copyfile(src/'refs/pavement'/name,path)
  assert path.is_file(),path
  textures[name]=add('textures',dict(source=add('images',dict(uri='maps/'+name))))
 return dict(index=textures[name])
def material(m):
 k=m.name if m else 'Default'
 if k in materials:return materials[k]
 shader=m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
 col=np.array(m.diffuse_color[:3] if m else [.49]*3);rough=shader.inputs['Roughness'].default_value if shader else .71
 metallic=shader.inputs['Metallic'].default_value if shader else 0
 pbr={};v=dict(name=k,doubleSided=True,pbrMetallicRoughness=pbr)
 pattern=surface(k)
 if pattern:
  a,scale,n=pattern
  pbr['baseColorTexture']=tex(a,'Diffuse')
  v['normalTexture']=dict(**tex(a,'nor_gl'),scale=n)
  # Linear grayscale maps expand into RGB. Green varies perceptual roughness.
  # All mapped surfaces here are dielectric, so blue must have a zero multiplier.
  pbr['metallicRoughnessTexture']=tex(a,'Rough')
  rough=min(1.,rough/.83) if a in ('lime','grit','timber','fabric') else 1.
  metallic=0.
  if a in ('grit','lime','timber','fabric'):col*=1.23
  elif a=='clean_asphalt':col=np.array([.84,.86,.88])
  elif a=='asphalt_01':col=np.array([.48,.44,.42])
  elif a=='sparse_grass':col=np.array([.49,1.,.46] if k!='Dune grass' else [.68,.93,.49])
  elif a=='eucalyptus_bark':col=np.array([.97,.934,.879])
  else:col*=np.array([1.97,2.19,2.47])
  if k=='Lawn turf':col=np.array([.46,.34,.18])
 if k.startswith('Tiller '):
  col*=1.28
 if k in ('New leaf','Lanceolate','Sun leaf','Frond','Summer','Sedge','Lime tip','Shade','Wax','Sage'):
  col*=1.68
 if k.startswith('6570 cedar'):col=col*.86+np.array([.027,.021,.018])
 if k.startswith('6570 ') and not pattern and k!='6570 enamel':
  col*=1.07
  if k not in ('6570 lawn','6570 shade','6570 wax','6570 tip'):
   v['extensions']={'KHR_materials_transmission':{'transmissionFactor':.045}}
 if k in ['Coastal glazing','Glass','Sea glass','Clear lights','Sea glass.001']:
  metallic=0;rough=.067;col=np.array([.72,.84,.92])
  v['extensions']={'KHR_materials_transmission':{'transmissionFactor':.87}}
 if k=='Pacific water':col=np.array([.011,.117,.145]);rough=.166;metallic=.32
 if k=='IV70 pane':
  if 'KHR_materials_ior' not in g['extensionsUsed']:g['extensionsUsed'].append('KHR_materials_ior')
  v['extensions']={'KHR_materials_transmission':{'transmissionFactor':1.},'KHR_materials_ior':{'ior':1.52}}
  col=np.array([.976,.994,.99]);rough=.026;metallic=0.
 pbr.update(metallicFactor=float(metallic),roughnessFactor=float(np.clip(rough,.04,1)),baseColorFactor=[*np.clip(col,.004,1).tolist(),1])
 materials[k]=add('materials',v);return materials[k]
def acc(x,position=False):
 x=np.ascontiguousarray(x);n=x.shape[1] if x.ndim==2 else 1
 assert len(x) and np.isfinite(x).all()
 view=add('bufferViews',dict(buffer=0,byteOffset=stream.tell(),byteLength=x.nbytes,target=34963 if n==1 else 34962))
 stream.write(x.tobytes())
 item=dict(bufferView=view,count=len(x),componentType=5125 if n==1 else 5126,type=['','SCALAR','VEC2','VEC3'][n])
 if position:item.update(min=x.min(0).tolist(),max=x.max(0).tolist())
 return add('accessors',item)
def arr(field,attr,dtype,n=1):
 a=np.empty(len(field)*n,dtype=dtype);field.foreach_get(attr,a)
 return a.reshape(-1,n) if n>1 else a
def rotate(x):return x[:,[0,2,1]]*np.array([1,1,-1],'f')
def emit(m,slots,label):
 m.calc_loop_triangles()
 if not len(m.loop_triangles):return None
 points=arr(m.vertices,'co','f',3);vn=arr(m.vertices,'normal','f',3)
 ix=arr(m.loop_triangles,'vertices','i',3)
 tri=arr(m.loop_triangles,'material_index','i')
 fn=arr(m.loop_triangles,'normal','f',3)
 prims=[]
 for i in np.unique(tri):
  mat=slots[i] if i<len(slots) else None
  k=mat.name if mat else '';mask=tri==i
  ids=ix[mask].ravel();pattern=surface(k)
  # Split hard corners at construction creases. Leaves and bark keep branch continuity.
  hard=pattern and pattern[0] not in ('eucalyptus_bark','sparse_grass','fabric') and not k.endswith('cane') or label.startswith('Joinery') or k in ['Bone','Eaves','Aluminium','Trim','Galv','Iron','Anodized white','Tower edge','Bungalow']
  if k.startswith('IV70 '):hard=k!='IV70 shell'
  if hard:
   n=fn[mask];bins=np.rint((n+1)*64).astype('int64')
   faces=(bins[:,0]*65536+bins[:,1]*256+bins[:,2])
   _,start,idx=np.unique(ids.astype('int64')*16777216+np.repeat(faces,3),return_index=True,return_inverse=True)
   normals=n[start//3];ind=ids[start]
  else:
   ind,idx=np.unique(ids,return_inverse=True);normals=vn[ind]
  xyz0=points[ind];nn=normals.copy()
  if k=='Chip seal':
   assert label=='G | Running surface' and np.ptp(xyz0[:,2])<.0001
   road=np.load(src/'check/seal.npz')
   xy=road['points']
   xyz0=np.column_stack((xy,np.full(len(xy),xyz0[0,2],dtype='f')))
   idx=road['indices'];nn=np.zeros_like(xyz0);nn[:,2]=1.
  nn[np.linalg.norm(nn,axis=1)<.1]=[0,0,1]
  attrib={'POSITION':acc(rotate(xyz0),True),'NORMAL':acc(rotate(nn))}
  if label.startswith('6570 / ') and m.attributes.get('tissue'):
   uv=arr(m.attributes['tissue'].data,'vector','f',3)[ind,:2].copy()
   uv[:,1]*=-1
   attrib['TEXCOORD_0']=acc(uv)
   attrib['COLOR_0']=acc(np.clip(arr(m.attributes['pigment'].data,'vector','f',3)[ind],0.,1.))
  if k=='Chip seal':attrib['COLOR_0']=acc(road['colors'])
  if k.startswith('Tiller '):
   # Chlorophyll gradient and dry, cut ends. The model is in local metres.
   x,y,h=xyz0.T
   tip=np.clip((h-.04)*32,0,1)
   body=.42+.52*np.clip((h+.009)*23,0,1)
   tint=.91+.084*np.sin(51*x+49*y)
   attrib['COLOR_0']=acc(np.clip(np.stack((body+.135*tip,body,body-.055*tip),1)*tint[:,None],0,1).astype('f'))
  if k=='IV70 shell':
   x,y,z=xyz0.T
   h=z+.31
   # Variable salt and splash exposure at the wall foot and below the shake drip.
   band=np.exp(-np.maximum(h-.045,0)/(.15+.044*np.cos(8*x+3*y)))
   run=.5+.25*np.sin(35*x+2*z)+.25*np.cos(9*x+4*y+.54*z)
   stain=band*(.19+.22*run)+np.exp(-abs(h-6.2)*3.7)*(.035+.18*run)
   tone=1-stain-.063*(.5+.5*np.sin(2*x+np.sin(2*y)+.88*h))
   attrib['COLOR_0']=acc(np.stack((tone,tone-.04*band,tone-.082*band),1).astype('f'))
  if k.startswith('Cast ') or k=='Drain pan':
   x,y,z=xyz0.T
   grain=.87+.068*np.sin(.67*x+1.26*y)+.044*np.cos(2.7*x-3.4*y)
   if k=='Drain pan':grain*=.72
   attrib['COLOR_0']=acc(np.clip(np.stack([grain,grain,grain],1),0.,1.).astype('f'))
  if pattern:
   axis=np.abs(nn).argmax(1)
   u=np.where(axis==0,xyz0[:,1],xyz0[:,0])
   v=np.where(axis==2,xyz0[:,1],xyz0[:,2])
   uv=np.stack((u,-v),1)/pattern[1]
   if pattern[0]=='timber':uv=uv[:,::-1].copy()
   attrib['TEXCOORD_0']=acc(uv.astype('f'))
  prims.append(dict(attributes=attrib,indices=acc(idx.flatten().astype('uint32')),material=material(mat)))
 return add('meshes',dict(name=label,primitives=prims))
cache={};triangles=0;err=0;counts={}
with (out/'block.bin').open('wb') as stream:
 for ob in s.objects:
  if ob.hide_render or ob.type not in ('MESH','CURVE','FONT','SURFACE'):continue
  ev=ob.evaluated_get(dg)
  slots=[sl.material for sl in ob.material_slots]
  key=(ob.data.as_pointer(),tuple(m.name if m else '' for m in slots),ob.name if ob.modifiers else '')
  if key not in cache:
   mesh=ev.to_mesh()
   if mesh is None:continue
   entry=emit(mesh,slots,ob.name)
   cache[key]=entry,sum(g['accessors'][p['indices']]['count']//3 for p in g['meshes'][entry]['primitives']) if entry is not None else 0
   ev.to_mesh_clear()
   if len(cache)%50==0:print('Export',len(cache),stream.tell(),flush=True)
  mi,n=cache[key]
  if mi is None:continue
  W=np.asarray(ob.matrix_world);transform=R@W@R.T
  test=np.array([.5,-1.,2.,1.]);err=max(err,np.linalg.norm(transform.astype('f')@(R@test)-R@(W@test)))
  triangles+=n;counts[ob.type]=counts.get(ob.type,0)+1
  g['scenes'][0]['nodes'].append(add('nodes',dict(name=ob.name,mesh=mi,matrix=transform.T.flatten().tolist())))
 g['buffers']=[dict(uri='block.bin',byteLength=stream.tell())]
assert err<.0001 and triangles>30000000 and len(g['nodes'])>4500
(out/'block.gltf').write_text(json.dumps(g,separators=(',',':'),allow_nan=False),'utf8')
report=dict(objects=counts,triangles=triangles,meshes=len(g['meshes']),materials=len(materials),maps=len(textures),maxTransformErrorMetres=err,bytes=g['buffers'][0]['byteLength'])
print(report);(out/'export.json').write_text(json.dumps(report,indent=2))
