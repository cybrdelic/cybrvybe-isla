"""Render solar elevations and cloud covers only in private agent sessions."""
import argparse
import json
import math
import time
from pathlib import Path
import studio_agent
import daylight_study
import air
import numpy as np

out = studio_agent.root/'out/agents/solar-range'
out.mkdir(exist_ok=True,parents=True)
# East and west use the authored frontage basis. Labels are solar elevations,
# not claims about a civil time, date or the measured weather at Del Playa.
sun = {
    'dawn': (5, .98, .2), 'morning': (24,.81,.59),
    'noon': (69,.08,1.), 'afternoon': (math.degrees(math.asin(.402/np.linalg.norm([-.744,.402,.534]))),-.744,.534),
    'evening': (10,-.95,.31), 'sunset': (2,-.995,.10)}
covers = {'clear':0., 'broken':.34,'marine':.68,'overcast':1.,'mist':.76,'rain':1.,'wet':.34}
surface = {'mist':['--fog','.055'], 'rain':['--rain','.86','--wetness','.98','--puddles','.59'],
           'wet':['--rain','0','--wetness','.9','--puddles','.48']}
def options(moment,weather):
    angle,x,z = sun[moment]
    y = math.sin(math.radians(angle))
    scale = math.cos(math.radians(angle))/math.hypot(x,z)
    ray = (x*scale,y,z*scale)
    # Preserve the authored direct beam at the default sun angle. Only
    # the change in air mass is applied to the direct solar radiance.
    t = air.transmission(np.array(0.),np.array([y, math.sin(math.radians(sun['afternoon'][0]))]),steps=128)
    beam = t[0]/t[1]
    pack = lambda v: ','.join(f'{c:.7f}' for c in v)
    return ['--sun-dir',pack(ray),'--sun-color',pack(beam),'--cloud-cover',str(covers[weather])]+surface.get(weather,[])
def run(key,profile):
    when,sky=key.split('-')
    daylight_study.modes[key]=options(when,sky)
    label='solar-'+key if not profile else 'skyperf-'+key
    args = argparse.Namespace(name=label,walk=profile,avatar=False,profile='play' if profile else None,
        preset=32,frames=70 if profile else 32,working_shaders=False,daylight=key)
    result=studio_agent.run(args)
    (out/(label+'.json')).write_text((result/'result.json').read_text())
if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cases',nargs='+')
    p.add_argument('--profile',action='store_true')
    args=p.parse_args()
    for key in args.cases:
        for attempt in range(3):
            try:
                run(key,args.profile)
                break
            except PermissionError as exc:
                # A departing Windows session can still appear in the queue
                # enumeration during deletion. Rejoin through the normal FIFO.
                job=Path(exc.filename or '')
                if job.parent.name!='studio-queue' or job.suffix!='.job' or job.exists() or attempt==2:
                    raise
                time.sleep(1)
