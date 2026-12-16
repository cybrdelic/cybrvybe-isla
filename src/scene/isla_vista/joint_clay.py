"""Orthographic, texture-free inspection of exported triangles. Positions only."""
from joint_sections import *
from numba import njit
from PIL import Image,ImageDraw,ImageFont
from front_install import lab
@njit
def raster(xyz,faces,depth,img):
    h,w=img.shape
    for i,j,k in faces:
        a=xyz[i]; b=xyz[j]-a; c=xyz[k]-a
        det=b[0]*c[1]-b[1]*c[0]
        if abs(det)<1e-8:continue
        nx=b[1]*c[2]-b[2]*c[1];ny=b[2]*c[0]-b[0]*c[2]
        light=(-.61*nx-.68*ny+.407*det)*np.sign(det)/np.sqrt(nx*nx+ny*ny+det*det)
        val=round(68+170*max(0.,light))
        for y in range(max(0,int(np.ceil(a[1]+min(0.,b[1],c[1])))),min(h,1+int(a[1]+max(0.,b[1],c[1])))):
            for x in range(max(0,int(np.ceil(a[0]+min(0.,b[0],c[0])))),min(w,1+int(a[0]+max(0.,b[0],c[0])))):
                u=((x-a[0])*c[1]-(y-a[1])*c[0])/det
                v=((y-a[1])*b[0]-(x-a[0])*b[1])/det
                if min(u,v,1-u-v)<-1.e-6:continue
                z=a[2]+u*b[2]+v*c[2]
                if z>depth[y,x]:
                    depth[y,x]=z;img[y,x]=val
def show():
    g,r=get(stage)
    node=next(n for n in g['nodes'] if n['name']=='6570 / custom masonry.002')
    board=Image.new('RGB',(1504,1050),'#172123')
    draw=ImageDraw.Draw(board)
    for idx,(az,el,center,width) in enumerate([(.46,.45,.32,2.13),(-.64,1.1,.74,1.86)]):
        view=np.array([np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)])
        right=np.array([np.cos(az),np.sin(az),0])
        basis=np.column_stack([right,np.cross(right,view),view])
        img=np.full((940,3008),27,np.uint8)
        depth=np.full(img.shape,-1e15)
        for pr in g['meshes'][node['mesh']]['primitives']:
            x,y,z=local(node,r(pr['attributes']['POSITION'])).T
            s=(x-.17665*y-PANEL_ORIGIN-8*PANEL_PITCH)/1.01549
            d=(y+.17665*x+8.579)/1.01549
            f=r(pr['indices']).reshape(-1,3)
            f=f[(np.abs(s[f])<1.85).any(1)]
            xyz=np.stack([s,d-center,z+.32],1)@basis*(3008/width)+[1504,470,0]
            raster(xyz,f,depth,img)
        board.paste(Image.fromarray(img).resize((1504,470),Image.Resampling.LANCZOS),(0,idx*525+48))
        draw.text((15,idx*525+10),['Curb and panel edge   /   untextured mesh','Joint and local surface loss   /   untextured mesh'][idx],fill='white',font=ImageFont.truetype('segoeui.ttf',19))
    board.save(lab/'street-detail/Mesh.jpg',quality=95)
if __name__=='__main__':show()
