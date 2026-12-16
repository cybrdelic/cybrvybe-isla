"""Pair headless renders using the same GPU, live scene assets and renderer."""
from cloud_run import studio_assets,check_pack,lab,result
from publish_studio import BUILD,ROOT,CLI,digest,exclusive
import shutil,subprocess as sp,os,re,json,sys,time
from pathlib import Path

before=result/'studio-20261213-124511/after/shaders'
views={
 'house':'88.94,2.17,31.61 88.51,1.98,16.16 25',
 'edge':'88.94,2.17,31.61 88.51,1.98,16.16 25',
 'porch':'94.45,1.08,19.96 95.55,1.02,15.3 21.5',
 'bank':'88.94,2.17,31.61 94,11,17 31',
 'street':'81.35,1.65,30.1 140.2,4.75,30.4 30',
 'glass':'91.48,1.55,20.38 93.85,1.48,15.3 36',
 'walk':'91.52,.41,25.72 87.52,-.04,23 20',
 'wet':'91.52,.41,25.72 87.52,-.04,23 20',
 'clear':'88.94,2.17,31.61 88.51,1.98,16.16 25',
}
def inventory(src):
    return {p.name:digest(p) for p in src.iterdir() if p.is_file() and p.suffix in
        {'.comp','.glsl','.vert','.frag','.rgen','.rmiss','.rchit','.rahit'}}
def run(tag,resume=False):
    dest=lab/'light'/tag
    dest.mkdir(parents=True,exist_ok=resume)
    private=dest/'shaders'
    cache=private/'.cache'
    cache.mkdir(parents=True,exist_ok=resume)
    shutil.copy2(BUILD/'shaders/.cache/vulkan_pipelines.bin',cache)
    if not resume:shutil.copytree(studio_assets,dest/'assets',copy_function=os.link)
    assets=check_pack(dest/'assets')
    meta=dict(assets=assets,engine=digest(CLI),cameras=views)
    if resume:
        saved=json.loads((dest/'settings.json').read_text())
        assert all(saved[k]==v for k,v in meta.items())
        meta=saved
        assert inventory(private)==meta['after']==inventory(ROOT/'shaders')
        meta['resumed']=True
    else:
        assert assets==check_pack(studio_assets)
    def load(label,source):
        shaders=inventory(source)
        snap=dest/label
        snap.mkdir()
        for name in shaders:
            shutil.copy2(source/name,snap/name)
            shutil.copy2(snap/name,private/name)
        assert inventory(private)==shaders
        meta[label]=shaders
        (dest/'settings.json').write_text(json.dumps(meta,indent=2))
    if not resume:load('before',before)
    args=[CLI,*'--scene isla-vista --cam-preset 32 --width 896 --height 672 --scale 1 --realtime --daemon --dlss rr'.split()]
    logpath=dest/('resume.log' if resume else 'run.log')
    with exclusive(BUILD/'frontage-gpu.lock'),logpath.open('w') as log:
        assert digest(CLI)==meta['engine']
        proc=sp.Popen(args,cwd=dest,stdin=sp.PIPE,stdout=log,stderr=sp.STDOUT,text=True)
        def send(cmd):
            proc.stdin.write(cmd+'\n')
            proc.stdin.flush()
        def wait(key):
            end=time.monotonic()+1300
            while True:
                data=logpath.read_text(errors='replace')
                if 'ERR ' in data or proc.poll()!=None or time.monotonic()>end:raise RuntimeError(key)
                if key in data:break
                time.sleep(.6)
        def capture(label):
            send('weather 0 0 0')
            for key,cam in views.items():
                if key=='wet':send('weather 0 .82 .36')
                if key=='clear':send('weather 0 0 0')
                cover=0 if key=='clear' else .53 if key in ('edge','porch','street','walk','wet') else .34
                send('cam '+cam)
                send(f'daylight 16000 132000 {cover}')
                if key=='house':send(f'shot static 16 {label}_warm.png')
                for i in range(3 if key in ('edge','bank') else 1):
                    send(f'shot static 24 {label}_{key}{i}.png')
            wait(f'-> {label}_clear0.png')
            print(label,'captured',flush=True)
        try:
            send('scale 1')
            if not resume:
                capture('before')
                load('after',ROOT/'shaders')
                send('reload')
                wait('OK reload')
            capture('after')
        finally:
            if proc.poll() is None:
                send('quit')
                proc.wait(timeout=180)
        assert proc.returncode==0
    assert check_pack(dest/'assets')==assets
    meta['studio_matches']=assets==check_pack(studio_assets)
    text=(dest/'run.log').read_text(errors='replace')
    if resume:text+=logpath.read_text(errors='replace')
    meta['ms']={name:float(ms)/24 for ms,name in re.findall(r'OK shot static frames=24 wall_ms=(\d+) -> (\w+).png',text)}
    assert len(meta['ms'])==26
    (dest/'settings.json').write_text(json.dumps(meta,indent=2))
    print('Studio matches',meta['studio_matches'],meta['ms'])
if __name__=='__main__':run(sys.argv[1],'--resume' in sys.argv)

