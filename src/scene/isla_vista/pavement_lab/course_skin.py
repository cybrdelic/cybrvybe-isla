"""Smooth exposed surface shading across the fine-sediment boundary.
Preserve normal discontinuities where the top meets an exposed cut."""
from course_flow import *
from course_road import at
@njit(cache=True)
def accumulate(p,f,sums,index):
    for i,j,k in f:
        u,v,w=p[j]-p[i]
        x,y,z=p[k]-p[i]
        nx=v*z-w*y;ny=w*x-u*z;nz=u*y-v*x
        if ny<=0.:continue
        for q in (index[i],index[j],index[k]):
            sums[q,0]+=nx;sums[q,1]+=ny;sums[q,2]+=nz
def skin():
    m=json.loads((out/'course.gltf').read_text())
    assert 'skin' not in m['asset']['extras']
    buf=np.memmap(out/'course.bin',mode='r+',dtype='u1')
    def read(k):
        acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
        return np.frombuffer(buf,'I' if acc['type']=='SCALAR' else 'f',count=v['byteLength']//4,offset=v['byteOffset']).reshape(acc['count'],-1)
    def grid(name):return np.load(out/(name+'.npy')).astype('f')
    fine=grid('fine')+grid('sand')
    track=grid('track')
    # Unbound stock masks some residual bitumen. The same mineral phase
    # continues into the thin dust layer, with no abrupt switch of atlas.
    mass=fine*(1-.69*track)
    def repair(tag):
        group=[pr for pr in m['meshes'][0]['primitives'] if pr['extras']['source']==tag and pr['material'] in (0,2)]
        if not group:return
        pos=[read(pr['attributes']['POSITION']) for pr in group]
        idx=np.concatenate([p.view('V12').ravel() for p in pos])
        keys,inv=np.unique(idx,return_inverse=True)
        sums=np.zeros((len(keys),3),'f')
        offsets=np.split(inv.ravel().astype('i'),np.cumsum([len(p) for p in pos])[:-1])
        del keys,idx,inv
        for q,p,index in zip(group,pos,offsets):
            accumulate(p,read(q['indices']).reshape(-1,3),sums,index)
        length=np.linalg.norm(sums,axis=1)
        sums[length<=1e-12]=[0,1,0]
        sums/=np.linalg.norm(sums,axis=1)[:,None]
        for q,p,index in zip(group,pos,offsets):
            att=q['attributes'];n=read(att['NORMAL']);c=read(att['COLOR_0'])
            bad=0
            for ix in np.array_split(np.arange(len(p)),len(p)//180000+1):
                good=sums[index[ix]]
                bad+=int(((good*n[ix]).sum(1)<.85).sum())
                n[ix]=good
                surfaced=sample(mass,p[ix,0],p[ix,2])
                cover=1-np.exp(-surfaced/.00122)
                c[ix,:3]=np.minimum(1.,c[ix,:3]*(1.+cover[:,None]*[.31,.26,.18]))
            print(tag,q['material'],bad,'normals more than 31 degrees out',len(n),flush=True)
            for key,arr in [('COLOR_0',c),('NORMAL',n)]:m['accessors'][att[key]].update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
    for tag in ['2973-0','2973-1','2976-0']:repair(tag)
    # Keep a small roughness increase in areas with deep deposits.
    dust=m['materials'][2]
    dust['normalTexture']=m['materials'][0]['normalTexture'].copy()
    dust['pbrMetallicRoughness']['baseColorTexture']=m['materials'][0]['pbrMetallicRoughness']['baseColorTexture'].copy()
    buf.flush()
    m['asset']['extras']['skin']='Continuous matrix tint and independent bank normals'
    (out/'course.gltf').write_text(json.dumps(m,separators=(',',':')))
if __name__=='__main__':skin()
