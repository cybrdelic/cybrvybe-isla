"""Verify an actual shader change in the installed Studio's hidden test session."""
import uuid
import os,re,subprocess as sp,shutil,time,json,tempfile
from pathlib import Path
from PIL import Image
from publish_studio import ROOT,BUILD,STUDIO,exclusive
from studio_queue import reserve,PUBLISH,GPU
lab=ROOT/'renders/6570/weather'
out=lab/'studio'
out.mkdir(exist_ok=True)
env={**os.environ,'CYBRVYBE_LIVE_CHECK':'1','CYBRVYBE_AGENT_SESSION':uuid.uuid4().hex}
def command(arg):
    return sp.call([STUDIO,arg],env=env,timeout=450)
def test(folder):
    shot=folder/'agent-capture.png'
    if b'--isla-reload' not in STUDIO.read_bytes():
        raise RuntimeError('Studio has not published native shader reload support yet')
    if sp.call([STUDIO,'--isla-status'])!=3:raise RuntimeError('An editor is active. No additional renderer started.')
    if command('--isla-status')!=3:raise RuntimeError('Another test is active')
    shutil.copytree(lab/'assets',folder/'assets',copy_function=os.link)
    # The on-disk program, shader directory and user's scene remain untouched.
    local=folder/'shaders'
    shutil.copytree(BUILD/'shaders',local,ignore=shutil.ignore_patterns('.cache'))
    (local/'.cache').mkdir()
    cache=BUILD/'shaders/.cache/vulkan_pipelines.bin'
    if cache.exists():shutil.copy2(cache,local/'.cache'/cache.name)
    args=[STUDIO,*'--scene isla-vista --cam-preset 32 --width 960 --height 720 --scale 1 --realtime --dlss rr --no-dlss-fg --exit-after-frames 320'.split()]
    record=folder/'cybrvybe_engine.log'
    def log():return record.read_text(errors='replace') if record.exists() else ''
    p=sp.Popen(args,cwd=folder,env=env)
    def wait(predicate):
        end=time.monotonic()+540
        while not predicate():
            if p.poll()!=None or time.monotonic()>=end: raise RuntimeError(log()[-340:])
            time.sleep(.1)
    def capture(name):
        n=log().count('Captured current view at')
        last=shot.stat().st_mtime_ns if shot.exists() else 0
        assert command('--isla-capture')==0
        wait(lambda:log().count('Captured current view at')>n and shot.stat().st_mtime_ns>last)
        with Image.open(shot) as im:
            assert im.size==(960,720)
            im.convert('RGB').save(out/(name+'.png'))
    try:
        wait(lambda:'First interactive frame' in log())
        capture('start')
        # A comment changes the source hash without changing the image.
        with (local/'tonemap.comp').open('a') as f:f.write('\n// runtime pipeline invalidation test\n')
        assert command('--isla-reload')==0
        capture('moving')
        assert command('--isla-reload')==0
        capture('end')
        assert p.wait(timeout=200)==0
        text=log()
        poses=re.findall(r'Captured current view at ([^\r\n]+)',text)
        changed=re.findall(r'Reloaded (\d+)/\d+ pipelines in ([\d.]+) ms',text)
        assert len(poses)==3 and len(set(poses))==1 and text.count('Shader reload complete')==2
        assert int(changed[-2][0])>=1 and int(changed[-1][0])==0
        info=dict(pid=p.pid,poses=poses,reloads=changed)
        (out/'verified.json').write_text(json.dumps(info,indent=2))
        print(info)
    finally:
        if record.exists():shutil.copy2(record,out/'presented.log')
        if p.poll() is None:p.terminate();p.wait(timeout=20)
if __name__=='__main__':
    with reserve(BUILD,[PUBLISH,GPU]),tempfile.TemporaryDirectory(dir=lab) as folder:
        test(Path(folder))
