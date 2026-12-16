"""Verify geometry, load via the CPU scene compiler, then swap both scene roots."""
from pathlib import Path
import os,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
# Never import district_scan during the swap. It holds the desktop
# binary memory-mapped, preventing a rename on Windows.
from front_install import stage,live,manifest,lab,digest
if 'publish' not in sys.argv:
    from network_wear import *
else:
    out=lab/'avenue/network'
    dest=out/'district/assets/isla_vista'
    previous='6c2fa74aa82cf8370ebcbaf28578eb1fd03e108a5b38fa49d7edea874f72843a'
    detail='14e2d6ea69dca4bf93ef2734ee0c6a09d94ab9071fd133560bac68a730a42929'

from studio_queue import PUBLISH,GPU,reserve,exclusive
from publish_studio import CLI,BUILD,STUDIO
from render_priority import studios
import shutil,subprocess
cache='block.gltf.authored.aether'
def verify():
    a,ra=get(stage);b,rb=get(dest)
    assert digest(stage/'block.gltf')==previous
    for k in a:
        if k not in ('buffers','bufferViews','meshes','accessors'):assert a[k]==b[k],k
    assert (dest/'block.bin').stat().st_size==b['buffers'][0]['byteLength']
    keys={(b['nodes'][i]['mesh'],j) for i,j in roads}
    matched=0
    for i,(m,n) in enumerate(zip(a['meshes'],b['meshes'],strict=True)):
        if i!=b['nodes'][2973]['mesh']:assert len(m['primitives'])==len(n['primitives'])
        for j,(p,q) in enumerate(zip(m['primitives'],n['primitives'])):
            assert p['material']==q['material']
            if (i,j) in keys:continue
            for left,right in [(p['indices'],q['indices'])]+[(k,q['attributes'][name]) for name,k in p['attributes'].items()]:
                assert np.array_equal(ra(left),rb(right)),(i,j)
            matched+=1
    print('Unchanged primitives',matched,flush=True)
    def footprint(model,read,i,j):
        pr=parts(model,i)[j]
        p=read(pr['attributes']['POSITION']).reshape(-1,3)
        f=read(pr['indices']).reshape(-1,3)
        size=0.;bad=0
        for ff in np.array_split(f,1+len(f)//130000):
            t=p[ff,::2].astype('d')
            d=t[:,1:]-t[:,:1]
            area=d[:,0,1]*d[:,1,0]-d[:,0,0]*d[:,1,1]
            size+=area.sum()*.5;bad+=int((area<=0).sum())
        return size,bad
    data={}
    for i,j in roads:
        before,neg0=footprint(a,ra,i,j)
        after,neg=footprint(b,rb,i,j)
        print(i,j,round(after-before,7),neg0,neg,flush=True)
        assert neg<=neg0 and abs(after-before)<.002
        data[f'{i}-{j}']=[before,after,neg0,neg]
    def tally(meshes):
        return sum(b['accessors'][p['indices']]['count']//3 for mesh in meshes for p in mesh['primitives'])
    metrics=dict(scene=digest(dest/'block.gltf'),binary=digest(dest/'block.bin'),unchanged=matched,
        area=data,unique=tally(b['meshes']),triangles=tally([b['meshes'][n['mesh']] for n in b['nodes']]))
    (out/'validation.json').write_text(json.dumps(metrics,indent=2))
    print('Triangles',metrics['unique'],metrics['triangles'],flush=True)
def cook():
    info=json.loads((out/'validation.json').read_text())
    assert digest(dest/'block.gltf')==info['scene']
    with reserve(BUILD,[GPU,PUBLISH],label='Network pavement CPU compile',cpu_only=True):
        assert not studios()
        with (out/'compile.log').open('w') as log:
            subprocess.run([CLI,'--isla-cook'],cwd=dest.parents[1],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1100)
        text=(out/'compile.log').read_text()
        assert str(dest) in text and 'Loaded showcase' in text and 'Saved cooked' in text
        info['cacheBytes']=(dest/cache).stat().st_size
        info['compiler']=digest(CLI)
        (out/'ready.json').write_text(json.dumps(info,indent=2))
        print('Scene compiler passed',info['cacheBytes'],flush=True)
if __name__=='__main__':
    if 'check' in sys.argv:verify()
    if 'cook' in sys.argv:cook()
def publish():
    ready=json.loads((out/'ready.json').read_text())
    with reserve(BUILD,[GPU,PUBLISH],label='Install verified street files',cpu_only=True),exclusive(BUILD/'publish-assets.lock'):
        assert not studios(), 'Defer the swap while the player is using Studio'
        assert digest(CLI)==ready['compiler'] and (dest/cache).stat().st_size==ready['cacheBytes']
        assert digest(dest/'block.gltf')==ready['scene'] and digest(dest/'block.bin')==ready['binary']
        todo=[];done=[];markers=[]
        for name,folder in [('desktop',stage),('main',live)]:
            backup=out/'prior'/name
            backup.mkdir(exist_ok=True,parents=True)
            assert not (folder/'.publishing').exists()
            ref=json.loads((folder/manifest).read_text())
            assert digest(folder/'block.gltf')==ref['scene']==previous
            assert digest(folder/'block.bin')==ref['binary']
            assert digest(folder/'cameras.txt')==digest(dest/'cameras.txt')
            for image in json.loads((dest/'block.gltf').read_text())['images']:
                assert digest(folder/image['uri'])==digest(dest/image['uri'])
            info=json.loads((folder/'export.json').read_text())
            info.update(triangles=ready['triangles'],bytes=(dest/'block.bin').stat().st_size)
            ref.update(scene=ready['scene'],binary=ready['binary'],networkParent=previous,networkStudy=detail)
            for file in ['block.bin','export.json',manifest,'block.gltf']+([cache] if folder==stage else []):
                old=backup/file
                assert not old.exists()
                if file==cache or (file=='block.bin' and folder==live):
                    new=dest/file
                else:
                    new=backup/(file+'.install')
                    if file=='block.bin' and new.exists() and digest(new)==ready['binary']:pass
                    elif file in ['block.bin','block.gltf']:shutil.copy2(dest/file,new)
                    else:new.write_text(json.dumps(ref if file==manifest else info,indent=2))
                todo.append((folder/file,old,new))
        try:
            for folder in (stage,live):
                marker=folder/'.publishing'
                with marker.open('x') as fp:fp.write('Installing network wear')
                markers.append(marker)
            assert not studios()
            for target,old,new in todo:
                if target.exists():os.replace(target,old)
                done.append((target,old,new))
                os.replace(new,target)
            for folder in (stage,live):
                assert digest(folder/'block.gltf')==ready['scene'] and digest(folder/'block.bin')==ready['binary']
            assert (stage/cache).stat().st_mtime_ns>max((stage/v).stat().st_mtime_ns for v in ['block.bin','block.gltf'])
        except BaseException:
            for target,old,new in reversed(done):
                if target.exists():os.replace(target,new)
                if old.exists():os.replace(old,target)
            raise
        finally:
            for path in markers:path.unlink()
        print('Installed',ready['scene'],flush=True)
        (out/'installed.json').write_text(json.dumps(ready,indent=2))
if __name__=='__main__' and 'publish' in sys.argv:publish()
