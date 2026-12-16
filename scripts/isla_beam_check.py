"""Compare disk-averaged secondary beam estimates with an unpruned 256-step integral."""
import json
from pathlib import Path
import sys
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src/scene/isla_vista'))
from cloud_check import column,stats

def check(s,cover):
    s=s/np.linalg.norm(s)
    right=np.cross(s,[0,1,0])
    right/=np.linalg.norm(right)
    up=np.cross(right,s)
    rng=np.random.default_rng(6570)
    t=rng.uniform(0,300,96)
    xz=rng.uniform([63,-10],[125,49],size=(96,1,2))
    means=[]
    for i in range(12):
        a=i*np.pi*(3-np.sqrt(5))
        r=np.sqrt((i+.5)/12*(1-.9999891**2))
        d=s+r*(right*np.cos(a)+up*np.sin(a))
        d/=np.linalg.norm(d)
        # column() places its origin at one metre above sea level.
        grid=xz+452*d[[0,2]]/d[1]-453*s[[0,2]]/s[1]
        base=np.floor(grid)
        f=grid-base
        estimate=0
        for ij in [(0,0),(0,1),(1,0),(1,1)]:
            weight=np.prod(np.where(np.array(ij),f,1-f),axis=-1)[:,0]
            cell=base+ij+s[[0,2]]/s[1]
            estimate+=weight*column(t,cover,s,origin=cell,evolve=True)
        full=column(t,cover,d,origin=xz,evolve=True)
        ref=column(t,cover,d,n=256,origin=xz,evolve=True)
        means.append([full,estimate,ref])
    old,grid,ref=np.mean(means,axis=0)
    return dict(baseline=stats(old,ref),grid=stats(grid,ref),change=stats(grid,old))

if __name__=='__main__':
    results={}
    for name,d in [('afternoon',[-.744,.402,.534]),('noon',[.028,.934,.357]),('low',[-.91,.22,.35])]:
        for cover in (.34,.56,.8):
            results[f'{name}-{cover}']=check(np.array(d),cover)
    path=root/'out/agents/solar-range/beam.json'
    path.write_text(json.dumps(results,indent=2))
    for name,row in results.items():
        print(name,*(round(row[k]['mae'],5) for k in ('baseline','grid','change')),round(row['grid']['p95'],4))
        # Transmittance is a fraction of incoming sunlight. Bound the
        # approximate bounce by one point on average and four at p95.
        assert row['grid']['mae']<.01 and row['grid']['p95']<.04, name
