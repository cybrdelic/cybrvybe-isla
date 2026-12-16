from mantle import *
from scipy.spatial import cKDTree
evidence={}
for tag in ('tree70','tree71','tree72','tree73','wind','weightless'):
    m=dict(np.load(lab/(tag+'-mesh.npz')))
    m.update(dict(np.load(lab/(tag+'-mantle.npz'))))
    for key,a in np.load(lab/'retained'/(tag+'-mantle.npz')).items():
        np.testing.assert_array_equal(a,m[key])
    n=385 if tag in ('tree70','wind','weightless') else 209
    skin=m['stemP'].reshape(-1,n,3)
    np.testing.assert_array_equal(skin[:,0],skin[:,-1])
    edges=m['bootF']
    pairs=np.stack([edges,np.roll(edges,-1,1)],axis=2).reshape(-1,2)
    _,counts=np.unique(np.sort(pairs,axis=1),axis=0,return_counts=True)
    assert (counts==2).all()
    anchors=m['towP'].reshape(-1,10,3,3)[:,0,1]
    dist=cKDTree(m['bootP']).query(anchors)[0]
    assert dist.max()<1e-6
    anchor=m['fiberP'].reshape(-1,10,3,3)[:,0,1]
    gaps=[]
    for pt in anchor:
        row=np.searchsorted(skin[:,0,2],pt[2])
        cell=skin[max(0,row-2):row+2].astype(float)
        a=cell[:-1].reshape(-1,3);b=cell[1:].reshape(-1,3)-a
        t=np.clip(((pt-a)*b).sum(1)/(b*b).sum(1),0,1)
        gaps.append(np.linalg.norm(a+b*t[:,None]-pt,axis=1).min())
    print(tag,max(gaps),len(anchors),flush=True)
    assert max(gaps)<5e-6
    evidence[tag]=dict(maxAnchorGapUM=float(max(gaps)*1e6),brokenEdgeTows=len(anchors),faces=len(edges))
for k in ('wind','weightless'):
    for c in ('boot','tow'):
        np.testing.assert_array_equal(np.load(lab/(k+'-mantle.npz'))[c+'F'],np.load(lab/'tree70-mantle.npz')[c+'F'])
# Analytical end compliance, including zero-load and a stiffer tissue.
np.testing.assert_allclose(cantilever(.2,.2,19,3000,0),3000*.2**4/(8*19))
assert cantilever(.2,.2,19,0,0)==0.
for stiff in (.75,1.,1.5):
    evidence[str(stiff)]=build('tree70',stiff,False)['medianMM']
assert evidence['0.75']>evidence['1.0']>evidence['1.5']
(lab/'mantle-checks.json').write_text(json.dumps(evidence,indent=2))
print(evidence['0.75'],evidence['1.0'],evidence['1.5'])
