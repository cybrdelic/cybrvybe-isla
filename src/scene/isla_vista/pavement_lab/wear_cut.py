"""Resample the actual damage. Preserve the mesh outside selected reaches."""
from edge_failure import *
import strata
from numba import njit
from scipy.ndimage import distance_transform_edt
import shutil
base=work/'fines'
mode=os.environ.get('DP_CUT','cut')
assert mode in ('cut','detail')
dst=work/mode
disk=dst/'district/assets/isla_vista'
source=base/'district/assets/isla_vista'
# Inward from the two curbs, target a few mm across the lip, greater spacing
# on the smooth shoulders. Both original 6570 road and outer network.
reaches=[(-32.1,.58,1.49,.78,.0038), (41.98,.64,1.37,.85,.0041),
         (174.98,6.12,1.55,1.05,.0037),(16.,3.64,2.2,3.81,.0115),
         (109.,3.25,1.53,1.38,.0095),(-13.,1.76,1.2,1.21,.0098),
         (-60.,6.97,1.39,.85,.0072),(64.,7.05,1.3,.79,.0073)]
if mode=='detail':
    reaches=[(-32.1,.55,1.18,.74,.0052),(41.98,.61,.98,.68,.0061),
             (174.97,6.14,1.14,.88,.0052),(16.,3.64,2.15,3.8,.0168),
             (109.,3.25,1.25,1.14,.013),(-13.,1.76,1.11,1.08,.013),
             (-60.,6.97,1.16,.72,.0105),(64.,7.05,1.11,.77,.011)]
@njit(cache=True)
def paint(grid,u,v,h,f):
    rows,cols=grid.shape
    for i,j,k in f:
        x0=u[i];y0=v[i];dx=u[j]-x0;dy=v[j]-y0;ex=u[k]-x0;ey=v[k]-y0
        det=dx*ey-dy*ex
        if abs(det)<1e-12:continue
        for y in range(max(0,int(min(y0,v[j],v[k]))),min(rows,int(max(y0,v[j],v[k]))+1)):
            for x in range(max(0,int(min(x0,u[j],u[k]))),min(cols,int(max(x0,u[j],u[k]))+1)):
                a=((x-x0)*ey-(y-y0)*ex)/det
                b=((y-y0)*dx-(x-x0)*dy)/det
                if a>=-1e-6 and b>=-1e-6 and a+b<=1.000001:grid[y,x]=h[i]+a*(h[j]-h[i])+b*(h[k]-h[i])
def fields(spec,s,d,z,f,idx):
    cx,cy,r,t,spacing=spec
    step=.002 if spacing<.007 else .004
    x0=cx-r-.16;y0=cy-t-.16
    u=(s-x0)/step;v=(d-y0)/step
    h=np.full((int(2*(t+.16)/step)+1,int(2*(r+.16)/step)+1),np.nan,'f')
    paint(h,u,v,z,f)
    holes=np.isnan(h)
    if holes.all():return None
    dist0,nearest=distance_transform_edt(holes,return_indices=True)
    h=h[tuple(nearest)]
    rng=np.random.default_rng(45412+idx)
    def soften(a,mm):return cv2.GaussianBlur(a,(0,0),mm*.001/step)
    def noise(size):
        return cv2.resize(rng.normal(size=tuple(max(2,int(n*step/size)) for n in h.shape)).astype('f'),h.shape[::-1],interpolation=cv2.INTER_CUBIC)
    # Estimate the plate and the exposed layer separately. A sharp transition
    # follows the locally worn boundary. Remove isolated interpolation spikes.
    high=soften(h,12)
    edge=noise(.024)*.0022+noise(.008)*.0014+noise(.051)*.0017
    core=soften((high<-.018).astype('f'),19)
    support=soften((high<-.012).astype('f'),7)
    slab=soften(np.maximum(h,-.012),23)*.64
    bed=soften(np.minimum(h,-.029),22)
    fracture=smooth((core-.5+edge*23)*4.6+.5)
    shoulder=smooth((support-.25)*1.85)
    dust=noise(.0054)
    relief=slab+(.0006*dust+.00054*noise(.012))*(.35+shoulder)
    relief-=.005*shoulder+.003*smooth((high* -1-.006)/.008)
    floor=bed+.0015*dust+.0013*noise(.014)
    if mode=='detail':
        # Keep aggregate relief most pronounced beside a sheared lip.
        # The bed itself should show packed grit, not a field of peaks.
        floor=bed+(.32+.36*(1-fracture))*(floor-bed)
    relief=relief*(1-fracture)+floor*fracture
    relief-=.0036*shoulder*(1-fracture)*smooth((.5-core)*4)
    # Keep untouched material boundaries and old asphalt joints pinned.
    valid=distance_transform_edt(~holes)*step
    mask=smooth((valid-.009)/.045)*smooth((-soften(h,8)-.001)/.004)
    mask*=smooth((r-abs(np.arange(h.shape[1])*step+x0-cx))/.32)[None,:]
    mask*=smooth((t-abs(np.arange(h.shape[0])*step+y0-cy))/.29)[:,None]
    shift=mask*(relief-h)
    return x0,y0,step,shift.astype('f')
