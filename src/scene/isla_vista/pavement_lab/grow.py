"""Fracture tips, edge damage and irreversible fragment removal."""
from model import *
from numba import njit
from scipy.ndimage import maximum_filter
pitch=.002
left=-2.08
H,W=1460,2080
def up(c,z):
    return cv2.remap(z.astype('f'),MX(c),MY(c),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
from functools import lru_cache
@lru_cache(2)
def MX(c):return np.tile(((left+np.arange(W)*pitch-c.x0)/c.dx).astype('f'),(H,1))
@lru_cache(2)
def MY(c):return np.tile(((np.arange(H)*pitch-c.y0)/c.dx).astype('f')[:,None],(1,W))
def back(c,arr):
    a=cv2.blur(arr.astype('f'),(round(c.dx/pitch),)*2)
    return interp(a,c.x,c.y,left,0,pitch)
@njit(cache=True)
def step(x,y,a,dx,dy,drive,stone,trace,missing,age):
    # Candidate 8 mm increments. Favor tensile opening perpendicular to
    # the crack, with inertia and resistance integrated along each candidate.
    best=-1e5;heading=a
    for k in range(-6,7):
        b=a+k*.123
        q=0.;xx=0;yy=0
        for i in range(1,6):
            xx=round(x+i*np.cos(b));yy=round(y+i*np.sin(b))
            q+=min(2.,drive[yy,xx])-.57*stone[yy,xx]
        merit=q/5-.67*(a-b)**2-.155*(np.cos(2*b)*dx[yy,xx]+np.sin(2*b)*dy[yy,xx])
        if merit>best:best=merit;heading=b
    done=False
    for j in range(10):
        xx=round(x+j*.5*np.cos(heading));yy=round(y+j*.5*np.sin(heading))
        if missing[yy,xx] or (j>3 and trace[yy,xx]>0 and trace[yy,xx]<age):
            done=True;break
    return xx,yy,heading,done
def stonegrid(seed):
    name=out/'mix-profile.npy'
    if not name.exists():
        z=np.empty((H,W),'f')
        for y in range(0,H,90):
            x,t=np.meshgrid(left+np.arange(W)*pitch+9.90,np.arange(y,min(y+90,H))*pitch)
            z[y:y+len(x)]=profile(x,t)
        np.save(name,z)
    rng=np.random.default_rng(seed)
    return np.load(name)+rng.normal(0,.085,(H,W)).astype('f')
class Fracture:
    def __init__(self,c,seed,lock=False):
        self.c=c;self.rng=np.random.default_rng(seed+559);self.lock=lock
        self.rock=stonegrid(seed)
        self.trace=np.zeros((H,W),'uint8')
        self.gone=np.zeros_like(self.trace)
        self.ravel=np.zeros((H,W),'f');self.erosion=self.ravel.copy()
        self.aperture=self.ravel.copy()
        self.opening=np.zeros_like(c.x);self.missing=self.opening.copy()
        self.tips=[];self.parts=[]
        self.trial=random_field(self.rng,c.shape,.065/c.dx)
    def grow(self):
        c=self.c;rng=self.rng;age=c.step
        amp=np.hypot(c.ax,c.ay)+1e-14
        strain=c.fatigue/(.84+.34*c.density)
        bulk=strain*np.clip(1+.23*self.trial,.35,1.64)
        # A peak can nucleate only once it crosses the strain-life threshold.
        if np.max(bulk)<.99 and not self.tips:return
        drive=up(c,bulk)
        nx,ny=up(c,c.ax/amp),up(c,c.ay/amp)
        dist=cv2.distanceTransform((self.trace==0).astype('uint8'),cv2.DIST_L2,3)
        free=interp(dist,c.x,c.y,left,0,pitch)
        spacing=np.clip(.24/np.sqrt(bulk+.01),.073,.28)
        candidates=(bulk>1)&(free*pitch>spacing)&(c.y>.11)&(c.y<2.83)&(abs(c.x)<1.98)&(self.missing<.1)
        score=bulk*rng.uniform(.64,1.2,bulk.shape)*candidates
        peaks=np.argwhere(candidates&(score==maximum_filter(score,3)))
        added=[]
        for k in sorted(peaks,key=lambda k:-score[tuple(k)])[:32]:
            sy,sx=c.y[tuple(k)],c.x[tuple(k)]
            if any(np.hypot(sy-y,sx-x)<spacing[tuple(k)] for x,y in added):continue
            added.append((sx,sy))
            theta=.5*np.arctan2(c.ay[tuple(k)],c.ax[tuple(k)])+np.pi/2+rng.normal(0,.22)
            for b in (theta,theta+np.pi):self.tips.append((round((sx-left)/pitch),round(sy/pitch),b,0))
        active=[]
        for x,y,a,L in self.tips:
            if self.gone[y,x]:continue
            done=False
            for j in range(min(27,int(6+7*drive[y,x]))):
                if min(x,y,W-x,H-y)<11 or self.gone[y,x]:done=True;break
                # Local stress intensification falls off as a tip leaves the wheel band.
                if drive[y,x]*(1+.84*min(1,L/12))<.59:break
                u,v,b,done=step(x,y,a,nx,ny,drive,self.rock,self.trace,self.gone,age)
                cv2.line(self.trace,(x,y),(u,v),int(age),1)
                L+=1
                if done:break
                if L>6 and rng.random()<.028*min(1.5,drive[y,x]) and len(active)<650:
                    active.append((x,y,b+rng.choice([-1,1])*rng.uniform(.83,1.57),0))
                x,y,a=u,v,b
                if L>104:done=True;break
            if not done and len(active)<880:active.append((x,y,a,L))
        self.tips=active
        # Propagate only existing openings into the next moisture solve.
        split=self.trace>0
        self.aperture[split]+=pitch*c.traffic*(.21+.30*sat(drive[split]*.43)+.36*up(c,c.water)[split])
        dist,ids=cv2.distanceTransformWithLabels((~split).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        width=np.r_[np.float32(0),self.aperture[split]][ids]
        self.ravel=np.maximum(self.ravel,sat(1-dist*pitch/(.003+width*1.4))*np.minimum(1,width/.009))
        self.opening=sat(back(c,self.ravel)*4.3)
        # A through crack must surround a piece before it can be carried off.
        # Only existing, open edges participate. No future connectivity.
        through=(self.aperture>.00145).astype('uint8')
        through=cv2.dilate(through,np.ones((3,3),'uint8'))
        n,ids,stats,centers=cv2.connectedComponentsWithStats(1-(through|self.gone),connectivity=4)
        if not self.lock and c.traffic:
            for k in range(1,n):
                x,y,w,h,num=stats[k]
                if x==0 or y==0 or x+w==W or y+h==H or num<12:continue
                area=num*pitch*pitch
                sl=np.s_[y:y+h,x:x+w]
                part=ids[sl]==k
                u,v=centers[k];ix=round((u*pitch+left-c.x0)/c.dx);iy=round((v*pitch-c.y0)/c.dx)
                weak=c.stripped[iy,ix]+c.water[iy,ix]*.64
                support=c.soil[iy,ix]/83e6*(1-.67*c.water[iy,ix])
                drag=2300*(.11+c.lane[iy,ix])*c.traffic*min(1,area/.011)
                resistance=area*610000*support/(1+.39*bulk[iy,ix]+3.5*weak)
                if drag<=resistance:continue
                self.parts.append([int(age),float(u*pitch+left),float(v*pitch),float(area)])
                self.gone[sl][part]=1
            # Erode unsupported cut margins only next to a previously released piece.
            if self.gone.any():
                distance=cv2.distanceTransform(1-self.gone,cv2.DIST_L2,3)
                reach=(.65+.48*sat(drive*.38)+.51*up(c,c.water)-.41*self.rock)
                self.gone[(distance<=reach)&(self.ravel>.16)]=1
                self.missing=back(c,self.gone)
                shear=up(c,(.08+c.lane)*(.32+c.water+sat(8*c.flux)))
                self.erosion+=self.gone*np.minimum(.004,c.traffic*.006*shear)
        assert not self.lock or not self.gone.any()
    def save(self,name):
        c=self.c
        np.savez(out/(name+'.npz'),gone=self.gone,aperture=self.aperture,ravel=self.ravel,erosion=self.erosion,thick=c.thick,wear=c.wear,water=c.water,rut=c.rut,density=c.density,grade=c.grade,fatigue=c.fatigue,step=c.step,dx=c.dx,x0=c.x0,y0=c.y0,parts=np.asarray(self.parts))
def run(name='main',seed=6570,traffic=1,rain=1,lock=False,dx=.05,steps=26,save=True):
    t=time.perf_counter()
    c=Course(seed,traffic,rain,dx)
    err=c.check();f=Fracture(c,seed,lock)
    mask=np.s_[30:1065,375:1705]
    log=[]
    for i in range(steps+1):
        if i:c.advance(f.opening,f.missing);f.grow()
        loss=f.gone[mask].mean()
        row=dict(i=i,open=round(float(np.count_nonzero(f.trace[mask])*pitch),3),removed=round(float(loss),5),parts=len(f.parts),rut_mm=round(1000*float(c.rut.max()),2),eroded_mm=round(1000*float(f.erosion.max()),2),peak=round(float(c.fatigue.max()),2))
        log.append(row)
        if i<10 or i%3==0 or i==steps:print(name,row,flush=True)
        if save and (i<=12 or i%2==0 or i==steps):f.save(f'{name}-{i}')
    if traffic==0:assert log[-1]['open']==log[-1]['removed']==log[-1]['rut_mm']==0
    if lock:assert log[-1]['removed']==log[-1]['eroded_mm']==0
    assert np.all(np.diff([r['removed'] for r in log])>=0)
    rec=dict(seed=seed,traffic=traffic,rain=rain,lock=lock,dx=dx,solverError=err,seconds=time.perf_counter()-t,history=log)
    (out/(name+'.json')).write_text(json.dumps(rec,indent=2))
    MX.cache_clear();MY.cache_clear()
if __name__=='__main__':run(steps=int(sys.argv[1]) if len(sys.argv)>1 else 26)
