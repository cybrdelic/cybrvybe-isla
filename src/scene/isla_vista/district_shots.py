import road_cameras as rc,sys
from road_survey import XH,YH,origin
rc.folder=rc.lab/'district'
rc.folder.mkdir(exist_ok=True)
def loc(s,d,z):
    a=.17665
    x,y=(s-a*(d+9.023))/1.01549,-(d+9.023+a*s)/1.01549
    v=origin+x*XH+y*YH
    return f'{v[0]:.4f},{z},{-v[1]:.4f}'
def shot(a,b,l):return loc(*a)+' '+loc(*b)+' '+str(l)
extra={'West':shot((-31,4.9,1.06),(-45,-1.7,1.08),27),
       'Opposite':shot((41,3.7,1.25),(51,10.5,1.77),24),
       'Edge':shot((58,1.1,.22),(53,-.89,-.26),32),
       'East':shot((95,5.4,2.47),(75,.02,.42),28),
       'Facade':shot((-22,.55,1.4),(-20,-5.,1.85),28)}
if __name__=='__main__':
    tag=sys.argv[1]
    rc.angles={**extra,'Gutter':rc.angles['Gutter']} if tag=='baseline' else {**extra,**rc.angles}
    rc.capture(tag)
