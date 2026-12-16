"""One bounded private Studio, multiple concurrent requests, no desktop commands."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import time
import uuid

import psutil
from PIL import Image, ImageChops, ImageStat
from shared_view import host
from studio_agent import BUILD, PUBLISH, GPU, root, reserve, snapshot, private_pipeline_cache, digest


def check():
    sid = uuid.uuid4().hex
    proof = root/'out/agents'/('shared-proof-'+sid[:10])
    proof.mkdir(parents=True)
    print(proof, flush=True)
    env = dict(os.environ, CYBRVYBE_LIVE_CHECK='1', CYBRVYBE_CHECK_STUDY='1',
               CYBRVYBE_AGENT_SESSION=sid, CYBRVYBE_SHARED_CHECK='1')
    for key in ('CYBRVYBE_CHECK_WALK', 'CYBRVYBE_CHECK_ACTIONS', 'CYBRVYBE_PROFILE',
                'CYBRVYBE_RENDER_CHECK', 'CYBRVYBE_RENDER_REFERENCE'):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(dir=proof,ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        with reserve(BUILD, [PUBLISH], label='Shared proof snapshot'):
            exe = snapshot(folder,False)
            if b'CYBRVYBE_SHARED_CHECK' not in exe.read_bytes():
                raise RuntimeError('Publish the shared renderer first')
        with reserve(BUILD,[GPU],label='Shared camera proof'):
            private_pipeline_cache(BUILD, folder/'shaders')
            args = [exe,'--scene','isla-vista','--realtime','--dlss','rr','--width','768',
                    '--height','576','--cam-preset','32','--fps-cap','6','--exit-after-frames','300',
                    '--capture-on-exit',proof/'presented.png']
            start = time.monotonic()
            proc = sp.Popen(args, cwd=folder, env=env, stdin=sp.DEVNULL)
            process = psutil.Process(proc.pid)
            def memory():
                info = process.memory_info()
                return dict(rss_mib=round(info.rss/2**20,2),private_mib=round(info.private/2**20,2))
            log = folder/'cybrvybe_engine.log'
            def request(label, preset):
                before = time.monotonic()
                name = 'proof-'+sid[:8]+label
                cli = [sys.executable, root/'scripts/studio_agent.py','--name', name,'--session',sid,
                       '--preset',str(preset),'--renderer','shared','--samples','12']
                run = sp.run(cli, cwd=root, capture_output=True, text=True, timeout=620)
                if run.returncode:
                    raise RuntimeError(run.stderr[-500:])
                out, = proof.parent.glob(name+'-*')
                result = json.loads((out/'result.json').read_text())
                assert result['pid'] == proc.pid and result['preset'] == preset
                shutil.copy2(out/'frame.png', proof/(label+'.png'))
                result['wall_seconds'] = round(time.monotonic()-before,3)
                result.update(memory())
                return result
            try:
                while not host(sid):
                    if proc.poll() is not None or time.monotonic()-start > 360:
                        raise RuntimeError('Shared host did not register')
                    time.sleep(.05)
                jobs = host(sid)
                baseline = memory()
                startup = round(time.monotonic()-start,3)
                print('Host',jobs.name,'startup',startup, baseline, flush=True)
                # Deliberately bypass the client to verify server-side validation.
                bad = jobs/uuid.uuid4().hex
                bad.with_suffix('.tmp').write_text('999999 1')
                bad.with_suffix('.tmp').replace(bad.with_suffix('.request'))
                with ThreadPoolExecutor(2) as pool:
                    a = pool.submit(request,'A',32)
                    b = pool.submit(request,'B',31)
                    records = [a.result(), b.result()]
                    records.append(request('A2',32))
                    records.append(request('B2',31))
                assert bad.with_suffix('.error').read_text().startswith('Invalid preset')
                assert proc.wait(timeout=300) == 0
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=30)
                if log.exists():
                    shutil.copy2(log,proof/'game.log')
            assert not host(sid)
            data = (proof/'game.log').read_text(errors='replace')
            assert 'First interactive frame' in data and (proof/'presented.png').exists()
            assert data.count('Resident TLAS generation') == 4
            assert len(set(re.findall(r'Resident TLAS generation (\d+), textures (\d+)',data))) == 1
            positions = re.findall(r'desktop camera (.*)',data)
            assert len(positions)==4 and len(set(positions))==1 and 'Captured current view at '+positions[0] in data
            assert 'Completed 300 interactive Studio frames' in data
            assert len({r['session'] for r in records}) == 4
            def delta(a,b):
                left,right = [Image.open(proof/(s+'.png')).convert('RGB') for s in (a,b)]
                assert left.size == right.size == (768,576)
                return round(sum(ImageStat.Stat(ImageChops.difference(left,right)).mean)/3,4)
            differences = {a+b:delta(a,b) for a,b in [('A','A2'),('B','B2'),('A','B')]}
            evidence = dict(host=digest(exe), baseline=baseline, startup_seconds=startup,
                            desktop_camera=positions[0], presented_frames=300,
                            requests=records, mean_absolute_rgb_8bit=differences)
            (proof/'proof.json').write_text(json.dumps(evidence,indent=2))
            print('Differences',differences,'proof',proof,flush=True)
            assert differences['AB'] > 5
            assert max(differences['AA2'],differences['BB2']) < differences['AB']/3

if __name__ == '__main__':
    check()

