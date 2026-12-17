"""Regrade eroded margins, redistribute loose fill at the toe and reseat
each independent piece by exact vertical intersection on the new mesh."""
from surface import *
@njit(cache=True)
def seat(hull,floor):
    best=-1e9
    for a in hull:
        if (a[1,0]-a[0,0])*(a[2,1]-a[0,1])>(a[1,1]-a[0,1])*(a[2,0]-a[0,0]):continue
        x0=min(a[0,0],a[1,0],a[2,0]);x1=max(a[0,0],a[1,0],a[2,0])
        y0=min(a[0,1],a[1,1],a[2,1]);y1=max(a[0,1],a[1,1],a[2,1])
        for b in floor:
            if min(b[0,0],b[1,0],b[2,0])>x1 or max(b[0,0],b[1,0],b[2,0])<x0:continue
            if min(b[0,1],b[1,1],b[2,1])>y1 or max(b[0,1],b[1,1],b[2,1])<y0:continue
            for h in range(2):
                one=a if h==0 else b;two=b if h==0 else a
                x=two[1,0]-two[0,0];y=two[1,1]-two[0,1];x2=two[2,0]-two[0,0];y2=two[2,1]-two[0,1]
                det=x*y2-y*x2
                if abs(det)<1e-18:continue
                for j in range(3):
                    px=one[j,0]-two[0,0];py=one[j,1]-two[0,1]
                    u=(px*y2-py*x2)/det;v=(py*x-px*y)/det
                    if u>=0 and v>=0 and u+v<=1:
                        height=two[0,2]+(two[1,2]-two[0,2])*u+(two[2,2]-two[0,2])*v
                        best=max(best,(height-one[j,2])*(1-2*h))
            for j in range(3):
                xx=a[(j+1)%3,0]-a[j,0];xy=a[(j+1)%3,1]-a[j,1]
                for k in range(3):
                    yx=b[(k+1)%3,0]-b[k,0];yy=b[(k+1)%3,1]-b[k,1]
                    px=b[k,0]-a[j,0];py=b[k,1]-a[j,1]
                    det=xx*yy-xy*yx
                    if abs(det)<1e-18:continue
                    u=(px*yy-py*yx)/det;v=(px*xy-py*xx)/det
                    if 0<=u<=1 and 0<=v<=1:
                        best=max(best,b[k,2]-a[j,2]+(b[(k+1)%3,2]-b[k,2])*v-(a[(j+1)%3,2]-a[j,2])*u)
    return best
def load(i,key):
    return dict(np.load(out/f'{i}-{key}.npz'))
