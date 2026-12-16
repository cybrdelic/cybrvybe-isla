"""SI units. Quasi-static plate on compressible base and soil springs.
One block of equivalent wheel passages per load step. All constants are study
assumptions. No measurement of the pavement section at 6570 is available.
"""
from pathlib import Path
import os,sys,time,json
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy.ndimage import gaussian_filter as blur,map_coordinates
from scipy.fft import dstn,idstn
import cv2
cv2.setNumThreads(2)
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
engine=here.parents[3]
lab=engine/'renders/6570/growth'
source=lab/'pavement-life'
out=lab/'pavement-lab'
out.mkdir(exist_ok=True)
from wheel_paths import wheel
from road_failure import profile
def sat(x):return np.clip(x,0,1)
def interp(a,x,y,x0,y0,step):
    return map_coordinates(a,[(y-y0)/step,(x-x0)/step],order=1,mode='nearest')
def random_field(rng,shape,radius):
    a=blur(rng.normal(size=shape),radius,mode='reflect')
    return (a-a.mean())/a.std()
class Course:
    def __init__(self,seed=6570,traffic=1.,rain=1.,dx=.05):
        self.rng=np.random.default_rng(seed)
        self.traffic=traffic;self.rain=rain;self.dx=dx
        self.x0=-3.2;self.y0=-.75
        self.y,self.x=np.meshgrid(np.arange(self.y0,4.21,dx),np.arange(self.x0,3.21,dx),indexing='ij')
        x,y=self.x,self.y
        ny,nx=x.shape
        self.shape=x.shape
        def line(n):return sp.diags([-1.,2.,-1.],[-1,0,1],(n,n))/dx**2
        self.lap=sp.kronsum(line(nx),line(ny)).tocsc()
        random=lambda scale:random_field(self.rng,x.shape,scale/dx)
        self.thick=np.clip(.065+.004*random(.37)+.002*random(.088),.052,.079)
        self.soil=np.clip(83e6+16e6*random(.53),42e6,142e6)
        self.density=sat(.72+.103*random(.32)+.086*random(.09))
        self.grade=.012*y+.0015*random(.56)
        self.passes=wheel(x+9.9,y)
        self.lane=sat(.74*self.passes+.26*blur(self.passes,.32/dx))
        self.rut=np.zeros_like(x);self.fatigue=self.rut.copy();self.water=self.rut.copy()
        self.stripped=self.rut.copy();self.wear=self.rut.copy()
        self.ax=self.rut.copy();self.ay=self.rut.copy()
        self.flux=self.rut.copy()
        self.step=0
    def get(self,a,x,y):return interp(a,x,y,self.x0,self.y0,self.dx)
    def hydro(self,opening,rain):
        # Reservoirs are in metres of water. Downhill routing uses the rutted grade.
        surface=self.grade-self.rut
        rain=rain*self.rain
        film=np.full_like(self.x,rain)
        seepage=np.zeros_like(film)
        for _ in range(12):
            intake=film*sat(.002+.009*(1-self.density)+.49*opening)
            seepage+=intake;film-=intake
            level=surface+film
            across=np.maximum((level-np.roll(level,1,axis=0))*.32,0)
            outflow=np.minimum(film,across)
            outflow[0]=film[0]
            film+=np.roll(outflow,-1,axis=0)-outflow
            film[-1]-=outflow[0]
        # Lateral drainage and evaporation between load blocks.
        self.flux=seepage
        self.water=sat(blur(self.water*.74+seepage/.013,.043/self.dx))
    def matrix(self,D,K):
        return splu((self.lap@sp.diags(D.ravel())@self.lap+sp.diags(K.ravel())).tocsc())
    def advance(self,opening,missing):
        n=self.step
        x,y=self.x,self.y
        temp=[21,33,39,25,14,12,23,37][n%8]
        self.hydro(opening,[.007,.001,0,.004,.016,.026,.005,0][n%8])
        # Short-time modulus plus a relaxing branch during tire dwell.
        dwell=.18/9
        relaxation=.042*np.exp(-.081*(temp-20))
        modulus=(.65+3.9*np.exp(-dwell/relaxation))*1e9
        E=modulus*(.68+.46*self.density)*(1-.64*self.stripped)
        D=E*self.thick**3/(12*(1-.34**2))
        D*=np.clip(1-.38*sat(self.fatigue)-.49*opening-.94*missing,.035,1)
        granular=165e6*(1-.57*self.water)
        support=self.soil*(1-.67*self.water)
        K=1/(.165/granular+1/support)
        solver=self.matrix(D,K)
        p=530e3;load=[8900.,15500.,11200.,16700.][n%4]
        rad=np.sqrt(load/(np.pi*p))
        # Sample a tire moving longitudinally at multiple lateral offsets.
        # Cyclic range is the peak across contact positions, not their sum.
        dmg=np.zeros_like(x);orient=np.zeros_like(x,dtype=complex);strain=np.zeros_like(x)
        force_error=0
        for line in [.52,1.00,1.36,1.70,2.04,2.38,2.95]:
            centers=np.arange(-2.55,2.66,.195)+self.rng.uniform(-.095,.095)
            cx=centers[None,None,:]
            cy=line+self.rng.normal(0,.056)+self.rng.normal(0,.03)*cx
            rho=np.hypot(x[:,:,None]-cx,y[:,:,None]-cy)
            patch=sat(.5+(rad-rho)/self.dx).reshape(x.size,-1)
            patch*=load/(self.dx**2*patch.sum(0))
            force_error=max(force_error,float(np.max(abs(patch.sum(0)*self.dx**2-load))))
            w=solver.solve(patch).reshape(*x.shape,-1)
            gx=np.gradient(w,self.dx,axis=1);gy=np.gradient(w,self.dx,axis=0)
            xx=np.gradient(gx,self.dx,axis=1);yy=np.gradient(gy,self.dx,axis=0)
            xy=np.gradient(gx,self.dx,axis=0)
            direction=(yy-xx)-2j*xy
            tensile=np.maximum((abs(direction)-xx-yy)*.25*self.thick[:,:,None],0)
            idx=tensile.argmax(2)[:,:,None]
            eps=np.take_along_axis(tensile,idx,2)[:,:,0]
            axis=np.take_along_axis(direction,idx,2)[:,:,0]
            # Lower-frequency turning and parking traffic outside the through track.
            lane=self.get(self.lane,x,np.full_like(x,line))+.105*(line<1.1)
            # Miner-style cumulative damage with a trial strain-life curve.
            fraction=lane*(eps/.00038)**3.65
            dmg+=fraction
            orient+=fraction*axis/np.maximum(abs(axis),1e-15)
            strain+=lane*w.max(2)*K/granular
        count=4200*self.traffic
        self.ax+=orient.real*count;self.ay+=orient.imag*count
        # The linear plate approximation is invalid after the layer breaks.
        # Limit transfer to one fatigue life per block, saturate fracture drive
        # and never keep adding intact strain to a vanished structural layer.
        increment=count*dmg/210000*(1+.53*(1-self.density)+.89*self.water)
        self.fatigue=np.minimum(8.,self.fatigue+sat(increment)*(1-sat(missing)))
        self.wear+=count*(self.lane+.075*sat(y/.4))*(p/550e3)**1.4/97000
        self.stripped=sat(self.stripped+count/17000*self.water*self.lane*(.24+opening))
        self.rut+=.165*strain*count*.00065*(1+.78*self.water)*np.exp(.024*(temp-20))*np.exp(-self.rut/.0065)
        assert force_error<1e-6
        self.step+=1
    def check(self):
        # Independent exact discrete solution in the sine basis, uniform plate.
        m,n=self.shape;D=79000.;K=73e6
        rhs=np.exp(-((self.x/.09)**2+((self.y-1.8)/.09)**2))*460000
        solved=self.matrix(np.full(self.shape,D),np.full(self.shape,K)).solve(rhs.ravel()).reshape(self.shape)
        eig=lambda n:4*np.sin(np.pi*np.arange(1,n+1)/(2*(n+1)))**2/self.dx**2
        ref=idstn(dstn(rhs,type=1)/(D*(eig(m)[:,None]+eig(n)[None,:])**2+K),type=1)
        err=float(np.max(abs(ref-solved))/ref.max())
        assert err<1e-8
        return err
if __name__=='__main__':
    c=Course();print(engine,c.check())
    t=time.perf_counter();zero=np.zeros_like(c.x)
    for i in range(32):
        c.advance(zero,zero)
        if c.step in (1,4,8,12,16,24,32):
            use=(abs(c.x)<1.45)&(c.y>.05)&(c.y<2.2)
            print(c.step,np.percentile(c.fatigue[use],[5,25,50,75,95,100]).round(3),c.rut[use].max(),time.perf_counter()-t,flush=True)
