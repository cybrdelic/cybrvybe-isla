"""Condition the final GLB after all material splits and simplification."""
import json,struct
from pathlib import Path
import numpy as np

def finish(path):
    raw=path.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    blob=bytearray(raw[28+size:])
    assert len(doc['buffers'])==1
    def array(index):
        a=doc['accessors'][index]
        v=doc['bufferViews'][a['bufferView']]
        assert 'byteStride' not in v and 'sparse' not in a
        return np.frombuffer(blob,{5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],
            a['count']*(1 if a['type']=='SCALAR' else 3),v.get('byteOffset',0)+a.get('byteOffset',0)).copy().reshape(-1,3)
    def append(array,index=False):
        data=np.asarray(array,dtype='<u4' if index else '<f4')
        blob.extend(bytes(-len(blob)%4))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(blob),byteLength=data.nbytes,target=34963 if index else 34962))
        blob.extend(data.tobytes())
        a=data.reshape(-1,1 if index else 3)
        doc['accessors'].append(dict(bufferView=len(doc['bufferViews'])-1,componentType=5125 if index else 5126,
            count=len(a),type='SCALAR' if index else 'VEC3',min=a.min(0).tolist(),max=a.max(0).tolist()))
        return len(doc['accessors'])-1
    total=0
    revision=doc.get('extras',{}).get('islaSurfaceRevision',0)
    required=4 if path.stem=='willys_mb_rt' else 2
    if revision>=required:
        return sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            name=doc['materials'][p['material']]['name']
            v=array(p['attributes']['POSITION'])
            n=array(p['attributes']['NORMAL'])
            ix=array(p['indices'])
            before=len(ix)
            if revision==0 and name=='Chassis_Body__liner' and path.stem=='supra27_rt':
                # Return of the rear tub around the measured 318 mm tyre.
                # Roll from the inner quarter into a dished inboard closure.
                points=v.tolist(); normals=n.tolist(); faces=ix.tolist()
                for side in (-1,1):
                    base=len(points)
                    profile=[(.866,.362),(.851,.373),(.812,.38),(.694,.385),(.633,.369),(.602,.34),(.591,.27),(.584,.17),(.58,.06)]
                    for i,a in enumerate(np.linspace(-.18,np.pi+.18,57)):
                        for j,(x,r) in enumerate(profile):
                            dx,dr=np.subtract(profile[min(j+1,len(profile)-1)],profile[max(j-1,0)])
                            sin,cos=np.sin(a),np.cos(a)
                            points.append((side*x,.32165+r*sin,-1.275+r*cos))
                            normal=np.array([-side*dr,dx*sin,dx*cos])
                            normals.append(normal/np.linalg.norm(normal))
                            if i and j:
                                b=base+i*len(profile)+j;c=b-len(profile)
                                for face in ([c-1,c,b],[c-1,b,b-1]):
                                    p0,p1,p2=[np.asarray(points[k]) for k in face]
                                    faces.append(face if np.dot(np.cross(p1-p0,p2-p0),normal)>0 else face[::-1])
                v=np.array(points,'f');n=np.array(normals,'f');ix=np.array(faces,'I')
                p['attributes']['POSITION']=append(v)
                p['attributes']['NORMAL']=append(n)
            if path.stem in ('nova80_rt','willys_mb_rt'):
                # Weld only endpoints of connected sub-ULP edges within a
                # primitive, preserving split normals and all other attributes.
                edges=np.stack((ix,ix[:,[1,2,0]]),axis=2).reshape(-1,2)
                close=edges[np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1)<.000012]
                if len(close):
                    parent=np.arange(len(v))
                    def find(i):
                        while parent[i]!=i:i=parent[i]
                        return i
                    for i,j in close:
                        i,j=find(i),find(j)
                        parent[max(i,j)]=min(i,j)
                    while np.any(parent!=parent[parent]):parent=parent[parent]
                    v=v[parent]
                    p['attributes']['POSITION']=append(v)
            if path.stem=='rav4_47_rt' and name in ('Glass_Side__glass','Door_FL__glass','Door_FR__glass'):
                # Set the side lights inside their exterior weatherstrip and
                # keep both skins together, including the operable door glass.
                side=np.sign(v[:,0]) if name.startswith('Glass') else (1 if name.startswith('Door_FL') else -1)
                v[:,0]-=.0015*side
                p['attributes']['POSITION']=append(v)
            tri=v[ix]
            cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            valid=np.linalg.norm(cross,axis=1)>2.e-9
            if path.stem=='willys_mb_rt':
                # A long sliver may have three long edges but altitude below
                # one world-coordinate ULP. Test the altitude, too.
                longest=np.linalg.norm(tri-tri[:,[1,2,0]],axis=2).max(1)
                valid &= np.linalg.norm(cross,axis=1)>longest*8.e-6
            # Never coalesce parts that share a rest pose. Double-sided RT
            # surfaces need one primitive per locus, including split UV seams.
            keys=np.sort(np.ascontiguousarray(tri).view('V12').reshape(-1,3),1).view('V36').ravel()
            _,first=np.unique(keys,return_index=True)
            keep=np.zeros(len(ix),bool);keep[first]=True
            if 'glass' in name.lower():
                bad=(cross*n[ix].mean(1)).sum(1)<0
                ix[bad]=ix[bad,::-1]
            else:bad=np.zeros(len(ix),bool)
            ix=ix[valid & keep]
            if not len(ix):raise ValueError(name)
            if len(ix)!=before or bad.any():p['indices']=append(ix,True)
            total+=len(ix)
    doc.setdefault('extras',{})['islaSurfaceRevision']=required
    doc['buffers'][0]['byteLength']=len(blob)
    data=json.dumps(doc,separators=(',',':')).encode()
    data+=b' '*(-len(data)%4)
    dst=path.with_suffix('.tmp')
    dst.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(data)+len(blob),len(data),b'JSON')+data+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
    dst.replace(path)
    return total

if __name__=='__main__':
    folder=Path('assets/isla_vista/vehicles')
    rig=folder/'vehicles_rig.json'
    data=json.loads(rig.read_text())
    for path in folder.glob('*_rt.glb'):
        count=finish(path)
        print(path.name,count)
        if path.stem in data:data[path.stem].update(tris=count,size_mb=round(path.stat().st_size/1e6,2))
    rig.write_text(json.dumps(data,indent=2))

