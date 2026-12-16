"""A single physical surface for all of Del Playa. Only writes a private glTF."""
from avenue_fields import *
from district_wear import value
from frontage import normal
import copy,gc
from scipy.ndimage import distance_transform_edt
from front_install import stage,digest
dist=work/'district/assets/isla_vista'
L=-153.
step=.02
H=384;W=17551
def interp(a,s,d):
    return map_coordinates(a,[d/step,(s-L)/step],order=1,mode='constant')
def readfield(i):
    b=np.load(field_file(i))
    return (b['height'],b['shade'])
def global_fields():
    rng=np.random.default_rng(731592)
    # Protect the independent patch courses and gutter paint, including
    # a narrow transition on the asphalt side. The integral 6570 repair
    # shares the new height field instead.
    protect=np.zeros((H,W),'u1')
    for i,j in [(2979,0),(2979,1),(2979,2),(278,4),(278,5),(276,0)]:
        _,p,f=read(i,j);p[:,1]-=cross(p[:,0])
        draw(protect,p,f,L,0.,1/step,1)
    protect=ramp((cv2.distanceTransform(1-protect,cv2.DIST_L2,5)-1.6)/4)
    # Gutter and asphalt part company at the two side streets.
    s=(L+np.arange(W)*step).astype('f')
    d=(np.arange(H)*step).astype('f')[:,None]
    b=np.minimum(d,width-d)
    def drift(size,across):
        return cv2.resize(rng.normal(size=(max(2,round(H*step/across)),max(3,round(W*step/size)))).astype('f'),(W,H),interpolation=cv2.INTER_CUBIC)
    geology=drift(6.7,2.5);wet=drift(1.15,.33);chip=drift(.081,.063)
    score=sat(.42+.22*geology+.15*wet)
    apron=ramp((abs(s+90)-5)/5)*ramp((abs(s-143)-5)/5)
    inner=np.where(d<3.8,apron,1.).astype('f')
    # Paired loads follow the actual varying wheel history in surveyed coordinates.
    load=np.empty((H,W),'f')
    for j in range(0,W,450):
        t=s[j:j+450];load[:,j:j+len(t)]=wheel(*np.broadcast_arrays(t,d))
    track=blur(load,2.4)*(score*.85+.15)
    settle=ramp((.81-b)/.62)*ramp(b/.14)*inner*sat(score*.83+.18*wet)
    groove=ramp((.135-b)/.11)*inner*sat(.56+.27*wet+.23*chip)
    ravel=sat(.39*chip+.21*wet+.48*score-.23)*(.27+.44*load+.43*settle)
    h=-.0075*track-.012*settle-.007*groove-.0038*ravel
    shade=.068*track+.13*settle+.34*groove+.19*ravel
    # Additional fractures across the corridor. Resistance varies
    # continuously with subgrade, wear and the original local mineral field.
    cuts=np.zeros_like(load)
    energy=np.clip(1.05-.35*geology-.37*wet-.32*chip-.22*load+.36*drift(.029,.035),.16,2.4)
    def trace(a,b,force):
        x,y=a;u,v=b
        left=max(0,min(x,u)-10);right=min(W,max(x,u)+11)
        top=max(0,min(y,v)-10);bottom=min(H,max(y,v)+11)
        rows,cols=np.ogrid[top:bottom,left:right]
        off=((rows-y)*(u-x)-(cols-x)*(v-y))/max(1,np.hypot(u-x,v-y))
        pts,_=route_through_array(energy[top:bottom,left:right]+(off/4.4)**2,(y-top,x-left),(v-top,u-left))
        yy,xx=np.asarray(pts).T
        np.maximum.at(cuts,(yy+top,xx+left),force)
    def fracture(s0,d0,theta,length,force):
        a=np.rint([(s0-L)/step,d0/step]).astype(int)
        count=max(2,round(length/.29))
        for k in range(count):
            heading=theta+rng.normal(0,.32)
            b=a+np.rint(length/count/step*np.array([np.cos(heading),np.sin(heading)])).astype(int)
            if min(*a,*b)<1 or max(a[0],b[0])>=W-1 or max(a[1],b[1])>=H-1:break
            trace(a,b,force*min(1.,(count-k)*.48))
            if length>1.34 and rng.random()<.16:
                fracture(a[0]*step+L,a[1]*step,theta+rng.choice([-1,1])*.92,rng.uniform(.16,.71),.49*force)
            a=b
    for s0 in [*rng.uniform(-147,192,69),109.]:
        i=int((s0-L)/step)
        if s0==109:fracture(s0-.17,.061,1.49,7.15,.99)
        elif rng.random()<.31:fracture(s0,rng.uniform(.03,2.85),rng.uniform(1.18,1.88),rng.uniform(1.,6.3),rng.uniform(.44,.94))
        else:
            y=np.argmax(load[:,i]+.27*score[:,i]+rng.uniform(0,.2,H))
            fracture(s0,y*step,rng.uniform(-.42,.42),rng.uniform(.52,3.34),rng.uniform(.48,.96))
    line=blur(cuts,.48)*sat(.79+.16*chip+.13*wet)
    h-=line*.011;shade+=line*.80
    # Preserve the old contact strip, fire lanes and end caps. A gradual
    # fade also keeps the junctions clear of invented curb parallel lines.
    fade=ramp((s+151.1)/4.05)*ramp((196.1-s)/4.45)*ramp(b/.065)
    protect*=fade
    # A coarser field carries the long road wear. Refinement follows
    # fracture locations and their gradients, independently of the views.
    focus=np.zeros_like(cuts)
    for i,(station,other,vec) in enumerate(targets):
        u=np.where(np.abs(s-station)<1.91)[0];sl=slice(u[0],u[-1]+1)
        xx,dd=np.broadcast_arrays((s[sl]-station+1.9)/.005,(width-d if other else d)/.005)
        z,dark=readfield(i)
        a=map_coordinates(z,[dd,xx],order=1)
        c=map_coordinates(dark,[dd,xx],order=1)
        grad=np.hypot(*np.gradient(a))
        focus[:,sl]=np.maximum(focus[:,sl],((grad>.0018)|(c>.113)|(a<-.018)).astype('f'))
    gap=cv2.distanceTransform((focus==0).astype('u1'),cv2.DIST_L2,5)*step
    gap2=cv2.distanceTransform((cuts==0).astype('u1'),cv2.DIST_L2,5)*step
    limit=np.minimum(.151,np.minimum(.022+.22*gap2,.012+.215*gap))
    limit=np.minimum(limit,.047+.184*b)
    for center in (-32.,-60.,-13.,42.,64.,82.,109.,9.9):
        sel=abs(s-center)<2.4
        limit[:,sel]=np.minimum(limit[:,sel],.0068+.145*gap[:,sel])
    np.savez(work/'lane.npz',height=h.astype('f'),shade=shade.astype('f'),limit=limit.astype('f'),protect=protect)
    print('field',float((limit<.02).mean()),'detailed',flush=True)
