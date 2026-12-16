"""Check true lateral surface profiles on both sides of the most worn joint."""
from profile6570 import *
from front_install import stage
from tooling import PANEL_ORIGIN,PANEL_PITCH
def check_flakes():
    from spall import flake
    gaps=np.linspace(-42,42,1681)[:,None]
    offsets=np.linspace(0,4.4,441)[None,:]
    baseline=np.clip(1.13-offsets*(.94+gaps*.27)-.61*abs(gaps),0,1)
    fixed=flake(gaps,offsets)
    outside=np.abs(gaps[:,0])>=2
    assert baseline[outside].max()==1
    assert fixed[outside].max()==0 and np.diff(fixed,axis=1).max()<=0
    print('Off-site loss in 741321 samples', np.count_nonzero(baseline[outside]),'->',np.count_nonzero(fixed[outside]))
def profile(folder):
    g,r=get(folder)
    node=next(n for n in g['nodes'] if n['name']=='6570 / custom masonry.002')
    for pr in g['meshes'][node['mesh']]['primitives']:
        k=g['materials'][pr['material']]['name']
        x,y,z=local(node,r(pr['attributes']['POSITION'])).T
        s=x-.17665*y;d=y+.17665*x+8.579
        u=s-PANEL_ORIGIN-8*PANEL_PITCH
        print(k,len(x),np.round([d.min(),d.max()],4))
        if k!='6570 broom':continue
        for lo in [.015,.12,.26,.41,.74,1.01]:
            rows=[]
            dz=(z+.3204-.0076*d)*1000
            for h in np.arange(-.04,.151,.005):
                m=(d>=lo)&(d<lo+.03)&(u>=h)&(u<h+.005)
                if m.any():rows.append((int(round(h*1000)),round(float(dz[m].min()),1)))
            print(lo,[(a,b) for a,b in rows if b<-2.6])
    print(origin,XH,YH)
if __name__=='__main__':
    check_flakes()
    profile(stage)
