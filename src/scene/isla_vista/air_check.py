"""Independent quadrature and repeatability checks for the 6570 daylight study."""
from pathlib import Path
import json, math, re
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.integrate import quad
from air import OUT, LUT, diffuse, transmission

def reference(mu):
    # Integrate in altitude via the impact parameter, independent of path stepping.
    # h=x^2 removes the singularity at the tangent ray.
    def column(rho):
        def integrand(x):
            h=x*x
            return rho(h)*2*x*(6360+h)/math.sqrt(h*(12720+h)+(6360*mu)**2)
        return quad(integrand,0,math.sqrt(60),points=np.sqrt([10,25,40]),epsabs=1e-10)[0]
    r=column(lambda h: math.exp(-h/8))
    m=column(lambda h: math.exp(-h/1.2))
    o=column(lambda h: max(0,1-abs(h-25)/15))
    return np.exp(-r*np.array([.005802,.013558,.0331])-m*.032-o*np.array([.00065,.001881,.000085]))

def verify():
    mu=np.array([0,.001,.01,.05,.1,.2,.402,.78,1])
    expected=np.array([reference(u) for u in mu])
    t=transmission(np.array(0.),mu)
    n=128
    d=np.sqrt((6360*mu)**2+60*12780)-6360*mu
    faces=d[:,None]*(np.arange(n+1)/n)**2
    mid=.5*(faces[:,1:]+faces[:,:-1])
    h=np.sqrt(6360**2+mid**2+12720*mu[:,None]*mid)-6360
    ext=np.exp(-h/8)[...,None]*[.005802,.013558,.0331]+.032*np.exp(-h/1.2)[...,None]+np.maximum(0,1-abs(h-25)/15)[...,None]*[.00065,.001881,.000085]
    cpu=np.exp(-np.sum(ext*np.diff(faces)[...,None],axis=1))
    assert not transmission(np.array(0.),np.array([-.1])).any()
    assert (np.diff(cpu,axis=0)>=0).all()
    h0,m0,g0,r=diffuse(mu)
    h1,m1,g1,_=diffuse(mu,layers=240,streams=24)
    err=dict(solar_table=float(abs(t-expected).max()),solar_runtime=float(abs(cpu-expected).max()),
             ground_flux_relative=float(abs(g0-g1).max()/g1.max()),
             last_over_first=r[-1]/r[0])
    tex=cv2.imread(str(LUT),-1)[:,:,::-1]
    assert tex.shape==(384,1024,3) and np.isfinite(tex).all() and tex.min()>=0
    tiles=tex.reshape(4,96,8,128,3).transpose(0,2,1,3,4).reshape(32,96,128,3)
    assert np.all(np.ptp(tiles[:,94],axis=1)<.001)
    assert tiles[20,41,0].mean()>tiles[20,41,-1].mean()
    (OUT/'checks.json').write_text(json.dumps(err,indent=2))
    print(err,flush=True)
    assert max(err['solar_table'],err['solar_runtime'])<.002
    assert err['ground_flux_relative']<.01

def report():
    names=['clear','air','noon','bare']
    def rgb(p):
        return np.asarray(Image.open(p).convert('RGB').resize((960,720)),float)
    target=rgb(OUT/'target.png')
    result={}
    board=Image.new('RGB',(1500,1196),'#14212b')
    draw=ImageDraw.Draw(board)
    font=ImageFont.truetype('segoeuib.ttf',21)
    for i,name in enumerate(names):
        folder=OUT/name
        args=json.loads((folder/'settings.json').read_text())
        log=(folder/'render.log').read_text()
        meshes=re.search(r'(\d+) tris, (\d+) BLASes',log).groups()
        ims=[rgb(folder/f'repeat{j}.png') for j in range(3)]
        frame=rgb(folder/'street.png')
        lum=frame@[.2126,.7152,.0722]
        def diff(a,b):
            return float(abs(cv2.resize(a,(24,18),interpolation=cv2.INTER_AREA)-cv2.resize(b,(24,18),interpolation=cv2.INTER_AREA)).mean())
        result[name]=dict(meshes=meshes,repeat_ms=args['wall_ms'][-3:],repeat_pixel_mad=float(abs(ims[0]-ims[2]).mean()),
                         coarse_target_mad=diff(frame,target),sky_rgb=frame[20:100,430:600].mean((0,1)).round(1).tolist(),
                         luminance_percentiles=np.percentile(lum,[1,50,99]).tolist(),highlight_clip=float((frame>=254).all(axis=2).mean()))
    print(result)
    assert len({v['meshes'] for v in result.values()})==1
    (OUT/'results.json').write_text(json.dumps(result,indent=2))
    for i,(f,label) in enumerate([('clear/street','Original sky'),('air/street','Simulated afternoon'),('noon/street','Higher sun'),('target','ImageGen target')]):
        x=750*(i%2)+10
        y=598*(i//2)+5
        draw.text((x+4,y),label,font=font,fill='white')
        board.paste(Image.open(OUT/(f+'.png')).resize((730,548),Image.Resampling.LANCZOS),(x,y+36))
    board.save(OUT/'light.jpg',quality=94)

if __name__=='__main__':
    verify()
    if (OUT/'clear/settings.json').exists():
        report()
