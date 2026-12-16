from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,sys
work=Path(__file__).resolve().parents[4]/'renders/6570/growth/avenue'
out=work/'course'
def font(size):return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf",size)
def board(controls=False):
    modes=[('cloud','Overcast'),('grazing','Grazing sun'),('wet','Water film'),('night','Night fixture'),('reference','64 samples   /   No denoising')]
    shots=[('Lip','Gutter lip    /    119 m'),('Outer','Outer wheel path    /    326 m'),('Band','Across the lane    /    167 m')]
    if controls:
        w,h,pad,x2=902,1590,10,455
    else:w,h,pad,x2=1560,1464,12,786
    board=Image.new('RGB',(w,h),'#10191b')
    d=ImageDraw.Draw(board)
    for x,text in [(pad,'Installed mesh'),(x2,'Composite study')]:
        d.text((x,5),text,font=font(21 if controls else 26),fill='#efc88b' if x==x2 else '#d6e3e7')
    for j,(key,label) in enumerate(modes if controls else shots):
        y=37+j*310 if controls else 50+j*500
        d.text((pad,y),label,font=font(17 if controls else 19),fill='white')
        for x,name in [(pad,'before'),(x2,'course')]:
            path=(out/f'{key}-{name}-Lip.png' if controls else
                work/'network'/f'network-{key}.png' if name=='before' else out/f'dry-course-{key}.png')
            im=Image.open(path).convert('RGB')
            if controls:im=im.resize((435,285),Image.Resampling.LANCZOS)
            else:im=im.crop((0,210 if j==2 else 45,1024,667)).resize((762,340 if j==2 else 463),Image.Resampling.LANCZOS)
            board.paste(im,(x,y+(24 if controls else 29)))
    board.save(out/('Controls.jpg' if controls else 'Matched.jpg'),quality=95,subsampling=0)
def relief():
    from avenue_relief import raster,coords,np
    cams=[(-32,.56,1.12,.17),(174.98,6.13,1.12,-.38),(16.,3.64,6.15,.31),(16.,3.64,6.15,3.45),(-79,3.8,9.,.56),(36,3.7,8.,-.75)]
    m=json.loads((out/'course.gltf').read_text())
    buf=np.memmap(out/'course.bin',mode='r',dtype='u1')
    def field(key,kind):
        view=m['bufferViews'][m['accessors'][key]['bufferView']]
        return np.frombuffer(buf,kind,count=view['byteLength']//4,offset=view['byteOffset']).reshape(-1,3)
    images=[np.full((830,1488),34,'u1') for c in cams]
    buffers=[np.full((830,1488),-np.inf) for c in cams]
    for pr in m['meshes'][0]['primitives']:
        pos=field(pr['attributes']['POSITION'],'f')
        f=field(pr['indices'],'I')
        s,d=coords(pos)
        for (a,b,span,theta),light,zbuf in zip(cams,images,buffers):
            scale=1488/span
            ids=np.flatnonzero((abs(s-a)<span*1.1)&(abs(d-b)<span*1.1))
            if not len(ids):continue
            lookup=np.full(len(s),-1,dtype='i')
            lookup[ids]=np.arange(len(ids))
            S=s[ids].astype(float)-a;D=d[ids].astype(float)-b
            H=pos[ids,1]+.482
            x=S*np.cos(theta)-D*np.sin(theta)
            r=S*np.sin(theta)+D*np.cos(theta)
            for t in np.array_split(f,1+len(f)//230000):
                ff=lookup[t];ff=ff[(ff>=0).all(1)]
                if len(ff):raster(x*scale+744,(r*.67-H*.74236)*scale+415,(r*.74236+H*.67)*scale,ff,zbuf,light)
    board=Image.new('RGB',(1516,1460),'#121b1e');dr=ImageDraw.Draw(board)
    dr.text((12,4),'Del Playa    /    Untextured triangle surfaces    /    Orthographic',font=font(27),fill='#f4ede7')
    for n,((a,b,span,theta),light) in enumerate(zip(cams,images)):
        dx=10+n%2*752;dy=48+n//2*470
        dr.text((dx,dy),f'{round(a+151)} m     /     {span:.2f} m wide'+('     /     reverse' if n==3 else ''),font=font(20),fill='#eac48d')
        board.paste(Image.fromarray(light).resize((744,415),Image.Resampling.LANCZOS),(dx,dy+35))
    board.save(out/'Relief.jpg',quality=93)
if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='relief':relief()
        else:board(name=='controls')
