"""Record the pre-refit hash on both verified manifests."""
from distress_pack import *
with exclusive(ROOT/'build-fast/publish-assets.lock'):
    for d in (stage,live):
        record=read(d,manifest)
        assert record['scene']==digest(work/'block.gltf')==digest(d/'block.gltf')
        record['distress']=read(work,'packet.json')['scene']
        assert record['distress']==digest(work/'desktop'/'block.gltf')
        swap(d/manifest,json.dumps(record,indent=2).encode())
