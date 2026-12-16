"""Publish the 6570 reconstruction into the actual desktop pack, under the Studio lock."""
import json, os, shutil, time
from pathlib import Path
from publish_studio import ROOT, exclusive, digest

live=ROOT/'assets/isla_vista'
lab=ROOT/'renders/6570/growth'
stage=lab/'assets/isla_vista'
backup=lab/'before-frontage/assets/isla_vista'
manifest='frontage-build.json'
def read(folder,name):
    return json.loads((folder/name).read_text())

def base():
    if (live/'.publishing').exists():
        raise RuntimeError('An asset publication has not completed')
    if (live/manifest).exists() and read(live,manifest)['scene']==digest(live/'block.gltf'):
        if digest(backup/'block.gltf')!=read(live,manifest)['original']:
            raise RuntimeError('Missing original base')
        return backup
    return live

def install():
    from PIL import Image
    marker=live/'.publishing'
    resuming=marker.is_file() and marker.read_text()=='Publishing the 6570 palms and frontage'
    src=backup if resuming else base()
    assert not (stage/'.publishing').exists()
    g=read(stage,'block.gltf')
    old=read(src,'block.gltf')
    added=g['materials'][len(old['materials']):]
    names=[m['name'] for m in added]
    concrete=['6570 ochre','6570 broom','6570 rolled']
    assert names in [concrete,concrete+['6570 asphalt'],concrete+['6570 asphalt','6570 repair']]
    assert g['nodes']==old['nodes'] and g['materials'][:-len(added)]==old['materials']
    assert (stage/'block.bin').stat().st_size==g['buffers'][0]['byteLength']
    assert digest(stage/'cameras.txt')==digest(live/'cameras.txt')
    # Confirm that the entire staged binary starts with the exact input pack.
    with (src/'block.bin').open('rb') as a,(stage/'block.bin').open('rb') as b:
        while chunk:=a.read(4<<20):
            assert b.read(len(chunk))==chunk
    if src==live:
        if not backup.exists():
            temp=backup.with_name('saving-'+str(time.time_ns()))
            shutil.copytree(live,temp,ignore=shutil.ignore_patterns('*.aether','*.lock'))
            temp.rename(backup)
        assert digest(backup/'block.gltf')==digest(live/'block.gltf')
        assert digest(backup/'block.bin')==digest(live/'block.bin')
    meta=read(backup,'finishes.json')
    new=[]
    for m in added:
        p=m['pbrMetallicRoughness']
        for t in (m['normalTexture'],p['baseColorTexture'],p['metallicRoughnessTexture']):
            uri=g['images'][g['textures'][t['index']]['source']]['uri']
            assert Path(uri).parent==Path('maps')
            with Image.open(stage/uri) as im:
                assert im.size==(2048,2048)
                im.verify()
            new.append(uri)
        meta[m['name']]=dict(uri=uri,family=m['name'].split()[-1],origin='toolpath',scale=1,factor=p['roughnessFactor'])
    assert all(i['uri'] in new or (live/i['uri']).is_file() for i in g['images'])
    info=read(backup,'export.json')
    info.update(materials=len(meta),maps=len(g['images']),bytes=(stage/'block.bin').stat().st_size,
        triangles=sum(g['accessors'][p['indices']]['count']//3 for n in g['nodes'] for p in g['meshes'][n['mesh']]['primitives']),
        fullPBR=len(meta),roughnessMaterials=len(meta),roughnessMaps=len(set(t['uri']for t in meta.values())))
    record=dict(original=digest(backup/'block.gltf'),scene=digest(stage/'block.gltf'),binary=digest(stage/'block.bin'),maps=new)
    marker=live/'.publishing'
    marker.write_text('Publishing the 6570 palms and frontage')
    for uri in new+['block.bin','block.gltf']:
        tmp=(live/uri).with_suffix('.iv-next')
        shutil.copyfile(stage/uri,tmp)
        for attempt in range(12):
            try:
                os.replace(tmp,live/uri)
                break
            except PermissionError:
                if attempt==11:raise
                time.sleep(.5)
    assert digest(live/'block.bin')==record['binary'] and digest(live/'block.gltf')==record['scene']
    for name,obj in [('finishes.json',meta),('export.json',info),(manifest,record)]:
        (live/name).write_text(json.dumps(obj,indent=2))
    marker.unlink()
    print('Desktop pack verified',record['scene'][:16],info['bytes'],'bytes',len(new),'new maps')

if __name__=='__main__':
    with exclusive(ROOT/'build-fast/publish-assets.lock'):
        install()
