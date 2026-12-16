"""Continuous world surfaces. All coordinates in metres."""
import numpy as np
from tooling import field
from road_survey import axes
def value(x,z,scale,seed):
    # Smooth non-periodic, signed noise. Never wrap the lattice to the UV tile.
    a=x/scale;b=z/scale
    i=np.floor(a).astype('int64');j=np.floor(b).astype('int64')
    a-=i;b-=j;a=a*a*(3-2*a);b=b*b*(3-2*b)
    def cell(i,j):
        k=(i*73856093+j*19349663+seed*83492791).astype('uint32')
        k=(k^(k>>16))*np.uint32(0x7feb352d)
        k=(k^(k>>15))*np.uint32(0x846ca68b)
        return (k^(k>>16)).astype('f')/2147483648.-1
    return (1-a)*((1-b)*cell(i,j)+b*cell(i,j+1))+a*((1-b)*cell(i+1,j)+b*cell(i+1,j+1))
def vehicle(s,d):
    # A distribution of axle widths, wheel wander, entrances and braking.
    # Independent lane histories remove the four constant parallel bands.
    load=np.zeros_like(s)
    for direction in [1,-1]:
        center=3.81-direction*(1.8+.26*np.sin(.035*s+direction))
        for k in range(7):
            p=k*2+12+direction
            lateral=.49*value(s,np.full_like(s,p),7.7,p)
            turn=np.clip(value(s,np.full_like(s,p),4.15,p+48),0,1)
            pressure=.43+.29*value(s,d,5.1,p)+.24*turn
            offset=abs(d-center-lateral-direction*.86*turn)
            load+=pressure*np.exp(-np.square((offset-.71-.037*k)/(.17+.019*k)))
    return np.minimum(load*.44,1)
def surface(x,z,s,d):
    load=vehicle(s,d)
    coarse=value(x,z,4.32,17);island=value(x,z,1.14,23)
    # Residual binder and fines concentrate in irregular areas near the edge.
    fines=np.clip(.36+island*.53+.28*coarse+.23*value(x,z,.28,931),0,1)
    exposure=np.clip(1-np.minimum(np.abs(d),np.abs(7.63-d))/.47,0,1)
    return .816+.048*coarse+.023*island+.02*value(x,z,.19,192)+.015*value(x,z,.054,238)-.069*load+.12*exposure*fines
def old_base(s,d):
    wander=field(s,d,1.82,2.6,6578)*.054
    tracks=sum(np.exp(-((d-y+wander)/.27)**2)for y in [1.81,3.37,4.36,5.92])
    return .82+.056*field(s,d,1.29,.48,12)+.068*field(s,d,.16,.11,292)+.065*field(s,d,.044,.053,280)+.038*field(s,d,.013,.0082,39)+.053*field(s,d,2.41,.135,10)-.09*tracks
def retone(local,p,color):
    result=color.copy()
    for j in range(0,len(local),130000):
        sl=slice(j,j+130000)
        s,d,h=axes(local[sl]);x,_,z=p[sl].T
        b=old_base(s,d)
        # Retain only the residual due to seals, visible aggregates and the
        # actual broken lip. Leave the repair triangles on their own finish.
        ratio=surface(x,z,s,d)/np.maximum(.32,b)
        result[sl]*=np.clip(ratio,.70,1.37)[:,None]
    return result.clip(.01,1)
def coordinates(p,uv,key,seed):
    x,y,z=p.T
    # Warp both axes in world space. Projected coordinates preserve
    # the unwrapped face chart on vertical returns and through corners.
    a=x+.431*y;b=z-.719*y
    u=uv[:,0].copy();v=uv[:,1].copy()
    for length,amp,n in [(1.65,.172,96),(.48,.033,214),(.174,.009,721)]:
        u+=amp*value(a,b,length,n+seed)
        v+=amp*value(b,-a,length,n+41+seed)
    return np.c_[u+seed*.073721,v-seed*.13065]
