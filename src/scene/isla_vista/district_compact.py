"""Give each repair draw its own indexed range rather than fetching every road vertex."""
from front_install import lab,read
import json,numpy as np
work=lab/'district'
def pack():
    g=read(work,'block.gltf');ref=read(work,'district.json')
    if ref.get('compact'):return
    offset=ref['offset']
    orig=work/'extension.bin'
    node=next(n for n in g['nodes'] if n['name']=='G | Asphalt joints')
    def read_array(k):
        acc=g['accessors'][k];v=g['bufferViews'][acc['bufferView']]
        start=v['byteOffset']-offset
        assert start>=0
        return np.fromfile(orig,dtype='I' if acc['type']=='SCALAR' else 'f',offset=start,count=v['byteLength']//4).reshape(acc['count'],-1)
    def add(out,v):
        index=len(g['bufferViews'])
        ix=v.ndim==1
        buf=np.ascontiguousarray(v,'I' if ix else 'f')
        g['bufferViews'].append(dict(buffer=0,byteOffset=offset+out.tell(),byteLength=buf.nbytes,target=34963 if ix else 34962))
        attr=dict(bufferView=index,count=len(v),componentType=5125 if ix else 5126,type='SCALAR' if ix else 'VEC'+str(v.shape[1]))
        if not ix:attr.update(min=v.min(0).tolist(),max=v.max(0).tolist())
        g['accessors'].append(attr);buf.tofile(out)
        return len(g['accessors'])-1
    with orig.open('ab') as out:
        for pr in g['meshes'][node['mesh']]['primitives']:
            ids,local=np.unique(read_array(pr['indices']).ravel(),return_inverse=True)
            pr['indices']=add(out,local)
            pr['attributes']={k:add(out,read_array(v)[ids]) for k,v in pr['attributes'].items()}
            print('compact joint group',len(ids))
    g['buffers'][0]['byteLength']=offset+orig.stat().st_size
    ref['compact']=True
    (work/'block.gltf').write_text(json.dumps(g,separators=(',',':')))
    (work/'district.json').write_text(json.dumps(ref,indent=2))
if __name__=='__main__':pack()
