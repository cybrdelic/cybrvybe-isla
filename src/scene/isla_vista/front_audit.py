import numpy as np,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[3]
from front_install import base
source=base()
u=next(a for a in json.load(open(root/'../isla-63/world/block/tour/units.json')) if a['address']=='6570')
XH,YH=np.asarray(u['axes'])
origin=np.array(u['o'])+XH*min(x[0]for x in u['xy'])
def scan(folder):
 g=json.loads((folder/'block.gltf').read_text())
 for i,node in enumerate(g['nodes']):
    m=g['meshes'][node['mesh']]
    M=np.array(node['matrix']).reshape(4,4).T
    for pr in m['primitives']:
        a=g['accessors'][pr['attributes']['POSITION']]
        v=np.array(np.meshgrid(*zip(a['min'],a['max']))).reshape(3,-1).T@M[:3,:3].T+M[:3,3]
        h=v[:,[0,2]]*[1,-1]-origin
        l=np.c_[h@XH,h@YH,v[:,1]]
        lo=l.min(0);hi=l.max(0)
        if hi[0]<0 or lo[0]>15 or hi[1]<-16 or lo[1]>-6.4 or lo[2]>.64 or hi[2]<-.64:continue
        print(i,node['name'][:67],g['materials'][pr['material']]['name'][:30],a['count'],*(round(float(f),3)for f in [*lo,*hi]))
if __name__=='__main__':
 print(origin,XH,YH)
 scan(source)
