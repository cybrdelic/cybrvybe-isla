"""Geometry, conservation and exposure checks on the exported asset."""
from course_flow import *
from course_bonds import grid,cycles
from scipy.spatial import ConvexHull
from mineral_hull import facets
from fracture_uv import metric
def independent():
    # Constant film over flat ground with an impermeable interior test.
    # Analytical total equals water remaining plus infiltration and discharge.
    def run(slope):
        level=np.tile(np.linspace(0.,slope,53),(53,1))
        valid=np.ones_like(level,bool);valid[[0,-1]]=False;valid[:,[0,-1]]=False
        film=valid*.004;bed=np.zeros((3,*level.shape))
        bed[:,26,26]=.001
        zeros=np.zeros_like(level)
        intake,discharge,outflow,_=transport(level,valid,film,bed,zeros,zeros,.1,12)
        assert abs(bed.sum()+outflow-.003)<1.e-10
        assert abs(intake.sum()+discharge+film.sum()-valid.sum()*.004)<1.e-8
        return ((bed*np.arange(53)[None,None,:]).sum((1,2))/.001).tolist()
    flat=run(0);inclined=run(.32)
    assert np.allclose(flat,26) and inclined[0]<inclined[2]
    result=dict(flat=flat,downhill=inclined)
    # Closed-form response of two equally restrained axial nodes in series.
    pair=np.array([[0.,0.],[1.,0.]])
    def bond(limit):
        return cycles(pair,np.array([[0,1]]),np.array([[1.,0.]]),np.ones(1),np.array([.004]),np.array([limit]),np.ones(2),0.,12)
    ok,eps=bond(1.)
    assert abs(eps[0]-.004/3)<.00001 and not ok[0] and bond(.001)[0][0]
    result['axial']=eps[0]
    # Discrete point-load Green's solution versus infinite Kirchhoff plate
    # upper bound. A finite-area tyre should have smaller peak deflection.
    E=3.e9;h=.068;K=89e6;p=11000.
    point=p/(8*np.sqrt(K*E*h**3/(12*(1-.34**2))))
    result['plate']=[point]+[plate(E,h,K,p,d)[1] for d in (.04,.02)]
    assert 0<result['plate'][2]<point and abs(result['plate'][2]/result['plate'][1]-1)<.055
    cloud=np.random.default_rng(91).normal(size=(150,10,3))
    f=facets(cloud)
    ref=np.vstack([ConvexHull(c).simplices+10*i for i,c in enumerate(cloud)])
    assert set(map(tuple,np.sort(ref,1)))==set(map(tuple,np.sort(f,1)))
    result['qhull']=len(f)
    (out/'controls.json').write_text(json.dumps(result,indent=2))
    print(result)
def audit():
    m=json.loads((out/'course.gltf').read_text());buf=np.memmap(out/'course.bin',dtype='u1',mode='r')
    def view(k):
        acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
        return np.frombuffer(buf,'I' if acc['type']=='SCALAR' else 'f',count=v['byteLength']//4,offset=v['byteOffset']).reshape(acc['count'],-1)
    results={}
    assert m['buffers'][0]['byteLength']==len(buf)
    for p in m['meshes'][0]['primitives']:
        tag=p['extras']['source']+'-'+str(p['material'])
        f=view(p['indices']).reshape(-1,3);att=p['attributes']
        pos=view(att['POSITION']);uv=view(att['TEXCOORD_0']);norm=view(att['NORMAL'])
        assert f.max()<len(pos)
        if p['material']!=1:continue
        errs=[];small=0;neg=0;size=0.;errorArea=0.
        for ff in np.array_split(f,1+len(f)//67000):
            tri=pos[ff].astype(float)
            nn,sm,bg=metric(tri,uv[ff].astype(float)*.98304)
            area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)*.5
            bad=(sm<.96)|(bg>1.04)
            small+=int(bad.sum());neg+=int((nn[:,1]<0).sum());size+=area.sum();errorArea+=area[bad].sum()
            errs.append(np.maximum(abs(sm-1),abs(bg-1)))
        results[tag]=dict(faces=len(f),reentrant=neg,scaleError=np.percentile(np.concatenate(errs),[50,99,100]).tolist(),over4percent=small,area=size,badArea=errorArea)
        print(tag,results[tag])
    (out/'walls.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':independent();audit()
