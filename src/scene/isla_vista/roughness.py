"""Complete a staged export. No scene-specific renderer or shader changes.
Usage: python src/scene/isla_vista/roughness.py
Use the existing linked scan or generated height-related map if present. All other
surfaces get a material-specific linear green channel. Blue preserves metalness.
"""
import sys,json,shutil,math,hashlib
from pathlib import Path
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[3]
source=root/'renders/candidate/assets/isla_vista'
out=root/'renders/finished/assets/isla_vista'
maps=out/'maps'
maps.mkdir(exist_ok=True,parents=True)
for name in ('block.bin','cameras.txt','interior.txt'):
 shutil.copyfile(source/name,out/name)
for f in (source/'maps').iterdir():
 if f.is_file():shutil.copyfile(f,maps/f.name)
g=json.loads((source/'block.gltf').read_text())
source_data=np.memmap(source/'block.bin',mode='r',dtype='u1')
def read(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
 n={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
 return np.frombuffer(source_data,'<f4' if n>1 else '<u4',n*a['count'],v['byteOffset']).reshape(-1,n)
def append(field,x):
 i=len(g[field]);g[field].append(x);return i

# Roughness varies at construction scale. Wavelengths are in metres.
types={
 'salt_glass':(1.32,.60,.12),'brushed':(.58,.70,.133),'patina':(.83,.78,.128),
 'cuticle':(.174,.77,.113),'reed':(.26,.831,.097),'sea':(5.36,.69,.159),
 'breakers':(1.41,.88,.075),'shore':(2.75,.82,.107),'shell':(.83,.80,.137),
 'silt':(1.28,.86,.09),'ceramic':(.49,.734,.105),'bitumen':(.70,.75,.144),
 'seal':(.22,.79,.11),'paint':(.79,.798,.101),'limewash':(1.81,.84,.098),
 'mortar':(.68,.874,.087),'lacquer':(.85,.74,.125),'canvas':(.28,.87,.073),
 'flake':(1.56,.803,.11),'varnish':(.82,.77,.125),'shale':(2.41,.85,.089)}
families={
 'salt_glass':'Coastal glazing|Glass|Sea glass|Fog glass|Tinted dome|Reflector|PV|Clear lights|Frost|Frosted',
 'brushed':'Chrome|Aluminium|Stainless|Brass|Smoke|Anodized white|Gold leaf',
 'patina':'Iron|Galvanized|Verdigris|Zinc|Galv|Bronze drip|Harbor',
 'cuticle':'Lanceolate|Sage|New leaf|Summer|Wax|Petal|Fig|Shade|Lime tip|Frond|Jacaranda|Juniper|Berry|Sun leaf|Myrtle|Salt sage|Oxalis|Shadow leaf|Shoot|Sheath|Moss',
 'reed':'Fescue|Sedge|Oat|Husk|Scar|Spent|Petiole|Gold blade|Leaf litter|Wrack',
 'sea':'Pacific water','breakers':'Swash|Froth|Foam','shore':'Damp|Shoal|Algae',
 'shell':'Bedrock|Siltstone|Grit|Pumice|Soapstone|Travertine','silt':'Sand|Ash',
 'ceramic':'Porcelain|Ceramic|Olive mosaic|Tile IV|Star glaze|Glazed accent|Amethyst|Inlay|Jade',
 'bitumen':'Mastic|Fissure|Seal','seal':'EPDM glazing seal|Basalt joint',
 'mortar':'Brick a|Brick b|Brick c|Grout|Mission|Tile roll|Ochre clay|Clay cap|Adobe strip|Wheel stop',
 'varnish':'Cedar|Oak|Ash heart|Cypress|Milled|Rosewood dust|Porch',
 'flake':'Line paint|Traffic|White drip|Deck chair|Lattice red',
 'lacquer':'Clay door|Blue door|Tower edge|Marine blue|Satin eggshell|Enamel|Reveal|Eaves',
 'canvas':'Gesso|Flax|Oatmeal|Canvas red',
 'limewash':'White render|Cameo|Bungalow|Dune|Bone|Lime|Coral|Breeze|Crema|Interior|Ochre'}
family={k:a for a,names in families.items()for k in names.split('|')}
def kind(k):
 if k=='Palm 70 Leaf rib':return 'cuticle'
 if k=='Palm 70 Filament':return 'reed'
 if k in ('Palm 70 Cortex','Palm 70 Sheath'):return 'varnish'
 if k=='IV70 pane':return 'salt_glass'
 if k.startswith('Tiller '):return 'reed'
 if k.startswith('IV70 '):
  return {'track':'brushed','flashing':'brushed','gasket':'seal','satin':'lacquer','chalk':'flake','soffit':'limewash','linen':'canvas','shade':'canvas'}.get(k[5:],'paint')
 if k.startswith('6570 ') and k!='6570 enamel':return 'reed' if k=='6570 lawn' else 'cuticle'
 plain=k.split('.')[0]
 if k.startswith('Pasadena'):return 'shale'
 return family.get(plain,'paint')
def make_map(key):
 # Bicubic periodic noise, ridges and directional abrasion. Linear data, never sRGB.
 n=512
 rng=np.random.default_rng(int.from_bytes(hashlib.sha256(key.encode()).digest()[:4],'little'))
 def field(x,y):
  src=Image.fromarray(np.pad(rng.standard_normal((y,x)).astype('f'),2,'wrap'))
  return np.asarray(src.resize((n,n),Image.Resampling.BICUBIC,box=(2,2,x+2,y+2)))
 v,u=np.mgrid[:n,:n]*np.float32(2*np.pi/n)
 scale,mid,sigma=types[key]
 small=field(356,327);body=field(15,18);broad=field(5,6)
 f=.52*body+.39*broad+.39*small
 if key=='salt_glass':
  f=.48*field(58,7)+.36*field(9,5)+.18*small+1.35*np.maximum(field(154,189)-1.08,0)
 elif key=='brushed':f=.68*field(6,408)+.287*field(11,110)+.32*broad+.22*small
 elif key=='patina':f=.59*body+.55*field(79,56)+.35*small
 elif key=='cuticle':f=.43*body+.41*field(95,6)+.44*np.sin(u*31+2.2*np.cos(v*4)+.68*broad)
 elif key=='reed':f=.48*field(98,5)+.44*field(231,12)+.24*small
 elif key in ('sea','shore','breakers'):
  f=.68*field(8,51)+.38*field(17,109)+.23*field(63,214)+.36*np.sin(11*v+1.03*body)
 elif key in ('shell','silt','shale','mortar','bitumen','flake'):
  f=.37*broad+.63*field(67,43)+.67*small+.32*np.maximum(body-.43,0)
 elif key=='ceramic':f=.34*broad+.47*body+.51*field(119,119)+.21*small
 elif key=='varnish':f=.55*field(123,9)+.5*field(46,7)+.41*small
 elif key=='canvas':f=.46*body+.44*np.sin(113*u)*np.cos(127*v)+.39*small
 elif key=='seal':f=.33*body+.56*field(128,171)+.35*small
 elif key=='lacquer':f=.36*broad+.45*field(9,84)+.43*small
 elif key=='limewash':f=.59*broad+.56*field(45,41)+.56*small
 value=np.uint8(np.round(255*np.clip(mid+sigma*f,.11,.997)))
 data=np.full((n,n,3),255,'u1');data[:,:,1]=value
 uri='maps/'+key+'-MR.png'
 Image.fromarray(data).save(out/uri,compress_level=2)
 return append('textures',dict(source=append('images',dict(uri=uri))))
def span(k,path):
 if k.startswith('6570 '):return .668 if path=='timber' else .44
 if k=='Lawn turf':return 1.69
 if k in ('Honey cane','Split cane','Dark cane','Fiber shadow'):return .39
 return {'clean_asphalt':2.94,'asphalt_01':1.92,'concrete_floor_01':1.49,
 'sparse_grass':2.47,'eucalyptus_bark':1.14,'lime':1.74,'grit':2.56,'fabric':.285,'timber':1.23}[path]
added={};manifest={};existing=0
for a in g['materials']:
 k=a['name'];p=a['pbrMetallicRoughness'];rough=p['roughnessFactor']
 if 'metallicRoughnessTexture' in p:
  index=p['metallicRoughnessTexture']['index'];uri=g['images'][g['textures'][index]['source']]['uri']
  f=Path(uri).stem.split('-')[0];s=span(k,f);existing+=1
  origin='derived' if f in ('lime','grit','timber','fabric') else 'scan'
 else:
  f=kind(k);s,mean,_=types[f];origin='derived'
  if f not in added:added[f]=make_map(f)
  index=added[f];uri=g['images'][g['textures'][index]['source']]['uri']
  p['metallicRoughnessTexture']={'index':index}
  p['roughnessFactor']=min(1.,max(.043,rough)/mean)
 manifest[k]=dict(uri=uri,family=f,scale=s,factor=p['roughnessFactor'],origin=origin)
# Preserve existing UVs. For unwrapped surfaces use a continuous metric projection.
# Choose the projection with the best minimum area for this material island.
planes=[]
for v in ((1,.73,.44),(.38,.66,1),(-.78,1,.61),(.413,-.32,1),(-.13,.84,-.48)):
 n=np.array(v);n/=np.linalg.norm(n);u=np.cross(n,[0,1,0]);u/=np.linalg.norm(u)
 planes.append(np.stack([u,np.cross(n,u)],axis=1).astype('f'))
def project(x,ids,s):
 tr=x[ids.reshape(-1,3)[::max(len(ids)//1000,1)]]
 normal=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0])
 normal/=np.linalg.norm(normal,axis=1,keepdims=True).clip(1.e-16)
 scores=[np.quantile(np.abs(normal@np.cross(m[:,0],m[:,1])),.10) for m in planes]
 best=planes[np.argmax(scores)]
 return (x@best/s).astype('<f4')
uvnew=0
with (out/'block.bin').open('ab') as data:
 for m in g['meshes']:
  for prim in m['primitives']:
   a=prim['attributes'];k=g['materials'][prim['material']]['name']
   if 'TEXCOORD_0' in a:continue
   uv=project(read(a['POSITION']),read(prim['indices']),manifest[k]['scale'])
   assert np.isfinite(uv).all() and uv.shape[1]==2
   view=append('bufferViews',dict(buffer=0,byteOffset=data.tell(),byteLength=uv.nbytes,target=34962))
   a['TEXCOORD_0']=append('accessors',dict(bufferView=view,count=len(uv),componentType=5126,type='VEC2'))
   data.write(uv.tobytes());uvnew+=1
 g['buffers'][0]['byteLength']=data.tell()
(out/'block.gltf').write_text(json.dumps(g,separators=(',',':'),allow_nan=False),'utf8')
(out/'finishes.json').write_text(json.dumps(manifest,indent=1),'utf8')
report=json.loads((source/'export.json').read_text())
report.update(maps=len(g['textures']),bytes=g['buffers'][0]['byteLength'],roughnessMaterials=len(manifest),newCoordinates=uvnew,roughnessMaps=len(set(a['uri'] for a in manifest.values())))
(out/'export.json').write_text(json.dumps(report,indent=2))
print('Preexisting maps on',existing,'materials.',report)
