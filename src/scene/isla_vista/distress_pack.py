"""Repack only revised primitives. Never write into a linked render snapshot."""
from front_install import ROOT,stage,live,lab,manifest,read,digest,exclusive
from ready_pour import remaining
from pavement_restore import swap
import copy,json,time,os,sys,shutil,hashlib
import numpy as np
work=lab/'distress'
def assemble():
    g=read(stage,'block.gltf');info=read(stage,'export.json');meta=read(stage,'finishes.json')
    source=read(work,'baseline.json')['scene']
    assert source==digest(stage/'block.gltf')==digest(live/'block.gltf')
    offset=g['buffers'][0]['byteLength']
    names={m['name']:i for i,m in enumerate(g['materials'])}
    with (work/'delta.bin').open('wb') as stream:
        def write(data):
            ix=data.ndim==1
            v=np.ascontiguousarray(data,'<u4' if ix else '<f4')
            assert len(v) and np.isfinite(v).all()
            vi=len(g['bufferViews'])
            g['bufferViews'].append(dict(buffer=0,byteOffset=offset+stream.tell(),byteLength=v.nbytes,target=34963 if ix else 34962))
            rec=dict(bufferView=vi,count=len(v),componentType=5125 if ix else 5126,type='SCALAR' if ix else 'VEC'+str(v.shape[1]))
            if not ix:rec.update(min=v.min(0).tolist(),max=v.max(0).tolist())
            v.tofile(stream)
            g['accessors'].append(rec)
            return len(g['accessors'])-1
        def mesh(i):return g['meshes'][g['nodes'][i]['mesh']]['primitives']
        changes=[]
        for file in sorted(work.glob('part_*.npz')):
            _,node,item=file.stem.split('_');i=int(node);j=int(item)
            data=np.load(file)
            p=mesh(i)[j];a=data['a'];f=data['f']
            assert len(f) and f.max()<len(a)
            attr=p['attributes']
            assert a.shape[1]==11 and np.isfinite(a).all()
            for k,buf in zip(('POSITION','NORMAL','TEXCOORD_0','COLOR_0'),np.split(a,[3,6,8],axis=1)):
                if k in attr:attr[k]=write(buf)
            p['indices']=write(f.ravel())
            changes.append([i,j,len(f)])
            # Keep the construction/material IDs so all old inspection
            # tools still find the same walk and gutter groups.
            if str(data['kind']):
                mat=g['materials'][p['material']]
                src=g['materials'][names[str(data['kind'])]]
                for key in ['normalTexture','pbrMetallicRoughness']:mat[key]=copy.deepcopy(src[key])
                meta[mat['name']]=copy.deepcopy(meta[src['name']])
        assert len(changes)==20,changes
        patch=copy.deepcopy(mesh(2979)[0]);patch['material']=names['Chip seal']
        patch['indices']=write(np.load(work/'weathered.npy').ravel())
        mesh(2979).append(patch)
        for j in range(4):
            f=np.load(work/f'index_442_{j}.npy')
            mesh(442)[j]['indices']=write(f.ravel())
        g['buffers'][0]['byteLength']=offset+stream.tell()
    size=g['buffers'][0]['byteLength']
    assert size-offset==(work/'delta.bin').stat().st_size>100000000
    assert all(v['byteOffset']+v['byteLength']<=size for v in g['bufferViews'])
    assert max(v['byteOffset']+v['byteLength'] for v in g['bufferViews'])==size
    info.update(bytes=size,triangles=sum(g['accessors'][p['indices']]['count']//3 for n in g['nodes'] for p in g['meshes'][n['mesh']]['primitives']),roughnessMaps=len(set(v['uri'] for v in meta.values())))
    print('pack',len(changes),info['bytes'],info['triangles'],flush=True)
    for k,obj in [('block.gltf',g),('export.json',info),('finishes.json',meta),('packet.json',dict(scene=source,offset=offset,changes=changes))]:
        (work/k).write_text(json.dumps(obj,separators=(',',':')))
def publish():
    ref=read(work,'packet.json')
    targets=(stage,live)
    size=read(work,'export.json')['bytes']
    assert size==ref['offset']+(work/'delta.bin').stat().st_size
    files=['finishes.json','export.json',manifest,'block.gltf']
    assert shutil.disk_usage(work).free>size*2+500*1024**2
    for d in targets:
        assert not (d/'.publishing').exists()
        assert digest(d/'block.gltf')==read(d,manifest)['scene']==ref['scene']
        assert not (d/'block.bin.pending').exists()
        assert (d/'block.bin').stat().st_size==ref['offset']
    # Separate files for future updates. A render study may still reference
    # either original by hardlink. Preserve both snapshots on replacement.
    checkpoint=work/'prior';checkpoint.mkdir(exist_ok=True)
    for d,label in zip(targets,['desktop','main']):
        save=checkpoint/label;save.mkdir(exist_ok=True)
        assert not (save/'block.bin').exists()
        for k in files:shutil.copyfile(d/k,save/k)
    pending=stage/'block.bin.pending'
    with pending.open('xb') as out:
        for k in [stage/'block.bin',work/'delta.bin']:
            with k.open('rb') as f:shutil.copyfileobj(f,out,8388608)
    assert pending.stat().st_size==size
    checksum=digest(pending)
    shutil.copyfile(pending,live/'block.bin.pending')
    assert digest(live/'block.bin.pending')==checksum
    for d in targets:
        assert digest(d/'block.gltf')==ref['scene']
    changed=[]
    try:
        for d in targets:(d/'.publishing').write_text('Del Playa repairs')
        for d,label in zip(targets,['desktop','main']):
            save=checkpoint/label
            os.replace(d/'block.bin',save/'block.bin')
            changed.append((d,save))
            os.replace(d/'block.bin.pending',d/'block.bin')
            record=read(d,manifest)
            record.update(scene=digest(work/'block.gltf'),binary=checksum,distress=ref['scene'])
            for k in ['finishes.json','export.json']:swap(d/k,(work/k).read_bytes())
            swap(d/manifest,json.dumps(record,indent=2).encode())
            swap(d/'block.gltf',(work/'block.gltf').read_bytes())
            assert digest(d/'block.gltf')==record['scene']
    except BaseException:
        for d,save in changed:
            os.replace(save/'block.bin',d/'block.bin')
            for k in files:swap(d/k,(save/k).read_bytes())
        raise
    finally:
        for d in targets:(d/'.publishing').unlink(missing_ok=True)
    print('Updated',record['scene'],flush=True)
if __name__=='__main__':
    if '--assembled' not in sys.argv:assemble()
    if '--publish' in sys.argv:
        while remaining()<7.3:time.sleep(4)
        with exclusive(ROOT/'build-fast/publish-assets.lock'):
            if all((p/'block.bin').stat().st_nlink==1 for p in (stage,live)):
                from pavement_restore import publish as append_verified
                shutil.copyfile(work/'packet.json',work/'response.json')
                append_verified(work,'delta.bin')
            else:publish()
