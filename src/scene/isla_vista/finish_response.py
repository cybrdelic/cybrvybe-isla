"""Run after relief.py. Build synchronized local channels in linear light and metric height."""
from pathlib import Path
import numpy as np,json,cv2,sys,hashlib
from PIL import Image
root=Path(__file__).resolve().parents[3]
base=root/'renders/relief/assets/isla_vista'
g=json.loads((base/'block.gltf').read_text())
meta=json.loads((base/'finishes.json').read_text())
rng=np.random.default_rng(657018)
# Geometry-only reruns can reuse the exact maps if both the generator and
# source MR bytes match. Always rebuild the glTF bindings on the fresh export.
stamp=hashlib.sha256(Path(__file__).read_bytes())
for name in sorted(set(v['uri'] for v in meta.values())):
 stamp.update((base/name).read_bytes())
cache=base/'response-files.json'
reuse=False
if '--reuse' in sys.argv and cache.exists():
 record=json.loads(cache.read_text())
 reuse=record['input']==stamp.hexdigest() and all((base/n).exists() and hashlib.sha256((base/n).read_bytes()).hexdigest()==h for n,h in record['output'].items())
def previous(label,has_r):
 def image(suffix):
  name='maps/'+label+'-'+suffix+'.png'
  assert name in record['output']
  g['images'].append(dict(uri=name));g['textures'].append(dict(source=len(g['images'])-1))
  return dict(index=len(g['textures'])-1)
 return image('base'),image('normal'),image('response') if has_r else None
def octave(n,x,y=None):
 y=y or x
 t=Image.fromarray(np.pad(rng.normal(size=(y,x)).astype('f'),2,'wrap'))
 return np.array(t.resize((n,n),Image.Resampling.BICUBIC,box=(2,2,x+2,y+2)))
def tex(name,data):
 uri='maps/'+name+'.png'
 if data.ndim==2:data=np.repeat(data[:,:,None],3,axis=2)
 buf=np.uint8(np.rint(255*np.clip(data,0,1)))
 assert cv2.imwrite(str(base/uri),buf[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])
 g['images'].append(dict(uri=uri));g['textures'].append(dict(source=len(g['images'])-1))
 return dict(index=len(g['textures'])-1)
def normal(height,meters):
 y,x=[(np.roll(height,1,i)-np.roll(height,-1,i))*(.5*height.shape[0]/meters)for i in range(2)]
 v=np.stack([x,-y,np.ones_like(x)],axis=-1)
 return .5+.5*v/np.maximum(.0001,np.linalg.norm(v,axis=2)[:,:,None])
def write(key,value,h,scale,r=None,tint=(1,1,1)):
 a=tex(key+'-base',np.maximum(.001,value[:,:,None]*np.array(tint,'f'))**(1/2.2))
 n=tex(key+'-normal',normal(h,scale))
 mr=None
 if r is not None:
  x=np.ones((*h.shape,3),'f');x[:,:,1]=r
  mr=tex(key+'-response',x)
 return a,n,mr
def apply(m,triplet,label):
 a,n,mr=triplet;p=m['pbrMetallicRoughness'];k=m['name'];d=meta[k]
 p['baseColorTexture']=a;m['normalTexture']=dict(**n,scale=1.)
 if mr:
  p['metallicRoughnessTexture']=mr
  p['roughnessFactor']=1.
  d.update(factor=1.,origin='derived',uri='maps/'+label+'-response.png',family=label)
# The same porosity, sand and trowel fields drive all three channels.
def architectural(label,span):
 n=2048
 def f(x,y=None):return octave(n,x,y)
 blot=f(5);ripple=f(22);fine=f(154);mineral=f(689)
 cleft=np.clip(.49*f(38)+.74*f(235)+.42*mineral-.67,0,1)
 if label=='float':
  scuff=f(27,7);pull=f(203,9)
  pigment=.872+.043*blot+.024*scuff+.038*ripple+.039*mineral-.136*cleft
  h=.0004*scuff+.00031*fine+.000103*mineral-.00027*cleft+.000067*pull
  r=.766+.058*ripple+.045*scuff-.044*fine+.049*mineral+.127*cleft
  return write(label,pigment,h,span,r)
 if label in ('pan','curb','cement'):
  stone=np.clip(f(201)*1.6+.4*f(78)-.7,0,1)
  streak=f(9,262);wear=f(9,3)
  grit=.09*mineral-.18*cleft+.059*fine+.06*blot+.063*ripple
  level={'pan':.147,'curb':.222,'cement':.386}[label]
  h=.0017*blot+.00117*ripple+.00075*f(61)+.00046*fine+.00019*mineral-.00068*cleft+.00069*stone+.000103*streak
  r=.721+.065*blot+.077*ripple-.087*stone+.105*cleft+.042*wear+.036*streak+.032*mineral
  return write(label,level*(1+2.04*grit+.142*wear+.057*streak-.18*stone),h,span,r,(1.035,1.,.932))
 grain=f(24,4);stain=f(64,9);fibre=f(442,17)
 pattern=.68*grain+.51*stain+.46*fibre+.165*ripple
 if label=='cane':
  return write(label,.72+.213*pattern,.000111*fibre+.000138*stain+.00033*grain,span,.498-.14*pattern+.049*mineral)
 return write(label,.744+.187*pattern-.108*cleft,.00017*fibre+.000315*stain+.00052*grain-.00034*cleft,span,.754-.12*pattern+.081*cleft+.032*mineral)
