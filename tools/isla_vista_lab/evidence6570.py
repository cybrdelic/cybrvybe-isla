"""Display scene-linear Cycles outputs with a common transfer function. No retouching."""
import os
os.environ['OPENCV_IO_ENABLE_OPENEXR']='1'
import numpy as np, cv2,json,shutil
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
root=Path(__file__).resolve().parents[3]
lab=root/'renders/6570'
os.chdir(lab)
shutil.copyfile(root/'../isla-63/world/block/tour/film/field/6570-photo.jpg','site.jpg')
def sheet(name,heading,caption,items,cols,width,height):
 gap=12;left=26;top=93
 canvas=Image.new('RGB',(left*2+cols*(width+gap)-gap,top+(height+44)*((len(items)+cols-1)//cols)+6),'#111921')
 ink=ImageDraw.Draw(canvas)
 def text(p,s,size,bold=False,c='#e9f1f1'):
  ink.text(p,s,font=ImageFont.truetype('segoeuib.ttf' if bold else 'segoeui.ttf',size),fill=c)
 text((left,14),heading,28,True);text((left,57),caption,16,False,'#8bd0c4')
 for i,(label,fn) in enumerate(items):
  pic=Image.open(fn).convert('RGB')
  assert abs(pic.width/pic.height-width/height)<.01
  x,y=left+(width+gap)*(i%cols),top+(height+44)*(i//cols)
  canvas.paste(pic.resize((width,height),Image.Resampling.LANCZOS),(x,y))
  text((x,y+6+height),label,16)
 canvas.save(name+'.jpg',quality=94,subsampling=0)
 print(name,canvas.size)
def read(folder,fn):
 return cv2.imread(folder+'/'+fn+'0001.exr',cv2.IMREAD_UNCHANGED)[:,:,::-1].astype('f')
def srgb(x):
 return np.where(x<.0031308,x*12.92,1.055*np.power(np.maximum(x,0),1/2.4)-.055)
for folder in ['before','after']:
 for f in ('direct','indirect','PerceptualR','DiffCol'):
  q=read(folder,f)
  assert np.isfinite(q).all()
  if f!='PerceptualR':q=srgb(q)
  Image.fromarray(np.uint8(np.clip(q,0,1)*255+.5)).save(folder+'/'+f+'.png')
sheet('diagnostics','6570 Del Playa     /     Surface and lighting passes','Cybrvybe geometry buffers above. Cycles diffuse and glossy light below, at equal exposure. Roughness is linear. The two renderers use different shaders.',[
 ('Engine    /    Base color','relief/albedo.png'),('Engine    /    World normals','relief/normals.png'),('Engine    /    Inverse depth','relief/depth.png'),
 ('Cycles    /    Diffuse color','after/DiffCol.png'),('Cycles    /    Roughness','after/PerceptualR.png'),('Cycles    /    Clay','after/clay.png'),
 ('Cycles    /    Direct','after/direct.png'),('Cycles    /    Indirect','after/indirect.png'),('Cycles    /    Combined, 128 spp','after/cycles.png')],3,500,375)
sheet('form','6570 Del Playa     /     Geometry review','Untextured Cycles overrides. The building and landscape stay in place as the camera moves to the opposite side.',[
 ('Front    /    Before','before/clay.png'),('Front    /    Revised','after/clay.png')],2,720,540)
sheet('reverse','6570 Del Playa     /     Oblique view','Matched reverse cameras in Cycles. Compare the eaves, balcony edges, hedge, tree crowns and curb.',[
 ('Original form','before/clay-quarter.png'),('Revised form','after/clay-quarter.png'),('Original shading','before/quarter.png'),('Revised shading','after/quarter.png')],2,736,414)
sheet('separation','6570 Del Playa     /     Isolating the changes','The first four captures use the original geometry. The last two show successive rebuilds. The final version uses a milder color adjustment.',[
 ('Original real-time','before/rt.png'),('Exposure and color only','before/grade1.png'),('Sun and fill only','before/light.png'),('Combined lighting trial','before/grade2.png'),('First geometry revision, original lighting','relief/rt.png'),('Final scene','after/rt.png')],3,496,372)
sheet('comparison','6570 Del Playa     /     Photo and render comparison','Photo from St. George & Associates. The three current renders share a fitted 4:3 camera. The photographer’s lens and exact sun position are unknown.',[
 ('Site photograph    /    St. George & Associates','site.jpg'),('Cybrvybe    /    Installed real-time scene','after/rt.png'),('Cycles    /    128 samples per pixel','after/cycles.png'),('Cybrvybe    /    192 samples per pixel','relief/ref192.png')],2,736,552)
sheet('before-after','6570 Del Playa     /     Real-time comparison','Identical eye position, roll and focal length. The photo is the target. Both rendered frames come from the live 3D scene.',[
 ('Before','before/rt.png'),('Updated','after/rt.png'),('Site photo    /    St. George & Associates','site.jpg')],3,496,372)
items=[]
for key,angle,title in [('wall','day','Plaster'),('wall','rake','Plaster, low sun'),('walk','day','Walkway'),('walk','rake','Walkway, low sun'),('cane','day','Woven cane')]:
 for prefix,label in [('relief','Earlier finish'),('sponza-test','Sponza control'),('installed','Revised finish')]:
  items.append((title+'    /    '+label,'response/'+prefix+'-'+angle+'-'+key+'.png'))
sheet('sponza-response','6570 Del Playa     /     Material response','Same 6570 surfaces and UV scale across each row. Center column uses Intel Sponza materials for this test only. The control changes color as well as reflectance.',items,3,448,252)
def img(path):
 return np.asarray(Image.open(path).convert('RGB').resize((1100,825),Image.Resampling.LANCZOS),dtype='f')
def blur(x):return cv2.GaussianBlur(x,(0,0),4)
def stats(x):
 return [round(float(i),3) for i in (np.mean(x),np.std(x))]
d={}
photo=img('site.jpg')
for fn in ['before/rt.png','before/grade1.png','before/light.png','before/grade2.png','relief/rt.png','relief/revision.png','after/rt.png','relief/ref192.png','after/cycles.png','site.jpg']:
 q=img(fn);lum=q@[.2126,.7152,.0722]
 d[fn]=dict(photoMAE=float(np.abs(q-photo).mean()),blurredPhotoMAE=float(np.abs(blur(q)-blur(photo)).mean()),frame=stats(lum),sky=stats(lum[30:200,625:955]),roof=stats(lum[245:262,590:720]),curb=stats(lum[700:753,520:730]))
for fn in ['before','after']:
 q=read(fn,'direct');r=read(fn,'indirect')
 area=(read(fn,'Depth')[:,:,0]<30)
 d[fn]={'meanDirect':float(q[area].mean()),'meanIndirect':float(r[area].mean())}
Path('test.json').write_text(json.dumps(d,indent=2))
print('Mean RGB errors at photo size',[(k,round(v['photoMAE'],2)) for k,v in d.items() if 'photoMAE'in v])
