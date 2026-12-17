"""Matched tests of the entire asphalt course and the requested camera."""
from district_shots import rc,shot
rc.folder=rc.lab/'road-restore'/'paths'
if __name__=='__main__':
    rc.angles={'Traffic':rc.angles['Traffic'],'Street':rc.angles['Street'],
               'Length':shot((-.2,4.,1.53),(17.,3.66,-.42),32),
               'Above':shot((11.,3.85,18.5),(11.4,3.85,-.48),20),
               'Gutter':rc.angles['Gutter']}
    rc.capture('paths')
