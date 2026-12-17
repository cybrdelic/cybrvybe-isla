"""Assemble the CPU handoff from checked artifacts and exact roof constraints."""
from astra_geometry import *
import hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import shapely as sh
def roof():
    # Offset each eave inward by run s. Equate the competing runs exactly.
    xz=dict(a=(7782,-368),b=(8656,-368),c=(8656,-862),split=(9367,-862),d=(10090,-862),
            f=(10090,1556),g=(9056,1556),h=(9056,-240),i=(8784,-240),j=(8784,1238),k=(7782,1238))
    polygons=['a b saddle w','b c r saddle','c split R r','split d t R','d f T t','f g T','g h R t T','h i saddle r R','i j W w saddle','j k W','k a w W']
    polys=[p.split() for p in polygons];planes={};vertices={}
    for name,(x,z) in xz.items():vertices[name]=[F(x,100),F(601,100),F(z,100)]
    for j,p in enumerate(polys):
        x,y,z=vertices[p[0]];u,_,v=vertices[p[1]]
        a=F(-int(np.sign(float(v-z)))*2,5);c=F(int(np.sign(float(u-x)))*2,5)
        planes[j]=[a,c,y-a*x-c*z]
    for name in ['w','W','t','T','saddle','r','R']:
        rows=[[a,c,-1,-e] for j,(a,c,e) in planes.items() if name in polys[j]]
        for i in range(3):
            k=next(k for k in range(i,len(rows)) if rows[k][i])
            rows[i],rows[k]=rows[k],rows[i]
            rows[i]=[v/rows[i][i] for v in rows[i]]
            for k in range(len(rows)):
                if k!=i:rows[k]=[a-rows[k][i]*b for a,b in zip(rows[k],rows[i])]
        x,z,y=[rows[j][3] for j in range(3)]
        vertices[name]=[x,y,z]
    faces=[];plan=[];fig,ax=plt.subplots(1,2,figsize=(12,6))
    for j,p in enumerate(polys):
        a,c,e=planes[j];pts=[vertices[k] for k in p]
        assert all(y==a*x+c*z+e for x,y,z in pts)
        q=V(pts,float);shape=sh.Polygon(q[:,[0,2]]);plan.append(shape)
        for axis,arr_ in zip(ax,[q[:,[0,2]],q[:,[0,1]]]):
            axis.fill(*arr_.T,alpha=.54,edgecolor='black')
        ax[0].text(*shape.centroid.coords[0],str(j+1),ha='center')
        faces.append(dict(facet=j+1,vertices=p,yEqualsAxPlusCzPlusE=list(map(float,(a,c,e))),errorMM=0))
    perimeter=sh.Polygon([[x/100,z/100] for x,z in xz.values()])
    assert perimeter.symmetric_difference(sh.union_all(plan)).area<1e-8 and abs(sum(p.area for p in plan)-perimeter.area)<1e-8
    for axis,y in zip(ax,['Z (m)','Y (m)']):
        axis.set_aspect('equal');axis.set_xlabel('X (m)');axis.set_ylabel(y)
    ax[0].set_title('6570   /   facet numbers');ax[1].set_title('Rear elevation')
    fig.tight_layout();fig.savefig(QA/'roof.png',dpi=125);plt.close(fig)
    return dict(solution='Common rise/run 2/5, existing perimeter fixed. Rational eave offsets intersected simultaneously. Ridge heights change. Apply to deck, shake clipping, caps and flashing. Set both chimney bases to y=6.770 and flashing slopes to +0.4 west and -0.4 east. Float32 runtime rounding excluded.',
        xyz={k:list(map(float,q)) for k,q in vertices.items()},facets=faces,planAreaM2=perimeter.area,
        maxOutOfPlaneMM=0,implementation='Proposed coordinates only. No C++ edits.')
