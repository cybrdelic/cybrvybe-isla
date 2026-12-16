"""Paired renders using frozen geometry, with no commands sent to the editor."""
from publish_studio import BUILD,ROOT,CLI,STUDIO,digest,exclusive
from pathlib import Path
import json,subprocess as sp,shutil,os,sys,re
lab=ROOT/'renders/6570/weather'
result=lab/'cloud'
studio_assets=ROOT/'renders/6570/growth/assets'

def check_pack(folder):
    p=folder/'isla_vista'
    if (p/'.publishing').exists():
        raise RuntimeError('Studio scene is being updated')
    scene=json.loads((p/'block.gltf').read_bytes())
    files=['block.gltf','cameras.txt','finishes.json',*(img['uri'] for img in scene['images'] if 'uri' in img)]
    return {name:digest(p/name) for name in sorted(set(files))}

def render(label,base=result,shader_source=None):
    dest=base/label
    dest.mkdir(parents=True,exist_ok=True)
    if not (dest/'assets').exists():
        shutil.copytree(studio_assets,dest/'assets',copy_function=os.link)
    assets=check_pack(dest/'assets')
    if assets!=check_pack(studio_assets):
        raise RuntimeError('Outdated scene or textures. Run cloud_run.py --current for a fresh pair.')
    private=dest/'shaders'
    private.mkdir(exist_ok=True)
    cache=private/'.cache'
    cache.mkdir(exist_ok=True)
    for p in (shader_source or ROOT/'shaders').iterdir():
        if p.is_file() and p.suffix in ['.glsl','.rgen','.rchit','.rahit','.rmiss','.comp','.frag','.vert']:
            if not (private/p.name).exists():shutil.copy2(p,private/p.name)
    if not (cache/'vulkan_pipelines.bin').exists():
        shutil.copy2(BUILD/'shaders/.cache/vulkan_pipelines.bin',cache/'vulkan_pipelines.bin')
    meta={'exe':digest(CLI),'pack':digest(dest/'assets/isla_vista/block.gltf'),'shader':{p.name:digest(p) for p in private.iterdir() if p.is_file()}}
    meta['assets']=assets
    (dest/'revision.json').write_text(json.dumps(meta,indent=2))
    cmds=['scale 1']
    def shot(name,cam=None,cover=.34):
        if cam:cmds.append('cam '+cam)
        cmds.extend([f'daylight 16000 132000 {cover}',f'shot static 32 {name}.png'])
    shot('warm')
    shot('house')
    for i in range(3):shot('edge'+str(i),cover=.53)
    shot('porch','94.45,1.08,19.96 95.55,1.02,15.3 21.5',.53)
    shot('road','81.35,1.65,30.1 140.2,4.75,30.4 30',.53)
    shot('sky','88.94,2.17,31.61 88.5,9,16.2 23')
    shot('bank','88.94,2.17,31.61 94,11,17 31')
    shot('clear',cover=0)
    shot('overcast',cover=.65)
    shot('walk','88.94,1.40,26.9 89.6,-.35,22.25 37',.53)
    args=[CLI,*'--scene isla-vista --cam-preset 32 --width 960 --height 720 --scale 1 --realtime --daemon --dlss rr'.split()]
    with exclusive(BUILD/'frontage-gpu.lock'):
        print('Active editor status',sp.call([STUDIO,'--isla-status']),flush=True)
        with (dest/'run.log').open('w') as f:
            sp.run(args,cwd=dest,stdout=f,stderr=sp.STDOUT,text=True,input='\n'.join(cmds+['quit','']),check=True,timeout=2100)
    log=(dest/'run.log').read_text(errors='replace')
    times={n:int(t) for t,n in re.findall(r'OK shot .*?wall_ms=(\d+) -> (\w+).png',log)}
    assert len(times)==12 and 'ERR ' not in log
    if assets!=check_pack(dest/'assets') or digest(CLI)!=meta['exe']:
        raise RuntimeError('Capture inputs changed during render')
    (dest/'timings.json').write_text(json.dumps(times,indent=2))
    print(times)
if __name__=='__main__':
    if sys.argv[1:] == ['--current']:
        import time
        base=result/('studio-'+time.strftime('%Y%m%d-%H%M%S'))
        print(base,flush=True)
        for label in ('before','after'):
            render(label,base,result/label/'shaders')
        if check_pack(studio_assets)!=check_pack(base/'after/assets'):
            raise RuntimeError('Studio has changed since capture')
    else:
        render(sys.argv[1])

