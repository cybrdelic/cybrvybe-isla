"""Extract the same real faces from the archived and proposed exports."""
from profile6570 import *
from front_install import stage,lab,read
from mortar import maps,work
base=maps/'first'
def capture(old):
    where=base if old else stage
    g=read(where,'block.gltf')
    data=np.memmap(where/('tail.bin' if old else 'block.bin'),'u1','r')
    origin=read(base,'cut.json')['offset'] if old else 0
    def attr(i):
        a=g['accessors'][i];bv=g['bufferViews'][a['bufferView']]
        return np.frombuffer(data,'f' if a['componentType']==5126 else 'I',bv['byteLength']//4,bv['byteOffset']-origin)
    pieces={}
    counts={}
    for n in g['nodes']:
        if n['name'] not in ('6570 / Capped garden wall','6570 / custom masonry.002'):continue
        for pr in g['meshes'][n['mesh']]['primitives']:
            kind=g['materials'][pr['material']]['name'].split()[-1]
            if kind not in ('ochre','broom','rolled'):continue
            ix=pr['attributes']
            f=attr(pr['indices']).reshape(-1,3)
            p=local(n,attr(ix['POSITION']))
            col=attr(ix['COLOR_0']).reshape(-1,3)
            uv=attr(ix['TEXCOORD_0']).reshape(-1,2)
            assert f.max()<len(p) and len(p)==len(uv)==len(col)
            assert np.isfinite(p).all() and np.isfinite(uv).all()
            counts[kind]=counts.get(kind,0)+len(f)
            keep=(p[:,0]>7.34)&(p[:,0]<9.41)
            ff=f[keep[f].any(1)]
            if not len(ff):continue
            sel,idx=np.unique(ff.ravel(),return_inverse=True)
            pieces.setdefault(kind,[]).append((p[sel],uv[sel],col[sel],idx.reshape(-1,3)))
    result={}
    for kind,items in pieces.items():
        pts,uv,col=[np.vstack(v) for v in list(zip(*items))[:3]]
        faces=np.vstack([r[-1]+off for off,r in zip(np.cumsum([0]+[len(a[0]) for a in items]),items)])
        a,b,c=pts[faces].transpose(1,0,2)
        cross=np.cross(b-a,c-a)
        if kind=='ochre':
            sel=(a[:,1]+.11817*a[:,0]<-6.30)&(a[:,2]>-.26)&(a[:,2]<.068)
            print('Wall outward area fraction',round(float(-cross[sel,1].sum()/np.linalg.norm(cross[sel],axis=1).sum()),4),flush=True)
            if not old:assert -cross[sel,1].sum()>.83*np.linalg.norm(cross[sel],axis=1).sum()
        lens=np.linalg.norm(b-a,axis=1)*1e3
        print(kind,'faces',counts[kind],'sample edge median mm',round(float(np.median(lens)),2),flush=True)
        for key,v in zip(['P','U','C','F'],[pts,uv,col,faces]):result[kind+key]=v.astype('i' if key=='F' else 'f')
    np.savez(work/('first.npz' if old else 'second.npz'),**result)
if __name__=='__main__':
    capture(True);capture(False)
