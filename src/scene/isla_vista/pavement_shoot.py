from pathlib import Path
import subprocess,sys,time
from studio_queue import reserve,GPU
engine=Path(__file__).resolve().parents[3]
root=engine/'renders/6570/growth/pavement-life'
blender=Path('C:/Program Files/Blender Foundation/Blender 4.5/blender.exe')
mode=sys.argv[1]
numbers=sys.argv[2:]
logpath=root/(mode+'-'+numbers[0]+'-run.log')
for i in numbers:
    assert (root/('baseline.npz' if i=='6' else f'step-{i}.npz')).is_file()
from render_priority import run_render
with reserve(engine/'build-fast',[GPU],label='Pavement service study',private=True) as device:
    with logpath.open('w') as log:
        code=run_render(device,[blender,'--background','--factory-startup','-t','6','--python-exit-code','11','--python',Path(__file__).with_name('pavement_cycles.py'),'--',mode,*numbers],commands='',log=log,timeout=1500)
lines=logpath.read_text(errors='replace').splitlines()
print([line for line in lines if line.startswith(('DEVICE','CAPTURE'))])
if code:
    print(*lines[-12:],sep='\n');sys.exit(code)
