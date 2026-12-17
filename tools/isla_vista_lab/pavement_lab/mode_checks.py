"""Independent geometry checks and compact overhead diagnostics."""
from distress_modes import *
from PIL import Image,ImageDraw,ImageFont
def check():
    src=dict(np.load(base));data=prepare(6570)
    p=src['p'];x,y,z=p.T;f=src['f']
    a,b,c=p[f,:2].astype(float).transpose(1,0,2)
    area=np.abs((b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0]))*.5
    weight=np.bincount(f.ravel(),weights=np.repeat(area/3,3),minlength=len(p))
    fixed=(y>=0)|(abs(x)>1.87)|(y< -2.75)
    floor=z<-.033
    records={}
    prev=0
    for k in ['original',*names,'light','mixed','heavy','other']:
        fields=data if k!='other' else prepare(6598)
        m=evaluate(src,fields,preset(k))
        delta=(m['p'][:,2]-z).astype(float)
        if k=='original':assert all(np.array_equal(m[a],src[a]) for a in ('p','f','rgb','uv'))
        assert np.isfinite(m['rgb']).all() and np.isfinite(delta).all()
        assert np.array_equal(p[:,:2],m['p'][:,:2])
        assert np.array_equal(f,m['f']) and np.array_equal(src['uv'],m['uv'])
        assert not np.any(delta[fixed])
        assert np.max(abs(delta[floor]),initial=0)<.001
        if k in ('light','mixed','heavy'):
            # Positive rut shoulders may displace upward between load states,
            # bounded by their independently evaluated incremental contribution.
            dt={'light':.34,'mixed':.33,'heavy':.33}[k]
            assert np.max(delta-prev-.62*dt*np.maximum(fields['rut'][0],0))<1e-7
            prev=delta
        # Compare independent vertex quadrature and integrated prisms.
        volume=float((area*delta[f].mean(1)).sum())
        assert abs(volume-np.sum(weight*delta))<1e-9
        records[k]=dict(min_mm=round(delta.min()*1000,3),max_mm=round(delta.max()*1000,3),area_2mm=float(area[np.abs(delta[f].mean(1))>.002].sum()),volume_L=volume*1000,oldBedMax_mm=1000*float(np.abs(delta[floor]).max()),hash=hashlib.sha256(delta.tobytes()).hexdigest()[:12])
        print(k,records[k]['min_mm'],records[k]['max_mm'],round(records[k]['area_2mm'],4),flush=True)
    assert len(set(r['hash'] for r in records.values()))==len(records)
    for v in (-.01,1.1,float('nan')):
        try:evaluate(src,data,{'joint':v})
        except ValueError:pass
        else:raise AssertionError(v)
    both=evaluate(src,data,{'heave':1,'potholes':1})['p'][:,2]
    assert (both-z).max()>.03 and (both-z).min()<-.03
    runs=[]
    for i in range(5):
        t=time.perf_counter()
        evaluate(src,data,preset('heavy'));runs.append(round((time.perf_counter()-t)*1000,2))
    print('ms',runs)
    record=dict(frames=records,fixed=int(fixed.sum()),originalFloor=int(floor.sum()),warmupAndMs=runs,faces=len(f),vertices=len(p))
    (out/'verified.json').write_text(json.dumps(record,indent=2))
if __name__=='__main__':check()
