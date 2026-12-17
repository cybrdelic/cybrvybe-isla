"""Re-section the two XA30 quarter returns on the reduced fleet candidate.
The lower cut is indexed to the retained skin. Keep the liftgate independent.
"""
from microcraft import *
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.interpolate import CubicSpline
from check_microcraft import plate,cut
import trimesh,pygltflib,hashlib
BASE=ROOT/'assets/isla_vista'
def sections(p,f):
    _,id=np.unique(p.round(6),axis=0,return_inverse=True)
    u=id.ravel()[f]
    _,c=connected_components(coo_matrix((np.ones(u.size),(u.ravel(),u[:,[1,2,0]].ravel())),shape=(len(_),)*2),directed=False)
    labels=c[id.ravel()]
    parts={}
    for l in np.unique(labels):
        idx=np.where(labels==l)[0];a=p[idx];lo=a.min(0);hi=a.max(0)
        side=int(np.sign(lo[0]+hi[0]))
        if lo[0]*hi[0]>0 and lo[2]<-1.9 and 1.56<hi[1]<1.63 and lo[1]>.7:
            key='skin' if lo[1]<.8 else 'under'
            parts[side,key]=l
    assert len(parts)==4,parts
    return labels,parts

def rebuild(p,n,c,f):
    labels,parts=sections(p,f)
    cutoff=1.36
    drop=np.isin(labels[f[:,0]],list(parts.values()))&(p[f,1].max(1)>cutoff)
    faces=list(f[~drop]);rows=list(np.column_stack([p,n,c]))
    crossings={};links={-1:{},1:{}}
    def split(i,j):
        if i>j:i,j=j,i
        key=(i,j)
        if key not in crossings:
            t=(cutoff-p[i,1])/(p[j,1]-p[i,1])
            r=rows[i]*(1-t)+rows[j]*t;r[3:6]=unit(r[3:6])
            crossings[key]=len(rows);rows.append(r)
        return crossings[key]
    for tri in f[drop&(p[f,1].min(1)<cutoff)]:
        ring=[];edges=[]
        for i,j in zip(tri,np.roll(tri,-1)):
            if p[i,1]<cutoff:ring.append(i)
            if (p[i,1]<cutoff)!=(p[j,1]<cutoff):
                h=split(i,j);ring.append(h);edges.append(h)
        for k in range(2,len(ring)):faces.append([ring[0],ring[k-1],ring[k]])
        side=int(np.sign(p[i,0]))
        if labels[i]==parts[side,'skin']:
            for u,v in (edges,edges[::-1]):links[side].setdefault(u,[]).append(v)
    info=[]
    for side,adj in links.items():
        # Recover path order from cut triangles, including UV/normal splits.
        groups=defaultdict(list)
        for i in adj:groups[tuple(rows[i][:3].round(6))].append(i)
        for g in groups.values():
            if len(g)==2:
                i,j=g
                if len(adj[i])==len(adj[j])==1:adj[i].append(j);adj[j].append(i)
        path=[max((i for i in adj if len(adj[i])==1),key=lambda i:rows[i][2])]
        while True:
            nxt=[i for i in adj[path[-1]] if i not in path]
            if not nxt:break
            path.append(nxt[0])
        assert len(path)==len(adj),(len(path),len(adj))
        # Collapse duplicate crossings from split normal indices on this cut only.
        clean=[];remap={}
        for i in path:
            if clean and np.linalg.norm(rows[i][:3]-rows[clean[-1]][:3])<1e-6:
                remap[i]=clean[-1]
            else:clean.append(i)
        path=clean
        faces=[[remap.get(k,k) for k in tri] for tri in faces]
        r=V([rows[i] for i in path]);base=r[:,:3]*[side,1,1]
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(base,axis=0),axis=1))]
        t=dist/dist[-1]
        # Side hem, rolled shoulder, rear crown and inset gate return.
        # Section control coordinates from the parent and rear closure in metres.
        keys=[0,.16,.32,.56,.76,.91,1]
        guide=V([
            [[.701,-1.577],[.717,-1.626],[.711,-1.683],[.697,-1.757],[.668,-1.800],[.620,-1.815],[.601,-1.795]],
            [[.678,-1.576],[.683,-1.611],[.678,-1.646],[.666,-1.695],[.641,-1.733],[.608,-1.741],[.589,-1.725]],
            [[.654,-1.584],[.657,-1.606],[.656,-1.629],[.646,-1.652],[.624,-1.677],[.596,-1.686],[.578,-1.676]],
            [[.640,-1.587],[.641,-1.6],[.640,-1.613],[.632,-1.631],[.615,-1.641],[.588,-1.646],[.569,-1.644]]])
        cross=CubicSpline(keys,guide,axis=1)(t)
        profiles=[base]+[np.stack([q[:,0],t*0+y,q[:,1]],1) for q,y in zip(cross,[1.42,1.493,1.535,1.561])]
        # Traverse OEM roof trailing edge in the same direction as the cut.
        targets=V([[.63457,1.57082,-1.58275],[.59882,1.57782,-1.59356],[.5,1.61117,-1.62455]])
        roof=[11405,11409,11419] if side==1 else [11504,11487]
        a=p[roof[0]]*[side,1,1];d=p[roof[-1]]*[side,1,1]
        assert np.max(abs(V([a,d])-targets[[0,2]]))<.0001
        b=targets[1] if side<0 else p[roof[1]]
        pivot=int(np.argmin(abs(t-.51)))
        cut=t[pivot]
        end=b+.41*(d-b)
        top=a+(b-a)*np.minimum(1,t[:,None]/cut)+(end-b)*np.maximum(0,(t[:,None]-cut)/(1-cut))
        profiles.append(top)
        loft=CubicSpline([0,.06,.133,.175,.201,.222],profiles,bc_type='natural')
        yy=np.linspace(0,.222,33)
        grid=loft(yy)*[side,1,1]
        tangent=np.gradient(grid,t,axis=1)
        normals=unit(np.cross(tangent,np.gradient(grid,axis=0))*side)
        for k in range(5):
            w=(1-k/5)**2
            normals[-1-k]=unit(normals[-1-k]*(1-w)+w*unit((1-t[:,None])*n[roof[0]]+t[:,None]*n[roof[-1]]))
        # Use the original side return normal field near the forward hem.
        # The normal transition decays both along the crown and across the roll.
        mask=(side*p[:,0]>.61)&(p[:,1]>1.3)&(p[:,2]<-1.4)&(side*n[:,0]>.65)&(~np.isin(labels,list(parts.values())))
        dist_,ii=cKDTree(p[mask]).query(grid,k=5)
        ref=unit(np.sum(n[mask][ii]/(dist_[:,:,:,None]+.001)**2,axis=2))
        weight=np.clip(1-dist_[:,:,0]/.031,0,1)*np.clip((.51-t)/.25,0,1)
        weight*=np.clip((1.574-grid[:,:,1])/.016,0,1)
        normals=unit(normals+(ref-normals)*weight[:,:,None])
        ids=[path]
        for k,ring in enumerate(grid[1:],1):
            ids.append(list(range(len(rows),len(rows)+len(t))))
            rows.extend(np.column_stack([ring,normals[k],r[:,6:]]))
        # Split the actual roof triangles and share the full upper seam.
        edge=ids[-1];edge[0]=roof[0]
        if side==1:edge[pivot]=roof[1]
        segments=[edge[:pivot+1],edge[pivot:]+[roof[-1]]] if side==1 else [edge+[roof[-1]]]
        for segment in segments:
            for k,tri in enumerate(faces):
                if segment[0] in tri and segment[-1] in tri:
                    third=next(j for j in tri if j not in (segment[0],segment[-1]))
                    if tri[(list(tri).index(segment[0])+1)%3]!=segment[-1]:segment=segment[::-1]
                    faces.pop(k)
                    faces.extend([[i,j,third] for i,j in zip(segment,segment[1:])])
                    break
            else:raise ValueError('Missing roof edge')
        for i,j in zip(ids,ids[1:]):
            for a,b,c1,e in zip(i,i[1:],j,j[1:]):
                for tri in ([a,b,c1],[b,e,c1]):
                    faces.append(tri if side==1 else tri[::-1])
        info.append(dict(side=side,cutVertices=len(path),stations=len(yy),roofEdge=p[roof].tolist()))
    r=V(rows);f=V(faces);i,j=np.unique(f,return_inverse=True)
    a,u,v=r[f,:3].transpose(1,0,2)
    dots=(unit(np.cross(u-a,v-a))*r[f,3:6].mean(1)).sum(1)
    print("Opposed face normals",sum(dots<0),"minimum",dots.min())
    return r[i,:3],r[i,3:6],r[i,6:],j.reshape(-1,3),dict(removed=int(drop.sum()),cutY=cutoff,sections=info,opposed=int(sum(dots<0)))
