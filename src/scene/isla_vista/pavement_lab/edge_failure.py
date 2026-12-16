"""Alternate high-loss road for the existing Del Playa study. All units metres.
The old mesh is immutable. Subdivide shared edges before displacement. Protect
gutter, independent repairs, caps, and old exposed bed. Quiet runs stay intact.
"""
from avenue_mesh import *
from scipy.spatial import cKDTree
from avenue_shots import views
import avenue_shots as shots
import subprocess,os
variant=os.environ.get('DP_MODEL','breaks')
assert variant in ('edge','breaks','strata')
if variant=='strata':import strata
out=work/variant
dest=out/'district/assets/isla_vista'
# longitudinal centre, opposite edge, affected length, reach, severity, migration
# Distinct drainage reaches and outer wheel path breakup, interrupted by sound runs.
zones=[
 (-129,1,14,2.3,1.00,.31),(-111,0,7,1.17,.77,.04),
 (-87,1,11,1.98,.99,.25),(-60,1,8.2,1.4,.91,.08),
 (-44,1,13,2.25,1.03,.17),(-32,0,9,1.31,.90,.05),
 (-14,0,10.5,2.36,.96,.44),(9,0,7.6,1.27,.73,.08),
 (16,0,9.6,2.38,1.07,.17),(42,0,12.5,2.1,1.03,.14),
 (65,1,9.6,1.65,.91,.08),(81,0,10.3,2.4,.88,.63),
 (107,0,12.8,2.72,1.02,.36),(127,1,7,1.09,.8,.1),
 (141,1,11,2.25,1.04,.15),(158,0,6.5,1.36,.84,.06),
 (176,1,13.9,2.45,1.1,.23)]
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)
def damage(j,s,d):
    """Stochastic strength, cracked plate support, abrasion and granular bed."""
    rng=np.random.default_rng(722316+j*673)
    c,side,ln,span,intensity,offset=zones[j]
    x=(s-c).astype('f');y=(width-d if side else d).astype('f')
    def field(sx,sy):
        # fixed support coordinates give identical values at shared positions
        a=rng.normal(size=(int(5/sy)+5,int((ln+2)/sx)+6)).astype('f')
        return map_coordinates(a,[1+(y+.2)/sy,1+(x+ln*.5+.5)/sx],order=3,mode='nearest')
    basin=field(1.12,.53);weak=field(.42,.22);chips=field(.092,.073)
    fines=field(.025,.022);grit=field(.012,.011)
    u=x/(ln*.5)
    footprint=smooth((1-abs(u))/.25)*smooth((span-y)/.43)*smooth((y-.036)/.076)
    # Transfer load through an irregular strip of weak base. Competing washout
    # along the concrete and fatigue further along the outside wheel line.
    trail=field(1.45,1.9)
    front=span*(.48+.113*trail+.14*basin)+offset*.48
    contact=smooth((front-y+.42+.088*weak+.036*chips)/.88)
    path=np.exp(-((y-(span*.68+.19*trail))/(.25+offset*.32))**2)
    demand=intensity*(.18+.58*contact+.34*path+.105*basin+.09*weak+.054*chips)
    demand*=smooth((1-abs(u))/.39)*smooth((span-y)/.41)
    # Coherent fragments separate along the weaknesses of a distorted, uneven
    # network. Correlate differing fragment heights with support and loading.
    N=int(ln*span*(rng.uniform(11,21) if variant=='edge' else rng.uniform(6,13)))
    pts=np.c_[rng.uniform(-ln*.5-.6,ln*.5+.6,N),rng.uniform(-.55,span+.5,N)]
    scale=rng.uniform(.68,1.12)
    p=x+.038*field(.21,.19)+.008*chips+.005*fines
    q=y+.036*field(.24,.23)+.009*field(.065,.05)+.004*grit
    tree=cKDTree(pts*[scale,1])
    ds,ids=tree.query(np.c_[p*scale,q],k=2)
    gap=(ds[:,1]-ds[:,0]).astype('f')*.5
    plate=rng.standard_normal(N).astype('f')[ids[:,0]]
    strength=smooth((demand-.29+.09*field(.33,.19))/.39)
    crack=strength*smooth((.012+.023*strength+.009*chips+.005*fines-gap)/.028)
    # Wandering longitudinal shear face joins the intermittent plate cracks.
    shear=np.abs(y-(span*.47+.18*trail+.094*weak+.031*chips+.008*fines))
    split=smooth((.058-shear+.009*chips)/.052)*smooth((demand-.22)/.27)
    crack=np.maximum(crack,split)
    loss=demand+.105*plate+.059*chips+.026*fines+.027*grit
    bed=smooth((loss-.82)/.155)
    rim=smooth((loss-.705)/.23)*(1-bed)
    sag=.023*smooth((demand-.24)/.63)
    z=-sag+strength*(.008*plate+.002*chips+.0019*fines)
    z-=crack*(.019+.015*strength)+.007*rim
    floor=-.066-.014*np.clip(basin,-1.1,1.2)+.006*chips+.005*fines+.003*grit
    z=z*(1-bed)+floor*bed
    # dark fractured binder along the lip, warm mineral base and lighter loose grit
    value=1+strength*(.055*plate+.039*chips+.04*fines)-.79*crack-.26*rim-.08*strength
    base=np.clip(1.19+.21*chips+.32*fines+.24*grit,.46,1.94)
    if variant!='edge':
        # Whole neighbouring sections wash away together. Select a connected
        # front with low-frequency support, then chip the perimeter at finer scales.
        run=field(.84,.41)
        flow=field(1.72,.69)
        retreat=(span*(.36+.15*trail+.10*flow)+.117*run+.045*chips+.014*fines)
        wet=smooth((retreat-y+.25)/.5)
        risk=.28*contact+.49*wet+.13*basin+.14*run+.11*flow+.04*weak
        risk+=.53*path+.035*chips+.027*plate+.015*grit
        risk*=intensity*smooth((1-abs(u))/.33)*smooth((span-y)/.45)
        # Gutter spalls, longitudinal unravelling, a fractured wheel path,
        # broad base exposure, and mixed failures are not equally deep.
        cutoff=[.78,.86,.63,.77,.71,.76,.84,.82,.61,.68,.88,.87,.74,.84,.65,.80,.62][j]
        depth=[.059,.03,.061,.037,.056,.042,.035,.04,.065,.051,.034,.032,.05,.04,.063,.033,.056][j]
        bed=smooth((risk-cutoff+.094)/.18)
        rim=smooth((risk-cutoff+.24)/.19)*(1-bed)
        split_weight=.67 if j in (6,10,11,12) else .45
        line=np.maximum(split,crack*split_weight)
        z=-.011*strength-.007*rim+strength*(.0038*plate+.0013*chips+.0008*fines)-.020*line
        floor=-depth*(.94+.09*np.clip(basin,-1.5,1.5))+.0022*chips+.0026*fines+.0018*grit
        z=z*(1-bed)+floor*bed
        value=1-.09*strength-.8*line-.26*rim+strength*(.049*plate+.035*chips+.021*fines)
        base=np.clip(1.38+.14*weak+.19*chips+.32*fines+.24*grit,.54,2.12)
    if variant=='strata':
        # Flatten the surviving asphalt and preserve discrete fracture steps.
        bed=smooth((risk-cutoff+.052)/.10)
        top=-.007*strength-.004*rim+strength*(.0027*plate+.0008*chips+.0005*fines)-.017*line
        floor=-depth*(.91+.065*np.clip(basin,-1.5,1.5))+.0013*chips+.0017*fines+.0009*grit
        z=top*(1-bed)+floor*bed
    tint=value[:,None]*(1-bed[:,None])+base[:,None]*bed[:,None]*np.array([1.26,1.07,.86])
    return footprint*np.clip(z,-.092,.015),footprint[:,None]*(np.clip(tint,.12,2.45)-1)
