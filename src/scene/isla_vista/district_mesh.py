"""Refit the district's existing surface charts without adding a second skin."""
from district_levels import folder,g,r,family,json,np
from district_scan import local,axes
from district_wear import surface,value,retone,coordinates
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates
from frontage import normal
from mortar import work
import cv2
overlap=json.loads((folder/'overlap.json').read_text())
def geometry(n,p):
    a=p['attributes']
    pts=r(a['POSITION']).reshape(-1,3)
    color=r(a['COLOR_0']).reshape(-1,3) if 'COLOR_0' in a else np.ones_like(pts)
    return np.c_[pts,r(a['NORMAL']).reshape(-1,3),r(a['TEXCOORD_0']).reshape(-1,2),color],r(p['indices']).reshape(-1,3)
def clip_walk(i,j,a,f):
    if i in [277,443]:return a,f
    keep=[];extra=[]
    for k,ids in enumerate(f):
        entry=overlap.get(f'{i}/{j}/{k}')
        if entry is None:keep.append(ids);continue
        v=a[ids]
        mat=np.c_[v[:,[0,2]],np.ones(3)]
        for tri in entry:
            xyz=np.c_[tri,np.ones(3)]@np.linalg.inv(mat)@v
            if np.linalg.det(np.c_[tri,np.ones(3)])*np.linalg.det(mat)<0:xyz=xyz[::-1]
            keep.append(np.arange(3)+len(a)+3*len(extra));extra.append(xyz)
    if extra:a=np.vstack([a,*extra]).astype('f')
    return a,np.asarray(keep)
