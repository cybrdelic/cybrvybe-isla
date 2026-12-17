"""CPU reproduction of block.gltf, v4 west grove and IVC2 placements."""
from microcraft import *
from itertools import product
from collections import Counter
from fractions import Fraction as F
import re,subprocess
d,b=read(ROOT/'assets/isla_vista/block.gltf')
def matrix(j):
    t=V(j.get('matrix',np.eye(4))).reshape(4,4).T.copy()
    t[:3,3]+=j.get('translation',[0,0,0])
    return t
def transform(x,t):return x@t[:3,:3].T+t[:3,3]
def bounds(x):return V([x.min(0),x.max(0)])
def pos(q):return arr(d,b,q['attributes']['POSITION'])
def box(q):
    ac=d['accessors'][q['attributes']['POSITION']]
    return V([ac['min'],ac['max']])
def describe(i,k=None,tf=None):
    j=d['nodes'][i];m=d['meshes'][j['mesh']]
    tf=matrix(j) if tf is None else tf
    parts={};allp=[]
    for l,q in enumerate(m['primitives']):
        if k is not None and k!=l:continue
        p=transform(pos(q),tf)
        parts[l]=dict(material=d['materials'][q['material']]['name'],aabb=bounds(p).tolist())
        allp.append(bounds(p))
    return dict(node=i,mesh=j['mesh'],name=m['name'],transform=tf.tolist(),primitives=parts,aabb=bounds(np.vstack(allp)).tolist())
def rays():
    result={}
    for tag,axis,org,uv in [('rear',0,86.9,[(y,z) for y in (3.93,4.39,4.87) for z in (-5,-4.7,-4.2,-3.93)]),
                            ('court',1,6.1,[(x,z) for x in (88.2,89.3,90.1) for z in (-1.5,1,4,7,10)])]:
        uv=V(uv);ab=[0,1,2];ab.remove(axis)
        hits=defaultdict(list);refs={}
        for i,j in enumerate(d['nodes']):
            if 'mesh' not in j:continue
            tf=matrix(j)
            for k,q in enumerate(d['meshes'][j['mesh']]['primitives']):
                lo,hi=bounds(transform(box(q),tf))
                if (lo[ab]>uv.max(0)).any() or (hi[ab]<uv.min(0)).any() or (axis==0 and (hi[0]<86.9 or lo[0]>87.6)):continue
                if not np.allclose(tf[:3,:3],np.eye(3)):continue
                p=pos(q);f=arr(d,b,q['indices']).reshape(-1,3)
                if len(p)>2000000:continue
                t=transform(p,tf)[f]
                keep=((t.min(1)[:,ab]<=uv.max(0))&(t.max(1)[:,ab]>=uv.min(0))).all(1)
                if not keep.any():continue
                a,u,v=t[keep].transpose(1,0,2);u=u-a;v=v-a
                def det(u,v):return u[...,ab[0]]*v[...,ab[1]]-u[...,ab[1]]*v[...,ab[0]]
                den=det(u,v);den[abs(den)<1e-12]=np.nan
                for r in uv:
                    delta=np.zeros(3)-a;delta[:,ab]+=r
                    g=det(delta,v)/den;h=det(u,delta)/den
                    for l in np.where((g>=0)&(h>=0)&(g+h<=1))[0]:
                        pt=a[l]+g[l]*u[l]+h[l]*v[l]
                        if axis==0 and not 86.9<pt[0]<87.6:continue
                        if axis==1 and not -2<pt[1]<6.1:continue
                        key=f'{i}/{k}'
                        hits[str(tuple(r.tolist()))].append([float(pt[axis]),key,int(np.where(keep)[0][l])])
                        if key not in refs:refs[key]=describe(i,k)
        for x in hits.values():x.sort(reverse=axis==1)
        result[tag]=dict(hits=hits,refs=refs)
        print(tag,[(k,v['name'],next(iter(v['primitives'].values()))['material']) for k,v in refs.items()],list(hits.values())[:1])
    return result
def yaw(a,s):
    return s*V([[cos(a),0,sin(a)],[0,1,0],[-sin(a),0,cos(a)]])
