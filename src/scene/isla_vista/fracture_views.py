"""Fixed framing on the fractured edge. Asset and camera receipts stay beside the shots."""
import road_cameras as rc
import sys
rc.folder=rc.lab/'fracture-uv'
rc.folder.mkdir(exist_ok=True)
if __name__=='__main__':
    rc.angles={'Break':rc.angles['Break'],'Lip':'86.47,.048,27.48 85.95,-.488,26.77 92',
               'AcrossLip':'85.70,-.255,26.94 85.95,-.488,26.77 48',
               'Traffic':rc.angles['Traffic'],'Gutter':rc.angles['Gutter']}
    rc.capture(sys.argv[1])
