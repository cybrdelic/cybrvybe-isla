"""Recover the approved frontage response, retaining the district's road topography."""
from front_install import ROOT,stage,live,lab,read,manifest,digest,exclusive
from ready_pour import remaining
from district_wear import value
import numpy as np
import json,copy,time,os,sys,hashlib
work=lab/'road-restore'
prior=lab/'district/prior/main'
def extend(p,base):
    # Apply the lost contrast in metres. All draws sharing a position get
    # identical adjustments, including the split edges of seals and patches.
    x,y,z=p.T
    along=(x+.17665*z)/1.01549
    across=(z-.17665*x)/1.01549
    a=along+.34*value(x,z,2.2,800)
    b=across+.17*value(x,z,1.45,523)
    broad=value(a*.68,b,.91,801)
    roll=value(a*.51,b,.37,802)
    fines=value(x,z,.154,803)
    stone=value(x,z,.049,804)
    k=1+.133*broad+.125*roll+.135*fines+.095*stone
    return (base*k[:,None]).clip(.01,1).astype('<f4')
def build():
    work.mkdir(exist_ok=True)
    ref=read(stage,manifest)
    assert digest(stage/'block.gltf')==ref['scene']==read(lab/'district','new.json')['scene']
    assert ref['prefix']==digest(prior/'block.gltf')
    old=read(prior,'block.gltf')
    g=read(stage,'block.gltf')
    for k in ('accessors','bufferViews','images','textures'):
        assert g[k][:len(old[k])]==old[k]
    data=np.memmap(stage/'block.bin','u1','r')
    offset=g['buffers'][0]['byteLength']
    assert len(data)==offset
    def fetch(i):
        t=g['accessors'][i];v=g['bufferViews'][t['bufferView']]
        assert t['type']=='VEC3' and t['componentType']==5126
        return np.frombuffer(data,'<f4',t['count']*3,v['byteOffset']+t.get('byteOffset',0)).reshape(-1,3)
    meta=read(stage,'finishes.json')
    orig=read(prior,'finishes.json')
    index={m['name']:i for i,m in enumerate(g['materials'])}
    main='6570 asphalt';repair='6570 repair'
    pairs={main:main,repair:repair,'Chip seal':main,'Cold patch':repair,'Seal':main,'Court tar':main}
    for name,source in pairs.items():
        m=copy.deepcopy(old['materials'][index[source]])
        assert m['name']==source
        m['name']=name
        m['doubleSided']=g['materials'][index[name]].get('doubleSided',False)
        g['materials'][index[name]]=m
        meta[name]=orig[source]
    for stem in ('asphalt','repair'):
        for ext in ('color','normal','mr'):
            k=f'{stem}-{ext}.png'
            assert digest(lab/'asphalt'/k)==digest(stage/'maps'/k)==digest(live/'maps'/k)
    audit=[]
    with (work/'tones.bin').open('wb') as out:
        for mid,mesh in enumerate(g['meshes']):
            for pr in mesh['primitives']:
                name=g['materials'][pr['material']]['name']
                if name not in pairs:continue
                attr=pr['attributes']
                was=fetch(attr['COLOR_0'])
                if name in (main,repair):
                    src,=[q for q in old['meshes'][mid]['primitives'] if q['material']==pr['material']]
                    attr['COLOR_0']=src['attributes']['COLOR_0']
                    assert pr==src and g['materials'][pr['material']]==old['materials'][pr['material']]
                    now=fetch(attr['COLOR_0'])
                else:
                    pos=fetch(attr['POSITION'])
                    now=np.empty_like(was)
                    for j in range(0,len(was),120000):
                        sl=slice(j,j+120000)
                        now[sl]=extend(pos[sl].astype(float),was[sl])
                    assert np.isfinite(now).all()
                    vi=len(g['bufferViews'])
                    g['bufferViews'].append(dict(buffer=0,byteOffset=offset+out.tell(),byteLength=now.nbytes,target=34962))
                    attr['COLOR_0']=len(g['accessors'])
                    g['accessors'].append(dict(bufferView=vi,componentType=5126,type='VEC3',count=len(now),min=now.min(0).tolist(),max=now.max(0).tolist()))
                    now.tofile(out)
                audit.append([name,len(was),float(was[:,0].std()),float(now[:,0].std())])
        g['buffers'][0]['byteLength']=offset+out.tell()
    assert len(audit)==8
    info=read(stage,'export.json')
    info.update(bytes=g['buffers'][0]['byteLength'],roughnessMaps=len(set(v['uri'] for v in meta.values())))
    for k,obj in [('block.gltf',g),('finishes.json',meta),('export.json',info),('response.json',dict(scene=ref['scene'],offset=offset,draws=audit))]:
        (work/k).write_text(json.dumps(obj,separators=(',',':') if k=='block.gltf' else None))
    print(audit,flush=True)
