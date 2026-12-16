from fines import folder,src,target
import numpy as np,json
from pathlib import Path
from avenue_relief import run as render
def audit():
    model=json.loads((target/'block.gltf').read_text())
    buf=np.memmap(target/'block.bin',mode='r',dtype='u1')
    base=src/'district/assets/isla_vista'
    previous=json.loads((base/'block.gltf').read_text())
    old=np.memmap(base/'block.bin',mode='r',dtype='u1')
    parts=model['meshes'][model['nodes'][2973]['mesh']]['primitives']
    assert len(parts)==5
    assert len(buf)==model['buffers'][0]['byteLength']
    for j,pr in enumerate(parts):
        for ix in [*pr['attributes'].values(),pr['indices']]:
            acc=model['accessors'][ix];v=model['bufferViews'][acc['bufferView']]
            off=v['byteOffset'];end=off+v['byteLength']
            assert end<=len(buf)
            if j<3:
                assert v==previous['bufferViews'][acc['bufferView']]
                assert np.array_equal(buf[off:end],old[off:end])
            elif acc['type']=='SCALAR':
                assert np.frombuffer(buf[off:end],np.uint32).max()<model['accessors'][pr['attributes']['POSITION']]['count']
            else:assert np.isfinite(np.frombuffer(buf[off:end],np.float32)).all()
    print('verified exact underlying asphalt, rock attributes and indices')
    render(source=target,output=folder/'Relief.jpg',custom_cams=[(-44,6.45,3.1,.08),(-32,.62,.84,.12),(16,3.7,4.2,.21),(16,3.7,4.2,3.35),(42,.68,.86,.17),(175,6.11,.67,3.32)])
if __name__=='__main__':audit()
