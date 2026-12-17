"""Stage CPU A/B fleet. Preserve node pivots, authored normals and material order."""
from fix_rav4_dpillar import *
from collections import Counter
def transfer(d,b,src,blob,q):
    def copy(i):
        ac=src['accessors'][i].copy()
        v=src['bufferViews'][ac['bufferView']];j=v.get('byteOffset',0)
        ac['bufferView']=view(d,b,blob[j:j+v['byteLength']])
        if 'byteStride' in v:d['bufferViews'][-1]['byteStride']=v['byteStride']
        d['accessors'].append(ac);return len(d['accessors'])-1
    return dict(q,indices=copy(q['indices']),attributes={k:copy(i) for k,i in q['attributes'].items()})
def compact(d,b):
    # Remove superseded buffer ranges without changing any referenced vertex bytes.
    packed=bytearray();acc=[];views=[]
    def relocate(o,key):
        v=d['bufferViews'][o[key]].copy()
        j=v.get('byteOffset',0);packed.extend(bytes(-len(packed)%4))
        v['byteOffset']=len(packed);packed.extend(b[j:j+v['byteLength']])
        o[key]=len(views);views.append(v)
    for im in d.get('images',[]):relocate(im,'bufferView')
    def ac(i):
        a=d['accessors'][i].copy();relocate(a,'bufferView');acc.append(a);return len(acc)-1
    for m in d['meshes']:
        for q in m['primitives']:
            q['indices']=ac(q['indices']);q['attributes']={k:ac(i) for k,i in q['attributes'].items()}
    assert not d.get('skins') and not d.get('animations')
    d.update(accessors=acc,bufferViews=views)
    return packed
def stage(path):
    d,blob=read(path);b=bytearray(blob)
    ground=float(trimesh.load_scene(path,process=False).bounds[0,1])
    roots=[]
    for i in d['scenes'][0]['nodes']:
        root=d['nodes'][i]
        roots.extend(root['children'] if root.get('name')=='world' and 'mesh' not in root else [i])
    for index in roots:
        root=d['nodes'][index]
        if 'matrix' in root:root['matrix'][13]-=ground
        else:root.setdefault('translation',[0,0,0])[1]-=ground
    d['asset']['extras']=dict(groundCorrection=-ground)
    live,buf=read(BASE/'vehicles'/path.name)
    assert [i['name'] for i in live['materials']]==[i['name'] for i in d['materials']]
    if path.name.startswith('rav'):
        q=live['meshes'][202]['primitives'][0]
        d['meshes'][202]['primitives'][0]=transfer(d,b,live,buf,q)
    projected=0
    for m in d['meshes']:
        for q in m['primitives']:
            a=q['attributes']
            if 'TEXCOORD_0' not in a:
                # Non-textured paint/trim only. Continuous oblique tooling coordinates.
                p=arr(d,b,a['POSITION']).astype(float)
                uv=p@V([[.84,-.21],[.27,.95],[-.49,.37]])
                uv=(uv-uv.min(0))/max(1e-8,np.ptp(uv,0).max())
                a['TEXCOORD_0']=add(d,b,uv);projected+=1
    path=BASE/'vehicles_v6'/path.name
    save(path,d,compact(d,b))
    return projected
def verify(path,projected):
    d,b=read(path);scene=trimesh.load_scene(path,process=False)
    doc=pygltflib.GLTF2().load(str(path))
    live,buf=read(BASE/'vehicles'/path.name);images=[]
    for im in d.get('images',[]):
        v=d['bufferViews'][im['bufferView']];j=v.get('byteOffset',0);l=v['byteLength']
        pic=Image.open(io.BytesIO(b[j:j+l]));pic.load()
        images.append([*pic.size,l])
    report=dict(fileBytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
         textureBytes=sum(t[2] for t in images),images=images,projectedUVParts=projected,
         source='vehicles_opt',materials=[m['name'] for m in d['materials']],trimeshAabb=scene.bounds.tolist())
    stats=Counter();ff=[];pp=[];nn=[];off=0;sample=[]
    assert len(d['meshes'])==len(live['meshes'])
    for node in d['nodes']:
        if 'mesh' not in node:continue
        tf=V(node.get('matrix',np.eye(4))).reshape(4,4).T.copy();tf[:3,3]+=node.get('translation',[0,0,0])
        i=node['mesh'];m=d['meshes'][i]
        for k,q in enumerate(m['primitives']):
            old=live['meshes'][i]['primitives'][k]
            assert old['material']==q['material']
            p,n,uv=[arr(d,b,q['attributes'][key]).astype(float) for key in ('POSITION','NORMAL','TEXCOORD_0')]
            f=arr(d,b,q['indices']).reshape(-1,3).astype(int)
            assert np.isfinite(np.column_stack([p,n,uv])).all() and f.max()<len(p) and np.abs(np.linalg.norm(n,axis=1)-1).max()<1e-4
            a,u,v=p[f].transpose(1,0,2);area=np.linalg.norm(np.cross(u-a,v-a),axis=1)
            _,ix=np.unique(p,axis=0,return_inverse=True);w=ix.ravel()[f]
            _,cnt=np.unique(np.sort(np.stack([w,np.roll(w,1,1)],2).reshape(-1,2),1),axis=0,return_counts=True)
            stats.update(triangles=len(f),zeroArea=int((area==0).sum()),openEdges=int((cnt==1).sum()),overusedEdges=int((cnt>2).sum()),parts=1)
            pp.append(p@tf[:3,:3].T+tf[:3,3]);nn.append(n@tf[:3,:3].T)
            ff.append(f+off);off+=len(p)
            if len(f)>1000 and any(s in d['materials'][q['material']]['name'] for s in ['paint','mica']):
                src=arr(live,buf,old['attributes']['POSITION']).astype(float)
                pts=src[::max(len(src)//1536,1)]
                surface=trimesh.Trimesh(p,f,process=False)
                closest,dist,ids=trimesh.proximity.closest_point(surface,pts)
                err=dist*1000
                sample.append(dict(mesh=i,primitive=k,samples=len(pts),sampleDistanceMM_P50_P95_Max=np.percentile(err,[50,95,100]).tolist()))
    assert abs(scene.bounds[0,1])<1e-6 and stats['zeroArea']==0
    assert stats['triangles']==sum(len(g.faces) for g in scene.geometry.values())
    report['rootDeltaY']=d['asset']['extras']['groundCorrection'];report.update(stats);report['paintComparison']=sample
    p,n,f=np.vstack(pp),np.vstack(nn),np.vstack(ff)
    sheet=Image.new('RGB',(1440,1100))
    for j,angle in enumerate(((1,.17,-.6),(-1,.3,.65),(0,1,0))):
        sheet.paste(plate(p,n,f,np.ones_like(n)*.57,angle,720,550),(j%2*720,j//2*550))
    sheet.paste(cut(p,f,0,.017,720,550),(720,550));sheet.save(QA/(path.stem+'.jpg'),quality=94)
    print(path.name,stats,scene.bounds[0],flush=True)
    return report
if __name__=='__main__':
    main()
    results={}
    for path in sorted((BASE/'vehicles_opt').glob('*rt.glb')):
        dest=BASE/'vehicles_v6'/path.name
        projected=stage(dest if path.name.startswith('rav') else path)
        results[path.name]=verify(dest,projected)
        (QA/'fleet.json').write_text(json.dumps(results,indent=2))
    compare([read(BASE/'vehicles/rav4_47_rt.glb'),read(BASE/'vehicles_v6/rav4_47_rt.glb')])
    assert len(results)==4 and sum(r['triangles'] for r in results.values())<=650000


