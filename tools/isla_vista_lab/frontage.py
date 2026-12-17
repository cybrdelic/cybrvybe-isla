"""Unify 6570 walk and cast curb and reconstruct the surveyed wall profile."""
import shutil
from profile6570 import *
from growth import lab,unit
from finish_grade import maps,N,pitch
from scipy.ndimage import map_coordinates, gaussian_filter
from scipy.spatial import Delaunay
from tissue import grid_mesh
import tooling
def world(p):
    xy=origin+p[:,:1]*XH+p[:,1:2]*YH
    return np.c_[xy[:,0],p[:,2],-xy[:,1]]
def sample(q,uv):
    return map_coordinates(q,[uv[:,1]*N-.5,uv[:,0]*N-.5],mode='grid-wrap',order=1)
def refine(tris,step,detail=False):
    # Longest-edge bisection. Shared edges use identical midpoints.
    final=[]
    for _ in range(24):
        d=((tris-np.roll(tris,-1,axis=1))**2).sum(2)
        if detail:
            # A midpoint has the same target spacing on either side of
            # a shared edge. Increase density at the west palm and curb.
            mid=(tris+np.roll(tris,-1,axis=1))*.5
            dx=np.maximum(0,np.abs(mid[:,:,0]-8.23)-.44)
            dy=np.maximum(0,np.abs(mid[:,:,1]+8.90)-1.74)
            bound=np.minimum(step,.0064+.029*np.hypot(dx,dy))
            d=d/(bound*bound)
        cut=np.max(d,axis=1)>(1 if detail else step*step)
        final.append(tris[~cut])
        if not cut.any():break
        q=tris[cut];k=np.argmax(d[cut],axis=1);idx=np.arange(len(k))
        a=q[idx,k];b=q[idx,(k+1)%3];c=q[idx,(k+2)%3];m=(a+b)*.5
        tris=np.concatenate([np.stack([a,m,c],1),np.stack([m,b,c],1)])
    else:raise ValueError('refinement')
    points,f=np.unique(np.vstack(final).reshape(-1,3).round(6),axis=0,return_inverse=True)
    return points,f.reshape(-1,3)
def normal(p,f):
    out=np.zeros_like(p)
    for start in range(0,len(f),45000):
        ix=f[start:start+45000]
        a,b,c=p[ix].transpose(1,0,2)
        n=np.cross(b-a,c-a)
        for i in ix.T:np.add.at(out,i,n)
    return unit(out)
