"""Independent vertical coverage test on exported street, private and public paths."""
from front_install import stage,lab,read,live,manifest,digest
import numpy as np,json
from numba import njit
from collections import Counter
from PIL import Image
work=lab/'district'
@njit
def mark(mask,p,f,bit):
    for a,b,c in f:
        x=p[a,0];y=p[a,2]
        vx=p[b,0]-x;vy=p[b,2]-y
        wx=p[c,0]-x;wy=p[c,2]-y
        det=vx*wy-vy*wx
        if abs(det)<.00001:continue
        for j in range(max(0,int(np.ceil(y+min(0.,wy,vy)))),min(mask.shape[0],1+int(y+max(0.,vy,wy)))):
            for i in range(max(0,int(np.ceil(x+min(0.,vx,wx)))),min(mask.shape[1],1+int(x+max(0.,vx,wx)))):
                u=((i-x)*wy-(j-y)*wx)/det
                v=((j-y)*vx-(i-x)*vy)/det
                if u>=-1e-8 and v>=-1e-8 and u+v<=1.00000001:mask[j,i]|=bit
def project(g,data,legacy=False,verify=None):
    def fetch(k):
        a=g['accessors'][k];buf=g['bufferViews'][a['bufferView']]
        return np.frombuffer(data,'I' if a['type']=='SCALAR' else 'f',buf['byteLength']//4,buf['byteOffset']).reshape(-1,3)
    m=np.zeros((4660,7620),np.uint8)
    for j,n in enumerate(g['nodes']):
        for pr in g['meshes'][n['mesh']]['primitives']:
            key=g['materials'][pr['material']]['name']
            if j in [277,443] and key not in ['Fissure','6570 rolled']:bit=1
            elif key in ['Walk','Cast 3','Cast 1'] and j not in [277,443]:bit=2
            elif j in [276,2983] or key=='6570 rolled':bit=4
            elif j==2979 and key=='Cold patch' and legacy:
                # A legacy overlay could protrude outside the underlying
                # running surface. Track it separately from that surface.
                bit=16
            elif j in [2973,2976] or key=='Seal' or (j==2979 and key in ['Chip seal','Cold patch']):bit=8
            else:continue
            pts=fetch(pr['attributes']['POSITION']).astype(float)
            if verify is not None and bit in (1,2,4):
                import shapely
                for k,x,z,record in verify:
                    if not (k&bit):continue
                    indices=fetch(pr['indices'])
                    near=(abs(pts[:,0]-x)<1.)&(abs(pts[:,2]-z)<1.)
                    around=indices[near[indices].any(1)]
                    if not len(around):continue
                    dist=shapely.distance(shapely.polygons(pts[around][:,:,[0,2]]),shapely.Point(x,z))
                    record.append(float(np.min(dist)))
                continue
            if verify is not None:continue
            pts[:,0]=pts[:,0]*20+1730.317;pts[:,2]=pts[:,2]*20+2220.653
            mark(m,pts,fetch(pr['indices']),bit)
    return m
def check():
    g=read(stage,'block.gltf')
    other=read(work/'prior/main','block.gltf')
    ref=read(work,'district.json')
    assert digest(stage/'block.gltf')==digest(live/'block.gltf')==read(live,manifest)['scene']
    assert read(live,manifest)['prefix']==ref['source']
    data=np.memmap(stage/'block.bin','u1','r')
    assert data.size==g['buffers'][0]['byteLength']
    assert g['nodes']==other['nodes']
    old=project(other,data,legacy=True);new=project(g,data)
    result=dict(footprints={},spacing_m=.05)
    for label,bit in [('walk',3),('gutter',4),('asphalt',8)]:
        before=old&bit>0;after=new&bit>0
        loss=int(np.sum(before&~after));gain=int(np.sum(after&~before))
        result['footprints'][label]=[int(before.sum()),loss,gain]
    result['privatePublicOverlap']=[int(((m&3)==3).sum()) for m in [old,new]]
    result['overlayOutsideRoad']=int(((old&16>0)&(old&8==0)).sum())
    verify=[]
    for k in [3,4,8]:
        a,b=np.nonzero((old&k>0)&(new&k==0))
        if k!=8 and len(a)<20:
            for x,z in zip((b-1730.317)/20,(a-2220.653)/20):verify.append((k,x,z,[]))
    if verify:
        project(g,data,verify=verify)
        result['edgeDistances_mm']=[round(min(t[-1])*1000,5)for t in verify]
    result['materials']=dict(Counter(ref['materials'].values()))
    result['newTriangles']=sum(t[3] for t in ref['changes'])+sum(ref['joins'])
    result['oldTriangles']=sum(t[2] for t in ref['changes'])
    print(result,flush=True)
    (work/'results.json').write_text(json.dumps(result,indent=2))
    # A 5 cm grid checks support, not microscopic edge closure.
    assert result['privatePublicOverlap'][1]==0
    assert result['footprints']['asphalt'][1]==0
    assert len(result.get('edgeDistances_mm',[]))==sum(t[1] for t in result['footprints'].values())
    # One float32 ULP at 200 metres is ~0.015 mm.
    assert max(result.get('edgeDistances_mm',[0]))<.02
    assert all(v[1]/v[0]<.0001 for v in result['footprints'].values())
if __name__=='__main__':check()
