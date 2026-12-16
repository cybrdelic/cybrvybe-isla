"""Convergence of the sun shadow estimate, air column and ground path mixture."""
import numpy as np,json
from weather_check import noise,lab

def hash32(x):
    x=x.astype(np.uint32)
    x=(x^(x>>16))*np.uint32(0x7feb352d)
    x=(x^(x>>15))*np.uint32(0x846ca68b)
    return (x^(x>>16))/4294967296.

def volume(p):
    b=np.floor(p)
    f=p-b
    f=f*f*(3-2*f)
    key=(b@np.array([1,15731,789221])).astype('int64')
    result=np.zeros(key.shape)
    for a in range(8):
        corner=(a>>np.arange(3))&1
        result+=hash32(key+corner@[1,15731,789221])*np.prod(np.where(corner,f,1-f),axis=-1)
    return result

def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0,1)
    return u*u*(3-2*u)

def sun(n,cover=.34,full=False):
    d=np.array([-.744,.402,.534])
    d/=np.linalg.norm(d)
    h=(np.arange(n)+.5)/n
    t=np.arange(0,1200,1.)[:,None,None]
    xy=([90,16]+((395+114*h)/d[1])[:,None]*d[[0,2]]-t*[2.88,-2.16])/420+[7.2,8.3]
    w=noise(xy+h[:,None]*[.08,-.03])
    xyz=np.concatenate([xy,np.broadcast_to(h[None,:,None],xy.shape[:-1]+(1,))],axis=-1)
    p=xyz@np.array([[2.96,2.22,0],[-2.22,2.96,0],[.19,-.14,1.45]])
    f=.64*w+.36*volume(p)+.78*cover-.845-.21*smooth(.36,1.,h)-.19*(1-smooth(.0,.22,h))
    if full:
        v=xyz*[10.4,10.4,3.2]
        detail=volume(v)-.5
        warp=detail[...,None]*[1,.5,-.74]
        small=volume(v[...,[1,2,0]]*2.45+warp)-.5
        wisps=volume(v[...,[2,0,1]]*5.2+warp+small[...,None])-.5
        rho=smooth(-.015,.125,f+.149*detail+.073*small+.036*wisps)
    else:
        rho=smooth(-.063,.173,f)
    depth=(rho*smooth(0,.14,h)*(1-smooth(.62,1.,h))).mean(-1)*114/d[1]
    return np.exp(-depth*.035*.65*smooth(0,.12,cover))

def air(distance,n):
    x=(np.arange(n)+.5)*distance/n
    s=.8*(88+x)-.6*30-3.6*np.arange(0,360,2)[:,None]
    bank=smooth(-.58,.84,np.sin(.014*s+.008*30)+.4*np.sin(.032*s-.019*(88+x)))
    rh=.72+.15*bank+.045*np.sin(.041*s+.015*30)+.023*np.sin(.109*s-.027*(88+x))
    salt=((1+.35*rh/(1-rh))**(2/3)-1)*(.048+.16*bank)*np.exp(-1.6/26.)
    return np.exp(-(.032+.013558+salt.mean(-1))*distance/1000)

def mixture():
    # Independent uniform white furnace with a second test returning
    # light only from below. A vertical Lambertian should see 1 and 1/2.
    count=262144
    rng=np.random.default_rng(567)
    wh=[];low=[]
    for theta in [0,np.arctan(.8)]:
        phi=rng.random(count)*2*np.pi
        z=np.sqrt(rng.random(count))
        y=np.sqrt(1-z*z)*np.cos(phi)
        facing=z*np.cos(theta)+y*np.sin(theta)
        height=y*np.cos(theta)-z*np.sin(theta)
        guided=(facing-.8*height)/np.hypot(1,.8)
        a=np.maximum(facing,0)
        w=2*a/(a+np.maximum(guided,0))
        wh.append(w.mean());low.append((w*(height<0)).mean())
    return np.mean(wh),np.mean(low)

if __name__=='__main__':
    cheap=sun(9)
    fine=sun(160)
    rich=sun(160,full=True)
    white,ground=mixture()
    r=dict(beam_mae=abs(cheap-fine).mean(),beam_p95=np.percentile(abs(cheap-fine),95),
       full_field_mae=abs(cheap-rich).mean(),full_field_p95=np.percentile(abs(cheap-rich),95),
       first_beam=cheap[0],range=[cheap.min(),cheap.max()],white=white,ground=ground,
       air_max_error={k:abs(air(k,2 if k<=70 else 6)-air(k,1024)).max() for k in [6,35,70,150,400]})
    print(r,flush=True)
    (lab/'coast/checks.json').write_text(json.dumps(r,indent=2))
    assert np.all(sun(9,.0)==1.) and np.all(cheap>=sun(9,.65))
    assert abs(white-1)<.003 and abs(ground-.5)<.003 and r['beam_mae']<.02

