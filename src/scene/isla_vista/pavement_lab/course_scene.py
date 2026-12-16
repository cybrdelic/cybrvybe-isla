"""Combine the portable road mesh and installed game in a private scene.
Only reference the original binary. No writes to either shared scene root."""
from pathlib import Path
import os,sys,json,shutil,subprocess,hashlib,time
base=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(base/'src/scene/isla_vista'))
from studio_queue import reserve, PUBLISH,GPU
from publish_studio import BUILD,CLI,digest
from render_priority import studios
growth=base/'renders/6570/growth'
stage=growth/'assets/isla_vista'
out=growth/'avenue/course'
district=out/'district'
asset=district/'assets/isla_vista'
def path(file):return Path(os.path.relpath(file,asset)).as_posix()
def compose():
    asset.mkdir(exist_ok=True,parents=True)
    h=digest(stage/'block.gltf')
    if h!='d38554f374ef6376f493f9e9bf176109ea477272d9417cc1e0f6cb5d936c09a4':raise RuntimeError('Changed source scene')
    g=json.loads((stage/'block.gltf').read_text());r=json.loads((out/'course.gltf').read_text())
    mesh=g['nodes'][2973]['mesh']
    for idx in [2976,2979]:
        # Preserve scene object identity, including court and separate repairs.
        assert len([n for n in g['nodes'] if n['mesh']==g['nodes'][idx]['mesh']])==1
    for k in ('buffers','images'):
        for d in g[k]:d['uri']=path(stage/d['uri'])
        for d in r[k]:d['uri']=path(out/d['uri'])
    offsets={k:len(g[k]) for k in ('accessors','bufferViews','buffers','images','textures','materials')}
    for v in r['bufferViews']:v['buffer']+=offsets['buffers']
    for a in r['accessors']:a['bufferView']+=offsets['bufferViews']
    for t in r['textures']:t['source']+=offsets['images']
    for mat in r['materials']:
        p=mat['pbrMetallicRoughness']
        for t in (mat['normalTexture'],p['baseColorTexture'],p['metallicRoughnessTexture']):t['index']+=offsets['textures']
    for i in [2973,2976,2979]:g['meshes'][g['nodes'][i]['mesh']]['primitives']=[]
    for p in r['meshes'][0]['primitives']:
        p['indices']+=offsets['accessors'];p['material']+=offsets['materials']
        p['attributes']={k:v+offsets['accessors'] for k,v in p['attributes'].items()}
        i=p['extras']['source'].split('-')[0]
        node=2973 if i=='deposits' else int(i)
        g['meshes'][g['nodes'][node]['mesh']]['primitives'].append(p)
    for key in offsets:g[key]+=r[key]
    for key in ('buffers','images'):
        for d in g[key]:assert (asset/d['uri']).is_file()
    for name in ('cameras.txt','interior.txt','finishes.json'):shutil.copy2(stage/name,asset/name)
    (asset/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
    print('Composed',digest(asset/'block.gltf'))
def check():
    with reserve(BUILD,[PUBLISH,GPU],label='Road CPU glTF check',cpu_only=True):
        if studios():raise RuntimeError('Active Studio')
        with (out/'engine.log').open('w') as log:
            subprocess.run([CLI,'--isla-cook'],cwd=district,stdout=log,stderr=subprocess.STDOUT,timeout=340,check=True)
        log=(out/'engine.log').read_text()
        assert str(asset) in log and 'Loaded showcase' in log and '[ERROR' not in log
        print(log[-595:])
if __name__=='__main__':
    compose()
    if 'check' in sys.argv:check()
