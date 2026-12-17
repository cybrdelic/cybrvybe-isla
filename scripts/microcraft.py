"""Small indexed glTF workshop. Metres, right handed Y up. All image work is CPU."""
import io,json,struct
from pathlib import Path
from math import sin,cos,pi,tau
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/isla_props/micro_craft'
QA=ROOT/'out/microcraft_qa'
QA.mkdir(exist_ok=True,parents=True)
V=np.array
X,Y,Z=np.eye(3)
def unit(x):
    return x/np.maximum(1e-20,np.linalg.norm(x,axis=-1,keepdims=True))
def radial(a):
    return X*cos(a)+Z*sin(a)
def rgb(h):
    return (np.array(list(bytes.fromhex(h)))/255.)**2.2
def read(path):
    if path.suffix=='.gltf':
        d=json.loads(path.read_bytes())
        return d,np.memmap(path.with_name(d['buffers'][0]['uri']),mode='r',dtype='u1')
    b=path.read_bytes()
    n=struct.unpack_from('<I',b,12)[0]
    return json.loads(b[20:20+n]),memoryview(b)[28+n:]
def arr(d,b,i):
    a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
    t=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
    k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.ndarray((a['count'],k),t,b,v.get('byteOffset',0)+a.get('byteOffset',0),(v.get('byteStride',k*t.itemsize),t.itemsize))
def view(d,b,data):
    b.extend(bytes(-len(b)%4))
    d['bufferViews'].append(dict(buffer=0,byteOffset=len(b),byteLength=len(data)))
    b.extend(data)
    return len(d['bufferViews'])-1
def add(d,b,a,index=False):
    a=np.asarray(a,('<u2' if np.max(a)<65536 else '<u4') if index else '<f4')
    a=a.reshape(-1,1) if index else a
    i=view(d,b,a.tobytes())
    d['accessors'].append(dict(bufferView=i,componentType={2:5123,4:5125}[a.itemsize] if index else 5126,
        count=len(a),type=['','SCALAR','VEC2','VEC3','VEC4'][a.shape[1]],min=a.min(0).tolist(),max=a.max(0).tolist()))
    return len(d['accessors'])-1
def save(path,d,b):
    b.extend(bytes(-len(b)%4));d['buffers']=[dict(byteLength=len(b))]
    j=json.dumps(d,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(j)+len(b)+28,len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b)
mats={
'GalvSteel':('bec3c4',.82,.38),'CastIron':('534b43',.75,.48),'Brass':('cb9849',.86,.34),
'Stainless':('d2d2cd',.90,.28),'Concrete':('bab2a2',0,.84),'Rubber':('292626',0,.76),
'Hose':('295541',0,.55),'GlassMeter':('d1f3f7',.04,.1),'Enamel':('aa3020',.45,.46),
'Dial':('ffffff',0,.46),'Well':('191717',0,.94)}
@lru_cache(None)
def maps(kind):
    rng=np.random.default_rng(6570)
    y,x=np.mgrid[:512,:512]
    def noise(s):
        a=gaussian_filter(rng.standard_normal(x.shape),s,mode='wrap')
        return a/a.std()
    dust=noise(.55);cloud=noise(18);wear=noise(3)
    h=.21*dust+.25*wear+.42*cloud
    stain=np.clip(-cloud-.45*wear-1,0,1)
    tint=[29,36,43]
    if kind=='GalvSteel':
        tree=cKDTree(rng.uniform(0,512,(2400,2)),boxsize=512)
        dist,j=tree.query(np.stack([x,y],2),k=2)
        h+=.68*rng.normal(size=2400)[j[:,:,0]]-.36*np.exp(-np.diff(dist,axis=2)[:,:,0])
    elif kind=='Stainless': h=.75*noise((.46,14))+.18*dust
    elif kind=='Brass': tint=[116,43,4];h+=.33*dust
    elif kind in ('Concrete','CastIron'):
        h+=.54*dust-2*np.maximum(0,-noise(1.3)-1.55)
        if kind=='CastIron': tint=[0,67,100]
    elif kind=='leaf':
        h=.24*wear+.27*cloud+.42*noise((15,.6))+.58*np.exp(-((x-256)/5.)**2)
        stain*=.18
    c=231+18*h[:,:,None]-stain[:,:,None]*V(tint)
    if kind=='Dial':
        im=Image.new('RGB',(512,512),'#e7e0cc');g=ImageDraw.Draw(im)
        for i in range(80):
            a=tau*i/80
            g.line([(256+r*cos(a),256+r*sin(a)) for r in (215 if i%5 else 199,228)],fill='#403c38',width=3)
        for i in range(5):
            u=108+74*i
            g.ellipse((u-34,165,u+34,233),outline='black',width=3)
            g.line((u,199,u+26*cos(i*1.7),199+26*sin(i*1.7)),fill='black',width=4)
        for v,s in [(115,'k W h'),(256,'0  6  5  7  0'),(343,'CL 200    240 V')]:
            g.text((256,v),s,anchor='mm',fill='black',font_size=27)
        g.rectangle((133,294,379,311),fill='#5a5449')
        c=np.asarray(im);h=h*0
    dy,dx=np.gradient(gaussian_filter(h,.68))
    n=unit(np.stack([-dx*.24,-dy*.24,np.ones_like(h)],2))
    out=[]
    for a in (c,127.5*(1+n),np.stack([x*0+255,231-14*h,251-stain*25],2)):
        f=io.BytesIO(); Image.fromarray(np.clip(a,0,255).astype('u1')).save(f,'JPEG',quality=87,subsampling=0)
        out.append(f.getvalue())
    return out

