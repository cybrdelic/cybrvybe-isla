"""Break up only the four original bands. Keep the graded course and every repair."""
import numpy as np
from tooling import field
def soften_tracks(s,d,color):
    # Preserve the previous centreline. Independent histories are smooth in
    # longitudinal distance so a single tyre never jumps to another lane.
    out=color.copy()
    for start in range(0,len(s),125000):
        sl=slice(start,start+125000)
        a,b=s[sl],d[sl]
        wander=field(a,b,1.82,2.6,6578)*.054
        delta=np.zeros_like(a)
        for i,y in enumerate((1.81,3.37,4.36,5.92)):
            dist=b-y+wander
            near=np.abs(dist)<.82
            u=a[near];v=dist[near]
            def history(span,k):
                return np.tanh(field(u,np.zeros_like(u),span,3.,401+i*73+k))
            offset=.061*history(2.95,1)+.014*history(.84,2)
            width=.27+.036*history(1.92,3)
            imprint=.905+.26*history(1.61,4)+.11*history(.56,5)
            old=np.exp(-np.square(v/.27))
            new=imprint*np.exp(-np.square((v-offset)/width))
            delta[near]+=.09*(old-new)
        # Taper at both ends, and preserve dark fracture interiors.
        fade=np.clip(np.minimum(a-.4,23.62-a)/.97,0,1)
        fade*=np.clip((color[sl,1]-.24)/.29,0,1)
        amount=np.clip(delta*fade,-.034,.034)
        out[sl]=np.clip(color[sl]+amount[:,None],.025,1)
    return out
def apply():
    import json,sys,time,shutil
    from front_install import lab,stage,ROOT,read,digest,exclusive
    from pavement_restore import publish
    from ready_pour import remaining
    from road_survey import axes,local,get,basepath
    work=lab/'road-restore'/'wear'
    work.mkdir(exist_ok=True)
    g,r=get(stage)
    ref=read(work.parent,'restored.json')
    assert digest(stage/'block.gltf')==ref['scene']
    n=next(v for v in g['nodes'] if v['name']=='G | Running surface')
    pr,=[p for p in g['meshes'][n['mesh']]['primitives'] if g['materials'][p['material']]['name']=='6570 asphalt']
    attr=pr['attributes'];pos=r(attr['POSITION']).reshape(-1,3)
    s,d,_=axes(local(n,pos))
    old=r(attr['COLOR_0']).reshape(-1,3)
    new=soften_tracks(s,d,old)
    # Preserve shared vertices at every patch lip.
    faces=np.load(basepath/'surface.npz')['faces']
    repair=np.load(basepath/'repairs.npy')
    assert np.array_equal(faces[~repair].ravel(),r(pr['indices']))
    border=faces[repair].ravel()
    new[border]=old[border]
    assert np.isfinite(new).all() and np.array_equal(new[border],old[border])
    delta=np.max(abs(new-old),axis=1)
    assert delta.max()<=.034001 and 0<delta.mean()<.012
    assert not delta[(d<.75)|(d>7.05)].any()
    off=g['buffers'][0]['byteLength']
    new.astype('<f4').tofile(work/'tones.bin')
    vi=len(g['bufferViews'])
    g['bufferViews'].append(dict(buffer=0,byteOffset=off,byteLength=new.nbytes,target=34962))
    attr['COLOR_0']=len(g['accessors'])
    g['accessors'].append(dict(bufferView=vi,componentType=5126,type='VEC3',count=len(new),min=new.min(0).tolist(),max=new.max(0).tolist()))
    g['buffers'][0]['byteLength']=off+new.nbytes
    info=read(stage,'export.json')
    info.update(bytes=off+new.nbytes)
    result=dict(scene=ref['scene'],offset=off,maxChange=float(delta.max()),meanAbsolute=float(delta.mean()),changed=int((delta>.001).sum()))
    for k,obj in [('block.gltf',g),('export.json',info),('response.json',result)]:
        (work/k).write_text(json.dumps(obj,separators=(',',':')))
    shutil.copyfile(stage/'finishes.json',work/'finishes.json')
    print(result,flush=True)
    if '--publish' in sys.argv:
        while remaining()<7.3:time.sleep(3)
        with exclusive(ROOT/'build-fast/publish-assets.lock'):publish(work)
if __name__=='__main__':apply()
