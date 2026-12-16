"""Fixed cameras for the installed 6570 frontage. No viewport input."""
from pathlib import Path
import subprocess as sp,json,sys,hashlib,time
from PIL import Image,ImageDraw
from publish_studio import exclusive
root=Path(__file__).resolve().parents[3]
lab=root/'renders/6570/growth'
out=lab/'street-set'
out.mkdir(exist_ok=True)
views=[
    ('Together','89.62,0.43,25.88 85.91,0.085,23.02 23'),
    ('House','92.63,1.68,34.57 88.21,2.98,18.07 19'),
    ('Promenade','101.6,1.34,31.2 85.54,2.05,22.1 25'),
    ('Sidewalk','88.8,0.265,25.33 85.14,0.066,23.11 28'),
    ('Reverse','79.26,0.96,25.32 88.07,1.26,22.12 24.5'),
    ('Across','84.76,1.64,33.41 89.54,2.71,18.02 18.5'),
    ('Joint','88.47,1.02,25.89 86.55,-0.08,23.29 24'),
    ('Block','107.32,2.36,33.34 84.5,2.70,22.86 29'),
    ('Threshold','89.13,0.65,24.35 86.31,0.12,22.31 32'),
]
def shoot():
    scene=lab/'assets/isla_vista/block.gltf'
    digest=hashlib.sha256(scene.read_bytes()).hexdigest()
    assert not (scene.parent/'.publishing').exists()
    args=[root/'build-fast/cybrvybe_engine.exe',*'--scene isla-vista --cam-preset 32 --realtime --daemon --width 1536 --height 1024 --scale 1 --dlss rr'.split()]
    cmds=['scale 1']
    for name,cam in views:
        cmds+=['cam '+cam,'shot static 36 '+(out/(name+'.png')).as_posix()]
    cmds+=['quit','']
    (out/'cameras.json').write_text(json.dumps(dict(scene=digest,views=views),indent=2))
    with exclusive(root/'build-fast/frontage-gpu.lock'),(out/'engine.log').open('w') as log:
        r=sp.run(args,cwd=lab,stdout=log,stderr=sp.STDOUT,text=True,input='\n'.join(cmds),timeout=850)
    text=(out/'engine.log').read_text(errors='replace')
    print('Renderer exit',r.returncode,'shots',text.count('OK shot'),flush=True)
    if r.returncode:print(text[-470:]);sys.exit(1)
    assert text.count('OK shot')==len(views)
def sheets():
    sheet=Image.new('RGB',(1350,978),'#18191a');d=ImageDraw.Draw(sheet)
    for i,(name,cam) in enumerate(views):
        path=out/(name+'.png')
        if not path.is_file():continue
        with Image.open(path) as im:
            im=im.convert('RGB')
            assert im.size==(1536,1024)
            im.save(out/(name+'.jpg'),quality=96,subsampling=0)
            im.thumbnail((444,296),Image.Resampling.LANCZOS)
            x=i%3*450+3;y=i//3*326+3
            sheet.paste(im,(x,y));d.text((x+6,y+299),name,fill='white')
    sheet.save(out/'preview.jpg',quality=90)
if __name__=='__main__':
    if '--sheet' not in sys.argv:shoot()
    sheets()