def sample(field,s,d):
    x,y,q,a=field
    return map_coordinates(a,[(d-y)/q,(s-x)/q],order=1,mode='constant')
def selected(a,f,j,field_list):
    # Separate only the local triangle subset, rejoin via exact boundary positions.
    info=np.load(work/'strata'/f'pos{j}.npz')
    s,d,z=info['s'],info['d'],info['delta']
    subset=np.zeros(len(a),bool)
    limit=np.ones((H,W),'f')
    ss=L+step*np.arange(W);dd=step*np.arange(H)[:,None]
    for idx,spec in enumerate(reaches):
        x,y,r,t,pitch=spec
        nearby=(abs(s-x)<r+.39)&(abs(d-y)<t+.39)
        if not nearby.any():continue
        tri=f[nearby[f].any(1)]
        if not len(tri):continue
        field=fields(spec,s,d,z,tri,idx)
        if field is None:continue
        field_list.append((spec,field,j))
        subset|=nearby
        cols=abs(ss-x)<r+.2
        edge=np.maximum(abs(ss[cols]-x)-r,abs(dd-y)-t)
        spacing=pitch+.31*np.maximum(0,edge+.135)
        if mode=='detail':
            xx,yy=np.broadcast_arrays(ss[cols],dd)
            activity=np.abs(sample(field,xx,yy))
            near=cv2.distanceTransform((activity<.002).astype('u1'),cv2.DIST_L2,3)*step
            spacing=np.maximum(spacing,pitch+.13*near)
        limit[:,cols]=np.minimum(limit[:,cols],spacing)
    if not subset.any():return a,f
    which=subset[f].any(1);ff=f[which]
    indices,inv=np.unique(ff,return_inverse=True)
    patch=a[indices].copy()
    localfaces=inv.reshape(-1,3).astype('i')
    # Refine in plan coordinates. Include height as a scalar so a steep face
    # cannot explode the triangle count or generate cracks between UV seams.
    patch=np.column_stack((patch,patch[:,1]));patch[:,1]=0.
    patch,localfaces=refine(patch,localfaces,limit,6200000)
    patch[:,1]=patch[:,-1];patch=patch[:,:-1].copy()
    s,d=coords(patch[:,:3]);diff=np.zeros(len(patch),'f')
    for (x,y,r,t,pitch),field,k in field_list:
        if k!=j:continue
        ii=np.flatnonzero((abs(s-x)<r)&(abs(d-y)<t))
        diff[ii]+=sample(field,s[ii],d[ii])
    patch[:,1]+=diff
    # Weld normal estimation across existing UV charts. Keep separate chart
    # attributes. Per-corner interpolation remains continuous on intact tops.
    _,orig,weld=np.unique(patch[:,:3],axis=0,return_index=True,return_inverse=True)
    nn=normal(patch[orig,:3],weld[localfaces])
    active=np.zeros(len(patch),bool)
    for chunk in np.array_split(localfaces,24):
        active[chunk[np.any(diff[chunk]!=0,axis=1)]]=True
    patch[active,3:6]=nn[weld[active]]
    patch[:,8:11]*=np.clip(1+diff[:,None]*3,.76,1.09)
    # Use measured world phase at new chart boundaries.
    patch,localfaces,_=strata.rechart(patch,localfaces,j,dst)
    rest=f[~which]
    count=0
    for part in np.array_split(localfaces,24):
        q=patch[part,:3].astype(float)
        count+=int((np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])[:,1]<-1e-10).sum())
    assert count==0 and np.isfinite(patch).all()
    print('rebuilt',j,len(ff),len(localfaces),'shift mm',float(abs(diff).max()*1000),'inverted',count,flush=True)
    keep=np.unique(rest)
    lookup=np.zeros(len(a),'I');lookup[keep]=np.arange(len(keep))
    return np.vstack((a[keep],patch)),np.vstack((lookup[rest],localfaces+len(keep)))
