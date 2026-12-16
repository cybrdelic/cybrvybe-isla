"""Audit solo Play traces and private GI experiments. Durations in milliseconds."""
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median, mean
import sys


def read_trace(folder):
    meta = json.loads((folder/'result.json').read_text())
    iso = meta['isolation']
    assert iso['closed_desktop'] and len(iso['renderer_pids']) == 1 and iso['checks'] >= 2
    assert not meta['measurements']['generated_pairs'] and meta['preset'] == 32
    lines = (folder/'profile.txt').read_text().splitlines()
    assert len(lines) == meta['frames']
    result = []
    for line in lines[meta['measurements']['warmup']:]:
        row = Counter()
        gpu = 0
        for token in line.split():
            key,value = token.split('=')
            if 'frame' in row:
                gpu += float(value)
            row[key] += float(value)
        assert row['PathTrace_GI_RT'] > 0
        row['graph'] = gpu
        row['sim'] = row['world']+row['avatar']+row['animation']
        row['otherGPU'] = gpu-row['PathTrace_GI_RT']
        if 'gpuWhole' in row:
            # Disjoint timestamps and printed to 0.0001 ms. Allow rounding per pass.
            assert row['gpuWhole'] >= gpu+row['gpuBLAS']+row['gpuTLAS']-.002
            assert row['copy'] <= row['refit']+.001 and row['skin'] <= row['animation']+.001
            assert row['snapshot'] <= row['world']+.001
        result.append(row)
    fps = 1000/mean(r['frame'] for r in result)
    assert abs(fps-meta['measurements']['fps']) <= .0051
    return result


def summary(rows):
    def stats(key):
        t = sorted(r[key] for r in rows)
        return [round(x,4) for x in (t[0],median(t),t[math.ceil(.95*len(t))-1],mean(t))]
    return dict(count=len(rows),min_median_p95_mean={k:stats(k) for k in sorted(rows[0])})


def report(folder):
    rows = read_trace(folder)
    if folder.name.startswith('streetGI-'):
        # The GPU queries belong to the command buffer submitted one frame earlier.
        groups = [[] for _ in range(9)]
        for row in rows:
            i=int(row['index'])-1
            if 36 <= i < 180:
                groups[((i-36)*5+((i-36)//9)*2)%9].append(row['PathTrace_GI_RT'])
        assert all(len(g)==16 for g in groups)
        output = dict(gi_median_first_half_second_half=[
            [median(g),median(g[:8]),median(g[8:])] for g in groups])
    else:
        output = summary(rows)
        output['graph_under_10'] = sum(r['graph']<=10 for r in rows)
        if 'meshes' in rows[0]:
            for name,group in [('base',[r for r in rows if r['meshes']==5]),
                               ('dense',[r for r in rows if r['meshes']>=65])]:
                if group:
                    output[name]=summary(group)
            # previousBvh resets when the next world's snapshot begins.
            output['misses'] = [
                dict(index=r['index'],frame=r['frame'],rays=r['rayMs'],miss=next_row['previousBvh'])
                for r,next_row in zip(rows,rows[1:]) if next_row['previousBvh']>1]
    path=folder/'detail.json'
    path.write_text(json.dumps(output,indent=2))
    print(path)


if __name__=='__main__':
    for folder in sys.argv[1:]:
        report(Path(folder))
