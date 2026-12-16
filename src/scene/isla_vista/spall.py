"""Loss of material at convex edges and contraction joints. Local coordinates are metres."""
import numpy as np
from tooling import field, joint_offset, PANEL_ORIGIN, PANEL_PITCH

def break_edge(kind,p,col):
    x,y,z=p.T
    wall=kind=='ochre'
    rng=np.random.default_rng(8791 if wall else 2846)
    if kind=='broom':return joint_loss(p,col)
    # Work in the plane of the arris. u measures location along the
    # edge, v runs from the fascia across the top, r is recession.
    u=x.copy() if wall else x-.17665*y
    inward=(y+.11817*x+6.331) if wall else (y+.17665*x+8.756)
    down=(.143-z) if wall else (-.32-z)
    v=(inward-down)*.70710678
    r=(inward+down)*.70710678
    candidate=np.flatnonzero((abs(v)<.13)&(r<.115)&(r>-.012))
    a,b=u[candidate],v[candidate]
    boundary=np.zeros_like(a)
    # Local stress concentrations leave a main shear surface and
    # adjoining smaller facets. Patches include undamaged intervals.
    sites=[(8.16,.102,.026),(8.52,.031,.012),(3.22,.067,.021)] if wall else [
        (10.241,.134,.054),(10.113,.087,.028),(9.61,.051,.019),
        (6.265,.158,.031),(14.25,.098,.033),(17.34,.135,.027),(20.8,.055,.018)]
    for c in rng.uniform(.04,22.43,29 if wall else 17):
        w=rng.uniform(.018,.095)
        sites.append((c,w,rng.uniform(.009,.013)+w*.14))
    for center,width,depth in sites:
        i=np.flatnonzero(abs(a-center)<width*1.9)
        if not len(i):continue
        for part in range(7):
            f=1 if not part else rng.uniform(.19,.64)
            cx=center if not part else center+width*rng.uniform(-1.14,1.14)
            cy=rng.uniform(-.56,.49)*depth
            dx=(a[i]-cx)/(width*f)
            dy=(b[i]-cy)/(depth*rng.uniform(1.14,2.3)*f)
            tilt=rng.uniform(-.45,.45)
            # Different split planes at oblique angles truncate the
            # aggregate face and set the remaining section of cover.
            plane=1-rng.uniform(-.23,.22)*dx-rng.uniform(-.32,.22)*dy
            tip=np.minimum(plane,2.15-1.82*abs(dx+tilt*dy)-.64*abs(dy))
            tip=np.minimum(tip,1.7-1.41*abs(dy-.41*dx))
            boundary[i]=np.maximum(boundary[i],depth*f*tip)
    bonded=np.flatnonzero(boundary>0)
    i=candidate[bonded]
    grain=field(u[i],v[i],.006,.005,1223)
    crack=field(u[i],v[i],.018,.013,931)
    # Grain-scale variation is bounded by the exposed aggregate. Deep
    # breakage should not amplify each pore into a deep crater.
    target=boundary[bonded]*np.clip(.975+.025*grain+.047*crack,.83,1.12)
    if not wall:
        # Breaks expose a relatively flat split facet. Coarse aggregate
        # interrupts the perimeter, away from the interior fracture plane.
        edge=field(u[i],v[i],.026,.011,264)
        target+=np.clip((target-r[i]+.003)/.008,0,1)*(.0027*edge+.00105*grain)
    delta=.78*np.maximum(0,target-r[i])
    # Translation along the inward bisector preserves (u,v). For fixed
    # u,v, dr_new/dr >= 0.22, so two depths cannot swap order.
    q=delta/np.sqrt(2)
    if wall:p[i,1]+=q
    else:
        p[i,0]+=.17665*q/(1+.17665**2)
        p[i,1]+=q/(1+.17665**2)
    p[i,2]-=q
    expose=np.clip(delta/.0038,0,1)
    substrate=(np.array([.217,.301,.410]) if wall else np.array([.333,.329,.325]))
    color=substrate[None,:]*np.clip(1+.14*grain+.09*crack,.48,1.44)[:,None]
    if not wall:
        rim=np.exp(-np.maximum(delta-.001,0)/.003)
        color*=np.clip(.78-.24*rim+.095*edge,.39,1.02)[:,None]
    col[i]=col[i]+expose[:,None]*(color-col[i])
    return delta

def flake(gap,lateral):
    # Tilt is only defined on the chip face. Extrapolating shear well
    # beyond it reverses the slope and cuts a second, parallel channel.
    slope=.94+.27*np.clip(gap,-1,1)
    return np.clip(1.13-lateral*slope-.61*abs(gap),0,1)

def joint_loss(p,col):
    # Compaction and shallow flaking just inside the tooled lip. Preserve
    # the joint bottom, curb contact and the separate recessed seal.
    x,y,z=p.T
    s=x-.17665*y;d=y+.17665*x+8.579
    index=np.rint((s-PANEL_ORIGIN)/PANEL_PITCH).astype(int)
    t=joint_offset(s)
    i=np.flatnonzero((abs(t)<.103)&(d>.023)&(d<2.15))
    u,v=t[i],d[i]
    loss=np.zeros_like(u)
    rng=np.random.default_rng(2834)
    for j in range(1,19):
        for center in ([.91,1.035,.71,.126,.219] if j==8 else rng.uniform(.08,2.1,rng.integers(0,3))):
            w=rng.uniform(.024,.068)
            side=1 if j==8 else rng.choice([-1,1])
            span=rng.uniform(.044,.129)
            if j==8 and center in (.91,.126):
                w,span=(.079,.086) if center==.91 else (.062,.047)
            gap=(v-center)/span
            lateral=(side*u-.005)/w
            plane=flake(gap,lateral)
            loss=np.maximum(loss,plane*(index[i]==j)*(side*u>0))
    rough=field(s[i],v,.008,.012,182)
    facets=field(s[i],v,.021,.029,455)
    # Flake away from the actual groove. Clip against the existing
    # recessed floor instead of carving another slot beside the groove.
    cut=np.clip(loss+.32*facets+.16*rough,0,1)*np.clip(loss*5,0,1)
    height=np.maximum(0,z[i]-(-.3204+.0076*v-.0118))
    amount=np.minimum(.009*cut,.91*height)
    p[i,2]-=amount
    col[i]*=np.clip(1.-.57*cut+.14*rough*cut,.31,1.05)[:,None]
    # Local hairline fissures branch from worn lips. The groove is cut
    # into the top vertices. No disconnected strip can hover above it.
    for j,side,origin,run,slope in [(8,1,.96,.41,.51),(8,1,1.015,.16,-.08),(7,-1,.39,.28,-.46),(5,1,1.43,.36,-.27),(10,-1,.45,.31,.92),(13,1,.24,.49,.7)]:
        x0=side*(s-(PANEL_ORIGIN+j*PANEL_PITCH))
        k=np.flatnonzero((x0>.004)&(x0<run)&(abs(d-origin)<.61))
        dist=x0[k];rng=np.random.default_rng(8938+int(origin*1000))
        curve=origin+dist*slope
        for scale,amp in [(.073,.018),(.023,.006),(.008,.0021)]:
            xp=np.arange(0,run+scale,scale)
            curve+=np.interp(dist,xp,rng.uniform(-amp,amp,len(xp)))
        damage=np.exp(-np.square((d[k]-curve)/(.0026+.0028*(1-dist/run))))*np.minimum(1,(run-dist)/.073)
        p[k,2]-=.0027*damage
        col[k]*=(1-.71*damage)[:,None]
    return amount
