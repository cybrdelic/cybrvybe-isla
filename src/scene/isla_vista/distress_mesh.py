"""Single conforming road skin. Repartition repaired and weathered triangles."""
from fracture_course import work,np,json,cv2,sample,pitch,basepath
from road_survey import stage,local,get,axes
from frontage import normal
from district_wear import value
from wheel_paths import smooth,pressure
from numba import njit
def data(k):return np.load(work/(k+'.npy'),mmap_mode='r')
def unpack(pr,r):
    a=pr['attributes']
    p=np.column_stack([r(a[k]).reshape(-1,n) for k,n in [('POSITION',3),('NORMAL',3),('TEXCOORD_0',2)]])
    col=r(a['COLOR_0']).reshape(-1,3) if 'COLOR_0' in a else np.ones((len(p),3),'f')
    return np.c_[p,col],r(pr['indices']).reshape(-1,3)
def save(i,j,a,f,kind=''):
    assert np.isfinite(a).all() and len(f) and f.min()>=0 and f.max()<len(a)
    np.savez(work/f'part_{i}_{j}.npz',a=a.astype('f'),f=f.astype('I'),kind=kind)
    print(i,j,len(a),len(f),kind,flush=True)
@njit
def choose(p,f,r):
    code=np.full(len(f),-1,np.int8)
    for j in range(len(f)):
        longest=0.
        for k in range(3):
            i=f[j,k];q=f[j,(k+1)%3]
            x=(p[i,0]+p[q,0])*.5;y=(p[i,1]+p[q,1])*.5
            if x<.22 or y<.096 or x>23.81 or y>7.55:continue
            a=round(y/.004);b=round(x/.004)
            dx=p[i,0]-p[q,0];dy=p[i,1]-p[q,1]
            length=dx*dx+dy*dy
            # Narrow cracks and broken repair lips receive additional samples.
            target=min(.051,.0089+.62*r[a,b])
            if length>target*target and length>longest:
                longest=length;code[j]=k
    return code
def refine(p,f):
    p=p.astype('f')
    parts=[]
    # Synchronous bisection of shared edges. Merge coincident midpoints even
    # on triangles which reach their common edge in different iterations.
    mapping=np.arange(len(p),dtype='I')
    tails=[]
    for k in range(32):
        code=choose(p,f,data('refine'))
        parts.append(f[code<0]);use=code>=0
        if not use.any():break
        tri=f[use];ii=np.arange(len(tri));kk=code[use]
        a=tri[ii,kk];b=tri[ii,(kk+1)%3];c=tri[ii,(kk+2)%3]
        key=np.minimum(a,b).astype('int64')*len(p)+np.maximum(a,b)
        pair,inv=np.unique(key,return_inverse=True)
        l=pair//len(p);r=pair%len(p)
        mid=(p[l]+p[r])*.5
        tails.append((l,r))
        ix=(len(p)+inv).astype('I')
        f=np.vstack((np.column_stack((a,ix,c)),np.column_stack((ix,b,c))))
        p=np.vstack((p,mid))
        assert len(p)<4800000
    else:raise ValueError('nonconvergent refinement')
    return p,tails,np.vstack(parts)
