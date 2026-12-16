"""Weld the actual study footprint and refine its sparse areas just once.
Positions and material identities are common to every load step."""
from model import *
from PIL import Image
from scipy.spatial import Delaunay,cKDTree
from road_failure import uv
def sample(a,u):
    return map_coordinates(a,[u[:,1]*len(a)-.5,u[:,0]*len(a)-.5],order=1,mode='grid-wrap')
def maps():
    # Split at the wavelength resolved by explicit stone relief. Blender
    # tangent V points up in the image, whereas file rows increase downward.
    h=np.load(lab/'asphalt/mm.npy').astype('f')
    crown=blur(h,2.28,mode='wrap')
    residual=h-crown
    dy,dx=[(np.roll(residual,-1,i)-np.roll(residual,1,i))/.9765625 for i in (0,1)]
    normal=np.stack([-dx,dy,np.ones_like(dx)],axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    Image.fromarray(np.rint((normal+1)*127.5).astype('u1')).save(out/'grain-normal.png')
    # The base uses its own non-periodic height profile in mesh space and a
    # separately scaled angular grit map for its finer texture.
    path=lab/'assets/isla_vista/maps'
    grit=np.asarray(Image.open(path/'grit-Diffuse.jpg')).astype('f').mean(2)
    q=blur(grit,1,mode='wrap')-blur(grit,24,mode='wrap')
    q=np.clip(q/q.std(),-2.4,2.4)
    np.save(out/'floor.npy',q)
    return crown
def build():
    crown=maps()
    rng=np.random.default_rng(97613)
    ref=np.load(source/'road.npz')['p']
    # Uniform sampling budget in world metres. Never feed a previous crack
    # mask, surface height or previous UV seam into a new failure history.
    use=(abs(ref[:,0])<2.038)&(ref[:,1]<-.0025)&(ref[:,1]>-2.845)
    raw=ref[use,:2].astype(float)
    cell=.00365
    key=np.floor(raw/cell).astype(int)
    _,ids=np.unique(key[:,0]*2000+key[:,1],return_index=True)
    p=raw[ids]
    pos=np.array([0,-1.424])+rng.uniform(-1,1,(990000,2))*[2.038,1.421]
    # Rejection of near duplicates plus two passes to fill thinly
    # sampled neighborhoods without introducing regular diagonal lines.
    for test in np.array_split(pos,3):
        test=test[cKDTree(p).query(test,distance_upper_bound=.00275)[0]==np.inf]
        close=cKDTree(test).query_pairs(.00218,output_type='ndarray')
        ok=np.ones(len(test),bool);ok[close[:,1]]=False
        p=np.vstack((p,test[ok]))
    x=np.linspace(-2.04,2.04,1115)
    y=np.linspace(-2.848,-.00024,752)[1:-1]
    p=np.vstack((p,np.c_[x,x*0-.00024],np.c_[x,x*0-2.848],np.c_[y*0-2.04,y],np.c_[y*0+2.04,y]))
    p=p.astype('f')
    f=Delaunay(p).simplices.astype('i')
    u=uv(p[:,0]+9.90,-p[:,1]).astype('f')
    # Use the original mix in material coordinates. Face loops will convert V.
    def area(x,f):
        a,b,c=x[f].astype(float).transpose(1,0,2)
        b-=a;c-=a
        return (b[:,0]*c[:,1]-b[:,1]*c[:,0])*.5
    ar=area(p,f)
    assert ar.min()>0
    # Limit texture distortion at local extremes of the mix phase warp.
    uvarea=area(u,f)
    print('original orientation issues',int(np.sum(uvarea>=0)),flush=True)
    assert (uvarea<0).all()
    signal=sample(crown,u)
    beduv=(p@np.array([[.934,.357],[.357,-.934]],'f'))/.68
    bed=sample(np.load(out/'floor.npy'),beduv)
    np.savez(out/'rest.npz',p=p,f=f,u=u,stone=signal,beduv=beduv,bed=bed,area=ar)
    delta=np.roll(p[f],1,axis=1)-p[f]
    longest=np.linalg.norm(delta,axis=2).max(1)
    rec=dict(vertices=len(p),faces=len(f),observedPlanPoints=len(ids),area=float(ar.sum()),over10mm=float(ar[longest>.01].sum()/ar.sum()),p95mm=float(np.percentile(longest,95)*1000))
    (out/'rest.json').write_text(json.dumps(rec))
    print(rec,flush=True)
if __name__=='__main__':build()
