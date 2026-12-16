"""Create periodic game banks from the three vehicle-specific workspace studies."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import periodogram


here=Path(__file__).resolve().parents[1]

sources=here.parent/'output'
output=here/'assets/audio/engines'

def signal(path):
 rate,x=wavfile.read(sources/path)
 assert rate==48000
 return x.reshape(len(x),-1).mean(axis=1,dtype=float)

def normalized(x):
 return (x-x.mean())/x.std()

def coherent(x,turn):
 # Follow the accumulated crank angle instead of cutting a loop at a pair of zero crossings.
 begin=np.ceil(turn[0]);cycles=int(turn[-1]-begin)
 assert cycles>=3
 folded=np.interp(begin+np.arange(1024*cycles)/1024,turn,x).reshape(-1,1024)
 orders=np.fft.rfft(folded,axis=1)
 # Align on the firing order before averaging, rejecting road and water noise.
 correction=np.angle(orders[:,4])[:,None]/4
 return np.mean(orders*np.exp(-1j*correction*np.arange(513)),axis=0)

def rav():
 x=signal('rav4-engine/delivery/2AZ-FE-free-field.wav')
 out=[]
 for start,end,hz in [(.5,2.2,29.3),(6.25,6.85,89.5),(13.7,14.55,112.25)]:
  s=normalized(x[round(start*48000):round(end*48000)])
  time=np.arange(len(s))/48000
  # Track the second crank order (four events per 720 degrees).
  f,p=periodogram(s,48000,window='hann',nfft=262144)
  ok=np.flatnonzero(abs(f-hz)<2)
  peak=f[ok[np.argmax(p[ok])]]
  out.append(coherent(s,time*peak/4))
 return out

def jeep():
 x=signal('willys-mb/Drive/Willys-run.wav')
 t,theta=np.loadtxt(sources/'willys-mb/Drive/drive.csv',delimiter=',',skiprows=1,usecols=[0,5]).T
 turn=np.interp(np.arange(len(x))/48000,t,theta/(4*np.pi))
 return [coherent(x[a:b],turn[a:b]) for a,b in [(0,35000),(480000,510000),(190000,243000)]]

def six(rpm,load):
 # Deterministic part of output/supra/sound7.py, evaluated at the collector.
 theta=np.arange(1024)*4*np.pi/1024
 y=.26*np.sin(theta*3)+.12*np.sin(theta*6)+.065*np.sin(theta*9)
 for i,length in enumerate([.66,.54,.42,.43,.55,.68]):
  a=(theta+i*4*np.pi/6-.08-rpm*2*np.pi/60*length/510)%(4*np.pi)
  b=(a-2.28)%(4*np.pi)
  y+=np.exp(-5*a)*np.sin(13*a)*.6+np.exp(-2.8*b)*(.9*np.sin(7*b)+.43*np.sin(18*b))*(.7+.56*load)
 return np.fft.rfft(y)

def bake(name,orders):
 bank=[]
 k=np.arange(513)
 for j,rpm in enumerate((900,3000,6000)):
  for load in (0,1):
   spec=six(rpm,load) if orders is None else orders[j].copy()
   spec[0]=0
   # Coherent phase across rev and throttle crossfades, even for different source takes.
   if orders is not None:
    spec=np.abs(spec)*np.exp(1j*np.angle(orders[1]))
    spec[k%4!=0]*=.34
   hz=k*rpm/120
   spec*=(1+load*.82*hz/(hz+240))/(1+(hz/3600)**4)/(1+(k/72)**6)
   spec[k>146]=0
   bank.append(normalized(np.fft.irfft(spec))*(.64+.36*load))
 a=np.array(bank)
 assert np.isfinite(a).all()
 levels=np.rint(a*28000/abs(a).max()).astype('<i2')
 sig=levels.astype(float)/32768
 for row in sig:
  d=np.diff(row,append=row[0])
  assert abs(d[-1])<=max(abs(d[:-1]))*1.1
  assert abs(row.mean())<1e-5
 for i in range(4):
  assert np.std((sig[i]+sig[i+2])*.5)>.50*min(np.std(sig[i]),np.std(sig[i+2]))
 print(name,'peak order',np.argmax(abs(np.fft.rfft(a)),axis=1),'peak',round(abs(sig).max(),3),'seam',round(abs(sig[:,0]-sig[:,-1]).max(),4),'rms',np.round(sig.std(axis=1),3))
 return b'IVA1'+levels.tobytes()

if __name__=='__main__':
 import sys
 result={n:bake(n,o) for n,o in [('supra',None),('rav4',rav()),('willys',jeep())]}
 if '--apply' in sys.argv:
  for name,data in result.items():
   path=output/(name+'.iva')
   path.with_suffix('.tmp').write_bytes(data)
   path.with_suffix('.tmp').replace(path)

