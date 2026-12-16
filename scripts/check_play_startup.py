"""Time an isolated, real preset 32 session through first Play, close and four reopens."""
import uuid
import math
import shutil
import os
from pathlib import Path
import subprocess as sp
import tempfile
import time
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src/scene/isla_vista'))
from publish_studio import exclusive, BUILD
from pipeline_seed import seed, signature
exe = root / 'build-fast/cybrvybe_studio.exe'
env = dict(os.environ, CYBRVYBE_LIVE_CHECK='1', CYBRVYBE_AGENT_SESSION=uuid.uuid4().hex, CYBRVYBE_CHECK_STUDY='1', CYBRVYBE_CHECK_WALK='1')
args = [exe, '--scene', 'isla-vista', '--realtime', '--cam-preset', '32', '--width', '1280',
        '--height', '960', '--dlss', 'rr', '--scale', '1', '--exit-after-frames', '1800']


def verify(cwd):
    replay = '--replay-sky' in sys.argv
    if replay:
        study = root/'renders/6570/weather/light'
        before, after = (study/x/'shaders' for x in ('light1','light2'))
        a,b = signature(before), signature(after)
        assert a.keys() == b.keys() and [k for k in a if a[k]!=b[k]] == ['sky.glsl']
        shutil.copytree(before,cwd/'shaders',copy_function=shutil.copy2)
        shutil.copytree(after,cwd/'shader-check/shaders',copy_function=shutil.copy2)

    def signal(flag):
        return sp.run([exe, '--isla-' + flag], env=env, cwd=cwd, timeout=210 if flag=='reload' else 30).returncode
    assert signal('status') == 3, 'Another hidden verification is in progress'
    logfile = cwd / 'cybrvybe_engine.log'
    start = time.perf_counter()
    proc = sp.Popen(args + ['--isla-avatar', '--isla-ready'], env=env, cwd=cwd)

    def read():
        return logfile.read_text(errors='replace') if logfile.exists() else ''

    def wait(label, number=1, timeout=60):
        limit = time.monotonic()+timeout
        while proc.poll() is None and time.monotonic() < limit:
            data = read()
            if data.count(label) >= number:
                return next(line for line in reversed(data.splitlines()) if label in line)
            time.sleep(.005)
        raise RuntimeError((label, proc.poll(), read()[-600:]))

    try:
        print(wait('First interactive frame', timeout=360), flush=True)
        print('process to first Play frame ms', round((time.perf_counter()-start)*1000, 1), flush=True)
        print(wait('Standby, rendering paused'), flush=True)
        if replay:
            shutil.copy2(after/'sky.glsl',cwd/'shaders/sky.glsl')
            assert seed(cwd)
            assert signal('reload') == 0
            wait('Shader reload complete')
            assert 'Live cache merge result 0' in read()
            changed=read().split('Live cache merge result 0')[-1]
            print('replay',*[l for l in changed.splitlines() if 'No-compile' in l or 'Reloaded' in l],flush=True)
            assert 'normal creations 0, probe on' in changed
        points = []
        for n in range(1, 5):
            t = time.perf_counter()
            sp.run(args, cwd=cwd, env=env, timeout=30, check=True)
            line = wait('Resumed Play frame at', n)
            print('reopen ms', round((time.perf_counter()-t)*1000, 1), line, flush=True)
            points.append(tuple(map(float, line.split()[-3:])))
            if n == 1:
                assert signal('capture') == 0
                wait('Captured current view')
                shutil.copy2(cwd/'agent-capture.png',root/'out'/('replay-frame.png' if replay else 'play-startup-frame.png'))
            time.sleep(.22)
            assert signal('test-park') == 0
            wait('Standby, rendering paused', n+1)
            time.sleep(.32)
        data = read()
        assert data.count('Loaded showcase') == 1 and data.count('Reloaded 19/19') == 1
        assert 'Navigation presented' not in data and data.count('Play=1') == 5
        assert math.dist(points[0], points[-1]) > .1, points
        assert signal('upgrade') == 0
        assert proc.wait(timeout=90) == 0
        print('PASS real avatar moved, one street import, one pipeline load, four Play resumes', flush=True)
    finally:
        (root/'out'/('replay-session.log' if replay else 'play-startup-session.log')).write_text(read())
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=20)


if __name__ == '__main__':
    with exclusive(BUILD/'frontage-gpu.lock', timeout=480), tempfile.TemporaryDirectory(dir=root/'out', ignore_cleanup_errors=True) as tmp:
        verify(Path(tmp))
