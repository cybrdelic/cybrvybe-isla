"""Roll a graded, fractured mineral surface into binder. Units in this file are millimetres."""
import numpy as np,json
from scipy.ndimage import gaussian_filter as blur,gaussian_filter1d
from numba import njit
from PIL import Image
from road_survey import basepath
N=2048
extent=1000.
pitch=extent/N
@njit
def pack(n,mm):
    # Sequential exclusion with periodic boundaries. Each projected exposed
    # crown is bounded by irregular fracture planes and can displace fines.
    np.random.seed(657081)
    cover=np.zeros((n,n),np.float32)
    tone=cover.copy();h=cover.copy();color=cover.copy()
    planes=np.zeros((9,3))
    counts=np.zeros(5,np.int64)
    for grade in range(5):
        size=(11.5,7.6,4.45,2.6,1.48)[grade]
        trials=int((.28,.84,1.3,1.7,2.2)[grade]*(n*mm/size)**2)
        for k in range(trials):
            y=np.random.randint(n);x=np.random.randint(n)
            if cover[y,x]>0:continue
            r=size*(.41+.23*np.random.rand())/mm
            a=np.random.rand()*6.28
            b=.44+.54*np.random.rand()
            co=np.cos(a);si=np.sin(a)
            for i in range(9):
                t=(i+np.random.rand()*.63)*6.283185/9.
                p=np.cos(t);q=np.sin(t)/b
                planes[i,0]=(p*co+q*si)/r;planes[i,1]=(q*co-p*si)/r
                planes[i,2]=.68+np.random.rand()*.39
            v=.22+.68*np.random.rand()
            slope=(np.random.rand()-.5)*.17
            amp=(.43+size*.064)*(.42+.67*np.random.rand())
            warm=np.random.rand()-.5
            m=int(np.ceil(1.32*r));free=True
            for step in range(2):
                if not free:break
                for dy in range(-m,m+1):
                    if not free:break
                    for dx in range(-m,m+1):
                        j=(y+dy)%n;i=(x+dx)%n
                        if step==0 and cover[j,i]==0:continue
                        depth=1.
                        for l in range(9):
                            depth=min(depth,planes[l,2]-planes[l,0]*dx-planes[l,1]*dy)
                            if depth<=0:break
                        if depth<=0:continue
                        if step==0:
                            free=False;break
                        exposure=min(1.,depth*3.3)
                        facet=min(amp+slope*mm*(dx-dy*.3),amp*(.84+.12*(dy+dx)/r))
                        cover[j,i]=exposure;tone[j,i]=v;color[j,i]=warm
                        h[j,i]=min(facet,amp*depth*3.1)*exposure
            if free:counts[grade]+=1
    return cover,tone,h,color,counts
def profile(h):
    # Proxy only. Smooth the shortest wavelengths, remove grade within each
    # 100 mm sample, average the two half-segment peaks above the mean.
    count=round(100/pitch)
    lines=gaussian_filter1d(h[::17],.44/pitch,axis=1,mode='wrap')
    v=lines[:,:count*(N//count)].reshape(-1,count).astype(float)
    t=np.arange(count)-(count-1)*.5
    v-=v.mean(1)[:,None];v-=np.outer(v@t/(t@t),t)
    return .5*(v[:,:count//2].max(1)+v[:,count//2:].max(1))
def build():
    rng=np.random.default_rng(1492)
    def noise(size):
        a=blur(rng.standard_normal((N,N),dtype='f'),size/pitch,mode='wrap')
        return a/a.std()
    c,t,h,w,counts=pack(N,pitch)
    grit=noise(.21);fines=noise(.79);group=noise(4.6);patch=noise(10.4)
    # Uneven loss of binder and fines. Protruding aggregate is more likely
    # to be abraded and polished. Voids remain between particles.
    loss=np.clip(.18-.31*group+.17*patch,0,1)
    binder=(1-c)
    h+=.058*grit+.057*fines-.26*binder*loss+.065*group
    h=blur(h,.51,mode='wrap')
    h-=h.mean()
    # Calibrate on longitudinal traces. Independent validation runs transverse.
    h*=.625/np.mean(profile(h))
    stats=profile(h.T)
    assert .4<stats.mean()<.8
    polish=c*np.clip(h*1.32+.52,0,1)
    bleed=np.clip((.08-loss)*7,0,1)
    lum=61+7*grit+5*fines+5*group+4*patch-18*binder*loss+c*(81*t-19)+12*polish-6*bleed
    rgb=np.stack((lum+9*c*w+1,lum+2*c*w,lum-11*c*w-1),2)/255
    rough=.735+.055*grit+.037*fines+.061*loss-.214*polish-.10*bleed
    sy,sx=[(np.roll(h,-1,i)-np.roll(h,1,i))/(2*pitch) for i in (0,1)]
    n=np.stack([-sx,-sy,np.ones_like(h)],2)
    n/=np.linalg.norm(n,axis=2,keepdims=True)
    if __import__('sys').argv[-1]=='--fresh':
        # Newly rolled binder partially fills the voids and coats stone faces.
        # Residual relief and polished highlights still follow the graded mix.
        h=blur(.62*h+.056*fines,.65,mode='wrap')
        sy,sx=[(np.roll(h,-1,i)-np.roll(h,1,i))/(2*pitch) for i in (0,1)]
        n=np.stack([-sx,-sy,np.ones_like(h)],2)
        n/=np.linalg.norm(n,axis=2,keepdims=True)
        lum=41+4*grit+3*fines+2*group+1.7*patch+c*(28*t-9)+4*polish
        rgb=np.stack((lum*.959,lum*.98,lum*1.02),2)/255
        rough=.508+.046*grit+.032*fines+.031*group-.093*polish
        for name,val in [('color',rgb),('normal',.5+.5*n),('mr',np.stack([np.ones_like(h),np.clip(rough,.3,.75),np.zeros_like(h)],2))]:
            Image.fromarray(np.rint(np.clip(val,0,1)*255).astype('uint8')).save(basepath/f'repair-{name}.png',compress_level=2)
        print('Fresh course mean brightness, roughness and surface depth',lum.mean(),rough.mean(),profile(h.T).mean())
        return
    for name,val in [('color',rgb),('normal',.5+.5*n),('mr',np.stack([np.ones_like(h),np.clip(rough,.29,.94),np.zeros_like(h)],2))]:
        Image.fromarray(np.rint(np.clip(val,0,1)*255).astype('uint8')).save(basepath/f'asphalt-{name}.png',compress_level=2)
    np.save(basepath/'mm.npy',h)
    Image.fromarray(np.clip(32768+14000*h,0,65535).astype('uint16')).save(basepath/'height.png')
    report={'count':counts.tolist(),'exposed':float(c.mean()),'pitch_mm':pitch,'transverse_mm':float(stats.mean()),'segments':len(stats),'sd_mm':float(stats.std()),'mean_color':float(lum.mean())}
    (basepath/'mix.json').write_text(json.dumps(report,indent=2))
    print(report)
if __name__=='__main__':build()