def refine(a,f,spacing,mode=''):
    # Midpoint splits shared by both faces. Choose the longest eligible
    # edge, including where a break or joint changes spacing.
    f=f.astype('int64')
    done=[]
    for _ in range(42):
        verts=a[f,:3]
        q=np.roll(verts,-1,axis=1)
        length=((verts-q)**2).sum(2)
        if mode:
            mid=(verts+q)*.5
            limit=spacing(mid)
        else:limit=spacing
        score=np.where(length>limit*limit,1+length,0)
        active=score.max(1)>0
        done.append(f[~active])
        if not active.any():break
        k=score[active].argmax(1);f=f[active]
        ii=np.arange(len(k))
        u=f[ii,k];v=f[ii,(k+1)%3];w=f[ii,(k+2)%3]
        codes=np.minimum(u,v)*len(a)+np.maximum(u,v)
        pairs,rev=np.unique(codes,return_inverse=True)
        new=(a[pairs//len(a)]+a[pairs%len(a)])*.5
        idx=len(a)+rev
        a=np.vstack((a,new))
        f=np.vstack((np.c_[u,idx,w],np.c_[idx,v,w]))
    else:raise ValueError('Unresolved splits')
    return a,np.vstack(done)
def normals(p,f,prior):
    n=normal(p.astype(float),f);bad=np.linalg.norm(n,axis=1)<.7
    n[bad]=prior[bad]
    return n
def field3(p,span,seed):
    x,y,z=p.T
    return value(x+.573*y,z-.813*y,span,seed)
def concrete(i,j,key,a,f):
    a,f=clip_walk(i,j,a,f)
    walk=family(key)=='walk'
    # Refine every cast profile, including rear connections and drive aprons.
    # Keep separate normals at hard edges. Apply the same displacement to
    # coincident points on adjacent bays, including painted returns.
    limit=.47 if walk else .36
    if i in (276,277):limit=.226 if walk else .217
    a,f=refine(a,f,limit)
    p,n,uv,col=np.split(a,[3,6,8],axis=1)
    x,y,z=p.T
    s=(x+.17665*z)/1.01549;t=(z-.17665*x)/1.01549
    patch=field3(p,.31,511)
    grit=field3(p,.026,101)
    splash=field3(p,.075,212)
    bed=field3(p,1.39,459)
    top=np.clip((y+.47)/.135,0,1)
    if walk:
        drag=value(s+.022*patch,t*.13,.044,91)
        grain=.45*grit+.37*splash+.28*drag
        deep=np.maximum(0,-patch*.7-grit*.4-.58)
        y+=.00088*grain+.00063*bed-.0041*deep
        tone=.976+.049*patch+.026*drag+.036*grit+.031*bed-.21*deep
        if i==277:
            # Fractures are local depressions in the pour, not hovering ink.
            dist=crack_tree().query(p[:,[0,2]],distance_upper_bound=.12)[0]
            cut=np.exp(-(dist/.039)**2)*np.clip(.51+.48*patch,0,1)
            y-=.0038*cut;tone*=1-.31*cut
        uv=coordinates(p,uv*1.49/1.04,'walk',30)
    else:
        rim=np.exp(-((y+.335)/.035)**2)
        shear=np.clip(-patch*.71-.42*splash+.19*grit-.52,0,1)
        loss=(.013*shear+.002*abs(grit))*rim
        y+=.00081*grit+.00065*splash-loss
        tone=.994+.052*patch+.069*grit+.039*bed-.26*shear*rim-.112*(1-top)
        uv=coordinates(p,uv*1.49/.94,'edge',20)
    if key=='Fire lane':tone*=1.11
    col=np.clip(col*tone[:,None],.028,1)
    return p,normals(p,f,n),uv,col,f
def plaster(i,j,key,a,f):
    # Preserve joinery and apertures. Normal offsets vanish on open edges of
    # each finish chart rather than separating adjoining hard return faces.
    a,f=refine(a,f,.68 if key!='IV70 shell' else .385)
    p,n,uv,col=np.split(a,[3,6,8],axis=1)
    n=n/np.maximum(1e-9,np.linalg.norm(n,axis=1))[:,None]
    seed=i*37+j
    coords=coordinates(p,uv*1.74/.82,'render',seed%239)
    grain=field3(p,.064,seed);zone=field3(p,.44,seed+12)
    edges=np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]))
    code=np.minimum(*edges.T)*len(a)+np.maximum(*edges.T)
    codes,cnt=np.unique(code,return_counts=True)
    boundary=codes[cnt==1]
    weight=np.ones(len(a),'f')
    weight[boundary//len(a)]=0;weight[boundary%len(a)]=0
    mm=np.load(work/'ochre-mm.npy',mmap_mode='r')
    texture=map_coordinates(mm,[coords[:,1]*2048-.5,coords[:,0]*2048-.5],mode='grid-wrap',order=1)
    wet=np.exp(-np.maximum(0,p[:,1]+.28)/.33)*np.clip(.73+.42*zone+.19*grain,0,1)
    chip=np.clip((-.71*zone-.39*grain-.71)*2.1,0,1)
    trace=np.maximum(0,value(p[:,0]+.86*p[:,2],p[:,1]*.095,.135,seed+5)-.28)
    if key!='IV70 shell':
        p=p+n*((.0008*texture+.00056*zone+.00031*grain-.0014*chip)*weight)[:,None]
    tint=1.+.031*zone+.028*grain+.029*texture-.16*wet-.08*trace-.11*chip
    return p,n,coords,(col*tint[:,None]).clip(.02,1),f
def stamps(i,key):
    n=g['nodes'][i];pr=next(q for q in g['meshes'][n['mesh']]['primitives']if g['materials'][q['material']]['name']==key)
    a,f=geometry(n,pr);return a[f,:3]
from functools import lru_cache
@lru_cache(None)
def crack_tree():
    return cKDTree(stamps(277,'Fissure').reshape(-1,3)[:,[0,2]])
def road(i,key,a,f):
    if i==2973:
        clusters={}
        for name in ['Cold patch','Mastic','Fissure']:
            tris=stamps(2979,name)
            # Sample the existing outlines and retain the actual triangle
            # footprints for broad patches. No global tiling of distress.
            pts=np.concatenate([tris,tris.mean(1)[:,None,:],(tris+np.roll(tris,1,axis=1))*.5],axis=1).reshape(-1,3)
            clusters[name]=cKDTree(pts[:,[0,2]])
        allpts=cKDTree(np.vstack([tree.data for tree in clusters.values()]))
        def limit(mid):
            dist=allpts.query(mid[:,:,[0,2]],distance_upper_bound=.24)[0]
            return np.minimum(.252,.041+dist*.82)
        a,f=refine(a,f,limit,'street')
    else:a,f=refine(a,f,.51)
    p,n,uv,col=np.split(a,[3,6,8],axis=1)
    x,y,z=p.T
    s=(x+.17665*z-79.73)/1.01549;d=(z-.17665*x-9.77)/1.01549
    # World locations decorrelate stone placement between road, court and bay.
    coord=coordinates(p,np.c_[x,z],'road',9)
    tone=surface(x,z,s,d)
    patch=value(x,z,.28,52);grit=value(x,z,.037,169)
    h=.00125*patch+.00072*grit+.0013*value(x,z,.96,137)
    groups={}
    if i==2973:
        cut,seal,fix=[clusters[k].query(p[:,[0,2]],distance_upper_bound=.3)[0] for k in ['Fissure','Mastic','Cold patch']]
        crack=np.exp(-np.square(cut/.019))*np.clip(.78+.21*grit+.18*patch,.1,1.)
        tar=np.exp(-np.square(seal/.036))
        # A filled silhouette respects the old plan, including its interior.
        from shapely import polygons,STRtree,points
        patches=stamps(2979,'Cold patch')[:,:,[0,2]]
        near=STRtree(polygons(patches))
        def inside(pos):
            return near.query(points(pos[:,[0,2]]),predicate='intersects')[0]
        filled=np.zeros(len(p),'f');filled[inside(p)]=1
        tone*=1-.51*crack-.35*tar
        tone=tone*(1-filled)+filled*(.89+.055*grit+.04*patch)
        h=h*(1-.55*filled)-.0069*crack+.0012*tar+.0017*filled
        masks=np.zeros(len(f),'uint8')
        masks[crack[f].mean(1)>.27]=3
        masks[tar[f].mean(1)>.40]=2
        masks[inside(p[f].mean(1))]=1
        for j in [1,2,3]:
            if np.any(masks==j):groups[j]=f[masks==j]
        # Respect both edges of the hand-refined 6570 insertion.
        h*=np.clip(np.maximum(abs(s-12)-12.6,abs(d-3.8)-4.55)*2,0,1)
    else:
        tone*=.936
        h*=.7
    y+=h
    c=np.clip(tone[:,None]*np.array([[1.0,.992,.982]]),.016,1)
    newnorm=normals(p,f,n)
    return (p,newnorm,coord,c,f[masks==0] if groups else f),groups
