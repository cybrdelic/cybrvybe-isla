"""Matched controls in Studio agent sessions. Never modify installed shaders."""
import argparse
import shutil
from pathlib import Path
from unittest.mock import patch

import studio_agent as agent

study = agent.root / 'out/agents/canopy-study'
views = {'palm': 26, 'porch': 34, 'street': 32}
snapshot = agent.snapshot


def control(folder, working):
    exe = snapshot(folder, True)
    dst = folder / 'shaders'
    base = study / 'baseline'
    if not (base / 'bsdf.glsl').is_file():
        raise RuntimeError('Missing pre-change shader snapshot')
    for name in ('sky.glsl', 'bsdf.glsl', 'pathtrace_gi_body.glsl', 'pathtrace_ref.comp',
                 'restir_di.comp', 'restir_gi.comp', 'subpath.glsl', 'subpath_diffuse.glsl'):
        if args.direct and name in {'sky.glsl','restir_di.comp'}:
            continue
        if args.direct and name == 'bsdf.glsl':
            old = (base / name).read_text()
            new = (dst / name).read_text()
            marker = 'float fresnelSchlickFloat('
            (dst / name).write_text(new[:new.index(marker)] + old[old.index(marker):])
        else:
            shutil.copy2(base / name, dst / name)
    return exe


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('view', choices=views)
    parser.add_argument('--direct', action='store_true')
    args = parser.parse_args()
    label = args.view + ('-key' if args.direct else '-control')
    session = argparse.Namespace(name=label, preset=views[args.view], frames=40, walk=False,
                                 avatar=False, working_shaders=True)
    with patch.object(agent,'snapshot',control):
        agent.run(session)

