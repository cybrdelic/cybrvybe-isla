"""Check saved channels, factors, byte ranges, UV and independent geometry invariants."""
from pathlib import Path
import json,sys,collections
from PIL import Image
import numpy as np
engine=Path(__file__).resolve().parents[3]
stage=engine/('renders/relief' if '--relief' in sys.argv else 'renders/finished')
base=(engine if '--installed' in sys.argv else stage)/'assets/isla_vista'
source=engine/'renders/candidate/assets/isla_vista'
g=json.loads((base/'block.gltf').read_text())
prior=json.loads((source/'block.gltf').read_text())
meta=json.loads((base/'finishes.json').read_text())
data=np.memmap(base/'block.bin','u1','r')
assert len(data)==g['buffers'][0]['byteLength']
if '--relief' in sys.argv:
 assert (base/'maps/coastal.hdr').stat().st_size > 8192
 for im in g['images']:
  with Image.open(base/im['uri']) as pic:pic.verify()
assert g['nodes']==prior['nodes']
assert g['accessors'][:len(prior['accessors'])]==prior['accessors']
import hashlib
repair=g['materials'][-1]['name']=='6570 repair'
road=repair or g['materials'][-1]['name']=='6570 asphalt'
tail=['6570 ochre','6570 broom','6570 rolled']+(['6570 asphalt'] if road else [])+(['6570 repair'] if repair else [])
front='--installed' in sys.argv and [m['name'] for m in g['materials'][-len(tail):]]==tail
if front:
 record=json.loads((base/'frontage-build.json').read_text())
 assert hashlib.sha256((base/'block.gltf').read_bytes()).hexdigest()==record['scene']
 assert hashlib.sha256(data).hexdigest()==record['binary']
 original=engine/'renders/6570/growth/before-frontage/assets/isla_vista'
 original_g=json.loads((original/'block.gltf').read_text())
 district=record.get('district',{})
 assert len(g['materials'])-len(tail)==len(original_g['materials'])
 for m,old in zip(g['materials'],original_g['materials']):
  assert m['name']==old['name']
  if m['name'] not in district:assert m==old
  else:
   assert m['pbrMetallicRoughness']['baseColorTexture']['index']!=old['pbrMetallicRoughness']['baseColorTexture']['index']
 assert g['accessors'][:len(original_g['accessors'])]==original_g['accessors']
 with open(original/'block.bin','rb') as f:
  assert hashlib.file_digest(f,'sha256').digest()==hashlib.sha256(data[:original_g['buffers'][0]['byteLength']]).digest()
with open(source/'block.bin','rb') as f:
 assert hashlib.file_digest(f,'sha256').digest()==hashlib.sha256(data[:prior['buffers'][0]['byteLength']]).digest()
def read(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
 n={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
 assert v['byteLength']==n*4*a['count']
 return np.frombuffer(data,'<u4' if n==1 else '<f4',n*a['count'],v['byteOffset']).reshape(-1,n)
channels={};origins=collections.Counter()
for i,m in enumerate(g['materials']):
 p=m['pbrMetallicRoughness'];k=m['name'];f=meta[k]
 if '--relief' in sys.argv:
  assert 'normalTexture' in m and 'baseColorTexture' in p,k
  for info in [m['normalTexture'],p['baseColorTexture']]:
   assert info.get('texCoord',0)==0 and 0<=info['index']<len(g['textures'])
 t=p['metallicRoughnessTexture'];assert t.get('texCoord',0)==0
 uri=g['images'][g['textures'][t['index']]['source']]['uri']
 metal=0 if front and i>=len(prior['materials']) else prior['materials'][i]['pbrMetallicRoughness']['metallicFactor']
 assert uri==f['uri'] and p['roughnessFactor']>0 and p['metallicFactor']==metal
 if uri not in channels:
  a=np.asarray(Image.open(base/uri).convert('RGB'))
  ch=a[:,:,1];channels[uri]=dict(min=int(ch.min()),max=int(ch.max()),sd=float(ch.std()),blue=int(a[:,:,2].min()))
 r=channels[uri]
 assert r['max']>r['min'] and r['sd']>.5,(uri,r)
 if p['metallicFactor']>0:assert r['blue']==255,k
 origins[f['origin']]+=1
seen=set();groups=0;bad=[];tris=0
assert len(g['meshes'])==len(prior['meshes'])
for j,m in enumerate(g['meshes']):
 changed=front and m!=original_g['meshes'][j]
 if changed:
  assert m['name']==original_g['meshes'][j]['name']
  changed_family=any(g['materials'][p['material']]['name'] in district for p in m['primitives'])
  assert changed_family or (road and m['name'] in {'G | Running surface','G | Asphalt joints'}) or m['name'].startswith(('6570 / ','6570 | Sod tillers')) or m['name'] in {
   'G | Rolled gutter and returns','G | Tooled panels','G | Driveway entries',
   'G | Tooled perimeter','G | Paving edge returns'} or (record.get('distress') and m['name'] in {'G | Windrow','T | Verge'})
  if m['name']=='T | Verge' and record.get('distress'):
   # Removing rooted clumps may only drop existing triangles. All positions,
   # UVs, vertex grouping, wind-driven attributes and materials stay unchanged.
   for p,q in zip(m['primitives'],original_g['meshes'][j]['primitives']):
    assert p['attributes']==q['attributes'] and p['material']==q['material']
    assert g['accessors'][p['indices']]['count']<=g['accessors'][q['indices']]['count']
 for l,p in enumerate(m['primitives']):
  if not changed:
   old=prior['meshes'][j]['primitives'][l]
   assert all(p[k]==old[k] for k in ('material','indices'))
   assert all(p['attributes'][k]==old['attributes'][k] for k in ('POSITION','NORMAL'))
  else:
   pts=read(p['attributes']['POSITION']);normals=read(p['attributes']['NORMAL'])
   assert pts.shape==normals.shape and np.isfinite(pts).all() and np.isfinite(normals).all()
  if 'COLOR_0' in p['attributes']:
   c=read(p['attributes']['COLOR_0'])
   assert len(c)==g['accessors'][p['attributes']['POSITION']]['count'] and np.isfinite(c).all() and c.min()>=0 and c.max()<=1
  groups+=1
  attrs=p['attributes'];ids=read(p['indices']).reshape(-1,3)
  seen.add(p['material']);x=read(attrs['POSITION']);uv=read(attrs['TEXCOORD_0'])
  assert len(x)==len(uv) and ids.max()<len(x) and np.isfinite(uv).all()
  if np.max(np.ptp(uv,axis=0))<1.e-7:bad.append([m['name'],g['materials'][p['material']]['name']])
  tris+=len(ids)
unused={m['name'] for i,m in enumerate(g['materials']) if i not in seen}
assert unused==({'6570 spear','6570 skirt','6570 spring','6570 backlit'} if front else set()),unused
result=dict(mapped=len(seen),images=len(channels),origins=origins,groups=groups,uniqueTriangles=tris,zeroUV=bad)
print(str(result)[:530])
assert not bad
(base/'coverage.json').write_text(json.dumps(dict(**result,channels=channels),indent=2))
