"""Publish just the mineral band pass after the district mesh build."""
from front_install import ROOT,stage,live,manifest,read,lab,digest,exclusive
import json,os,hashlib,shutil
from PIL import Image
work=lab/'district'
def replace(target,data):
    tmp=target.with_suffix(target.suffix+'.tone')
    tmp.write_bytes(data)
    os.replace(tmp,target)
def publish():
    scene=read(work,'block.gltf')
    paths=[stage,live]
    prev=digest(work/'block.gltf')
    maps=[work/'maps'/f'iv-{group}-color.png' for group in ('plaster','walk','edge')]
    for m in maps:
        with Image.open(m) as img:
            assert img.size==(2048,2048)
            img.verify()
    for d in paths:
        assert digest(d/'block.gltf')==prev==read(d,manifest)['scene']
        assert not (d/'.publishing').exists()
    data={m.relative_to(work):m.read_bytes() for m in maps}
    scene['asset'].setdefault('extras',{})['districtTone']=hashlib.sha256(b''.join(data.values())).hexdigest()
    scene_bytes=json.dumps(scene,separators=(',',':')).encode()
    new=hashlib.sha256(scene_bytes).hexdigest()
    restore={}
    try:
        for d in paths:(d/'.publishing').write_text('Updating mineral response')
        for d in paths:
            record=read(d,manifest)
            record['scene']=new
            for k,v in [*data.items(),(manifest,json.dumps(record,indent=2).encode()),('block.gltf',scene_bytes)]:
                restore[d/k]=(d/k).read_bytes()
                replace(d/k,v)
        for d in paths:
            assert digest(d/'block.gltf')==new==read(d,manifest)['scene']
            assert all(digest(d/k)==digest(work/k) for k in data)
        replace(work/'block.gltf',scene_bytes)
    except Exception:
        for dest,prior in restore.items():replace(dest,prior)
        raise
    finally:
        for d in paths:(d/'.publishing').unlink(missing_ok=True)
    print('Updated both packs',new)
if __name__=='__main__':
    with exclusive(ROOT/'build-fast/publish-assets.lock'):publish()
