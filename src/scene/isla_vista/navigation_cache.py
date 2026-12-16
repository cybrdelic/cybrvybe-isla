"""Build the 6570 navigation viewport from the published authored surfaces.
Uses original world transforms, texture coordinates and materials. The full
scene remains the sole input to collision, picking, Play and final rendering.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import json, struct, time
from pathlib import Path
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[3]
source=root/'renders/6570/growth/assets/isla_vista'
cache=root/'build-fast/isla-navigation.bin'
center=np.array([90,2,20],np.float32)
vertex=np.dtype([('position','3f'),('normal','4i1'),('tint','4u1'),('uv','2e')])
side=256

def stamp():
    return [(p.stat().st_size,p.stat().st_mtime_ns) for p in (source/'block.gltf',source/'block.bin')]

def build():
    if (source/'.publishing').exists(): raise RuntimeError("Export in progress")
    before=stamp()
    g=json.loads((source/'block.gltf').read_bytes())
    if g['buffers'][0]['byteLength']!=before[1][0]:raise ValueError('incomplete street')
    binary=np.memmap(source/'block.bin',mode='r',dtype='u1')
    def read(i):
        a=g['accessors'][i]
        v=g['bufferViews'][a['bufferView']]
        dim=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4)[a['type']]
        dtype={5126:'f4',5125:'u4',5123:'u2'}[a['componentType']]
        stride=v.get('byteStride',dim*np.dtype(dtype).itemsize)
        return np.ndarray((a['count'],dim),dtype,buffer=binary,offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                          strides=(stride,np.dtype(dtype).itemsize))
    instances={}
    for n in g['nodes']:
        if 'mesh' in n:instances.setdefault(n['mesh'],[]).append(np.array(n['matrix'],np.float32).reshape(4,4))
    texture={}
    total=0
    tmp=cache.with_suffix('.%d.tmp'%os.getpid())
    try:
        with tmp.open('wb') as f:
            f.write(bytes(32))
            chunks=0
            indices=bytearray()
            count=0
            for i,m in enumerate(g['meshes']):
                name=m['name']
                if 'Sod tillers' in name:continue
                for p in m['primitives']:
                    attrs=p['attributes']
                    acc=g['accessors'][attrs['POSITION']]
                    bounds=np.array([acc['min'],acc['max']],np.float32)
                    xmid=bounds.mean(0)
                    rad=np.linalg.norm(bounds[1]-xmid)
                    for mat in instances.get(i,[]):
                        rot=mat[:3,:3]
                        pos=xmid@rot+mat[3,:3]
                        radius=rad*np.linalg.norm(rot,axis=1).max()
                        dist=max(0,np.linalg.norm(pos-center)-radius)
                        if dist>54 or radius<.0040*(dist+1):continue
                        xyz=read(attrs['POSITION'])@rot+mat[3,:3]
                        idx=read(p['indices']).reshape(-1,3)
                        # Decimate dense tessellation by merging nearby vertices,
                        # retaining a source sample rather than moving the surface.
                        if len(xyz)>450:
                            step=.036 if '6570' in name else .135
                            if 'stem' in name or 'absorbing' in name:step=.07
                            if 'crown' in name:step=.065 if '6570' in name else .28
                            if 'Running surface' in name or 'gutter' in name:step=.28
                            step=max(step,dist*.012)
                            q=np.floor(xyz/step).astype('i8')
                            key=(q[:,0]<<40)+(q[:,1]<<20)+q[:,2]
                            del q
                            _,ids,remap=np.unique(key,return_index=True,return_inverse=True)
                            idx=remap.ravel().astype('u4')[idx]
                            keep=(idx[:,0]!=idx[:,1])&(idx[:,1]!=idx[:,2])&(idx[:,2]!=idx[:,0])
                            idx=idx[keep]
                            if not len(idx):continue
                            idx=ids[idx]
                        if dist==0 and radius>54:
                            keep=np.linalg.norm(xyz-center,axis=1)<60
                            idx=idx[keep[idx].any(1)]
                        if not len(idx):continue
                        ids,local=np.unique(idx.ravel(),return_inverse=True)
                        data=np.empty(len(ids),vertex)
                        data['position']=xyz[ids]
                        normal=read(attrs['NORMAL'])[ids]@np.linalg.inv(rot).T
                        normal/=np.maximum(1.e-6,np.linalg.norm(normal,axis=1,keepdims=True))
                        data['normal'][:,:3]=np.rint(normal*127)
                        data['normal'][:,3]=0
                        props=g['materials'][p['material']]['pbrMetallicRoughness']
                        color=np.array(props.get('baseColorFactor',[1]*4)[:3],np.float32)
                        if 'COLOR_0' in attrs: color=color*read(attrs['COLOR_0'])[ids,:3]
                        data['tint'][:,:3]=np.rint(np.sqrt(np.clip(color,0,1))*255)
                        tex=props.get('baseColorTexture',{}).get('index')
                        # The blade instances are too fine for this LOD. Fold
                        # their canopy colour into the original sod surface.
                        if g['materials'][p['material']]['name']=='Lawn turf':
                            data['tint'][:,:3]=[102,115,60]
                            tex=None
                        layer=texture.setdefault(tex,len(texture))
                        data['tint'][:,3]=layer
                        data['uv']=read(attrs['TEXCOORD_0'])[ids] if 'TEXCOORD_0' in attrs else 0
                        f.write(data.tobytes())
                        indices.extend((local+count).astype('u4').tobytes())
                        count+=len(data)
                        chunks+=1
                        total+=len(idx)
            f.write(indices)
            for t in texture:
                if t is None:
                    f.write(bytes([255])*side*side*4)
                else:
                    path=source/g['images'][g['textures'][t]['source']]['uri']
                    with Image.open(path) as im:
                        f.write(im.convert('RGB').resize((side,side),Image.Resampling.LANCZOS).convert('RGBA').tobytes())
            f.seek(0)
            f.write(struct.pack('<8sIIIIQ',b'IVNAV002',count,len(texture),total*3,vertex.itemsize,before[0][1]))
        if before!=stamp() or (source/'.publishing').exists():raise RuntimeError("Street changed during bake")
        print(chunks,"sections",total,"triangles",len(texture),"materials",tmp.stat().st_size,"bytes",flush=True)
        tmp.replace(cache)
    finally:
        tmp.unlink(missing_ok=True)

if __name__=='__main__':
    start=time.perf_counter()
    build()
    print("Bake seconds",round(time.perf_counter()-start,2))
