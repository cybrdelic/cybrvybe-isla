"""Same resolution, cameras, frame counts and reconstruction as the archived nine frames."""
from wide_front import *
from street_trials import test
from ready_pour import remaining
def record(matched=False):
    manifest=json.loads((out/'cameras.json').read_text())
    assert manifest['views']==[list(v) for v in views]
    digest=hashlib.sha256((lab/'assets/isla_vista/block.gltf').read_bytes()).hexdigest()
    assert digest!=manifest['scene']
    assert digest==json.loads((root/'assets/isla_vista/frontage-build.json').read_text())['scene']
    target={'scene':digest,'settings':'1536 x 1024, 36 static frames, scale 1, DLSS RR','views':views}
    folder=test if matched else lab
    prefix='matched' if matched else 'new'
    label='matched' if matched else 'after'
    if matched:
        assert (test/'shaders/sky.glsl').is_file()
        assert (test/'shaders/rt_shared.glsl').read_bytes()==(root/'build-fast/shaders/rt_shared.glsl').read_bytes()
        target['sky']=hashlib.sha256((test/'shaders/sky.glsl').read_bytes()).hexdigest()
    (test/(label+'.json')).write_text(json.dumps(target,indent=2))
    args=[root/'build-fast/cybrvybe_engine.exe',*'--scene isla-vista --cam-preset 32 --realtime --daemon --width 1536 --height 1024 --scale 1 --dlss rr'.split()]
    cmds=['scale 1']
    for tag,group in [(prefix,views),(prefix+'-repeat',[views[0],views[6]])]:
        for name,cam in group:
            cmds+=['cam '+cam,'shot static 36 '+(test/f'{tag}-{name}.png').as_posix()]
    # Near field proof looking across the new edge and along the control joint.
    for name,cam in [('Low','87.69,-0.015,25.28 86.52,-.18,24.25 33'),('Lip','87.58,.185,24.40 86.93,-.32,23.62 36')]:
        cmds+=['cam '+cam,'shot static 36 '+(test/(('matched-' if matched else '')+name+'.png')).as_posix()]
    cmds+=['quit','']
    with exclusive(root/'build-fast/frontage-gpu.lock',timeout=1200):
        while remaining()<10.55:time.sleep(6)
        with (test/(label+'.log')).open('w') as log:
            r=sp.run(args,cwd=folder,stdout=log,stderr=sp.STDOUT,input='\n'.join(cmds),text=True,timeout=1100)
    text=(test/(label+'.log')).read_text(errors='replace')
    if matched:
        assert str(test/'shaders') in text and str(lab/'assets/isla_vista/block.gltf') in text
    print('Renderer exit',r.returncode,'shots',text.count('OK shot'),flush=True)
    if r.returncode:print(text[-450:]);sys.exit(1)
    assert text.count('OK shot')==13
if __name__=='__main__':record('--matched' in sys.argv)
