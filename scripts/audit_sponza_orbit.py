"""Compare archived Sponza benchmark settings under the private solo lease."""
import argparse,json,os,subprocess as sp,tempfile,time,uuid,re
from pathlib import Path
import studio_agent as agent

def historical(folder):
    for file in ['pathtrace_gi_body.glsl','subpath_diffuse.glsl']:
        data=sp.check_output(['git','show','7540726:shaders/'+file],cwd=agent.root)
        if file=='pathtrace_gi_body.glsl':
            # The cone helper changed signatures. Inline the matching version
            # only in this private GI translation unit. Sponza has no HDR dome.
            cone=sp.check_output(['git','show','7540726:shaders/authored_diffuse_disk.glsl'],cwd=agent.root)
            data=data.replace(b'#include "authored_diffuse_disk.glsl"',cone)
        (folder/'shaders'/file).write_bytes(data)

def run(kind):
    token=uuid.uuid4().hex
    label='sponzaOrbit'+kind.title()+'-'+token[:10]
    dest=agent.root/'out/agents'/label
    dest.mkdir(parents=True)
    env=dict(os.environ,CYBRVYBE_AGENT_SESSION=token,CYBRVYBE_LIVE_CHECK='1')
    args='--benchmark --scene sponza --realtime --dlss rr --width 1600 --height 900 --scale 0.5 --frames 24'.split()
    if kind=='long':args[-1]='160'
    if kind=='timestamps':env['CYBRVYBE_PROFILE']='1'
    with tempfile.TemporaryDirectory(dir=dest,ignore_cleanup_errors=True) as tmp:
        folder=Path(tmp)
        with agent.reserve(agent.BUILD,[agent.PUBLISH],label=label+' snapshot'):
            exe=agent.snapshot(folder,False)
        if kind=='historical':historical(folder)
        with agent.reserve(agent.BUILD,[agent.GPU],label=label+' profile',profile=True,private=True,solo=True,timeout=30) as device:
            agent.private_pipeline_cache(agent.BUILD,folder/'shaders')
            device.check(inventory=True)
            with (dest/'console.log').open('w') as log:
                p=sp.Popen([exe,*args],cwd=folder,env=env,stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT)
                try:
                    limit=time.monotonic()+180
                    while p.poll() is None and time.monotonic()<limit:
                        device.check(p.pid,inventory=True)
                        time.sleep(.15)
                    assert p.wait(timeout=4)==0
                    device.check(inventory=True)
                    assert device.observed=={p.pid} and device.checks>=2
                finally:
                    if p.poll() is None:p.terminate();p.wait(timeout=30)
            s=(dest/'console.log').read_text(errors='replace')
            assert '800x450 -> 1600x900' in s and 'Loaded showcase 3 ' in s and '[ERROR' not in s
            assert 'avg of '+args[-1]+' frames' in s and 'GBuf=1 Spec=1 GI=1' in s
            timings=re.findall(r'\[Benchmark\]\s+([\w ]+?)\s*:\s*([\d.]+) ms',s)
            assert timings[-1][0]=='Total GPU Frame'
            assert abs(sum(float(x) for _,x in timings[:-1])-float(timings[-1][1]))<.00051*len(timings)
            receipt=dict(name=label,kind=kind,cmd=args,pid=p.pid,checks=device.checks,host=agent.digest(exe),
                         times_ms=timings,shaders={f.name:agent.digest(f) for f in (folder/'shaders').glob('*.glsl')})
            (dest/'orbit.json').write_text(json.dumps(receipt,indent=2))
            print(label,timings[-1],dict(timings)['PathTrace_GI_RT'],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',nargs='+',choices=['current','historical','long','timestamps'])
    for kind in parser.parse_args().kind:run(kind)
