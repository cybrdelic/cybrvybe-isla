"""CPU audit of the actual installed coastal files. No renderer dependency."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import struct
import numpy as np

root=Path(__file__).resolve().parents[1]
assets=root/'assets/isla_vista'

def check(t):
    assert 0<len(t)<=19000 and len(t)*204<=4_000_000
    assert np.isfinite(t).all() and abs(t).max()<=1650
    n=abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]))
    # Same dominant-axis charts as installCoast, including vertical faces.
    axis=np.where(n[:,1]>=n.max(1),1,np.where(n[:,0]>n[:,2],0,2))
    uv=np.take_along_axis(t,np.array([[2,1],[0,2],[0,1]])[axis][:,None,:],axis=2)
    assert np.isfinite(uv).all() and abs(uv).max()<=1650
    return len(t)

def read():
    with (assets/'coast.ivc').open('rb') as f:
        magic,count=struct.unpack('<4sI',f.read(8))
        assert magic==b'IVC2' and count<=4096
        for _ in range(count):
            key,m,*rest=struct.unpack('<48s16s3f3I',f.read(88))
            tag,n,p=rest[-3:]
            assert 0<p<=512
            assert (tag==27)==(m.rstrip(b'\0')==b'water')
            t=np.fromfile(f,'<f4',9*n).reshape(-1,3,3)
            poses=np.fromfile(f,'<f4',5*p).reshape(-1,5)
            assert len(poses)==p and np.isfinite(poses).all() and abs(poses).max()<=2500
            assert (poses[:,4]>0).all()
            if m.rstrip(b'\0')==b'botanical':
                assert n==0 and key.split(b'.')[0] in (b'oak',b'gum',b'sycamore',b'pine',b'cypress',b'palm',b'grass',b'rosette',b'hedge')
                if key.startswith(b'grass.'):
                    assert tag==1 and p<=500, 'Rebake grass with yaw and side lengths'
                yield key.split(b'.')[0].decode(),'botanical',t,poses
                continue
            assert (tag==42)==(m.rstrip(b'\0')==b'sward')
            assert np.linalg.norm(np.ptp(t.reshape(-1,3),axis=0))<96
            check(t)
            yield key.partition(b'.')[0].decode(),m.rstrip(b'\0').decode(),t,poses
        assert not f.read()


def sand():
    scene=json.loads((assets/'block.gltf').read_text())
    def data(idx):
        a=scene['accessors'][idx]
        v=scene['bufferViews'][a['bufferView']]
        dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]
        size=3 if a['type']=='VEC3' else 1
        assert v.get('byteStride',size*np.dtype(dtype).itemsize)==size*np.dtype(dtype).itemsize
        return np.memmap(assets/'block.bin',dtype,'r',offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                         shape=(a['count'],size))
    node=next(n for n in scene['nodes'] if n.get('name')=='14 · Tide line')
    return np.concatenate([data(p['attributes']['POSITION'])[data(p['indices']).reshape(-1,3)]
                           for p in scene['meshes'][node['mesh']]['primitives']])

def probe(t,x,z):
    a,b,c=t[:,0],t[:,1],t[:,2]
    u,v=b-a,c-a
    det=u[:,0]*v[:,2]-u[:,2]*v[:,0]
    det[abs(det)<1e-9]=np.nan
    dx,dz=x-a[:,0],z-a[:,2]
    i=(dx*v[:,2]-dz*v[:,0])/det
    j=(dz*u[:,0]-dx*u[:,2])/det
    good=(i>=-1e-4)&(j>=-1e-4)&(i+j<=1.0001)
    return (a[:,1]+i*u[:,1]+j*v[:,1])[good]

def route(name,chunks,beach):
    x,z,toe={'West':(-16,78.9,98),'Camino':(21,81.4,88),'East':(223,108.1,114)}[name]
    t=np.concatenate([t for k,m,t,_ in chunks if k==name and m not in ('tread','crib','cast')])
    l,r=x-2.61,x+2.61
    pts=[(l-.8,z-5),(l-.8,z),(r+.84,z),(r+.84,z+2),(l-.52,z+2),
         (l-.52,z+4),(r+.87,z+4),(r+.87,toe+.775),(r-4.8,toe+.775)]
    near=beach[(abs(beach[:,0,0]-x)<9)&(abs(beach[:,0,2]-toe)<7)]
    last=-.35
    step=0
    for a,b in zip(pts,pts[1:]):
        for u,v in np.linspace(a,b,int(np.linalg.norm(np.subtract(a,b))*20)+2):
            h=np.r_[probe(t,u,v),probe(near,u,v)]
            top=max(h[h<last+.24],default=-100.)
            step=max(step,abs(top-last))
            assert abs(last-top)<=.04,(name,u,v,last,top)
            last=top
    gap=last-max(probe(near,*pts[-1]))
    print(name,'max sample change, apron gap',round(float(step),4),round(float(gap),4))
    assert gap<.075

def check_trees(chunks,garden):
    import re
    import shapely as shp
    # Use the full walking widths, including both switchbacks and toe aprons.
    decks=[]
    for x,start,z,toe in [(21,64,81.4,88),(-16,70,78.9,98),(223,93,108.1,114)]:
        decks.extend([shp.box(x-4.41,start,x-1.61,z+1),
                      shp.box(x-4.41,z-1,x+4.38,z+5),
                      shp.box(x-2.19,z+5,x+4.38,toe+1.55)])
    decks.extend([shp.LineString([(18+3*np.sin(t*2*np.pi)*np.sin(t*np.pi),24+40*t)
                                 for t in np.linspace(0,1,55)]).buffer(1.275),
                  shp.box(219.75,67,222.25,93)])
    walk=shp.union_all(decks)
    lagoon=shp.union_all([shp.Polygon(face[:,[0,2]]) for k,m,t,_ in chunks
                          if k=='Lagoon' and m=='water' for face in t])
    trees=set()
    for k,m,t,poses in chunks:
        if k in ('palm','cypress','gum','oak','pine','sycamore'):
            trees.update((k,float(x),float(z)) for x,_,z,_,_ in poses)
    block=json.loads((assets/'block.gltf').read_text())
    for n in block['nodes']:
        if n['name'].endswith(('Shore canopy / 7500','Shore canopy / 7501')):continue
        if 'Shore canopy /' in n['name']:
            # These trunks are baked in world space, unlike the street crowns.
            mesh=block['meshes'][n['mesh']]
            p=next(p for p in mesh['primitives'] if block['materials'][p['material']]['name']=='Palm fibre')
            a=block['accessors'][p['attributes']['POSITION']]
            v=block['bufferViews'][a['bufferView']]
            xyz=np.memmap(assets/'block.bin','<f4','r',offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                          shape=(a['count'],3))
            x,_,z=xyz[xyz[:,1]<a['min'][1]+.08].mean(0)
            trees.add(('shore',float(x),float(z)))
        if not n['name'].startswith('T | Street crown'):continue
        x,_,z=n['matrix'][12:15]
        if (14<x<24 and z>23 or z>np.clip(68+.13*x,61,101) or
            z>52 and 13<x<29 or z>67 and abs(x+16)<7 or z>64 and abs(x-223)<7):continue
        trees.add(('block',x,z))
    source=root/'src/scene/isla_vista'
    def rows(text):
        for line in text.split('}'):
            values=re.findall(r'(-?[0-9.]+)f',line)
            if len(values)>=4:yield list(map(float,values))
    west=(source/'world_upgrade.cpp').read_text().split('kWestGrove[] = {')[1].split('};')[0]
    trees.update(('west',x,z) for x,z,*_ in rows(west))
    habitat=(source/'east_block.inl').read_text().split('habitat[][4]={')[1].split('#include')[0]
    trees.update(('east',x,z) for x,_,z,_ in rows(habitat))
    trees.update(('east',x,z) for x,_,z,_ in rows((source/'east_canopy.inl').read_text()))
    trees.update(('garden',x,z) for x,z,_ in garden if z<=68+.13*x)
    trees.update(('move',x,z) for _,_,x,z in rows((source/'east_trees.inl').read_text()))
    nearest=min((walk.distance(shp.Point(x,z)),k,x,z) for k,x,z in trees)
    assert nearest[0]>=2.2,nearest
    for k,x,z in trees:
        assert not lagoon.covers(shp.Point(x,z)),(k,x,z)
        limit=max(61,68+.13*x) if x<448 else 220
        assert z<=limit,(k,x,z,limit)
    print('tree sites screened',len(trees),'minimum stair clearance',round(nearest[0],3),
          'shoreline envelope and lagoon violations 0')

def check_planting(chunks):
    import shapely as shp
    poses=defaultdict(list)
    for k,m,t,p in chunks:
        if m=='botanical':poses[k].extend(p)
    for name in ('palm','rosette','hedge','grass'):
        assert poses[name],name
    palms=np.asarray(poses['palm'])
    assert np.all((palms[:,4]>=.95)&(palms[:,4]<=1.48))
    grass=np.asarray(poses['grass'])
    assert np.all((grass[:,3]>=0)&(grass[:,3]<=2*np.pi))
    # Positive rotation about Y turns +X toward -Z.
    from shapely.affinity import rotate
    tiles=shp.union_all([rotate(shp.box(x-s/2,z-s/2,x+s/2,z+s/2),-yaw,use_radians=True)
                         for x,_,z,yaw,s in grass.astype(float)])
    def surface(pairs):
        return shp.union_all([shp.Polygon(face[:,[0,2]]) for k,m,tris,_ in chunks
                              if (k,m) in pairs for face in tris])
    paths=surface({('Lookout','dg'),('Camino','stone'),('Lagoon','dg'),
                   ('Lagoon','water'),('Promenade','stone'),('Cycleways','bitumen')})
    assert tiles.intersection(paths).area<1e-5
    assert all(paths.distance(shp.Point(x,z))>.3 for x,y,z,angle,scale in palms)
    lawn=shp.box(12,24,30,74)-paths-surface({("Lookout","cedar")})
    covered=lawn.intersection(tiles).area/lawn.area
    assert lawn.difference(tiles).area<.001
    print('palm, rosette, hedge, grass poses',*(len(poses[k]) for k in ('palm','rosette','hedge','grass')))
    print('Lookout tile footprints / lawn excluding paths and timber',round(100*covered,2),'percent')

def audit():
    chunks=list(read())
    check_planting(chunks)
    print('coast chunks, unique, placed, largest tris, largest bytes upper bound:',
          len(chunks),sum(len(t) for _,_,t,_ in chunks),sum(len(t)*len(p) for _,_,t,p in chunks),
          max(len(t) for _,_,t,_ in chunks),204*max(len(t) for _,_,t,_ in chunks))
    ocean=np.concatenate([t for k,m,t,_ in chunks if k=='Pacific' and m=='water'])
    assert np.all(ocean[:,:,1]==-10.5) and ocean[:,:,2].max()==1100
    mountains=np.concatenate([t for k,_,t,_ in chunks if k=='Ynez'])
    print('Pacific extent',ocean[:,:,2].max(),'Ynez peak',mountains[:,:,1].max())
    assert mountains[:,:,1].max()<=190 and mountains[:,:,1].max()>=145
    assert len(mountains)==3072
    assert np.allclose(mountains.min((0,1))[[0,2]],[-650,-1220])
    assert np.allclose(mountains.max((0,1))[[0,2]],[1650,-520])
    print('botanical poses',sum(len(p) for _,m,_,p in chunks if m=='botanical'))
    beach=sand()
    for name in ('Camino','East','West'):
        route(name,chunks,beach)
        deck=np.concatenate([t for k,m,t,_ in chunks if k==name and m=='cedar'])
        n=np.cross(deck[:,1]-deck[:,0],deck[:,2]-deck[:,0])
        n/=np.linalg.norm(n,axis=1)[:,None]
        flights=deck[(n[:,1]>.84)&(n[:,1]<.86)&(np.ptp(deck[:,:,0],axis=1)>4)&(np.ptp(deck[:,:,2],axis=1)>1.8)]
        assert len(flights)==6
        levels=sorted(set(flights[:,:,1].flat))
        assert len(levels)==4 and np.allclose([levels[0],levels[-1]],[-9.85,-.35])
        slopes=np.ptp(flights[:,:,1],axis=1)/np.ptp(flights[:,:,0],axis=1)
        assert np.allclose(slopes,9.5/53/.29,atol=1e-5)
        print(name,'deck levels',np.round(levels,4),'slope',slopes.max())
    counts=[]
    roofs=Counter()
    ways=set()
    campus=set()
    with (assets/'del_playa_east.ivm').open('rb') as f:
        magic,count=struct.unpack('<4sI',f.read(8))
        assert magic==b'IVE4'
        for _ in range(count):
            key,m,n=struct.unpack('<48s48sI',f.read(100))
            if b' way ' in key:ways.add(key)
            if key.startswith(b'UCSB '):campus.add(key)
            t=np.fromfile(f,'<f4',n*9).reshape(-1,3,3)
            ids=defaultdict(list)
            for i,k in enumerate(np.floor(t.mean(1)[:,[0,2]]/32).astype(int)):
                ids[tuple(k)].append(i)
            for rows in ids.values():
                for i in range(0,len(rows),19000):
                    counts.append(check(t[rows[i:i+19000]]))
            if m.startswith((b'Shingle',b'Roof ')):roofs[m]+=n
        doors,trees=struct.unpack('<II',f.read(8))
        labels={f.read(32)[:6] for _ in range(doors)}
        check_trees(chunks,np.fromfile(f,'<f4',trees*3).reshape(-1,3))
    print('east chunks, tris, max tris, max bytes, addresses, roof families:',len(counts),sum(counts),max(counts),max(counts)*204,len(labels),len(roofs))
    print('east surveyed ways, existing campus buildings',len(ways),len(campus))
    vehicle_total=0
    for model in ('supra27','nova80','rav4_47','willys_mb'):
        with (assets/'vehicles_opt'/f'{model}_rt.glb').open('rb') as f:
            magic,version,size,n,kind=struct.unpack('<4s4I',f.read(20))
            assert magic==b'glTF' and version==2 and kind==0x4e4f534a
            doc=json.loads(f.read(n))
            for mesh in doc['meshes']:
                for prim in mesh['primitives']:
                    assert 'NORMAL' in prim['attributes']
                    vehicle_total+=doc['accessors'][prim['indices']]['count']//3
    assert vehicle_total<=650000
    print('optimized vehicle triangles',vehicle_total)
    total=0
    for model in ('supra27','nova80','rav4_47','willys_mb'):
        with (assets/'vehicles'/f'{model}_rt.glb').open('rb') as f:
            n=struct.unpack('<4s4I',f.read(20))[3]
            doc=json.loads(f.read(n))
            for mesh in doc['meshes']:
                for prim in mesh['primitives']:
                    assert 'NORMAL' in prim['attributes']
                    total+=doc['accessors'][prim['indices']]['count']//3
    print('default Class-A triangles',total,'desktop geometry gate', 'PASS' if total<=650000 else 'FAIL')
    for p in (root/'shaders').glob('*'):
        if p.suffix in ('.glsl','.comp','.rgen'):
            assert p.read_bytes()==(root/'build-fast/shaders'/p.name).read_bytes(),p
    print('shader sources synchronized')

if __name__=='__main__':audit()