sets={}
for label,span in [('float',1.74),('cement',1.49),('curb',1.49),('pan',1.49),('cedar',.668),('cane',.39)]:
 sets[label]=previous(label,True) if reuse else architectural(label,span)
for m in g['materials']:
 k=m['name'];p=m['pbrMetallicRoughness'];d=meta[k];fam=d['family']
 label=None
 if k in ('Render / Tangerine','IV70 shell','IV70 return'):label='float'
 elif k.startswith('Cast '):label='cement'
 elif k=='Kerb':label='curb'
 elif k=='Drain pan':label='pan'
 elif k.startswith('6570 cedar'):label='cedar'
 elif k in ('Honey cane','Split cane','Dark cane','Fiber shadow'):label='cane'
 if label:
  apply(m,sets[label],label)
  if label=='float':p['baseColorFactor']=[.91,.377,.149,1]
  continue
 if 'normalTexture' in m:continue
 if reuse and fam not in sets:sets[fam]=previous('finish-'+fam,False)
 # Complete previously scalar surfaces from their own material wear field.
 if fam not in sets:
  r=np.array(Image.open(base/d['uri']).convert('RGB'),dtype='f')[:,:,1]/255
  v=(r-r.mean())/max(r.std(),.02);n=r.shape[0]
  amp,contrast=.00011,.055
  if fam in ('brushed','lacquer','seal','ceramic','paint'):amp,contrast=.000026,.024
  elif fam in ('patina','flake','limewash','mortar'):amp,contrast=.00032,.078
  elif fam=='salt_glass':amp,contrast=.000009,.007
  elif fam in ('sea','breakers'):amp,contrast=.012,.193
  elif fam in ('shell','shale','silt','shore'):amp,contrast=.00135,.184
  elif fam in ('cuticle','reed'):amp,contrast=.000032,.158
  elif fam=='varnish':amp,contrast=.00015,.138
  a=octave(n,11);b=octave(n,57);c=octave(n,223)
  value=1.-1.15*contrast+contrast*(.72*a+.49*b-.72*v+.42*c)
  height=amp*(.65*v+1.5*a+.64*b+.27*c)
  sets[fam]=write('finish-'+fam,value,height,d['scale'])
 apply(m,sets[fam],fam)
 if fam in ('cuticle','reed'):
  p['baseColorFactor']=[*(np.minimum(1,np.array(p['baseColorFactor'][:3])*[1.18,1.14,1.07]).tolist()),1.]
# Drop unused glTF slots so image counts represent actual shader inputs.
slots=[t for m in g['materials']for t in [m['normalTexture'],m['pbrMetallicRoughness']['metallicRoughnessTexture'],m['pbrMetallicRoughness']['baseColorTexture']]]
indices=sorted(set(t['index']for t in slots))
mapping={old:new for new,old in enumerate(indices)}
for t in {id(t):t for t in slots}.values():t['index']=mapping[t['index']]
g['images']=[g['images'][g['textures'][i]['source']]for i in indices]
g['textures']=[dict(source=i) for i in range(len(indices))]
(base/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
(base/'finishes.json').write_text(json.dumps(meta,indent=1))
report=json.loads((base/'export.json').read_text())
report.update(maps=len(indices),roughnessMaps=len(set(v['uri'] for v in meta.values())),fullPBR=len(slots)//3)
(base/'export.json').write_text(json.dumps(report,indent=2))
generated=[i['uri'] for i in g['images'] if i['uri'].endswith(('-normal.png','-response.png','-base.png'))]
cache.write_text(json.dumps(dict(input=stamp.hexdigest(),output={n:hashlib.sha256((base/n).read_bytes()).hexdigest()for n in generated}),indent=1))
print(report)
