"""Profile lofts and surface finishes, in metres. All sections wind CCW about travel."""
from microcraft import (Model, unit, V, X,Y,Z, rgb, radial, ROOT, add, view, save,
                        Image, np, gaussian_filter, io, lru_cache)
from math import sin, cos, pi, tau, sqrt
import random

DEST=ROOT/'assets/isla_props/micro_craft_v2'
QA=ROOT/'out/microcraft_v2_qa'
G,I,B,S,A,K='GalvSteel CastIron Brass Stainless Aluminum BlackIron'.split()
C,T,W,R,F,P,U,M,H='Concrete Terracotta WoodWeathered WoodRedwood Canvas SolarGlass Rubber PaintedMetal KelpWet'.split()
colors={G:'b7b6af',I:'514e49',B:'d59642',S:'e9e8df',A:'cdced0',K:'373536',C:'c7bba7',
 T:'d37b50',W:'ad9280',R:'b3714c',F:'faf2d9',P:'ffffff',U:'272627',M:'ece5d6',H:'927025'}
metals={G:(.84,.49),I:(.8,.56),B:(.88,.41),S:(.92,.36),A:(.85,.42),K:(.79,.56)}
leaf='Flora_Leaf_'
stem='Flora_Stem_'
petal='Flora_Petal_'
grass='Flora_Grass_'
bloom='Flora_Bloom_'
def finish(m):
    return 'vein' if m.startswith((leaf,grass)) else 'silk' if m.startswith(('Flora_',)) else 'timber' if m in (W,R) else m

@lru_cache(None)
def maps(kind):
    y,x=np.mgrid[:512,:512]/512
    gen=np.random.default_rng(6303)
    def field(s):
        a=gaussian_filter(gen.standard_normal(x.shape),s,mode='wrap')
        return a/a.std()
    def band(d,w):
        return np.exp(-(d/w)**2)
    grit,fog,scale=field(.55),field(20),field(3)
    h=.15*grit+.19*scale+.25*fog
    shade=234+24*h
    rust=np.zeros_like(x)
    rough=236-13*h
    if kind=='timber':
        knot=band(y-.43,.09)*band(x-.29,.13)
        r=x+.013*fog+.16*knot*(x-.28)*4+.012*np.sin(tau*y)
        rings=np.maximum(0,np.sin(118*r+5*np.sin(19*r)))**4
        split=np.maximum(0,-field((39,.56))-1.55)
        h+=.44*field((17,.65))-rings*.64-1.9*split
        shade=212+43*h+11*field((85,6))-50*knot
        rust=.3*rings
    elif kind in ('vein','silk',H):
        radius=abs(x-.5)
        ribs=band(np.sin(pi*(y*24-6*radius+.16*fog)),.24)
        h+=.2*field((21,.55))+.37*ribs+1.9*band(radius,.012)
        shade=213+24*h+18*y+20*radius
        rough-=18*band(radius,.1)
    elif kind==T:
        salt=np.clip(1.2*band(y-.8+.017*scale,.063)+.31*fog+.24*grit-.19,0,1)
        h+=.29*field((.7,25))+.56*salt
        shade=207+27*h+44*salt
        rust=.35*(1-salt)
    elif kind in (C,I,U):
        h+=.54*grit-1.4*np.maximum(-field(1.2)-1.33,0)
        shade=222+27*h
    elif kind=='fiberglass':
        wax=field(8)+.36*field(2)
        h=.065*grit+.084*wax
        rough=142+53*np.clip(wax+.3,0,1)+13*grit
        shade=244+7*wax+4*grit
    elif kind==F:
        h+=.38*np.cos(x*tau*109)*np.cos(y*tau*117)
        shade=236+27*h
    elif kind==P:
        a,b=abs(x*10%1-.5),abs(y*10%1-.5)
        gap=(np.maximum(a,b)>.479)|(a+b>.88)
        bus=(abs(a*3%1-.5)<.025)
        shade=np.where(gap,192,np.where(bus,165,30+6*fog+13*np.sin(2*pi*y*118)))
        rough=np.where(gap,241,184+8*fog)
        h*=.07
    else:
        rust=np.clip(field((29,1.8))*.44-.64+.2*scale+.21*fog,0,1)
        if kind in (S,A,B,M): rust*=.17
        h+=.22*field((.54,14)) if kind in (S,A) else .22*grit
        shade=235+19*h-18*rust
        rough+=rust*36
    c=shade[:,:,None]-rust[:,:,None]*V([8,68,103])
    if kind==P: c=np.where((shade<120)[:,:,None],c*V([.69,1.16,1.96]),c)
    dy,dx=np.gradient(gaussian_filter(h,.59))
    normal=unit(np.stack([-.37*dx,-.37*dy,x*0+1],2))
    result=[]
    for a in (c,127.5*(1+normal),np.stack([x*0+255,rough,255-13*rust],2)):
        f=io.BytesIO()
        Image.fromarray(np.clip(a,0,255).astype('u1')).save(f,'JPEG',quality=93,subsampling=0)
        result.append(f.getvalue())
    return result

