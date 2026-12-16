"""Refine the existing Del Playa triangulation. Recess old payloads into the road skin."""
from road_failure import *
from road_survey import axes,local,get,stage
from frontage import world,normal
import road_network
def proximity():
    mask=np.ones((825,2450),'uint8')
    for name,x,y,spacing,w,h in json.loads((basepath/'clusters.json').read_text()):
        rows,cols=np.nonzero(np.load(basepath/name)['depth']>.00085)
        a=np.rint((y+rows*spacing)*100).astype(int);b=np.rint((x+cols*spacing)*100).astype(int)
        mask[a.clip(0,824),b.clip(0,2449)]=0
    return cv2.distanceTransform(mask,cv2.DIST_L2,5)*.01
def grade(s,d):
    return np.clip(np.minimum.reduce([s-.44,23.6-s,d*9,(7.62-d)*7])/.46,0,1)
def refine(t):
    # A shared edge's midpoint determines its resolution on either face.
    # Refinement only in plan keeps every triangle oriented as surveyed.
    pieces=[]
    dist=proximity()
    for _ in range(36):
        q=np.roll(t,-1,axis=1)
        x,y,_=((t+q)*.5).transpose(2,0,1)
        s=(x-.17665*y)/1.01549;d=(-y-.17665*x-9.163)/1.01549
        fail=np.maximum(np.abs(s-9.62)-1.31,abs(d-1.88)-.53)
        sample=np.maximum(abs(s-9.99)-.22,abs(d-.49)-.19)
        edge=np.maximum(abs(s-9.66)-1.67,abs(d-.28)-.29)
        target=np.minimum.reduce([.0046+.065*fail.clip(0),.00156+.056*sample.clip(0),
                   .0063+.061*edge.clip(0),.00245+.078*(np.hypot(s-9.72,d-2.02)-.20).clip(0)])
        near=dist[np.rint(d*100).astype(int).clip(0,824),np.rint(s*100).astype(int).clip(0,2449)]
        patch=np.minimum.reduce([np.maximum(abs(s-a)-w,abs(d-b)-h) for a,b,w,h in
                  [(6.1,1.63,.87,.67),(10.95,4.37,.36,.59),(20.93,1.,.56,.62),(3.31,6.46,.61,.68)]])
        target=np.minimum(target,.006+.19*near)
        target=np.minimum(target,.012+.17*patch.clip(0)).clip(.00156,.041)
        length2=((t-q)**2).sum(2)
        # Split the longest edge that still exceeds its individual limit.
        # Ratio ordering can refine slivers indefinitely near abrupt LOD changes.
        score=np.where(length2>target*target,2+length2,0.)
        score[(s<.3)|(s>23.72)|(d<-.12)|(d>7.77)]=0
        keep=score.max(1)<=1;pieces.append(t[keep])
        if keep.all():break
        k=np.argmax(score[~keep],1);ii=np.arange(len(k));t=t[~keep]
        a=t[ii,k];b=t[ii,(k+1)%3];c=t[ii,(k+2)%3];mid=.5*(a+b)
        t=np.concatenate((np.stack([a,mid,c],1),np.stack([mid,b,c],1)))
    else:raise ValueError('refinement did not converge')
    p,f=np.unique(np.vstack(pieces).reshape(-1,3).round(7),axis=0,return_inverse=True)
    return p,f.reshape(-1,3)
def legacy(g,r,s,d):
    # Bake the actual outlines of the prior patch, tar and crack meshes
    # into separate scalar fields. No added surface on top of the road.
    n=next(n for n in g['nodes'] if n['name']=='G | Asphalt joints')
    masks={};outside=[]
    for pr in g['meshes'][n['mesh']]['primitives']:
        name=g['materials'][pr['material']]['name']
        p=local(n,r(pr['attributes']['POSITION']));f=r(pr['indices']).reshape(-1,3)
        a,b,_=axes(p);u=a[f].mean(1);v=b[f].mean(1)
        selected=(u>.4)&(u<23.6)&(v>0)&(v<7.62)
        outside.append(f[~selected].ravel())
        pixels=np.rint(np.stack([a,b],1)*220).astype('int32')
        mask=np.zeros((1740,5360),'uint8')
        for tri in pixels[f[selected]]:cv2.fillConvexPoly(mask,tri,255)
        sig=1.4 if name=='Cold patch' else 1.9
        mask=cv2.GaussianBlur(mask,(0,0),sig)
        masks[name]=np.clip(map_coordinates(mask,[d*220,s*220],order=1).astype('f')/(245 if name=='Cold patch' else 137),0,1)
    return masks,outside
