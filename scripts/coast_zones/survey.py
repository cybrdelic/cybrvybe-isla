"""Survey source meshes without loading the full block."""
import json
import numpy as np
from .mesh import ROOT

assets=ROOT/'assets/isla_vista'


def block_faces(suffix):
    scene=json.loads((assets/'block.gltf').read_text(encoding='utf8'))
    def data(idx):
        a=scene['accessors'][idx]
        v=scene['bufferViews'][a['bufferView']]
        dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]
        size=3 if a['type']=='VEC3' else 1
        assert v.get('byteStride',size*np.dtype(dtype).itemsize)==size*np.dtype(dtype).itemsize
        return np.memmap(assets/'block.bin',dtype,'r',offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                         shape=(a['count'],size))
    node=next(n for n in scene['nodes'] if n.get('name','').endswith(suffix))
    return np.concatenate([data(p['attributes']['POSITION'])[data(p['indices']).reshape(-1,3)]
                           for p in scene['meshes'][node['mesh']]['primitives']])


def probe(t,x,z):
    a,b,c=t[:,0],t[:,1],t[:,2]
    u,v=b-a,c-a
    det=u[:,0]*v[:,2]-u[:,2]*v[:,0]
    det[abs(det)<1e-9]=np.nan
    dx,dz=x-a[:,0],z-a[:,2]
    i=(dx*v[:,2]-dz*v[:,0])/det
    j=(dz*u[:,0]-dx*u[:,2])/det
    good=(i>=-1e-4)&(j>=-1e-4)&(i+j<=1.0001)
    return (a[:,1]+i*u[:,1]+j*v[:,1])[good]


class Surface:
    def __init__(self,t):
        self.t=t
        self.lo=t.min(1)
        self.hi=t.max(1)

    def near(self,x,z,r=1):
        return self.t[(self.lo[:,0]<x+r)&(self.hi[:,0]>x-r)&
                      (self.lo[:,2]<z+r)&(self.hi[:,2]>z-r)]

    def level(self,x,z):
        return float(max(probe(self.near(x,z),x,z)))