def tint(m,c):
    if c is None:c=colors.get(m,'ffffff')
    return rgb(c) if isinstance(c,str) else c

model=Model()
ran=random.uniform
def begin(seed):
    random.seed(seed)
    model.parts.clear()

def export(name,wall=False):
    d=dict(asset=dict(version='2.0',generator='Isla / Pacific workshop'),scenes=[dict(nodes=[0])],scene=0,
        nodes=[dict(name=name,mesh=0)],meshes=[dict(name=name,primitives=[])],accessors=[],bufferViews=[],materials=[],images=[],textures=[])
    b=bytearray(); cache={}; count=0
    pts=np.vstack([part[0] for parts in model.parts.values() for part in parts])
    base=(pts.min(0)+pts.max(0))/2
    base[1]=pts[:,1].min()
    if wall:base[2]=pts[:,2].min()
    for i,(m,parts) in enumerate(model.parts.items()):
        p,n,uv,c=[np.vstack(q) for q in list(zip(*parts))[:4]]
        p-=base
        f=np.vstack([a[4]+off for a,off in zip(parts,np.cumsum([0]+[len(a[0]) for a in parts]))])
        # Crease-split any corner whose averaged normal crosses its face horizon.
        a,e,g=p[f].transpose(1,0,2)
        face=unit(np.cross(e-a,g-a))
        j,k=np.where((n[f]*face[:,None]).sum(2)<.1)
        extra=f[j,k]
        p,uv,c=[np.concatenate([v,v[extra]]) for v in (p,uv,c)]
        f[j,k]=np.arange(len(j))+len(n)
        n=np.vstack([n,face[j]])
        count+=len(f)
        at={key:add(d,b,v) for key,v in zip(['POSITION','NORMAL','TEXCOORD_0','COLOR_0'],[p,n,uv,c.clip(0,1)])}
        d['meshes'][0]['primitives'].append(dict(attributes=at,indices=add(d,b,f,True),material=i))
        metal,rough=metals.get(m,(.04,{C:.89,W:.84,R:.78,F:.88,P:.28,T:.77,H:.28,M:.43,U:.76}.get(m,.55)))
        kind='fiberglass' if m==M and 'surfboard' in name else finish(m)
        if kind not in cache:
            cache[kind]=len(d['images'])
            for suffix,data in zip(['albedo','normal','mr'],maps(kind)):
                d['textures'].append(dict(source=len(d['images'])))
                d['images'].append(dict(bufferView=view(d,b,data),mimeType='image/jpeg',name=kind+'_'+suffix))
        q=cache[kind]
        pbr=dict(baseColorFactor=[1.,1.,1.,1.],metallicFactor=metal,roughnessFactor=rough,
            baseColorTexture=dict(index=q),metallicRoughnessTexture=dict(index=q+2))
        d['materials'].append(dict(name=m if m.startswith('Flora_') else 'HW_'+m,
            alphaMode='OPAQUE',doubleSided=True,pbrMetallicRoughness=pbr,normalTexture=dict(index=q+1)))
    save(DEST/(name+'.glb'),d,b)
    print(name,count,np.ptp(pts,axis=0).round(3),flush=True)

