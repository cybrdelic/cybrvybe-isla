"""Exercise concurrent publishers and stale-build rejection without touching Studio."""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src/scene/isla_vista'))
import publish_studio as pub

def worker(folder):
    root = Path(folder)
    pub.ROOT=root
    pub.BUILD=root/'build-fast'
    pub.STUDIO=pub.BUILD/'studio.exe'
    pub.CLI=pub.BUILD/'engine.exe'
    pub.LOG=pub.BUILD/'publisher.log'
    def run(cmd, **kwargs):
        if isinstance(cmd,list) and cmd[-1]=='--isla-upgrade':
            assert pub.STUDIO.read_text() == pub.CLI.read_text() == 'new'
            with (root/'upgrades').open('a') as f:
                f.write('upgrade\n')
        if isinstance(cmd, str) and 'publish.ninja' in cmd:
            before = (root/'src/example.cpp').read_text()
            for exe in [pub.STUDIO,pub.CLI]:
                exe.with_suffix(f'.publishing-{os.getpid()}.exe').write_text(before)
            with (root/'builds').open('a') as f:
                f.write(before+'\n')
            if before=='old':
                (root/'src/example.cpp').write_text('new')
            time.sleep(.1)
        return subprocess.CompletedProcess(cmd,0)
    with patch.object(pub.subprocess,'run',run):
        with pub.exclusive(pub.BUILD/'publish-studio.lock'):
            pub.publish()

if __name__=='__main__':
    if len(sys.argv)>1:
        worker(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            build=root/'build-fast'
            for name in ['assets/isla-air-v1.hdr','CMakeLists.txt','third_party/cybr-motion/CMakeLists.txt',
                         'build-fast/studio.exe','build-fast/engine.exe','src/example.cpp',
                         'build-fast/CMakeCache.txt','build-fast/build.ninja']:
                (root/name).parent.mkdir(exist_ok=True,parents=True)
                (root/name).write_text('old')
            jobs=[subprocess.Popen([sys.executable,__file__,tmp]) for _ in range(3)]
            assert all(j.wait(timeout=30)==0 for j in jobs)
            assert (root/'builds').read_text().splitlines()==['old','new']
            receipt=json.loads((build/'published-studio.json').read_text())
            for name in ('studio.exe','engine.exe'):
                assert (build/name).read_text()=='new'
                assert receipt['installed'][name]==pub.digest(build/name)
            assert (root/'upgrades').read_text().splitlines()==['upgrade']
            print('PASS 3 publishers, 1 intervening edit, 2 builds, 1 matched pair, 1 upgrade')
            cache=build/'shaders/.cache/vulkan_pipelines.bin'
            cache.parent.mkdir(parents=True)
            shader=build/'shaders/sky.glsl'
            shader.write_text('new')
            # This fixture owns a temporary build tree without a live desktop.
            with patch.object(pub,'BUILD',build), patch.object(pub,'LOG',build/'prime.log'), patch.object(pub.subprocess,'run') as run, \
                 patch.object(pub,'signalled',return_value=True), patch('studio_queue.signalled',return_value=True):
                run.return_value.returncode=3
                with pub.exclusive(build/'frontage-gpu.lock'):
                    pub.prime_pipelines(3,build/'engine.exe')
                pub.prime_pipelines(0,build/'engine.exe')
                run.assert_not_called()
                pub.prime_pipelines(3,build/'engine.exe')
                assert run.call_count==2 and run.call_args.args[0][-1]=='--isla-prime'
                cache.write_bytes(b'warm')
                pub.prime_pipelines(3,build/'engine.exe')
                assert run.call_count==2
                os.utime(shader,(time.time()+10,)*2)
                pub.prime_pipelines(3,build/'engine.exe')
                assert run.call_count==4
                print('PASS active, cold, warm and changed shader publication paths')
