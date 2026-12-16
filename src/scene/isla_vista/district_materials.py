"""Surface responses. Keep mineral variation and remove repeating coarse tone."""
from district_levels import folder,stage,Image,json,np
from scipy.ndimage import gaussian_filter
from pathlib import Path
import shutil
def mineral(rgb,l,target,src):
    # The large-scale envelope belongs to the world. Use measured mineral
    # variation in the intermediate band that survives street-level filtering.
    name,rms,grain,shift={
        'plaster':('lime-Diffuse',8.6,1.2,2.),
        'walk':('scoured-walk',8.5,1.1,-6.),
        'edge':('curb-base',9.,1.1,-10.),
        'road':('clean_asphalt-Diffuse',2.85,1.,-1.),
        'pave':('clean_asphalt-Diffuse',1.3,1.,-4.)}[target]
    detail=Image.open(src/f'physical-{name}-c.png').convert('L').resize((2048,2048),Image.Resampling.LANCZOS)
    def blur(x,s):return gaussian_filter(x,s,mode='wrap')
    def band(x):
        b=blur(x,4)-blur(x,59)
        return b/max(.01,blur(b,18).std())
    raw=band(l)
    rock=band(np.asarray(detail,dtype='f'))
    response=(.66*raw+.76*rock)*rms
    mid=blur(l,4)
    return rgb+(response+shift+(grain-1)*(l-mid)+mid.mean()-mid)[:,:,None]
art=folder/'maps';art.mkdir(exist_ok=True)
def make():
    results={}
    for target,source in [('plaster','ochre'),('walk','broom'),('edge','rolled')]:
        src=stage/'maps'
        for suffix in ['normal','mr']:
            shutil.copyfile(src/f'{source}-{suffix}.png',art/f'iv-{target}-{suffix}.png')
        rgb=np.array(Image.open(src/f'{source}-color.png'),dtype='f')
        if target=='plaster':
            # Normalize the peach pigmentation out of the mineral response.
            # The paint belongs to each house.
            rgb*=np.array([216,215,212],'f')/rgb.mean((0,1))
        l=rgb.mean(2)
        c=mineral(rgb,l,target,src)
        c=np.clip(np.rint(c),0,255).astype('uint8')
        # Measure remaining contrast with an independent larger filter.
        results[target]=[round(float(gaussian_filter(a,18,mode='wrap').std()),3) for a in [l,c.mean(2).astype('f')]]
        Image.fromarray(c).save(art/f'iv-{target}-color.png',compress_level=2)
    print(results);(folder/'filter.json').write_text(json.dumps(results))
if __name__=='__main__':make()
