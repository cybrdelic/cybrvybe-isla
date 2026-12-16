from grow import run
import sys
cases={'cycle':{}, 'no-load':dict(traffic=0),'no-release':dict(lock=True),'dry':dict(rain=0),'second':dict(seed=6598),'resolution':dict(dx=.06)}
for key in sys.argv[1:]:
    run(key,steps=28,save=key=='cycle',**cases[key])
