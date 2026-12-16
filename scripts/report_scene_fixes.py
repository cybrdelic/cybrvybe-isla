"""Validate private session receipts independently of the launcher's FPS calculation."""
import json
import re
import statistics
import sys
from pathlib import Path
from PIL import Image
from report_scene_integration import base, inventory, sha


def check(folder, installed):
    data = json.loads((folder / 'result.json').read_text())
    log = (folder / 'game.log').read_text(errors='replace')
    iso = data['isolation']
    assert iso['closed_desktop'] and len(iso['renderer_pids']) == 1 and iso['checks'] >= 2
    assert 'shutting down cleanly' in log and '[ERROR' not in log
    if folder.name.startswith('fix'):
        assert data['host'] == installed
    assert not data['measurements']['generated_pairs'] and not data['frame_gen_requested']
    assert sha(folder / 'frame.png') == data['frame']
    with Image.open(folder / 'frame.png') as im:
        size = im.size
        im.thumbnail((896, 672))
        im.convert('RGB').save(folder / 'review.jpg', quality=94)
    rows = (folder / 'profile.txt').read_text().splitlines()
    assert len(rows)==data['frames']
    samples = rows[data['measurements']['warmup']:]
    def values(key):
        return [float(x) for line in samples for x in re.findall(r'(?:^| )'+key+r'=([\d.]+)',line)]
    intervals = values('frame')
    assert len(intervals)==len(samples)
    fps = 1000*len(samples)/sum(intervals)
    assert abs(data['measurements']['fps']-fps)<.0051
    attempts = log.count('Failed to create DLSS-RR')
    retry = 'Sponzaretry' in folder.name
    assert attempts == int(retry)
    assert len(values('NVIDIA_DLSS_RR'))==len(samples)
    if retry or 'Isla58' in folder.name or 'fixWalk' in folder.name:
        assert '742x556 -> 1280x960' in log
    grids = re.findall(r'Grid widths: hearth=(\d+) arena=(\d+) water=(\d+) fog=(\d+)', log)
    if 'Sponzaeffects' in folder.name:
        assert grids[-4:]==[('1','1','1024','1'),('1','1','1024','320'),
                           ('144','1','1024','320'),('144','192','1024','320')]
        for name in ('FireFluidSim','WaterWavePDE','VolFroxelInject','VolFroxelInteg'):
            assert values(name) and name not in samples[-1]
    builds, refits, skips = map(int,re.search(r'TLAS summary: builds=(\d+), in-place refits=(\d+), static skips=(\d+)',log).groups())
    assert builds+refits+skips == data['frames']
    if 'fixEditor' in folder.name:
        assert refits > builds and '1280x960 -> 1280x960' in log
    grid_bytes = re.search(r'grid bytes (\d+)',log)
    return dict(name=folder.name,host=data['host'],output=size,frames=len(rows),fps=round(fps,2),
                gi=round(statistics.median(values('PathTrace_GI_RT')),3),failed=attempts,
                grid_bytes=int(grid_bytes[1]) if grid_bytes else None,grids=grids,
                builds=builds,refits=refits,skips=skips,receipt=data['isolation'])


if __name__ == '__main__':
    info = inventory()
    installed = info['published']['cybrvybe_studio.exe']
    assert installed == sha(base/'build-fast/cybrvybe_studio.exe')
    runs = []
    for file in sys.argv[1:]:
        for name in re.findall(r'^Private session (.+)$',Path(file).read_text(errors='replace'),re.M):
            runs.append(check(Path(name.strip()),installed))
    assert runs
    out = base/'out/scene-fixes/verified.json'
    out.write_text(json.dumps(dict(info=info,runs=runs),indent=2))
    print(len(runs),'verified',out)
    for r in runs[-8:]:
        print(r['name'],r['fps'],r['gi'],r['grid_bytes'])
