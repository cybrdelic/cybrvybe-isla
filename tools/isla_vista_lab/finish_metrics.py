"""Check exact repeated phase, UV scale, and aperiodic grain response at old and new tile distances."""
import json,time
import numpy as np
from tooling import coords,scale,work
from finish_grade import maps,pitch
from scipy.ndimage import map_coordinates
report={}
for i,k in enumerate(scale):
    period=scale[k]
    rng=np.random.default_rng(234+i)
    s=rng.uniform(0,21,38000)
    d=rng.uniform(.12,.49 if k=='ochre' else 1.76,len(s))
    h=np.load(maps/(k+'-mm.npy'),mmap_mode='r')
    def prior(x):
        return map_coordinates(h,[d*2048/pitch-.5,x*2048/pitch-.5],order=1,mode='grid-wrap')
    samples={}
    for label,sample in [('earlier',prior),('new',lambda x:coords(k,x,d)[1])]:
        a=sample(s)
        corr={}
        for lag in [pitch,period,2*period,2*pitch]:
            corr[str(lag)]=round(float(np.corrcoef(a,sample(s+lag))[0,1]),5)
        if label=='earlier':assert corr[str(pitch)]>.9999
        else:assert max(map(abs,corr.values()))<.09
        samples[label]=corr
    report[k]=samples
    print(k,samples)
(work/'lag.json').write_text(json.dumps(report,indent=2))