def swap(path,data):
    t=path.with_name(path.name+'.pavement')
    t.write_bytes(data)
    os.replace(t,path)
def publish(work=work,payload='tones.bin'):
    details=read(work,'response.json')
    paths=(stage,live)
    # The Studio copy can be shared by independent, frozen render studies.
    # Leave their inode intact. Only append once to the unshared main pack
    # and rebind the shortcut to the identical, updated file atomically.
    shared=(stage/'block.bin').samefile(live/'block.bin')
    linked=not shared and (stage/'block.bin').stat().st_nlink>1
    writers=(live,) if (linked or shared) else paths
    prior=work/'desktop'/'prior.bin'
    pending=stage/'block.bin.pavement'
    old={}
    for d in paths:
        assert not (d/'.publishing').exists()
        assert digest(d/'block.gltf')==details['scene']==read(d,manifest)['scene']
        assert (d/'block.bin').stat().st_size==details['offset']
        if d in writers:assert (d/'block.bin').stat().st_nlink==(2 if shared else 1)
        for k in ('finishes.json','export.json',manifest,'block.gltf'):
            old[d/k]=(d/k).read_bytes()
    for dest,prev in old.items():
        folder=work/('desktop' if dest.parent==stage else 'main')
        folder.mkdir(exist_ok=True)
        (folder/dest.name).write_bytes(prev)
    tail=(work/payload).read_bytes()
    assert len(tail)>0
    assert all(view['byteOffset']+view['byteLength']<=details['offset']+len(tail) for view in read(work,'block.gltf')['bufferViews'])
    assert details['offset']+len(tail)==read(work,'export.json')['bytes']
    if linked:
        assert digest(stage/'block.bin')==digest(live/'block.bin')==read(stage,manifest)['binary']
        assert not pending.exists() and not prior.exists()
        os.link(stage/'block.bin',prior)
    try:
        for d in paths:(d/'.publishing').write_text('Restoring asphalt')
        for d in writers:
            with (d/'block.bin').open('ab') as f:f.write(tail)
        if linked:
            os.link(live/'block.bin',pending)
            os.replace(pending,stage/'block.bin')
        binary=digest(stage/'block.bin')
        assert binary==digest(live/'block.bin')
        for d in paths:
            ref=read(d,manifest)
            ref.update(scene=digest(work/'block.gltf'),binary=binary)
            if work.name=='distress':ref['distress']=details['scene']
            for k in ['finishes.json','export.json']:swap(d/k,(work/k).read_bytes())
            swap(d/manifest,json.dumps(ref,indent=2).encode())
            swap(d/'block.gltf',(work/'block.gltf').read_bytes())
            assert digest(d/'block.gltf')==ref['scene']
    except BaseException:
        if linked:
            pending.unlink(missing_ok=True)
            if not prior.samefile(stage/'block.bin'):os.replace(prior,stage/'block.bin')
            else:prior.unlink()
        for d in writers:
            with (d/'block.bin').open('r+b') as f:f.truncate(details['offset'])
        for path,prev in old.items():swap(path,prev)
        raise
    finally:
        for d in paths:(d/'.publishing').unlink(missing_ok=True)
    print('Updated',ref['scene'],len(tail))
if __name__=='__main__':
    if '--publish' in sys.argv:
        while remaining()<7.3:time.sleep(3)
        with exclusive(ROOT/'build-fast/publish-assets.lock'):publish()
    else:build()
