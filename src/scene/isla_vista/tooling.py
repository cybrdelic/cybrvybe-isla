"""Nonperiodic, metre-space tool passes on the 6570 wall and concrete."""
import numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter1d
from mortar import scale,work,N

def field(s,d,u,v,seed):
    # Fixed world origin even across material boundaries. No tile wrapping.
    rng=np.random.default_rng(seed)
    x=(s+4)/u;y=(d+2)/v
    w=int(32/u)+8;h=int(10/v)+8
    # Sparse sampling for short correlation lengths avoids giant image grids.
    if w*h>2400000:
        def noise(i,j):
            k=(i*1597334677+j*3812015801+seed).astype('uint32')
            k=(k^(k>>16))*np.uint32(0x7feb352d)
            k=(k^(k>>15))*np.uint32(0x846ca68b)
            return ((k^(k>>16)).astype('f')/4294967296-.5)*3.45
        i=np.floor(x).astype('int64');j=np.floor(y).astype('int64')
        a=x-i;b=y-j;a*=a*(3-2*a);b*=b*(3-2*b)
        return ((1-a)*((1-b)*noise(i,j)+b*noise(i,j+1))+a*((1-b)*noise(i+1,j)+b*noise(i+1,j+1))).astype('f')
    return map_coordinates(rng.standard_normal((h,w),dtype='f'),[y,x],order=3,mode='nearest')
def coords(name,s,d):
    # Long-range shifts disturb the grain sampling phase without stretching
    # individual stones or turning the broom strokes along the walking line.
    a=.040 if name=='broom' else .063
    x=s+a*field(s,d,.77,1.09,183)+.009*field(s,d,.175,.32,123)
    y=d+.053*field(s,d,.68,.82,481)+.012*field(s,d,.19,.23,167)
    uv=np.stack((x,y),1)/scale[name]
    h=np.load(work/(name+'-mm.npy'),mmap_mode='r')
    detail=map_coordinates(h,[uv[:,1]*N-.5,uv[:,0]*N-.5],mode='grid-wrap',order=1)
    return uv,detail

def float_pass(s,d,grain):
    # Successive strokes rework earlier ones. A trapped grain scores a
    # tapered channel and pushes displaced plaster to its outer shoulder.
    rng=np.random.default_rng(657065)
    result=np.zeros_like(grain)
    pressure=result.copy()
    c=-1.3
    while c<23.1:
        c+=rng.uniform(.135,.29)
        I=slice(*np.searchsorted(s,[c-.48,c+.48]))
        x=s[I]-c
        radius=rng.uniform(.185,.432)
        z=d[I]-rng.uniform(.15,.46)+radius
        shift=rng.uniform(-.63,.63)
        X=x+shift*(z-radius)
        dist=np.hypot(X,z)
        rad=dist+.00065*grain[I]+.0018*np.sin(34*X+7*dist)
        a=np.arctan2(X,z)
        w=np.clip((1.07-np.abs(a))/.48,0,1)*np.clip((.174-np.abs(rad-radius))/.073,0,1)
        w*=np.clip((.46-np.abs(x))/.08,0,1)
        ticks=np.arange(860,dtype='f')
        marks=np.zeros_like(ticks)
        for r in rng.uniform(radius-.147,radius+.147,rng.integers(13,32))*1000:
            t=(ticks-r)/rng.uniform(.9,2.5)
            marks+=rng.uniform(.24,.98)*(.63*np.exp(-.64*(t-1.86)**2)-np.exp(-.71*t*t))
        groove=np.interp(rad*1000,ticks,marks)
        force=rng.uniform(.49,1.)
        result[I]=(1-.72*w)*result[I]+w*force*(groove+.30*np.exp(-((rad-radius-.113)/.011)**2))
        pressure[I]=(1-w)*pressure[I]+w*force
    return result,pressure