def move_grains(a,j,fields):
    # Face records of each grain are contiguous. Connectivity on equal
    # positions recovers a stable ID so the entire particle moves together.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    s,d=coords(a[:,:3]);near=np.zeros(len(s),bool)
    for (x,y,r,t,_),field,k in fields:
        if k==j:near|=(abs(s-x)<r+.1)&(abs(d-y)<t+.1)
    ix=np.flatnonzero(np.repeat(near.reshape(-1,3).any(1),3))
    if not len(ix):return
    points,inv=np.unique(a[ix,:3],axis=0,return_inverse=True)
    v=np.roll(inv.reshape(-1,3),1,axis=1).ravel()
    n,label=connected_components(coo_matrix((np.ones(len(inv),'u1'),(inv,v)),shape=(len(points),)*2),directed=False)
    S,D=coords(points);count=np.bincount(label)
    sx=np.bincount(label,weights=S)/count;dy=np.bincount(label,weights=D)/count
    delta=np.zeros(n)
    for spec,field,k in fields:
        if k==j:delta+=sample(field,sx,dy)
    a[ix,1]+=delta[label[inv]]
    print('reseated',j,int(np.count_nonzero(delta)),flush=True)
def build():
    m=json.loads((source/'block.gltf').read_text())
    buf=np.memmap(source/'block.bin',mode='r',dtype='u1')
    parts=m['meshes'][m['nodes'][2973]['mesh']]['primitives']
    fields=[]
    def fetch(k):
        acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
        return np.frombuffer(buf,'I' if acc['type']=='SCALAR' else 'f',count=v['byteLength']//4,offset=v['byteOffset']).reshape(acc['count'],-1)
    used=sorted(set(i for mesh in m['meshes'] for pr in mesh['primitives'] for i in [pr['indices'],*pr['attributes'].values()]))
    lookup={x:i for i,x in enumerate(used)}
    keys=['POSITION','NORMAL','TEXCOORD_0','COLOR_0']
    roads=set(i for pr in parts for i in [pr['indices'],*pr['attributes'].values()])
    views=[];accessors=[copy.deepcopy(m['accessors'][k]) for k in used]
    with (disk/'block.bin').open('wb') as stream:
        def save(i,a):
            acc=accessors[lookup[i]]
            view=copy.copy(m['bufferViews'][m['accessors'][i]['bufferView']])
            view.update(byteOffset=stream.tell(),byteLength=a.nbytes)
            acc['bufferView']=len(views);views.append(view)
            if i in roads:
                acc['count']=len(a)
                if a.ndim==2:acc.update(min=a.min(0).tolist(),max=a.max(0).tolist())
            a.tofile(stream)
        for i in used:
            if i not in roads:save(i,fetch(i))
        for j,pr in enumerate(parts):
            ids=[pr['attributes'][k] for k in keys]
            a=np.column_stack([fetch(i) for i in ids])
            f=fetch(pr['indices']).reshape(-1,3).astype('i')
            if j<2:a,f=selected(a,f,j,fields)
            if j>=3:move_grains(a,j-3,fields)
            for i,data in zip(ids,np.split(a,[3,6,8],axis=1)):save(i,np.ascontiguousarray(data,'f'))
            save(pr['indices'],np.ascontiguousarray(f.ravel(),'I'))
            del a,f
        m['buffers'][0]['byteLength']=stream.tell()
    for mesh in m['meshes']:
        for pr in mesh['primitives']:
            pr['indices']=lookup[pr['indices']]
            pr['attributes']={key:lookup[i] for key,i in pr['attributes'].items()}
    m.update(accessors=accessors,bufferViews=views)
    (disk/'block.gltf').write_text(json.dumps(m,separators=(',',':')))
    print('prepared',m['buffers'][0]['byteLength'],flush=True)
def shoot():
    exe=dst/'host/cybrvybe_studio.exe'
    with (dst/'cook.log').open('w') as log:subprocess.run([exe,'--isla-cook'],cwd=dst/'district',stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1200)
    assert str(disk) in (dst/'cook.log').read_text()
    shots.work=dst
    shots.views.update(json.loads((base/'severe/receipt.json').read_text())['views'])
    shots.capture('severe',['Lip','Outer','Base','Band']+[k for k in views if k not in ('Lip','Outer','Base','Band')])
if __name__=='__main__':
    import sys
    if 'render' not in sys.argv:build()
    shoot()
