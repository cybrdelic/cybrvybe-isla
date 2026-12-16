"""Install the checked composite road into the ThreeRT shortcut's live scene."""
from course_scene import base, stage, out, asset, growth, digest, studios, reserve, BUILD, CLI, GPU, PUBLISH
from studio_queue import exclusive
import hashlib, json, os, shutil, subprocess, sys

live=base/'assets/isla_vista'
target=out/'desktop'
save=target/'original'
scratch=target/'work'
cache='block.gltf.authored.aether'
meta='frontage-build.json'
old='d38554f374ef6376f493f9e9bf176109ea477272d9417cc1e0f6cb5d936c09a4'
binary='ee71cb896d131df924cde9f346a40cdcdce3d326028196d8ed7add98dbf05ebf'
source='d1f24d122cc34358559a842cae81e01e3f8fbcb22bdd9f60e1dc041d5dd84a23'
road='ea80a9306680a31431dae2da9adff3fd12c04077fe93332567adfff8bccb89db'
files=['block.bin','export.json',meta,'block.gltf']

def read(p):return json.loads(p.read_text())
def write(p,m):p.write_text(json.dumps(m,separators=(',',':')))
def check_publication():
    # The live watcher holds its current scene until the marker clears.
    if (stage/'.publishing').exists() or (live/'.publishing').exists():
        raise RuntimeError('Scene busy')

def pack(model):
    # Strip only unreachable geometry. Keep every referenced byte, in original
    # order, with a single aligned buffer as required by the live scene watcher.
    assert not any(k in model for k in ('skins','animations'))
    primitives=[p for m in model['meshes'] for p in m['primitives']]
    assert all(set(p)<=set(('attributes','indices','extras','material')) for p in primitives)
    used=sorted({a for p in primitives for a in [p['indices'],*p['attributes'].values()]})
    remap={a:i for i,a in enumerate(used)}
    model['accessors']=[model['accessors'][a] for a in used]
    for p in primitives:
        p['indices']=remap[p['indices']]
        p['attributes']={k:remap[v] for k,v in p['attributes'].items()}
    views=model['bufferViews']
    ids=sorted({a['bufferView'] for a in model['accessors']})
    vmap={k:i for i,k in enumerate(ids)}
    for a in model['accessors']:a['bufferView']=vmap[a['bufferView']]
    model['bufferViews']=[views[k] for k in ids]
    length=sum(v['byteLength'] for v in model['bufferViews'])
    assert shutil.disk_usage(stage).free>length+400_000_000
    sha=hashlib.sha256()
    with (stage/'block.bin').open('rb') as f0,(out/'course.bin').open('rb') as f1,(scratch/'block.bin').open('wb') as dst:
        for v in model['bufferViews']:
            src=(f0,f1)[v['buffer']]
            src.seek(v['byteOffset'])
            v.update(buffer=0,byteOffset=dst.tell())
            assert dst.tell()%4==0
            left=v['byteLength']
            while left:
                b=src.read(min(8<<20,left))
                assert b
                sha.update(b);dst.write(b);left-=len(b)
        assert dst.tell()==length
    model['buffers']=[dict(uri='block.bin',byteLength=length)]
    assert digest(scratch/'block.bin')==sha.hexdigest()
    return sha.hexdigest(),length

