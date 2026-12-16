"""Offline convergence and topology checks for the Isla Vista growth export."""
from pathlib import Path
import json
import numpy as np
lab=Path(__file__).resolve().parents[3]/'renders/6570/weather'
pack=lab/'assets/isla_vista'

def noise(p):
    i=np.floor(p)
    f=p-i
    f=f*f*(3-2*f)
    def corner(x,y):
        a,b=np.moveaxis(np.mod((i+[x,y]).astype('f')*np.array([123.34,456.21],'f'),1),-1,0)
        d=a*(a+45.32)+b*(b+45.32)
        return np.mod((a+d)*(b+d),1)
    def row(y):return corner(0,y)*(1-f[...,0])+corner(1,y)*f[...,0]
    return row(0)*(1-f[...,1])+row(1)*f[...,1]

def transmittance(n,x,z,t,cover=.34):
    s=np.array([-.744,.402,.534])
    s/=np.linalg.norm(s)
    h=(np.arange(n)+.5)/n
    p=np.stack([x,z],-1)[:,None,:]+((389+180*h)/s[1])[:,None]*s[[0,2]]
    q=(p-np.asarray(t).reshape(-1,1,1)*[2.88,-2.16])/420+[7.2,8.3]
    r=q@np.array([[.8,.6],[-.6,.8]])
    edge=noise(r*14.7+h[:,None]*[.8,-.1])-.5
    f=.60*noise(q+h[:,None]*[.14,-.05])+.24*noise(r*3.17+h[:,None]*[.35,.59])+.16*noise(q*8.4-h[:,None]*[.58,.35])+.125*edge
    dome=4*h*(1-h)
    u=np.clip((f+.78*cover-.24*(1-dome)-.85)/.135,0,1)
    return np.exp(-.024*.65*180/s[1]*(u*u*(3-2*u)*dome).mean(-1))

def wind(rate,ref=False):
    w=7.
    dt=1/rate
    y,v=0.,0.
    result=[]
    def force(t):
        x=63.-3.6*t
        z=68.
        g=1+.29*np.sin(.53*x+.31*z)+.19*np.sin(1.18*x-.41*z)+.09*np.sin(2.7*x+1.33*z)
        return .00128*(3.6*g)**2*np.hypot(1,.18*np.sin(.88*x+.24*z)) if t<=6 else 0.
    for k in range(1,rate*9+1):
        a=force(k*dt)
        if ref:
            # Independent small-step semi-implicit integration of the ODE
            v+=dt*(w*w*(a-y)-2*w*v)
            y+=dt*v
        else:
            d=y-a
            j=v+w*d
            y=a+(d+j*dt)*np.exp(-w*dt)
            v=(v-w*dt*j)*np.exp(-w*dt)
        if not k%(rate//30):result.append(y)
    return np.array(result)

def topology():
    g=json.loads((pack/'block.gltf').read_text())
    def array(idx):
        a=g['accessors'][idx]
        b=g['bufferViews'][a['bufferView']]
        dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        return np.memmap(pack/g['buffers'][b['buffer']]['uri'],dtype,'r',offset=a.get('byteOffset',0)+b.get('byteOffset',0),shape=(a['count'],3 if a['type']=='VEC3' else 1))
    groups={}
    for m in g['meshes']:
        for suffix in (' sheath margins',' crown'):
            if m.get('name','').startswith('6570 / ') and m['name'].endswith(suffix):
                groups.setdefault(m['name'][:-len(suffix)],{})[suffix]=m['primitives'][0]
    total=triangles=0
    for name,parts in groups.items():
        if len(parts)!=2:continue
        n=len(array(parts[' sheath margins']['attributes']['POSITION']))//605
        assert n
        for suffix,p in parts.items():
            vertices=array(p['attributes']['POSITION'])
            stride=len(vertices)//n
            assert len(vertices)==n*stride and stride%(605 if suffix==' sheath margins' else 85)==0
            faces=array(p['indices']).reshape(-1,3)
            ids=faces//stride
            assert ids.max()<n and (ids==ids[:,:1]).all()
            triangles+=len(faces)
        total+=n
    assert total>0
    return total,triangles

if __name__=='__main__':
    t=np.arange(0,1200,.5)
    x,z=np.full_like(t,90),np.full_like(t,16)
    fine=transmittance(192,x,z,t)
    steps=int(np.ceil(180*np.linalg.norm([-.744,.402,.534])/(14*.402)))
    coarse=transmittance(steps,x,z,t)
    e=abs(coarse-fine)
    transport=abs(coarse-transmittance(steps,x+2.88,z-2.16,t+1)).max()
    ref=wind(6000,True)
    tip=[float(np.max(abs(wind(rate)-ref))*2000) for rate in [30,60,120]]
    results=dict(six_step_p95=np.percentile(abs(transmittance(6,x,z,t)-fine),95),
                 fronds_and_faces=topology(),transmission_range=[coarse.min(),coarse.max()],
                 at_start=coarse[0],first_minute_min=coarse[:120].min(),mean_error=e.mean(),
                 p95_error=np.percentile(e,95),max_error=e.max(),advection_error=transport,
                 tip_error_mm=tip,calm_rad=abs(wind(30)[-1]))
    print(results)
    (lab/'checks.json').write_text(json.dumps(results,indent=2))
    assert e.mean()<.02 and np.percentile(e,95)<.08 and transport<1.e-8
    assert tip[0]<10 and tip[0]>tip[1]>tip[2] and results['calm_rad']<1.e-6