def finish_coat(s,d,grain,track,pressure,cream,drag):
    # Discretize the thin topcoat on the unfolded wall. A local high
    # spot meeting the float yields wet material to adjacent low spots.
    # Each edge transfers an equal volume between its two endpoints.
    width=np.flatnonzero(s!=s[0])[0]
    def grid(v):return v.reshape(-1,width)
    u=grid(s)[:,0];v=grid(d)[0]
    area=np.outer(np.gradient(u),np.gradient(v))
    bed=field(s,d,.027,.021,111)
    coarse=field(s,d,.0044,.0048,494)
    damp=field(s,d,.144,.128,88)
    suction=np.clip(.48+.18*bed-.20*damp+.095*drag,.02,.98)
    # The sponge contacts raised sand first. Dry islands grab the tool,
    # leaving short torn ridges. Damp areas can be worked over again.
    contact=np.clip(.54+.25*cream+.23*bed+.16*coarse-.35*suction+.58*pressure,0,1)
    film=grid(np.clip(2.35+.27*cream+.18*drag+.21*coarse+.34*bed,.7,4.1))
    substrate=grid(.46*bed+.23*drag+.15*coarse)
    flow=grid(contact*(1-.81*suction))
    init=np.sum(film*area)
    for _ in range(4):
        for ax,widths in [(0,np.diff(u)[:,None]),(1,np.diff(v)[None,:])]:
            before=(slice(None,-1),slice(None)) if ax==0 else (slice(None),slice(None,-1))
            after=(slice(1,None),slice(None)) if ax==0 else (slice(None),slice(1,None))
            delta=np.diff(substrate+film,axis=ax)
            flux=np.sign(delta)*np.maximum(abs(delta)-.065,0)*np.minimum(area[before],area[after])
            flux*=.33*np.minimum(1,.004/widths)*.5*(flow[before]+flow[after])
            flux=np.clip(flux,-.22*film[before]*area[before],.22*film[after]*area[after])
            film[before]+=flux/area[before];film[after]-=flux/area[after]
    err=abs(np.sum(film*area)-init)/init
    assert err<2e-6 and film.min()>0
    print('Float redistribution relative volume error',err,flush=True)
    # A grain rolls only while it stays trapped. The following wet pass
    # tends to fill that scratch and leave a flatter, paste-rich island.
    picked=np.clip((.46*drag+.58*coarse+.62*bed+.66*suction-.94)*1.17,0,1)
    shadow=np.clip(.92+.58*bed+.44*cream-.82*suction+.31*coarse,0,1)
    line=track*(.17+.98*shadow)
    coat=film.ravel()
    body=substrate.ravel()+coat-2.35
    height=.66*body+.97*line-.87*picked+.27*coarse-.39*contact+.64*grain-.17*pressure
    stain=.038*damp+.019*cream+.028*drag+.024*coarse-.128*picked+.041*line+.044*contact
    return height,stain,coat,coarse

def wall(pts,nor,d):
    s,y,z=pts.T
    assert np.all(np.diff(s)>=0) and np.median(nor[(d>.09)&(d<.38),1])<-.95
    uv,grain=coords('ochre',s,d)
    track,pressure=float_pass(s,d,grain)
    drag=field(s,d,.011,.007,282);cream=field(s,d,.087,.046,534)
    wet=field(s,d,.45,.21,917);patch=field(s,d,1.37,.52,753)
    height,stain,coat,coarse=finish_coat(s,d,grain,track,pressure,cream,drag)
    grade=z+.313-.004*(s-6)/8
    soak=np.clip((.060+.012*cream+.008*wet+.008*drag-grade)/.055,0,1)
    # Curling top edge loses render in thin irregular flakes, down to the
    # gray undercoat. Their footprint wraps around the floated profile.
    rng=np.random.default_rng(3006)
    loss=np.zeros_like(grain)
    for cx in rng.uniform(-1,22.69,87):
        I=slice(*np.searchsorted(s,[cx-.076,cx+.076]))
        w=rng.uniform(.006,.031);center=rng.uniform(.451,.568)
        q=np.hypot((s[I]-cx)/w,(d[I]-center)/(w*rng.uniform(.36,1.18)))
        loss[I]=np.maximum(loss[I],np.clip((1-q)*4+.72*drag[I]+.4*grain[I]+.62*coarse[I]-.82,0,1))
    # Coarser variation is actual geometry. Fine relief in the grain maps
    # remains visible in areas where vertex spacing exceeds a sand grain.
    edge=np.exp(-((d-.494)/.019)**2)
    erosion=np.clip((.74*coarse+.72*cream-.17*wet+.33*drag-.59)*edge,0,1)
    loss=np.maximum(loss,np.clip((erosion-.53)*1.8,0,1))
    runoff=np.clip(field(s,d,.021,.18,664)-.64,0,1)*np.exp(-np.maximum(0,.496-d)/.114)
    step=1.09*wet+height+.15*cream-1.4*soak-(coat+.54)*loss-1.18*erosion
    step*=np.clip((z+.38)/.07,0,1)
    col=np.outer(np.clip(.86+.041*patch+.03*wet+stain-.10*runoff,.44,1.06),[.93,.658,.478])
    col*=1-soak[:,None]*[.59,.48,.31]
    col=col*(1-loss[:,None])+loss[:,None]*[.246,.322,.441]
    return pts+(.001*step[:,None])*nor,uv,col

