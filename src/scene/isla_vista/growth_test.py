"""Independent equilibrium checks in the regime where closed forms apply."""
from growth import *
# Small-deflection cantilever under q(x) = q0 * (1 - (x/L)^2).
# Unit load integration: integral_0^1 (1-t^2)*t^2*(3-t)/6 dt = 19/360.
L=np.array([1.]);start=np.zeros((1,3));a=np.zeros(1)
def run(N,grav):
 return rod(L,start,a,a,100.*L,L,0.*L,0,grav,N=N,taper=0.)[0][0,-1]
exact=19/360/100
errors=[]
for n in [18,36,72]:
 p=run(n,1)
 errors.append(abs(-p[2]/exact-1))
assert np.linalg.norm(run(36,0)-[1,0,0])<1e-10
assert errors[1]<.003 and errors[-1]<errors[0],errors
k=np.arange(size)
p=np.cos(np.pi*7*(k+.5)/size)[:,None]+np.zeros((size,size))
analytic=p/(1+(.046*7*np.pi/(size*dx))**2)
# Second-order discretization at 19 samples per wavelength.
err=abs(equilibrium(p)-analytic).max()
assert err<.003
m=np.load(lab/'tree70.npz')
for j in [70,71,72,73]:
 q=np.load(lab/f'tree{j}.npz')
 assert np.all(np.diff(q['events'][:,2])>0)
 assert np.all(q['shed'][q['shed']>=0]>q['events'][q['shed']>=0,0])
 assert q['error']<.0002
 for t in ['grass','history','root','lift','lines']:assert np.isfinite(q[t]).all()
wind=np.load(lab/'wind.npz')
dy=wind['lines'][:,-1]-m['lines'][:,-1]
assert dy.mean(axis=0)[0]>0
check=dict(cantileverRelativeErrors=errors,soilMaxAbsError=err,windMeanDeltaM=dy.mean(axis=0).tolist())
print(check)
(lab/'checks.json').write_text(json.dumps(check,indent=1))
