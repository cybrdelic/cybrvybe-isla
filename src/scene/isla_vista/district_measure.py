"""Reproducible contrast checks and repeated wall-clock measurements."""
from front_install import lab
import re,json
from pathlib import Path
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter
work=lab/'district'
def band(p,rect):
    lum=np.asarray(Image.open(p).crop(rect).convert('L'),float)
    return round(float((gaussian_filter(lum,1)-gaussian_filter(lum,5)).std()),3)
def measure():
    out={}
    for label,rect in [('Facade',(835,676,1075,765)),('Edge',(1040,700,1340,744))]:
        files=[work/f'baseline-{label}.png',work/f'filtered/new-{label}.png',work/f'new-{label}.png']
        out[label]=dict(rect=rect,contrast=[band(p,rect) for p in files])
    for log in [work/'baseline.log',work/'filtered/new.log',work/'new.log']:
        pairs=re.findall(r'OK shot .*?wall_ms=(\d+).*?-(\w+).png',log.read_text(errors='replace'))
        out[str(log.relative_to(work))]={k:int(ms) for ms,k in pairs if k in ['Edge','Gutter','Repeat','East','West','Facade','Opposite']}
    print(out)
    (work/'measurements.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':measure()
