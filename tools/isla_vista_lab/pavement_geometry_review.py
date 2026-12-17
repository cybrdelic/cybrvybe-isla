"""Verify stored geometry directly. No masks, shading, normals or generator fields needed."""
from pathlib import Path
import numpy as np,json
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
root=Path(__file__).resolve().parents[3]/'renders/6570/growth/pavement-life'
out=root/'diagnosis'
out.mkdir(exist_ok=True)
def fraction(q,t):
    # Linear interpolation on a triangle. Clip against the scalar isocontour
    # and compute the area of either the cut-off tip or its complement.
    a,b,c=np.sort(q,axis=1).T
    res=(a>t).astype(float)
    left=(a<=t)&(t<b);right=(b<=t)&(t<c)
    res[left]=1-(t-a[left])**2/((b[left]-a[left])*(c[left]-a[left]))
    res[right]=(c[right]-t)**2/((c[right]-a[right])*(c[right]-b[right]))
    return res
def components(f):
    _,t=np.unique(f,return_inverse=True)
    t=t.reshape(-1,3)
    graph=coo_matrix((np.ones(t.size,dtype='u1'),(t.ravel(),np.roll(t,1,axis=1).ravel())))
    return connected_components(graph,directed=False,return_labels=False)
def analyze():
    assert np.allclose(fraction(np.array([[0.,1,1],[0,0,1],[0,1,2],[1,1,1],[0,0,0]]),.5),[.75,.25,.875,1,0])
    z=np.load(root/'step-0.npz');p=z['p'];f=z['f']
    mask=(abs(p[:,0])<1.33)&(-p[:,1]>.06)&(-p[:,1]<2.13)
    use=mask[f].all(1);f=f[use]
    u,v,w=p[f,:2].astype(float).transpose(1,0,2);v-=u;w-=u
    area=(v[:,0]*w[:,1]-v[:,1]*w[:,0])*.5
    assert area.min()>0
    def pct(m):return round(float(100*(area*m).sum()/area.sum()),4)
    ed=np.stack([np.linalg.norm(edge,axis=1) for edge in [v,w,v-w]],axis=1)
    data=dict(totalArea=area.sum(),spanOver6mm=pct(ed.max(1)>.006),spanOver10mm=pct(ed.max(1)>.01),edgeQuantiles_mm=np.percentile(ed,[5,50,95,99]).__mul__(1000).round(2).tolist(),rawComponents=int(components(f)))
    key=np.ascontiguousarray(p[:,:2]).view('uint64').ravel()
    _,index=np.unique(key,return_inverse=True)
    data['weldedComponents']=int(components(index[f]))
    data['extraCoincidentVertices']=int(np.unique(f).size-np.unique(index[f]).size)
    print(data,flush=True)
    records=[];old=p;old_uv=z['uv'][use];prev_exp=None
    for i in range(6):
        z=np.load(root/f'step-{i}.npz');v=z['p']
        assert np.array_equal(v[:,:2],p[:,:2]) and np.array_equal(z['f'][use],f)
        uv=z['uv'][use]
        delta=(p[:,2]-v[:,2])*1000
        rise=(v[:,2]-old[:,2])*1000
        y=delta[f].astype(float)
        exposure=z['exposed'][f].mean(1)
        update=np.abs(uv-old_uv).max((1,2))>.00025
        m=dict(stage=i+1,dropMax_mm=round(float(y.max()),3),meanDrop_mm=round(float(np.average(y.mean(1),weights=area)),4),netLowerVolume_L=round(float((y.mean(1)*area).sum()),2),drop10pct=pct(fraction(y,10)),drop40pct=pct(fraction(y,40)),riseSincePrev0_5pct=pct(fraction(rise[f].astype(float),.5)),uvChangePct=pct(update),changedOnFlatPct=pct(update&(np.abs(y).max(1)<1)),exposedPct=pct(exposure>.5),exposedRevertsPct=0 if prev_exp is None else pct((prev_exp>.5)&(exposure<=.5)))
        print(m,flush=True)
        records.append(m);old=v;old_uv=uv;prev_exp=exposure
    data['stages']=records
    (out/'geometry.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':analyze()