def coords(p):
    x=p[...,0]-origin[0];z=-p[...,2]-origin[1]
    a=x*XH[0]+z*XH[1];b=x*YH[0]+z*YH[1]
    s=(a-.17665*b)/1.01549;d=(-b-.17665*a-9.163)/1.01549
    return s,d-cross(s)
def refine(a,f,limit,budget=5500000):
    # A split is decided by the same metric at the same midpoint on both sides.
    # Iterate longest edges first, retaining each original UV chart.
    completed=[]
    for iteration in range(32):
        chunks=[]
        for start in range(0,len(f),140000):
            q=a[f[start:start+140000],:3]
            v=np.roll(q,-1,axis=1);mid=(q+v)*.5
            s,d=coords(mid)
            eligible=(s>-151.07)&(s<196.04)&(d>0)&(d<width)
            if not eligible.any():continue
            bound=np.full_like(s,1.)
            bound[eligible]=interp(limit,s[eligible],d[eligible])
            length=np.sum((q-v)**2,axis=2)
            score=np.where(eligible&(length>bound*bound),length,0)
            k=score.argmax(1);good=score.max(1)>0
            if np.any(good):chunks.append(np.stack((np.flatnonzero(good)+start,k[good]),1))
        if not chunks:completed.append(f);break
        ii,k=np.vstack(chunks).T
        keep=np.ones(len(f),bool);keep[ii]=False
        completed.append(f[keep])
        u=f[ii,k].astype('i8');v=f[ii,(k+1)%3].astype('i8');w=f[ii,(k+2)%3]
        pair,inv=np.unique(np.minimum(u,v)*len(a)+np.maximum(u,v),return_inverse=True)
        new=(a[pair//len(a)]+a[pair%len(a)])*.5
        ix=len(a)+inv
        a=np.vstack((a,new))
        f=np.vstack((np.c_[u,ix,w],np.c_[ix,v,w])).astype('i')
        if iteration%4==0:print('refine',iteration,len(a),len(f),flush=True)
        assert len(a)<budget
    else:raise ValueError('unresolved mesh')
    return a,np.vstack(completed)
def apply(a,f,j,maps):
    s,d=coords(a[:,:3])
    shade=np.zeros(len(a),'f');dz=np.zeros(len(a),'f')
    eligible=(s>L)&(s<197)&(d>0)&(d<width)
    i=np.where(eligible)[0]
    dz[i]=interp(maps['height'],s[i],d[i])
    shade[i]=interp(maps['shade'],s[i],d[i])
    for ix,(station,other,vec) in enumerate(targets):
        v=width-d if other else d
        group=np.flatnonzero(eligible&(v<2.78)&(abs(s-station)<1.9))
        if not len(group):continue
        z,dark=readfield(ix)
        points=[v[group]/.005,(s[group]-station+1.9)/.005]
        extra=map_coordinates(z,points,order=1)
        color=map_coordinates(dark,points,order=1)
        dz[group]+=extra
        shade[group]+=color
    # Existing repair material resists surface loss and original exposed
    # bed is not a second sacrificial layer. Same function on welded vertices.
    gate=interp(maps['protect'],s[i],d[i])*ramp((a[i,1]+.514)/.012)
    dz[i]=np.clip(dz[i],-.047,.045)*gate
    shade[i]=np.clip(shade[i],-.16,.72)*gate
    assert np.isfinite(dz).all() and not dz[~eligible].any()
    a[:,1]+=dz
    a[:,8:11]*=1-shade[:,None]
    old=a[:,3:6].copy()
    # Evaluate new area-weighted normals, including matching positions
    # split at UV seams within a material.
    n=normal(a[:,:3].astype('f'),f)
    changed=np.zeros(len(a),bool)
    for start in range(0,len(f),200000):
        inds=f[start:start+200000]
        changed[inds[np.any(dz[inds]!=0,axis=1)]]=True
    ok=changed&(np.linalg.norm(n,axis=1)>.7)
    a[ok,3:6]=n[ok]
    assert np.isfinite(a).all()
    np.savez(work/f'position{j}.npz',s=s.astype('f'),d=d.astype('f'),delta=dz)
    return dict(moved=int((abs(dz)>.0001).sum()),min_mm=float(dz.min()*1000),max_mm=float(dz.max()*1000))
def area(p,f):
    total=0
    for h in np.array_split(f,34):
        a,b,c=p[h][:,:,[0,2]].astype(float).transpose(1,0,2)
        total+=np.sum(abs((b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])))*.5
    return float(total)
def build():
    start=time.perf_counter()
    if not (work/'lane.npz').exists():global_fields()
    maps=dict(np.load(work/'lane.npz'))
    dst=copy.deepcopy(g);report=[]
    assert g['nodes'][2973]['name']=='G | Running surface'
    assert (dist/'block.bin').stat().st_size>=g['buffers'][0]['byteLength']
    with (dist/'block.bin').open('r+b') as stream:
        stream.seek(g['buffers'][0]['byteLength'])
        def write(data):
            data=np.ascontiguousarray(data,'<u4' if data.ndim==1 else '<f4')
            view=len(dst['bufferViews'])
            dst['bufferViews'].append(dict(buffer=0,byteOffset=stream.tell(),byteLength=data.nbytes,target=34963 if data.ndim==1 else 34962))
            data.tofile(stream)
            m=dict(bufferView=view,count=len(data),componentType=5125 if data.ndim==1 else 5126,type='SCALAR' if data.ndim==1 else 'VEC'+str(data.shape[1]))
            if data.ndim==2:m.update(min=data.min(0).tolist(),max=data.max(0).tolist())
            dst['accessors'].append(m);return len(dst['accessors'])-1
        for j in range(3):
            pr=dst['meshes'][g['nodes'][2973]['mesh']]['primitives'][j]
            attrs=pr['attributes']
            keys=['POSITION','NORMAL','TEXCOORD_0','COLOR_0']
            assert set(keys)==set(attrs)
            a=np.column_stack([r(attrs[k]).reshape(-1,c) for k,c in zip(keys,[3,3,2,3])])
            f=r(pr['indices']).reshape(-1,3).astype('i')
            orig=area(a,f);before=len(f)
            if j==0:a,f=refine(a,f,maps['limit'])
            change=apply(a,f,j,maps)
            after=area(a,f)
            print(j,before,len(f),orig,after,change,flush=True)
            assert abs(orig-after)<.001*orig and f.max()<len(a)
            for k,v in zip(keys,np.split(a,[3,6,8],axis=1)):attrs[k]=write(v)
            pr['indices']=write(f.ravel())
            report.append(dict(primitive=j,old=before,new=len(f),area=orig,final=after,**change))
            del a,f;gc.collect()
        dst['buffers'][0]['byteLength']=stream.tell()
        stream.truncate()
    (dist/'block.gltf').write_text(json.dumps(dst,separators=(',',':')))
    info=dict(old=digest(stage/'block.gltf'),new=digest(dist/'block.gltf'),report=report,seconds=time.perf_counter()-start)
    (work/'mesh.json').write_text(json.dumps(info,indent=2))
    print('Built',info['new'][:16],round(info['seconds'],2),'s',flush=True)
if __name__=='__main__':build()