def install():
    check_publication()
    assert digest(stage/'block.gltf')==digest(live/'block.gltf')==old
    assert digest(asset/'block.gltf')==source and digest(out/'course.bin')==road
    prior=read(stage/'block.gltf')
    model=read(asset/'block.gltf')
    assert prior['nodes']==model['nodes']
    assert {i for i,m in enumerate(model['meshes']) if m!=prior['meshes'][i]}=={prior['nodes'][i]['mesh'] for i in (2973,2976,2979)}
    assert digest(live/'block.bin')==digest(stage/'block.bin')==binary
    assert not (target/'installed.json').exists()
    save.mkdir(parents=True,exist_ok=True)
    scratch.mkdir(exist_ok=True)
    (scratch/'maps').mkdir(exist_ok=True)
    for name in files[1:]+['cameras.txt','interior.txt','finishes.json']:
        shutil.copy2(stage/name,save/name)
    assert not (save/'block.bin').exists()
    # Keep private comparisons pointing at the original geometry after the swap.
    orig=save/'study-original.gltf'
    if not orig.exists():shutil.copy2(asset/'block.gltf',orig)
    newmaps=[]
    for i,im in enumerate(model['images']):
        path=(asset/im['uri']).resolve()
        uri='maps/'+path.name
        if i<len(prior['images']):
            assert path==stage/uri and prior['images'][i]['uri']==uri
        else:
            assert path.parent==out and not (stage/uri).exists()
            shutil.copy2(path,scratch/uri)
            assert digest(scratch/uri)==digest(path)
            newmaps.append(uri)
        im['uri']=uri
    assert len(newmaps)==9
    check_publication()
    print('Packing alongside the unchanged original',flush=True)
    h,length=pack(model)
    write(scratch/'block.gltf',model)
    scene=digest(scratch/'block.gltf')
    manifest=read(save/meta)
    manifest.update(scene=scene,binary=h,courseParent=old,courseBinary=road)
    manifest['maps'].extend(newmaps)
    write(scratch/meta,manifest)
    info=read(save/'export.json')
    tris=sum(model['accessors'][p['indices']]['count']//3 for n in model['nodes'] for p in model['meshes'][n['mesh']]['primitives'])
    assert tris==87648922
    info.update(triangles=tris,bytes=length,materials=len(model['materials']),maps=len(model['images']))
    for k in ('roughnessMaterials','fullPBR'):info[k]+=3
    info['roughnessMaps']+=3
    write(scratch/'export.json',info)
    private=read(orig)
    private['buffers'][0]['uri']=os.path.relpath(save/'block.bin',asset).replace(os.sep,'/')
    write(scratch/'study.gltf',private)
    check_publication()
    assert digest(stage/'block.gltf')==old
    print('Prepared',scene,h,length,flush=True)
    marker=stage/'.publishing'
    done=[]
    with marker.open('x') as m:m.write('Installing verified pavement')
    try:
        # Only the CPU loader replaces the old cache, atomically, if space permits.
        os.replace(stage/'block.bin',save/'block.bin')
        os.replace(scratch/'study.gltf',asset/'block.gltf')
        for name in newmaps+files:
            os.replace(scratch/name,stage/name)
            done.append(name)
        assert digest(stage/'block.gltf')==scene and digest(stage/'block.bin')==h
        assert all((stage/i['uri']).stat().st_size>0 for i in model['images'])
        assert (stage/'maps/coastal.hdr').is_file()
        print('Checking desktop import',flush=True)
        with (target/'engine.log').open('w') as log:
            subprocess.run([CLI,'--isla-cook'],cwd=growth,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
        log=(target/'engine.log').read_text()
        assert str(stage) in log and 'Loaded showcase 38' in log and str(tris)+' tris' in log and '[ERROR' not in log
        assert digest(live/'block.gltf')==old
        write(target/'installed.json',dict(scene=scene,binary=h,bytes=length,triangles=tris,added=newmaps,base=old))
        print(log[-560:])
    except BaseException:
        for name in reversed(done):
            if name in newmaps or name=='block.bin':os.replace(stage/name,scratch/name)
            else:shutil.copy2(save/name,stage/name)
        if (save/'block.bin').exists():os.replace(save/'block.bin',stage/'block.bin')
        shutil.copy2(orig,asset/'block.gltf')
        raise
    finally:marker.unlink()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks required')
    with reserve(BUILD,[PUBLISH,GPU],label='Shortcut pavement CPU install',cpu_only=True),exclusive(BUILD/'publish-assets.lock'):
        install()
