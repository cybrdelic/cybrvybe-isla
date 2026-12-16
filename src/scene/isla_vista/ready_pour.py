"""Wait for transient Studio reload headroom without holding the publication lock."""
from front_install import ROOT,stage,live,exclusive,install,read,manifest,digest
import ctypes as ct, time
def remaining():
    class Memory(ct.Structure):
        _fields_=[('size',ct.c_uint32),('load',ct.c_uint32)]+[(k,ct.c_ulonglong) for k in ('physical','available','total','commit','va','free','ext')]
    m=Memory();m.size=ct.sizeof(m)
    if not ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(m)):
        raise ct.WinError()
    return m.commit/(1024**3)
if __name__=='__main__':
    # Live reload constructs the replacement scene while the old scene
    # remains usable. Never spin up a second renderer to force a reload.
    start=time.monotonic()
    initial=digest(live/'block.gltf')
    target=digest(stage/'block.gltf')
    assert read(live,manifest)['scene']==initial
    assert not (stage/'.publishing').exists()
    previous=-1
    while remaining()<7.1:
        elapsed=int(time.monotonic()-start)
        if elapsed//60!=previous:
            previous=elapsed//60
            print(elapsed, 'seconds waiting for live reload headroom, available GiB',round(remaining(),2),flush=True)
        time.sleep(5)
    with exclusive(ROOT/'build-fast/publish-assets.lock'):
        if initial!=digest(live/'block.gltf') or target!=digest(stage/'block.gltf'):
            raise RuntimeError('The input or installed pack changed during the wait')
        install()
