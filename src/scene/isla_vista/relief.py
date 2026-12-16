"""Bake the block's street surface layers for the existing glTF renderer."""
from pathlib import Path
import json, shutil
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

root=Path(__file__).resolve().parents[3]
src=root/'renders/finished/assets/isla_vista'
out=root/'renders/relief/assets/isla_vista'
shutil.copytree(src/'maps',out/'maps',dirs_exist_ok=True)
for f in ('block.bin','cameras.txt','interior.txt','finishes.json'):
 shutil.copyfile(src/f,out/f)
g=json.loads((src/'block.gltf').read_text())
data=np.memmap(src/'block.bin','u1','r')
def read(i):
 a=g['accessors'][i]
 return np.frombuffer(data,'<f4',3*a['count'],g['bufferViews'][a['bufferView']]['byteOffset']).reshape(-1,3)
def add(key,value):
 g[key].append(value)
 return len(g[key])-1
def color(a,c):
 c=np.clip(c,0,1).astype('<f4')
 assert c.shape==read(a['POSITION']).shape and np.isfinite(c).all()
 index=add('bufferViews',dict(buffer=0,byteOffset=stream.tell(),byteLength=c.nbytes,target=34962))
 stream.write(c.tobytes())
 a['COLOR_0']=add('accessors',dict(bufferView=index,count=len(c),componentType=5126,type='VEC3'))
def texture(name,v):
 uri='maps/'+name+'.png'
 Image.fromarray(np.round(np.clip(v,0,1)*255).astype('uint8')).save(out/uri,compress_level=2)
 return dict(index=add('textures',dict(source=add('images',dict(uri=uri)))))
rng=np.random.default_rng(65706598)
n=1024
def band(x,y=None):
 y=y or x
 grid=Image.fromarray(np.pad(rng.normal(size=(y,x)).astype('f'),2,'wrap'))
 return np.asarray(grid.resize((n,n),Image.Resampling.BICUBIC,box=(2,2,x+2,y+2)))
def diffuse(label,v,tint):
 return texture(label,(np.maximum(v,.005)**(1/2.2))[...,None]*np.array(tint,dtype='f'))
def relief(label,h,span):
 dy,dx=[(np.roll(h,-1,i)-np.roll(h,1,i))*n/(2*span) for i in range(2)]
 d=np.stack([-dx,dy,np.ones_like(dx)],axis=-1)
 return texture(label,.5+.5*d/np.linalg.norm(d,axis=-1,keepdims=True))
# Mineral paste, sand and scouring. Diffuse values are linear reflectances.
bed=band(6);paste=band(13);grains=band(653);chips=band(277)
void=np.clip(chips-1.02,0,1)
v=.397+.046*bed+.049*paste+.041*band(61)+.066*grains-.25*void+.018*band(14,362)
paving=diffuse('scoured-walk',v,[1,.985,.953])
nose=diffuse('worn-nose',.337+.07*band(8)+.041*band(43)+.094*grains-.213*void,[1,.985,.94])
drain=diffuse('runoff',.19+.063*band(7)+.037*band(25)+.046*grains-.099*void,[1,.972,.923])
# Mineral bloom, small dents and broad trowel sweeps visible at street distance.
stroke=band(18,6)
sand=band(511)
pit=np.maximum(0,band(263)-.96)
stucco=diffuse('sand-coat',.84+.053*band(5)+.054*stroke+.065*band(52)+.076*sand-.17*pit,[1,1,1])
stucco_n=relief('sand-relief',.0014*stroke+.00074*band(80)+.0004*sand-.00065*pit,1.74)
for m in g['materials']:
 k=m['name'];p=m['pbrMetallicRoughness']
 if k.startswith('Cast ') or k in ('Drain pan','Kerb','Walk','Concrete','Concrete.001'):
  p['baseColorTexture']=drain if k=='Drain pan' else nose if k=='Kerb' else paving
  a={'Cast 0':.97,'Cast 1':.81,'Cast 2':1.,'Cast 3':.89}.get(k,.94)
  p['baseColorFactor']=[a,a,a,1.]
  m['normalTexture']['scale']=1.17
 if k.startswith('Render / ') or k.endswith(' finish'):
  p['baseColorTexture']=stucco
  m['normalTexture']=dict(**stucco_n,scale=.84)
 if k=='Chip seal':
  m['normalTexture']['scale']=1.28
  p['baseColorFactor']=[1.,1.,1.,1.]
 if k=='Ash':p['baseColorFactor']=[.043,.036,.028,1.]
 if k in ('Lanceolate','Summer','Shade','Frond','Sage','Sedge'):
  p['baseColorFactor']=[*(np.minimum(1,np.array(p['baseColorFactor'][:3])*[1.81,1.6,1.13]).tolist()),1.]
