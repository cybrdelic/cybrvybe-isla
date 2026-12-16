"""Extract the actual indexed surface in each lens footprint for CPU checks."""
from network_wear import *
dest=dest if (dest/'block.bin').exists() else stage
views=json.loads((work/'detail/severe/receipt.json').read_text())['views']
def crop(folder,run):
    m,r=get(folder)
    jobs={}
    for key,span in [('Lip',1.7),('Outer',1.98),('Band',7.1)]:
        q=list(map(float,views[key].replace(',',' ').split()))
        jobs[key]=dict(span=span,camera=q,objects=[])
    for i,j in roads+[(2973,3),(2973,4)]:
        pr=parts(m,i)[j]
        x=r(pr['attributes']['POSITION']).reshape(-1,3)
        f=r(pr['indices']).reshape(-1,3)
        for key,job in jobs.items():
            c=job['camera'];span=job['span']
            keep=(abs(x[:,0]-c[3])<span)&(abs(x[:,2]-c[5])<span)
            if not keep.any():continue
            ix=f[keep[f].any(1)]
            if not len(ix):continue
            ids,inv=np.unique(ix,return_inverse=True)
            def attr(k,n):return r(pr['attributes'][k]).reshape(-1,n)[ids]
            def change(v):return np.ascontiguousarray(v[:,[0,2,1]]*np.array([1,-1,1],'f'))
            name=f'{run}-{key}-{i}-{j}.npz'
            np.savez(out/name,p=change(x[ids]),f=inv.reshape(-1,3).astype('i'),uv=attr('TEXCOORD_0',2),rgb=attr('COLOR_0',3),n=change(attr('NORMAL',3)))
            job['objects'].append([name,pr['material']])
    (out/(run+'.json')).write_text(json.dumps(jobs,indent=2))
if __name__=='__main__':
    for folder,run in [(src,'study'),(dest,'network')]:
        if 'final' in sys.argv and run!='network':continue
        crop(folder,run)
        print('Extracted',run,flush=True)
