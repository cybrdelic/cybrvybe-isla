"""Same view, fixed sun, exported vertex response. No material maps or reconstruction."""
from wheel_proof import folder,stage,read,get,axes,local,Image,ImageDraw,font,np,json
from numba import njit
from scipy.ndimage import gaussian_filter
@njit
def draw(x,z,v,f,canvas):
    h,w=canvas.shape
    for i,j,k in f:
        ax,ay=x[i],z[i]
        ux,uy=x[j]-ax,z[j]-ay
        vx,vy=x[k]-ax,z[k]-ay
        det=ux*vy-uy*vx
        if abs(det)<1e-10:continue
        for y in range(max(0,int(np.ceil(min(ay,z[j],z[k])))),min(h,int(max(ay,z[j],z[k]))+1)):
            for t in range(max(0,int(np.ceil(min(ax,x[j],x[k])))),min(w,int(max(ax,x[j],x[k]))+1)):
                a=((t-ax)*vy-(y-ay)*vx)/det
                b=((y-ay)*ux-(t-ax)*uy)/det
                if min(a,b,1.-a-b)<-1.e-7:continue
                canvas[y,t]=v[i]+a*(v[j]-v[i])+b*(v[k]-v[i])
def test():
    g,r=get(stage)
    prior=read(folder/'desktop','block.gltf')
    board=Image.new('RGB',(1472,1056),'#15212a')
    result=[]
    for idx,scene in enumerate([prior,g]):
        mesh=next(n for n in scene['nodes'] if n['name']=='G | Running surface')
        img=np.zeros((920,2880),dtype='f')
        skip=np.zeros_like(img)
        for q in scene['meshes'][mesh['mesh']]['primitives']:
            name=scene['materials'][q['material']]['name']
            if name not in ('6570 asphalt','6570 repair'):continue
            p,n,c=[r(q['attributes'][k]).reshape(-1,3) for k in ('POSITION','NORMAL','COLOR_0')]
            s,d,h=axes(local(mesh,p))
            f=r(q['indices']).reshape(-1,3)
            key=np.maximum(0,n@np.array([-.456,.36,.814]))
            v=c.mean(axis=1)*(.36+1.63*key)
            draw(s*120,d*120,v,f,img)
            if name=='6570 repair':draw(s*120,d*120,np.ones(len(p)),f,skip)
        # Exclude edges, cover, dark pits and patch material from the fit.
        yy,xx=np.ogrid[:920,:2880]
        ok=(skip==0)&(img>.33)&(img<1.4)&((xx-14.61*120)**2+(yy-1.22*120)**2>70**2)
        a=gaussian_filter(img*ok,11)/np.maximum(.01,gaussian_filter(ok.astype('f'),11))
        smooth=a[90:820,160:2710]
        valid=ok[90:820,160:2710]
        curve=np.ma.array(smooth,mask=~valid).mean(axis=1)
        result.append(dict(crossRoadStd=float(curve.std()),span=float(curve.max()-curve.min())))
        # Same linear display mapping on both images. No per-shot auto levels.
        y=idx*528
        item=Image.fromarray(np.clip((img-.36)*250,0,255).astype('uint8')).resize((1440,460),Image.Resampling.LANCZOS)
        board.paste(item,(16,y+48))
        ImageDraw.Draw(board).text((16,y+10),['Before','Revised'][idx]+'    /    fixed light, vertex colors and normals    /    24 m',font=font,fill='white')
    print(result)
    (folder/'cross-road.json').write_text(json.dumps(result,indent=2))
    board.save(folder/'Fixed.jpg',quality=95)
if __name__=='__main__':test()
