"""Exercise a real Vulkan standby transfer using only a private session.

The synthetic worker deliberately has no GPU. Its only task is to hold the
lease until the private shortcut wakes. The real desktop is never signalled.
"""
from pathlib import Path
import os
import subprocess as sp
import sys
import threading
import time
import uuid
from studio_agent import BUILD, STUDIO, root, reserve, GPU, PUBLISH, signalled
from render_priority import private_device, run_render, Preempted, studios


def verify():
    token=uuid.uuid4().hex
    folder=root/'out/agents'/('priorityCheck-'+token[:10])
    gate=folder/'test-gate'
    gate.mkdir(parents=True)
    env=dict(os.environ,CYBRVYBE_LIVE_CHECK='1',CYBRVYBE_CHECK_STUDY='1',
             CYBRVYBE_AGENT_SESSION=token,CYBRVYBE_PRIORITY_CHECK='1',CYBRVYBE_SHARED_CHECK='1')
    env.pop('CYBRVYBE_DISABLE_STANDBY',None)
    args=[STUDIO,'--scene','isla-vista','--realtime','--dlss','rr','--width','960','--height','540',
          '--isla-avatar','--cam-preset','32','--exit-after-frames','1200']
    print(folder,flush=True)
    with reserve(BUILD,[GPU,PUBLISH],profile=True,private=True,solo=True,
                 label='Exclusive player priority test',timeout=30), (folder/'run.log').open('w') as log:
        def command(argv):
            sp.run(argv,env=env,cwd=folder,stdout=log,stderr=sp.STDOUT,timeout=30,check=True)
        def wait(kind, value=True, timeout=90):
            deadline=time.monotonic()+timeout
            while signalled(gate,kind)!=value:
                if proc.poll() is not None or time.monotonic()>deadline:
                    raise RuntimeError(f'Host stopped or timed out waiting for {kind}={value}')
                time.sleep(.05)
        proc=sp.Popen(args,env=env,cwd=folder,stdout=log,stderr=sp.STDOUT)
        try:
            wait('allow')
            # Wait for a present before asking the private host to park.
            deadline=time.monotonic()+60
            while 'First interactive frame' not in (folder/'run.log').read_text(errors='replace'):
                if proc.poll() is not None or time.monotonic()>deadline:
                    raise RuntimeError('No first presentation')
                time.sleep(.05)
            assert studios()=={proc.pid}
            assert signalled(gate,'foreground')
            command([STUDIO,'--isla-test-park'])
            wait('parked')
            with private_device(gate) as lease:
                assert lease.control=={proc.pid}
                assert signalled(gate,'released')
                print('Host unloaded its scene and Vulkan renderer',flush=True)
                marker=folder/'worker.ready'
                def wake():
                    for _ in range(300):
                        if marker.exists(): break
                        time.sleep(.01)
                    command(args)
                worker=threading.Thread(target=wake)
                worker.start()
                try:
                    run_render(lease,[sys.executable,'-c',
                        'from pathlib import Path; import time; Path("worker.ready").touch(); time.sleep(30)'],
                        cwd=folder,commands='',log=log,timeout=15)
                    raise AssertionError('The worker did not yield')
                except Preempted:
                    assert marker.exists() and not signalled(gate,'released')
                    print('Wake preempted the private worker',flush=True)
                finally:
                    worker.join(30)
            wait('foreground')
            deadline=time.monotonic()+120
            while 'Shortcut request to interactive frame' not in (folder/'run.log').read_text(errors='replace'):
                if proc.poll() is not None or time.monotonic()>deadline:
                    raise RuntimeError('No presentation after resume')
                time.sleep(.05)
            assert not signalled(gate,'parked')
            rows=(folder/'run.log').read_text(errors='replace').splitlines()
            poses=[line.split('player at ')[1] for line in rows if 'player at ' in line]
            assert len(poses)==2 and poses[0]==poses[1], poses
            print('Player position restored',poses[0],flush=True)
            command([STUDIO,'--isla-test-park'])
            wait('parked')
            command([STUDIO,'--isla-upgrade'])
            assert proc.wait(timeout=60)==0
            print('PASS exclusive handoff, preemption, resume, second park and exit',flush=True)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=30)


if __name__=='__main__':
    verify()