def build():
    _,r=get(stage)
    g=json.loads((basepath/'before.gltf').read_text())
    n=next(n for n in g['nodes'] if n['name']=='G | Running surface')
    pr,=g['meshes'][n['mesh']]['primitives']
    assert g['materials'][pr['material']]['name']=='Chip seal'
    p=local(n,r(pr['attributes']['POSITION']));f=r(pr['indices']).reshape(-1,3)
    s,d,z=axes(p)
    use=(s[f].mean(1)>-.12)&(s[f].mean(1)<24.13)&(d[f].mean(1)>-.47)&(d[f].mean(1)<8.14)
    assert np.max(abs(z[f[use]]+.482))<1e-5
    tri=p[f[use]]
    def area(v):
        a=v[:,1,:2]-v[:,0,:2];b=v[:,2,:2]-v[:,0,:2]
        return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    print('Subdividing',len(tri),'original faces',flush=True)
    p,ids=refine(tri)
    print('Road mesh',len(p),len(ids),flush=True)
    s,d,z=axes(p);weight=grade(s,d)
    masks,outside=legacy(g,r,s,d)
    grout=masks['Mastic'];patch=masks['Cold patch'];old=masks['Fissure']
    # Near road hardware keep the supplied utility ring at its original datum.
    cover=np.hypot(s-14.61,d-1.22)
    weight*=np.clip((cover-.412)/.095,0,1)
    wander=field(s,d,1.82,2.6,6578)*.054
    tracks=sum(np.exp(-((d-y+wander)/.27)**2)for y in [1.81,3.37,4.36,5.92])
    roll=field(s,d,1.29,.48,12)
    pump=field(s,d,.16,.11,292)
    pit=field(s,d,.044,.053,280)
    fine=field(s,d,.013,.0082,39)
    dust=np.exp(-d.clip(0)/.135)*np.clip(.71+.26*pump+.23*pit,0,1.3)
    strip=field(s,d,2.41,.135,10)
    # Existing edge, binder segregation, rolling and wheel compaction.
    loss=np.clip(.32*pump-.25*pit+.33*tracks+.48*dust-.21,0,1)
    voids=np.clip(-fine-.61,0,1.6)*loss
    scour=np.clip((.032+.011*pit+.009*fine-d)/.029,0,1)*np.clip(d/.009,0,1)
    h=profile(s,d)
    mm=.84*roll+.91*pump+.51*pit+.27*fine+.97*h-3.2*tracks-2.9*voids
    mm-=scour*(4.7+1.35*pit)
    mm+=1.1*strip+.7*grout-old*(2.3+.85*pit)
    # Read the fracture grid on its own native metric coordinates.
    depth,shade,broken=road_network.evaluate(s,d)
    mm-=depth*1000+broken*(1.7*fine-2.2*h)
    # Coat and roll the original repair footprints. Asphalt fills old
    # cracks within the repair. A thin seal remains at the cutback edge.
    fill=np.clip((patch-.29+.054*pit+.086*fine)*2.6,0,1)
    tar=4*fill*(1-fill)
    mm=mm*(1-fill)+fill*(1.9+.48*roll+.52*pump+.21*pit+.51*h)-1.65*tar
    # Preserve the surveyed drain line. Suppress upward excursions beside debris.
    mm=np.minimum(mm,2.2+np.minimum(6,np.maximum(0,d*40)))
    p[:,2]+=.001*weight*mm
    # Never count old overlay fissures as a second road surface.
    intensity=.82+.056*roll+.068*pump+.065*pit+.038*fine+.053*strip-.09*tracks
    intensity+=.30*dust-.21*voids-.36*scour-.23*grout-.34*old
    intensity*=1-shade
    intensity=intensity*(1-fill)+(.89+.048*pit+.046*strip+.058*pump)*fill-.42*tar
    colors=intensity[:,None]*np.stack([1+.13*dust+.04*patch,1+.022*dust,1-.15*dust-.06*patch],1)
    colors=np.clip(colors,.025,1)
    repaired=fill[ids].mean(1)>.5
    # Both finishes share every boundary vertex. Compact only the index
    # domain of the new asphalt so neither GPU mesh needs duplicate faces.
    print('Repair faces',repaired.sum(),flush=True)
    np.save(basepath/'repairs.npy',repaired)
    # Check projected area without evaluating height. Moving along the
    # vertical cannot flip a projected edge or create a second layer.
    a=abs(area(tri)).sum()/2
    b=sum(abs(area(p[ix])).sum()/2 for ix in np.array_split(ids,16))
    assert abs(a-b)<.0001,(a,b)
    pos=world(p);norm=normal(pos,ids);tex=uv(s,d)
    assert np.isfinite(norm).all() and np.isfinite(pos).all() and (abs(norm).sum(1)>.75).all()
    print('Area',a,b,'height range mm',mm.min(),mm.max(),flush=True)
    np.savez(basepath/'surface.npz',pos=pos.astype('f'),norm=norm.astype('f'),tex=tex.astype('f'),colors=colors.astype('f'),faces=ids.astype('I'),keep=f[~use].ravel(),a=outside[0],b=outside[1],c=outside[2])
    report=dict(oldArea=float(a),newArea=float(b),count=len(ids),points=len(p),lowest=float(p[:,2].min()),highest=float(p[:,2].max()),oldFaces=len(tri))
    (basepath/'surface.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':build()
