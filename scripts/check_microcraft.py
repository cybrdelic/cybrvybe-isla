"""CPU orthographic depth tests, sections and independent GLB reloads."""
from microcraft import *
import trimesh,pygltflib,hashlib
from numba import njit

@njit(cache=True)
def scan(p,f,c,w,h):
    im=np.full((h,w,3),238.,np.float32);depth=np.full((h,w),-1e9)
    for a,b,d in f:
        x,y,z=p[a];u,v,t=p[b]-p[a];s,r,l=p[d]-p[a]
        det=u*r-v*s
        if abs(det)<1e-10:continue
        for j in range(max(0,int(y+min(0.,v,r))),min(h,int(y+max(0.,v,r))+1)):
            for i in range(max(0,int(x+min(0.,u,s))),min(w,int(x+max(0.,u,s))+1)):
                m=((i-x)*r-(j-y)*s)/det;n=((j-y)*u-(i-x)*v)/det
                if m>=-1e-6 and n>=-1e-6 and m+n<=1.000001:
                    q=z+t*m+l*n
                    if q>depth[j,i]:
                        depth[j,i]=q
                        for k in range(3):im[j,i,k]=(1-m-n)*c[a,k]+m*c[b,k]+n*c[d,k]
    return im
def plate(p,n,f,c,direction,w,h,window=None,stripes=False):
    d=unit(V(direction));u=unit(np.cross(Y if abs(d[1])<.99 else -Z,d));v=np.cross(d,u)
    q=p@V([u,-v,d]).T
    if window is None:
        scale=.92*min(V([w,h])/np.ptp(q[:,:2],0))
        center=(q.max(0)+q.min(0))[:2]/2
    else:
        center=V(window[0])@V([u,-v]).T;scale=w/window[1]
    q[:,:2]=(q[:,:2]-center)*scale+[w/2,h/2]
    light=unit(u*-.65+v*.93+.55*d)
    n=n*np.where(n@d<0,-1,1)[:,None]
    lambert=.42+.68*np.maximum(n@light,0)[:,None]
    if stripes:
        field=scan(q,f,n,w,h)
        normal=unit(field)
        refl=(2*(normal@d)[:,:,None]*normal-d)@unit(V([.16,.84,-.4]))
        z=np.where(field[:,:,0]>2,238,130+88*np.tanh(4*np.sin(20*refl)))
        return Image.fromarray(z.astype('u1')).convert('RGB')
    im=scan(q,f,(c**(1/2.2))*lambert*255,w,h)
    return Image.fromarray(np.clip(im,0,255).astype('u1'))
def cut(p,f,d=2,value=0,w=720,h=720):
    tr=p[f];a=tr[:,:,d]-value;sel=(a.min(1)<0)&(a.max(1)>=0)
    a=a[sel];tr=tr[sel]
    i,j=np.where((a<0)!=(np.roll(a,-1,axis=1)<0))
    k=(j+1)%3
    q=tr[i,j]+(tr[i,k]-tr[i,j])*(a[i,j]/(a[i,j]-a[i,k]))[:,None]
    q=np.delete(q,d,1)*[1,-1];im=Image.new('RGB',(w,h),'#eeeeee')
    if len(q):
        q=(q-(q.max(0)+q.min(0))/2)*(.88*min([w,h]/np.maximum(1e-6,np.ptp(q,0))))+[w/2,h/2]
        g=ImageDraw.Draw(im)
        for a,b in q.reshape(-1,2,2):g.line([tuple(a),tuple(b)],fill='#263543',width=2)
    return im
def check(path):
    doc=pygltflib.GLTF2().load(str(path))
    scene=trimesh.load_scene(path,process=False)
    d,b=read(path);textured=[];data=[];off=0;ff=[]
    for im in d['images']:
        v=d['bufferViews'][im['bufferView']];i=v['byteOffset'];l=v['byteLength']
        pic=Image.open(io.BytesIO(b[i:i+l]));pic.load();assert pic.size==(512,512)
        textured.append(l)
    stats={}
    for q in d['meshes'][0]['primitives']:
        mat=d['materials'][q['material']];m=mat['name']
        p,n,uv,c=[arr(d,b,q['attributes'][k]).astype(float) for k in ('POSITION','NORMAL','TEXCOORD_0','COLOR_0')]
        f=arr(d,b,q['indices']).reshape(-1,3).astype(int)
        assert np.isfinite(np.column_stack([p,n,uv,c])).all() and f.max()<len(p)
        assert uv.min()>=0 and uv.max()<=1 and c.max()<=1 and c.min()>=0
        err=np.abs(np.linalg.norm(n,axis=1)-1).max()
        assert err<1e-5,(m,err)
        xyz=p[f];area=np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)
        t=uv[f];u=t[:,1]-t[:,0];v=t[:,2]-t[:,0]
        assert area.min()>0 and np.min(abs(u[:,0]*v[:,1]-u[:,1]*v[:,0]))>0
        # Weld for edge accounting only. Keep the authored render splits intact.
        _,id=np.unique(p.round(7),axis=0,return_inverse=True)
        a=id.ravel()[f];edges=np.sort(np.stack([a,np.roll(a,1,1)],2).reshape(-1,2),1)
        _,counts=np.unique(edges,axis=0,return_counts=True)
        stats[m]=dict(tris=len(f),boundaryEdges=int(sum(counts==1)),overusedEdges=int(sum(counts>2)),normalMaxError=err)
        data.append(np.column_stack([p,n,c*mat['pbrMetallicRoughness']['baseColorFactor'][:3]]));ff.append(f+off);off+=len(p)
    p,n,c=np.split(np.vstack(data),3,axis=1);f=np.vstack(ff)
    assert len(f)==sum(len(m.faces) for m in scene.geometry.values()) and p[:,1].min()==0
    assert path.stat().st_size<2000000
    w=720;sheet=Image.new('RGB',(w*2,w*2))
    for i,angle in enumerate(((.6,.52,1),(-1,.34,-.6),(0,1,0))):
        sheet.paste(plate(p,n,f,c if i!=1 else np.ones_like(c)*.49,angle,w,w),(i%2*w,i//2*w))
    sheet.paste(cut(p,f,2,(p[:,2].min()+p[:,2].max())*.5),(w,w))
    sheet.save(QA/(path.stem+'.jpg'),quality=94)
    return dict(triangles=len(f),bytes=path.stat().st_size,textureBytes=sum(textured),textures=len(textured),size=[512,512],
        aabb=[p.min(0).tolist(),p.max(0).tolist()],materials=stats,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        tests='pygltflib + trimesh loaded, finite, indexed, unit normals, positive triangle and UV area, UV/color within [0,1], y min 0')
if __name__=='__main__':
    data={}
    for prefix in ['hw','flora']:
        sheet=Image.new('RGB',(1530,1590),'white')
        for i,path in enumerate(sorted(OUT.glob(prefix+'_*.glb'))):
            r=data[path.name]=check(path)
            print(path.stem,r['triangles'],np.round(np.ptp(r['aabb'],0),3),sum(t['overusedEdges'] for t in r['materials'].values()))
            im=Image.open(QA/(path.stem+'.jpg')).crop((0,0,720,720))
            x=i%3*510;y=i//3*530
            sheet.paste(im.resize((510,510),Image.Resampling.LANCZOS),(x,y))
            ImageDraw.Draw(sheet).text((x+8,y+510),path.stem+'   '+str(r['triangles']),fill='black',font_size=16)
        sheet.save(QA/(prefix+'.jpg'),quality=94)
    (QA/'assets.json').write_text(json.dumps(data,indent=2))

