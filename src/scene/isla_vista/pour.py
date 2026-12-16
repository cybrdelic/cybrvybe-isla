"""Rebuild only the last frontage chunk. Leave all palms and the live session untouched until installation."""
from front_install import *
import numpy as np, sys
from frontage import publish
saved=lab/'frontage/first'
def start():
    if saved.exists():
        return
    record=read(live,manifest)
    assert record['scene']==digest(live/'block.gltf') and record['binary']==digest(live/'block.bin')
    g=read(live,'block.gltf')
    first=next(i for i,m in enumerate(g['materials']) if m['name']=='6570 ochre')
    cut=next(pr['indices'] for m in g['meshes'] for pr in m['primitives'] if pr['material']==first)
    assert cut==13021 and len(g['accessors'])==len(g['bufferViews'])
    offset=g['bufferViews'][cut]['byteOffset']
    temp=saved.with_name('first-'+str(time.time_ns()))
    temp.mkdir()
    with (live/'block.bin').open('rb') as f,(temp/'tail.bin').open('wb') as t:
        f.seek(offset)
        shutil.copyfileobj(f,t)
    shutil.copyfile(live/'block.gltf',temp/'block.gltf')
    (temp/'cut.json').write_text(json.dumps(dict(cut=cut,offset=offset)))
    temp.rename(saved)
def run():
    start()
    g=read(saved,'block.gltf')
    prior=read(backup,'block.gltf')
    cut,off=read(saved,'cut.json').values()
    # Only the final chunk may change. This also catches a concurrent
    # publication of a different source file, atmosphere or palm revision.
    active=read(live,'block.gltf')
    assert g['accessors'][:cut]==active['accessors'][:cut]
    assert g['nodes']==active['nodes']
    assert g['materials'][:-3]==active['materials'][:-3]
    for key in ('accessors','bufferViews'):g[key]=g[key][:cut]
    for key in ('materials','textures','images'):g[key]=prior[key]
    for i,m in enumerate(g['meshes']):
        if any(max(p['indices'],*p['attributes'].values())>=cut for p in m['primitives']):
            g['meshes'][i]=prior['meshes'][i]
    marker=stage/'.publishing'
    marker.write_text('Refinishing 6570')
    # Restore pristine prefix from the live copy if the staging pack changed.
    with (stage/'block.bin').open('r+b') as f, (live/'block.bin').open('rb') as orig:
        left=off
        while left:
            chunk=orig.read(min(4<<20,left));assert chunk
            if f.read(len(chunk))!=chunk:
                f.seek(-len(chunk),1);f.write(chunk)
            left-=len(chunk)
        f.truncate(off)
        def write(value):
            ix=value.ndim==1
            v=np.ascontiguousarray(value,'<u4' if ix else '<f4')
            assert np.isfinite(v).all() and len(v)
            k=len(g['bufferViews'])
            g['bufferViews'].append(dict(buffer=0,byteOffset=f.tell(),byteLength=v.nbytes,target=34963 if ix else 34962))
            rec=dict(bufferView=k,count=len(v),componentType=5125 if ix else 5126,type='SCALAR' if ix else 'VEC'+str(v.shape[1]))
            if not ix:rec.update(min=v.min(0).tolist(),max=v.max(0).tolist())
            g['accessors'].append(rec);f.write(v.tobytes())
            return len(g['accessors'])-1
        publish(g,write,stage,mineral='--baseline' not in sys.argv)
        g['buffers'][0]['byteLength']=f.tell()
    (stage/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
    marker.unlink()
    print('Staged',g['buffers'][0]['byteLength'],'bytes')
if __name__=='__main__':
    with exclusive(ROOT/'build-fast/publish-assets.lock'):
        run()
