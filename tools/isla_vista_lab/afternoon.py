"""Compare 6570 lighting at fixed geometry. Only the requested proof directory is written."""
import json, os, re, subprocess as sp, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'renders/6570/afternoon'
STUDY = OUT.parent / 'growth'
EXE = ROOT / 'build-fast/cybrvybe_engine.exe'
OUT.mkdir(exist_ok=True, parents=True)
# Elevating the eye reveals lawn. Keep the upper roof near 28% and the top
# of the wall near 74%. Too low hides the grass, too high exposes the balcony deck.
CAMERAS = {
    'street': '88.94,2.17,31.61 90.34,2.91,19.75 20.35',
    'edge': '89.1,0.32,23.58 85.1,0.52,21.86 23',
    'porch': '94.8,1.02,19.12 95.23,1.05,15.39 24',
}
# More grazing sun should move the post shadow to the right. Keep indirect light
# in shaded windows. A zero fill would crush leaves. Test bright and dark brackets.
PROFILES = {
    'original': '',
    'control': '',
    'air': '',
    'noon': '--sun-dir 0.257,0.784,0.565',
    'clear': '',
    'bare': '--sky-exposure 0',
    'west': '--sun-dir -0.664,0.515,0.542 --sun-color 1,0.86,0.70 --sun-intensity 129000 --env-intensity 14500 --exp-comp 2.18 --contrast 1.09 --saturation 1.13',
    'low': '--sun-dir -0.77,0.362,0.525 --sun-color 1,0.78,0.56 --sun-intensity 113000 --env-intensity 11600 --exp-comp 2.37 --contrast 1.07 --saturation 1.11',
    'coast': '--sun-dir -0.713,0.451,0.537 --sun-color 1,0.846,0.666 --sun-intensity 123000 --env-intensity 15800 --exp-comp 2.16',
}
FRAMING = {
    'street': '88.94,2.17,31.61 90.40,2.85,19.75 19.15',
    'edge': '91.52,0.41,24.33 87.52,0.11,21.98 21.5',
    'porch': '94.45,1.08,19.96 95.55,1.02,15.3 21.5',
}

def sky(folder):
    """Continuous diffuse sky with a broad aureole pointing at the analytic sun.

    Values use the local probe's radiance scale. No disk to double-count sunlight.
    Sample pixel centers and blend into a matte ground return at the horizon.
    """
    import cv2, numpy as np
    v,u=np.mgrid[:512,:1024].astype('f')
    az=((u+.5)/1024-.5)*2*np.pi
    el=(.5-(v+.5)/512)*np.pi
    y=np.sin(el)
    sun=np.array([-.713,.451,.537])
    sun/=np.linalg.norm(sun)
    mu=np.clip(np.cos(el)*(sun[0]*np.cos(az)-sun[2]*np.sin(az))+sun[1]*y,-1,1)
    horizon=np.exp(-np.maximum(y,0)*6.2)
    sky=np.array([.022,.084,.252])*(1+.44*mu**2)[...,None]
    sky+=np.array([.138,.193,.246])*horizon[...,None]
    sky+=np.array([.52,.454,.373])*np.exp(8*(mu-1))[...,None]
    sky+=np.array([.59,.473,.318])*np.exp(61*(mu-1))[...,None]
    ground=np.array([.109,.095,.078])
    field=ground+(sky-ground)*np.clip((y+.05)/.052,0,1)[...,None]
    if not np.isfinite(field).all() or field.min()<0:
        raise ValueError('Invalid sky radiance')
    path=folder/'afternoon.hdr'
    if not cv2.imwrite(str(path),field[:,:,::-1].astype('f')):
        raise IOError(path)
    return path

def run(name):
    folder = OUT/name
    folder.mkdir(exist_ok=True)
    args = [EXE, *'--scene isla-vista --cam-preset 17 --width 960 --height 720 --scale 1 --realtime --daemon --dlss rr'.split(), *PROFILES[name].split()]
    if name=='coast':
        args+=['--env-map',str(sky(folder))]
    env=os.environ.copy()
    env['CYBR_ISLA_BASELINE_SKY']='1'
    cameras = FRAMING if name in ('coast','control') else CAMERAS
    cwd=STUDY
    if name in ('air','noon','clear','bare'):
        cwd=OUT/'frozen'
        assert (cwd/'assets/isla_vista/block.gltf').is_file()
        if name!='clear':
            env.pop('CYBR_ISLA_BASELINE_SKY')
        cameras=dict(FRAMING,edge='91.52,0.41,25.72 87.52,-0.04,23 20')
    cmds = ['scale 1']
    def shot(label):
        cmds.append(f'shot static 40 {folder.as_posix()}/{label}.png')
    shot('fixed')
    for key,cam in cameras.items():
        cmds.append('cam '+cam)
        shot(key)
    cmds.append('cam '+cameras['street'])
    for i in range(3):
        shot('repeat'+str(i))
    with (folder/'render.log').open('w') as f:
        sp.run(args,cwd=cwd,env=env,text=True,input='\n'.join(cmds+['quit','']),stdout=f,stderr=sp.STDOUT,check=True,timeout=300)
    log=(folder/'render.log').read_text(errors='replace')
    assert 'ERR ' not in log and log.count('OK shot')==7 and log.count('OK cam')==4
    ms=[int(v) for v in re.findall(r'OK shot .*?wall_ms=(\d+)',log)]
    (folder/'settings.json').write_text(json.dumps(dict(args=list(map(str,args)),commands=cmds,wall_ms=ms),indent=2))
    print(name,ms,flush=True)

if __name__=='__main__':
    for profile in sys.argv[1:]:
        run(profile)
