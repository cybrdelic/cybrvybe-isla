"""Refresh the modeled plaster coat on an existing mineral export with unchanged topology."""
from front_install import *
from frontage import get,local,renderwall,world,normal,np,publish
import sys
from mortar import work
def wall(g):
    n=next(n for n in g['nodes'] if n['name']=='6570 / Capped garden wall')
    return n,g['meshes'][n['mesh']]['primitives'][0]
with exclusive(ROOT/'build-fast/publish-assets.lock'):
    raw,fetch=get(backup)
    staged=read(stage,'block.gltf')
    def location(i):
        a=staged['accessors'][i];v=staged['bufferViews'][a['bufferView']]
        return a,v['byteOffset'],v['byteLength']
    marker=stage/'.publishing'
    def patch(p,faces,uv,c):
        pr=next(prims)
        from spall import break_edge
        kind=staged['materials'][pr['material']]['name'].split()[-1]
        loss=break_edge(kind,p,c)
        print(kind,'max recession mm',round(float(loss.max(initial=0)*1000),2),flush=True)
        p=world(p);nor=np.zeros_like(p)
        for i in range(0,len(faces),32000):
            group=faces[i:i+32000]
            a,b,d=p[group].transpose(1,0,2)
            vec=np.cross(b-a,d-a)
            for j in group.T:np.add.at(nor,j,vec)
        nor/=np.maximum(np.linalg.norm(nor,axis=1)[:,None],1e-20)
        nor[np.linalg.norm(nor,axis=1)<.9]=[0,1,0]
        _,start,size=location(pr['indices'])
        target.seek(start)
        assert np.array_equal(np.frombuffer(target.read(size),'<u4'),faces.ravel())
        marker.write_text('Floating the finish coat')
        for attr,val in [('POSITION',p),('NORMAL',nor),('COLOR_0',c.clip(.01,1.)),('TEXCOORD_0',uv)]:
            a,offset,nbytes=location(pr['attributes'][attr])
            val=np.ascontiguousarray(val,'<f4')
            assert val.nbytes==nbytes and np.isfinite(val).all()
            a.update(min=val.min(0).tolist(),max=val.max(0).tolist())
            target.seek(offset);target.write(val.tobytes())
        print('Updated',len(faces),'triangles',flush=True)
    with (stage/'block.bin').open('r+b') as target:
        if '--curb' in sys.argv or '--edges' in sys.argv:
            prims=iter([p for m in staged['meshes'] for p in m['primitives'] if staged['materials'][p['material']]['name']=='6570 rolled'])
            publish(raw,lambda x:0,stage,curb_only=patch)
            assert next(prims,None) is None
        if '--curb' not in sys.argv or '--edges' in sys.argv:
            prims=iter([wall(staged)[1]])
            n,pr=wall(raw)
            patch(*renderwall(local(n,fetch(pr['attributes']['POSITION']))))
        assert next(prims,None) is None
    (stage/'block.gltf').write_text(json.dumps(staged,separators=(',',':')))
    marker.unlink()