PANEL_ORIGIN=-.19860
PANEL_PITCH=1.314379
def joint_offset(s):
    return s-(PANEL_ORIGIN+PANEL_PITCH*np.rint((s-PANEL_ORIGIN)/PANEL_PITCH))

def concrete(p,walk):
    x,y,z=p.T
    s=x-.17665*y;d=y+.17665*x
    u=s/1.0155
    v=(d+8.579)/1.0155+(z+.32)*(.08 if walk else .88)
    uv,grain=coords('broom' if walk else 'rolled',u,v)
    grit=field(u,v,.012,.011,72)
    paste=field(u,v,.043,.062,670)
    water=field(u,v,.36,.46,791)
    flow=field(u,v,.86,.47,67)
    if walk:
        bay=(s-PANEL_ORIGIN)/PANEL_PITCH
        joint=np.abs(joint_offset(s))
        # Variable drag of each bristle group between passes. Compress
        # the finish within the edger's smooth margin at each joint.
        swept=u+.006*field(u,v,.337,.61,161)+.0013*field(u,v,.107,.17,681)
        pull=field(swept,v,.0058,.39,330)
        lip=np.clip((joint-.009)/.025,0,1)*np.clip((v-.006)/.03,0,1)
        # A broom has bundles of bristles. Broad pressure variation and
        # the weaker strokes between passes remain after filtering.
        bristle=field(swept,v,.0115,.168,586)
        pressure=np.clip(.82+.26*paste+.23*water,.17,1.3)
        drag=(.49*pull+.51*bristle)*lip*pressure
        depth=drag+.42*grain+.24*grit+.20*paste+.48*water+.64*flow
        pressed=np.clip((z+.329)/.008,0,1)*np.clip(v/.02,0,1)
        z+=.001*pressed*depth
        variation=np.random.default_rng(3634).uniform(-.048,.058,36)[np.floor(bay).astype(int)+3]
        stain=np.exp(-np.maximum(0,-6.331-.11817*x-y)/.102)*np.clip(.55+.14*paste+.19*water,0,.82)
        streak=np.clip(.028*grit+.021*paste+.029*water+.023*flow+.069*drag+.057*grain,-.21,.17)
        level=(.53+variation+streak)*(1-stain)*(1-.34*np.exp(-joint/.013))*(1-.48*np.exp(-np.abs(d+8.579)/.018))
        level*=1-.24*np.exp(-np.abs(d+8.579)/.107)*np.clip(.57+.21*water+.19*paste,0,1)
        col=level[:,None]*[1.,.966,.93]
    else:
        nose=np.exp(-((d+8.729)/.073)**2-((z+.343)/.054)**2)
        damage=np.clip(.25+.46*paste+.52*grit+.68*grain+.23*water,0,1.6)
        wear=nose*(.00135*damage+.0012)
        y+=wear+.00031*grit*np.clip((-z-.322)/.024,0,1)
        z-=wear+.00065*grain+.00031*grit+.0004*water
        grime=np.clip((-z-.337)*6.4,0,1)
        damp=np.clip(grime*(.76+.18*paste+.25*water)+.12*flow,0,1)
        level=.48-.22*damp+.071*grain+.033*water+.03*flow+.033*grit-.047*damage*nose
        level*=1-.23*np.exp(-abs(d+8.579)/.037)
        col=level[:,None]*[1.,.97,.948]
    return uv,col
