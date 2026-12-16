"""One GPU session. Matched captures from the actual growth pack, private shader copies only."""
from wide_front import *
from ready_pour import remaining
import shutil,os
test=lab/'street-detail'
test.mkdir(exist_ok=True)
cams=dict(views)
def setup():
    shaders=root/'build-fast/shaders'
    private=test/'shaders'
    shutil.copytree(shaders,private,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.cache'))
    return private/'rt_shared.glsl'
def run():
    dest=setup()
    base=dest.read_text()
    while remaining()<10.75:time.sleep(5)
    cmd=[root/'build-fast/cybrvybe_engine.exe',*'--scene isla-vista --cam-preset 32 --realtime --daemon --width 1536 --height 1024 --scale 1 --dlss rr'.split()]
    with exclusive(root/'build-fast/frontage-gpu.lock'),(test/'trials.log').open('w') as log:
        proc=sp.Popen(cmd,cwd=test,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,errors='replace')
        def send(line=''):
            if line:proc.stdin.write(line+'\n');proc.stdin.flush()
            while True:
                value=proc.stdout.readline()
                if not value:raise RuntimeError(('Engine closed',proc.poll()))
                log.write(value);log.flush()
                if value.startswith('ERR'):raise RuntimeError(value)
                if value.startswith(('READY','OK ')):return
        def render(tag,shots=('Joint','Together')):
            for shot in shots:
                send('cam '+cams[shot])
                send(f'shot static 36 {tag}-{shot}.png')
                print(tag,shot,flush=True)
        try:
            send();send('scale 1')
            render('control');render('repeat')
            send('dlss off');render('native')
            send('dlss rr');send('daylight 6400 132000 0.34');render('lowfill')
            send('daylight 16000 132000 0.34')
            assert 'float albScale = ' not in base or 'float normScale =' in base
            assert 'vec2 adx = dUVdx' in base
            for tag,factor in [('fine',.5),('coarse',2.)]:
                dest.write_text(base.replace('vec2 adx = dUVdx',f'albScale *= {factor}; normScale *= {factor};\n        vec2 adx = dUVdx'))
                send('reload')
                render(tag)
            dest.write_text(base);send('reload');render('restored',('Joint',))
            send('quit');proc.wait(timeout=120)
        finally:
            dest.write_text(base)
            proc.stdin.close()
            if proc.poll() is None:proc.wait(timeout=150)
if __name__=='__main__':run()