def modify(a,f,protect):
    s,d=coords(a[:,:3])
    z=np.zeros(len(a),'f')
    for j,(c,side,ln,span,force,offset) in enumerate(zones):
        ix=np.flatnonzero((abs(s-c)<ln*.5)&(d>0)&(d<width)&((width-d if side else d)<span))
        if not len(ix):continue
        h,t=damage(j,s[ix],d[ix])
        w=interp(protect,s[ix],d[ix])*smooth((a[ix,1]+.54)/.027)
        if variant!='edge':
            # At the overlap keep the deeper surface without stacking losses.
            retain=(z[ix]!=0)&(z[ix]<h*w)
            w[retain]=0
            z[ix]=np.where(retain,z[ix],h*w)
        else:z[ix]=h*w
        a[ix,8:11]*=1+t*w[:,None]
    if variant=='strata':strata.across(a,s,d,z,protect,interp,width)
    a[:,1]+=z
    assert np.isfinite(a).all() and not np.any(z[(d<=0)|(d>=width)])
    n=normal(a[:,:3].astype('f'),f)
    hit=np.zeros(len(a),bool)
    for g0 in np.array_split(f,50):hit[g0[np.any(z[g0]!=0,axis=1)]]=True
    fix=hit&(np.linalg.norm(n,axis=1)>.75)
    a[fix,3:6]=n[fix]
    return s,d,z
