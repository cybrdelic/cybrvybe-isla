"""Vertical section test with the same world probes before and after export."""
from profile6570 import *
from growth import lab
def check(folder):
    g,read=get(folder)
    assert g['buffers'][0]['byteLength']==(folder/'block.bin').stat().st_size
    def at(x):
        curb=-8.579-.17665*x;wall=-6.331-.11817*x
        return np.linspace(curb+.021,wall-.011,143)
    lines=[(x,at(x)) for x in [1.85,3.42,5.72,7.04,8.56,11.04,13.72,15.12,17.38,20.28]]
    levels=[[[]for _ in y]for x,y in lines]
    for node in g['nodes']:
        if node['name'] not in ['G | Tooled panels','G | Tooled perimeter','G | Paving edge returns','6570 / custom masonry.002','G | Driveway entries','G | Cast walks','G | Rolled gutter and returns']:continue
        for pr in g['meshes'][node['mesh']]['primitives']:
            p=local(node,read(pr['attributes']['POSITION']));f=read(pr['indices']).reshape(-1,3)
            assert f.max()<len(p) and np.isfinite(p).all()
            a,b,c=p[f].transpose(1,0,2);b=b-a;c=c-a
            det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
            mask=(abs(det)>1e-11)&(a[:,1]>-14)&(a[:,1]< -4)&(a[:,2]>-.351)
            a,b,c,det=a[mask],b[mask],c[mask],det[mask]
            lo=np.minimum(np.minimum(b[:,0],c[:,0]),0)+a[:,0]
            hi=np.maximum(np.maximum(b[:,0],c[:,0]),0)+a[:,0]
            for i,(x,ys) in enumerate(lines):
                sl=(lo<=x)&(hi>=x)
                dx=x-a[sl,0,None];dy=ys[None]-a[sl,1,None]
                u=(dx*c[sl,1,None]-dy*c[sl,0,None])/det[sl,None]
                v=(dy*b[sl,0,None]-dx*b[sl,1,None])/det[sl,None]
                z=a[sl,2,None]+u*b[sl,2,None]+v*c[sl,2,None]
                for r,j in zip(*np.where((u>=0)&(v>=0)&(u+v<=1)&(z>-.351))):levels[i][j].append(z[r,j])
    return [dict(x=x,empty=sum(not v for v in row),ranges=[(int(v[0]),int(v[-1])) for v in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1) if len(v)],layered=int(sum(bool(v) and max(v)-min(v)>.002 for v in row))) for (x,_),row in zip(lines,levels) for ids in [np.flatnonzero([not v for v in row])]]
if __name__=='__main__':
    results={}
    from front_install import live
    for name,d in [('before',source),('after',live if '--installed' in sys.argv else lab/'assets/isla_vista')]:
        a=check(d);results[name]=a
        print(name,sum(v['empty']for v in a),sum(v['layered']for v in a),flush=True)
    print([(r['x'],r['ranges'][:4]) for r in results['after']])
    (lab/'frontage/sections.json').write_text(json.dumps(results,indent=2))
