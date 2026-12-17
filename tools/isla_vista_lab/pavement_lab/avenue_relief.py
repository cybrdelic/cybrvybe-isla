"""Independent CPU orthographic raster of exported positions in road coordinates."""
from avenue_check import *
from numba import njit
@njit(cache=True)
def raster(x,y,z,f,depth,light):
    h,w=depth.shape
    for i,j,k in f:
        u=x[i];v=y[i];q=z[i]
        ax=x[j]-u;ay=y[j]-v;az=z[j]-q
        bx=x[k]-u;by=y[k]-v;bz=z[k]-q
        nx=ay*bz-az*by;ny=az*bx-ax*bz;nz=ax*by-ay*bx
        if abs(nz)<1.e-9:continue
        ln=(nx*nx+ny*ny+nz*nz)**.5
        shade=54+201*max(0.,(-.70*nx-.52*ny+.48*nz)*np.sign(nz)/ln)
        for row in range(max(0,int(min(v,v+ay,v+by))),min(h,int(max(v,v+ay,v+by))+1)):
            for col in range(max(0,int(min(u,u+ax,u+bx))),min(w,int(max(u,u+ax,u+bx))+1)):
                a=((col-u)*by-(row-v)*bx)/nz
                b=((row-v)*ax-(col-u)*ay)/nz
                if a>=0 and b>=0 and a+b<=1:
                    t=q+az*a+bz*b
                    if t>depth[row,col]:
                        depth[row,col]=t;light[row,col]=shade
def run(original=False,source=None,output=None,custom_cams=None):
    folder=source or (stage if original else dist)
    model=json.loads((folder/'block.gltf').read_text())
    buf=np.memmap(folder/'block.bin',mode='r',dtype='u1')
    def field(key,kind):
        view=model['bufferViews'][model['accessors'][key]['bufferView']]
        return np.frombuffer(buf,kind,count=view['byteLength']//4,offset=view['byteOffset']).reshape(-1,3)
    cams=custom_cams or [(-32,.56,1.65,.17),(-13,1.9,2.1,-.38),(9.96,1.86,1.35,.32),(9.96,1.86,1.35,3.54),(64,7.,1.88,2.75),(109,3.4,2.4,-.82)]
    out=Image.new('RGB',(1516,1460),'#121b1e');dr=ImageDraw.Draw(out)
    dr.text((12,4),'Del Playa    /    Untextured triangle surfaces    /    Orthographic',font=font(27),fill='#f4ede7')
    entries=[]
    for j,pr in enumerate(model['meshes'][model['nodes'][2973]['mesh']]['primitives']):
        pos=field(pr['attributes']['POSITION'],'f')
        f=field(pr['indices'],'I')

        s,d=coords(pos)
        entries.append((pos[:,1],f,s,d))
    for idx in (2979,2976):
        for j in range(len(g['meshes'][g['nodes'][idx]['mesh']]['primitives'])):
            _,p,f=read(idx,j)
            entries.append((p[:,2],f,p[:,0],p[:,1]-cross(p[:,0])))
    for n,(a,b,span,theta) in enumerate(cams):
        scale=1488/span
        zbuf=np.full((830,1488),-np.inf)
        light=np.full_like(zbuf,34,dtype='u1')
        mid=None
        for height,f,s,d in entries:
            ids=np.flatnonzero((abs(s-a)<span*4.0)&(abs(d-b)<span*4.0))
            if not len(ids):continue
            lookup=np.full(len(s),-1,dtype='i')
            lookup[ids]=np.arange(len(ids))
            ff=lookup[f];ff=ff[(ff>=0).all(1)]
            if not len(ff):continue
            S=s[ids].astype(float)-a;D=d[ids].astype(float)-b
            if mid is None:mid=np.median(height[ids])
            H=height[ids]-mid
            x=S*np.cos(theta)-D*np.sin(theta)
            r=S*np.sin(theta)+D*np.cos(theta)
            raster(x*scale+744,(r*.67-H*.74236)*scale+415,(r*.74236+H*.67)*scale,ff,zbuf,light)
        print(original,n,(light==34).sum(),round(mid,3))
        dx=10+n%2*752;dy=48+n//2*470
        dr.text((dx,dy),f'{round(a+151)} m     /     {span:.2f} m wide'+('     /     reverse' if n==3 else ''),font=font(20),fill='#eac48d')
        out.paste(Image.fromarray(light).resize((744,415),Image.Resampling.LANCZOS),(dx,dy+35))
    out.save(output or work/('baseline-relief.jpg' if original else 'Relief.jpg'),quality=93)
if __name__=='__main__':run(True);run()



