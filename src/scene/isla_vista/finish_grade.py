"""Metric relief, color, normals and roughness of the 6570 frontage."""
from growth import lab
from scipy.ndimage import gaussian_filter,maximum_filter,minimum_filter
from PIL import Image
import numpy as np
maps=lab/'frontage'
maps.mkdir(exist_ok=True)
pitch=1.28
N=2048
def build(name,seed):
    rng=np.random.default_rng(seed)
    size=(N,N)
    def blur(a,s):return gaussian_filter(a,s,mode='wrap')
    def field(s):
        a=blur(rng.standard_normal(size,dtype='f'),s)
        return a/max(float(a.std()),1e-10)
    def save(suffix,a):
        Image.fromarray(np.round(np.clip(a,0,1)*255).astype('uint8')).save(maps/(name+'-'+suffix+'.png'),compress_level=2)
    drift=field(39);cloud=field(9);sand=field(.57)
    grains=field(1.2)
    pores=np.clip(-field(.87)-1.8,0,2.)
    # The binder between particles retracts. Larger grains protrude and
    # local bubbles leave pits. A passing float levels only high points.
    aggregate=np.clip(grains-.42,0,1.85)
    if name=='ochre':
        wet=.21*drift+.24*cloud+.43*aggregate+.12*sand-.44*pores
        # Sweep a float in overlapping arcs. Aggregate trapped under the
        # edge scores grooves and pushes a small ridge to the trailing side.
        arcs=np.zeros_like(wet)
        yy,xx=np.mgrid[-540:540,-540:540].astype('f')
        for idx in range(19):
            i,j=rng.integers(0,N,size=2)
            v=(i+np.arange(-540,540))%N;u=(j+np.arange(-540,540))%N
            a=rng.uniform(-1,1)
            rr=np.hypot(xx+.09*yy*a,yy*1.13)
            fan=np.clip((520-rr)/125,0,1)*np.clip((rr-125)/105,0,1)*np.clip((yy+xx*a)/183,0,1)
            track=rng.uniform(size=870)
            teeth=gaussian_filter(np.maximum(track-.925,0),1.23)
            grooves=(teeth-np.roll(teeth,3)*.46)*22
            path=np.clip((rr+2*cloud[np.ix_(v,u)]).astype(int),0,869)
            prior=arcs[np.ix_(v,u)]
            arcs[np.ix_(v,u)]=prior*(1-.88*fan)+fan*grooves[path]
        tool=.33+.14*field((3.,32.))+.15*drift
        cut=np.maximum(0,wet-tool)
        h=wet-.79*cut+.23*blur(cut,(.52,5.8))+.84*arcs
        tint=[.87,.627,.469]
        rough=.81-.12*cut+.033*grains+.031*cloud
        variation=1+.025*drift+.023*cloud+.033*sand-.13*pores+.032*aggregate
    else:
        gutter=name=='rolled'
        stones=np.maximum(0,field(2.85)-.84)
        matrix=.065*drift+.075*cloud+.087*sand+.14*aggregate-.47*pores
        # Drag a broom across the plastic slab. Tooling on the curb closes
        # the paste, followed by more material loss along the washed face.
        # The broom passes across the pavement. Adjacent bristles leave
        # related transverse tracks, varying as the cement paste sets.
        teeth=gaussian_filter(rng.standard_normal(N),1.27,mode='wrap')
        teeth/=teeth.std()
        groove=teeth[None,:]+.5*field((32.,1.62))
        h=matrix+(.56 if gutter else .116)*stones+(.024 if gutter else .28)*groove
        h-=.6*np.maximum(0,h-(.32 if gutter else .23))
        rough=.75+.037*cloud+.036*grains-.068*stones+.042*pores
        tint=[.604,.582,.539] if gutter else [.708,.692,.663]
        variation=1+.051*drift+.037*cloud+.049*sand-.26*pores-.182*stones+(.017 if gutter else .059)*groove
    h-=h.mean()
    # Row zero samples the lowest material-space V. Exporter sends positive V.
    sy,sx=[(np.roll(h,-1,i)-np.roll(h,1,i))*(.0005*N/pitch) for i in (0,1)]
    normal=np.stack([-sx,-sy,np.ones_like(h)],2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    save('color',variation[...,None]*np.array(tint,dtype='f'))
    save('normal',.5+.5*normal)
    save('mr',np.stack([np.ones_like(h),rough,np.zeros_like(h)],2))
    np.save(maps/(name+'-mm.npy'),h)
    Image.fromarray(np.clip(32768+14000*h,0,65535).astype('uint16')).save(maps/(name+'-height.png'))
    print(name,float(h.std()),np.percentile(h,[.5,99.5]),flush=True)
if __name__=='__main__':
    for i,name in enumerate(['ochre','broom','rolled']):build(name,6570+i)
