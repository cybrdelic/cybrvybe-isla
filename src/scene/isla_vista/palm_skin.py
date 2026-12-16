"""Tissue coordinates are circumferential u and metric vertical v.
All three maps follow the same cracks, ridges, mineral bloom and leaf remnants."""
from pathlib import Path
import numpy as np,cv2,json,sys,shutil
from PIL import Image
root=Path(__file__).resolve().parents[3]
base=root/'renders/relief/assets/isla_vista'
lab=root/'renders/6570/palms/maps'
lab.mkdir(exist_ok=True,parents=True)
cv2.setNumThreads(2)
def asset(tag,data,srgb=False):
 if srgb:data=np.where(data<.0031308,12.92*data,1.055*np.maximum(data,0.)**(1/2.4)-.055)
 assert cv2.imwrite(str(lab/('palm70-'+tag+'.png')),np.uint8(np.clip(data*255+.5,0,255))[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])
def bind(tag):
 uri='maps/palm70-'+tag+'.png'
 shutil.copyfile(lab/Path(uri).name,base/uri)
 g['images'].append(dict(uri=uri));g['textures'].append(dict(source=len(g['images'])-1))
 return {'index':len(g['textures'])-1}
def generate(tag,size,seed):
 rng=np.random.default_rng(seed)
 def field(x,y=None):
  y=y or x
  a=rng.standard_normal((y,x)).astype('f')
  return np.asarray(Image.fromarray(np.pad(a,2,'wrap')).resize((size,size),Image.Resampling.BICUBIC,box=(2,2,x+2,y+2)))
 def sat(t):return np.clip(t,0.,1.)
 y,x=np.mgrid[:size,:size].astype('f')
 # Slight variation in bundle direction maintains continuous vascular lines.
 wx=x+.004*size*field(9,6)+.00078*size*field(31,21)
 wy=y+.0024*size*field(13,6)
 def grain(w,h):
  return cv2.remap(field(w,h),wx,wy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
 broad=grain(7,8);grainy=grain(343,171);fibers=grain(564,13);grain2=grain(154,9)
 strand=grain(928,56);fuzz=field(size)
 oxide=grain(24,27);chips=grain(164,204)
 salt=sat((.7*oxide+.51*chips+.22*grainy+.11*fuzz-.54)*2.3)
 bruise=sat((-.72*broad-.36*grain2+.19*grainy-.57)*2)
 slots=sat((grain(464,65)+.38*grain2+.27*grainy-1.51)*1.9)
 fissure=sat((.43-abs(grain(64,7)))*5)*sat((oxide+.38*grainy-.5)*1.7)
 cross=sat((grain(143,464)+.36*chips-1.73)*2)
 if tag=='cortex':
  weather=.064*broad+.084*oxide+.037*grain2+.044*fibers+.031*strand+.041*grainy+.035*fuzz+.107*salt-.161*slots-.107*fissure-.155*cross
  color=np.stack([.466+weather-.10*bruise,.416+weather-.153*bruise,.362+weather-.181*bruise],2)
  h=.00039*oxide+.00021*grain2+.000084*fibers+.000086*grainy+.000034*strand+.000028*fuzz+.00014*salt-.00042*slots-.00054*cross-.00081*fissure
  rough=.709+.05*oxide+.063*salt-.036*fibers+.1*slots+.068*fissure+.061*grainy
 elif tag=='sheath':
  weather=.077*grain2+.06*fibers+.045*strand+.031*grainy+.028*oxide-.094*fissure+.048*salt
  color=np.stack([.57+weather-.26*bruise,.41+weather-.125*bruise,.252+weather-.12*bruise],2)
  h=.00039*grain2+.000094*fibers+.000061*strand+.000032*grainy-.00046*slots-.00026*fissure
  rough=.55+.045*grain2+.065*grainy+.091*salt+.08*fissure
 else:
  # Four independent longitudinal strips per tile. The leaflet midrib and
  # folded lamina are modeled. These are the much smaller parallel veins.
  veins=grain(186,8);pulp=grain(574,27)
  lines=sat((veins-.7)*2)
  spot=sat((chips*.61+grain2*.32+oxide*.3-1.29)*3)
  weather=.032*broad+.033*pulp+.032*veins+.023*grainy+.066*lines-.23*spot
  color=np.stack([.74+weather+.14*spot,.81+weather,.62+weather-.1*spot],2)
  h=.000023*veins+.000009*pulp+.000012*lines-.000018*spot+.000003*grainy
  rough=.428+.043*pulp+.058*veins+.12*spot+.041*grainy
 h=np.clip(h,-.00399,.00399)
 # Signed height in metres. Sample an anti-aliased band in the mesh.
 # Leave only the residual in the tangent map. glTF has downward V.
 packed=np.uint16(np.rint(h*8192000+32768))
 assert cv2.imwrite(str(lab/('palm70-'+tag+'-height.png')),packed)
 h=packed.astype('f')/8192000-.004
 if tag!='leaf':
  from scipy.ndimage import gaussian_filter
  low=gaussian_filter(h,(22,13),mode='wrap')
  np.save(lab/(tag+'.npy'),low)
  h-=low
 spans=(.122,.69) if tag=='leaf' else (1.15,1.41)
 a,b=[(np.roll(h,1,d)-np.roll(h,-1,d))*(.5*size/span) for d,span in zip((1,0),spans)]
 n=np.stack((a,b,np.ones_like(h)),2);n/=np.linalg.norm(n,axis=2)[:,:,None]
 mr=np.zeros_like(n);mr[:,:,0]=1.;mr[:,:,1]=np.clip(rough,.25,.98)
 print(tag,size,'roughness mean,sd',round(float(rough.mean()),3),round(float(rough.std()),3),'rms tilt',round(float(np.sqrt(np.mean(np.degrees(np.arccos(n[:,:,2]))**2))),2))
 return asset(tag+'-color',np.maximum(.019,color),True),asset(tag+'-normal',n*.5+.5),asset(tag+'-mr',mr)
if '--prepare' in sys.argv:
 for tag,seed in [('cortex',654),('sheath',741),('leaf',870)]:generate(tag,2048,seed)
 sys.exit()
g=json.loads((base/'block.gltf').read_text());meta=json.loads((base/'finishes.json').read_text())
assert g['asset']['extras'].get('optics') and not g['asset']['extras'].get('palmSkin')
for tag,ior,names in [('cortex',1.47,['Palm 70 Cortex']),('sheath',1.45,['Palm 70 Sheath','Palm 70 Filament','Palm 70 Leaf rib']),('leaf',1.43,['6570 '+name for name in ('canopy','backlit','spring','spear','skirt')])]:
 albedo,normal,mr=[bind(tag+'-'+channel) for channel in ('color','normal','mr')]
 for m in g['materials']:
  if m['name'] not in names:continue
  p=m['pbrMetallicRoughness']
  assert p['metallicFactor']==0,m['name']
  tint=p['baseColorFactor'] if tag=='leaf' else [1.,1.,1.,1.]
  if m['name']=='Palm 70 Leaf rib':tint=[.45,.77,.28,1.]
  m.setdefault('extensions',{})['KHR_materials_ior']={'ior':ior}
  p.update(baseColorTexture=albedo,baseColorFactor=tint,roughnessFactor=1.,metallicRoughnessTexture=mr)
  m['normalTexture']=dict(**normal,scale=.98)
  meta[m['name']].update(factor=1.,scale=1.41,uri='maps/palm70-'+tag+'-mr.png',family='palm70-'+tag,ior=ior,tint=tint)
g['asset']['extras']['palmSkin']=1
report=json.loads((base/'export.json').read_text());report.update(maps=len(g['images']),roughnessMaps=len(set(v['uri']for v in meta.values())))
(base/'export.json').write_text(json.dumps(report,indent=2))
(base/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
(base/'finishes.json').write_text(json.dumps(meta,indent=1))
