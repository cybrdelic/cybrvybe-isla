"""Grain and paste detail in millimetres. Large features live on the actual pour."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter as blur, maximum_filter, map_coordinates
from PIL import Image
from finish_grade import maps,N

work=maps/'mineral'
work.mkdir(exist_ok=True)
scale={'ochre':.82,'broom':1.04,'rolled':.94}
def make(name,seed):
    rng=np.random.default_rng(seed)
    mm=1000*scale[name]/N
    def noise(s):
        z=blur(rng.standard_normal((N,N),dtype='f'),s,mode='wrap')
        return z/z.std()
    def inclusions(bins):
        # Spread a graded population of projected grains. At each point the
        # outermost fractured facet wins, preserving the grain's color.
        heights=np.zeros((N,N),'f')
        tone=heights.copy()
        for diameter,density in bins:
            radius=diameter/(2*mm)
            n=int((N*N*density)/(np.pi*radius**2))
            i,j=rng.integers(0,N,size=(2,n))
            R=radius*rng.uniform(.73,1.28,n)
            a=rng.uniform(-np.pi,np.pi,n)
            c=np.cos(a)/R;s=np.sin(a)/R;aspect=rng.uniform(.64,1.,n)
            dx,dy=rng.uniform(-.5,.5,(2,n));luma=rng.uniform(-1,1,n)
            depth=rng.uniform(.44,1,n)
            b=int(1.32*radius+1)
            for v in range(-b,b+1):
                for u in range(-b,b+1):
                    x=(u+dx)*c-(v+dy)*s;y=((u+dx)*s+(v+dy)*c)/aspect
                    h=(1-x*x-y*y+.17*x)*depth
                    m=h>0
                    if not m.any():continue
                    r=(i[m]+v)%N;t=(j[m]+u)%N
                    f=h[m]
                    k=f>heights[r,t]
                    heights[r[k],t[k]]=f[k];tone[r[k],t[k]]=luma[m][k]
        return heights,tone
    plaster=name=='ochre';curb=name=='rolled'
    grit=noise(.41)
    sand=noise(1.05)
    paste=noise(3.3)
    # Trapped air breaks the surface film. Abrasion exposes more coarse
    # mineral on the curb than on the broomed or floated finishes.
    bubbles,_=inclusions([(1.25,.044),(2.65,.014),(5.2,.004 if not curb else .018)])
    stone,tone=inclusions(([(2.3,.18),(4.8,.12),(9,.045)] if curb else
        [(1.1,.19),(1.75,.106),(2.9,.021)] if plaster else [(1.45,.085),(2.6,.036),(5.1,.015)]))
    exposure=np.clip((.65 if curb else .52)+.22*paste+.09*grit,.02,1)
    rim=np.maximum(0,blur(bubbles,1.7,mode='wrap')-bubbles)
    grain=np.clip(stone*3,0,1)*exposure
    void=np.minimum(bubbles*1.65,1)
    h=.048*grit+.061*sand+.075*paste
    h+=stone*exposure*(.86 if curb else .53)-bubbles*(1.42 if curb else .84)+.32*rim
    if plaster:
        # Pressure levels high spots and pushes a fraction of paste to the side.
        excess=np.maximum(0,h-.27-.088*noise(10))
        h+=.46*blur(excess,(1.,3.2),mode='wrap')-.62*excess
        tint=[.931,.727,.567]
    elif not curb:
        # Transverse drag. Vary contact and onset across individual bristles.
        t=rng.standard_normal(N,dtype='f')
        t=blur(t,1.35,mode='wrap');t/=t.std()
        track=np.clip(-t-.34,0,2)
        profile=(np.roll(track,3)*.32-track+.19*np.roll(track,-3))
        groove=profile[None,:]*np.clip(.82+.19*noise((38.,4.)),.06,1.18)
        h=.77*h+.31*groove
        tint=[.754,.73,.675]
    else:tint=[.727,.692,.637]
    h=blur(h,.42,mode='wrap');h-=h.mean()
    # Bridging the 0.5 mm grain maps and metre-scale placement. Patchy
    # laitance, bristle bundles and worn paste occur on a 4-35 mm span.
    # These survive an anisotropic footprint that covers individual grains.
    fine=noise(5.6); clump=noise(12.2)
    reserve=np.clip(.45+.24*clump-.18*fine,0,1)
    pockets=np.clip((-fine-.97)*1.35,0,1)*reserve
    detail=.036*grit+.022*sand+.022*paste+.024*clump+.025*fine
    rough=(.76 if plaster else .717)+.026*sand+.043*paste+.14*void-.185*grain
    if plaster:
        torn=np.clip(-fine-.81,0,1)*np.clip(.68-.32*clump,0,1)
        h+=.17*clump+.16*fine-.39*torn
        detail-=.086*torn
        rough+=.046*reserve-.037*fine
    elif curb:
        coarse,shade=inclusions([(6.4,.164),(11.8,.089),(18.5,.021)])
        patch=np.minimum(coarse*4,1)*reserve
        h+=.16*clump+.15*fine+.58*coarse*reserve-.60*pockets
        detail+=patch*(.46*shade-.08)-.115*pockets
        rough+=.067*reserve-.162*patch
    else:
        # A long rake gathers or loses paste as its bristles travel.
        rake=noise((65.,5.4))
        clots=np.clip((rake-1)*.76,0,1)
        h+=.107*clump+.103*fine+.231*rake*reserve-.24*clots-.38*pockets
        detail+=.038*rake*reserve-.093*pockets-.04*clots
        rough+=.05*reserve-.029*rake
    h-=h.mean()
    ratio=1+detail+grain*(tone*.46-.056)-.43*void
    rgb=ratio[:,:,None]*np.array(tint,dtype='f')
    rgb+=grain[:,:,None]*tone[:,:,None]*np.array([.075,.02,-.043],'f')
    sy,sx=[(np.roll(h,-1,i)-np.roll(h,1,i))/(2*mm) for i in (0,1)]
    normal=np.stack([-sx,-sy,np.ones_like(h)],2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    for kind,val in [('color',rgb),('normal',.5+.5*normal),('mr',np.stack([np.ones_like(h),rough,np.zeros_like(h)],2))]:
        Image.fromarray(np.rint(np.clip(val,0,1)*255).astype('uint8')).save(work/f'{name}-{kind}.png',compress_level=2)
    np.save(work/(name+'-mm.npy'),h.astype('f'))
    Image.fromarray(np.clip(32768+14000*h,0,65535).astype('uint16')).save(work/(name+'-height.png'))
    print(name,'mm per texel',round(mm,3),'height SD mm',round(float(h.std()),3),flush=True)
if __name__=='__main__':
    for i,k in enumerate(scale):make(k,657010+i)