def palms():
    file=ROOT/'assets/isla_vista/coast.ivc'
    stock=['West specimen','Court left','Court right','Path specimen']
    items=[];num=0
    with file.open('rb') as f:
        for ci in range(struct.unpack('<4sI',f.read(8))[1]):
            label,m,x,y,z,t,n,p=struct.unpack('<48s16s3f3I',f.read(88));f.seek(36*n,1)
            for pi_,r in enumerate(np.fromfile(f,'f',count=p*5).reshape(-1,5)):
                if not label.startswith(b'palm.poses'):continue
                prefix='6570 / '+stock[num%4]+' ';num+=1
                if not (10<r[0]<35 and 24<r[2]<76):continue
                ids=[i for i,j in enumerate(d['nodes']) if j['name'].startswith(prefix+'stem')]
                pts=np.vstack([pos(q) for i in ids for q in d['meshes'][d['nodes'][i]['mesh']]['primitives']])
                low=pts[:,1].min();root=pts[pts[:,1]<=low+.002].astype(float).mean(0);root[1]=low
                tf=np.eye(4);tf[:3,:3]=yaw(r[3],np.clip(r[4],.95,1.48));tf[:3,3]=r[:3]-tf[:3,:3]@root
                items.append(dict(chunk=ci,row=pi_,pose=r.tolist(),stems=[describe(i,None,tf) for i in ids]))
                print(prefix,r,items[-1]['stems'][0]['aabb'])
    return dict(shore=[describe(217),describe(218)],bake=items)
def grove():
    # Historical v4 used all transformed instances sharing a mesh name.
    src=subprocess.check_output(['git','show','253c0c5:src/scene/isla_vista/world_upgrade.cpp']).decode('utf8')
    sites=src.split('kWestGrove[] = {')[1].split('};')[0]
    sites=[list(map(float,re.findall(r'-?\d+(?:\.\d*)?',s))) for s in sites.splitlines() if '{' in s]
    records=[];total=0
    for index,name in enumerate(['T | Street crown 1','T | Street crown 3','T | Street crown 5']):
        ids=[i for i,j in enumerate(d['nodes']) if 'mesh' in j and name in d['meshes'][j['mesh']]['name']]
        def qs(i):return d['meshes'][d['nodes'][i]['mesh']]['primitives']
        pts=np.vstack([transform(box(q),matrix(d['nodes'][i])) for i in ids for q in qs(i)])
        lo,hi=bounds(pts);anchor=(lo+hi)/2;anchor[1]=lo[1]
        for si,(x,z,y,a,s,k) in enumerate(sites):
            if index!=k%3:continue
            for i in ids:
                total+=len(qs(i))
                tf=matrix(d['nodes'][i]);rot=yaw(np.deg2rad(a),s)
                tf[:3,3]=[x,y,z]+rot@(tf[:3,3]-anchor);tf[:3,:3]=rot@tf[:3,:3]
                if not (125<tf[0,3]<188 and -20<tf[2,3]<47):continue
                item=describe(i,None,tf)
                item.update(site=si,anchor=anchor.tolist())
                records.append(item)
                print(i,si,name,tf[:3,3].round(2),V(item['aabb']).round(2).ravel())
    print('v4 clone count',total)
    return dict(count=total,sector=records)




def glazing():
    out={}
    for k,q in enumerate(d['meshes'][379]['primitives'][:7]):
        p=pos(q).astype(float);f=arr(d,b,q['indices']).reshape(-1,3)
        a,u,v=p[f].transpose(1,0,2);u=u-a;v=v-a
        if k in (1,5):continue
        for y,z in product((3.93,4.39,4.87),(-5,-4.7,-4.2,-3.93)):
            org=V([87.17769-.00408*(z+4.480031),y,z])
            ray=unit(org-[69.5,12.8,-22.5]);n=unit(V([1,0,.00408]))
            for tag,r in [('mirror',ray-2*n*(ray@n)),('through',ray)]:
                h=np.cross(r,v);den=(u*h).sum(1);den[abs(den)<1e-12]=np.nan
                dist=org-a;cross=np.cross(dist,u)
                g=(dist*h).sum(1)/den;l=(cross*r).sum(1)/den;t=(cross*v).sum(1)/den
                ix=np.where((g>=0)&(l>=0)&(g+l<=1)&(t>.005))[0]
                key=str((y,z,tag))
                if len(ix):
                    j=ix[t[ix].argmin()]
                    if key not in out or t[j]<out[key][0]:out[key]=[t[j],k,int(j),(org+t[j]*r).tolist()]
    print([(k,v[1:3],np.round(v[3],2).tolist()) for k,v in out.items()][:10])
    return out


if __name__=='__main__':
    result=dict(grove=grove(),palm=palms(),rays=rays())
    (QA/'scene.json').write_text(json.dumps(result,indent=2))
    (QA/'glass.json').write_text(json.dumps(glazing(),indent=2))
