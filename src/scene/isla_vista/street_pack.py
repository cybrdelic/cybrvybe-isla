"""Produce a detached geometry chunk. Publish only once complete, with the previous version preserved."""
from front_install import *
from frontage import publish
import numpy as np,sys
from ready_pour import remaining
from joint_alignment import scan
data=lab/'street-detail'
previous=data/('rebuilt' if '--second' in sys.argv else 'original')
next_version=data/('final' if '--second' in sys.argv else 'rebuilt')
before=data/'original'
offset=read(lab/'frontage/first','cut.json')['offset']
cut=read(lab/'frontage/first','cut.json')['cut']
names=read(live,manifest)['maps']
def backup_existing():
    if (before/'complete').exists():return
    before.mkdir(exist_ok=True)
    (before/'maps').mkdir(exist_ok=True)
    assert not (stage/'.publishing').exists()
    assert read(lab/'street-set','cameras.json')['scene']==digest(stage/'block.gltf')==digest(live/'block.gltf')
    for k in [*names,'block.gltf']:shutil.copyfile(stage/k,before/k)
    with (stage/'block.bin').open('rb') as f,(before/'tail.bin').open('wb') as t:
        f.seek(offset)
        shutil.copyfileobj(f,t)
    (before/'complete').write_text('ready')
def build():
    (next_version/'maps').mkdir(exist_ok=True,parents=True)
    g=read(before,'block.gltf')
    raw=read(backup,'block.gltf')
    for key in ('accessors','bufferViews'):g[key]=g[key][:cut]
    for key in ('materials','textures','images'):g[key]=raw[key]
    for i,m in enumerate(g['meshes']):
        if any(max(p['indices'],*p['attributes'].values())>=cut for p in m['primitives']):
            g['meshes'][i]=raw['meshes'][i]
    with (next_version/'tail.bin').open('wb') as f:
        def write(value):
            ix=value.ndim==1
            v=np.ascontiguousarray(value,'<u4' if ix else '<f4')
            assert np.isfinite(v).all() and len(v)
            k=len(g['bufferViews'])
            g['bufferViews'].append(dict(buffer=0,byteOffset=offset+f.tell(),byteLength=v.nbytes,target=34963 if ix else 34962))
            rec=dict(bufferView=k,count=len(v),componentType=5125 if ix else 5126,type='SCALAR' if ix else 'VEC'+str(v.shape[1]))
            if not ix:rec.update(min=v.min(0).tolist(),max=v.max(0).tolist())
            g['accessors'].append(rec);f.write(v.tobytes())
            return len(g['accessors'])-1
        publish(g,write,next_version)
        g['buffers'][0]['byteLength']=offset+f.tell()
    (next_version/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
    print('Ready',g['buffers'][0]['byteLength'],flush=True)
def apply(folder):
    marker=stage/'.publishing'
    marker.write_text('Updating concrete and plaster')
    with (stage/'block.bin').open('r+b') as f,(folder/'tail.bin').open('rb') as t:
        f.seek(offset)
        shutil.copyfileobj(t,f);f.truncate()
    for file in [*names,'block.gltf']:shutil.copyfile(folder/file,stage/file)
    assert (stage/'block.bin').stat().st_size==read(stage,'block.gltf')['buffers'][0]['byteLength']
    if folder==next_version:scan(stage,'new')
    marker.unlink()
if __name__=='__main__':
    with exclusive(ROOT/'build-fast/publish-assets.lock'):backup_existing()
    if '--publish' not in sys.argv:build()
    else:
        while remaining()<7.3:time.sleep(5)
        with exclusive(ROOT/'build-fast/publish-assets.lock'):
            assert digest(stage/'block.gltf')==digest(live/'block.gltf')==digest(previous/'block.gltf')
            assert digest(live/'block.bin')==read(live,manifest)['binary']
            try:apply(next_version)
            except Exception:
                apply(previous)
                raise
            install()
