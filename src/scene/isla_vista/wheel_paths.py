"""Integrate paired wheel passes in metres along Del Playa. Positive d runs across the street."""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.interpolate import CubicSpline
from functools import lru_cache
from tooling import field
from road_survey import axes, local, basepath
from frontage import normal
def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def history(rng,x,period):
    t=np.arange(-152.,345.,period)
    return CubicSpline(t,rng.uniform(-1,1,len(t)))(x)
@lru_cache(None)
def course():
    # Accumulate axles onto 50 x 25 mm bins, then convolve each tyre class
    # with its contact width. Use different approach angles and vehicle widths.
    rng=np.random.default_rng(790111)
    x=np.arange(-120,305,.05)
    road=np.zeros((len(x),321),dtype='f')
    idx=np.arange(len(x))
    for lane in (1,-1):
        # Both wheels follow one vehicle. Vehicles share a loose corridor,
        # with a changing lateral preference and varying dispersion.
        centre=3.81-lane*1.54+.40*history(rng,x,7.9)
        centre+=lane*.34*np.exp(-((x-(10 if lane==1 else 16))/4.3)**2)
        spread=.38+.22*history(rng,x,6.2)
        for width,count in ((.16,21),(.22,23),(.275,9)):
            passes=np.zeros_like(road)
            for j in range(count):
                gauge=rng.uniform(1.38,1.83)
                line=centre+spread*rng.normal()*.76+.36*history(rng,x,6.9)
                force=rng.uniform(.65,1.28)*(.88+.25*history(rng,x,4.5))
                if j%3==0:
                    # Short approaches and departures at different chainages.
                    turn=np.arange(-128+rng.uniform(0,24),332,rng.uniform(27,48))
                    for t in turn:
                        ii=np.abs(x-t)<7
                        u=(x[ii]-t)*rng.choice((-1,1))
                        line[ii]-=lane*1.52*smooth((u+4)/7)
                        force[ii]*=smooth((4.5-u)/3)*smooth((u+7)/2)
                for side in (-1,1):
                    b=(line+.5*side*gauge+.16)*40
                    lo=np.floor(b).astype(int);f=b-lo
                    ok=(lo>=0)&(lo<320)
                    pressure=force*(1+.15*history(rng,x,2.1))
                    passes[idx[ok],lo[ok]]+=((1-f)*pressure)[ok]
                    passes[idx[ok],lo[ok]+1]+=(f*pressure)[ok]
            road+=gaussian_filter(passes,(3.,width*40*.54),mode='nearest')
    # Shallow, overlapping wear saturates. Local differences in residual
    # binder leave intermittent instead of permanently dark wheel paths.
    d=np.arange(321)*.025-.16
    road*=smooth((d-.38)/.55)*smooth((7.25-d)/.55)
    exposure=1-np.exp(-np.maximum(0,road-.105)*.89)
    return exposure
def wheel(s,d):
    return map_coordinates(course(),[(s+120)*20,(d+.16)*40],order=1,mode='constant')
def pressure(s,d):
    from district_wear import value
    return wheel(s,d)*np.clip(.78+.52*value(s+.32*d,d-.23*s,1.32,515)+.24*value(s+.6*d,d-.42*s,.41,283),.09,1.08)
def original(s,d):
    wander=field(s,d,1.82,2.6,6578)*.054
    return sum(np.exp(-((d-y+wander)/.27)**2) for y in (1.81,3.37,4.36,5.92))
def refit(node,p,n,col,f):
    from road_surface import grade
    import road_network
    s,d,_=axes(local(node,p))
    # Starting from the approved, pre-district colors, remove the original
    # longitudinal rolling stripes and wheel load before adding new passes.
    positions=p.copy();colors=col.copy()
    for lo in range(0,len(s),150000):
        sl=slice(lo,lo+150000)
        a,b=s[sl],d[sl]
        was=original(a,b)
        new=pressure(a,b)
        fade=grade(a,b)*np.clip((np.hypot(a-14.61,b-1.22)-.412)/.095,0,1)
        fade*=smooth((b-.25)/.5)*smooth((7.42-b)/.5)
        strip=field(a,b,2.41,.135,10)
        # Preserve aggregate and fracture microrelief. The additional
        # lengthwise roller streaks are attenuated in the running lanes.
        delta=3.2*was-2.65*wheel(a,b)-.75*strip
        _,shade,_=road_network.evaluate(a,b)
        positions[sl,1]+=.001*fade*delta
        change=(.09*(was-new)-.036*strip)*fade*(1-shade)
        colors[sl]=np.clip(col[sl]+change[:,None],.025,1.)
    # Ease the correction back to zero over a short band at cold patch lips.
    from scipy.spatial import cKDTree
    allfaces=np.load(basepath/'surface.npz')['faces']
    repair=np.load(basepath/'repairs.npy')
    assert np.array_equal(allfaces[~repair],f)
    joint=np.unique(allfaces[repair])
    tree=cKDTree(p[joint][:,[0,2]])
    dist=tree.query(p[:,[0,2]],distance_upper_bound=.165)[0]
    w=smooth(dist/.16)
    positions[:,1]=p[:,1]+w*(positions[:,1]-p[:,1])
    colors[:]=col+(colors-col)*w[:,None]
    normals=normal(positions.astype(float),allfaces).astype('f')
    normals[joint]=n[joint]
    assert np.array_equal(positions[joint],p[joint]) and np.array_equal(colors[joint],col[joint])
    assert np.array_equal(p[:,[0,2]],positions[:,[0,2]])
    assert np.max(abs(positions[:,1]-p[:,1]))<.007
    return positions,normals,colors
if __name__=='__main__':
    from front_install import lab
    from PIL import Image,ImageDraw,ImageFont
    import json
    folder=lab/'road-restore'/'paths'
    folder.mkdir(exist_ok=True)
    s,d=np.meshgrid(np.arange(1440)/60.,np.arange(460)/60.)
    old=original(s,d);cur=pressure(s,d)
    proof=Image.new('RGB',(1460,1030),'#141c21')
    result={}
    for i,(key,load) in enumerate([('Original rut depth',old),('Revised wheel exposure',cur)]):
        y=i*515
        ImageDraw.Draw(proof).text((15,y+8),key+'    /    24 m    •    lighter areas carry more wear',font=ImageFont.truetype('segoeuib.ttf',21),fill='white')
        proof.paste(Image.fromarray(np.clip(22+load*222,0,255).astype('uint8')),(10,y+45))
        result[key]=[float(load.mean()),float(load.std()),float(load.mean(1).std()/load.std())]
    proof.save(folder/'Paths.jpg',quality=93)
    print(result)
    (folder/'patterns.json').write_text(json.dumps(result,indent=2))