def data(d,b,i):
    q=d['meshes'][i]['primitives'][0]
    return [arr(d,b,q['attributes'][k]).astype(float) for k in ('POSITION','NORMAL','COLOR_0')]+[arr(d,b,q['indices']).reshape(-1,3).astype(int)]
def compare(samples):
    im=Image.new('RGB',(1500,1200))
    for j,(d,b) in enumerate(samples):
        parts=[];off=0;faces=[]
        for i in (68,202):
            p,n,c,f=data(d,b,i)
            t=f[(p[f,0].max(1)>.39)&(p[f,1].max(1)>1.24)&(p[f,2].min(1)<-1.2)]
            a,k=np.unique(t,return_inverse=True)
            parts.append(np.column_stack([p[a],n[a]]));faces.append(off+k.reshape(-1,3));off+=len(a)
        p,n=np.split(np.vstack(parts),2,axis=1);f=np.vstack(faces)
        for i,v in enumerate(((.79,.27,-.58),(.32,.8,-.68),(.79,.27,-.58))):
            im.paste(plate(p,n,f,np.ones_like(p)*.67,v,500,600,([.625,1.533,-1.626],.327),i==2),(i*500,j*600))
    im.save(QA/'pillar.jpg',quality=96)
    im=Image.new('RGB',(1440,960))
    for j,(d,b) in enumerate(samples):
        p,n,c,f=data(d,b,68);f=f[(p[f,0].min(1)>.47)&(p[f,2].max(1)<-1.3)]
        for i,y in enumerate([1.42,1.515,1.569]):im.paste(cut(p,f,1,y,480,480),(480*i,480*j))
    im.save(QA/'pillar_sections.png')

def main():
    path=BASE/'vehicles_opt/rav4_47_rt.glb'
    d,blob=read(path)
    p,n,c,f,info=rebuild(*data(d,blob,68))
    b=bytearray(blob)
    q=d['meshes'][68]['primitives'][0]
    q['indices']=add(d,b,f,True)
    q['attributes']=dict(POSITION=add(d,b,p),NORMAL=add(d,b,n),COLOR_0=add(d,b,c/255))
    dest=BASE/'vehicles_v6'/path.name
    save(dest,d,b)
    compare([read(BASE/'vehicles'/path.name),read(dest)])
    (QA/'repair.json').write_text(json.dumps(info,indent=2))
    print(info)
if __name__=='__main__':
    from astra_fleet import stage,verify
    main()
    dest=BASE/'vehicles_v6/rav4_47_rt.glb'
    result=verify(dest,stage(dest))
    compare([read(BASE/'vehicles'/dest.name),read(dest)])
    ledger=QA/'fleet.json'
    data=json.loads(ledger.read_text()) if ledger.exists() else {}
    data[dest.name]=result
    ledger.write_text(json.dumps(data,indent=2))


