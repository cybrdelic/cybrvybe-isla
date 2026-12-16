"""Independently locate the recessed joint filler in the exported block."""
from profile6570 import get,local
from front_install import stage,lab
import numpy as np,json,sys
def scan(folder,label):
    g,r=get(folder)
    node=next(n for n in g['nodes'] if n['name']=='6570 / custom masonry.002')
    seam=g['meshes'][node['mesh']]['primitives'][0]
    assert g['materials'][seam['material']]['name']=='Ash'
    x,y,z=local(node,r(seam['attributes']['POSITION'])).T
    s=x-.17665*y; d=y+.17665*x
    records=[]
    for i in range(1,19):
        center=-.19860+1.314379*i
        ids=np.abs(s-center)<.59
        if not ids.any():continue
        front=np.median(s[ids&(d<d[ids].min()+.002)])
        rear=np.median(s[ids&(d>d[ids].max()-.002)])
        records.append((i,float(front),float(rear),round(float(1000*abs(front-rear)/1.01549),3)))
    assert len(records)==18 and np.isfinite(records).all()
    print(label,'drift across 18 joints (mm), min/median/max',np.percentile(np.array(records)[:,-1],[0,50,100]),'station 8',records[7])
    (lab/'street-detail'/('joints-'+label+'.json')).write_text(json.dumps(records))
    if label=='new':assert max(row[-1] for row in records)<.25
if __name__=='__main__':scan(stage,sys.argv[1])
