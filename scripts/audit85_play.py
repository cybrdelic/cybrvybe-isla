"""Serial private Play checks. Each receipt belongs to its own copied host."""
import argparse
import os
from pathlib import Path
import sys
import studio_agent
import check_street_views
import check_street_momentum

def run(name, frames, **flags):
    options = dict(name='audit85'+name, preset=32, frames=frames, walk=True,
                   avatar=False, renderer='private', working_shaders=False,
                   daylight=None, profile='play', frame_gen=False)
    options.update(flags)
    return studio_agent.run(argparse.Namespace(**options))

if __name__ == '__main__':
    for case in sys.argv[1:]:
        print('Starting',case,flush=True)
        if case == 'Camera':
            check_street_views.check(run(case,100,camera_check=True))
        elif case == 'Momentum':
            check_street_momentum.check(run(case,160,momentum_check=True))
        elif case == 'Actions':
            run(case,240,actions=True,hud=True)
        elif case == 'Walk':
            run(case,120,hud=True)
        elif case in ('Supra','Rav4','Willys','Cockpit'):
            os.environ['CYBR_TEST_DRIVE']=str(('Supra','Rav4','Willys','Cockpit').index(case)%3)
            if case=='Cockpit':
                os.environ['CYBR_TEST_COCKPIT']='1'
            try:
                run(case,100,hud=True)
            finally:
                os.environ.pop('CYBR_TEST_DRIVE',None)
                os.environ.pop('CYBR_TEST_COCKPIT',None)
        else:
            raise ValueError(case)
