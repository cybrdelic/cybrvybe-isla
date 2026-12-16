"""Retain full front stampings from a high fidelity Willys export, preserving rig, textures and other LODs."""
import struct,json,sys,copy
from pathlib import Path
def read(p):
 raw=p.read_bytes()
 length=struct.unpack_from('<I',raw,12)[0]
 doc=json.loads(raw[20:20+length])
 assert len(doc['buffers'])==1
 return doc,bytearray(raw[28+length:])
def restore(low,high,target):
 a,bin0=read(low)
 b,bin1=read(high)
 def primitive(g,n):
  items=g['meshes'][n['mesh']]['primitives']
  assert len(items)==1
  return items[0]
 def clone(index):
  acc=copy.deepcopy(b['accessors'][index])
  view=copy.deepcopy(b['bufferViews'][acc['bufferView']])
  assert view.get('buffer',0)==0 and 'sparse' not in acc
  start=view.get('byteOffset',0)
  bin0.extend(bytes(-len(bin0)%4))
  view['byteOffset']=len(bin0)
  bin0.extend(bin1[start:start+view['byteLength']])
  acc['bufferView']=len(a['bufferViews'])
  a['bufferViews'].append(view)
  a['accessors'].append(acc)
  return len(a['accessors'])-1
 nodes={n['name']:n for n in b['nodes']}
 changes=[]
 for n in a['nodes']:
  if n['name'].startswith('Chassis_Body__') and n['name'].split('_')[-1] in {'dark','black','paint','metal','iron'}:
   from willys_frame import restore_frame
   pair=restore_frame(a,bin0,primitive(a,n),b,bin1,primitive(b,nodes[n['name']]))
   if pair:changes.append((n['name'],*pair))
  if not n['name'].startswith('Chassis_Front__'):continue
  original=nodes[n['name']]
  for t in ('matrix','translation','scale','rotation'):assert n.get(t)==original.get(t)
  p=primitive(a,n);q=primitive(b,original)
  assert p['attributes'].keys()==q['attributes'].keys()
  before=a['accessors'][p['indices']]['count']//3
  after=b['accessors'][q['indices']]['count']//3
  if after<=before:continue
  for key in ['min','max']:
   old=a['accessors'][p['attributes']['POSITION']][key]
   new=b['accessors'][q['attributes']['POSITION']][key]
   assert max(abs(x-y) for x,y in zip(old,new))<.045,(n['name'],old,new)
  changes.append([n['name'],before,after])
  p['indices']=clone(q['indices'])
  p['attributes']={k:clone(i) for k,i in q['attributes'].items()}
 if not changes:return
 bin0.extend(bytes(-len(bin0)%4))
 a.setdefault('extras',{})['islaSurfaceRevision']=2
 a['buffers'][0]['byteLength']=len(bin0)
 payload=json.dumps(a,separators=(',',':')).encode()
 payload+=b' '*(-len(payload)%4)
 dest=target.with_suffix('.tmp')
 dest.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(payload)+28+len(bin0),len(payload),b'JSON')+payload+struct.pack('<I4s',len(bin0),b'BIN\0')+bin0)
 g,_=read(dest)
 total=sum(g['accessors'][p['indices']]['count']//3 for m in g['meshes'] for p in m['primitives'])
 print(changes,total)
 dest.replace(target)
 if target.stem=='willys_mb_rt':
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/scene/isla_vista'))
  from finish_vehicle_asset import finish
  total=finish(target)
 if target.with_name('vehicles_rig.json').exists():
  f=target.with_name('vehicles_rig.json')
  rig=json.loads(f.read_bytes())
  rig[target.stem].update(tris=total,size_mb=round(target.stat().st_size/1e6,2))
  f.write_text(json.dumps(rig,indent=2))
if __name__=='__main__':restore(*map(Path,sys.argv[1:]))
