"""Offline removal tests. No production writes. Check the unmodified control against the saved fields."""
import numpy as np,inspect,json,time
import pavement_life as life
from pathlib import Path
from scipy.ndimage import map_coordinates
from PIL import Image,ImageDraw,ImageFont
from pavement_gallery import font
from tempfile import TemporaryDirectory
root=life.out
out=root/'diagnosis';out.mkdir(exist_ok=True)
def measure():
    z=np.load(root/'step-0.npz')
    p=z['p'];s=p[:,0]+life.cx;d=-p[:,1]
    f=z['f'];f=f[((abs(s-life.cx)<1.33)&(d>.06)&(d<2.13))[f].all(1)]
    u,v,w=p[f,:2].transpose(1,0,2)
    v-=u;w-=u
    area=(v[:,0]*w[:,1]-v[:,1]*w[:,0])*.5
    fs=np.unique(f);f=np.searchsorted(fs,f)
    coords=np.array([d[fs]/life.pitch,(s[fs]-life.left)/life.pitch])
    def read(field):
        return map_coordinates(field,coords,order=1,mode='nearest')[f].mean(1)
    def trial(case,edits):
        with TemporaryDirectory(dir=out) as scratch:
            folder=Path(scratch)
            ns=dict(vars(life),out=folder)
            src=inspect.getsource(life.damage)
            # Run an isolated version of exactly the generator used for the images.
            for old,new in edits:
                assert src.count(old)==1
                src=src.replace(old,new)
            src=src.replace("np.savez(out/f'field-{level}.npz',height=height-loss,albedo=tone,exposed=exposed,loss=loss)","save(level,dict(height=height-loss,albedo=tone,exposed=exposed,loss=loss),release,loads,stress)")
            ns['print']=lambda *a,**k:None
            ns['save']=lambda *args:save(*args)
            exec(src,ns)
            exec(inspect.getsource(life.collapse),ns)
            results=[]
            def save(level,field,release,loads,stress):
                if case=='control':
                    z=np.load(root/f'field-{level}.npz')
                    for name,x in field.items():assert np.array_equal(z[name],x),name
                if level==3:np.savez(folder/'field-3.npz',loss=field['loss'])
                if level<3:return
                result=ns['collapse'](level,field)
                val=read(result['loss'])
                if case=='control':
                    ref=json.loads((root/f'step-{level}.json').read_text())
                    assert abs(float(area[val>.01].sum())-ref['damaged'])<1e-5
                results.append(dict(stage=level+1,releaseCount=int(release.sum()),above10=round(100*float(area[val>.01].sum()/area.sum()),4),above40=round(100*float(area[val>.04].sum()/area.sum()),4),max_mm=round(1000*float(val.max()),2)))
                if level==5:
                    y,x=np.mgrid[.06:2.13:.004,-1.33:1.33:.004]
                    grid=map_coordinates(result['loss'],[y/life.pitch,(x+life.cx-life.left)/life.pitch],order=1)
                    np.save(out/(case+'.npy'),grid)
            start=time.perf_counter()
            ns['damage']()
            print(case,results[-1],round(time.perf_counter()-start,1),flush=True)
            (out/(case+'.json')).write_text(json.dumps(results,indent=2))
    hot=('stress=fatigue+', 'stress=0*fatigue+')
    off=("loads=wheel(s,d).astype('f')","loads=np.zeros_like(s)")
    locked=('released=(release.', 'release[:]=False\n        released=(release.')
    dry=('wet=texture(.057)','wet=texture(.057)*0')
    for name,edits in [('control',[]),('no_traffic',[off]),('no_centers',[hot]),('locked',[locked]),('neither',[off,hot]),('no_wet',[dry])]:
        trial(name,edits)
if __name__=='__main__':measure()
