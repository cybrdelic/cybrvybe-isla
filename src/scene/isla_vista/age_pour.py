"""Rework only the mineral vertices of an intact, installed 6570 frontage."""
import numpy as np
from front_install import *
from spall import break_edge
from frontage import get,local,world,normal
from mortar import work

def process():
    g,fetch=get(live)
    assert read(live,manifest)['scene']==digest(live/'block.gltf')
    assert read(live,manifest)['scene'].startswith('a4995c6c91e88d49')
    assert (stage/'block.bin').stat().st_size==(live/'block.bin').stat().st_size
    marker=stage/'.publishing'
    marker.write_text('Refitting edge profiles')
    def patch(i,values):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
        raw=np.ascontiguousarray(values,dtype='<f4')
        assert raw.nbytes==v['byteLength'] and np.isfinite(raw).all()
        a.update(min=raw.min(0).tolist(),max=raw.max(0).tolist())
        stream.seek(v['byteOffset']);stream.write(raw.tobytes())
    records=[]
    with (stage/'block.bin').open('r+b') as stream:
        for n in g['nodes']:
            if n['name'] not in ['6570 / Capped garden wall','6570 / custom masonry.002']:continue
            for pr in g['meshes'][n['mesh']]['primitives']:
                kind=g['materials'][pr['material']]['name'].split()[-1]
                if kind not in ['ochre','rolled','broom']:continue
                ix=pr['attributes']
                p=local(n,fetch(ix['POSITION']));c=fetch(ix['COLOR_0']).reshape(-1,3).copy()
                f=fetch(pr['indices']).reshape(-1,3)
                start=p.copy()
                delta=break_edge(kind,p,c)
                dist=np.linalg.norm(p-start,axis=1)
                if not dist.max():continue
                assert dist.max()<.07,(kind,dist.max(),start[dist.argmax()])
                data=dict(material=kind,verticesOver1mm=int((dist>.001).sum()),maxLossMM=float(dist.max()*1000))
                print(data,flush=True);records.append(data)
                del start,dist,delta
                p=world(p).astype('f')
                nor=np.zeros_like(p)
                for begin in range(0,len(f),24000):
                    ids=f[begin:begin+24000]
                    a,b,d=p[ids].transpose(1,0,2)
                    vec=np.cross(b-a,d-a)
                    for ix0 in ids.T:np.add.at(nor,ix0,vec)
                for begin in range(0,len(p),24000):
                    part=nor[begin:begin+24000]
                    length=np.linalg.norm(part,axis=1)
                    part/=np.maximum(length[:,None],1.e-16)
                    part[length<1.e-16]=[0,1,0]
                for key,val in [('POSITION',p),('NORMAL',nor),('COLOR_0',c.clip(.01,1))]:patch(ix[key],val)
                del p,nor,val,c
    (stage/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
    (work/'damage.json').write_text(json.dumps(records,indent=2))
    marker.unlink()
if __name__=='__main__':
    from ready_pour import remaining
    while remaining()<1.45:
        time.sleep(5)
    with exclusive(ROOT/'build-fast/publish-assets.lock'):process()
