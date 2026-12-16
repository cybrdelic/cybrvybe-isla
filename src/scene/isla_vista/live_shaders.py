"""Publish shaders under the shared build lock. No GUI input or host replacement."""
import json, shutil, subprocess as sp, time

def publish(root,build,studio,cli,digest,check,verify_only=False):
    src=root/'shaders'
    dst=build/'shaders'
    stage=build/'shader-check'
    work=stage/'shaders'
    work.mkdir(parents=True,exist_ok=True)
    def inventory(folder):
        return {p.name:digest(p) for p in folder.iterdir() if p.suffix in
                {'.glsl','.rgen','.rahit','.rchit','.rmiss','.comp','.vert','.frag'} and p.is_file()}
    source=inventory(src)
    for name in source:shutil.copy2(src/name,work/name)
    for stale in inventory(work).keys()-source.keys():
        (work/stale).unlink()
    check(source,inventory(work))
    with (stage/'check.log').open('w') as log:
        sp.run([cli,'--self-test'],cwd=stage,stdout=log,stderr=sp.STDOUT,check=True,timeout=240)
    check(source,inventory(src))
    if verify_only:
        print('Verified',len(source),'shader files')
        return
    status=sp.call([studio,'--isla-status'])
    if status not in (0,3):raise RuntimeError('Studio status unavailable')
    state=build/'live-shaders.json'
    previous=inventory(dst)
    changed=[name for name in source if source[name]!=previous.get(name)]
    saved=stage/'previous'
    saved.mkdir(exist_ok=True)
    def install(folder,name):
        tmp=dst/(name+'.pending')
        shutil.copy2(folder/name,tmp)
        tmp.replace(dst/name)
    applied=[]
    def reload():
        rc=sp.call([studio,'--isla-reload'])
        if rc: raise RuntimeError(f'Studio did not acknowledge shader revision (code {rc})')
    try:
        for name in changed:
            if name in previous:shutil.copy2(dst/name,saved/name)
            install(work,name)
            applied.append(name)
        check(source,{name:digest(dst/name) for name in source})
        if changed:
            from pipeline_seed import seed
            try:
                seed(build)
            except OSError as exc:
                print("Keeping current shader cache",exc)
        if status==0:reload()
    except Exception:
        for name in reversed(applied):
            if name in previous:install(saved,name)
            else:(dst/name).unlink(missing_ok=True)
        if applied and status==0 and sp.call([studio,'--isla-status'])==0:
            reload()
        raise
    pending=state.with_suffix('.pending')
    pending.write_text(json.dumps(dict(time=time.time(),live=status==0,files=source),indent=2))
    pending.replace(state)
    print('Renderer acknowledged' if status==0 else 'Studio idle, installed',
          len(source),'shaders,',len(changed),'changed')

