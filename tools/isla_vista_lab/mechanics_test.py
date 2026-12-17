"""Numerical checks for the four baked palms. Run after stem_load.py."""
import json, time, platform
import numpy as np
from growth import lab,canopy
from biomechanics import laminate,tip_work,strips,filaments
from palm_surface import membrane

results=dict(runtime=platform.python_version(),numpy=np.__version__,cpu=platform.processor())
rect=np.array([[-.5,0],[.5,0],[.5,1],[-.5,1],[-.5,0]])
E=1.25e9;w=.014;h=.007
area,y,EI=laminate(rect,w,h,.73,E,E)
np.testing.assert_allclose([area,y,EI],[w*h,h/2,E*w*h**3/12],rtol=1e-12)
ell=.1;q=.004
line=strips(np.zeros((1,3)),np.array([[1.,0.,0.]]),np.array([ell]),np.array([[EI]]),np.array([[0.,0.,-q]]),0.,links=48)
results['stripRelativeError']=float(abs(-line[0,-1,2]/(q*ell**4/(8*EI))-1))
assert results['stripRelativeError']<.002
def strand(gravity,curl,N):
    return filaments(np.zeros((1,3)),np.array([[1.,0.,0.]]),np.array([ell]),np.array([EI]),np.array([[0.,0.,-gravity]]),np.array([curl]),links=N)[0]
for N in (9,36):
    err=float(abs(-strand(q,0.,N)[-1,2]/(q*ell**4/(8*EI))-1))
    results['strandError'+str(N)]=err
    assert err<1.1/N**2
arc=strand(0.,1.,9)
np.testing.assert_allclose(arc[-1],ell*np.array([np.sin(1),0.,np.cos(1)-1]),atol=ell*.0006)
np.testing.assert_allclose(np.linalg.norm(np.diff(arc,axis=0),axis=1),ell/9,rtol=1e-12)
field=np.ones((24,64));theta=2*np.pi*3/64
pressure=(310+200*np.cos(theta*np.arange(64)))*field
u,err,count=membrane(pressure,field*1e6,field*3.,field*5.,.004,.003)
ref=310/1e6+(pressure-310)/(1e6+4*5.*np.sin(theta/2)**2/.003**2)
results['membraneRelativeError']=float(abs(u-ref).max()/abs(ref).max())
assert results['membraneRelativeError']<3e-5
v=np.array([[1.,0.,0.]]*2)
c=np.array([[[1.,0.,0.],[np.cos(.25),np.sin(.25),0.]]]*2)
work,rigid,_=tip_work(v,c,np.array([.002,.004]),np.full((2,2),.72),np.zeros((2,2)),np.zeros((2,2)),np.full(2,.008))
np.testing.assert_allclose(rigid[1]/rigid[0],16.,rtol=1e-12)
np.testing.assert_allclose(np.diff(work[1])/np.diff(work[0]),16.,rtol=1e-9)
assert np.all(work[:,1]<work[:,0])
for seed in range(70,74):
    prefix='tree'+str(seed)
    with np.load(lab/(prefix+'.npz')) as f:m=dict(f)
    paths=np.split(m['root'],np.cumsum(m['count'])[:-1])
    assert (m['radius']>0).all()
    for i,j in enumerate(m['parent']):
        if j>=0:assert j<i and (paths[j]==paths[i][0]).all(axis=1).any()
    d=np.load(lab/(prefix+'-mesh.npz'))
    assert d['applied']
    for ch in ('stem','leaf','rib','root','fiber'):
        p=d[ch+'P'];faces=d[ch+'F']
        assert np.isfinite(p).all() and 0<=faces.min() and faces.max()<len(p)
    # A fiber must begin on the edge of the deformed tissue, even after bending.
    stem=d['stemP'].reshape(-1,385 if seed==70 else 209,3).astype(float)
    anchor=d['fiberP'].reshape(-1,10,3,3)[:,0,1].astype(float)
    distances=[]
    for pt in anchor:
        idx=np.searchsorted(stem[:,0,2],pt[2]).clip(1,len(stem)-1)
        # Bending rotates each section. A ring's opposite edge sits at a
        # different height from column zero, so include neighboring rows.
        cells=stem[max(0,idx-2):idx+2]
        a=cells[:-1].reshape(-1,3);b=cells[1:].reshape(-1,3)-a
        t=np.clip(((pt-a)*b).sum(1)/(b*b).sum(1),0,1)
        distances.append(np.linalg.norm(a+b*t[:,None]-pt,axis=1).min())
    row=results[prefix]=json.loads((lab/(prefix+'-cortex.json')).read_text())
    row['maxAnchorGapMicrons']=max(distances)*1.e6
    row['primary']=int(sum(m['parent']<0));row['lateral']=int(sum(m['parent']>=0))
    print(prefix,row,flush=True)
    assert row['maxAnchorGapMicrons']<5 and len(distances)==row['detached']
    if seed!=70:continue
    n=len(m['history'])
    for mode,scale,legacy in [('baseline',1,True),('soft',.8,False),('nominal',1,False),('hard',1.25,False)]:
        def solve():return canopy(m,n,stiffness=scale,legacy=legacy)
        solve()
        durations=[]
        for _ in range(4):
            start=time.perf_counter();solved=solve();durations.append((time.perf_counter()-start)*1000)
        assert solved['error']<1e-8
        results[mode]=dict(meanTipZ=float(solved['lines'][:,-1,2].mean()),ms=durations,residual=float(solved['error']))
    assert results['soft']['meanTipZ']<results['nominal']['meanTipZ']<results['hard']['meanTipZ']
print({k:v for k,v in results.items() if not k.startswith('tree')})
(lab/'mechanics-check.json').write_text(json.dumps(results,indent=2))
