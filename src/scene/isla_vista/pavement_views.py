"""Matched cameras in the desktop pack. Leave the interactive view untouched."""
from district_shots import rc, extra
import sys
if __name__=='__main__':
    rc.folder=rc.lab/'road-restore'
    rc.folder.mkdir(exist_ok=True)
    cameras={**rc.angles,**extra}
    rc.angles={k:cameras[k] for k in ['Traffic','East','Along','Gutter','Street','Break']}
    if sys.argv[1]=='wear':
        rc.angles={k:cameras[k] for k in ['Traffic','Street','Along','Gutter','Break']}
        # A fixed sight line terminating on the same piece of pavement.
        for label,k in [('Close',3.8),('Aggregate',1.)]:
            origin=[86.49+.15*k,-.482+.176*k,25.55+.23*k]
            rc.angles[label]=','.join(f'{p:.6f}' for p in origin)+' 86.49,-.482,25.55 41'
    rc.capture(sys.argv[1])
