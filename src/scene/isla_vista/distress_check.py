"""Independent inspection using only installed index and vertex streams."""
from road_survey import *
from front_install import live,manifest,read,digest
from joint_clay import raster
from district_check import mark
from PIL import ImageDraw,ImageFont
work=lab/'distress'
def check():
    g,r=get(stage)
    assert digest(live/'block.gltf')==digest(stage/'block.gltf')==read(work,'revised.json')['scene']
    assert (stage/'block.bin').stat().st_size==g['buffers'][0]['byteLength']
    for v in g['bufferViews']:assert v['byteOffset']+v['byteLength']<=g['buffers'][0]['byteLength']
    def mesh(scene,i,j):
        n=scene['nodes'][i]
        pr=scene['meshes'][n['mesh']]['primitives'][j]
        s,d,h=axes(local(n,r(pr['attributes']['POSITION'])))
        f=r(pr['indices']).reshape(-1,3)
        return s,d,h,f
    old=read(work/'desktop','block.gltf')
    board=Image.new('RGB',(1490,1052),'#121f29')
    values=[];footprints=[]
    def cover(scene,i):
        s,d,h,f=mesh(scene,i,0)
        m=np.zeros((922,3000),'u1')
        mark(m,np.c_[(s+16)*50,h,(d+10)*80],f,1)
        return m
    def canvas(scene):
        img=np.full((467,1450),22,'u1');z=np.full(img.shape,-1e12)
        area=0.;loss=0;flips=0
        for j in [1,2]:
            s,d,h,f=mesh(scene,2973,j)
            road=scene['nodes'][2973]
            primitive=scene['meshes'][road['mesh']]['primitives'][j]
            points=r(primitive['attributes']['POSITION']).reshape(-1,3)
            for start in range(0,len(f),120000):
                t=f[start:start+120000]
                # The longitudinal/cross-road display axes have negative
                # determinant. Test orientation in the engine's Y-up frame.
                a,b,c=points[t].astype(float).transpose(1,0,2)
                signed=np.cross(b-a,c-a)[:,1]
                flips+=np.sum(signed<=0)
                area+=.5*signed.sum()
                loss+=.5*signed[h[t].mean(1)<-.492].sum()
            xyz=np.c_[s*60+6,d*60+3,(h+.482)*240]
            raster(xyz,f,z,img)
        m,n=cover(scene,2974),cover(scene,2975)
        footprints.append(m|n)
        values.append(dict(area=float(area),lossBelow10mm=float(loss),flips=int(flips),overlap=int((m&n).sum()),combined=int((m|n).sum())))
        return img
    for j,scene in enumerate([old,g]):
        img=canvas(scene)
        board.paste(Image.fromarray(img),(20,49+525*j))
        ImageDraw.Draw(board).text((19,9+525*j),['Before','Revised'][j]+'   /   24 m wearing course, geometry only   /   vertical scale ×4',fill='white',font=ImageFont.truetype('segoeuib.ttf',21))
    values[1]['changedCoverageCells']=int(np.count_nonzero(footprints[0]^footprints[1]))
    print(values,flush=True)
    board.save(work/'Relief.jpg',quality=95)
    (work/'validation.json').write_text(json.dumps(values,indent=2))
    assert abs(values[0]['area']-values[1]['area'])<.0004 and not values[1]['flips']
    assert values[1]['overlap']==0 and values[1]['changedCoverageCells']<15
if __name__=='__main__':check()
