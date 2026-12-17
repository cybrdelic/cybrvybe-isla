"""Cross-check the exported surface independently of the fracture solver."""
from pathlib import Path
import numpy as np,json
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,map_coordinates
import time
root=Path(__file__).resolve().parents[4]/'renders/6570/growth/pavement-lab'
def rgb(path):return np.array(Image.open(path),dtype='f')/127.5-1
def normals():
    H=np.load(root.parent/'asphalt/mm.npy').astype('f')
    low=gaussian_filter(H,2.28,mode='wrap')
    def slope(q):
        return np.stack([.5*(np.roll(q,-1,i)-np.roll(q,1,i))*(2048/1000) for i in [1,0]],axis=2)
    # The reconstructed horizontal and vertical slopes should reproduce
    # the mix height, within 8-bit normal encoding and filtering tolerances.
    n=rgb(root/'grain-normal.png')
    target=slope(H)
    full=rgb(root.parent/'assets/isla_vista/maps/asphalt-normal.png')
    before=-full[::-1,:,:2]/full[::-1,:,2:3]
    rebuilt=slope(low)+n[:,:,:2]*np.array([-1.,1.])/n[:,:,2:3]
    corr=lambda a:[round(float(np.corrcoef(a[:,:,i].ravel(),target[:,:,i].ravel())[0,1]),6) for i in range(2)]
    result=dict(before=corr(before),recombined=corr(rebuilt))
    assert min(result['recombined'])>.999
    return result
def run():
    rec={'normalRegistration':normals(),'frames':[]}
    rest=np.load(root/'rest.npz')
    f=rest['f'];p=rest['p'];area=rest['area']
    xy=f[:,0].astype('i8')*len(p)+f[:,1].astype('i8')
    # The images carry one copy of top or floor per plan triangle.
    def keys(a):return a[:,0].astype('i8')*len(p)+a[:,1].astype('i8')
    ordered=np.argsort(xy);assert np.all(np.diff(xy[ordered])>0)
    mask=(abs(p[:,0])<1.33)&(p[:,1]<-.06)&(p[:,1]>-2.13)
    use=mask[f].all(1);ref=area[use].sum()
    zero=np.load(root/'0-mix.npz')['p'][:,2].astype(float)
    prev=None
    for i in range(6):
        tag=f'graded{i}' if i>=3 else str(i)
        z=np.load(root/f'{tag}-mix.npz')
        a=z['p'];q=z['f']
        assert np.array_equal(a[:,:2],p)
        assert np.array_equal(z['uv'],rest['u'])
        inds=ordered[np.searchsorted(xy[ordered],keys(q))]
        assert np.array_equal(f[inds],q)
        alive=np.zeros(len(f),bool);alive[inds]=True
        height=a[f,2].mean(1)
        if not alive.all():
            floor=np.load(root/f'{tag}-bed.npz');bottom=floor['p']
            assert np.array_equal(bottom[:,:2],p)
            assert np.array_equal(f[~alive],floor['f'])
            shared=np.intersect1d(q,floor['f'])
            assert np.min(a[shared,2]-bottom[shared,2])>.00599
            height[~alive]=bottom[f[~alive],2].mean(1)
            walls=np.load(root/f'{tag}-walls.npz')
            verts=walls['p'].reshape(10,-1,3)
            assert (np.diff(verts[:,:,2],axis=0)<0).all()
            assert np.isfinite(walls['uv']).all()
        info=json.loads((root/(f'{tag}.json' if i>=3 else f'surface-{i}.json')).read_text())
        assert abs(float(area[use&~alive].sum()/ref)-info['opened'])<1e-6
        delta=zero[f].mean(1)-height
        result=dict(stage=i+1,passBlocks=info['step'],opened_pct=round(info['opened']*100,3),released_pct=round(info['released']*100,3),lowered10_pct=round(100*float(area[use&(delta>.01)].sum()/ref),3),reclosed_pct=0 if prev is None else round(100*float(area[use&~prev&alive].sum()/ref),5),chips=info['clasts'])
        rec['frames'].append(result)
        prev=alive
        print(result,flush=True)
    rec['testArea']=float(ref)
    rec['controls']={}
    for name in ['cycle','no-load','no-release','dry','second','resolution']:
        data=json.loads((root/f'{name}.json').read_text())
        rec['controls'][name]={**data['history'][-1],'elapsed':round(data['seconds'],3),'solver':data['solverError']}
    print(rec['normalRegistration'],rec['controls'])
    (root/'audit.json').write_text(json.dumps(rec,indent=2))
if __name__=='__main__':run()
