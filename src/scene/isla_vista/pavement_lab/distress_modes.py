"""Independent weathering channels on the real Del Playa road, measured in metres.
No writes to the installed scene. Intensity is additional damage, not age."""
import argparse,sys,json,time,hashlib
from pathlib import Path
import numpy as np,cv2
from scipy.ndimage import map_coordinates,gaussian_filter
from skimage.graph import route_through_array
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from wheel_paths import wheel
from road_failure import profile
lab=here.parents[3]/'renders/6570/growth'
base=lab/'pavement-life/baseline.npz'
out=lab/'road-modes'
names=['joint','settle','heave','ravel','rut','transverse','fatigue','potholes']
cv2.setNumThreads(2)
def sat(x):return np.clip(x,0,1)
def ramp(a):a=sat(a);return a*a*(3-2*a)
def blur(a,s):return cv2.GaussianBlur(a,(0,0),s)
def channels(p,seed=6570,station=9.90):
    rng=np.random.default_rng(seed)
    dx=.0025
    H,W=1110,1520
    yy,xx=np.mgrid[:H,:W].astype('f')
    x=(xx-W//2)*dx;d=yy*dx
    def soil(span):
        h,w=max(3,round(H*dx/span)),max(3,round(W*dx/span))
        return cv2.resize(rng.normal(size=(h,w)).astype('f'),(W,H),interpolation=cv2.INTER_CUBIC)
    fine,chip,basefield,coarse=map(soil,[.005,.019,.093,.31])
    # Preserve the asphalt/gutter contact line and the boundaries of the patch.
    boundary=ramp((1.87-abs(x))/.27)*ramp((2.75-d)/.25)*ramp(d/.007)
    uv=np.array([-p[:,1]/dx,p[:,0]/dx+W//2])
    def pull(a):return map_coordinates(a,uv,order=1,mode='constant').astype('f')
    rock=profile(x+station,d).astype('f')
    load=wheel(x+station,d)
    # Reconstruct existing depressions. Disallow new deep damage through
    # the exposed floor of the prior pothole.
    xi,yi=np.rint(uv[::-1]).astype('i')
    ok=(xi>=0)&(xi<W)&(yi>=0)&(yi<H)
    raw=np.full((H,W),.1,'f')
    np.minimum.at(raw,(yi[ok],xi[ok]),p[ok,2])
    dep=cv2.erode(raw,np.ones((5,5),'u1'))
    dep=np.where(dep>.05,0,dep)
    exposed=ramp((-dep-.014)/.012)
    old=blur(ramp((-dep-.004)/.006),3)
    keep=1-blur(exposed,5)
    # Low areas along the asphalt side of the joint collect runoff.
    line=blur(dep[4:29].mean(0)[None,:],19)[0]
    pond=np.minimum(np.maximum.accumulate(line),np.maximum.accumulate(line[::-1])[::-1])-line
    water=sat(.27+pond[None,:]*270+.13*basefield+.19*coarse)
    support=sat(.36+.68*water+.18*coarse+.13*basefield)
    weakness=sat(.44+.21*basefield+.13*chip+.17*fine-.37*rock)
    resistance=np.clip(1.51+1.7*rock-.31*chip-.43*basefield-.36*old-.22*fine,.12,4)
    # Minimum-cost connected paths around the measured aggregate crowns.
    def crack(points,spread,force=1.,ends=True):
        for k,(a,b) in enumerate(zip(points,points[1:])):
            def pixel(q):
                return np.rint(np.clip([q[0]/dx+W//2,q[1]/dx],[2,2],[W-3,H-3])).astype(int)
            ax,ay=pixel(a);bx,by=pixel(b)
            l=max(0,min(ax,bx)-23);r=min(W,max(ax,bx)+24)
            u=max(0,min(ay,by)-23);v=min(H,max(ay,by)+24)
            Y,X=np.ogrid[u:v,l:r]
            diff=((X-ax)*(by-ay)-(Y-ay)*(bx-ax))/max(1,np.hypot(by-ay,bx-ax))
            pts,_=route_through_array(resistance[u:v,l:r]+(diff*dx/spread)**2,(ay-u,ax-l),(by-u,bx-l))
            j,i=np.array(pts).T;j+=u;i+=l
            t=(k+np.linspace(0,1,len(i)))/(len(points)-1)
            gain=np.minimum(1,7*np.minimum(t,1-t)) if ends else np.minimum(1,6*(1-t))
            np.maximum.at(traces,(j,i),force*gain)
    def fissures(breadth):
        dist,labels=cv2.distanceTransformWithLabels((traces==0).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        f=np.r_[np.float32(0),traces[traces>0]][labels]
        return f*np.exp(-(dist*dx/(breadth*(.57+.72*weakness+.20*f)))**2)
    data={}
    def channel(name,mm,shade):
        data[name]=np.array([pull(mm*boundary*keep)*.001,pull(shade*boundary*keep)],'f')
    traces=np.zeros_like(x)
    joint=.019+.020*water+.013*weakness
    seam=ramp((joint-d)/.021)*ramp(d/.015)*(.21+.79*support)
    for i in range(4):
        a=-1.52+i*.77+rng.uniform(-.12,.12)
        length=rng.uniform(.35,.83)
        seg=[(a+t*length,.014+np.sin(t*np.pi)*(.055+.079*water[18,int(a/dx+W//2)]+rng.normal(0,.014))) for t in np.linspace(0,1,7)]
        crack(seg,.018)
        crack([seg[3],(a+.61*length,.195),(a+.59*length,.29+rng.uniform(0,.19))],.022,.65,False)
    line=fissures(.0047)*(.48+.52*water)
    channel('joint',-11*seam-8*line-2*weakness*seam,.51*seam+.68*line)
    # Settlement and heave are independent boundary conditions. Heave
    # is a prescribed subsurface displacement, not a consequence of wetness.
    pocket=blur(support,18)*ramp((.65-d)/.44)*ramp(d/.135)
    channel('settle',-34*pocket**2-5*line*pocket,.20*pocket+.47*line*pocket)
    traces.fill(0)
    crest=.275+.061*coarse
    lift=np.exp(-((d-crest)/.174)**2)*ramp(d/.17)*ramp((1.03-abs(x-.07))/.65)
    crack([(s,.26+rng.normal(0,.036)) for s in np.linspace(-.8,.94,11)],.024)
    split=fissures(.004)*ramp(lift*2)
    channel('heave',37*lift-7*split,.58*split)
    # Ravel is distributed loss of individual bound grains. Cluster it
    # where material is weak, preserving a mixture of intact and bare areas.
    risk=sat(.09+.25*basefield+.31*coarse+.36*load+.63*pocket+.19*old)
    grain=ramp((weakness+.56*risk-.72)*3.8)*risk
    channel('ravel',-6.8*grain-1.7*risk,.45*grain-.13*risk)
    track=blur(load,10)
    trough=track**2*sat(.82+.26*coarse+.2*basefield)
    bank=np.maximum(0,blur(trough,52)-trough)
    channel('rut',-19*trough+10*bank,.21*trough)
    traces.fill(0)
    a=rng.uniform(-.52,.52)
    transverse=[(a+.113*q+rng.normal(0,.045),q) for q in np.linspace(.01,2.68,15)]
    crack(transverse,.025)
    for k in (2,5,9,11):
        sx,sy=transverse[k];direction=rng.choice([-1,1])
        crack([(sx,sy),(sx+direction*.139,sy-.06),(sx+direction*rng.uniform(.22,.53),sy-.21)],.021,.57,False)
    split=fissures(.0046)
    channel('transverse',-8*split,.72*split)
    # Reuse the meandering load band. Intersections and cross-links follow
    # weak paths and end at previous fractures. No repeated cell stamps.
    traces.fill(0)
    demand=sat(.54*load+.33*old+.17*basefield+.14*coarse+.17)
    def centre(t):
        k=int(t/dx+W/2)
        return (np.argmax(load[350:920,k])+350)*dx
    lines=[]
    for j in range(4):
        sites=np.linspace(-1.69+rng.uniform(0,.53),1.64-rng.uniform(0,.48),rng.integers(12,18))
        pts=[(s,centre(s)+(j-1.5)*.164+rng.normal(0,.037)) for s in sites]
        crack(pts,.027,rng.uniform(.61,1.01))
        if lines:
            prev=lines[-1]
            for pt in pts[1:-1]:
                if rng.random()<.27:continue
                target=min(prev,key=lambda b:abs(b[0]-pt[0]))
                mid=(np.array(pt)+target)*.5+rng.normal(0,.037,2)
                crack([pt,mid,target],.018,rng.uniform(.44,.92),False)
        lines.append(pts)
    net=fissures(.0039)*(.29+.71*demand)
    channel('fatigue',-8*net-1.9*grain*load,.77*net+.095*grain*load)
    # Find separate centers on weak, cracked, loaded areas. Accumulate
    # local erosion cost from each, giving a different front at every dose.
    from skimage.graph import MCP_Geometric
    stress=blur(net,13)*2+old*.4+.26*load+.20*coarse+.22*basefield
    valid=(load>.26)&(d>1.13)&(d<2.32)&(abs(x)<1.44)&(blur(exposed,25)<.02)
    score=np.where(valid,blur(stress,16),-10)
    arrive=np.full_like(x,10.)
    for k in range(6):
        j,i=np.unravel_index(np.argmax(score),score.shape)
        if score[j,i]<-1:break
        l=i-126;r=i+127;u=j-126;v=j+127
        sl=np.s_[u:v,l:r]
        cost=np.clip(.96-.47*old[sl]-.54*net[sl]-.28*basefield[sl]-.19*chip[sl]+.18*fine[sl],.19,2.1)
        arrival,_=MCP_Geometric(cost).find_costs([(126,126)])
        arrive[sl]=np.minimum(arrive[sl],.113*k+arrival*dx/rng.uniform(.11,.178))
        score[(x-x[j,i])**2+(d-d[j,i])**2<.43**2]=-10
    data['front']=pull(arrive+.024*fine+.025*chip)
    data['slope']=pull(sat(.49+.34*basefield+.19*coarse+.11*chip))
    data['mask']=pull(boundary*keep)
    data['grain']=pull(weakness)
    return data

def evaluate(source,data,levels):
    if set(levels)-set(names) or any(not 0<=v<=1 for v in levels.values()):raise ValueError(levels)
    z=source['p'][:,2]
    delta=np.zeros_like(z);shade=np.zeros_like(z)
    for key in names[:-1]:
        t=levels.get(key,0.)
        if t:
            h,c=data[key]
            m=ramp((t-.31*data['grain'])/.69) if key in ('joint','fatigue','transverse','ravel') else t
            if key=='heave':h=np.minimum(h,0)
            delta+=h*m;shade=np.maximum(shade,c*m)+np.minimum(shade,c*m)*.19
    t=levels.get('potholes',0.)
    if t:
        age=t-data['front']
        slope=data['slope']
        opening=ramp(age/(.05+.38*slope))*data['mask']
        loss=(.012+.024*ramp(age/.72)+.006*data['grain'])*opening
        # Detachment cuts the bound course. Preserve positive displacements
        # of the ground under it, even if a second mode is active.
        delta=np.minimum(delta,-loss)
        shade=shade*(1-opening)+opening*(.29-.36*slope-.15*data['grain'])
    delta+=levels.get('heave',0.)*np.maximum(data['heave'][0],0)
    # Existing exposed subbase cannot lose another course of asphalt.
    preserved=ramp((z+.032)/.012)
    delta*=preserved;shade*=preserved
    updated=source['p'].copy()
    updated[:,2]+=delta
    return dict(p=updated,f=source['f'],uv=source['uv'],rgb=source['rgb']*(1-np.clip(shade,-.3,.81))[:,None])

def prepare(seed):
    out.mkdir(exist_ok=True)
    path=out/f'channels-{seed}.npz'
    if not path.exists():
        started=time.perf_counter()
        a=channels(np.load(base)['p'],seed)
        np.savez(path,**a)
        print('Prepared',seed,round(time.perf_counter()-started,2),'s',flush=True)
    return dict(np.load(path))
def preset(k):
    if k=='original':return {}
    if k in names:return {k:1.}
    level={'light':.34,'mixed':.67,'heavy':1.,'other':1.}[k]
    return {a:level*b for a,b in zip(names,[1.,.76,0.,.89,.62,.75,1.,1.])}
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seed',type=int,default=6570)
    parser.add_argument('--levels',nargs='*',help='e.g. joint=.6 ravel=.4')
    args=parser.parse_args()
    data=prepare(args.seed)
    if args.levels is not None:
        levels={n:float(v) for n,v in (a.split('=') for a in args.levels)}
        result=evaluate(dict(np.load(base)),data,levels)
        np.savez(out/'custom.npz',**result)
        (out/'custom.json').write_text(json.dumps(dict(levels=levels,seed=args.seed)))

