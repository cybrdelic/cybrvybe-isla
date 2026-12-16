"""Compare the shipped quadrature with fine integration through an unpruned density."""
import json
import numpy as np
from coast_check import volume, smooth, sun, noise, lab
from PIL import Image,ImageFont,ImageDraw

out=lab/'cloud/review'
d=np.array([-.744,.402,.534])
d/=np.linalg.norm(d)

def column(t,cover,ray,n=None,origin=(90,16),broad=False,evolve=False):
    # Composite trapezoids have nodes at the ends, unlike shader midpoint steps.
    if n:
        h=np.linspace(0,1,n+1)
        weights=np.ones(n+1)/n
        weights[[0,-1]]*=.5
    else:
        steps=9 if broad else int(np.clip(np.ceil(114/ray[1]/7.4),20,72))
        h=(np.arange(steps)+.5)/steps
        weights=np.full(steps,1/steps)
    xy=(origin+(395+114*h[:,None])*ray[[0,2]]/ray[1]-t[:,None,None]*[2.88,-2.16])/420+[7.2,8.3]
    q=np.concatenate([xy,np.broadcast_to(h,xy.shape[:-1])[...,None]],axis=-1)
    field=.64*noise(xy+h[:,None]*[.08,-.03])+.78*cover-.845
    field+=.36*volume(q@[[2.96,2.22,0],[-2.22,2.96,0],[.19,-.14,1.45]])
    field-=.21*smooth(.36,1,h)+.19*(1-smooth(0,.22,h))
    if broad:
        rho=smooth(-.063,.173,field)
        path=(rho*smooth(0,.14,h)*(1-smooth(.62,1,h)))@weights
        return np.exp(-path*114/ray[1]*.035*.65*smooth(0,.12,cover))
    v=q*[10.4,10.4,3.2]
    if evolve:
        travel=3.6*t[:,None]
        v[...,0]+=.72*(h-.24)*np.sin(.006*travel)
        v[...,1]+=.72*(h-.24)*(1.-np.cos(.006*travel))
        v[...,2]+=.38*np.sin(.009*travel)
    fold=volume(v)-.5
    warp=fold[...,None]*[1.12,.56,-.82]
    roll=volume(v[...,[1,2,0]]*2.45+warp)-.5
    eddy=v[...,[2,0,1]]*5.2+warp+roll[...,None]
    wisp=volume(eddy)-.5
    curl=eddy@[[.8,.6,0],[-.6,.8,0],[0,0,1]]
    lace=volume(curl*2.17+1.65*np.stack([wisp,roll,fold],-1))-.5
    rho=smooth(.010,.100,field+.17*fold+.105*roll+.058*wisp+.029*lace)
    path=(rho*(smooth(0,.14,h)*(1-smooth(.62,1,h))))@weights
    return np.exp(-path*114/ray[1]*.035*.65*smooth(0,.12,cover))

def stats(a,b):
    errors=np.abs(a-b)
    return dict(mae=float(errors.mean()),p95=float(np.percentile(errors,95)),max=float(errors.max()))

def disk_check(t,cover):
    # Stratify in squared radius and azimuth to integrate the finite sun.
    right=np.cross(d,[0,1,0])
    right/=np.linalg.norm(right)
    up=np.cross(right,d)
    samples=[]
    for i in range(12):
        theta=i*np.pi*(3-np.sqrt(5))
        r=np.sqrt((i+.5)/12*(1-.9999891**2))
        ray=d+r*(np.cos(theta)*right+np.sin(theta)*up)
        ray/=np.linalg.norm(ray)
        samples.append([column(t,cover,ray),column(t,cover,ray,256)])
    approx,reference=np.mean(samples,axis=0)
    return stats(approx,reference)

def plot(a,b,ref):
    im=Image.new('RGB',(1280,526),'#101b21')
    dr=ImageDraw.Draw(im)
    def label(x,y,s,size=20,c='#bfced6'):
        dr.text((x,y),s,font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',size),fill=c)
    label(46,19,'Direct sunlight at the house as the clouds move',30,'#f6f1e8')
    label(47,69,'Calculated transmission at 1 m above ground  ·  53% cover  ·  3.6 m/s wind  ·  fixed sun')
    start=int(np.argmax(np.abs(ref-a)))
    start=max(0,min(len(ref)-121,start-60))
    for i in range(5):
        y=421-61*i
        dr.line((100,y,1220,y),fill='#2e454d',width=1)
        label(33,y-14,f'{i*25}%')
    for i in range(7):label(88+186*i,437,f'{start+i*20} s')
    for k,(data,c,name,w) in enumerate([(ref,'#fafafa','256 intervals per ray',7),(a,'#ffa761','Before',3),(b,'#24cdbb','After',3)]):
        x=[100,406,592][k]
        dr.line((x,134,x+40,134),fill=c,width=w)
        label(x+52,119,name)
        dr.line([(100+1120*i/120,421-244*val) for i,val in enumerate(data[start:start+121])],fill=c,width=w)
    label(99,478,'Elapsed simulation time. The fine reference and the new estimate overlap where they agree.',18)
    im.save(out/'trace.png')

if __name__=='__main__':
    out.mkdir(parents=True,exist_ok=True)
    t=np.arange(1200.)
    results={}
    for cover in [.34,.53]:
        old=sun(9,cover)
        new=column(t,cover,d)
        ref=column(t,cover,d,256)
        check=column(t[::10],cover,d,512)
        results[str(cover)]=dict(before_vs_original=stats(old,sun(256,cover,True)),
            before_vs_new=stats(old,ref),after=stats(new,ref),convergence=stats(check,ref[::10]),
            initial=[old[0],new[0],ref[0]],disk=disk_check(t[::10],cover))
        if cover==.53:plot(old,new,ref)
    assert np.all(column(t[:60],0,d)==1)
    print(json.dumps(results))
    (out/'error.json').write_text(json.dumps(results,indent=2))
    for result in results.values():
        assert result['after']['mae']<.01 and result['after']['p95']<.04
        assert result['convergence']['mae']<.001
        assert result['disk']['mae']<.01 and result['disk']['p95']<.04

