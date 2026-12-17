"""Finish the staged texture set once, before install. Read existing RGB as sRGB and MR/normal as data."""
from pathlib import Path
import cv2,json,hashlib
import numpy as np
cv2.setNumThreads(2)
root=Path(__file__).resolve().parents[3]
base=root/'renders/relief/assets/isla_vista'
g=json.loads((base/'block.gltf').read_text())
meta=json.loads((base/'finishes.json').read_text())
assert 'optics' not in g['asset'].get('extras',{})
def path(t):
 return g['images'][g['textures'][t['index']]['source']]['uri']
def write(tag,rgb):
 name='maps/physical-'+tag+'.png'
 assert cv2.imwrite(str(base/name),np.uint8(np.clip(rgb*255+.5,0,255))[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])
 return name
def decode(uri):
 return cv2.imread(str(base/uri))[:,:,::-1].astype('f')/255
def field(n,x,y):
 return cv2.resize(rng.normal(size=(y,x)).astype('f'),(n,n),interpolation=cv2.INTER_CUBIC)
# Material-specific variation follows each existing finish. Avoid a common bump across optics and opaque surfaces.
remapped={};stats={};seen=set()
for m in g['materials']:
 k=m['name'];p=m['pbrMetallicRoughness'];f=meta[k]['family']
 a,n,mr=[path(t) for t in (p['baseColorTexture'],m['normalTexture'],p['metallicRoughnessTexture'])]
 if k in ('IV70 pane','Coastal glazing','Glass','Sea glass','Sea glass.001','Clear lights'):
  m['normalTexture']['scale']=.018
  p['baseColorFactor']=[.976,.994,.990,1]
  if k!='IV70 pane':m['extensions']['KHR_materials_transmission']['transmissionFactor']=.992
  meta[k]['factor']=p['roughnessFactor']=.042
 elif f in ('reed','cuticle'):
  c=np.array(p['baseColorFactor'][:3]);lum=c@[.213,.715,.072]
  p['baseColorFactor']=[*(.81*c+.19*lum).tolist(),1.]
  m['normalTexture']['scale']=.55
 elif k=='IV70 shell' or k=='Render / Tangerine':
  p['baseColorFactor']=[.804,.338,.132,1]
 elif k=='IV70 return':p['baseColorFactor']=[.674,.274,.111,1]
 if f=='salt_glass':continue
 if a in seen:continue
 seen.add(a)
 rng=np.random.default_rng(int(hashlib.sha256(a.encode()).hexdigest()[:8],16))
 color=decode(a)
 size=color.shape[0]
 if color.shape[1]!=size:continue
 # Break up the manufactured surfaces below 1 mm. Existing grain stays at its metric scale.
 N=max(1024,size) if f in ('flake','lacquer','brushed','paint') else size
 if N!=size:color=cv2.resize(color,(N,N))
 pigment=np.power(color,2.2)
 detail=field(N,max(2,N//3),max(2,N//3))
 fleck=np.maximum(detail-1.14,0)
 if f in ('brushed','lacquer','flake','paint','varnish'):
  signal=.31*field(N,13,248)+.47*field(N,169,24)+.58*detail-1.48*fleck
  strength=.033 if f in ('brushed','lacquer') else .064
 elif f in ('cuticle','reed','canvas','fabric'):
  signal=.50*field(N,122,8)+.20*field(N,43,18)+.23*detail
  strength=.10
 else:
  signal=.46*field(N,43,42)+.57*detail-1.26*fleck
  strength=.085 if f in ('float','cement','lime','curb','grit','pan','cedar','cane') else .05
 local=pigment-cv2.GaussianBlur(pigment,(11,11),2.1)
 pigment=np.clip((pigment+.29*local)*(1.+strength*signal[:,:,None]),0,1)
 tag=Path(a).stem
 remapped[a]=write(tag+'-c',np.power(pigment,1/2.2))
 if n not in remapped:
  v=decode(n)*2-1
  if v.shape[:2]!=(N,N):v=cv2.resize(v,(N,N))
  relief=.014 if f in ('reed','cuticle','brushed','fabric','canvas') else .065 if f in ('float','cement','curb','grit','lime','pan') else .029
  v[:,:,0]+=relief*(np.roll(signal,1,axis=1)-np.roll(signal,-1,axis=1))
  v[:,:,1]+=relief*(np.roll(signal,-1,axis=0)-np.roll(signal,1,axis=0))
  v/=np.maximum(np.linalg.norm(v,axis=2)[:,:,None],.0001)
  remapped[n]=write(tag+'-n',.5+.5*v)
 if mr not in remapped:
  r=decode(mr);h,w=r.shape[:2]
  delta=cv2.resize(signal,(w,h),interpolation=cv2.INTER_AREA)
  r[:,:,1]=np.clip(r[:,:,1]-.046*delta,.06,.98)
  remapped[mr]=write(tag+'-r',r)
 stats[a]=[N,round(float(pigment.mean()),4)]
for i in g['images']:i['uri']=remapped.get(i['uri'],i['uri'])
for k,d in meta.items():d['uri']=remapped.get(d['uri'],d['uri'])
g['asset']['extras']=dict(optics=1)
(base/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
(base/'finishes.json').write_text(json.dumps(meta,indent=1))
(root/'renders/6570/fabric/textures.json').write_text(json.dumps(stats,indent=1))
print(len(stats),'surface families',len(remapped),'maps',flush=True)
