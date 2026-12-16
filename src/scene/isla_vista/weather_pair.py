"""One headless session. Only the test directory receives comparison branches."""
import shutil,subprocess as sp,os,re,json
from publish_studio import BUILD,ROOT,exclusive,CLI,STUDIO,digest
from PIL import Image
import numpy as np
lab=ROOT/'renders/6570/weather'
d=lab/'shaders'
out=lab/'final'
out.mkdir(exist_ok=True)
def variants():
    prior=lab/'original-cloud.glsl'
    if not prior.exists(): shutil.copy2(d/'sky.glsl',prior)
    for f in (ROOT/'shaders').iterdir():
        if f.is_file(): shutil.copy2(f,d/f.name)
    old=prior.read_text()
    def part(a,b):return old[old.index(a):old.index(b)]
    oldcloud=part('float skyHash21','float fbmClouds')+part('float marinePath','float beamFraction')
    oldcloud=oldcloud.replace('skyHash21','firstHash').replace('skyNoise2','firstNoise').replace('marinePath','firstCloud')
    oldcloud=oldcloud.replace('vec4 c = uSettings.clouds;', 'vec4 c = uSettings.clouds; c.x=.34;')
    def edit(name,a,b):
        f=d/name
        s=f.read_text()
        assert a in s,a
        f.write_text(s.replace(a,b))
    edit('sky.glsl','float marinePath(vec3 origin, vec3 dir) {',oldcloud+'''
float marinePath(vec3 origin, vec3 dir) {
    if(uSettings.clouds.x<-.55) return firstCloud(origin,dir);''')
    edit('sky.glsl','vec4 c = uSettings.clouds;\n    if(c.x','vec4 c = uSettings.clouds; c.x=.34;\n    if(c.x')
    edit('sky.glsl','float nearT=', 'if(uSettings.clouds.x<-.55) source=diffuse*.72+sunlight*(max(0.0,sunDir.y)*.21+phaseHG(c,.65)*.24)*exp(-.22*depth);\n                float nearT=')
    # Same clock, direct sun, sky and camera for both bounce estimates.
    for name in ['sky.glsl','tonemap.comp']:
        edit(name,'uSettings.time','0.0')
    oldgi='(uSettings.clouds.x<0.0 && uSettings.clouds.x>-.55)'
    edit('pathtrace_gi_body.glsl','bool coastalShade =','bool coastalShade = !'+oldgi+' &&')
    for name in ['subpath_diffuse.glsl','subpath.glsl']:
        edit(name,'beamFraction(', '('+oldgi+' ? .45 : 1.0)*beamFraction(')

def run():
    variants()
    args=[CLI,*'--scene isla-vista --cam-preset 32 --width 960 --height 720 --scale 1 --realtime --daemon --dlss rr'.split()]
    commands=['scale 1']
    def shot(name,cover,cam=None,frames=24):
        if cam:commands.append('cam '+cam)
        commands.extend([f'daylight 16000 132000 {cover}',f'shot static {frames} {out.as_posix()}/{name}.png'])
    shot('cloud-before',-.7)
    shot('cloud-after',.34)
    shot('street-before',-.34)
    porch='94.45,1.08,19.96 95.55,1.02,15.3 21.5'
    for i in range(3):
        for s,v in ([('before',-.34),('after',.34)] if i!=1 else [('after',.34),('before',-.34)]):
            shot(f'porch-{s}-{i}',v,porch)
    with (out/'engine.log').open('w') as log:
        sp.run(args,input='\n'.join(commands+['quit','']),cwd=lab,text=True,stdout=log,stderr=sp.STDOUT,
               check=True,timeout=2100,env={**os.environ,'IV_WEATHER_TEST':'after'})
    log=(out/'engine.log').read_text(errors='replace')
    assert log.count('OK shot')==9 and 'ERR ' not in log
    print(re.findall(r'wall_ms=(\d+)',log))
if __name__=='__main__':
    print('Studio status',sp.call([STUDIO,'--isla-status']),flush=True)
    with exclusive(BUILD/'frontage-gpu.lock'):
        run()

