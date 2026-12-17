"""Find the intersecting area of site flatwork on top of continuous public panels."""
from district_scan import *
import shapely as sh
folder=lab/'district';folder.mkdir(exist_ok=True)
def deck(scene,read):
    ids=[];coords=[]
    for i in [277,443]:
        n=scene['nodes'][i]
        for pr in scene['meshes'][n['mesh']]['primitives']:
            key=scene['materials'][pr['material']]['name']
            if i==443 and key not in ('6570 broom','Ash'):continue
            if key=='Fissure':continue
            f=read(pr['indices']).reshape(-1,3);p=read(pr['attributes']['POSITION']).reshape(-1,3)
            if i==443:
                a=p[f[::12]]
                coords.append(a[:,:,[0,2]])
            else:
                a=p[f]
                a=a[(a[:,:,1].min(1)>-.5)&(np.ptp(a[:,:,1],axis=1)<.09)]
                coords.append(a[:,:,[0,2]])
    return np.vstack(coords)
def scan():
    candidates=[]
    for i,n in enumerate(g['nodes']):
        for j,pr in enumerate(g['meshes'][n['mesh']]['primitives']):
            k=g['materials'][pr['material']]['name']
            if i in [277,443] or family(k)!='walk':continue
            p=r(pr['attributes']['POSITION']).reshape(-1,3)
            f=r(pr['indices']).reshape(-1,3)
            candidates.append((i,j,p[f]))
    layers=deck(g,r)
    regions={}
    for i,j,tri in candidates:
        a=tri[:,:,[0,2]].astype(float)
        lo=a.min((0,1));hi=a.max((0,1))
        rows=layers[((layers.max(1)>=lo)&(layers.min(1)<=hi)).all(1)]
        if not len(rows):continue
        obstacles=sh.polygons(rows)
        tree=sh.STRtree(obstacles)
        count=0;lost=0.;total=0.
        for face,t in enumerate(a):
            if tri[face,:,1].min()>-.155 or tri[face,:,1].max()<-.52:continue
            poly=sh.Polygon(t)
            if poly.area<1e-7:continue
            total+=poly.area
            near=tree.query(poly,predicate='intersects')
            if not len(near):continue
            hit=sh.intersection(obstacles[near],poly)
            raw=float(sh.area(hit).sum())
            if raw<.000005:continue
            remaining=poly.difference(sh.union_all(hit,grid_size=.00001))
            amt=poly.area-remaining.area
            if amt<.000005:continue
            count+=1;lost+=amt
            keep=sh.get_parts(sh.constrained_delaunay_triangles(remaining)) if remaining.area>.000001 else []
            regions[f'{i}/{j}/{face}']=[np.array(v.exterior.coords)[:3].tolist() for v in keep if v.area>1.e-8]
        print(i,j,count,'area m²',round(lost,3),'of',round(total,3),flush=True)
    (folder/'overlap.json').write_text(json.dumps(regions))
if __name__=='__main__':scan()
