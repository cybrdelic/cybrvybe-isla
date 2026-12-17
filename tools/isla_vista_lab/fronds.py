"""Plication domains and leaf bases. Uses existing crowns, nodes and rigidities."""
from growth import lab,unit
from biomechanics import RIB,tissue,strips
from tissue import store_mesh
from scipy.ndimage import gaussian_filter1d
import numpy as np,sys,json

def develop(tag,save=True):
    m=dict(np.load(lab/(tag+'.npz')))
    data=np.load(lab/(tag+'-mesh.npz'))
    week={'mid':131,'young':89}.get(tag,len(m['history']))
    seed=int(m['seed']);rng=np.random.default_rng(669+seed)
    S=float(m['span']);age=m['ages'];opened=m['opened']
    count=len(age)
    rib=data['ribP'].astype(float).reshape(count,37,len(RIB),3)
    # Recover the actual bent neutral axis from corresponding profile landmarks.
    x=unit(rib[:,:,6]-rib[:,:,0])
    y=unit(rib[:,:,8]-rib[:,:,3])
    p=rib[:,:,3]+.54*m['D'][:,:,None]*y
    tan=unit(np.gradient(p,axis=1))
    n=unit(np.cross(tan,x))
    model={}
    # Continue the living petiole back down to its own node. The outer
    # keel follows the stem. Two margins wrap around it, then converge
    # into the lips of the original grooved load-bearing cross section.
    cyl=data['stemP'].reshape(-1,385 if seed==70 else 209,3)[:,:-1,:]
    stemz=cyl[:,:,2].mean(1)
    # Exposed tissue between retained bases weathers from the same attachments.
    # Tannins collect at old collars. Use the original stem and boot positions.
    shell=data['stemC'].reshape(len(stemz),-1,3).copy()
    bleached=1-np.exp(-np.maximum(0,stemz)/.33)
    death=m['shed'];levels=m['events'][(death>=0)&(death<week),2]
    if len(levels):
        exposure=np.exp(-np.abs(stemz[:,None]-levels).min(1)/.083)
        shell*=1-(exposure*(.57+.43*bleached))[:,None,None]*[.53,.64,.74]
    model['stemC']=shell.reshape(-1,3)
    layer=np.load(lab/(tag+'-mantle.npz'))
    if 'bootC' in layer:
        color=layer['bootC'].copy()
        uv=layer['bootU']
        stain=np.exp(-np.maximum(0,uv[:,1])/.087)
        color*=1-stain[:,None]*[.32,.41,.46]
        model['bootC']=color
    insert=m['events'][np.searchsorted(m['events'][:,0],week-age),2]
    u=RIB[:,0];k=RIB[:,1]
    z0=insert[:,None,None];zt=p[:,0,2,None,None]
    t=np.linspace(0,1,21)[None,:,None]
    az=m['angle'][:,None,None]
    angle=az+u*(1.23-.94*t**1.4)
    z=z0+(zt-z0)*t+(.093*S/3)*u**2*(1-t)
    col=np.rint(angle*cyl.shape[1]/(2*np.pi)).astype(int)%cyl.shape[1]
    row=np.searchsorted(stemz,z).clip(1,len(stemz)-1)
    mix=(z-stemz[row-1])/(stemz[row]-stemz[row-1])
    r=np.linalg.norm(cyl[row-1,col,:2]*(1-mix[...,None])+cyl[row,col,:2]*mix[...,None],axis=-1)
    r+=(.002+.017*(.5-k)*(1-.73*u*u)+.012*t)*np.minimum(1,t*6)*S/3
    skirt=np.stack([r*np.cos(angle),r*np.sin(angle),z],3)
    tie=rib[:,2:3]
    lead=tie-(rib[:,3:4]-tie)*(1-t[...,None])*1.48
    s=np.clip((t-.44)/.56,0,1)
    lam=(s*s*(3-2*s))[...,None]
    skirt=skirt*(1-lam)+lead*lam
    stalk=np.concatenate([skirt[:,:-1],rib[:,2:]],1)
    # Crease and exposure gradients run along the same material coordinates.
    q0=np.linspace(0,1,stalk.shape[1])[None,:,None]
    maturity=np.clip((age-35)/40,0,1)[:,None,None,None]
    base=(1-np.minimum(q0*3,1))[...,None]
    hue=np.array([.32,.52,.105])+base*(np.array([-.057,-.225,-.024])+maturity*[.21,-.108,.008])
    hue=hue*(1-.41*abs(u[None,None,:,None])**4)
    uv=np.zeros((*stalk.shape[:-1],2));uv[...,0]=np.arange(len(k))*.039;uv[...,1]=q0*S*1.6
    store_mesh(model,'rib',stalk,uv,hue)
    # Neighboring folds share one longitudinal growth field. Separation
    # advances through the spear from its tip. Cross-fold opening relaxes
    # the V, reducing the second moment of a maturing lamina.
    folds=int(26*S)
    idx,j,face=np.indices((count,folds,2)).reshape(3,-1)
    sign=2*face-1
    def linked(scale):
        f=gaussian_filter1d(rng.normal(size=(count,folds,2)),scale,axis=1)
        return (f/f.std()).ravel()
    vigor=linked(4.2);rank=linked(1.2);spacing=np.clip(1+.163*rank+.105*vigor,.52,1.5)
    raw=spacing.reshape(count,folds,2)
    distance=(raw.cumsum(1)-raw*[.72,.29])/raw.sum(1,keepdims=True)
    q=.163+.831*distance.ravel()
    def interp(v):
        a=q*36;b=a.astype(int)
        return v[idx,b]+(v[idx,b+1]-v[idx,b])*(a-b)[:,None]
    joint=np.where((sign>0)[:,None],interp(rib[:,:,6]),interp(rib[:,:,0]))
    up=unit(interp(n));side=unit(interp(x))*sign[:,None];axis=unit(interp(tan))
    agei=age[idx];water=m['waterIndex'][idx]
    sep=np.clip(opened[idx]*(1.55+.69*q)-.128*(1-q)+.034*vigor,.012,1)
    sep=sep*sep*(3-2*sep)
    fan=(1.36-.78*q**2+.096*vigor+.051*rank)*sep**.46
    rake=sep*(.34+.192*rank+.135*linked(6)-.24*q-.21*np.clip((agei-37)/29,0,1))
    start=unit(axis*np.cos(fan)[:,None]+(side*np.cos(rake)[:,None]+up*np.sin(rake)[:,None])*np.sin(fan)[:,None])
    span=np.clip(.98+.084*vigor+.046*rank,.65,1.19)
    drying=np.clip((agei-44)/35+.056*linked(2),0,1)
    length=(.062+.193*np.sin(np.pi*q)**.79)*S*(1-.74*q**5)*(.18+.82*opened[idx])*span
    # Exposed margins lose distal tissue first.
    loss=drying**1.6*np.maximum(0,-rank-.9)*.22
    length*=np.maximum(.43,1-loss)
    width=.0142*S/3*(.56+.44*opened[idx])*np.clip(spacing,.74,1.28)
    thick=.00021*(.88+.37*water)*(1-.3*drying)
    relief=np.clip(.85-.52*sep+.045*vigor,.19,.93)
    foldsX=np.array([-1.,-.17,0,.17,1.])
    foldsY=np.array([.68,-.18,-.32,-.18,.68])
    shape=relief[:,None]*foldsY
    seg=np.hypot(np.diff(foldsX),np.diff(shape,axis=1))
    center=(shape[:,1:]+shape[:,:-1])/2
    neutral=(center*seg).sum(1,keepdims=True)/seg.sum(1,keepdims=True)
    I=(seg*((center-neutral)**2+np.diff(shape,axis=1)**2/12)).sum(1)
    EI=tissue(water,agei,.28)*I*thick*width**3
    s=np.linspace(0,1,17)
    wind=5 if tag=='wind' else 0
    gravity=0. if tag=='weightless' else 9.81
    load=np.stack([.25*wind**2*width,np.zeros_like(width),-gravity*(640+243*water)*thick*width*seg.sum(1)],1)
    path=strips(joint,start,length,EI[:,None]*(1-.8*s[1:])**2,load,0.,links=16)
    tangent=unit(np.gradient(path,axis=1))
    # Parallel transport the initial fold frame down each bent strip.
    across=np.empty_like(tangent);across[:,0]=unit(np.cross(tangent[:,0],up))
    for i in range(1,len(s)):
        d=tangent[:,i]
        across[:,i]=unit(across[:,i-1]-d*(across[:,i-1]*d).sum(1,keepdims=True))
    second=unit(np.cross(across,tangent))
    twist=(.19*rank+.28*linked(5)+.29*drying)[:,None,None]*s[None,:,None]**1.41
    across=across*np.cos(twist)+second*np.sin(twist)
    second=unit(np.cross(across,tangent))
    taper=np.sin(np.pi*(.10+.90*s))**.58
    taper[-1]=.026;taper[0]=.055
    profile=foldsX[:,None]*across[:,:,None]+(shape-shape[:,2:3])[:,None,:,None]*second[:,:,None]
    blade=path[:,:,None]+(width[:,None]*taper)[...,None,None]*profile
    uv=np.zeros((*blade.shape[:-1],2))
    uv[...,0]=.5+.48*foldsX
    uv[...,1]=length[:,None,None]*s[None,:,None]/.76+rng.random(len(q))[:,None,None]
    loss=np.clip(drying[:,None,None]*(s[None,:,None]**3*1.74+.16)+.06*vigor[:,None,None],0,1)
    color=([.119,.291,.042]+loss[...,None]*[.308,-.116,.012])*(.83+.085*vigor+.051*rank)[:,None,None,None]
    color=color*(1+.29*(foldsX==0)[None,None,:,None]-.106*abs(foldsX)[None,None,:,None])
    store_mesh(model,'leaf',blade,uv,color)
    err=np.max(abs(np.linalg.norm(np.diff(path,axis=1),axis=2)-length[:,None]/16))
    assert err<1e-8 and all(np.isfinite(v).all() for v in model.values())
    assert np.max(abs(blade[:,0,2]-joint))<1e-7
    if save:np.savez(lab/(tag+'-fronds.npz'),**model)
    stats=dict(pinnae=len(q),maxLengthErrorM=float(err),meanDropM=float(np.mean((joint+start*length[:,None]-path[:,-1])[:,2])),spacingsCV=float(spacing.std()/spacing.mean()))
    (lab/(tag+'-fronds.json')).write_text(json.dumps(stats,indent=2))
    print(tag,stats,flush=True)
if __name__=='__main__':
    for key in sys.argv[1:]:develop(key)
