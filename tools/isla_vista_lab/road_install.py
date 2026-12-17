"""Append road data to the verified desktop variant, preserving the previous asset prefix."""
from front_install import *
from ready_pour import remaining
import numpy as np,sys,hashlib
from road_survey import basepath as work
def write_pack(g,binary):
    def write(a):
        ix=a.ndim==1
        v=np.ascontiguousarray(a,'<u4' if ix else '<f4')
        assert np.isfinite(v).all() and len(v)
        view=len(g['bufferViews'])
        g['bufferViews'].append(dict(buffer=0,byteOffset=binary.tell(),byteLength=v.nbytes,target=34963 if ix else 34962))
        v.tofile(binary)
        info=dict(bufferView=view,count=len(v),componentType=5125 if ix else 5126,type='SCALAR' if ix else 'VEC'+str(v.shape[1]))
        if not ix:info.update(min=v.min(0).tolist(),max=v.max(0).tolist())
        g['accessors'].append(info)
        return len(g['accessors'])-1
    textures=[]
    for key in ['color','normal','mr']:
        filename='asphalt-'+key+'.png'
        shutil.copyfile(work/filename,stage/'maps'/filename)
        textures.append(dict(index=len(g['textures'])))
        g['textures'].append(dict(source=len(g['images'])))
        g['images'].append(dict(uri='maps/'+filename))
    mat=len(g['materials'])
    g['materials'].append(dict(name='6570 asphalt',doubleSided=True,normalTexture=textures[1],
         pbrMetallicRoughness=dict(baseColorTexture=textures[0],metallicRoughnessTexture=textures[2],baseColorFactor=[1.,1.,1.,1.],metallicFactor=0.,roughnessFactor=1.)))
    def fetch(name):
        n=next(n for n in g['nodes'] if n['name']==name)
        assert np.allclose(np.array(n['matrix']).reshape(4,4),np.eye(4))
        assert sum(other['mesh']==n['mesh'] for other in g['nodes'])==1
        return g['meshes'][n['mesh']]['primitives']
    surface=fetch('G | Running surface')
    joints=fetch('G | Asphalt joints')
    data=np.load(work/'surface.npz')
    assert [g['materials'][p['material']]['name'] for p in joints]==['Cold patch','Mastic','Fissure']
    for key,pr in zip('abc',joints):pr['indices']=write(data[key])
    surface[0]['indices']=write(data['keep'])
    repair=np.load(work/'repairs.npy')
    faces=data['faces']
    surface.append(dict(material=mat,indices=write(faces[~repair].ravel()),attributes=dict(
        POSITION=write(data['pos']),NORMAL=write(data['norm']),TEXCOORD_0=write(data['tex']),COLOR_0=write(data['colors']))))
    ids,indices=np.unique(faces[repair].ravel(),return_inverse=True)
    assert len(ids)>0 and len(indices)+faces[~repair].size==faces.size
    material=json.loads(json.dumps(g['materials'][mat]))
    material['name']='6570 repair'
    pbr=material['pbrMetallicRoughness']
    for key,entry in [('color',pbr['baseColorTexture']),('normal',material['normalTexture']),('mr',pbr['metallicRoughnessTexture'])]:
        filename='repair-'+key+'.png'
        shutil.copyfile(work/filename,stage/'maps'/filename)
        entry['index']=len(g['textures'])
        g['textures'].append(dict(source=len(g['images'])))
        g['images'].append(dict(uri='maps/'+filename))
    g['materials'].append(material)
    surface.append(dict(material=mat+1,indices=write(indices.ravel()),attributes=dict(
        POSITION=write(data['pos'][ids]),NORMAL=write(data['norm'][ids]),TEXCOORD_0=write(data['tex'][ids]),COLOR_0=write(data['colors'][ids]))))
    g['buffers'][0]['byteLength']=binary.tell()
def apply():
    ref=read(work,'before.json')['scene']
    assert read(work,'survey.json')['scene']==ref
    prior=digest(stage/'block.gltf')
    assert prior==digest(live/'block.gltf')
    assert prior in (ref,read(work/'first','after.json')['scene'])
    assert digest(stage/'block.bin')==read(live,manifest)['binary']
    assert not (stage/'.publishing').exists() and not (live/'.publishing').exists()
    saved=work/'before.gltf'
    assert digest(saved)==ref
    g=read(work,'before.gltf');offset=g['buffers'][0]['byteLength']
    assert read(stage,'block.gltf')['accessors'][:len(g['accessors'])]==g['accessors']
    marker=stage/'.publishing'
    marker.write_text('Asphalt')
    try:
        with (stage/'block.bin').open('r+b') as f:
            f.seek(offset)
            write_pack(g,f)
            f.truncate()
        (stage/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
        assert (stage/'block.bin').stat().st_size==g['buffers'][0]['byteLength']
    except Exception:
        with (stage/'block.bin').open('r+b') as f,(live/'block.bin').open('rb') as src:
            f.seek(offset);src.seek(offset);shutil.copyfileobj(src,f);f.truncate()
        shutil.copyfile(live/'block.gltf',stage/'block.gltf')
        raise
    finally:marker.unlink()
    install()
    (work/'install.json').write_text(json.dumps(read(live,manifest),indent=2))
if __name__=='__main__':
    while remaining()<7.3:time.sleep(5)
    with exclusive(ROOT/'build-fast/publish-assets.lock'):apply()