def renderwall(p,mineral=True):
    # The original survey consists of 303 measured stations and 13
    # perimeter locations per station. Keep both irregular ends.
    station=np.rint((p[:,0]+1)*302/23.69).astype(int)
    sections=[]
    for i in range(303):
        q=np.unique(p[station==i].round(5),axis=0)
        assert len(q)==13,(i,len(q))
        # Sweep from the foot of the rendering up across the cap and back.
        feet=q[q[:,2]<-.30]
        assert len(feet)==2
        sections.append(np.vstack([feet[feet[:,1].argmin()],q[q[:,2]>=-.30],feet[feet[:,1].argmax()]]))
    sections=np.array(sections)
    # Replace projecting stock reveal by a continuously floated arris.
    # Use the original surveyed footprint, top variation and crossfall.
    profile=np.array([[0,0],[0,.73],[0,.91],[0,.963],[.006,.978],[.019,.989],[.041,.996],[.088,1],[.92,.997],[.966,.992],[.992,.978],[1,.952],[1,.77],[1,0]])
    widths=np.linalg.norm(np.diff(profile,axis=0)*[.28,.53],axis=1)
    spacing=np.asarray([.0032,.0025,.002,.0019,.0019,.0019,.0028,.006,.004,.004,.004,.009,.012]) if mineral else .009
    interp=np.concatenate([i+np.arange(n)/n for i,n in enumerate(np.ceil(widths/spacing).astype(int))]+[np.array([len(profile)-1])])
    a,t=np.array([np.interp(interp,np.arange(len(profile)),c) for c in profile.T])
    front=sections[:,0];back=sections[:,-1]
    ztop=sections[:,:,2].max(1)
    xs=np.linspace(0,302,3021)
    if mineral:
        stations=np.r_[np.arange(-1,6.8,.007),np.arange(6.8,9.68,.0026),np.arange(9.68,22.69,.007),22.69]
        xs=np.interp(stations,[-1,22.69],[0,302])
    def lerp(v):return np.interp(xs,np.arange(303),v)[:,None]
    x=lerp(front[:,0])+np.zeros_like(t)
    y=lerp(front[:,1])*(1-a)+lerp(back[:,1])*a
    z=(1-t)*(lerp(front[:,2])*(1-a)+lerp(back[:,2])*a)+t*(lerp(ztop)-a*.003)
    table=np.stack([x,y,z],2)
    f=grid_mesh(table)
    tri=np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]])
    # Close end returns along the same contour.
    end=Delaunay(np.c_[a,t]).simplices
    if mineral:
        # Coordinates are right handed. The street sees the negative Y
        # side. The first cap faces negative X and the last positive X.
        tri=tri[:,::-1]
        end=end[:,::-1]
    tri=np.vstack([tri,end,end[:,::-1]+(len(xs)-1)*len(t)])
    lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(table[0],axis=0),axis=1))]
    uv=np.stack([x,np.broadcast_to(lengths,z.shape)],2).reshape(-1,2)/pitch
    pts=table.reshape(-1,3)
    nor=normal(pts,tri)
    if mineral:
        pts,uv,col=tooling.wall(pts,nor,uv[:,1]*pitch)
        return pts,tri,uv,col
    q=np.load(maps/'ochre-mm.npy')
    relief=sample(gaussian_filter(q,3.,mode='wrap'),uv)*.001
    rng=np.random.default_rng(65170)
    xx,yy,zz=pts.T
    # Capillary band at grade, splash erosion and isolated spalls. Expose
    # cooler cement where the colored finish separates from the base coat.
    rough=sample(q,uv)
    foot=np.maximum(0,zz+.313)
    salt=np.clip((.053+.017*rough+.009*np.sin(5*xx)-foot)/.043,0,1)
    loss=np.zeros(len(pts))
    for cx,cz,size in zip(rng.uniform(-1,22.69,65),rng.uniform(.068,.149,65),rng.uniform(.006,.028,65)):
        I=np.flatnonzero((abs(xx-cx)<.055)&(zz>.026))
        dist=np.hypot((xx[I]-cx)/size,(zz[I]-cz)/(.61*size))
        loss[I]=np.maximum(loss[I],np.clip((1-dist)*2+.37*rough[I],0,1))
    step=relief+.00059*np.sin(7.6*xx+6*zz)-.0024*salt-.0058*loss
    col=np.array([.78,.52,.37])*(.96+.068*rough)[:,None]
    col*=1-salt[:,None]*[.53,.44,.32]
    col*=1-loss[:,None]*[.69,.43,.17]
    pts=pts+step[:,None]*nor
    assert pts.reshape(len(xs),-1,3)[:,0,2].max()<-.35
    return pts,tri,uv,col
