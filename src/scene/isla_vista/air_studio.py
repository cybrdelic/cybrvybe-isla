"""Regression tour of the shared Studio executable. Never opens a second editor."""
from pathlib import Path
import os, subprocess as sp, sys
from PIL import Image

root = Path(__file__).resolve().parents[3]
out = root/'renders/6570/afternoon'
if sys.argv[1:] != ['--proof']:
    raise SystemExit('Use --proof for the test tour. Open Isla Vista using the usual desktop shortcut.')
live = os.environ.get('VERIFY_LIVE_GEOMETRY')=='1'
folder = out.parent/'growth' if live else out/'frozen'
if (folder/'assets/isla_vista/.publishing').exists():
    raise SystemExit('Export in progress')
proof_dir=out/'combined' if live else out
if os.environ.get('VERIFY_WEATHER')=='1':
    proof_dir=out.parent/'weather'/'studio'
proof_dir.mkdir(parents=True,exist_ok=True)
exe = root/'build-fast/cybrvybe_studio.exe'
status=sp.run([exe,'--isla-status']).returncode
if status==0:
    raise SystemExit('Studio in use. Skipping automated camera changes.')
if status!=3:
    raise SystemExit(f'Studio status failed ({status})')
rows=(folder/'assets/isla_vista/cameras.txt').read_text().splitlines()
first=sum(bool(line.strip()) for line in rows)
args=[exe,*'--scene isla-vista --realtime --dlss rr --width 1280 --height 960 --scale 1 --cam-preset'.split(),str(first)]
env=os.environ.copy()
env.pop('CYBR_ISLA_BASELINE_SKY',None)
def verify():
    names=['street','edge','porch','return']
    spec=';'.join(f'isla-vista:{first+i%3}={proof_dir.as_posix()}/studio-{name}.png' for i,name in enumerate(names))
    args.extend(['--studio-tour',spec,'--tour-frames','64','--no-dlss-fg'])
    with open(proof_dir/'studio.log','w') as f:
        sp.run(args,cwd=folder,env=env,stdout=f,stderr=sp.STDOUT,check=True,timeout=600)
    log=(folder/'cybrvybe_engine.log').read_text(errors='replace')
    stops=[line for line in log.splitlines() if 'Captured stop' in line]
    assert len(stops)==len(names) and '1024x384' in log
    (proof_dir/'presented.log').write_text(log)
    for name in names:
        im=Image.open(proof_dir/f'studio-{name}.png')
        print(name,im.size)
        im.convert('RGB').save(proof_dir/f'studio-{name}.jpg',quality=94)
verify()
