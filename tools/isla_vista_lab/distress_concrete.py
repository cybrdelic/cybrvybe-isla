"""Resolve cast overlaps and carry the tooled concrete across adjacent properties."""
from distress_mesh import *
import shapely as sh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from district_check import mark
from mortar import work as concrete_source,scale
from scipy.ndimage import map_coordinates
from district_mesh import refine as split
import copy
def clip(approach,private):
    # Subtract the driveway footprint from private paving only at matching
    # grades. Keep all higher porch surfaces and the original outer edges.
    a,f=private;other,g=approach
    target=other[g,:3]
    valid=(np.ptp(target[:,:,1],axis=1)<.06)
    poly=sh.polygons(target[valid][:,:,[0,2]].astype(float))
    height=target[valid,:,1].mean(1)
    tree=sh.STRtree(poly)
    tri=a[f,:3];cast=sh.polygons(tri[:,:,[0,2]].astype(float))
    pairs=tree.query(cast,predicate='intersects')
    pairs=pairs[:,abs(tri[pairs[0],:,1].mean(1)-height[pairs[1]])<.035]
    select=(sh.area(cast[pairs[0]])>1e-9)&(sh.area(poly[pairs[1]])>1e-9)
    pairs=pairs[:,select]
    print('intersecting pairs',len(pairs.T),flush=True)
    ids,idx,counts=np.unique(pairs[0],return_index=True,return_counts=True)
    removed=0.;keep=np.ones(len(f),bool);extra=[]
    for face,lo,size in zip(ids,idx,counts):
        v=a[f[face]]
        region=cast[face].difference(sh.union_all(poly[pairs[1,lo:lo+size]]))
        area=cast[face].area-region.area
        if area<1e-10:continue
        removed+=area;keep[face]=False
        mat=np.c_[v[:,[0,2]],np.ones(3)]
        for t in sh.get_parts(sh.constrained_delaunay_triangles(region)):
            if t.area<1e-9:continue
            xyz=np.array(t.exterior.coords)[:3]
            m=np.c_[xyz,np.ones(3)]
            vals=(m@np.linalg.inv(mat)@v).astype('f')
            if len(np.unique(vals[:,[0,2]],axis=0))<3:continue
            if np.linalg.det(m)*np.linalg.det(mat)<0:vals=vals[::-1]
            extra.append(vals)
    print('trimmed m2',removed,'private faces',int(sum(~keep)),flush=True)
    if not extra:return a,f[keep],removed
    return np.vstack((a,*extra)),np.vstack([f[keep],len(a)+np.arange(len(extra)*3).reshape(-1,3)]).astype('I'),removed
def parts(f,n):
    m=coo_matrix((np.ones(f.size,dtype='u1'),(f.ravel(),np.roll(f,1,axis=1).ravel())),shape=(n,n))
    return connected_components(m,directed=False)[1]