def banks(i):
    # Abrasion and deposited fines share one boundary. Use the actual
    # exposed faces for cracks, not an artist-painted cavity mask.
    start=time.perf_counter()
    tag='graded'+str(i)
    make(i,compact=True)
    source='tight'+str(i)
    mix=load(source,'mix');floor=load(source,'bed');wall=load(source,'walls')
    p=mix['p'];f=mix['f'];base=floor['p'];g=floor['f']
    top0=p[:,2].copy();bottom0=base[:,2].copy()
    edge=wall['p'].reshape(10,-1,3)
    x=p[:,0];d=-p[:,1]
    ids=cKDTree(p[:,:2]).query(edge[0,:,:2])[1]
    assert np.array_equal(edge[0],p[ids])
    distance=cKDTree(p[ids,:2]).query(p[:,:2],distance_upper_bound=.105)[0].astype('f')
    distance=np.minimum(distance,.105)
    grit=noise(x,d,.0062,450)
    chunk=noise(x,d,.027,373)
    wear=noise(x,d,.072,209)
    z=np.load(out/f'cycle-{steps[i]}.npz')
    edgework=interp(blur(z['gone'].astype('f'),12),x,d,left,0,pitch)
    exposed=sat(3*edgework)
    energy=sat(.57+.28*chunk+.17*grit+.26*wear)
    from ligaments import transverse
    split=transverse(i,x,d)*sat(.84+.18*grit+.12*chunk)
    mix['rgb']*=1-.69*split[:,None]
    bank=np.maximum(0,1-distance/(.005+.027*energy))**1.55
    # Broken aggregate controls the slope. The inner zone feeds its own
    # displaced volume downhill before any remaining fragments leave the crop.
    spall=bank*(.0005+.003*energy+exposed*(.003+.013*energy))*(.88+.22*sat(grit))
    spall+=split*.0034
    p[:,2]-=spall
    profile=sat(1-distance/(.025+.083*sat(.55+wear*.29)))**1.37
    # Mineral fines lodge against intact edges. Broad scoured areas
    # retain more relief and expose the granular course.
    def coarse(k):
        return interp(z[k],x,d,float(z['x0']),float(z['y0']),float(z['dx'])).astype('f')
    grade=(coarse('grade')-coarse('rut'))*sat((d-.001)/.043)
    scour=interp(blur(z['erosion'].astype('f'),7),x,d,left,0,pitch)
    # Away from a real contact, the old surface no longer exists. Use
    # exposed foundation relief, scour and deposition, never a ghost lip.
    bedgrain=bottom0+coarse('thick')+interp(z['erosion'],x,d,left,0,pitch)-grade
    deposit=grade-(.024+.28*scour)*(1-.37*profile)
    deposit+=.42*bedgrain+.0007*grit+.0014*chunk+.0029*wear
    blend=sat(distance/.027)
    deposit=(1-blend)*(p[:,2]-.006-.005*energy)+blend*deposit
    contact=np.zeros(len(p),bool);contact[f]=True
    deposit[contact]=np.minimum(deposit[contact],p[contact,2]-.006)
    fill=np.maximum(deposit-bottom0,0)
    base[:,2]+=fill
    # Share the undercut rims and blend the interior depths rather than
    # extruding the original jagged lip straight down to the lower course.
    alpha=(edge[0,:,2][None,:]-edge[:,:,2])/(edge[0,:,2]-edge[-1,:,2])[None,:]
    edge[:,:,2]=p[ids,2][None,:]*(1-alpha)+base[ids,2][None,:]*alpha
    edge[0]=p[ids];edge[-1]=base[ids]
    a=wall['f'][:len(wall['f'])//18,:][:,[0,2]]
    # Tangential smoothing only within uninterrupted contours.
    adj=sp.coo_matrix((np.ones(len(a)),(a[:,0],a[:,1])),shape=(len(ids),len(ids))).tocsr()
    adj=adj+adj.T
    tangent=(adj@edge[0,:,:2])*.5-edge[0,:,:2]
    tangent[np.asarray(adj.sum(1)).ravel()!=2]=0
    limit=np.minimum(1,.0013/(np.linalg.norm(tangent,axis=1)+1e-9))
    for k in range(1,9):
        edge[k,:,:2]+=tangent*limit[:,None]*(np.sin(np.pi*alpha[k])*.86)[:,None]
    # Correct sidewall vertical coordinates for the new physical depth.
    wall['uv'][:,:,1]=np.tile(edge[0,:,2],10)[wall['f']]-wall['p'][wall['f'],2]
    wall['rgb']*=1.3
    def integrate(q,f):
        a,b,c=p[f,:2].transpose(1,0,2)
        area=.5*((b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0]))
        return float((area*q[f].mean(1)).sum(dtype=float))
    added=integrate(fill,g);released=integrate(spall,f)
    stats=json.loads((out/f'surface-{source}.json').read_text())
    stats.update(edgeLoss= released,redeposited=added)
    stats['unresolved_m3']+=released-added
    assert stats['unresolved_m3']>=0
    floor['rgb']*=np.array([1.15,1.35,1.68],'f')*(.58+.58*exposed[:,None])
    for name,part in [('mix',mix),('bed',floor),('walls',wall)]:np.savez(out/f'{tag}-{name}.npz',**part)
    if stats['clasts']:
        clasts=load(i,'clasts')
        clasts['rgb']=clasts['rgb']*.88+np.array([.13,.125,.117],'f')
        # Faces are stored in disjoint runs, use the component labels to
        # identify actual vertex spans including unindexed points.
        fc=clasts['f'];pc=clasts['p']
        graph=sp.coo_matrix((np.ones(fc.size),(fc.ravel(),np.roll(fc,1,axis=1).ravel())),shape=(len(pc),)*2)
        labels=connected_components(graph,directed=False)[1]
        groups=np.split(fc,np.flatnonzero(np.diff(labels[fc[:,0]]))+1)
        assert len(groups)==stats['clasts']
        # Use actual occupied top and base triangles. Check edge crossings,
        # not just vertices. Positions in plan stay disjoint.
        tree=cKDTree(np.vstack([p[f,:2].mean(1),base[g,:2].mean(1)]))
        ctr=[pc[h,:2].mean((0,1)) for h in groups]
        near=tree.query_ball_point(ctr,[np.linalg.norm(pc[h,:2]-c,axis=2).max()+.019 for h,c in zip(groups,ctr)])
        for h,neighbors in zip(groups,near):
            neighbors=np.array(neighbors)
            sur=np.vstack([p[f[neighbors[neighbors<len(f)]]],base[g[neighbors[neighbors>=len(f)]-len(f)]]])
            shift=seat(pc[h],sur)
            assert -.2<shift<.22
            pc[np.unique(h),2]+=shift+.00003
        np.savez(out/f'{tag}-clasts.npz',**clasts)
    print(i,stats['clasts'],round(released,4),round(added,4),round(time.perf_counter()-start,2),flush=True)
    (out/f'{tag}.json').write_text(json.dumps(stats,indent=2))
if __name__=='__main__':
    for num in sys.argv[1:]:
        end=time.time()+540
        while not (out/f'surface-{num}.json').exists():
            assert time.time()<end
            time.sleep(2)
        banks(int(num))
