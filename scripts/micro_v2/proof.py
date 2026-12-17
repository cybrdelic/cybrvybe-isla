"""Independent GLB readback and CPU z-buffer proofs with hemisphere visibility."""
from microcraft import read,arr
from .shop import *
from PIL import ImageDraw,ImageFont
from numba import njit
import json, hashlib
import trimesh

def load_glb(name,wall):
    path=DEST/(name+'.glb')
    d,b=read(path)
    assert d['nodes']==[dict(name=name,mesh=0)]
    imgs=[]
    for im in d['images']:
        v=d['bufferViews'][im['bufferView']]
        i=v['byteOffset']
        pic=Image.open(io.BytesIO(b[i:i+v['byteLength']]))
        pic.load()
        assert pic.size==(512,512) and pic.mode=='RGB' and pic.format=='JPEG'
        imgs.append(np.asarray(pic))
    data=[];faces=[];offset=0;materials={}
    for prim in d['meshes'][0]['primitives']:
        m=d['materials'][prim['material']]
        pbr=m['pbrMetallicRoughness']
        mat=m['name']
        assert mat.startswith((leaf,grass,petal,bloom,stem)) or mat in {'HW_'+k for k in colors}
        assert m['alphaMode']=='OPAQUE' and pbr['baseColorFactor']==[1,1,1,1]
        if mat[3:] in metals:
            assert .78<=pbr['metallicFactor']<=.92 and .36<=pbr['roughnessFactor']<=.58
        ids=[d['textures'][i['index']]['source'] for i in [pbr['baseColorTexture'],m['normalTexture'],pbr['metallicRoughnessTexture']]]
        assert len(set(ids))==3
        for index,end in zip(ids,['albedo','normal','mr']):
            assert d['images'][index]['name'].endswith('_'+end) and imgs[index].std()>0
        p,n,uv,c=[arr(d,b,prim['attributes'][k]).astype(float) for k in ['POSITION','NORMAL','TEXCOORD_0','COLOR_0']]
        f=arr(d,b,prim['indices']).reshape(-1,3).astype(np.int32)
        assert f.max()<len(p) and np.isfinite(np.column_stack([p,n,uv,c])).all()
        assert uv.min()>=0 and uv.max()<=1 and c.max()<=1 and c.min()>=0
        assert abs(np.linalg.norm(n,axis=1)-1).max()<1e-5
        a,e,g=p[f].transpose(1,0,2)
        w=np.cross(e-a,g-a)
        assert np.linalg.norm(w,axis=1).min()>1e-14,(name,mat)
        assert (unit(w)[:,None]*n[f]).sum(2).min()>0
        a,e,g=uv[f].transpose(1,0,2)
        assert abs(np.linalg.det(np.stack([e-a,g-a],1))).min()>1e-12
        data.append(np.column_stack([p,n,c**(1/2.2),uv,np.full(len(p),ids[0])]))
        faces.append(f+offset);offset+=len(p)
        materials[mat]=len(f)
    data=np.vstack(data)
    f=np.vstack(faces)
    lo,hi=[fn(data[:,:3],axis=0) for fn in (np.min,np.max)]
    assert lo[1]==0 and abs(hi[0]+lo[0])<1e-6
    assert lo[2]==0 if wall else abs(hi[2]+lo[2])<1e-6
    assert 3000<=len(f)<=14000
    scene=trimesh.load_scene(path,process=False)
    assert np.array_equal(scene.bounds,V([lo,hi])) and sum(len(g.faces) for g in scene.geometry.values())==len(f)
    report=dict(file=path.name,triangles=len(f),textures=len(imgs),min=lo.tolist(),max=hi.tolist(),
        wall=wall,materials=materials,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return report,(data,f,np.array(imgs))

@njit
def scan(p,f,w,h,attrib,tex,full):
    depth=np.full((h,w),-1e8)
    buf=np.zeros((h,w,6 if full else 0),np.float32)
    for a,b,c in f:
        x,y,z=p[a];u,v,t=p[b]-p[a];s,r,l=p[c]-p[a]
        det=u*r-v*s
        if abs(det)<1e-10:continue
        for j in range(max(0,int(y+min(0.,v,r))),min(h,int(y+max(0.,v,r))+1)):
            for i in range(max(0,int(x+min(0.,u,s))),min(w,int(x+max(0.,u,s))+1)):
                m=((i-x)*r-(j-y)*s)/det;n=((j-y)*u-(i-x)*v)/det
                if m<0 or n<0 or m+n>1:continue
                q=z+t*m+l*n
                if q<=depth[j,i]:continue
                depth[j,i]=q
                if not full:continue
                k=int(attrib[a,11])
                ix=int(((1-m-n)*attrib[a,9]+m*attrib[b,9]+n*attrib[c,9])*511)
                iy=int(((1-m-n)*attrib[a,10]+m*attrib[b,10]+n*attrib[c,10])*511)
                for ch in range(6):
                    col=(1-m-n)*attrib[a,ch+3]+m*attrib[b,ch+3]+n*attrib[c,ch+3]
                    if ch>=3:col*=tex[k,iy,ix,ch-3]
                    buf[j,i,ch]=col
    return depth,buf

def basis(d):
    d=unit(V(d))
    u=unit(np.cross(Y,d))
    return V([u,np.cross(u,d),d])

def plate(asset,angle,w,h,clay=False,crop=None):
    data,f,tex=asset
    p=data[:,:3]
    camera=basis(angle)
    q=p@camera.T
    w*=2;h*=2
    center=(q.max(0)+q.min(0))/2
    scale=.92*min(V([w,h])/np.ptp(q[:,:2],0))
    if crop:
        center=V(crop[:3])@camera.T
        scale=w/crop[3]
    origin=V([w*.5,h*.5,0])
    depth,buf=scan((q-center)*scale+origin,f,w,h,data,tex,True)
    y,x=np.where(depth>-1e7)
    pos=((np.stack([x,y,depth[y,x]],1)-origin)/scale+center)@camera
    normals=unit(buf[y,x,:3])
    normals*=np.where(normals@camera[2]<0,-1,1)[:,None]
    sun=unit(-.57*camera[0]+.43*camera[2]+Y*.91)
    visibility=0
    for i in range(8):
        d=sun if not i else unit(radial(i*2.4)+Y*(.18+.21*i))
        light=basis(d)
        proj=p@light.T
        base=proj.min(0)
        ratio=894/np.ptp(proj[:,:2],0).max()
        z,_=scan((proj-base)*ratio,f,896,896,data,tex,False)
        test=(pos@light.T-base)*ratio
        px,py=np.rint(test[:,:2]).astype(int).T
        visible=test[:,2]+1.7>=z[py,px]
        if not i:direct=visible*np.maximum(normals@sun,0)
        else:visibility+=visible/7
    value=.48+.32*visibility+.11*normals[:,1]+.39*direct
    color=buf[y,x,3:] if not clay else V([189,183,169])
    img=np.full((h,w,3),[242,242,237],dtype=np.uint8)
    img[y,x]=(value[:,None]*color).clip(0,255)
    return Image.fromarray(img).resize((w//2,h//2),Image.Resampling.LANCZOS)

# Main, reverse clay, and a closer construction detail. Crops are in local metres.
crops=[
 (.21,1.,-.05,.65),(.21,.32,.22,.65),(0,.53,0,.415),(.11,1.2,0,.66),
 (0,.125,.24,.95),(0,.028,0,.47),(0,.264,.202,.72),(0,1.09,.246,.745),
 (-.073,.567,0,.56),(0,.362,.07,1.41),(0,2.079,-.014,.56),(-.32,1.24,.124,.55),
 (-.09,.945,0,1.13),(0,.181,.611,.59),(.331,.924,0,.767),(0,1.96,0,1.43)]
labels=['Strelitzia reginae','Agave & Aeonium','Coastal lavender','Lagoon cattails','Giant kelp & driftwood','Eucalyptus litter',
'Downspout & splash block','Del Playa mailboxes','Geranium, jade & aloe','Del Playa surf rack','Beach rinse shower','Redwood gate',
'Condenser & line set','Two-panel solar array','Waste & recycling','Market umbrella & seating']

def font(size,bold=False):
    try:return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf',size)
    except OSError:return ImageFont.load_default(size=size)

def sheet(names,title,ids,filename,results):
    page=Image.new('RGB',(1600,76+492*(len(ids)//2)),'#e1e2db')
    g=ImageDraw.Draw(page)
    g.rectangle((0,0,1600,67),fill='#143439')
    g.text((24,15),title,font=font(30,True),fill='#ffffff')
    g.text((1574,23),'ISLA VISTA    /    CPU     +     REVERSE CLAY     +     DETAIL',anchor='ra',font=font(16,True),fill='#c6dbc8')
    for j,i in enumerate(ids):
        rec,asset=load_glb(names[i],i in [6,11])
        results[i]=rec
        print(rec['file'],rec['triangles'],flush=True)
        x=8+j%2*797;y=75+j//2*492
        g.rectangle((x,y,x+785,y+482),fill='#fcfcf8')
        g.text((x+13,y+9),f'{i+1:02}    {labels[i]}',font=font(21,True),fill='#153637')
        g.text((x+773,y+12),f"{rec['triangles']:,} tris   /   {rec['max'][1]:.3f} m tall",font=font(16),fill='#526661',anchor='ra')
        pitch={1:.85,4:1.62,5:2.4,8:.64,12:.79,13:1.04,14:.57}.get(i,.24)
        angle=[.47,pitch,1]
        if i==9:angle=[-.54,.19,1]
        if i==5:angle=[.24,1.8,1]
        if i==6:angle=[1,.13,.55]
        page.paste(plate(asset,angle,504,436),(x+4,y+42))
        page.paste(plate(asset,[-.86,.47,-1],270,216,True),(x+512,y+42))
        detail=[-.23 if i==9 else .22,{1:.94,4:1.3,5:2,6:.46,10:-.47,12:1.84,13:-.1,14:1,15:-.56}.get(i,.22),1]
        page.paste(plate(asset,detail,270,216,crop=crops[i]),(x+512,y+262))
    page.save(QA/(filename+'_sheet.png'))

def verify(names):
    QA.mkdir(exist_ok=True,parents=True)
    results=[None]*16
    sheet(names,'01    /    Coastal flora & porch gardens',[0,1,2,3,5,8],'botany',results)
    sheet(names,'02    /    Del Playa street & park',[6,7,9,10,11,14],'arch_street',results)
    sheet(names,'03    /    Roof, plaza & wrack line',[12,13,15,4],'rooftop_beach',results)
    total=sum(r['triangles'] for r in results)
    assert 100000<=total<=155000
    report=dict(axes='RH Y-up',units='m',triangles=total,assets=results)
    (ROOT/'out/astra_wave3_report.json').write_text(json.dumps(report,indent=2)+'\n')
    handoff(results)
    print('PASS',total)



def handoff(results):
    triangles=sum(r['triangles'] for r in results)
    images=sum(r['textures'] for r in results)
    size=sum(r['bytes'] for r in results)
    lines=['# Astra Wave 3 | Isla Vista micro-craft',
        f'{len(results)} opaque GLBs · {triangles:,} triangles · {images} embedded 512 × 512 JPEG images · {size:,} bytes.',
        'Assets live in `assets/isla_props/micro_craft_v2/`. Bounds are exact extrema of the decoded float32 positions in local metres, XYZ, right-handed Y-up. Both wall pieces mount on Z = 0 facing +Z. All other pieces center on XZ. All minima on Y are exactly zero.',
        'Texture counts include each embedded image once per file. Materials share maps inside a file. The JSON also includes SHA-256, sizes and triangle counts by material.',
        '| GLB | Triangles | Textures | Min XYZ | Max XYZ |','|---|---:|---:|---|---|']
    for r in results:
        lines.append(f"| {r['file']} | {r['triangles']} | {r['textures']} | `{r['min']}` | `{r['max']}` |")
    lines.extend(['## Verification',
        'Run `python -B scripts/build_micro_craft_v2.py` to rebuild, or add `--verify-only` to check existing GLBs and regenerate proofs. The builder checks signed volumes for capped lofts. Readback checks finite data, nondegenerate geometry and UVs, winding against unit corner normals, opacity, PBR image bindings, budgets and placement. Trimesh independently checks bounds and triangle counts.',
        'The three PNGs in `out/microcraft_v2_qa/` show color, reverse clay and detail. CPU shading uses base color, vertex tint, normals and sampled visibility. The test decodes the normal and metallic-roughness maps but does not shade with them.',
        '## Placement and limitations',
        '- The 9 ft, 6 ft 4 in and 5 ft 11 in boards retain nominal lengths. Allow 2.867 m clearance for the upright rack including the base. The 1.98 m target cannot contain the longboard at this footprint.',
        '- Shapes and weathering are procedural interpretations of the brief. No site scans or photographic parity tests. The wrack uses the requested Macrocystis form. Leaf splits are modeled edge notches, florets are folded surfaces and spathes use separate colored bracts. Thin leaves, straps, vents, fabric, markings and several shells use two-sided surfaces. No alpha masking.',
        '- These are static exterior props. Fasteners omit threads. The solar cell details and wax variation use maps. Plumbing, cabinet interiors, bin liners, gate mechanism and electrical runs are visual assemblies without simulated internals. Intersections at joints and among leaves are intentional. No guarantee of watertightness, zero self-intersections or individual contact on irregular terrain.',
        '- CPU delivery only. No runtime edits, placement, BLAS, GPU, frame-rate, shader-counter or desktop validation. The inspected loader targets `micro_craft` and only explicitly tags GalvSteel, CastIron, Brass and Stainless as metal. The integration worker must register this directory and check Aluminum and BlackIron handling. No existing subsystem removed.'])
    (ROOT/'out/astra_wave3_summary.md').write_text('\n\n'.join(lines[:4])+'\n\n'+'\n'.join(lines[4:22])+'\n\n'+'\n\n'.join(lines[22:])+'\n',encoding='utf8')


