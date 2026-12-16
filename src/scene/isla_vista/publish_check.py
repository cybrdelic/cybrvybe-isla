"""Exercise concurrent access and stale input rejection without touching Studio."""
from pathlib import Path
import subprocess, sys, tempfile, time
from publish_studio import exclusive, check, digest, BUILD

if len(sys.argv)>1:
    with exclusive(Path(sys.argv[1]),timeout=10):
        print("entered",flush=True)
        time.sleep(.4)
else:
    with tempfile.TemporaryDirectory(dir=BUILD) as d:
        path=Path(d)/'agent.lock'
        source=Path(d)/'input.txt'
        source.write_text('first')
        first={'input':digest(source)}
        child=[sys.executable,__file__,str(path)]
        for i in range(3):
            job=subprocess.Popen(child,stdout=subprocess.PIPE,text=True)
            assert job.stdout.readline().strip()=='entered'
            start=time.monotonic()
            try:
                with exclusive(path,timeout=0):
                    raise AssertionError('Two simultaneous owners')
            except TimeoutError:
                pass
            with exclusive(path,timeout=5):
                assert job.wait(timeout=5)==0
            print(f'Single writer and reacquire {i+1}: {time.monotonic()-start:.3f}s')
        check(first,dict(first))
        source.write_text('later')
        for candidate in ({'input':digest(source)},{},{**first,'extra':'a'}):
            try:
                check(first,candidate)
            except RuntimeError:
                continue
            raise AssertionError('Stale candidate passed')
        print('Rejected replaced, missing and newly added inputs')
