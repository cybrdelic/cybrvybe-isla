"""Untimed CPU checks for the production idle-cell GLSL and GI predicates."""
from pathlib import Path
import json
import re
import sys
from subprocess import run, STDOUT
from build_play import root, dev

def read(path):
    return (root / path).read_text()

def glsl(expression):
    # GLSL unsuffixed decimal constants are single precision.
    return re.sub(r'\b(\d+\.\d+)\b', r'\1f', expression)

def build():
    common = read('shaders/common.glsl')
    host = read('src/core/types.hpp')
    flags = []
    for name in ('RF_SPARSE_GI', 'RF_DYNAMIC_LIGHTING', 'RF_NO_SECONDARY_VOLUME'):
        pattern = rf'{name}\s*=\s*1u\s*<<\s*(\d+)'
        bit = re.search(pattern, common)[1]
        assert re.search(pattern, host)[1] == bit
        flags.append(f'constexpr uint {name} = 1u << {bit};')
    resolve = read('shaders/cache_resolve.comp')
    idle = resolve[resolve.index('    if ((uSettings.flags & RF_SPARSE_GI)'):resolve.index('    RadianceCacheCellGPU cell =')]
    trace = read('shaders/subpath_diffuse.glsl')
    tap = re.search(r'if \((cached\.w > minWeight .*?)\) \{', trace)[1]
    stop = re.search(r'if \((sparseGI && lastIndependentRay.*?)\) break;', trace,re.S)[1]
    stop = stop.replace('all(equal(throughput, vec3(0.0)))', 'zero')
    primary = read('shaders/pathtrace_gi_body.glsl')
    assert 'gi + 1 == nGiRays && !pixelUseRestirGI, seed' in primary
    frame = read('src/renderer/renderer_frame.cpp')
    assert frame.index('if (!(em.params.x >= 0.5f)) hasHearthEntry') < frame.index('if (em.colorPower.w <= 1e-3f) continue;')
    assert '!referenceFrameWork && !hasHearthEntry && !pyroVolActive ? RF_NO_SECONDARY_VOLUME' in frame
    source = read('scripts/check_gi_work.cpp')
    for key, value in {'FLAGS': '\n'.join(flags), 'IDLE': idle, 'TAP': tap, 'STOP': stop}.items():
        source = source.replace('/*' + key + '*/', glsl(value))
    folder = root / 'out/gi-check'
    folder.mkdir(exist_ok=True, parents=True)
    (folder / 'check.cpp').write_text(source)
    with (folder / 'compile.log').open('w') as log:
        run(f'call "{dev}" >nul && cl /nologo /EHsc /std:c++20 /fp:strict /O2 check.cpp',
            cwd=folder, shell=True, stdout=log, stderr=STDOUT, check=True)
    run([str(folder/'check.exe')], cwd=folder, check=True)

def compare(first, optimized, repeat):
    """Report display differences, including variation between reference runs."""
    from PIL import Image, ImageChops, ImageStat
    paths = (first, optimized, repeat)
    runs = [json.loads((p/'result.json').read_text()) for p in paths]
    assert [r['render_check'] for r in runs] == ['reference', 'optimized', 'reference']
    assert len({r['session'] for r in runs}) == 3
    for key in ('host','preset','frames','mode','simulation_step','daylight'):
        assert all(r.get(key)==runs[0].get(key) for r in runs), key
    assert not any((p/'profile.txt').exists() for p in paths)
    views = [re.search(r'Captured current view at (.+)', (p/'game.log').read_text(errors='replace'))[1]
             for p in paths]
    assert len(set(views)) == 1, views
    frames = [Image.open(p/'frame.png').convert('RGB') for p in paths]
    assert len({im.size for im in frames}) == 1
    print('Host', runs[0]['host'], 'view', views[0], 'size', frames[0].size)
    for a,b in ((0,2),(0,1),(2,1)):
        diff = ImageChops.difference(frames[a], frames[b])
        stats = ImageStat.Stat(diff)
        brightness = [ImageStat.Stat(frames[i].convert('L')).mean[0] for i in (a,b)]
        print(paths[a].name, paths[b].name, 'mean absolute RGB', [round(v,4) for v in stats.mean],
              'peak', max(v for _,v in stats.extrema), 'mean luma change', round(brightness[1]-brightness[0],4))

if __name__ == '__main__':
    if len(sys.argv)==1:
        build()
    else:
        compare(*map(Path,sys.argv[1:]))
