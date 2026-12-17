"""All GPU passes are private. Never change the active Studio."""
import sys,time,subprocess,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from studio_queue import reserve,GPU
engine=here.parents[3]
root=engine/'renders/6570/growth/pavement-lab'
exe=Path('C:/Program Files/Blender Foundation/Blender 4.5/blender.exe')
mode=sys.argv[1];nums=sys.argv[2:]
logpath=root/(mode+'-'+nums[0]+'.log')
for k in nums:
    if k in ('installed','toe'):
        assert nums==[k]
        continue
    until=time.monotonic()+650
    while not (root/('surface-'+k+'.json')).is_file():
        if time.monotonic()>until:raise RuntimeError(f'stage {k} not ready')
        time.sleep(3)
from render_priority import run_render
with reserve(engine/'build-fast',[GPU],label='Cycles fracture verification',private=True) as device:
    with logpath.open('w') as log:
        result=run_render(device,[exe,'--background','--factory-startup','-t','6','--python-exit-code','11','--python',here/'cycles.py','--',mode,*nums],commands='',log=log,timeout=1650)
lines=logpath.read_text(errors='replace').splitlines()
print([l for l in lines if l.startswith(('DEVICE','CAPTURE'))])
if result:
    print(*lines[-12:],sep='\n')
    sys.exit(result)
from PIL import Image
for p in root.glob(mode+'-*.png'):
    with Image.open(p) as im:
        im.convert('RGB').save(p.with_suffix('.jpg'),quality=94,subsampling=0)