def run():
    g,r=get(stage)
    def prs(i):return g['meshes'][g['nodes'][i]['mesh']]['primitives']
    def load(i,j):return unpack(prs(i)[j],r)
    def coords(i,a):return axes(local(g['nodes'][i],a[:,:3]))
    def overlap(i,a,f):
        s,d,h=coords(i,a);m=np.zeros((920,3000),np.uint8)
        mark(m,np.c_[(s+16)*50,h,(d+10)*80],f,1)
        return m
    approach=load(2974,0);walk=load(2975,0)
    drive=overlap(2974,*approach)
    old=int((drive&overlap(2975,*walk)).sum())
    a,f,removed=clip(approach,walk)
    new=int((drive&overlap(2975,a,f)).sum())
    print('adjoining entrance overlap',old,new,flush=True)
    assert new<old*.002
    receipts={'trimmed_m2':removed,'check':[old,new]}
    solid=np.zeros_like(drive)
    for i in (443,277,276,2974,2975):
        for j,pr in enumerate(prs(i)):
            key=g['materials'][pr['material']]['name']
            if key in ('Ash','Fire lane'):continue
            if i==2975:v,ix=a,f
            elif i==2974:v,ix=approach
            else:v,ix=load(i,j)
            solid|=overlap(i,v,ix)
            if i==443:continue
            walk=i!=276
            style='broom' if walk else 'rolled'
            # The more closely sampled region includes the next houses on
            # both sides and the concrete transition, preserving panel joints.
            def limit(mid):
                s,d,_=axes(local(g['nodes'][i],mid.reshape(-1,3)))
                dist=np.maximum.reduce([-s-11,s-36,-d-6,d-.06,np.zeros_like(s)])
                return np.minimum(.56,(.055 if walk else .049)+.36*dist).reshape(mid.shape[:2])
            v,ix=split(v,ix,limit,'local')
            s,d,h=coords(i,v)
            u=s+.04*value(s,d,.77,723)+.012*value(s,d,.194,421)
            cross=-d-.575+(h+.32)*(.08 if walk else .88)+.053*value(s,d,.77,481)+.012*value(s,d,.2,167)
            uv=np.c_[u,cross]/scale[style]
            # Keep charts on upright returns continuous and nondegenerate.
            uv[:,0]+=(h+.32)*.061
            v[:,6:8]=uv
            mm=np.load(concrete_source/(style+'-mm.npy'),mmap_mode='r')
            grain=map_coordinates(mm,[uv[:,1]*2048-.5,uv[:,0]*2048-.5],order=1,mode='grid-wrap')
            drag=value(s,d*.045,.028,830)
            wet=value(s,d,.34,712);bed=value(s,d,.83,691)
            grit=value(s,d,.053,201)
            if walk:
                top=np.clip((h+.331)/.014,0,1)
                grime=np.exp(-np.abs(d+.58)/.085)
                v[:,1]+=top*.001*(.48*grain+.31*drag+.26*wet)
                level=.528+.051*grain+.026*drag+.046*wet+.042*bed+.039*grit-.081*grime
                level*=np.clip(.56+.44*v[:,8]/(.63 if i==277 else .85),.68,1.11)
            else:
                damp=np.clip((-h-.34)*6,0,1)*np.clip(.64+.28*wet+.28*bed,.12,1)
                level=.475+.072*grain+.039*wet+.038*grit+.02*bed-.198*damp
                level-=.099*np.exp(-np.abs(d+.56)/.051)
            v[:,8:]=np.clip(level[:,None]*[1.,.968,.938],.085,.8)
            save(i,j,v,ix,'6570 '+style)
    # Remove only whole rooted pieces crossing concrete. Preserve leaves
    # draping across edges when their attachment is outside the pavement.
    for i in [200,442,105]:
        for j,pr in enumerate(prs(i)):
            if 'TEXCOORD_0' not in pr['attributes']:continue
            v,ix=load(i,j)
            s,d,h=coords(i,v)
            if not ((s>-15)&(s<39)&(d>-9)&(d<.06)&(h<.04)).any():continue
            group=parts(ix,len(v));low=np.full(group.max()+1,100.)
            np.minimum.at(low,group,h)
            root=(h<=low[group]+.004)&(h<-.22)
            x=np.rint((s+16)*50).astype(int);y=np.rint((d+10)*80).astype(int)
            hit=(x>=0)&(y>=0)&(x<solid.shape[1])&(y<solid.shape[0])&root
            hit&=solid[y.clip(0,919),x.clip(0,2999)]>0
            remove=np.isin(group[ix[:,0]],group[hit])
            if remove.any() and not remove.all():
                receipts[f'grass{i}.{j}']=int(remove.sum())
                np.save(work/f'index_{i}_{j}.npy',ix[~remove].astype('I'))
    # Loose gutter litter follows the fall line. Change retention and scatter
    # by leaf, independent of the repeated pour and expansion-joint interval.
    for j,pr in enumerate(prs(278)):
        v,ix=load(278,j);group=parts(ix,len(v))
        s,d,h=coords(278,v);count=np.bincount(group)
        centers=np.bincount(group,s)/count
        rng=np.random.default_rng(19203+j)
        live=(centers>-36)&(centers<78)&(abs(np.bincount(group,d)/count+.23)<.22)
        chance=.70+.25*value(centers,centers*.12,2.89,980)
        if j==0:chance-=.36
        retain=(~live)|(rng.random(len(count))<chance)
        ds=live*rng.normal(.0,.112,len(count))
        # Use the measured longitudinal tangent of this street.
        from district_shots import loc
        tangent=np.fromstring(loc(1,0,0),sep=',')-np.fromstring(loc(0,0,0),sep=',')
        v[:,:3]+=ds[group,None]*tangent
        keep=retain[group[ix[:,0]]]
        receipts[f'gutter{j}']=int(sum(~keep))
        if keep.any():save(278,j,v,ix[keep])
    (work/'concrete.json').write_text(json.dumps(receipts,indent=2))
if __name__=='__main__':run()