def grid(m,p,c=None,**kw):
    model.grid(m,p,tint(m,c),**kw)
    if m in (R,W):
        uv=model.parts[m][-1][2]
        shift=(abs(V(p)[0,0]@V([1.912,3.251,7.187])))%1
        uv[:,0]=uv[:,0]*.63+.37*shift

def loft(m,rings,c=None,flat=False,caps=True):
    p=np.asarray(rings)
    k=p.shape[1]
    grid(m,np.concatenate([p,p[:,:1]],1),c,wrap=True,flat=flat)
    if caps:
        for row,rev in [(p[0],True),(p[-1],False)]:
            face=[[k,i,(i+1)%k] for i in range(k)]
            uv=np.array([[cos(tau*i/k),sin(tau*i/k)] for i in range(k)]+[[0,0]])*.5+.5
            model.patch(m,np.vstack([row,row.mean(0)]),V(face)[:,::-1] if rev else face,uv,tint(m,c),flat=True)
        # Signed tetrahedral volume is independent of smoothing or duplicated seams.
        tris=np.concatenate([v[f] for v,_,_,_,f in model.parts[m][-3:]])
        if np.linalg.det(tris-tris.mean(axis=(0,1))).sum()<=0:
            raise ValueError('Inward or collapsed loft '+m)

def axes(a,side=None):
    a=unit(a)
    if side is None:side=X if abs(a[0])<.86 else Z
    v=unit(np.cross(a,side))
    return np.cross(v,a),v

def pipe(m,path,r,n=8,c=None,flat=False,caps=True,aspect=1,side=None):
    path=V(path)
    rings=[]
    for o,a,s in zip(path,np.gradient(path,axis=0),np.broadcast_to(r,len(path))):
        side,v=axes(a,side)
        rings.append([o+s*(side*cos(tau*j/n)+aspect*v*sin(tau*j/n)) for j in range(n)])
    loft(m,rings,c,flat,caps)

def turn(m,o,a,profile,n=12,c=None,flat=False,caps=True):
    u,v=axes(a)
    ring=V([u*cos(angle)+v*sin(angle) for angle in arc(n)])
    loft(m,[o+a*t+r*ring for t,r in profile],c,flat,caps)

def chamfer(w,d,b):
    x,y=w/2,d/2
    b=min(b,x*.88,y*.88)
    return V([(x-b,y),(-x+b,y),(-x,y-b),(-x,-y+b),(-x+b,-y),(x-b,-y),(x,-y+b),(x,y-b)])
def rail(m,a,b,w,d,c=None,bevel=.003,side=None,end=0):
    u,v=axes(b-a,side)
    section=chamfer(w,d,bevel)@V([u,v])
    h=unit(b-a)*end
    rows=[a+section,b+section] if not end else [a+section*.88,a+h+section,b-h+section,b+section*.88]
    loft(m,rows,c,True)

def bolt(o,a=Z,r=.011,m=G,stud=False):
    # Turned washer annulus, hexagonal head with bevel and optional protruding stud.
    turn(m,o,a,[(0,r*.67),(0,r*1.36),(.19*r,r*1.36),(.19*r,r*.67),(0,r*.67)],10,caps=False)
    turn(m,o,a,[(.13*r,r),(.78*r,r),(.92*r,.85*r)],6,flat=True)
    if stud:turn(m,o,a,[(.91*r,r*.54),(1.27*r,r*.54),(1.34*r,r*.45)],8)

def arc(n):return np.arange(n)*tau/n
def ts(n):return np.linspace(0.,1.,n+1)
def scatter(o,rad):
    return o+radial(ran(0,tau))*sqrt(ran(0,1))*rad




