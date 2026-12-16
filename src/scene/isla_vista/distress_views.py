"""Compare the same section at five distances and both adjoining approaches."""
from district_shots import rc,shot
import sys
rc.folder=rc.lab/'distress'
rc.folder.mkdir(exist_ok=True)
views={'West':shot((1.,2.35,.9),(-6.,-2.4,-.22),25),
       'East':shot((18.,2.35,.9),(24.,-2.45,-.22),25),
       'Walk':shot((10.,.85,.13),(-1.,-1.,-.08),33),
       'Plan':shot((11.,3.85,18.5),(11.4,3.85,-.48),20),
       'Length':shot((-.2,4.,1.53),(17.,3.66,-.42),32)}
if __name__=='__main__':
    rc.angles={**views,**{k:rc.angles[k] for k in ['Traffic','Repair','Break','Street','Gutter']}}
    rc.capture(sys.argv[1])
