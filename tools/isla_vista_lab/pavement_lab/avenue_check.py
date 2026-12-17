"""Independent checks of the serialized street and a metric road strip."""
from avenue_mesh import *
from PIL import Image,ImageDraw,ImageFont
def font(n):return ImageFont.truetype('segoeuib.ttf',n)
def check():
    manifest=json.loads((work/'mesh.json').read_text())
    assert digest(dist/'block.gltf')==manifest['new']
    new=json.loads((dist/'block.gltf').read_text())
    mem=np.memmap(dist/'block.bin',mode='r',dtype='u1')
    def fetch(key):
        a=new['accessors'][key];v=new['bufferViews'][a['bufferView']]
        n=dict(SCALAR=1,VEC2=2,VEC3=3)[a['type']]
        return np.frombuffer(mem,'f' if n>1 else 'I',count=n*a['count'],offset=v['byteOffset']).reshape(-1,n)
    assert new['nodes']==g['nodes'] and new['materials']==g['materials']
    assert [i for i,(a,b) in enumerate(zip(g['meshes'],new['meshes'])) if a!=b]==[g['nodes'][2973]['mesh']]
    original=work/'coverage.png'
    bins=np.arange(-151,200,5)
    total=np.zeros(len(bins)-1);active=total.copy();deep=total.copy()
    pmap=np.full((160,6970),-np.inf,dtype='f')
    nmap=pmap.copy()
    orientation=[];peak=[]
    for j in range(3):
        pr=new['meshes'][new['nodes'][2973]['mesh']]['primitives'][j]
        f=fetch(pr['indices']).reshape(-1,3)
        p=fetch(pr['attributes']['POSITION'])
        norm=fetch(pr['attributes']['NORMAL'])
        assert f.max()<len(p) and np.isfinite(p).all() and np.isfinite(norm).all()
        # Survey projection is evaluated independently in double precision.
        t=np.load(work/f'position{j}.npz')
        s,d,dz=t['s'],t['d'],t['delta']
        from profile6570 import local
        from road_survey import axes
        a,b,c=axes(local(new['nodes'][2973],p[::19]))
        assert np.max(abs(a-s[::19]))<.00005
        assert np.max(abs(b-cross(a)-d[::19]))<.00005
        fringe=abs(dz[(d<=0)|(d>=width)])
        print('float32 boundary count / peak mm',j,np.count_nonzero(fringe),1000*np.max(fringe,initial=0),flush=True)
        assert np.max(abs(dz[(d<-.000001)|(d>width+.000001)]),initial=0)==0
        if j:
            old=read(2973,j)[1]
            assert np.max(abs(p[:,1]-old[:,2]-dz))<.0000001
        moved=0;flipped=0;worst=0.
        for ff in np.array_split(f,32):
            u=s[ff].mean(1);v=d[ff].mean(1);loss=dz[ff].mean(1)*1000
            aa,bb,cc=p[ff].astype(float).transpose(1,0,2)
            n=np.cross(bb-aa,cc-aa)
            use=(u>=-151)&(u<=196)&(v>=0)&(v<width)
            flipped+=int(((n[:,1]<-1e-10)&use).sum())
            moved+=int((use&(abs(loss)>.1)).sum())
            area=np.abs(n[:,1])*.5*use
            total+=np.histogram(u,bins,weights=area)[0]
            active+=np.histogram(u,bins,weights=area*(abs(loss)>.1))[0]
            deep+=np.histogram(u,bins,weights=area*(abs(loss)>5))[0]
            if use.any():worst=max(worst,float(abs(loss[use]).max()))
        orientation.append([j,flipped,moved]);peak.append(worst)
        ids=(s>=-151)&(s<197)&(d>=0)&(d<=width)
        x=np.round((s[ids]+151)*20).astype(int);y=np.round(d[ids]*20).astype(int)
        np.maximum.at(pmap,(y,x),dz[ids]*1000);np.maximum.at(nmap,(y,x),-dz[ids]*1000)
    print('orientation',orientation,'peak',peak,'bins',len(total),'untouched',bins[:-1][active==0],flush=True)
    stats=dict(bins=bins.tolist(),surface=total.round(3).tolist(),changed=active.round(3).tolist(),over5=deep.round(3).tolist(),orientation=orientation,peak_mm=peak)
    (work/'evidence.json').write_text(json.dumps(stats,indent=2))
    print('m2',total.sum(),active.sum(),deep.sum(),flush=True)
    heat=np.zeros((*pmap.shape,3),'f')+[37,44,45]
    for ar,c in [(nmap,[226,96,18]),(pmap,[10,123,201])]:
        a=cv2.dilate(ar,np.ones((3,3),'u1'))
        heat+=np.sqrt(sat(a/28))[:,:,None]*c
    ribbon=Image.fromarray(np.clip(heat,0,255).astype('u1'))
    board=Image.new('RGB',(1496,956),'#10191c');dr=ImageDraw.Draw(board)
    dr.text((24,14),'Del Playa    /    Change in road height',font=font(36),fill='#f3efe7')
    dr.text((24,71),'Orange shows loss or settlement. Blue shows uplift. Distances follow the street from the west end.',font=font(20),fill='#d4dada')
    for i in range(5):
        y0=122+i*163
        a=i*70;b=min(a+70,347)
        dr.text((24,y0),f'{a} - {b} m',font=font(19),fill='#edc68a')
        board.paste(ribbon.crop((20*a,0,20*b,154)).resize((20*(b-a),102)),(30,y0+33))
        for x in range(0,b-a+1,10):
            dr.line((30+x*20,y0+134,30+x*20,y0+140),fill='#eee')
        for m,(s,other,vec) in enumerate(targets):
            if a<=s+151<b:
                xx=round(30+(s+151-a)*20)
                dr.text((xx,y0+141),str(m+1),font=font(15),fill='#f3efe7',anchor='mt')
                dr.line((xx,y0+133,xx,y0+139),fill='#eee')
    board.save(work/'Extent.jpg',quality=95,subsampling=0)
if __name__=='__main__':check()

