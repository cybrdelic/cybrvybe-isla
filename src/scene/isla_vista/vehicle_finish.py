"""Bake local crevice darkening into the existing vehicle vertices. 
Run on clean runtime GLBs before installation. Positions, normals, UVs,
indices, material names, images and rig transforms are preserved.
"""
import argparse,json,struct
from pathlib import Path
import numpy as np
import open3d as o3d

def read(src):
    raw=src.read_bytes()
    assert struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw))
    length=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+length])
    data=raw[28+length:][:doc['buffers'][0]['byteLength']]
    def values(i):
        a=doc['accessors'][i]
        v=doc['bufferViews'][a['bufferView']]
        assert 'byteStride' not in v and v.get('buffer',0)==0
        cols={'VEC3':3,'SCALAR':1}[a['type']]
        return np.frombuffer(data,{5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']],
            a['count']*cols,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,cols)
    pieces=[]
    seen=set()
    for n in doc['nodes']:
        if 'mesh' not in n: continue
        assert n['mesh'] not in seen and not any(k in n for k in ['rotation','scale','children'])
        seen.add(n['mesh'])
        mat=np.array(n.get('matrix',np.eye(4).flatten()),'f').reshape(4,4).T
        assert np.allclose(mat[:3,:3],np.eye(3))
        group=n['name'].split('__')[0]
        for pr in doc['meshes'][n['mesh']]['primitives']:
            attrs=pr['attributes']
            assert 'COLOR_0' not in attrs, 'Use the unmodified source as input'
            m=doc['materials'][pr['material']]['name']
            p=values(attrs['POSITION'])+np.array(n.get('translation',mat[:3,3]),'f')
            pieces.append((group,m,pr,p,values(attrs['NORMAL']),values(pr['indices']).reshape(-1,3).astype('uint32')))
    return doc,data,pieces

def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-10)

def cavity(sc,p,n,count):
    # Short, cosine-weighted visibility probes. Limit the reach to 65 mm so
    # broad illumination and vehicle-ground contact stay with the path tracer.
    n=unit(n)
    axis=np.eye(3,dtype='f')[np.argmin(abs(n),axis=1)]
    u=unit(np.cross(n,axis));v=np.cross(n,u)
    origin=p+n*.0012
    ao=np.zeros(len(p),'f')
    for k in range(count):
        r=np.sqrt((k+.5)/count);angle=k*2.39996323
        d=(np.cos(angle)*u+np.sin(angle)*v)*r+n*np.sqrt(1-r*r)
        ray=np.column_stack([origin,d]).astype('f')
        hit=sc.cast_rays(ray,nthreads=5)['t_hit'].numpy()
        ao+=np.maximum(0,1-hit/.065)**2
    return ao/count

def bake(src,dst,count=16):
    doc,data,pieces=read(src)
    buf=bytearray(data)
    def surface(m):
        return m.split('__')[-1].lower()
    def skip(g,m):
        return g.startswith(('Glass','Lights')) or any(x in surface(m) for x in ('lens','glass','canopy','mirror','polycarbonate','plate_letter'))
    stats=[]
    for group in sorted(set(q[0] for q in pieces)):
        parts=[q for q in pieces if q[0]==group and not skip(*q[:2])]
        if not parts: continue
        sc=o3d.t.geometry.RaycastingScene(nthreads=5)
        for _,_,_,p,n,f in parts:
            sc.add_triangles(np.ascontiguousarray(p),f)
        for _,m,pr,p,n,f in parts:
            ao=cavity(sc,p,n,count)
            # Smooth only over shared vertices. Keep intentional material and
            # crease boundaries isolated. No directional sun occlusion baked in.
            i=f.ravel();j=f[:,[1,2,0]].ravel()
            sums=np.bincount(i,ao[j],len(p))+np.bincount(j,ao[i],len(p))
            weight=np.bincount(i,minlength=len(p))+np.bincount(j,minlength=len(p))
            ao=.55*ao+.45*sums/np.maximum(1,weight)
            gain=1-.44*np.clip(ao,0,1)
            assert np.isfinite(gain).all()
            rgba=np.full((len(p),4),255,'uint8')
            rgba[:,:3]=np.rint(gain[:,None]*255)
            buf.extend(bytes(-len(buf)%4))
            view=dict(buffer=0,byteOffset=len(buf),byteLength=rgba.nbytes,target=34962)
            acc=dict(bufferView=len(doc['bufferViews']),componentType=5121,normalized=True,count=len(p),type='VEC4')
            pr['attributes']['COLOR_0']=len(doc['accessors'])
            doc['bufferViews'].append(view);doc['accessors'].append(acc)
            buf.extend(rgba.tobytes());stats.append(rgba[:,0])
    doc['buffers'][0]['byteLength']=len(buf)
    blob=json.dumps(doc,separators=(',',':')).encode()
    blob+=b' '*(-len(blob)%4)
    dst.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(blob)+len(buf)+28,len(blob),b'JSON')+blob+struct.pack('<I4s',len(buf),b'BIN\0')+buf)
    print(src.name,len(np.concatenate(stats)),np.percentile(np.concatenate(stats),[1,50,99]),flush=True)
def finish_new_export(path):
    """For a freshly simplified and conditioned GLB. Leave the input usable if a bake fails."""
    path=Path(path)
    candidate=path.with_suffix('.finish.tmp')
    bake(path,candidate)
    candidate.replace(path)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('destination',type=Path)
    a=parser.parse_args()
    a.destination.mkdir(exist_ok=True,parents=True)
    for src in sorted(a.source.glob('*_rt.glb')):
        dst=a.destination/src.name
        assert src.resolve()!=dst.resolve()
        bake(src,dst)

