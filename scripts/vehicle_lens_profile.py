'''Shape the factory aperture grid in place, retaining its housing and UVs.'''
from pathlib import Path
import json,struct,sys
import numpy as np

def relief(car,ch,uv,p):
    u,v=uv.T*2-1
    edge=np.sqrt(u*u+(1-u*u)*v*v)
    strip=(car=='nova' and ch!=0) | ((ch==2)&(abs(p[:,0])<.16))
    edge=np.where(strip,np.maximum(abs(u),abs(v)),edge)
    # One stepped optical cross-section. Rolled bead is seated above the
    # backing, followed by a groove and the convex outer face.
    height=np.interp(edge,[0,.22,.48,.69,.78,.86,.925,1],[1,.96,.78,.52,.31,.38,.48,0])
    depth=np.where(strip,.0018, (.009 if car=='willys' else .0068) if ch==0 else .0046)
    return depth*height

def reflector_finish(d,buffer,base=0):
    # The reverse window is a clear fluted die over a silver reflector.
    # Avoid baking a solid white patch into the rear assembly when unlit.
    def xyz(index):
        a=d["accessors"][index]
        v=d["bufferViews"][a["bufferView"]]
        assert a["componentType"]==5126 and "byteStride" not in v
        start=base+v.get("byteOffset",0)+a.get("byteOffset",0)
        return np.frombuffer(buffer,"<f4",a["count"]*3,start).reshape(-1,3)
    for mesh in d["meshes"]:
        for prim in mesh["primitives"]:
            mat=d["materials"][prim["material"]]
            if mat["name"]!="Lights_Tail__ice":continue
            if mat.get("extras",{}).get("reverseDie"): continue
            mat.setdefault("extras",{})["reverseDie"]=1
            mat["pbrMetallicRoughness"].update(baseColorFactor=[.195,.205,.208,1.],roughnessFactor=.235)
            a=prim["attributes"]
            p,n=xyz(a["POSITION"]),xyz(a["NORMAL"])
            u,v=np.abs(p[:,0])-.265,p[:,1]-.736
            # Modulate the normal only on the optical face. Keep the
            # original edge, return flange and the mirrored halves intact.
            w=np.clip((abs(n[:,2])-.55)/.36,0,1)*np.clip((.051-np.hypot(u,v))/.008,0,1)
            n[:,0]+=.26*np.sign(p[:,0])*w*np.sin(2*np.pi*u/.013)
            n[:,1]+=.16*w*np.sin(2*np.pi*v/.017)
            n/=np.maximum(1e-8,np.linalg.norm(n,axis=1)[:,None])
            info=d["accessors"][a["NORMAL"]]
            if "min" in info:info.update(min=n.min(0).tolist(),max=n.max(0).tolist())

def bake(source,dest):
    import check_vehicle_optics
    b=bytearray(source.read_bytes())
    size=struct.unpack_from('<I',b,12)[0]
    d=json.loads(b[20:20+size])
    car=source.stem.split('_')[0].rstrip('0123456789')
    def arr(i):
        a=d['accessors'][i]
        v=d['bufferViews'][a['bufferView']]
        off=v.get('byteOffset',0)+a.get('byteOffset',0)+28+size
        n={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        assert 'byteStride' not in v
        return np.frombuffer(b,{5125:'<u4',5126:'<f4'}[a['componentType']],a['count']*n,off).reshape(-1,n)
    for node in d['nodes']:
        if not node.get('name','').startswith('Filament'):continue
        ch=int(node['name'][8:])
        q,=d['meshes'][node['mesh']]['primitives']
        attrs=q['attributes']
        p,n,uv=(arr(attrs[i]) for i in ('POSITION','NORMAL','TEXCOORD_0'))
        faces=arr(q['indices']).reshape(-1,3)
        a=d['accessors'][attrs['POSITION']]
        if 'vehicleLensProfile' in a.get('extras',{}):raise ValueError('Already profiled')
        side=1 if ch in (0,4,5) else -1
        p[:,2]+=side*relief(car,ch,uv,p)
        tri=p[faces]
        cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert (cross[:,2]*side>0).all()
        n[:]=0
        for index in range(3):np.add.at(n,faces[:,index],cross)
        n/=np.linalg.norm(n,axis=1)[:,None]
        a.update(min=p.min(0).tolist(),max=p.max(0).tolist())
        a.setdefault('extras',{})['vehicleLensProfile']=1
        norm=d['accessors'][attrs['NORMAL']]
        if 'min' in norm:norm.update(min=n.min(0).tolist(),max=n.max(0).tolist())
    if car=="supra":reflector_finish(d,b,28+size)
    header=json.dumps(d,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    out=b[:12]+struct.pack('<I',len(header))+b[16:20]+header+b[20+size:]
    struct.pack_into('<I',out,8,len(out))
    dest.write_bytes(out)
    check_vehicle_optics.inspect(dest)

if __name__=='__main__':
    src,dst=map(Path,sys.argv[1:])
    dst.mkdir(exist_ok=True,parents=True)
    for source in sorted(src.glob('*_rt.glb')):bake(source,dst/source.name)