def build():
    start=time.perf_counter()
    old=json.loads((work/'after/receipt.json').read_text())
    assert digest(dist/'block.gltf')==old['scene']
    m=json.loads((dist/'block.gltf').read_text())
    buf=np.memmap(dist/'block.bin',mode='r',dtype='u1')
    def readbuf(k):
        acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
        return np.frombuffer(buf,'I' if acc['type']=='SCALAR' else 'f',count=v['byteLength']//4,offset=v['byteOffset']).reshape(acc['count'],-1)
    protect=np.load(work/'lane.npz')['protect']
    limit=np.full_like(protect,1)
    S=L+step*np.arange(W);D=step*np.arange(H)[:,None]
    for c,side,ln,span,force,offset in zones:
        I=abs(S-c)<ln*.5+.33
        v=width-D if side else D
        err=np.maximum(np.maximum(abs(S[I]-c)-ln*.5,v-span),0)
        limit[:,I]=np.minimum(limit[:,I],.024+.19*err)
    if variant=='strata':
        for c,length,*_ in strata.bands:
            I=abs(S-c)<length*.5+.3
            limit[:,I]=np.minimum(limit[:,I],.034)
    rep=[]
    assert (dest/'block.bin').stat().st_size>=len(buf)
    with (dest/'block.bin').open('r+b') as stream:
        stream.seek(len(buf))
        for j,pr in enumerate(m['meshes'][m['nodes'][2973]['mesh']]['primitives']):
            keys=['POSITION','NORMAL','TEXCOORD_0','COLOR_0']
            k=[pr['attributes'][key] for key in keys]+[pr['indices']]
            a=np.column_stack([readbuf(v) for v in k[:-1]])
            f=readbuf(k[-1]).reshape(-1,3).astype('i')
            nt=len(f);orig=area(a,f)
            if j==0:a,f=refine(a,f,limit,6800000 if variant=='strata' else 5500000)
            s,d,z=modify(a,f,protect)
            if variant=='strata':
                if j<2:strata.deposits(a,f,s,d,z,j,out)
                a,f,ix=strata.rechart(a,f,j,out)
                s,d,z=s[ix],d[ix],z[ix]
            after=area(a,f);assert abs(after-orig)<.0002 and np.isfinite(a).all()
            np.savez(out/f'pos{j}.npz',s=s.astype('f'),d=d.astype('f'),delta=z)
            for v,h in zip(k,[*np.split(a,[3,6,8],axis=1),f.ravel()]):
                arr=np.ascontiguousarray(h,dtype='f' if h.ndim==2 else 'I')
                acc=m['accessors'][v];view=m['bufferViews'][acc['bufferView']]
                view.update(byteOffset=stream.tell(),byteLength=arr.nbytes)
                acc['count']=len(arr)
                if arr.ndim==2:acc.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
                arr.tofile(stream)
            rep.append(dict(original=nt,new=len(f),area=orig,final=after,low_mm=float(z.min()*1000),high_mm=float(z.max()*1000)))
            print(j,rep[-1],flush=True)
            del a,f,s,d,z
            gc.collect()
        if variant=='strata':
            # Separate surface attributes for the deposited fraction. Share
            # asphalt material maps without adding a second ground layer.
            parts=m['meshes'][m['nodes'][2973]['mesh']]['primitives']
            for path in sorted(out.glob('deposit*.npz')):
                entry=np.load(path)
                attrs=entry['a'];ff=entry['f']
                piece=copy.deepcopy(parts[0]);parts.append(piece)
                for name,data in zip(['POSITION','NORMAL','TEXCOORD_0','COLOR_0','indices'],[*np.split(attrs,[3,6,8],axis=1),ff.ravel()]):
                    tri=name=='indices'
                    arr=np.ascontiguousarray(data,dtype='I' if tri else 'f')
                    view=len(m['bufferViews'])
                    m['bufferViews'].append(dict(buffer=0,byteOffset=stream.tell(),byteLength=arr.nbytes,target=34963 if tri else 34962))
                    rec=dict(bufferView=view,count=len(arr),componentType=5125 if tri else 5126,type='SCALAR' if tri else 'VEC'+str(arr.shape[1]))
                    if not tri:rec.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
                    if tri:piece['indices']=len(m['accessors'])
                    else:piece['attributes'][name]=len(m['accessors'])
                    m['accessors'].append(rec)
                    arr.tofile(stream)
        m['buffers'][0]['byteLength']=stream.tell();stream.truncate()
    (dest/'block.gltf').write_text(json.dumps(m,separators=(',',':')))
    meta=dict(original=old['scene'],new=digest(dest/'block.gltf'),zones=zones,seconds=time.perf_counter()-start,report=rep)
    (out/'mesh.json').write_text(json.dumps(meta,indent=2))
def run():
    exe=out/'host/cybrvybe_studio.exe'
    assert shots.digest(exe)==json.loads((work/'after/receipt.json').read_text())['host']
    with (out/'cook.log').open('w') as log:
        subprocess.run([exe,'--isla-cook'],cwd=out/'district',stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1200)
    assert str(dest) in (out/'cook.log').read_text()
    shots.work=out
    shots.capture('severe',list(views))
if __name__=='__main__':
    import sys
    if 'render' not in sys.argv:build()
    if 'only' not in sys.argv:run()

