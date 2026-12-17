"""Private wear progression using the 6570 triangulation, mix and wheel history."""
from front_install import stage,lab,digest
from road_survey import axes,local,get,basepath
from distress_mesh import unpack
from road_failure import profile
from wheel_paths import wheel,smooth
from skimage.graph import route_through_array
from scipy.ndimage import map_coordinates
from scipy.spatial import Voronoi
from fracture_uv import unwrap
import json,numpy as np,cv2,time,sys
cv2.setNumThreads(3)
out=lab/'pavement-life'
out.mkdir(exist_ok=True)
pitch=.002
left=7.80
W,H=2110,1550
cx=9.90
def damage():
    rng=np.random.default_rng(657091)
    def texture(scale):
        return cv2.resize(rng.standard_normal((round(H*pitch/scale),round(W*pitch/scale)),dtype='f'),(W,H),interpolation=cv2.INTER_CUBIC)
    y,x=np.mgrid[:H,:W].astype('f');s=x*pitch+left;d=y*pitch
    rock=profile(s,d).astype('f')
    loads=wheel(s,d).astype('f')
    flaws=texture(.018);bed=texture(.167);loose=texture(.006);micro=texture(.003)
    wet=texture(.057)
    # Higher load and an already failing base reduce the cost of a split.
    local_load=.56*loads+.15*wet+.14*bed+.14*flaws
    energy=np.clip(1.68+rock*1.66-.92*local_load-.24*loose,.11,3.)
    cuts=np.zeros((H,W),'f')
    def split(a,b,amp):
        x0,y0=a;x1,y1=b
        l=max(0,min(x0,x1)-16);r=min(W,max(x0,x1)+17)
        t=max(0,min(y0,y1)-16);u=min(H,max(y0,y1)+17)
        yy,xx=np.ogrid[t:u,l:r]
        dev=((xx-x0)*(y1-y0)-(yy-y0)*(x1-x0))/max(1,np.hypot(x1-x0,y1-y0))
        path,_=route_through_array(energy[t:u,l:r]+.002*dev**2,(y0-t,x0-l),(y1-t,x1-l))
        j,i=np.asarray(path).T;j+=t;i+=l
        np.maximum.at(cuts,(j,i),amp*np.clip(1+.18*flaws[j,i]+.21*loose[j,i],.32,1.45))
    # Longitudinal fissure and lateral shrinkage, with arrested tips.
    def run(a,heading,length,force):
        angle=heading
        for i in range(length):
            angle+=.31*(heading-angle)+rng.normal(0,.26)
            b=a+np.rint(rng.uniform(36,73)*np.array([np.cos(angle),np.sin(angle)])).astype(int)
            if not (5<b[0]<W-5 and 8<b[1]<H-5):break
            split(a,b,force*min(1,(length-i)/3))
            a=b
    for (j,i),angle,n in [((1070,836),-.17,14),((1160,475),1.18,6),((597,380),.64,4)]:
        for k in [0,np.pi]:run(np.array([j,i]),angle+k,n,1.)
    first=cuts.copy()
    # Nucleate more weak zones around the wheel paths. Route their boundaries
    # through the same stone field, never stamp copies of an existing fracture.
    sites=[]
    for i in range(5200):
        u,v=rng.integers([0,0],[W,H])
        if rng.random()>.44+.44*loads[v,u]:continue
        length=43+31*(1-loads[v,u])+16*bed[v,u]
        if sites and np.min(np.sum((np.asarray(sites)-[u,v])**2,axis=1))<max(31,length)**2:continue
        sites.append([u,v])
    cells=Voronoi(sites)
    pts=np.rint(cells.vertices).astype(int)
    for i,j in cells.ridge_vertices:
        if min(i,j)<0:continue
        a,b=pts[[i,j]]
        if not ((pts[[i,j]]>2)&(pts[[i,j]]<[W-3,H-3])).all():continue
        u,v=(a+b)//2
        if rng.random()<.048:continue
        split(a,b,rng.uniform(.43,1.03))
    def front(c):
        z,k=cv2.distanceTransformWithLabels((c==0).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        return z,np.r_[np.float32(0),c[c>0]][k]
    near,strength=front(cuts);start,power=front(first)
    # Trace released pieces from connected regions. Keep a common ordering of
    # failures across stages so sunken fragments cannot later reappear.
    opened=cv2.dilate((cuts>0).astype('uint8'),np.ones((3,3),'uint8'))
    n,labels,stats,centers=cv2.connectedComponentsWithStats(1-opened,connectivity=4)
    def influence(a,b,rx,ry):
        return np.exp(-((s-a)/rx)**2-((d-b)/ry)**2)
    fatigue=.99*influence(9.67,1.66,.57,.325)+.84*influence(10.66,.67,.43,.25)+.72*influence(8.98,.93,.29,.35)+.6*influence(10.88,1.89,.28,.37)
    stress=fatigue+.43*loads+.16*bed+.07*wet
    broken=np.zeros(n,'f');sink=np.zeros(n,'f')
    for k in range(1,n):
        u,v=np.rint(centers[k]).astype(int)
        if stats[k,-1]<170 or stats[k,-1]>47000:continue
        broken[k]=stress[v,u]+rng.uniform(-.29,.23)
        sink[k]=rng.uniform(.027,.062)
    previous=np.zeros_like(near)
    # Different material loss thresholds, including a granular subbase floor.
    for level in range(6):
        wear=[0,.15,.34,.57,.81,1][level]
        width=[0,0,1.28,2.45,4.2,6.5][level]
        if level<2:
            split_depth=np.zeros_like(near);rim=split_depth;gaps=split_depth
        else:
            excite=smooth((stress-[0,0,2.,.55,.15,-.54][level])/.39)
            path=np.maximum(excite*strength,power*np.exp(-start/6))
            radius=width*np.clip(.69+.54*path+.18*loose+.2*flaws,.48,1.6)
            dist=np.where(excite>.22,near,start)
            core=path*np.exp(-(dist/radius)**2)
            rim=path*np.clip(1-dist/(3.4*radius),0,1)*np.clip(.63+.36*wet+.32*micro,0,1)
            split_depth=core*[0,0,.005,.016,.026,.046][level]+rim*width*.002
            gaps=np.clip(core*1.45,0,1)
        release=broken>[3,3,3,1.4,.891,.40][level]
        released=(release.astype('f')*sink)[labels]
        # Water and load scour through the support left below a failed cluster.
        reach=[0,0,0,.012,.092,.159][level]
        pocket=smooth((stress+.073*flaws+.053*loose-[5,5,5,2,1.031,.69][level])/.24)
        dropped=cv2.GaussianBlur(cv2.dilate(released,np.ones((4,4),'uint8')),(9,9),1.4)
        rubble=np.clip(.54+.23*micro+.24*rock+.17*loose+.14*flaws,.04,1.)
        missing=np.maximum(pocket*reach,dropped*(.46 if level==3 else 1.))
        if level>=4:
            missing=cv2.GaussianBlur(missing,(9,9),1.9)
        exposed=smooth(missing/.037)
        loss=np.maximum(split_depth,missing+exposed*(.021*(1-rubble)+.006*wet))
        loss+=wear**2*(.004*loads+.006*np.clip(local_load-.33,0,1)*np.clip(.85-rock,0,1.4))
        loss=np.maximum(previous,loss*smooth(d/.09))
        previous=loss
        shade=np.clip(1-.62*gaps*(1-exposed)-.21*rim-.24*exposed,.19,1)
        # Binder loss and aggregate exposure change reflectance as well as height.
        base=.32+.62*wear+.033*wet+.039*bed+(.04+.071*wear)*loose-.095*wear*loads
        tone=(base*(1-exposed)+exposed*(.81+.56*rubble+.13*bed))*shade
        height=(.00039*bed+.00039*wet+.00042*flaws+(.00093+.00113*wear)*rock+.00026*micro)*smooth(d/.05)
        np.savez(out/f'field-{level}.npz',height=height-loss,albedo=tone,exposed=exposed,loss=loss)
        print(level,'released',sum(release),'peak mm',round(float(loss.max()*1000),1),'area below 10mm',np.mean(loss>.01).round(4),flush=True)
def write(name,**arrays):
    # Contiguous streams for Blender's bundled NumPy.
    np.savez(out/(name+'.npz'),**arrays)
def prep():
    g,r=get(stage)
    def read(i,j):
        node=g['nodes'][i]
        pr=g['meshes'][node['mesh']]['primitives'][j]
        a,f=unpack(pr,r)
        s,d,h=axes(local(node,a[:,:3]))
        keep=(abs(s-cx)<2.42)&(d<3.32)&(d>-1.64)
        f=f[keep[f].any(1)]
        if not len(f):return None
        ids,ix=np.unique(f,return_inverse=True)
        p=np.c_[s[ids]-cx,-d[ids],h[ids]+.482].astype('f')
        return a[ids],p,ix.reshape(-1,3).astype('i'),pr['material']
    mats={}
    for i in [443,278]:
        for j in range(len(g['meshes'][g['nodes'][i]['mesh']]['primitives'])):
            entry=read(i,j)
            if entry is None:continue
            a,p,f,m=entry;pr=g['materials'][m]
            mats[f'edge-{i}-{j}']=m
            write(f'edge-{i}-{j}',p=p,f=f,uv=a[:,6:8],rgb=a[:,8:11])
    a,p,f,m=read(2973,1)
    mats['asphalt']=m
    write('baseline',p=p,f=f,uv=a[:,6:8],rgb=a[:,8:11])
    write('road',a=a,p=p,f=f)
    (out/'context.json').write_text(json.dumps(dict(materials=mats,hash=digest(stage/'block.gltf'))))
    print('road',len(p),len(f),flush=True)
def collapse(i,field):
    """Separate mobile base fines from the stronger slabs above them."""
    if i<4:return field
    high=i==5
    prior=np.load(out/'field-3.npz')
    limit=prior['loss']
    x=field['loss'];e=field['exposed']
    def blur(a,r):
        return cv2.GaussianBlur(a,(0,0),r)
    def coarse(a,r):
        return cv2.resize(blur(cv2.resize(a,(W//5,H//5),interpolation=cv2.INTER_AREA),r/5),(W,H),interpolation=cv2.INTER_CUBIC)
    def footprint(r):
        return cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1))
    # Loose grains fill narrow unsupported slots. Do not let isolated peaks
    # in the moisture field create deep, needle-like vertical holes.
    weak=coarse(e,8)
    fail=(weak>(.33 if high else .23)).astype('uint8')
    fail=cv2.morphologyEx(fail,cv2.MORPH_CLOSE,footprint(13))
    fail=cv2.morphologyEx(fail,cv2.MORPH_OPEN,footprint(10))
    bank=coarse(fail.astype('f'),11)
    gravel=field['height']+x
    mineral=gravel-np.minimum(.35*blur(gravel,2.6),gravel*.28)
    # Two scales of edge erosion. A fallen slab settles only part of the
    # support depth. Empty patches expose the rough weathered base.
    outline=blur(fail.astype('f'),3.15)
    missing=np.clip(.65*outline+.35*bank,0,1)
    floor=coarse(x,33)
    scour=coarse(x,17)
    base=missing*((.038 if high else .022)+.49*floor+.24*scour)
    exposed=smooth(missing*1.68)
    joint=np.maximum(0,x-.39*blur(x,4)-.17*floor)
    # Some blocks remain bonded at one edge. Arrested fractures and
    # uneven binder strength interrupt the surviving ridges.
    fatigue=np.clip(.14+6.1*floor+38*coarse(mineral,12),.12,.9) if high else .5
    joint=np.clip(joint,0,.03)*fatigue*(1-exposed)
    if high:
        joint*=np.clip(.6+coarse(field['albedo']-.74,39)*3.8,.25,1.)
    loose=exposed*(np.clip(mineral*3.25,-.007,.007)+.085*(blur(x,3)-scour))
    loss=np.maximum(limit,base+.14*floor+joint-loose)
    if high:
        mid=np.load(out/'regraded-4.npy',mmap_mode='r')
        loss=np.maximum(mid,loss)
    else:np.save(out/'regraded-4.npy',loss)
    tone=field['albedo']
    exposed_tone=.69+.36*blur(tone,2)+np.clip(46*mineral,-.26,.31)
    tone=np.maximum(.19,tone*(.73 if high else .93)+(.25 if high else .035)-joint*6)
    tone=tone*(1-exposed)+exposed*exposed_tone
    return dict(height=gravel-loss,loss=loss,albedo=tone,exposed=exposed)
def form(i):
    z=np.load(out/'road.npz');a,p,f=z['a'],z['p'],z['f']
    field=collapse(i,np.load(out/f'field-{i}.npz'))
    s=p[:,0]+cx;d=-p[:,1]
    def sample(key):
        return map_coordinates(field[key],[d/pitch,(s-left)/pitch],order=1,mode='nearest')
    level=sample('height')
    fade=smooth((d-.005)/.032)
    p[:,2]+=fade*(level-p[:,2])
    a[:,1]=p[:,2]-.482
    exposed=sample('exposed'); tone=sample('albedo')
    rgb=tone[:,None]*np.stack([1+.17*exposed,1+.015*exposed,1-.165*exposed],axis=1)
    rgb=rgb*fade[:,None]+(1-fade[:,None])*a[:,8:11]
    origin,uv,t,ids,count=unwrap(a[:,:3],a[:,6:8],f,1)
    assert np.array_equal(origin[t],f)
    # Keep welded geometry and store only the face-corner texture split.
    loop=uv[t].astype('f')
    tri=p[f,:2];ab=tri[:,1]-tri[:,0];ac=tri[:,2]-tri[:,0]
    areas=(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])*.5
    assert areas.min()>0 and np.isfinite(loop).all()
    view=(abs(s-cx)<1.33)&(d>.06)&(d<2.13)
    use=view[f].all(1)
    loss=sample('loss')[f].mean(1)
    rec=dict(level=i,area=float(areas[use].sum()),damaged=float(areas[use&(loss>.01)].sum()),deep=float(areas[use&(loss>.04)].sum()),peak_mm=float(loss[use].max()*1000),triangles=len(f))
    print(rec,flush=True)
    (out/f'step-{i}.json').write_text(json.dumps(rec))
    write(f'step-{i}',p=p,f=f,uv=loop,rgb=rgb.astype('f'),exposed=exposed)
if __name__=='__main__':
    if 'fields' in sys.argv:prep();damage()
    else:
        for k in sys.argv[1:]:form(int(k))
