"""Summarize measured frames and make bounded previews for visual inspection."""
from pathlib import Path
import json
import re
import sys
import statistics
from PIL import Image, ImageChops, ImageStat

def report(base):
    meta=json.loads((base/'result.json').read_text())
    log=(base/'game.log').read_text(errors='replace')
    assert 'Navigation presented' not in log and 'Completed ' in log
    samples=meta['measurements']
    rows=(base/'profile.txt').read_text().splitlines()
    frame=[float(re.search(r' frame=([\d.]+)',s)[1]) for s in rows[samples['warmup']:]]
    # Independent cross-check of the saved FPS and sample count.
    assert len(rows)==meta['frames'] and len(frame)==samples['frames']
    assert abs(1000*len(frame)/sum(frame)-samples['fps'])<.0051
    if 'generated_pairs' in samples:
        # Count actual successful pairs independently of the requested setting.
        pairs=[re.search(r' generatedToReal=([\d.]+) realToGenerated=([\d.]+)',r)
               for r in rows[samples['warmup']:]]
        assert sum(m is not None for m in pairs)==samples['generated_pairs']
        presents=len(frame)+samples['generated_pairs']
        assert abs(1000*presents/sum(frame)-samples['presents_per_second'])<.0051
        # Each split ends just before accounting. Allow for decimal rounding.
        for m,ms in zip(pairs,frame):
            if m:
                assert float(m[1])+float(m[2]) <= ms+.0002
        print('successful pairs',samples['generated_pairs'],'presents/s',samples['presents_per_second'])
    # The profiler writes GPU timestamps after frame=, on one queue.
    # Repeated pass names (especially bloom) must all count. Accumulate
    # each frame individually so occasional long passes retain their weight.
    measured=[]
    for row in rows[samples['warmup']:]:
        tokens=row.split()
        i=next(i for i,t in enumerate(tokens) if t.startswith('frame='))
        if any(t.startswith('PathTrace_GI_RT=') for t in tokens[i+1:]):
            measured.append(sum(float(t.split('=')[1]) for t in tokens[i+1:]))
    if measured:
        print('timed GPU passes ms, min/median/max',*[round(f(measured),2)
              for f in (min,statistics.median,max)],'within 10 ms',
              sum(t<=10 for t in measured),'of',len(measured))
    med=samples['median_ms']
    capture=Image.open(base/'frame.png').convert('RGB')
    assert capture.size==(1280,960)
    preview=capture.copy()
    preview.thumbnail((896,672))
    preview.save(base/'review.jpg',quality=93)
    where=re.search(r'Captured current view at (.+)',log)[1].strip()
    print(base.name,meta['profile'],meta['mode'],meta['host'][:10],
          'FPS',samples['fps'],'median/p95',round(statistics.median(frame),2),round(samples['frame_p95_ms'],2),
          'first',samples['first_ms'],'upload',samples['upload_ms'],
          'collect',med['collect'],'refit',med['refit'],'world',med['world'],
          'frame fence' if 'frame_fence' in med else 'fence + acquire',
          med.get('frame_fence',med['fence_acquire']),
          'acquire',med['fence_acquire'] if 'frame_fence' in med else 'combined',
          'camera',where,flush=True)
    return capture,where

if __name__=='__main__':
    stationary=[]
    for arg in sys.argv[1:]:
        folder=Path(arg)
        image,pose=report(folder)
        if json.loads((folder/'result.json').read_text())['mode']=='avatar':
            stationary.append((image,pose))
    if len(stationary)==2 and stationary[0][1]==stationary[1][1]:
        diff=ImageStat.Stat(ImageChops.difference(stationary[0][0],stationary[1][0]))
        print('Matched stationary camera mean absolute difference, 8-bit RGB',*[round(x,2) for x in diff.mean])