def diagnose():
    s=json.loads((QA/'scene.json').read_text())
    # Use bark crossings of the roof elevation inside the parcel, rather than crown overlap.
    boxes={'6554':[166.49,179.58,16.83,31.54,6.5],'6556':[170.62,179.56,-12.36,-1.89,6.08],
        '6558':[151.69,165.10,15.31,29.56,6.5],'6560':[151.71,163.98,1.27,12.99,6.72],
        '6562':[153.04,167.78,-12.37,.01,6.62],'6564':[135.81,146.58,-14.34,24.51,6.5]}
    fig,ax=plt.subplots(figsize=(9,7))
    for lot,(x,u,z,v,y) in boxes.items():
        ax.fill([x,u,u,x],[z,z,v,v],alpha=.16);ax.text(x+.2,z+.2,lot)
    for r in s['grove']['sector']:
        tf=V(r['transform']);r['barkCrossings']={}
        q=d['meshes'][r['mesh']]['primitives'][0];p=transform(pos(q),tf)
        tr=p[arr(d,b,q['indices']).reshape(-1,3)]
        for lot,(x,u,z,v,y) in boxes.items():
            i,j=np.where((tr[:,:,1]<y)&(np.roll(tr[:,:,1],-1,1)>=y))
            a=tr[i,j];v1=tr[i,(j+1)%3]-a
            pts=a+v1*((y-a[:,1])/v1[:,1])[:,None]
            w=pts[(pts[:,0]>x)&(pts[:,0]<u)&(pts[:,2]>z)&(pts[:,2]<v)]
            if len(w):
                r['barkCrossings'][lot]=bounds(w).tolist()
                ax.plot(w[:,0],w[:,2],'.',color='#b82a21',markersize=2)
                ax.text(*w.mean(0)[[0,2]],f" {r['node']} / {r['site']}",fontsize=8)
        print(r['node'],r['site'],list(r['barkCrossings']))
    ax.set_aspect('equal');ax.set_title('Del Playa    /    bark at roof level    /    node and grove site')
    ax.set_xlabel('X (m)');ax.set_ylabel('Z (m)');fig.tight_layout();fig.savefig(QA/'grove.png',dpi=140);plt.close(fig)
    s['grove'].update(roofTests=boxes,method='253c0c5 v4 kWestGrove, zero-based sites. The two middle-dot Shore prefixes did not match cooked escaped names. Using three crown templates reproduces the logged 2022 parts exactly. Source anchors use the historical two-corner AABB formula. AABBs here use every transformed vertex. barkCrossings uses parcel Xmin Xmax Zmin Zmax and a horizontal roof-level section, not a GPU object ID. v5 logged only 52 cloned parts. Keep the one-source-transform guard.')
    s['palm']['finding']='Node 217 mesh 189 Shore canopy / 7501 is behind the West specimen at (27,-.337,65). Original crown starts above 11 m, beyond the audit crop. 7500 is behind the camera. Hide the 7501 instance by ASCII suffix including all primitives and its local collar, not every tree sharing a material. Current world_upgrade.cpp already includes suffix filtering. Check cooked names for suffixes and stale caches. Runtime visibility unverified.'
    s['palm']['collar']=describe(2980)
    s['rays']['rear'].update(reflectionAndTransmission=json.loads((QA/'glass.json').read_text()),wall=describe(4850,0),trim=describe(4850,2),
        aperture=[[87.17469,3.76,-5.215026],[87.18068,5.053,-3.745038]],paneFaces=[48,49,50,51],
        finding='No orange face spans the glass in the source. All twelve +X probes from x=86.9 to 87.6 meet only pane 379/3. Ideal reflections of the v5 camera hit Render / Tangerine on the opposite west wing and Enamel at the upper right, matching the observed reflected window. Do not delete the jamb. Check glass Fresnel, transmitted interior exposure and the missing lining after Interior is hidden. Optical contribution needs renderer confirmation.',
        format='keys are y,z and path. Values are distance, primitive, triangle, world hit within mesh 379 excluding hidden Interior and Drift. Source bounds precede height clamping.')
    s['rays']['court'].update(opening=[[87.84,-.335,-2.40],[90.56,6.01,12.38]],
        foundation=dict(batch='IV2_Foundations',slab=[[87.14,-.82,-2.56],[91.22,-.335,13.51]]),
        finding='Deliberate open breezeway between eaves. Pass C hides all Drift including its low backing. Centre ray x=89.3 z=4 sees G | Formation below the new footing. The exposed continuous footing is in deep two-storey shade, with no authored courtyard pavement or bounce treatment. Keep the opening. Add a lit court finish above the footing with drainage and verify skylight visibility and indirect light. Black radiance mechanism unconfirmed on CPU.',
        format='Vertical source samples sorted high to low, y / node and primitive / triangle. Hidden Drift and source terrain are included. Generated footing is listed separately.')
    return s