def bake():
    g,r=get(stage)
    node=g['nodes'][2973]
    pr=g['meshes'][node['mesh']]['primitives']
    assert g['materials'][pr[1]['material']]['name']=='6570 asphalt'
    a,f=unpack(pr[1],r)
    full=np.load(basepath/'surface.npz')['faces'].astype('I')
    assert np.array_equal(full[~np.load(basepath/'repairs.npy')],f)
    s,d,h=axes(local(node,a[:,:3]))
    p,tails,faces=refine(np.c_[s,d],full)
    print('refined',len(p),len(faces),flush=True)
    raw=np.empty((len(p),11),'f');raw[:len(a)]=a;offset=len(a)
    for i,j in tails:
        raw[offset:offset+len(i)]=(raw[i]+raw[j])*.5;offset+=len(i)
    # Trim duplicate records at identical new edge midpoints. Preserve the
    # legacy edge ordering and the full projected area of the original mesh.
    codes=np.ascontiguousarray(raw[len(a):,[0,2]]).view('uint64').ravel()
    _,first,inv=np.unique(codes,return_index=True,return_inverse=True)
    keep=np.r_[np.arange(len(a)),len(a)+first]
    index=np.r_[np.arange(len(a),dtype='I'),(inv+len(a)).astype('I')]
    faces=index[faces];raw=raw[keep];p=p[keep]
    del tails,inv,index,keep
    masks=np.zeros(len(faces),'uint8')
    for lo in range(0,len(faces),160000):
        sl=slice(lo,lo+160000)
        x,z=p[faces[sl]].mean(1).T
        masks[sl]=sample(data('repair'),x,z)
    for lo in range(0,len(raw),130000):
        sl=slice(lo,lo+130000)
        v=raw[sl];s,d=p[sl].T
        h=v[:,1];color=v[:,8:11]
        # Do not move the outer stitching ring or the utility cover.
        fade=smooth(np.minimum.reduce([s-.32,23.78-s,d*3,(7.63-d)*3])/.36)
        fade*=smooth((np.hypot(s-14.61,d-1.22)-.408)/.092)
        depth=sample(data('depth'),s,d)*fade
        shade=sample(data('shade'),s,d)*fade
        seam=sample(data('seam'),s,d)
        prev=sample(data('prior'),s,d)
        k=sample(data('repair'),s,d).round().astype(int)
        bed=value(s,d,.121,623);chips=value(s,d,.027,402);grain=value(s,d,.008,721)
        # Recover coarse stone response along retired, now exposed seams.
        prior=smooth((.055-prev)/.024)*fade
        base=.81+.071*bed+.067*chips+.048*grain-.065*pressure(s,d)
        color+=prior[:,None]*(base[:,None]-color)
        mat=np.load(basepath/'mm.npy',mmap_mode='r')
        from scipy.ndimage import map_coordinates
        height=map_coordinates(mat,[v[:,7]*2048-.5,v[:,6]*2048-.5],order=1,mode='grid-wrap')
        h+=prior*(-.482+.001*(1.28*bed+.94*chips+.83*height)-h)
        inside=smooth((seam+.008)/.017)*fade
        # Age controls differential settlement, exposure and rim breakup.
        age=np.array([0,.81,.13,.62,.38],'f')[k]
        edge=np.exp(-(seam/(.017+.007*chips))**2)*fade
        rag=np.clip(.35+.58*chips-.27*grain+.29*bed,0,1)
        lift=np.array([0,-3.9,1.6,-1.7,-.3],'f')[k]
        h+=inside*(-.482+.001*(lift+1.1*bed+(.42+age)*height+.71*chips)-h)
        h-=.001*edge*(2.4+rag*4.2)
        h-=np.minimum(depth,.037)*np.clip((h+.527)/.024,0,1)
        # Aged repairs retain less of the dark emulsion. Use the original
        # stone material for stripped surfaces, fresh binder for the two newer.
        tone=np.array([.81,.644,.82,.49,.971],'f')[k]
        tint=tone+.088*bed+.067*chips+.044*grain+age*.046*height
        color+=inside[:,None]*(tint[:,None]*[1.,.992,.97]-color)
        color*=np.clip((1-.38*edge*(.49+rag))*(1-shade),.12,1)[:,None]
        np.clip(color,.017,1,out=color)
    raw[:,3:6]=normal(raw[:,:3].astype(float),faces)
    source=0.;area=0.;flips=0
    for pts,fs,t in [(a,full,0),(raw,faces,1)]:
        for lo in range(0,len(fs),90000):
            u,v,w=pts[fs[lo:lo+90000],:3].astype(float).transpose(1,0,2)
            up=np.cross(v-u,w-u)[:,1]
            if t:area+=up.sum()*.5;flips+=int(np.sum(up<=0))
            else:source+=up.sum()*.5
    result=dict(originalArea=source,area=area,flips=flips,faces=len(faces),old=len(full),lowest=float(raw[:,1].min()))
    print(result,flush=True)
    assert flips==0 and abs(source-area)<.0004
    fresh=(masks==2)|(masks==4)
    for j,which in [(1,~fresh),(2,fresh)]:
        select=faces[which];ids=np.unique(select)
        remap=np.empty(len(raw),'I');remap[ids]=np.arange(len(ids))
        save(2973,j,raw[ids],remap[select])
    (work/'mesh.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':bake()
