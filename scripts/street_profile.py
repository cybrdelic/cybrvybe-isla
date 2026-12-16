"""Read timings from a private Vulkan game session. All intervals are in milliseconds."""
import math
from pathlib import Path
import re
from statistics import median,mean
import sys

def summarize(folder):
    lines=(folder/'profile.txt').read_text().splitlines()
    warmup=min(20,max(2,len(lines)//4))
    samples=[{k:float(v) for k,v in (part.split('=') for part in line.split())}
             for line in lines[warmup:] if 'frame=' in line]
    if len(samples)<5:
        raise RuntimeError('Too few successful presents to measure')
    times=sorted(s['frame'] for s in samples)
    medians={key:round(median(s[key] for s in samples if key in s),3)
             for key in sorted(set().union(*samples))}
    payload={key:medians.pop(key) for key in ('deformInput','vertexBytesAvoided','tlasBytes','metadataBytes','remoteBytes','pageCopy','poseRayCount','poseSweepCount','seatGap','westX','westInside') if key in medians}
    log=(folder/'game.log').read_text(errors='replace')
    def timing(label):
        m=re.search(label+r' ([\d.]+) ms',log)
        return float(m[1]) if m else None
    result=dict(warmup=warmup,frames=len(samples),fps=round(1000/mean(times),2),
                frame_p95_ms=times[math.ceil(.95*len(times))-1],
                first_ms=timing('First interactive frame returned in'),
                upload_ms=timing('Scene GPU sync'),median_ms=medians)
    if payload:
        result['median_bytes']=payload
    # One extra presentation only for a pair with both Vulkan calls successful.
    pairs=[row for row in samples if 'generatedToReal' in row and 'realToGenerated' in row]
    result['generated_pairs']=len(pairs)
    result['presents_per_second']=round(1000*(len(samples)+len(pairs))/sum(times),2)
    if pairs:
        print('2x pairs',len(pairs),'presents/s',result['presents_per_second'],
              'median return gaps ms', medians['generatedToReal'],medians['realToGenerated'],flush=True)
    print(folder.name,result['first_ms'],result['upload_ms'],result['fps'],'FPS',
          sorted(medians.items(),key=lambda item:-item[1])[:9],flush=True)
    return result

if __name__=='__main__':
    for name in sys.argv[1:]:
        summarize(Path(name))
