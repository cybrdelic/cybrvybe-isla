"""Generate a detached suffix, retargeting only audited materials and charts."""
from district_mesh import *
from front_install import digest,stage
import copy,sys
from pavement_restore import extend
from wheel_paths import refit
from wheel_publish import adjust
def build():
    src=json.loads((folder/'baseline.json').read_text())['scene']
    assert digest(stage/'block.gltf')==src
    scene=copy.deepcopy(g)
    start=int(g['buffers'][0]['byteLength'])
    stream=(folder/'extension.bin').open('wb')
    def write(data):
        v=np.ascontiguousarray(data,'<u4' if data.ndim==1 else '<f4')
        assert len(v) and np.isfinite(v).all()
        index=len(scene['bufferViews'])
        scene['bufferViews'].append(dict(buffer=0,byteOffset=start+stream.tell(),byteLength=v.nbytes,target=34963 if data.ndim==1 else 34962))
        v.tofile(stream)
        a=dict(bufferView=index,count=len(v),componentType=5125 if data.ndim==1 else 5126,type='SCALAR' if data.ndim==1 else 'VEC'+str(v.shape[1]))
        if data.ndim==2:a.update(min=v.min(0).tolist(),max=v.max(0).tolist())
        scene['accessors'].append(a)
        return len(scene['accessors'])-1
    def primitive(data,mat):
        p,n,uv,col,f=data
        assert f.max()<len(p) and len(n)==len(uv)==len(col)==len(p)
        return dict(material=mat,indices=write(f.ravel()),attributes=dict(POSITION=write(p),NORMAL=write(n),TEXCOORD_0=write(uv),COLOR_0=write(col)))
    sets={};report=[];materials={}
    for target in ['plaster','walk','edge']:
        sets[target]=[]
        for channel in ['color','normal','mr']:
            uri=f'maps/iv-{target}-{channel}.png'
            sets[target].append(dict(index=len(scene['textures'])))
            scene['textures'].append(dict(source=len(scene['images'])))
            scene['images'].append(dict(uri=uri))
    for ix,m in enumerate(scene['materials']):
        key=m['name'];kind=family(key)
        if not kind or kind=='lines' or key in ['Traffic','6570 ochre','6570 rolled','6570 broom']:continue
        target={'render':'plaster','walk':'walk','edge':'edge','asphalt':'road'}[kind]
        if key in ('Cold patch','6570 repair'):target='pave'
        materials[key]=target
        if target in ('pave','road'):
            # Preserve the complete graded mixture at 6570. Other streets use
            # its channel set with their own geometry and local weathering.
            source='6570 repair' if target=='pave' else '6570 asphalt'
            ref=next(v for v in g['materials'] if v['name']==source)
            m['pbrMetallicRoughness']=copy.deepcopy(ref['pbrMetallicRoughness'])
            m['normalTexture']=copy.deepcopy(ref['normalTexture'])
            continue
        c,n,rgh=sets[target];pbr=m['pbrMetallicRoughness']
        m['normalTexture']=n;pbr.update(baseColorTexture=c,metallicRoughnessTexture=rgh,roughnessFactor=1.)
        assert not pbr['metallicFactor']
        if key=='Fire lane':pbr['baseColorFactor']=[1.,.125,.085,1.]
    extras=None
    seen=set()
    for i,node in enumerate(g['nodes']):
        mid=node['mesh']
        if mid in seen or i==2979:continue
        seen.add(mid)
        mesh=scene['meshes'][mid]
        new=[]
        for j,pr in enumerate(g['meshes'][mid]['primitives']):
            key=g['materials'][pr['material']]['name'];kind=family(key)
            if key=='Fissure' and i==277:continue
            if key=='6570 asphalt':
                a,f=geometry(node,pr)
                pos,norm,c=refit(node,a[:,:3],a[:,3:6],a[:,8:],f)
                changed=copy.deepcopy(pr)
                changed['attributes'].update(POSITION=write(pos),NORMAL=write(norm),COLOR_0=write(c))
                new.append(changed)
                report.append([i,key,len(f),len(f)])
                continue
            if key not in materials or key=='6570 repair':
                new.append(pr);continue
            assert np.allclose(np.array(node['matrix']).reshape(4,4),np.eye(4))
            a,f=geometry(node,pr)
            if kind=='render':out=plaster(i,j,key,a,f)
            elif kind in ('edge','walk'):out=concrete(i,j,key,a,f)
            elif kind=='asphalt':
                out,groups=road(i,key,a,f)
                pos,norm,uv,tint,faces=out
                c=extend(pos.astype('f').astype(float),tint.astype('f'))
                if key=='Chip seal':
                    revised=adjust(node,pos.astype('f'),c)
                    if groups:cold=np.unique(groups[1]);revised[cold]=c[cold]
                    c=revised
                out=(pos,norm,uv,c,faces)
                if groups:extras=groups
            else:raise RuntimeError(key)
            replacement=primitive(out,pr['material'])
            new.append(replacement)
            if key=='Chip seal' and extras:
                # One partition of the refined road. Share attributes and
                # replace old hovering strips with the recessed triangles.
                joins=scene['meshes'][g['nodes'][2979]['mesh']]
                joins['primitives']=[dict(attributes=replacement['attributes'],indices=write(extras[l].ravel()),material=142 if l==1 else pr['material']) for l in (1,2,3)]
            report.append([i,key,len(f),len(out[-1])])
            if len(f)>15000 or key in ('Court tar','Seal'):
                print(i,key,len(f),'->',len(out[-1]),round(stream.tell()/1048576,1),'MiB',flush=True)
            del a,f,out
        mesh['primitives']=new
    stream.close()
    assert extras and len(extras)==3
    scene['buffers'][0]['byteLength']=start+(folder/'extension.bin').stat().st_size
    (folder/'block.gltf').write_text(json.dumps(scene,separators=(',',':')))
    (folder/'district.json').write_text(json.dumps(dict(source=src,offset=start,materials=materials,changes=report,joins=[len(extras[k]) for k in [1,2,3]]),indent=2))
    print('Complete',len(report),scene['buffers'][0]['byteLength'])
if __name__=='__main__':build()
