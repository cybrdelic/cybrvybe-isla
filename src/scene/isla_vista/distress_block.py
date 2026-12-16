"""Age existing road repairs independently. Grow outward from former seam locations."""
from distress_mesh import *
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
from district_mesh import refine
from wheel_paths import wheel
def other():
    g,r=get(stage)
    def readpr(i,j):return unpack(g['meshes'][g['nodes'][i]['mesh']]['primitives'][j],r)
    parts=[(2973,0),(2979,0),(2979,1),(2979,2)]
    node=g['nodes'][2973]
    draws=[readpr(*entry) for entry in parts]
    a,f=draws[1]
    # Estimate each earlier maintenance event from the actual connected islands.
    count,labs=connected_components(coo_matrix((np.ones(f.size,'u1'),(f.ravel(),np.roll(f,1,axis=1).ravel())),shape=(len(a),len(a))),directed=False)
    rng=np.random.default_rng(46902)
    age=rng.beta(1.6,1.5,count)
    edges=np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]])).astype('int64')
    code=edges.min(1)*len(a)+edges.max(1)
    codes,ct=np.unique(code,return_counts=True)
    boundary=np.unique(np.r_[codes[ct==1]//len(a),codes[ct==1]%len(a)])
    seam=cKDTree(a[boundary][:,[0,2]])
    p=a[:,[0,2]]
    solids=[np.flatnonzero(labs==i) for i in range(count)]
    # Extend a subset into surrounding courses. Estimate outward direction at
    # a weak lip and advance across low-resistance interstitial material.
    points=[];powers=[]
    def advance(root,heading,L,power,can_branch):
        xy=root.astype(float);ang=heading
        for k in range(int(L/.013)):
            ang+=.12*(heading-ang)+rng.normal(0,.19)
            xy=xy+.013*np.array([np.cos(ang),np.sin(ang)])
            points.append(xy)
            powers.append(power*min(1,4*(1-k*.013/L))*rng.uniform(.68,1.18))
            if can_branch and rng.random()<.019:
                advance(xy,ang+rng.choice([-1,1])*rng.uniform(.56,1.24),rng.uniform(.15,.81),power*.69,False)
    for i,ids in enumerate(solids):
        edge=boundary[labs[boundary]==i]
        if len(edge)<15:continue
        center=p[ids].mean(0)
        for v in rng.choice(edge,1+int(age[i]*5),replace=False):
            tangent=p[v]-center
            advance(p[v],np.arctan2(tangent[1],tangent[0])+rng.normal(0,.45),rng.uniform(.32,2.1),.38+.54*age[i],True)
    # Branches also propagate from old fracture fronts away from repairs.
    old=draws[3][0]
    indices=rng.choice(len(old),135,replace=False)
    for ix in indices:
        advance(old[ix,[0,2]],rng.uniform(0,np.pi*2),rng.uniform(.27,1.67),rng.uniform(.38,.87),True)
    tree=cKDTree(points);power=np.asarray(powers)
    print('outer patch components',count,'propagation samples',len(points),flush=True)
    def limit(mid):
        xz=mid[:,:,[0,2]]
        dist=tree.query(xz,distance_upper_bound=.25)[0]
        return np.minimum(.29,.016+.96*dist)
    for (i,j),(v,ix) in zip(parts,draws):
        # Hold matching boundary vertices at their original elevations to
        # avoid a T-junction at a repair, crack group or the detailed insert.
        s,d,h=axes(local(node,v[:,:3]))
        e=np.vstack((ix[:,[0,1]],ix[:,[1,2]],ix[:,[2,0]])).astype('int64')
        ids=e.min(1)*len(v)+e.max(1)
        unique,c=np.unique(ids,return_counts=True)
        margins=np.unique(np.r_[unique[c==1]//len(v),unique[c==1]%len(v)])
        bound=cKDTree(v[margins][:,[0,2]])
        del ids,unique,c,e
        if i==2973:v,ix=refine(v,ix,limit,'crack')
        for start in range(0,len(v),110000):
            block=v[start:start+110000]
            xz=block[:,[0,2]];x,z=xz.T
            edge,nearest=seam.query(xz,distance_upper_bound=.35)
            near=age[labs[boundary[np.minimum(nearest,len(boundary)-1)]]]
            cut,k=tree.query(xz,distance_upper_bound=.094)
            strength=power[np.minimum(k,len(power)-1)]
            grit=value(x,z,.043,563);soft=value(x,z,.184,112)
            s,d,h=axes(local(node,block[:,:3]))
            keep=smooth(np.maximum.reduce([-.41-s,s-24.33,-.52-d,d-8.2])/.56)
            rim=np.exp(-(edge/.038)**2)
            snap=np.exp(-(cut/(.009+.006*strength+.004*grit))**2)*strength
            flake=np.maximum(0,1-cut/.068)*strength*np.clip(.22+.58*grit+.39*soft,0,1)
            erosion=keep*(.013*snap+.007*flake+.005*rim*(.51+.42*grit))
            if i==2979 and j==0:
                near=age[labs[start:start+len(block)]]
                level=(.68+.62*near+.18*grit+.14*soft)
                block[:,8:]=np.clip(block[:,8:]*level[:,None],.1,1)
                erosion+=keep*(near*.007-.0019-.001*grit-.0015*soft)
            anchor=smooth(bound.query(xz,distance_upper_bound=.064)[0]/.062)
            block[:,1]-=erosion*anchor
            dark=keep*(.7*snap+.28*flake+.4*rim*near)
            block[:,8:]*=np.clip(1-dark,.17,1)[:,None]
        normals=normal(v[:,:3].astype(float),ix)
        use=np.linalg.norm(normals,axis=1)>.8
        v[use,3:6]=normals[use]
        if i==2979 and j==0:
            # Weathered margins expose old mix. Retain the quieter surface of
            # younger cuts. Use existing indexed faces with one owner each.
            x,z=v[ix,:][:,:,[0,2]].mean(1).T
            depth=seam.query(np.c_[x,z])[0]
            history=age[labs[ix[:,0]]]
            eroded=(depth<np.maximum(0,(history-.16)*(.092+.085*value(x,z,.127,1232)+.036*value(x,z,.05,127))))|(history>.83)
            tint=np.clip(.58+.38*age[labs],.51,.89)
            v[:,8:]=np.minimum(v[:,8:],tint[:,None]+.15)
            np.save(work/'weathered.npy',ix[eroded].astype('I'))
            ix=ix[~eroded]
            print('Worn-through patch faces',int(eroded.sum()),flush=True)
        save(i,j,v,ix)
    (work/'outer.json').write_text(json.dumps(dict(components=count,samples=len(points),ageRange=[float(age.min()),float(age.max())])))
if __name__=='__main__':other()
