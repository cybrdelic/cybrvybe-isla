"""Slices through the final triangles. Blank intervals are separate assets."""
from avenue_gallery import *
from PIL import ImageFont
def profiles():
    from avenue_mesh import dist
    mesh=json.loads((dist/'block.gltf').read_text())
    buf=np.memmap(dist/'block.bin',mode='r',dtype='u1')
    ids=[('Sink',42,False),('Lift',64,True),('Ruts',82,False),('Holes',9.9,False)]
    board=Image.new('RGB',(1520,1490),'#10181b')
    dr=ImageDraw.Draw(board)
    dr.text((20,9),'Del Playa   /   Road height relative to the original mesh',fill='#fff',font=font(31))
    dr.text((20,59),'Each slice starts at the asphalt edge. The vertical scale is exaggerated. Gaps mark unsampled areas.',fill='#ccdadc',font=font(20))
    slices={key:[] for key,_,_ in ids}
    for j,pr in enumerate(mesh['meshes'][mesh['nodes'][2973]['mesh']]['primitives']):
        a=mesh['accessors'][pr['indices']];view=mesh['bufferViews'][a['bufferView']]
        f=np.frombuffer(buf,'I',count=a['count'],offset=view['byteOffset']).reshape(-1,3)
        t=np.load(work/f'position{j}.npz');s,d,z=t['s'],t['d'],t['delta']*1000
        lo=s[f].min(1);hi=s[f].max(1)
        for key,at,other in ids:
            ff=f[(lo<=at)&(hi>at)]
            u=ff.ravel();v=np.roll(ff,-1,axis=1).ravel()
            w=(s[u]<=at)!=(s[v]<=at)
            u=u[w];v=v[w];p=(at-s[u])/(s[v]-s[u])
            X=d[u]+p*(d[v]-d[u]);Y=z[u]+p*(z[v]-z[u])
            if other:X=7.615-X
            seg=np.c_[X,Y].reshape(-1,2,2)
            slices[key].extend(seg[(seg[:,:,0].min(1)>=0)&(seg[:,:,0].max(1)<3.5)])
    for i,(key,at,other) in enumerate(ids):
        row=105+342*i
        dr.text((20,row),labels[key][0]+f'    /    {at+151:g} m',fill='#ffcd90',font=font(22))
        board.paste(ImageOps.fit(shot(key),(564,286),method=Image.Resampling.LANCZOS),(20,row+39))
        def coord(x,y):return (674+232*x,row+151-y*3.35)
        for val in [-40,-20,0,20]:
            x,y=coord(0,val)
            dr.text((x-9,y),f'{val} mm',fill='#aebec2',font=font(16),anchor='rm')
            dr.line([coord(0,val),coord(3.5,val)],fill='#47565b' if val else '#d2d6d6')
        for val in range(4):
            x,y=coord(val,-47)
            dr.line([coord(val,-47),coord(val,30)],fill='#334348')
            dr.text((x,y+3),f'{val} m',font=font(15),fill='#c8d8dd',anchor='mt')
        seg=np.array(slices[key])
        print(key,len(seg),np.round([seg[:,:,1].min(),seg[:,:,1].max()],1))
        for a,b in seg:dr.line([coord(*a),coord(*b)],width=3,fill='#76c4ff' if a[1]+b[1]>0 else '#ff9a52')
    board.save(work/'Sections.jpg',quality=94,subsampling=0)
if __name__=='__main__':profiles()
