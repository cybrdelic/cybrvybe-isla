"""Offline hybrid GLB rebuild. Source primitives are selected whole, including AO and UVs."""
import json
import struct
from pathlib import Path
import numpy as np
from scipy import sparse

ROOT = Path(__file__).resolve().parents[1] / 'assets/isla_vista'
TYPES = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}


def read(path):
    data = path.read_bytes()
    n = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20:20+n]), data[28+n:]


def array(src, index):
    doc, data = src
    a = doc['accessors'][index]
    v = doc['bufferViews'][a['bufferView']]
    dt = np.dtype(TYPES[a['componentType']])
    k = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.ndarray((a['count'],k),dt,data,v.get('byteOffset',0)+a.get('byteOffset',0),
                      (v.get('byteStride',k*dt.itemsize),dt.itemsize))


def norm(x):
    return np.linalg.norm(x,axis=-1)


def unit(x):
    return x/np.maximum(norm(x)[:,None],1e-24)


def cross(x,f):
    a,b,c = x[f.T]
    return np.cross(b-a,c-a)


def fair(attrs,f,move,pillar=False):
    x = attrs['POSITION'].astype(float)
    original = cross(x,f)
    fn = unit(original)
    # Pair directed face corners across manifold edges, preserving authored splits.
    corners = np.arange(f.size).reshape(f.shape)
    nxt = np.roll(corners,-1,1).ravel()
    ids = f.ravel()
    lo,hi = np.minimum(ids,ids[nxt]),np.maximum(ids,ids[nxt])
    key = lo*len(x)+hi
    order = key.argsort()
    _,first,count = np.unique(key[order],return_index=True,return_counts=True)
    left = order[first[count==2]]
    right = order[first[count==2]+1]
    smooth = (np.sum(fn[left//3]*fn[right//3],1)>np.cos(np.deg2rad(36))) & (ids[left]==ids[nxt[right]])
    fixed = np.ones(len(ids),bool)
    left,right = left[smooth],right[smooth]
    fixed[left] = fixed[right] = False
    lock = np.zeros(len(x),bool)
    lock[lo[fixed]] = lock[hi[fixed]] = True
    adj = sparse.csr_matrix((np.ones(len(ids)),(ids,ids[nxt])),shape=(len(x),len(x)))
    degree = np.maximum(1,adj.sum(1).A)
    start = x.copy()
    for weight in (.28,-.29)*(3 if move else 0):
        delta = weight*(adj@x/degree-x)
        delta[lock] = 0
        x += delta
    d = x-start
    x = start+d*np.minimum(1,.0008/np.maximum(norm(d),1e-20))[:,None]
    # Reject displacement around any collapsing or reversing triangle.
    for _ in range(12):
        new = cross(x.astype('f').astype(float),f)
        bad = np.sum(new*original,1)<.6*np.sum(original**2,1)
        if not bad.any():
            break
        x[f[bad]] = start[f[bad]]
    else:
        x = start
    x = x.astype('f').astype(float)
    if pillar:
        # XA30 rear roof return, mirrored about the longitudinal centreline.
        # Restrain tangential drift and keep shut lines and trim boundaries fixed.
        baseline=x.copy()
        radius = norm((np.column_stack((abs(start[:,0]),start[:,1:]))-[.67,1.535,-1.69])/[.13,.125,.18])
        blend = np.clip(1-radius**2,0,1)**2
        blend[lock] = 0
        for _ in range(9):
            n = np.zeros_like(x)
            np.add.at(n,ids,np.repeat(cross(x,f),3,axis=0))
            n = unit(n)
            offset = np.sum((adj@x/degree-x)*n,axis=1)
            x += n*(.48*blend*offset)[:,None]
        delta=x-baseline
        x=baseline+delta*np.minimum(1,.004/np.maximum(norm(delta),1e-20))[:,None]
        # Back off just the failing neighbourhood, independent of global fairing.
        before=cross(baseline,f)
        for _ in range(64):
            x=x.astype('f').astype(float)
            bad=np.sum(cross(x,f)*before,1)<.65*np.sum(before**2,1)
            if not bad.any():break
            x[f[bad]]=baseline[f[bad]]
        else:
            raise ValueError('Unstable D-pillar topology')
    area = cross(x,f)
    graph = sparse.coo_matrix((np.ones(2*len(left)),(np.r_[left,nxt[left]],np.r_[nxt[right],right])),
                              shape=(f.size,f.size))
    size,group = sparse.csgraph.connected_components(graph,directed=False)
    take = np.empty(size,int)
    take[group] = ids
    normals = np.zeros((size,3))
    for j in range(3):
        u,v = (unit(x[f[:,(j+k)%3]]-x[f[:,j]]) for k in (1,2))
        angle = np.arccos(np.clip(np.sum(u*v,1),-1,1))
        np.add.at(normals,group[j::3],area*angle[:,None])
    normals = unit(normals)
    if pillar:
        # Filter only within the smooth corner graph. Area weighting alone
        # lets a long skinny face dominate the highlight at the hinge.
        tri = group.reshape(-1,3)
        links = sparse.csr_matrix((np.ones(f.size),(group,np.roll(tri,1,1).ravel())),shape=(size,size))
        for _ in range(4):
            normals = unit(normals + unit(links@normals)*blend[take,None])
    invalid = norm(normals)<.5
    normals[invalid] = attrs['NORMAL'][take[invalid]]
    # A chain of locally smooth faces can still wrap around a thin return.
    # Separate only corners outside the feature cone.
    face = np.repeat(unit(area),3,axis=0)
    far = np.sum(normals[group]*face,1)<np.cos(np.deg2rad(36))
    far &= norm(face)>.5
    group[far] = size+np.arange(far.sum())
    take = np.r_[take,ids[far]]
    normals = np.vstack((normals,face[far]))
    out = {k:v[take] for k,v in attrs.items()}
    out.update(POSITION=x[take].astype('f'),NORMAL=normals.astype('f'))
    return out,group.reshape(f.shape)


def select(mesh,material):
    s = material.lower().split('__')[-1]
    if mesh.startswith(('Steering','Wheel','Filament')):
        return 'lean'
    if s in ('paint','mica','xa30 mica','body15','enamel','xa30 enamel') or 'glass' in s or 'canopy' in s:
        return 'fair'
    if mesh.startswith('Lights') or any(t in s for t in
        ('trim','polished','bright','chrome','lens','satin','seal','frit','aluminium','silver','reveal','edge','xa30 ink','brushed','smoke','lip','mirror','polycarbonate','piping','burnished','indicator','plate_letter','vented carbon')):
        return 'source'
    return 'lean'


def primitives(doc):
    for m in doc['meshes']:
        for p in m['primitives']:
            yield m['name'],p


def metrics(path):
    src = read(path)
    aspects,angles = [],[]
    total = 0
    for _,p in primitives(src[0]):
        for i in p['attributes'].values():
            assert np.isfinite(array(src,i)).all()
        x,n = (array(src,p['attributes'][k]).astype(float) for k in ('POSITION','NORMAL'))
        f = array(src,p['indices']).reshape(-1,3)
        total += len(f)
        a = cross(x,f)
        ok = norm(a)>1e-14
        f,a = f[ok],a[ok]
        aspects.append(np.max(norm(x[f]-x[np.roll(f,1,1)])**2,1)/norm(a))
        angles.append(np.rad2deg(np.arccos(np.clip((unit(n)[f]*unit(a)[:,None]).sum(2),-1,1))).ravel())
    angles = np.concatenate(angles)
    return [total,path.stat().st_size/1e6,np.percentile(np.concatenate(aspects),95),
            np.percentile(angles,95),angles.max(),total-len(angles)//3]


def rebuild(name):
    full = read(ROOT/'vehicles_backup_2.7M'/name)
    lean = read(ROOT/'vehicles_opt'/name)
    doc = json.loads(json.dumps(full[0]))
    assert doc['nodes']==lean[0]['nodes']
    assert [m['name'] for m in doc['materials']]==[m['name'] for m in lean[0]['materials']]
    doc['materials'] = lean[0]['materials']
    doc.update(bufferViews=[],accessors=[])
    blob = bytearray()

    def view(raw):
        blob.extend(bytes(-len(blob)%4))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(blob),byteLength=len(raw)))
        blob.extend(raw)
        return len(doc['bufferViews'])-1

    for im in doc.get('images',[]):
        if 'bufferView' in im:
            v = full[0]['bufferViews'][im['bufferView']]
            pos = v.get('byteOffset',0)
            im['bufferView'] = view(full[1][pos:pos+v['byteLength']])
    counts = dict(lean=0,source=0,fair=0)
    for (mesh,p),(_,q) in zip(primitives(doc),primitives(lean[0]),strict=True):
        assert p['material']==q['material']
        mode = select(mesh,doc['materials'][p['material']]['name'])
        src,r = (lean,q) if mode=='lean' else (full,p)
        attrs = {k:array(src,i) for k,i in r['attributes'].items()}
        f = array(src,r['indices']).astype(np.int64).reshape(-1,3)
        counts[mode] += len(f)
        if mode!='lean':
            attrs,f = fair(attrs,f,mode=='fair',name=='rav4_47_rt.glb' and mesh=='Chassis_Body__62_XA30 mica')
        for k,v in [*attrs.items(),('indices',f.astype('<u4' if f.max()>65535 else '<u2').reshape(-1,1))]:
            index = k=='indices'
            a = dict(src[0]['accessors'][r[k] if index else r['attributes'][k]])
            a.update(bufferView=view(v.tobytes()),byteOffset=0,count=len(v))
            if index:
                a['componentType'] = 5125 if v.itemsize==4 else 5123
            for bound in ('min','max'):
                if bound in a or k=='POSITION':
                    a[bound] = getattr(v,bound)(0).tolist()
            (p if index else p['attributes'])[k] = len(doc['accessors'])
            doc['accessors'].append(a)
    doc['buffers'] = [dict(byteLength=len(blob))]
    blob.extend(bytes(-len(blob)%4))
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    dest = ROOT/'vehicles'/name
    tmp = dest.with_suffix('.tmp')
    tmp.write_bytes(struct.pack('<4s4I',b'glTF',2,28+len(header)+len(blob),len(header),0x4e4f534a)
                    +header+struct.pack('<II',len(blob),0x004e4942)+blob)
    before,after = metrics(ROOT/'vehicles_opt'/name),metrics(tmp)
    assert after[4] <= 90.01 and after[5]==0 and np.isfinite(after).all()
    assert after[0]==sum(counts.values())
    print(name,counts,np.round(before,4),np.round(after,4),flush=True)
    tmp.replace(dest)
    Path(str(dest)+".authored.aether").unlink(missing_ok=True)


if __name__=='__main__':
    print('vehicles_opt baseline and rebuilt whole mesh: triangles, decimal MB, aspect p95, corner degrees p95/max, degenerates')
    for model in ('nova80','rav4_47','supra27','willys_mb'):
        rebuild(model+'_rt.glb')
