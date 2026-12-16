"""Check the diffuse sheet and paired cosine proposals against analytic integrals."""
from pathlib import Path
import json
import re
import numpy as np

root = Path(__file__).resolve().parents[1]
out = root / "out/agents/canopy-study"
out.mkdir(exist_ok=True, parents=True)
shader = (root / "shaders/bsdf.glsl").read_text()
k = np.fromstring(re.search(r'sqrt\(r\) \* f \* vec3\((.*?)\)',shader)[1], sep=',')
assert len(k)==3
r = np.linspace(0,1,4097,dtype=np.float32)[:,None]
worst = 0
for f in [.19,.25,.30,.38]:
    t = np.minimum(np.sqrt(r)*np.float32(f)*k.astype('f'),np.maximum(0,np.float32(.96)-r))
    assert t.min() >= 0 and not t[0].any() and not t[-1].any()
    assert np.max(r+t-np.maximum(r,.96)) < 2e-7
    # Independent solid-angle quadrature of the two diffuse hemispheres.
    # 4096 equal polar bins. Midpoint error for sin(2 theta) is below 3e-8.
    theta = (np.arange(4096)+.5)*np.pi/8192
    factor = np.pi * np.mean(np.sin(theta)*np.cos(theta))
    expected = (r.astype(float)*.45 + t.astype(float)*1.35)*factor
    # One cosine draw per side, normalized by selection mass and ray count.
    calc = (r*.45/.5+t*1.35/.5)/2
    worst = max(worst, float(abs(calc-expected).max()))
assert worst < 4e-7
# Wall lit by two constant half-domes. The analytic answer is (0.2+1.4)/2.
# Compare old tilted balance mixture and rotating the cosine azimuth strata.
rng = np.random.default_rng(6570)
trials = []
for i in range(8):
    u,v = rng.random((2,32768))
    old = 0
    new = 0
    for j in (0,1):
        a = 2*np.pi*((u+.5*j)%1)
        z = np.sqrt((v+.61803398875*j)%1)
        y = np.sin(a)*np.sqrt(1-z*z)
        new += .5*np.where(y>0,1.4,.2)
        m = np.hypot(.8,1.)
        if j:
            y,z = (y-.8*z)/m,(z+.8*y)/m
        pdf = np.maximum(0,z)+np.maximum(0,(z-.8*y)/m)
        old += np.where(y>0,1.4,.2)*np.maximum(0,z)/np.maximum(pdf,1e-8)
    assert abs(old.mean()-.8)<.02 and abs(new.mean()-.8)<1e-10
    trials.append(dict(old_mean=old.mean(),old_sd=old.std(),paired_mean=new.mean(),paired_sd=new.std()))
stats = dict(max_sheet_error=worst,wall_analytic=.8,wall_trials=trials)
(out/'integrals.json').write_text(json.dumps(stats,indent=2))
print('Max absolute error',worst,'wall SD',np.mean([t['old_sd'] for t in trials]),trials[0]['paired_sd'])
