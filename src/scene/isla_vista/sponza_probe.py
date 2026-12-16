"""Local Aether v1 materials. Compare decoded channels, then substitute only in an isolated test file."""
from pathlib import Path
import struct,json,shutil,sys
from PIL import Image
import numpy as np
root=Path(__file__).resolve().parents[3]
lab=root/'renders/6570'
stage=root/'renders/relief/assets/isla_vista'
pack=root/'../cybrvybe-engine/assets/intel_sponza/NewSponza_Main_glTF_003.gltf.aether'
def parse(path):
 with path.open('rb') as f:
  def read(fmt):return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))
  def string():
   size,=read('I');assert size<4096
   return f.read(size).decode('utf8',errors='replace')
  h=read('8sIIQq4f4I6f');assert h[:2]==(b'AETHPACK',1)
  tex=[]
  for j in range(h[9]):
   name=string();w,hh,levels,srgb,fmt,n=read('IIIBBQ')
   tex.append((name,w,hh,srgb,fmt,f.tell(),n));f.seek(n,1)
  mats={}
  for j in range(h[10]):
   name=string();v=read('24f4iI3fI2fI')
   mats[name]=dict(rgb=v[:3],rough=v[16],metal=v[17],ior=v[18],trans=v[19],tex=v[24:27],proc=v[28],strength=v[30],authored=v[-1])
 return tex,mats
def load(path,t):
 name,w,h,srgb,fmt,offset,n=t
 with path.open('rb')as f:
  f.seek(offset)
  if fmt==0:im=Image.frombytes('RGBA',(w,h),f.read(w*h*4))
  else:
   size=w*h//2 if fmt==1 else w*h
   im=Image.frombytes('RGBA',(w,h),f.read(size),'bcn',(1 if fmt==1 else 3,))
 return im.convert('RGB')
def metrics(ims,m):
 cols,norm,rough=ims
 result={'data':m,'pixels':[a.width for a in ims]}
 a=np.asarray(cols.resize((512,512)),dtype='f')/255
 a=np.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4)*np.array(m['rgb'])
 lum=a@[.2126,.7152,.0722]
 result['linearAlbedo']=[float(lum.mean()),float(lum.std())]
 r=np.asarray(rough.resize((512,512)),dtype='f')[:,:,1]*m['rough']/255
 result['roughness']=[float(r.mean()),float(r.std())]
 result['normalRmsDegrees']={}
 for size in [512,128,64,32]:
  v=np.asarray(norm.resize((size,size),Image.Resampling.BOX),dtype='f')/127.5-1
  v[:,:,:2]*=m['strength']
  a=np.degrees(np.arctan2(np.linalg.norm(v[:,:,:2],axis=2),np.maximum(.01,v[:,:,2])))
  result['normalRmsDegrees'][size]=float(np.sqrt(np.mean(a*a)))
 return result
def channels(path,tex,m):
 assert min(m['tex'])>=0
 return [load(path,tex[i]) for i in m['tex']]
if __name__=='__main__':
 t,m=parse(pack)
 local=stage/'block.gltf.authored.aether'
 tl,ml=parse(local)
 dest=root/'renders/sponza-test/assets/isla_vista';dest.mkdir(parents=True,exist_ok=True)
 samples={}
 for k in ['ceiling_plaster_01','ceiling_plaster_02','arch_stone_wall_01','floor_01','wood_01','roof_tiles_01','stone_trims_01']:
  mat=m[k];print(k,mat['tex'],mat['proc'],round(mat['strength'],2),flush=True)
  if min(mat['tex'])>=0:samples[k]=metrics(channels(pack,t,mat),mat)
 for k in ['Render / Tangerine','Cast 0','Kerb','6570 cedar 1','Honey cane','Chip seal']:
  mat=ml[k];samples[k]=metrics(channels(local,tl,mat),mat)
 for k,d in samples.items():print(k,'mean / SD',np.round(d['roughness'],3),'normal rms degrees',np.round(list(d['normalRmsDegrees'].values()),2))
 (lab/('material-final.json' if '--final' in sys.argv else 'material-test.json')).write_text(json.dumps(samples,indent=2))
 print('complete three-channel materials',[(sum(min(v['tex'])>=0 for v in group.values()),len(group)) for group in [m,ml]])
