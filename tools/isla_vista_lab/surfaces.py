"""Pack tileable height fields as tangent normal maps. All dimensions in metres."""
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[3]/'assets/isla_vista/maps'
root.mkdir(parents=True,exist_ok=True)
rng=np.random.default_rng(6598)
def noise(x,y):
 grid=rng.standard_normal((y,x)).astype('f')
 tile=Image.fromarray(np.pad(grid,2,'wrap'))
 return np.asarray(tile.resize((1024,1024),Image.Resampling.BICUBIC,box=(2,2,x+2,y+2)))
def write(name,h,a,tile):
 gy,gx=[(np.roll(h,-1,i)-np.roll(h,1,i))*512/tile for i in (0,1)]
 n=np.stack([-gx,gy,np.ones_like(gx)],axis=2)
 n/=np.linalg.norm(n,axis=2,keepdims=True)
 rough=np.clip(.83+.48*(.9-a)+.073*(1-n[:,:,2]),.52,.99)
 for label,f in [('nor_gl',.5*n+.5),('Diffuse',np.stack([a]*3,axis=2)),('Rough',rough)]:
  Image.fromarray(np.uint8(np.clip(f,0,1)*255)).save(root/(name+'-'+label+'.jpg'),quality=96,subsampling=0)
pebble=noise(806,806);rake=noise(190,225)
write('lime',pebble*.00036+rake*.00062+noise(32,48)*.00081,.92+noise(9,10)*.025+rake*.036+pebble*.036,1.74)
grain=noise(18,291)+.55*noise(32,584)
write('timber',grain*.0004,.88+grain*.088+noise(8,31)*.045,1.23)
chips=noise(950,950);fleck=noise(241,234)
write('grit',chips*.00092+fleck*.0018,.84+chips*.112+fleck*.087+noise(44,12)*.041,2.56)
weft,warp=np.meshgrid(np.arange(1024)*2*np.pi/8,np.arange(1024)*2*np.pi/9.142857142857142)
yarn=np.sin(weft)*np.cos(warp/2)+np.sin(warp)*np.cos(weft/2)
write('fabric',yarn*.00018,.94+yarn*.053+noise(161,217)*.033,.285)
print('Generated four sets of color, normal and roughness channels.')
