"""Exercise contention and abandoned tickets in a sandbox, without a renderer."""
from pathlib import Path
import os, sys, subprocess, time, tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/scene/isla_vista'))
from studio_queue import GPU,PUBLISH,reserve,status,signalled


def worker(folder,role):
    with reserve(folder,[GPU,PUBLISH] if role=='both' else [GPU],timeout=60,label=role):
        with (folder/'order').open('a') as log:
            log.write(role+'\n')
        if role=='crash':
            os._exit(9)
        time.sleep(.2)


def verify(folder):
    children=[]
    with reserve(folder,[GPU],label='first'):
        # The other resource is free until a joint request arrives.
        with reserve(folder,[PUBLISH],timeout=0,label='independent'):
            assert len(status(folder))==2
        for role in ('crash','both','last'):
            proc=subprocess.Popen([sys.executable,__file__,str(folder),role])
            children.append(proc)
            end=time.monotonic()+20
            while len(status(folder))!=len(children)+1:
                if time.monotonic()>end or proc.poll() is not None:
                    raise RuntimeError(role)
                time.sleep(.025)
        assert [j['tool'] for j in status(folder)]==['first','crash','both','last']
        assert [j['state'] for j in status(folder)]==['running','waiting','waiting','waiting']
    assert [p.wait(timeout=60) for p in children]==[9,0,0]
    assert (folder/'order').read_text().splitlines()==['crash','both','last']
    assert status(folder)==[]
    print('PASS independent work, FIFO, combined reservation, crash recovery, empty queue')


def verify_gate(folder):
    probe=Path(__file__).resolve().parents[1]/'out/agents/gate-check/probe.exe'
    probe.parent.mkdir(exist_ok=True,parents=True)
    subprocess.run(r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul && '
                   r'cl /nologo /std:c++20 /EHsc /DNOMINMAX /DWIN32_LEAN_AND_MEAN /Isrc '
                   r'scripts\check_agent_control.cpp user32.lib /Foout\agents\gate-check\probe.obj '
                   r'/Feout\agents\gate-check\probe.exe',cwd=probe.parents[3],shell=True,check=True)
    folder.mkdir()
    def blocked(profile=False):
        try:
            with reserve(folder,[GPU],timeout=0,profile=profile):
                raise AssertionError('GPU unexpectedly allowed')
        except TimeoutError:
            pass
    with subprocess.Popen([probe,folder],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as host:
        def send(cmd):
            print(cmd,file=host.stdin,flush=True)
            result=host.stdout.readline().strip()
            if not result:
                raise RuntimeError('Probe stopped at '+cmd)
            return result
        try:
            assert send('state')=='0 0 0'
            blocked()
            with reserve(folder,[GPU],desktop=True,timeout=0): pass
            with reserve(folder,[GPU,PUBLISH],cpu_only=True,timeout=0):
                assert 'workers=0' in send('status')
            child=subprocess.Popen([sys.executable,__file__,str(folder),'both'])
            try:
                deadline=time.monotonic()+30
                while not status(folder):
                    if time.monotonic()>deadline: raise RuntimeError('No blocked worker')
                    time.sleep(.05)
                assert 'waiting=1' in send('status')
                with reserve(folder,[PUBLISH],timeout=0): pass
                assert send('on')=='1 0 0'
                assert signalled(folder,'allow') and signalled(folder,'foreground')
                blocked()
                blocked(profile=True)
                assert send('lock')=='1 0 0'
                assert child.poll() is None
                assert send('park')=='1 1 0'
                assert not signalled(folder,'foreground')
                assert child.wait(timeout=20)==0
                (folder/'order').unlink()
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait()
            assert send('lock')=='1 1 1'
            blocked()
            blocked(profile=True)
            send('release')
            with reserve(folder,[GPU],label='Profile probe',timeout=0,profile=True):
                assert send('lock')=='1 1 0'
                with subprocess.Popen([sys.executable,'-c','import sys;sys.stdin.read()'],stdin=subprocess.PIPE) as child:
                    row=send('status')
                    print(row)
                    assert 'occupied=1' in row and 'Profile probe '+str(child.pid) in row
                assert 'Profile probe '+str(child.pid) not in send('status')
                send('wake')
                assert not signalled(folder,'parked')
                send('off')
                assert status(folder)[0]['gate']=='Draining current job'
            blocked()
            print('Windows local-memory API',send('memory'))
            send('on')
            send('park')
            verify(folder)
        finally:
            print('quit',file=host.stdin,flush=True)
    assert host.returncode==0
    blocked()
    print('PASS default off, queued wake, CPU bypass, cross-language lock, profile exclusion, worker visibility and exit')


if __name__=='__main__':
    if len(sys.argv)>1:
        worker(Path(sys.argv[1]),sys.argv[2])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            verify_gate(Path(tmp)/'test-gate')
