"""Check the delivered maps against encoded metric heights and actual bindings."""
import numpy as np, cv2, json, re
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[3]
p=root/'renders/6570/palms'
out=root/'assets/isla_vista'
g=json.loads((out/'block.gltf').read_text())
def uri(slot):return out/g['images'][g['textures'][slot['index']]['source']]['uri']
def read(path):
 a=cv2.imread(str(path),-1)
 assert a.shape[:2]==(2048,2048)
 return a
def label(x,y,s,sz=18):
 ink.text((x,y),s,font=ImageFont.truetype('segoeuib.ttf',sz),fill='#e9f1f1')
sheet=Image.new('RGB',(1392,1110),'#111921')
ink=ImageDraw.Draw(sheet)
label(28,16,'6570   /   Palm surfaces       •       Native 2048 × 2048',27)
for j,name in enumerate(['Color','Height   /   ±1 mm display','Residual normal','Roughness']):
 label(28+j*338,66,name)
stats={}
for i,tag in enumerate(('cortex','sheath','leaf')):
 prefix='palm70-'+tag
 mats=[m for m in g['materials'] if uri(m['normalTexture']).stem==prefix+'-normal']
 assert len(mats)==[1,3,5][i]
 for m in mats:
  mr=m['pbrMetallicRoughness'];assert mr['metallicFactor']==0
  assert uri(mr['baseColorTexture']).stem==prefix+'-color'
  assert uri(mr['metallicRoughnessTexture']).stem==prefix+'-mr'
  ior=m['extensions']['KHR_materials_ior']['ior']
 height=read(p/'maps'/(prefix+'-height.png'));assert height.dtype==np.uint16
 h=(height.astype('f')-32768)/8192000
 c=read(uri(mr['baseColorTexture']))[:,:,::-1]
 n=read(uri(m['normalTexture']))[:,:,::-1]
 packed=read(uri(mr['metallicRoughnessTexture']))
 assert not packed[:,:,0].any()
 rough=packed[:,:,1];assert np.std(rough)>5
 residual=h-np.load(p/'maps'/(tag+'.npy')) if i<2 else h
 sy,sx=np.gradient(residual,*([1.41/2048,1.15/2048] if i<2 else [.69/2048,.122/2048]))
 unit=np.stack([-sx,-sy,np.ones_like(h)],2)
 unit/=np.linalg.norm(unit,axis=2)[:,:,None]
 err=np.abs((n[1:-1,1:-1].astype('f')/127.5-1)-unit[1:-1,1:-1]).max()
 assert err < .0041,err
 stats[tag]=dict(materials=[m['name'] for m in mats],maxNormalError=float(err),F0=((ior-1)/(ior+1))**2,roughness=float(rough.mean()/255))
 label(28,100+i*333,tag.title()+'      /      IOR %.2f      ·      normal incidence %.2f%%'%(ior,100*stats[tag]['F0']))
 for j,a in enumerate([c,np.uint8(np.clip(128+127000*h,0,255)),n,rough]):
  sheet.paste(Image.fromarray(a).crop((476,530,1116,1106)).resize((320,288),Image.Resampling.LANCZOS),(28+j*338,133+i*333))
sheet.save(p/'channels.jpg',quality=94)
for name in ['earlier','updated','sunset','repeat']:
 file=p/name/'shots.log'
 if not file.exists():continue
 log=file.read_text(errors='ignore')
 times=np.array([int(x)/28 for x in re.findall('OK shot static frames=28 wall_ms=([0-9]+)',log)][:7][1:])
 assert 'OK bye' in log and len(times)==6
 stats[name]=dict(medianMs=float(np.median(times)),minMs=float(times.min()),maxMs=float(times.max()))
(p/'validation.json').write_text(json.dumps(stats,indent=1))
print(stats)
