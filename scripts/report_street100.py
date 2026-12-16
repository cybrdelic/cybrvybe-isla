"""Verify measured intervals, exclusive leases and pass costs on the street route."""
from pathlib import Path
import collections
import hashlib
import json
import re
import statistics as st
import sys
from PIL import Image

root=Path(__file__).resolve().parents[1]
work=root/'out/street100'


def analyze(folder):
    data=json.loads((folder/'result.json').read_text())
    iso=data['isolation']
    assert iso['closed_desktop'] and len(iso['renderer_pids'])==1 and iso['checks']>1
    log=(folder/'game.log').read_text(errors='replace')
    assert '[ERROR' not in log and 'shutting down cleanly' in log and 'Captured current view' in log
    assert data['preset']==32 and not data['frame_gen_requested'] and not data['measurements']['generated_pairs']
    assert '742x556 -> 1280x960, Balanced, Transformer Preset E' in log
    assert '56798606 tris' in log and 'Loaded showcase 38' in log
    assert hashlib.sha256((folder/'frame.png').read_bytes()).hexdigest()==data['frame']
    with Image.open(folder/'frame.png') as im:
        assert im.size==(1280,960)
        im.thumbnail((896,672))
        im.convert('RGB').save(folder/'review.jpg',quality=94)
    rows=[]
    for line in (folder/'profile.txt').read_text().splitlines():
        t=collections.Counter()
        for item in line.split():
            key,val=item.split('=')
            if 'frame' in t:t['gpu']+=float(val)
            t[key]+=float(val)
        rows.append(t)
    assert len(rows)==data['frames']
    start=data['measurements']['warmup']
    samples=rows[start:]
    intervals=[r['frame'] for r in samples]
    assert all(r['NVIDIA_DLSS_RR']>0 and r['frame']>0 for r in samples)
    assert all(r['PathTrace_GI_RT']+r['PathTrace_GI']>0 for r in samples)
    fps=1000*len(intervals)/sum(intervals)
    assert abs(fps-data['measurements']['fps'])<.0051
    hits=[(i,round(rows[i]['frame'],2),round(rows[i+1]['previousBvh'],2))
          for i in range(start,len(rows)-1) if rows[i+1]['previousBvh']>5]
    timings={k:round(st.median(r[k] for r in samples),3) for k in
             'frame gpu PathTrace_GI_RT PathTrace_GI GBufferRT_Pipe ReSTIR_DI_Spat PathTrace_Spec_RT NVIDIA_DLSS_RR sync record collect wind pacing'.split()}
    return dict(run=folder.name,host=data['host'],mode=data['mode'],isolation=iso,
                fps=round(fps,2),warmup=start,n=len(intervals),median_ms=timings,
                p95_ms=data['measurements']['frame_p95_ms'],max_ms=max(intervals),collisions_ms=hits,
                min_gpu_ms=round(min(r['gpu'] for r in samples),3),
                gpu_under_10=sum(r['gpu']<=10 for r in samples),
                camera=re.search('Captured current view at (.*)',log)[1],
                prepare=re.findall('Street collision preparation: (.*)',log))


if __name__=='__main__':
    work.mkdir(parents=True,exist_ok=True)
    results=[]
    for name in sys.argv[1:]:
        folder=Path(name)
        result=analyze(folder)
        results.append(result)
        print(folder.name,result['fps'],result['median_ms']['gpu'],result['collisions_ms'][:4],result['gpu_under_10'])
    assert results
    (work/'verified.json').write_text(json.dumps(results,indent=2))
