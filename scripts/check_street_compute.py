"""Validate captured street compute runs offline, independent of the engine HUD."""
import argparse
import json
from pathlib import Path
import re
from statistics import median
from report_street_detail import read_trace


def check_vertices(path):
    log=(path/'game.log').read_text(errors='replace')
    data=re.findall(r'\[DeformCheck\] palm (\d+) (\S+) hair (\d+) (\S+) skin (\d+) (\S+)',log)
    if not data:
        raise ValueError('Expected CYBRVYBE_VERIFY_DEFORM=1')
    for i,name,limit in ((0,'palm',2e-5),(2,'hair',2e-6),(4,'skin',5e-6)):
        count=sum(int(row[i]) for row in data)
        peak=max(float(row[i+1]) for row in data)
        print(name,count,'vertices, maximum component error',peak)
        assert count>0 and 0<=peak<=limit


def check_walk(path):
    receipt=json.loads((path/'result.json').read_text())
    assert receipt['mode']=='walk' and receipt['profile']=='play'
    log=(path/'game.log').read_text(errors='replace')
    assert 'Street vertex deformation: compute' in log
    assert '742x556 -> 1280x960, Balanced' in log
    assert '[ERROR' not in log and '[DeformCheck]' not in log
    rows=read_trace(path)
    assert all(0<r['deformInput']<r['vertexBytesAvoided'] for r in rows)
    for r in rows:
        if 'metadataBytes' in r:
            assert r['metadataBytes']*64==r['tlasBytes']*176
    print(path.name,receipt['host'][:10],receipt['measurements']['fps'],'real FPS',
          'largest collision miss ms',max(r['previousBvh'] for r in rows))
    for label,group in [('all',rows),('dense',[r for r in rows if r['vertexBytesAvoided']>=47_000_000])]:
        if group:
            print(label,len(group),{key:round(median(r[key] for r in group),3) for key in
                ('frame','sim','refit','wind','graph','PathTrace_GI_RT','deformInput',
                 'vertexBytesAvoided','metadataBytes','tlasBytes') if key in group[0]})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vertices',type=Path)
    parser.add_argument('walk',type=Path,nargs='*')
    args=parser.parse_args()
    if args.vertices:
        check_vertices(args.vertices)
    for path in args.walk:
        check_walk(path)
