"""CPU audit of the actual installed coastal files. No renderer dependency."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import struct
import numpy as np
from coast_zones.survey import block_faces, probe, Surface
from coast_zones.mesh import palette

root=Path(__file__).resolve().parents[1]
assets=root/'assets/isla_vista'

def check(t):
    assert 0<len(t)<=19000 and len(t)*204<=4_000_000
    assert np.isfinite(t).all() and abs(t).max()<=14000
    n=abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]))
    # Same dominant-axis charts as installCoast, including vertical faces.
    axis=np.where(n[:,1]>=n.max(1),1,np.where(n[:,0]>n[:,2],0,2))
    uv=np.take_along_axis(t,np.array([[2,1],[0,2],[0,1]])[axis][:,None,:],axis=2)
    assert np.isfinite(uv).all() and abs(uv).max()<=14000
    return len(t)

def read():
    with (assets/'coast.ivc').open('rb') as f:
        magic,count=struct.unpack('<4sI',f.read(8))
        assert magic==b'IVC2' and 0<count<=480
        for _ in range(count):
            key,m,*rest=struct.unpack('<48s16s3f3I',f.read(88))
            tag,n,p=rest[-3:]
            assert 0<p<=500 and n<=19000
            assert np.isfinite(rest[:3]).all()
            material=m.rstrip(b'\0').decode()
            if material!='botanical':
                assert material in palette and tag==palette[material][3]
            assert (tag==27)==(m.rstrip(b'\0')==b'water')
            t=np.fromfile(f,'<f4',9*n).reshape(-1,3,3)
            poses=np.fromfile(f,'<f4',5*p).reshape(-1,5)
            assert len(t)==n and len(poses)==p and np.isfinite(poses).all() and abs(poses).max()<=14000
            assert (poses[:,4]>0).all()
            if m.rstrip(b'\0')==b'botanical':
                assert n==0 and key.split(b'.')[0] in (b'oak',b'gum',b'sycamore',b'pine',b'cypress',b'palm',b'grass',b'rosette',b'hedge')
                assert key.rstrip(b'\0')==key.split(b'.')[0]+b'.poses'
                if key.startswith(b'grass.'):
                    assert tag==1 and p<=500, 'Rebake grass with yaw and side lengths'
                yield key.split(b'.')[0].decode(),'botanical',t,poses
                continue
            assert (tag==42)==(m.rstrip(b'\0')==b'sward')
            zone=key.partition(b'.')[0].decode()
            limit={'Ynez':(1450,800),'Pacific':(2600,1700),'Plain':(1934,735),'NorthIV':(280,490)}.get(zone,(96,96))
            assert (np.ptp(t.mean(1)[:,[0,2]],axis=0)<=np.array(limit)+.001).all(),zone
            assert np.all(np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)>1e-8)
            check(t)
            yield key.partition(b'.')[0].decode(),m.rstrip(b'\0').decode(),t,poses
        assert not f.read()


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
    decks.extend([shp.LineString([(18+2.62*np.sin(t*2*np.pi)*np.sin(t*np.pi)**2,24+42*t)
                                 for t in np.linspace(0,40/42,81)]).buffer(1.275),
                  shp.box(219.75,67,222.25,93)])
    decks.append(shp.box(617,112,620,215))
    walk=shp.union_all(decks)
    lagoon=shp.union_all([shp.Polygon(face[:,[0,2]]) for k,m,t,_ in chunks
                          if k=='Lagoon' and m=='water' for face in t])
    trees=set()
    for k,m,t,poses in chunks:
        if k in ('DatePalm','Monterey','BlueGum','palm','cypress','gum','oak','pine','sycamore'):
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
        if m=='botanical' or k=='DatePalm' and m=='bark':poses[k].extend(p)
    for name in ('palm','rosette','hedge'):
        assert poses[name],name
    palms=np.asarray(poses['palm'])
    assert np.all((palms[:,4]>=.95)&(palms[:,4]<=1.48))
    dates=np.asarray(poses['DatePalm'])
    assert len(dates)>40 and np.all((dates[:,4]>=1.45)&(dates[:,4]<=1.85))
    palms=np.vstack((palms,dates))
    assert not poses['grass']
    def surface(pairs):
        return shp.union_all([shp.Polygon(face[:,[0,2]]) for k,m,tris,_ in chunks
                              if (k,m) in pairs for face in tris])
    paths=surface({('Lookout','dg'),('Camino','stone'),('Lagoon','dg'),
                   ('Lagoon','water'),('Promenade','stone'),('Cycleways','bitumen')})

    nearest=min((paths.distance(shp.Point(x,z)),x,z) for x,y,z,angle,scale in palms)
    assert nearest[0]>.3,nearest
    print('palm, rosette, hedge, grass poses',*(len(poses[k]) for k in ('palm','rosette','hedge','grass')))


def bearings(chunks,surface):
    count=0
    posts=0
    for name in ('West','Camino','East'):
        foundations=np.concatenate([t for k,m,t,_ in chunks if k==name and m=='precast'])
        beams=np.concatenate([t for k,m,t,_ in chunks if k==name and m=='cedar'])
        # Extract the top and bottom caps of each cast pier, then match the
        # underside of every vertical post in the serialized geometry.
        flat=foundations[np.ptp(foundations[:,:,1],axis=1)==0]
        caps=flat.reshape(-1,6,3,3)
        mid=(caps.min((1,2))+caps.max((1,2)))*.5
        for a,b in zip(mid[::2],mid[1::2]):
            x,y,z=a
            assert np.allclose(a[::2],b[::2],atol=.0001)
            ground=surface.near(x,z)
            soil=max(probe(ground,x,z))
            assert soil-y>=.799 and b[1]>=soil-.001,(name,a,b,soil)
            count+=1
        flat=beams[np.ptp(beams[:,:,1],axis=1)==0]
        ends=flat[np.all(np.isclose(np.ptp(flat,axis=1)[:,[0,2]],.155,atol=.00004),axis=1)]
        assert len(ends)>0 and len(ends)%4==0
        for cap in ends.reshape(-1,4,3,3):
            x,y,z=(cap.min((0,1))+cap.max((0,1)))*.5
            posts+=1
            foot=cap[:,:,1].min()
            assert np.min(np.linalg.norm(mid[1::2]-[x,foot,z],axis=1))<.0001,(name,x,foot,z)
    print('surveyed footing pairs',count,'load-bearing cedar posts',posts,'unseated posts 0')


def flight_clearance(chunks,beach):
    terrain=Surface(np.concatenate([beach,block_faces('14 · Recesses')]+[t for k,m,t,_ in chunks if k=='Bluff']))
    for x,z in [(21,81.4),(-16,78.9),(223,108.1)]:
        local=Surface(terrain.near(x,z,11))
        gap=float('inf')
        for j,n in enumerate((18,17,18)):
            for f in np.linspace(0,1,55):
                for cross in np.linspace(-.82,.82,7):
                    u=x-2.61+(5.22-f*4.93 if j==1 else 5.22*f)
                    h=-.35-([0,18,35][j]+f*n)*9.5/53
                    gap=min(gap,h-local.level(u,z+2*j+cross))
        assert gap>=.18,(x,z,gap)
        print('flight at X',x,'minimum deck-to-terrain distance',round(float(gap),4))


def check_landscape(chunks,mountains):
    import shapely as shp
    def mesh(zone,material):
        return np.concatenate([t for k,m,t,p in chunks if (k,m)==(zone,material)])
    def poses(kinds,material):
        return np.concatenate([p for k,m,t,p in chunks if k in kinds and m==material])

    water=mesh('Lagoon','water')
    assert np.all(water[:,:,1]==np.float32(-2.2))
    lagoon=shp.union_all(shp.polygons(water[:,:,[0,2]]))
    assert lagoon.is_valid and lagoon.geom_type=='Polygon' and not lagoon.interiors
    bed=Surface(mesh('Lagoon','ochre'))
    deck=Surface(mesh('Lagoon','cedar'))
    crib=mesh('Lagoon','crib')
    depths=[]
    for x in (623.9,627.84):
        for z in (154,160):
            assert lagoon.contains(shp.Point(x,z))
            caps=crib[np.all(np.isclose(crib[:,:,1],-3.67),axis=1)]
            footprint=probe(caps,x,z)
            assert len(footprint)>0
            depths.append(bed.level(x,z)-min(footprint))
    assert min(depths)>.45
    walk=probe(deck.near(624,157),624,157)
    assert len(walk) and np.isclose(max(walk),-.21,atol=.001)
    print('Lagoon water Y -2.2, overlook freeboard 1.99, minimum pile penetration',round(float(min(depths)),4))
    rock=poses(('rock','scree','outcrop'),'granite')
    riprap=rock[rock[:,0]>500]
    assert 180<=len(riprap)<=260
    wet=poses(('sage','iceplant','reed'),'sage')
    wet=wet[(wet[:,0]>500)&(wet[:,1]<-.5)]
    assert len(wet)>=4*(920+460+230)
    print('Lagoon rocks and wetland clumps',len(riprap),len(wet))
    land=mesh('Campus','sward')
    west=land[(land[:,:,0].min(1)<461)&(land[:,:,2].max(1)>149)]
    cover=shp.union_all(shp.polygons(west[:,:,[0,2]]))
    assert cover.covers(shp.box(440,150,460,210))
    print('Manzanita 440..460 x 150..210 turf coverage 100%')
    hills=Surface(mountains[mountains[:,:,2].max(1)>-2220].astype(float))
    trees=poses(('oak','pine','gum','palm','cypress'),'botanical')
    foothills=trees[trees[:,2]<=-1600]
    assert len(foothills) and foothills[:,2].min()>-2200
    seats=[hills.level(x,z)-y for x,y,z,_,_ in foothills]
    assert np.allclose(seats,.6,atol=.002),(min(seats),max(seats))
    north=trees[(trees[:,2]<-110)&(trees[:,2]>-600)&(trees[:,0]<622)]
    assert len(north)>=521*2.5
    print('Foothill trees, root depths, North IV tree sites',len(seats),round(float(min(seats)),4),
          round(float(max(seats)),4),len(north))
    for k in ('BlueGum','Monterey','DatePalm'):
        trees=poses([k],'bark')
        height=max(t[:,:,1].max() for zone,m,t,p in chunks if zone==k)*trees[:,4]
        print(k,len(trees),'crown range',round(float(min(height)),2),round(float(max(height)),2))
    racks=poses(['rack'],'zinc')
    plaza=racks[(racks[:,0]>=700)&(racks[:,0]<781)]
    assert len(plaza)>=20
    print('Storke racks, bicycles',len(plaza),4*len(plaza))
    print('stored vertex records',3*sum(len(t) for _,_,t,_ in chunks))


def audit(coast_only=False, plates=False):
    chunks=list(read())
    check_planting(chunks)
    print('coast chunks, unique, placed, largest tris, largest bytes upper bound:',
          len(chunks),sum(len(t) for _,_,t,_ in chunks),sum(len(t)*len(p) for _,_,t,p in chunks),
          max(len(t) for _,_,t,_ in chunks),204*max(len(t) for _,_,t,_ in chunks))
    ocean=np.concatenate([t for k,m,t,_ in chunks if k=='Pacific' and m=='water'])
    assert np.all(ocean[:,:,1]==-10.5) and ocean[:,:,2].max()==8500 and ocean[:,:,0].min()==-5500 and ocean[:,:,0].max()==7500
    mountains=np.concatenate([t for k,_,t,_ in chunks if k=='Ynez'])
    print('Pacific extent',ocean[:,:,2].max(),'Ynez peak',mountains[:,:,1].max())
    assert 950<=mountains[:,:,1].max()<=1020
    assert len(mountains)==279*95*2
    points=np.unique(mountains.reshape(-1,3),axis=0)
    assert len(points)==280*96 and np.allclose(points[points[:,2]==-1600,1],-.44)
    assert np.allclose(points.min(0)[[0,2]],[-4800,-6400])
    assert np.allclose(points.max(0)[[0,2]],[6800,-1600])
    for x,z in [(21,66),(719,5)]:
        angle=np.degrees(np.arctan2(points[:,1]-1.3,np.hypot(points[:,0]-x,points[:,2]-z))).max()
        print('crest elevation at',x,z,round(float(angle),3))
        assert 9<=angle<=10.1
    counts=Counter(k for k,*_ in chunks)
    assert 20<=counts['Pacific']<=30 and 48<=counts['Ynez']<=60
    assert 30<=counts['NorthIV']+counts['Plain']<=50
    print('botanical poses',sum(len(p) for _,m,_,p in chunks if m=='botanical'))
    check_landscape(chunks,mountains)
    assert max(len(t) for k,m,t,p in chunks if k=='Ynez')<=15000
    assert sum(len(t) for _,_,t,_ in chunks)<=1100000
    beach=np.concatenate([block_faces('14 · Tide line')]+[t for k,m,t,_ in chunks if k=='Berm'])
    flight_clearance(chunks,beach)
    bearings(chunks,Surface(np.concatenate([beach,block_faces('14 · Recesses')]+[t for k,m,t,_ in chunks if k=='Bluff' and m in ('sward','ochre','stone','dg','granite')])))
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
    if plates:
        from coast_zones.plates import build
        build(chunks)
    if coast_only:
        print('Coast-only audit passed. Desktop vehicle and shader gates not run.')
        return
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
    stale=[p.name for p in (root/'shaders').glob('*') if p.suffix in ('.glsl','.comp','.rgen')
           and (not (root/'build-fast/shaders'/p.name).exists() or p.read_bytes()!=(root/'build-fast/shaders'/p.name).read_bytes())]
    assert not stale,('shader source/install mismatch',sorted(stale))
    print('shader sources synchronized')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--coast-only',action='store_true',help='Exclude separate vehicle and installed shader checks')
    parser.add_argument('--plates',action='store_true',help='Render CPU geometry studies from the decoded packets')
    args=parser.parse_args()
    audit(args.coast_only,args.plates)
