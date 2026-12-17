"""Append corrected road attributes. Preserve the installed pack and the repair interface."""
from wheel_paths import refit,pressure,axes,local,np
from district_wear import vehicle
from front_install import stage,live,manifest,read,digest,lab,ROOT,exclusive
from road_survey import get
from pavement_restore import publish
from ready_pour import remaining
import time,json,sys,shutil
work=lab/'road-restore'/'paths'
def adjust(node,p,col):
    # The outer road already had a different vehicle field. Subtract its
    # earlier contribution before continuing the new passes past the joint.
    c=col.copy()
    for lo in range(0,len(p),90000):
        sl=slice(lo,lo+90000)
        x,y,z=p[sl].astype(float).T
        u=(x+.17665*z-79.73)/1.01549
        v=(z-.17665*x-9.77)/1.01549
        s,d,_=axes(local(node,p[sl]))
        delta=.069*vehicle(u,v)-.09*pressure(s,d)
        c[sl]=np.clip(c[sl]*(1+delta[:,None]/.81),.01,1.)
    return c
def build():
    g,r=get(stage)
    receipt=read(work.parent,'wear.json')
    assert digest(stage/'block.gltf')==receipt['scene']==digest(live/'block.gltf')
    assert shutil.disk_usage(work).free>480*1024**2
    earlier=read(work.parent/'wear'/'desktop','block.gltf')
    offset=g['buffers'][0]['byteLength']
    result=dict(scene=receipt['scene'],offset=offset,changed=[])
    with (work/'tones.bin').open('wb') as out:
        def write(a):
            v=np.ascontiguousarray(a,'<f4')
            assert np.isfinite(v).all()
            vi=len(g['bufferViews'])
            g['bufferViews'].append(dict(buffer=0,byteOffset=offset+out.tell(),byteLength=v.nbytes,target=34962))
            g['accessors'].append(dict(bufferView=vi,componentType=5126,type='VEC3',count=len(v),min=v.min(0).tolist(),max=v.max(0).tolist()))
            v.tofile(out)
            return len(g['accessors'])-1
        for node in g['nodes']:
            if node['name'] not in ('G | Running surface','G | Asphalt joints'):continue
            mesh=node['mesh']
            for j,pr in enumerate(g['meshes'][mesh]['primitives']):
                name=g['materials'][pr['material']]['name']
                if name not in ('6570 asphalt','Chip seal'):continue
                a=pr['attributes']
                prev=earlier['meshes'][mesh]['primitives'][j]['attributes']
                p,n,c=[r(prev[k]).reshape(-1,3) for k in ('POSITION','NORMAL','COLOR_0')]
                if name=='6570 asphalt':
                    f=r(pr['indices']).reshape(-1,3)
                    pos,norm,col=refit(node,p,n,c,f)
                    diff=pos[:,1]-p[:,1]
                    result['heightMM']=[float(t*1000) for t in (diff.min(),diff.max())]
                    assert np.all(np.linalg.norm(norm,axis=1)>.9)
                    a.update(POSITION=write(pos),NORMAL=write(norm),COLOR_0=write(col))
                else:
                    a.update(COLOR_0=write(adjust(node,p,c)))
                result['changed'].append([mesh,j,name,len(p)])
                print(result['changed'][-1],flush=True)
        g['buffers'][0]['byteLength']=offset+out.tell()
    assert len(result['changed'])==4
    info=read(stage,'export.json')
    info.update(bytes=g['buffers'][0]['byteLength'])
    for k,obj in [('block.gltf',g),('export.json',info),('response.json',result)]:
        (work/k).write_text(json.dumps(obj,separators=(',',':')))
    shutil.copyfile(stage/'finishes.json',work/'finishes.json')
    print(result,flush=True)
if __name__=='__main__':
    if '--publish' in sys.argv:
        while remaining()<7.3:time.sleep(4)
        with exclusive(ROOT/'build-fast/publish-assets.lock'):publish(work)
    else:build()
