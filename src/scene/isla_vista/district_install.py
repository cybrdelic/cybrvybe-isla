"""Verify the complete block offline, then publish a reversible append to each pack."""
from front_install import *
import numpy as np,hashlib
from PIL import Image
from ready_pour import remaining
work=lab/'district'
def check():
    ref=read(work,'district.json')
    src=read(stage,'block.gltf')
    g=read(work,'block.gltf')
    assert digest(stage/'block.gltf')==digest(live/'block.gltf')==ref['source']
    assert src['nodes']==g['nodes'] and len(src['materials'])==len(g['materials'])
    assert g['accessors'][:len(src['accessors'])]==src['accessors']
    assert g['buffers'][0]['byteLength']==ref['offset']+(work/'extension.bin').stat().st_size
    maps=[im['uri'] for im in g['images'][len(src['images']):]]
    assert len(maps)==9
    for m,a in zip(g['materials'],src['materials']):
        assert m['name']==a['name']
        if m!=a:assert m['name'] in ref['materials']
    for file in maps:
        with Image.open(work/file) as im:
            assert im.size==(2048,2048);im.verify()
    binary=np.memmap(work/'extension.bin','u1','r')
    prefix=np.memmap(stage/'block.bin','u1','r')
    def get(k):
        u=g['accessors'][k];v=g['bufferViews'][u['bufferView']]
        width={'SCALAR':1,'VEC2':2,'VEC3':3}[u['type']]
        if k<len(src['accessors']):
            return np.frombuffer(prefix,'I' if width==1 else 'f',u['count']*width,v['byteOffset']+u.get('byteOffset',0)).reshape(-1,width)
        assert v['byteOffset']>=ref['offset']
        return np.frombuffer(binary,'I' if width==1 else 'f',u['count']*width,v['byteOffset']-ref['offset']).reshape(-1,width)
    triangles=0
    for ix,mesh in enumerate(g['meshes']):
        if mesh==src['meshes'][ix]:continue
        for pr in mesh['primitives']:
            a=pr['attributes'];k=a['POSITION']
            if k<len(src['accessors']):continue
            pts=get(k);faces=get(pr['indices']).reshape(-1,3)
            assert faces.max()<len(pts) and len(get(a['COLOR_0']))==len(pts)==len(get(a['NORMAL']))==len(get(a['TEXCOORD_0']))
            assert np.isfinite(pts).all() and np.all(np.ptp(get(a['TEXCOORD_0']),axis=0)>.000001)
            triangles+=len(faces)
    print('Validated',triangles,'refitted triangles,',len(ref['materials']),'materials',flush=True)
    return g,ref,maps
def commit():
    g,ref,maps=check()
    needed=2*(work/'extension.bin').stat().st_size+2*sum((work/f).stat().st_size for f in maps)
    assert shutil.disk_usage(work).free>needed+(850<<20),'Reduce district mesh size for available memory'
    for d in [stage,live]:
        assert not (d/'.publishing').exists()
        assert (d/'block.bin').stat().st_size==ref['offset']
        assert digest(d/'block.bin')==read(live,manifest)['binary']
    old=read(live,manifest)
    save=work/'prior';save.mkdir(exist_ok=True)
    for d,sub in [(live,'main'),(stage,'desktop')]:
        dst=save/sub;dst.mkdir(exist_ok=True)
        for k in ['block.gltf','finishes.json','export.json',manifest]:
            if (d/k).is_file():shutil.copyfile(d/k,dst/k)
    info=read(live,'export.json');meta=read(live,'finishes.json')
    for m in g['materials']:
        key=m['name']
        if key in ref['materials']:
            t=m['pbrMetallicRoughness']['metallicRoughnessTexture']['index']
            uri=g['images'][g['textures'][t]['source']]['uri']
            family={'road':'asphalt','pave':'repair'}.get(ref['materials'][key],ref['materials'][key])
            meta[key]=dict(uri=uri,family=family,origin='toolpath',scale=1,factor=1)
    info.update(maps=len(g['images']),bytes=g['buffers'][0]['byteLength'],triangles=sum(g['accessors'][p['indices']]['count']//3 for n in g['nodes'] for p in g['meshes'][n['mesh']]['primitives']),roughnessMaps=len(set(v['uri'] for v in meta.values())))
    paths=[(live,'main'),(stage,'desktop')]
    for d,sub in paths:(d/'.publishing').write_text('District finishes')
    try:
        for d,sub in paths:
            for k in maps:shutil.copyfile(work/k,d/k)
            with (d/'block.bin').open('ab') as out,(work/'extension.bin').open('rb') as tail:shutil.copyfileobj(tail,out,length=4194304)
            assert (d/'block.bin').stat().st_size==info['bytes']
        checksum=digest(stage/'block.bin');assert checksum==digest(live/'block.bin')
        record=dict(original=old['original'],scene=digest(work/'block.gltf'),binary=checksum,maps=old['maps']+maps,district=ref['materials'],prefix=old['scene'])
        for d,sub in paths:
            for name,obj in [('finishes.json',meta),('export.json',info),(manifest,record)]:
                (d/name).write_text(json.dumps(obj,indent=2))
            temp=d/'block.gltf.district'
            shutil.copyfile(work/'block.gltf',temp)
            os.replace(temp,d/'block.gltf')
    except Exception:
        for d,sub in paths:
            with (d/'block.bin').open('r+b') as f:f.truncate(ref['offset'])
            for k in (save/sub).iterdir():shutil.copyfile(k,d/k.name)
        raise
    finally:
        for d,sub in paths:(d/'.publishing').unlink()
    print('Updated',record['scene'][:16],info['bytes'],'bytes')
if __name__=='__main__':
    import sys
    if '--publish' in sys.argv:
        while remaining()<7.3:time.sleep(5)
        with exclusive(ROOT/'build-fast/publish-assets.lock'):commit()
    else:check()
