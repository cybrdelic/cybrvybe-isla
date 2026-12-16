from pathlib import Path
import numpy as np,json
root=Path(__file__).resolve().parents[4]/'renders/6570/growth'
out=root/'avenue/course'
jobs=json.loads((out/'before.json').read_text())
def gather(folder,kind):
    m=json.loads((folder/(kind+'.gltf')).read_text())
    buf=np.memmap(folder/(kind+'.bin'),'u1','r')
    def read(k):
        a=m['accessors'][k];v=m['bufferViews'][a['bufferView']]
        n={'VEC3':3,'SCALAR':1,'VEC2':2,'VEC4':4}[a['type']]
        return np.frombuffer(buf,'f' if n>1 else 'I',a['count']*n,v['byteOffset']).reshape(-1,n)
    results={}
    for key,rec in jobs.items():
        c=rec['camera'];span=rec['span']
        data=[];results[key]=dict(camera=c,objects=data)
        for node in ([0] if kind=='course' else [276,277,278,443,2975,2983]):
            for j,pr in enumerate(m['meshes'][m['nodes'][node]['mesh']]['primitives']):
                att=pr['attributes'];x=read(att['POSITION'])
                keep=(abs(x[:,0]-c[3])<span)&(abs(x[:,2]-c[5])<span)
                if not keep.any():continue
                f=read(pr['indices']).reshape(-1,3)
                small=np.vstack([t[keep[t].any(1)] for t in np.array_split(f,1+len(f)//300000)])
                if not len(small):continue
                ids,inv=np.unique(small,return_inverse=True)
                def change(a):return np.ascontiguousarray(a[:,[0,2,1]]*[1.,-1.,1.],dtype='f')
                name=f'{kind}-{key}-{node}-{j}.npz'
                np.savez(out/name,p=change(x[ids]),n=change(read(att['NORMAL'])[ids]),f=inv.reshape(-1,3).astype('i'),
                    uv=read(att['TEXCOORD_0'])[ids],rgb=read(att['COLOR_0'])[ids,:3] if 'COLOR_0' in att else np.ones((len(ids),3),'f'))
                data.append([name,pr['material']+(1000 if kind=='course' else 0)])
        print(kind,key,len(data),flush=True)
    (out/(kind+'.json')).write_text(json.dumps(results,indent=2))
if __name__=='__main__':
    gather(root/'assets/isla_vista','block')
    gather(out,'course')
