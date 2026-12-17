from road_survey import *
from front_install import read,live,manifest
from collections import Counter
from scipy.ndimage import label,find_objects
folder=lab/'distress'
folder.mkdir(exist_ok=True)
def survey():
 g,r=get(stage)
 for i,node in enumerate(g['nodes']):
    for j,pr in enumerate(g['meshes'][node['mesh']]['primitives']):
        key=g['materials'][pr['material']]['name']
        a=g['accessors'][pr['attributes']['POSITION']]
        p=np.array(np.meshgrid(*zip(a['min'],a['max']))).reshape(3,-1).T
        s,d,h=axes(local(node,p))
        if key in ('Cold patch','6570 repair'):
            pos=local(node,r(pr['attributes']['POSITION']))
            u,v,_=axes(pos)
            # Components from shared edges
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components
            f=r(pr['indices']).reshape(-1,3)
            k,l=connected_components(coo_matrix((np.ones(f.size),(f.ravel(),np.roll(f,1,1).ravel())),shape=(len(u),len(u))),directed=False)
            print('patches',key,k,[(round(float(u[l==t].mean()),2),round(float(v[l==t].mean()),2),len(u[l==t])) for t in np.unique(l[f])[:22]])
        if s.min()>38 or s.max()<-21 or d.max()<-16 or d.min()>1.4 or h.min()>.15:continue
        if h.max()>.83 and not any(t in key.lower() for t in ('concrete','walk','cast','cement')):continue
        if max(np.ptp(s),np.ptp(d))<1.1:continue
        print(i,j,node['name'][:31],key,a['count'],np.round([s.min(),s.max(),d.min(),d.max(),h.min(),h.max()],2))
if __name__=='__main__':survey()
