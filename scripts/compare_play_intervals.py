"""Compare real Vulkan loop intervals over the same time range of two walks."""
from pathlib import Path
import sys, json, statistics, math

def window(folder,start,end):
    result=json.loads((folder/'result.json').read_text())
    assert result['mode']=='walk'
    rows=[]
    stop=0
    for raw in (folder/'profile.txt').read_text().splitlines():
        r={k:float(v) for k,v in (t.split('=') for t in raw.split())}
        if 'frame' not in r:continue
        stop+=r['frame']
        if start<stop<=end:rows.append(r)
    if len(rows)<8 or stop<end:
        print(folder.name,'insufficient frames in interval',len(rows),'total ms',round(stop,2))
        return
    elapsed=sum(r['frame'] for r in rows)
    pairs=sum('generatedToReal' in r and 'realToGenerated' in r for r in rows)
    print(folder.name,'host',result['host'][:12],'n',len(rows),'real fps',round(len(rows)*1000/elapsed,2),
          'presents/s',round((len(rows)+pairs)*1000/elapsed,2),
          'p95 ms',sorted(r['frame'] for r in rows)[math.ceil(.95*len(rows))-1],
          'mean ms',{k:round(statistics.mean(r.get(k,0) for r in rows),2)
                     for k in ('frame','submit','collect','refit','frame_fence','fence_acquire','PathTrace_GI_RT','NVIDIA_DLSS_FG')
                     if any(k in r for r in rows)})

if __name__=='__main__':
    for arg in sys.argv[1:]:
        window(Path(arg),600,2350)
