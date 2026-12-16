"""Del Playa ground coordinates. A single varying longitudinal field, with
individual failure regions constrained by the actual aggregate and wheel history."""
from avenue_plan import *
from avenue_shots import bend
import os
# u along curved road, v from the concrete. Far side uses reflected v.
S=np.arange(-153,198,.05)
offset=np.array([bend(x) for x in S])
def cross(s):return np.interp(s,S,offset)
width=7.615
# Values are joint, settlement, heave, ravel, ruts, cross split, fatigue, loss.
# Use keyed locations to make the eight mechanisms easy to find in context.
targets=[
(-130,1,[.42,.62,0,.6,.64,.95,.8,.53]),
(-108,0,[.91,.51,0,.65,.5,.2,.38,.25]),
(-60,1,[.37,.49,0,1,.23,0,.44,0]),
(-32,0,[1,.40,0,.53,.21,.44,.31,0]),
(-13,0,[.17,.23,0,.31,.73,0,1,.13]),
(9.9,0,[.78,.57,0,.66,.50,.59,.94,1]),
(42,0,[.83,1,0,.75,.49,0,.56,.46]),
(64,1,[.36,.04,1,.36,.45,0,.33,0]),
(82,0,[.33,.34,0,.33,1,.15,.69,.4]),
(109,0,[.31,.46,0,.47,.35,1,.22,0]),
(128,1,[.9,.65,0,.63,.8,.48,.79,.84]),
(160,1,[.6,.48,.32,.57,.52,.88,.65,.28]),
(176,0,[.93,.82,0,.84,.64,.76,1,.84])]
def field_file(index):return work/f'site{index}.npz'
def build_sites():
    samples=[]
    for j in range(3):
        _,p,f=read(2973,j)
        ok=(p[:,0]>-153)&(p[:,0]<198)&(p[:,1]>-1.5)&(p[:,1]<21)
        samples.append(p[ok].astype('f'))
    p=np.concatenate(samples)
    along=p[:,0];across=p[:,1]-cross(along)
    for i,(station,other,vec) in enumerate(targets):
        start=time.perf_counter()
        d=width-across if other else across
        m=(abs(along-station)<1.94)&(d>-.1)&(d<2.86)
        # Evaluate the native model once on both the survey points (for
        # ponding/support) and the regular 5 mm sample points (for transfer).
        xx,dd=np.meshgrid(np.arange(-380,381,dtype='f')*.005,np.arange(555,dtype='f')*.005)
        q=np.c_[along[m]-station,-d[m],p[m,2]+.482].astype('f')
        # A neutral plane must not flatten measured drainage depressions.
        pts=np.vstack((np.c_[xx.ravel(),-dd.ravel(),xx.ravel()*0+.011],q)).astype('f')
        data=channels(pts,6570 if station==9.9 else 37610+i*103,station)
        pts[:,2]=0
        src=dict(p=pts,f=None,uv=None,rgb=np.ones((len(pts),3),'f'))
        mesh=evaluate(src,data,dict(zip(names,vec)))
        def plane(v):return v[:xx.size].reshape(xx.shape)
        h=plane(mesh['p'][:,2])
        dark=plane(1-mesh['rgb'][:,0])
        np.savez(field_file(i),height=h,shade=dark)
        print(i,station,len(q),np.round([1000*h.min(),1000*h.max(),dark.max(),time.perf_counter()-start],3),flush=True)
        del data,mesh,pts
if __name__=='__main__':build_sites()
