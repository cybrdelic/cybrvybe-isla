"""Fixed cameras and repeated, interleaved headless measurements on a frozen growth export."""
import json,os,re,shutil,subprocess as sp,sys,statistics
from pathlib import Path
from publish_studio import BUILD,ROOT,exclusive,CLI,STUDIO,digest
LAB=ROOT/'renders/6570/weather'
def main(name):
    dest=LAB/'coast'/name
    dest.mkdir(parents=True,exist_ok=True)
    if not (dest/'assets').exists():
        shutil.copytree(LAB/'assets',dest/'assets',copy_function=os.link)
    private=dest/'shaders'
    private.mkdir(exist_ok=True)
    cache=private/'.cache'
    cache.mkdir(exist_ok=True)
    source=ROOT/'shaders'
    for file in source.iterdir():
        if file.is_file():shutil.copy2(file,private/file.name)
    pipe=BUILD/'shaders/.cache/vulkan_pipelines.bin'
    if pipe.exists() and not (cache/pipe.name).exists():shutil.copy2(pipe,cache/pipe.name)
    meta={'exe':digest(CLI),'shader':{f.name:digest(f) for f in private.iterdir() if f.is_file()},'pack':digest(dest/'assets/isla_vista/block.gltf')}
    (dest/'revision.json').write_text(json.dumps(meta,indent=2))
    views={'porch':'94.45,1.08,19.96 95.55,1.02,15.3 21.5',
           'palm':'83.54,1.23,26.92 87.05,2.88,17.78 25',
           'coast':'81.35,1.65,30.1 140.2,4.75,30.4 30',
           'sky':'88.94,2.17,31.61 88.5,9,16.2 23'}
    commands=['scale 1']
    def shoot(tag):commands.append('shot static 32 '+tag+'.png')
    shoot('warm')
    for i in range(3):shoot('street'+str(i))
    for k,cam in views.items():
        commands.append('cam '+cam)
        for i in range(3 if k in ['porch','palm'] else 1):shoot(k+str(i))
    commands+=['daylight 16000 132000 0']
    shoot('clear')
    commands+=['daylight 16000 132000 .65']
    shoot('overcast')
    args=[CLI,*'--scene isla-vista --cam-preset 32 --width 960 --height 720 --scale 1 --realtime --daemon --dlss rr'.split()]
    print('Studio status',sp.call([STUDIO,'--isla-status']),flush=True)
    with (dest/'run.log').open('w') as f:
        sp.run(args,input='\n'.join(commands+['quit','']),text=True,cwd=dest,stdout=f,stderr=sp.STDOUT,check=True,timeout=2100)
    log=(dest/'run.log').read_text(errors='replace')
    times={n:int(t) for t,n in re.findall(r'OK shot .*?wall_ms=(\d+) -> (\w+).png',log)}
    assert len(times)==14 and 'ERR ' not in log
    (dest/'timings.json').write_text(json.dumps(times,indent=2))
    print(times)
if __name__=='__main__':
    with exclusive(BUILD/'frontage-gpu.lock'):main(sys.argv[1])