if __name__=='__main__':
    print(roof()['xyz']);(QA/'diagnosis.json').write_text(json.dumps(diagnose(),indent=2))


def handoff():
    assets=json.loads((QA/'assets.json').read_text())
    fleet=json.loads((QA/'fleet.json').read_text())
    repair=json.loads((QA/'repair.json').read_text())
    assert len(assets)==17 and len(fleet)==4 and not repair['opposed']
    for group,folder in [(assets,OUT),(fleet,ROOT/'assets/isla_vista/vehicles_v6')]:
        for name,item in group.items():
            assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==item['sha256']
            assert (QA/(Path(name).stem+'.jpg')).exists()
    binding={'Flora_Leaf_Lamina':.32,'Flora_Leaf_Stem':.25,'Flora_Petal_Corolla':.38,
             'Flora_Petal_Pollen':.26,'Flora_Petal_Pappus':.36}
    total=sum(r['triangles'] for r in fleet.values())
    assert total<=650000
    scene=json.loads((QA/'diagnosis.json').read_text())
    report=dict(scope='CPU staging only, no engine edits, publication, runtime tests or live vehicle changes.',
        coordinates='Metres, Y up. IDs zero-based block.gltf node / mesh / primitive unless noted. AABBs min then max XYZ. Transforms row-major acting on column vectors. CPU reconstruction from source floats. Runtime registry IDs unavailable.',
        assets=assets,materialBindings=dict(tag=7,translucency=binding,
        hardware={'HW_'+k:dict(metallic=v[1],roughness=v[2]) for k,v in mats.items()},
        warning='Material factors modulated by MR. HW_GlassMeter and Flora_Petal_Pappus use BLEND. Resolve as opaque transmission / coverage in engine before any fast opaque-path promotion. One glTF mesh per file, one primitive per material. BLAS count and texture deduplication depend on loader. Texture bytes are compressed image payloads, not residency.'),
        roof6570=roof(),scene=scene,
        fleet=dict(triangles=total,headroom=650000-total,files=fleet,repair=repair,
        liveTriangles=1994686,donorTriangles=593000,backupRavTriangles=902284,
        method='Start from vehicles_opt for all cars. Preserve material sequence and normals. Both live and backup RAV4s contain the intersecting skins in Chassis_Body__XA30 mica mesh 68. Trim both overlays at Y=1.36, retain the cut ring on the outer skin, reconstruct both returns with transverse cubic sections, share indices with the split roof edge. Restore live rear mica mesh 202. Independent liftgate and side hem remain. No live file edits. Oblique UV projection for primitives without coordinates, existing UVs preserved. Apply small vertical root translations to ground world bounds.',
        verification='pygltflib and trimesh loaded. Finite indexed vertices, UVs and unit normals. No zero-area faces. Edge counts after exact positional welding per primitive, never applied to exported normals. Paint samples use point-to-triangle distance from live vertices to candidate within matching local primitives, including intentional edits. No G2 or reflection equivalence certification.',
        classA=False),
        limitations=[
        'Hardware dimensions beyond the brief are inferred. No fabrication tolerances or manufacturer drawings. Exposed hardware only. Hidden anchors, timber, internal plumbing, electrical workings, threads inside receivers, recessed drive cuts and bearings are simplified or omitted. Slot marks use dark surface strips. Thin vanes, straps, welds and helical ridges are open surfaces. Mount pieces may intersect.',
        'Botanical forms are procedural interpretations. Petals, leaves and grass are two-sided curved laminae. Fine hairs, pollen and petals use reduced sections. Peltate veins use vertex colors. Iceplant follows a fixed undulating ground profile, no dynamic terrain drape. No wind or overlap test in engine.',
        'Wear, brushing, spangle, pigment and MR are synthesized maps. UVs repeat per patch, no unique lightmap atlas. CPU plates show geometry and color factors without PBR sampling, transparency, shadows or lighting simulation.',
        'Staged cars inherit open and nonmanifold edges, geometry simplification and varying UV quality. Only the RAV4 junction was resectioned. A side hem transition remains visible in the stripe test. No independent photo registration, full vehicle self-intersection audit, optical continuity proof or all-panel rebuild.',
        'Scene findings are based on historical images, source and CPU intersections. Runtime draw visibility, exact pixel attribution, GI and GPU performance remain unverified. No runtime gate passed by this work.'],
        reproduction=['build_hardware_kit.py','build_flora_micro_kit.py','check_microcraft.py','astra_geometry.py','astra_fleet.py','astra_report.py'])
    (QA.parent/'astra_wave1_report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    rows=['| File | Triangles | Embedded image bytes |','|---|---:|---:|']
    for name,item in {**assets,**fleet}.items():rows.append(f"| {name} | {item['triangles']:,} | {item['textureBytes']:,} |")
    summary=f"""# Astra Wave 1 · CPU handoff

Nine hardware and eight botanical GLBs are in `assets/isla_props/micro_craft`. Each asset has its own file. All 17 passed both loaders, finite positions, unit normals, indexed triangle area, UV area and Y=0 tests. The largest is {max(x['bytes'] for x in assets.values()):,} bytes. Open sheets remain. See [the report](astra_wave1_report.json) for material names, proposed tag 7 values, transforms, AABBs, hashes and limitations.

## Findings for integration

- **6570 roof** · All 11 planes intersect exactly with a common 0.4 pitch and the original eaves. West and east ridge heights become 8.014 and 8.078 m. Update both flashing slopes and chimney seats with the deck. [Facet plan](microcraft_qa/roof.png)
- **Rear glass** · Node 4850, mesh 379, primitive 3, faces 48–51. No stucco intersects the tested opening. Reflected rays hit primitives 0 and 2 on the opposite wing. Inspect glass and interiors before cutting the wall.
- **Courtyard** · The 2.72 m roof opening is intentional. Pass C hides Drift. The footing overlies terrain in deep shade. Check court surfacing, indirect light and sky access. The black pixel cause needs runtime confirmation.
- **Trees** · The historical replay matches 2,022 cloned parts. At roof level, 6554 intersects source nodes 280 and 327 at sites 11 and 4, 6562 intersects 280 and 361 at sites 6 and 11, and 6564 intersects 4696 at site 8. Preserve the v5 single-transform filter. [Crossings](microcraft_qa/grove.png)
- **Sea Lookout** · Source node 217, mesh 189, Shore canopy / 7501 aligns behind the West specimen. Its crown lies above the crop. Check suffix filtering against the actual cooked mesh name. Keep the planted specimen.
- **Vehicles** · The four files in `assets/isla_vista/vehicles_v6` total {total:,} triangles. The RAV4 crown spike was removed on both sides. A stripe transition and inherited topology defects remain. **Class-A quality is unverified.** Originals and desktop are untouched. [Before and after](microcraft_qa/pillar.jpg) · [Sections](microcraft_qa/pillar_sections.png)

## CPU plates and counts

[Hardware](microcraft_qa/hw.jpg) · [Botany](microcraft_qa/flora.jpg) · [Vehicles](microcraft_qa/cars.jpg)

Each individual plate shows two obliques, plan and section. The vehicle comparison uses the old live asset above and the candidate below. Image bytes exclude glTF geometry and runtime decompression. Glass and pappus currently request blending. Check the opaque-path gate before integration.

"""+'\n'.join(rows)+'\n'
    sheet=Image.new('RGB',(1440,1100))
    for i,name in enumerate(fleet):
        sheet.paste(Image.open(QA/(Path(name).stem+'.jpg')).resize((720,550)),(i%2*720,i//2*550))
    sheet.save(QA/'cars.jpg',quality=94)
    (QA.parent/'astra_wave1_summary.md').write_text(summary,encoding='utf8')
    print('Verified',len(assets),len(fleet),total)
if __name__=='__main__':handoff()