class Model:
    def __init__(self):
        self.parts=defaultdict(list)
    def patch(self,m,p,f,uv,c=None,seam=False,flat=False):
        p=V(p,float).reshape(-1,3);f=V(f,int).reshape(-1,3);uv=V(uv).reshape(-1,2)
        c=np.ones_like(p) if c is None else np.broadcast_to(V(c).reshape(-1,3),p.shape)
        a,b,d=p[f].transpose(1,0,2);w=np.cross(b-a,d-a)
        keep=np.linalg.norm(w,axis=1)>1e-13
        f=f[keep];w=w[keep]
        if flat:
            p,c,uv=[i[f.ravel()] for i in (p,c,uv)]
            f=np.arange(len(p)).reshape(-1,3)
        n=np.zeros_like(p)
        for k in range(3):np.add.at(n,f[:,k],unit(w))
        if seam and not flat:
            n[::seam]=n[seam-1::seam]=n[::seam]+n[seam-1::seam]
        idx,j=np.unique(f,return_inverse=True)
        self.parts[m].append((p[idx],unit(n[idx]),uv[idx],c[idx],j.reshape(-1,3)))
    def grid(self,m,p,c=None,wrap=False,flat=False,flip=False,uv=None):
        p=V(p);r,k=p.shape[:2]
        i=np.arange(k*r).reshape(r,k)[:-1,:-1].ravel()
        f=np.vstack([np.stack([i,i+1,i+k],1),np.stack([i+1,i+k+1,i+k],1)])
        if uv is None:
            v,u=np.mgrid[:r,:k];uv=np.stack([u/(k-1),v/(r-1)],2)
        self.patch(m,p,f[:,::-1] if flip else f,uv,c,k if wrap else False,flat)
    def export(self,name):
        flora=name.startswith('flora')
        d=dict(asset=dict(version='2.0',generator='Isla / microcraft'),scenes=[dict(nodes=[0])],scene=0,
            nodes=[dict(name=name,mesh=0)],meshes=[dict(name=name,primitives=[])],accessors=[],bufferViews=[],materials=[],images=[],textures=[])
        b=bytearray();cache={};count=0
        low=min(p[0][:,1].min() for parts in self.parts.values() for p in parts)
        for i,(m,parts) in enumerate(self.parts.items()):
            p,n,uv,c=[np.vstack(q) for q in list(zip(*parts))[:4]]
            p[:,1]-=low
            f=np.vstack([a[4]+off for a,off in zip(parts,np.cumsum([0]+[len(a[0]) for a in parts]))])
            count+=len(f)
            at={k:add(d,b,v) for k,v in zip(['POSITION','NORMAL','TEXCOORD_0','COLOR_0'],[p,n,uv,c])}
            d['meshes'][0]['primitives'].append(dict(attributes=at,indices=add(d,b,f,True),material=i))
            col,met,rough=('ffffff',0,.69) if flora else mats[m]
            pbr=dict(baseColorFactor=[*rgb(col),.26 if m=='GlassMeter' else .76 if m=='Flora_Petal_Pappus' else 1],metallicFactor=met,roughnessFactor=rough)
            mat=dict(name=m if flora else 'HW_'+m,pbrMetallicRoughness=pbr,doubleSided=True)
            if pbr['baseColorFactor'][3]<1:mat.update(alphaMode='BLEND')
            kind='leaf' if flora else m
            if kind not in cache:
                cache[kind]=len(d['images'])
                for suffix,data in zip(['albedo','normal','mr'],maps(kind)):
                    d['textures'].append(dict(source=len(d['images'])))
                    d['images'].append(dict(bufferView=view(d,b,data),mimeType='image/jpeg',name=kind+'_'+suffix))
            j=cache[kind];pbr.update(baseColorTexture=dict(index=j),metallicRoughnessTexture=dict(index=j+2))
            mat['normalTexture']=dict(index=j+1,scale=.55)
            d['materials'].append(mat)
        save(OUT/(name+'.glb'),d,b)
        print(name,count,len(b),np.round(low,6))

def frame(axis):
    a=unit(V(axis,float));u=unit(np.cross(Y if abs(a[1])<.9 else Z,a))
    return u,np.cross(a,u),a
def sweep(model,m,path,r,n=8,c=None,closed=True,side=None):
    path=V(path);axis=unit(np.gradient(path,axis=0))
    u=frame(axis[0])[0] if side is None else side
    rings=[];rr=np.broadcast_to(r,(len(path),))
    for p,a,s in zip(path,axis,rr):
        u=unit(u-a*np.dot(u,a));v=np.cross(a,u)
        rings.append([p+s*(u*cos(t)+v*sin(t)) for t in np.linspace(0,tau,n+1)])
    colors=None if c is None else np.repeat(V(c).reshape(-1,1,3),n+1,axis=1)
    model.grid(m,rings,colors,True)
    if closed:
        for j in (0,-1):
            f=[[0,i,i+1] for i in range(1,n-1)]
            uv=[[.5+.5*cos(t),.5+.5*sin(t)] for t in np.arange(n)*tau/n]
            model.patch(m,rings[j][:-1],f if j else np.fliplr(f),uv,None if c is None else V(c).reshape(-1,3)[j])