def publish(g,write,dest,mineral=True,curb_only=None):
    old,read=get(source)
    mat={}
    for kind in ['ochre','broom','rolled']:
        textures=[]
        for channel in ['color','normal','mr']:
            file=kind+'-'+channel+'.png'
            shutil.copyfile((tooling.work if mineral else maps)/file,dest/'maps'/file)
            textures.append(dict(index=len(g['textures'])))
            g['textures'].append(dict(source=len(g['images'])))
            g['images'].append(dict(uri='maps/'+file))
        mat[kind]=len(g['materials'])
        g['materials'].append(dict(name='6570 '+kind,doubleSided=True,normalTexture=textures[1],
            pbrMetallicRoughness=dict(baseColorTexture=textures[0],metallicRoughnessTexture=textures[2],baseColorFactor=[1.,1.,1.,1.],metallicFactor=0.,roughnessFactor=1.)))
    log={}
    def emit(kind,p,f,uv,col):
        if mineral:
            from spall import break_edge
            break_edge(kind,p,col)
        p=world(p);n=normal(p,f);n[np.linalg.norm(n,axis=1)<.9]=[0,1,0]
        assert f.max()<len(p)
        log[kind]=log.get(kind,0)+len(f)
        return dict(material=mat[kind],indices=write(f.ravel()),attributes=dict(POSITION=write(p),NORMAL=write(n),TEXCOORD_0=write(uv),COLOR_0=write(col.clip(.01,1))))
    def node(name):return next(a for a in g['nodes'] if a['name']==name)
    def mesh(n):
        assert np.allclose(np.reshape(n['matrix'],(4,4)),np.eye(4))
        assert sum(a['mesh']==n['mesh']for a in g['nodes'])==1
        return g['meshes'][n['mesh']]
    def fetch(n,p):
        return local(n,read(p['attributes']['POSITION'])),read(p['indices']).reshape(-1,3)
    # Remove only the duplicate 6570 paving and the corresponding cut edges
    # in the district-wide returns. Retain a valid node for the new finish.
    n=node('6570 / custom masonry.002');dup=mesh(n)
    ep,ef=fetch(n,dup['primitives'][0])
    log['obsolete']=len(ef)
    wall=node('6570 / Capped garden wall');wm=mesh(wall)
    p,_=fetch(wall,wm['primitives'][0])
    if curb_only is None:
        wallGeo=renderwall(p,mineral)
        wm['primitives']=[emit('ochre',*wallGeo)]
        np.savez(maps/'wall.npz',p=wallGeo[0],f=wallGeo[1])
        del wallGeo
    a=.17665
    n=node('G | Paving edge returns')
    for prim in mesh(n)['primitives']:
        p,f=fetch(n,prim)
        from scipy.spatial import cKDTree
        dist=cKDTree(ep[:,:2]).query(p[:,:2])[0]
        match=(dist[f]<.001).all(1)
        log['oldReturns']=int(match.sum())
        prim['indices']=write(f[~match].ravel())
    n=node('G | Tooled perimeter')
    for prim in mesh(n)['primitives']:
        p,f=fetch(n,prim)
        x,y,z=p[f].mean(1).T
        # Remove the straight scores left by the first, offset sidewalk.
        mask=(x> -1.09)&(x<22.41)&(y+.124*x> -7.97)&(y+.124*x< -5.89)
        # The roadway-aligned scores share the old panel axes but not the
        # widened panel elevations. The new joints have their own recess.
        s=x-a*y;d=y+a*x
        mask|=(s>-.198)&(s<24.78)&(d>-8.58)&(d< -7.)
        log['oldScores']=log.get('oldScores',0)+int(mask.sum())
        if mask.any():prim['indices']=write(f[~mask].ravel())
    # Clip the two driveway strips meeting the back line of the old walk.
    # They are buried under the courtyard. Keep their inland continuation.
    n=node('G | Driveway entries')
    for prim in mesh(n)['primitives']:
        p,f=fetch(n,prim);x,y,z=p.T
        mask=(x>11)&(x<16)&(abs(y+a*x+7.1815)<.002)
        if mask.any():
            p[mask,1]=-6.24-.1182*x[mask]
            prim['attributes']['POSITION']=write(world(p))
    extras=[]
    for name in ('G | Tooled panels','G | Rolled gutter and returns'):
        n=node(name);m=mesh(n)
        for prim in m['primitives']:
            p,f=fetch(n,prim)
            v=p[f].mean(1);x,y,z=v.T
            d=y+a*x;s=x-a*y
            walk='Tooled' in name
            use=(s>-.198)&(s<24.78)&(d>-9.21)&(d< -7.)
            if not use.any():continue
            kind=g['materials'][prim['material']]['name']
            prim['indices']=write(f[~use].ravel())
            tris=p[f[use]]
            x,y,z=tris.transpose(2,0,1)
            s=x-a*y;d=y+a*x
            # Restore the continuous walk behind the wall. The old dropped
            # crossover ran into solid masonry. Preserve the road flow line.
            cut=(s>10.30)&(s<20.85)
            r=.0127
            if walk:
                # Keep the gutter seam fixed. Widen the entire tooled panel,
                # including recesses and crack edges, to the wall footprint.
                x,y,z=tris.transpose(2,0,1)
                s=x-a*y;d=y+a*x
                back=-6.331+(a-.11817)*(s+a*d)/(1+a*a)
                weight=np.clip((d+8.579)/1.3975,0,1)
                shift=weight*(back+7.1815)
                shift*=np.clip((s+.198)/.74,0,1)*np.clip((24.78-s)/.69,0,1)
                gap=np.maximum(0,np.abs(tooling.joint_offset(s))-.00458)
                edge=r-np.sqrt(np.maximum(0,r*r-np.maximum(0,r-gap)**2))
                top=-.3204+.00855*(d+8.579)
                if kind=='Ash':top-=.012
                elif kind=='Fissure':top+=.00055
                else:top-=np.minimum(.009,edge)
                z[:]=top
                if mineral:
                    # The panel station is x - a*y. Move along its normal
                    # (a,1) until y + .11817*x meets the wall. The same
                    # transform applies to the joint seal and both lips.
                    along=shift/(1+a*.11817)
                    x+=a*along;y+=along
                    assert np.max(np.abs(s-(x-a*y)))<1e-7
                    z+=shift*.007
                else:
                    y+=shift;z+=shift*.007
            elif kind in ('Kerb','Ash'):
                # Recover stations on the existing rolled crest by their
                # transverse offsets. The small vertical offset at ends of
                # the pour is the formed contraction joint.
                atNose=(d> -8.762)&cut
                curve=np.interp(d,[-8.755,-8.748,-8.739,-8.727,-8.605,-8.588,-8.579],
                                  [-.339,-.328,-.322,-.320,-.321,-.325,-.330])
                z[atNose]=curve[atNose]-(.010 if kind=='Ash' else 0.)
            # Remove the old detached crack decal on the displaced surface.
            if mineral and walk and kind=='Fissure':continue
            if kind in ('Ash','Fissure'):
                index=write(world(tris.reshape(-1,3)))
                attrs=dict(POSITION=index)
                for key,k in prim['attributes'].items():
                    if key=='POSITION':continue
                    attrs[key]=write(read(k).reshape(len(p),-1)[f[use].ravel()])
                extras.append(dict(attributes=attrs,indices=write(np.arange(tris.size//3)),material=prim['material']))
                continue
            finish='broom' if walk else 'rolled'
            if mineral:
                if curb_only is not None and walk:continue
                pts,faces=refine(tris,.029 if walk else .022,True)
                uv,col=tooling.concrete(pts,walk)
                if curb_only is not None:
                    curb_only(pts,faces,uv,col)
                    continue
                extras.append(emit(finish,pts,faces,uv,col))
                continue
            pts,faces=refine(tris,.043 if walk else .024)
            x,y,z=pts.T;d=y+a*x;s=x-a*y
            uv=np.c_[s/1.015,d/1.015+(z+.32)*(.08 if walk else .83)]/pitch
            q=np.load(maps/(finish+'-mm.npy'))
            rough=sample(q,uv)
            col=np.ones_like(pts)
            if walk:
                col*=(.55+.042*np.sin(np.floor((s+.2)/1.3144)*16.4))[:,None]*[1.,.93,.83]
                col*=1-.52*np.exp(-np.maximum(0,-6.331-.11817*x-y)/.065)[:,None]
                gap=np.abs((s+.1984+.6572)%1.3144-.6572)
                col*=1-.53*np.exp(-gap/.017)[:,None]
                col*=1-.53*np.exp(-np.abs(d+8.579)/.021)[:,None]
                z+=np.clip((z+.328)/.013,0,1)*(.00063*rough+.00086*np.sin(2*x+6*y))
            else:
                nose=np.exp(-((d+8.729)/.061)**2-((z+.343)/.041)**2)
                damage=np.maximum(0,.46*rough+.36*np.sin(22*s)+.33*np.sin(17*s+8*z))
                wear=nose*(.0039*damage+.0018)
                y+=wear
                z-=wear+.00086*rough
                grime=np.clip((-z-.346)*6,0,1)
                col*=(.57-.34*grime+.14*rough-.24*damage*nose)[:,None]
            extras.append(emit(finish,pts,faces,uv,col))
    if curb_only is not None:return
    assert len(extras)>2 and log['oldReturns']>0
    dup['primitives']=extras
    (maps/'export.json').write_text(json.dumps(log,indent=2))
    print(log,flush=True)
if __name__=='__main__':
    g,_=get(source)
    def count(v):return 0
    (maps/'check/maps').mkdir(exist_ok=True,parents=True)
    publish(g,count,maps/'check')
