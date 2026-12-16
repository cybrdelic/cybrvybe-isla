"""Check camera transitions from a completed --camera-check --frames 70 run."""
import json
from math import dist, isclose
from pathlib import Path
import re
import sys

def check(folder):
    data = (folder/'game.log').read_text()
    meta = json.loads((folder/'result.json').read_text())
    samples = {}
    for line in data.splitlines():
        if '[View]' not in line:
            continue
        frame, eye, aim, prop, x, y, z, d = re.search(
            r'frame=(\d+) first=(\d) aiming=(\d) prop=(\d) offset=([^ ]+) ([^ ]+) ([^ ]+) distance=([^ ]+)',line).groups()
        offset=tuple(map(float,(x,y,z)))
        assert isclose(dist((0,0,0),offset),float(d),abs_tol=.002), line
        samples[int(frame)]=(int(eye),int(aim),int(prop),offset)
    for n, first in [(24,0),(26,1),(59,1),(60,0),(63,0)]:
        assert samples[n][:3]==(first,1,1), (n,samples[n])
    # World-space yaw and pitch are fixed by the input script. Returning to the
    # same shoulder should match the previous XZ offset to within 5 cm.
    previous=samples[24][-1][::2]
    returned=samples[60][-1][::2]
    delta=dist(previous,returned)
    assert delta<.05, (previous,returned)
    print('PASS',meta['host'][:12],'two stick clicks, prop visible, XZ shoulder difference m',round(delta,4))

if __name__=='__main__':
    check(Path(sys.argv[1]))
