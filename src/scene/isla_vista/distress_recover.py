from front_install import *
from pavement_restore import swap
work=lab/'distress'
with exclusive(ROOT/'build-fast/publish-assets.lock'):
    assert (work/'delta.bin').stat().st_size==0
    for d,label in [(stage,'desktop'),(live,'main')]:
        save=work/'original'/label
        assert read(d,manifest)['scene']==digest(work/'block.gltf')==digest(d/'block.gltf')
        assert read(d,manifest)['binary']==read(save,manifest)['binary']
        for k in ['finishes.json','export.json',manifest,'block.gltf']:
            swap(d/k,(save/k).read_bytes())
        print('Recovered',d,flush=True)
