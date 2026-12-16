"""Bridge a graded aggregate surface with locally retained asphalt mastic, in mm."""
from asphalt_mix import N,pitch,pack,basepath,profile
import numpy as np, cv2,json
from PIL import Image
from front_install import lab
out=lab/'road-restore'/'course'
out.mkdir(exist_ok=True,parents=True)
cv2.setNumThreads(3)
def soften(x,r):
    # Circular filtering at texture borders. Use a separable Gaussian for
    # small distances and prefilter a reduced pyramid for broad variation.
    k=max(1,2**int(np.log2(max(1,r/2))))
    if k>1:x=cv2.resize(x,(N//k,N//k),interpolation=cv2.INTER_AREA)
    sigma=r/(pitch*k)
    pad=int(np.ceil(sigma*4))+2
    z=cv2.GaussianBlur(np.pad(x,pad,'wrap'),(0,0),sigma)
    if k==1:return z[pad:-pad,pad:-pad]
    z=cv2.resize(z,None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)
    p=pad*k
    return z[p:-p,p:-p].copy()
def unit(x):return (x-x.mean())/max(.0001,float(x.std()))
def band(x):
    x=np.clip(x,0.,1.)
    return x*x*(3-2*x)
def bridge(height,r):
    # Close short concavities between adjacent protruding grains, then
    # round the meniscus. The dry stone skeleton remains the lower bound.
    size=int(round(r/pitch))
    k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(size*2+1,)*2)
    w=size*2+1
    return np.maximum(height,soften(cv2.morphologyEx(np.pad(height,w,'wrap'),cv2.MORPH_CLOSE,k)[w:-w,w:-w],.49))
def vary(arr):
    return arr.reshape(32,64,32,64).std(axis=(1,3))
def develop():
    rng=np.random.default_rng(90209)
    c,t,_,warm,counts=pack(N,pitch)
    assert counts.tolist()==json.loads((basepath/'mix.json').read_text())['count']
    # Conserve stone positions and fracture alignment from the original mix.
    h=np.load(basepath/'mm.npy')
    stone=soften(c,1.06)
    coarse=band((stone-.40)*3.8)
    # Nearby coarse grains share the same effective mastic thickness.
    # Long-scale paving history is already in world-space vertex colours.
    voids=unit(soften(1-c,6.8))
    supply=unit(soften(rng.standard_normal(h.shape,dtype='f'),29.))
    fines=unit(soften(rng.standard_normal(h.shape,dtype='f'),3.3))
    retained=band(.49+.32*supply+.16*fines-.14*voids)
    narrow=bridge(h,1.20)
    wide=bridge(h,2.7)
    # Keep a fine residue on recessed faces. More viscous fill reduces
    # cavity relief before it obscures a large, protruding crown.
    lift=.45*(narrow-h)+.55*(wide-h)
    grit=unit(h-soften(h,.75))
    def bake(fresh):
        stem='repair' if fresh else 'asphalt'
        fill=.64+.36*retained if fresh else .06+.9*retained
        top=h+lift*fill
        if fresh:top=.81*soften(top,.50)
        level=soften(top,2.6)
        coat=.08+.52*fill-.14*coarse
        visible=band((top-level+.31-coat)*2.72)
        exposure=c*visible
        if fresh:exposure*=.55
        # Loss of fines and small cavities coincide with depleted mastic.
        pit=(1-c)*(1-retained)*band((level-h-.12)*2.4)
        if fresh:pit*=.16
        top-=.105*pit
        top-=top.mean()
        top*=(.32 if fresh else .606)/np.mean(profile(top))
        metal=np.zeros_like(top)
        base=np.asarray(Image.open(basepath/(stem+'-color.png')),dtype='f').mean(2)
        # Retain the prior mean in linear light. Expose only protruding
        # stone. Reduce high-frequency variance under intact binder.
        fine=base-soften(base,.87)
        lum=60+5*unit(soften(base,4.2))+.19*fine-4*fill-12*pit
        lum+=exposure*(20+72*t+6*grit)+2.4*fines
        if fresh:lum=39+2.2*fines+.22*fine+exposure*(19+50*t)
        lum=np.clip(lum,15,180)
        lum*=(np.mean((base/100)**2.2)/np.mean((lum/100)**2.2))**(1/2.2)
        tint=warm*exposure*19
        rgb=np.stack((lum+tint+1,lum+.16*tint,lum-tint-1),2)
        if fresh:rgb*=np.array([.956,.98,1.027],'f')
        rough=np.clip(.79-.18*fill-.23*exposure+.08*pit+.025*grit+.024*fines,.31,.96)
        if fresh:rough=np.clip(rough-.11,.31,.8)
        dy,dx=[(np.roll(top,-1,j)-np.roll(top,1,j))/(2*pitch) for j in (0,1)]
        norm=np.stack((-dx,-dy,np.ones_like(top)),2)
        norm/=np.linalg.norm(norm,axis=2,keepdims=True)
        for label,v in [('color',rgb),('normal',127.5+127.5*norm),('mr',255*np.stack((np.ones_like(top),rough,metal),2))]:
            Image.fromarray(np.clip(np.rint(v),0,255).astype('uint8')).save(out/f'{stem}-{label}.png',compress_level=2)
        np.save(out/(stem+'-mm.npy'),top)
        def spread(x):
            block=vary(x)
            return [round(float(y),3) for y in np.percentile(block,[10,50,90])]
        result=dict(before=spread(base),after=spread(rgb.mean(2)),depth=float(profile(top.T).mean()),
                    visible=float(exposure.mean()),dense=float(exposure[retained>.8].mean()),lean=float(exposure[retained<.2].mean()))
        assert result['lean']>result['dense']
        print(stem,result,flush=True)
        return result
    report={key:bake(key=='repair') for key in ['asphalt','repair']}
    assert .4<report['asphalt']['depth']<.8
    (out/'mix.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':develop()