# Measured station vertices identify rebates and gutters, including sloped driveway transitions.
def group(mesh):
 for prim in mesh['primitives']:
  a=prim['attributes']
  yield g['materials'][prim['material']]['name'],a,read(a['POSITION'])
def mottled(x,z):
 return np.sin(2.48*x+.537*z+np.sin(5*z))*.079+np.cos(.92*x-3.1*z)*.084+np.sin(17.3*x+11.1*z)*.054
curb=next(m for m in g['meshes'] if m['name']=='G | Rolled gutter and returns')
kerbPoints=np.concatenate([v for k,a,v in group(curb) if k in ('Kerb','Fire lane')])
edge=cKDTree(kerbPoints[:,[0,2]])
wall_xz=np.concatenate([v[:,[0,2]] for mesh in g['meshes'] if 'Capped garden wall' in mesh['name'] for k,a,v in group(mesh)])
footing=cKDTree(wall_xz)
with (out/'block.bin').open('ab') as stream:
 for mesh in g['meshes']:
  label=mesh['name']
  if not (label.startswith('G |') or 'Capped garden wall' in label):continue
  joints=[v for k,a,v in group(mesh) if k=='Ash']
  if joints:seams=cKDTree(np.concatenate(joints))
  for k,a,pos in group(mesh):
   x,y,z=pos.T
   if k.startswith('Cast ') or k in ('Kerb','Drain pan'):
    up=np.abs(read(a['NORMAL'])[:,1])
    base=.9+mottled(x,z)
    if joints:
     d=seams.query(pos,distance_upper_bound=.1)[0]
     base*=1-.54*np.exp(-d/.019)
    if k=='Kerb':
     base*=.32+.68*up
    elif k=='Drain pan':
     d=edge.query(pos[:,[0,2]],distance_upper_bound=.6)[0]
     base*=1-.54*np.exp(-d/.088)
    else:
     d=footing.query(pos[:,[0,2]],distance_upper_bound=.65)[0]
     base*=(.57+.43*up)*(1-.52*np.exp(-d/.141))
    color(a,base[:,None]*[1.,.997,.996])
   elif k=='Chip seal':
    original=read(a['COLOR_0'])
    d=edge.query(pos[:,[0,2]],distance_upper_bound=1.8)[0]
    wash=1.-.4*np.exp(-d/.54)
    color(a,original*(wash*(1.+1.7*mottled(x,z)))[:,None])
   elif 'Capped garden wall' in label:
    # Dirt at the footing and runoff underneath the projecting cap.
    level=(y-y.min())/np.ptp(y)
    coat=.92+.6*mottled(x,z)-.57*np.exp(-level/.16)-.21*np.exp(-((level-.82)/.06)**2)
    color(a,coat[:,None]*[1,.99,.96])
 g['buffers'][0]['byteLength']=stream.tell()
(out/'block.gltf').write_text(json.dumps(g,separators=(',',':'),allow_nan=False))
report=json.loads((src/'export.json').read_text())
report.update(bytes=g['buffers'][0]['byteLength'],maps=len(g['textures']))
(out/'export.json').write_text(json.dumps(report,indent=2))
print(report)
