"""Fixed road cameras for the desktop pack, independent of the active Studio camera."""
from wide_front import *
from ready_pour import remaining
folder=lab/'asphalt'
folder.mkdir(exist_ok=True)
angles={'Aggregate':'86.64,-.306,25.78 86.49,-.482,25.55 41','Gutter':'87.68,-.158,26.72 86.08,-.406,25.17 31','Traffic':'89.87,1.16,29.87 84.91,-.35,25.62 25','Across':dict(views)['House']}
angles['Break']='86.47,.048,27.48 85.95,-.488,26.77 32'
angles['Along']='88.41,-.17,27.40 85.72,-.39,26.42 34'
angles['Patches']='80.35,1.14,27.12 84.04,-.36,26.03 27'
angles['Street']='91.04,5.75,35.13 87.83,-.31,26.27 20'
angles['Repair']='83.94,.47,26.57 82.43,-.46,25.87 32'
def capture(label):
    digest=hashlib.sha256((lab/'assets/isla_vista/block.gltf').read_bytes()).hexdigest()
    receipt=folder/(label+'.json')
    receipt.write_text(json.dumps(dict(scene=digest,angles=angles),indent=2))
    args=[root/'build-fast/cybrvybe_engine.exe',*'--scene isla-vista --cam-preset 32 --realtime --daemon --width 1536 --height 1024 --scale 1 --dlss rr'.split()]
    cmds=['scale 1']
    group=list(angles.items())[4:6] if label=='survey' else list(angles.items())+[('Repeat',angles['Gutter'])]
    if label=='after':
        group=sorted(group,key=lambda k:['Street','Traffic','Break','Patches','Repair','Along','Across','Gutter','Aggregate','Repeat'].index(k[0]))
    for key,cam in group:
        cmds+=['cam '+cam,'shot static 36 '+(folder/f'{label}-{key}.png').as_posix()]
    cmds+=['quit','']
    with exclusive(root/'build-fast/frontage-gpu.lock',timeout=1400):
        while remaining()<10.0:time.sleep(5)
        with (folder/(label+'.log')).open('w') as log:
            sp.run(args,cwd=lab,stdout=log,stderr=sp.STDOUT,input='\n'.join(cmds),text=True,timeout=1200,check=True)
    assert (folder/(label+'.log')).read_text(errors='replace').count('OK shot')==len(group)
    assert digest==hashlib.sha256((lab/'assets/isla_vista/block.gltf').read_bytes()).hexdigest()
    print('Verified renders',len(group),label,digest[:12])
if __name__=='__main__':capture(sys.argv[1])
