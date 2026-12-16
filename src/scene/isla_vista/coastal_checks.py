"""Reference integrals for clouds, indirect light, haze, camera and liquid film."""
import numpy as np,json
from cloud_check import column,d,stats,lab
from coast_check import mixture,air
def run():
    out=lab/'light'
    out.mkdir(exist_ok=True)
    t=np.arange(0,1200,4.)
    clouds={}
    for cover in (.34,.53):
        ref=column(t,cover,d,n=256,evolve=True)
        approx=column(t,cover,d,evolve=True)
        test=stats(approx,ref)
        test['finer']=stats(ref[::5],column(t[::5],cover,d,n=512,evolve=True))['mae']
        test['frozen_shape_mae']=stats(ref,column(t,cover,d))['mae']
        clouds[cover]=test
    # Fresnel power averaged with projected solid angle, evaluated on
    # the water side, including directions above the critical angle.
    mu=(np.arange(65536)+.5)/65536
    n=1.333
    c=np.sqrt(np.maximum(0,1-n*n*(1-mu*mu)))
    fresnel=.5*(((n*mu-c)/(n*mu+c))**2+((mu-n*c)/(mu+n*c))**2)
    R=(2*mu*fresnel).mean()
    a=np.linspace(0,1,201)
    returns=sum(a*(1-R)*(a*R)**i for i in range(72))
    wet=a*(1-.473)/(1-.473*a)
    white,ground=mixture()
    haze={}
    for length in [6,35,70,150,300,400]:
        fine=air(length,1024)
        haze[length]=[float(max(abs(air(length,n)-fine))) for n in (2 if length<=70 else 6,int(np.clip(np.ceil(length/18),2,12)))]
    # Validate shutter-independent temporal adaptation in EV and optical falloff.
    errors=[]
    for speed in (.85,2.1):
        for fps in (15,30,60,120):
            ev=0
            for i in range(fps):ev+=(1-ev)*(1-np.exp(-speed/fps))
            errors.append(abs(ev-(1-np.exp(-speed))))
    peak=np.linspace(0,200,50001)
    x=np.maximum(0,peak-.82)
    shoulder=peak*(1-x/(peak+.00001)*x/(x+3.8))
    slopes=np.linspace(0,2,100)
    lens_err=np.max(abs((1+slopes**2)**-2-np.cos(np.arctan(slopes))**4))
    data=dict(clouds=clouds,white=white,ground=ground,transmission_max_abs=haze,
        internal_reflection=R,wet_err=float(max(abs(returns-wet))),ev_err=float(max(errors)),cos4_err=lens_err)
    (out/'numerics.json').write_text(json.dumps(data,indent=2))
    print(data)
    assert all(s['mae']<.01 and s['p95']<.04 and s['finer']<.001 for s in clouds.values())
    assert abs(white-1)<.003 and abs(ground-.5)<.003
    assert np.all(np.diff(shoulder)>=0) and max(errors)<1e-5 and lens_err<1e-6
    assert data['wet_err']<.002 and np.all(wet<=a+1e-8)
    assert max(v[1] for v in haze.values())<.01
if __name__=='__main__':run()
