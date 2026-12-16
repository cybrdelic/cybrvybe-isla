"""Destructive testing coupons for a crushed-aggregate surface.
Three-dimensional polycrystalline fragmentation, pore filling and stripping.
Cross-sections through the exposed solid drive all texture channels."""
import numpy as np,cv2,json,time
from pathlib import Path
from scipy.ndimage import distance_transform_edt, gaussian_filter
from numba import njit
out=Path(__file__).resolve().parents[4]/'renders/6570/growth/avenue/course'
cv2.setNumThreads(2)
N=2048
@njit(cache=True)
def split(seeds,ids,pitch,ny,nx,nz):
    # Nearest and runner-up cleavage seeds in a 3D jittered lattice.
    # The difference of squared distances yields bisector-plane distance.
    index=np.empty((ny,nx,nz),np.int32)
    gap=np.empty((ny,nx,nz),np.float32)
    for y in range(ny):
        for x in range(nx):
            for z in range(nz):
                a=y//pitch+1;b=x//pitch+1;c=z//pitch+1
                d1=1.e9;d2=d1;first=0;second=0
                for i in range(a-1,a+2):
                    for j in range(b-1,b+2):
                        for k in range(c-1,c+2):
                            l=ids[i,j,k]
                            d=(y-seeds[l,0])**2+(x-seeds[l,1])**2+(z-seeds[l,2])**2
                            if d<d1:
                                second=first;d2=d1;first=l;d1=d
                            elif d<d2:
                                d2=d;second=l
                index[y,x,z]=first
                q=0.
                for k in range(3):q+=(seeds[first,k]-seeds[second,k])**2
                gap[y,x,z]=.5*(d2-d1)/q**.5
    return index,gap
def mix():
    rng=np.random.default_rng(9782001)
    start=time.monotonic()
    # Periodic horizontal specimen. Use actual neighbouring seed coordinates
    # across the boundary, sharing mineral properties at opposite edges.
    pitch=8;nz=14;count=N//pitch
    shape=(count,count,4);p=rng.uniform(.085,.915,(*shape,3))
    cells=np.indices((count+2,count+2,4)).transpose(1,2,3,0)
    ix=np.ravel_multi_index(((cells[:,:,:,0]-1)%count,(cells[:,:,:,1]-1)%count,cells[:,:,:,2]),shape)
    seeds=(cells-1+p.reshape(-1,3)[ix])*pitch
    ids=np.arange(ix.size).reshape(ix.shape)
    # 0.48 mm voxel pitch, one specimen covers 0.98304 metres.
    positions=np.arange(nz,dtype='f')[None,None,:]
    toughness=rng.uniform(.76,1.28,ix.max()+1).astype('f')
    mineral=rng.choice([.038,.052,.08,.128,.193,.258,.369],len(toughness),p=[.17,.19,.23,.24,.106,.05,.014]).astype('f')
    hue=rng.normal(0,.073,len(toughness)).astype('f')
    result={k:np.empty((N,N,6),'f') for k in ('course','split','dust')}
    total=np.zeros(4,'i8');chips=0
    for startrow in range(0,N,128):
        i=startrow//pitch
        label,gap=split((seeds.reshape(-1,3)-[startrow,0,0]).astype('f'),ids[i:i+10],pitch,128,N,nz)
        label=ix.ravel()[label]
        # Angular mineral core, nested crushed fines, mastic and pores.
        local=rng.normal(0,.27,gap.shape).astype('f')
        coarse=gap+local>(.64+.65*toughness[label])
        fines=~coarse & (rng.random(gap.shape,dtype='f')<.766)
        pore=~coarse & ~fines & (rng.random(gap.shape,dtype='f')<.246)
        phase=coarse.astype('u1')*3+fines.astype('u1')*2+(~pore&~coarse&~fines).astype('u1')
        total+=np.bincount(phase.ravel(),minlength=4)
        # Surface attack progresses down from air. Debond at the weaker
        # mineral interface. Count lost supporting contacts in successive passes.
        intact=phase>0
        intact[:,:,:2]=False
        resistance=np.take(np.array([0.,1.,1.33,5.9],'f'),phase)*toughness[label]
        remaining=resistance.copy()
        for n in range(8):
            air=~intact
            exposed=cv2.dilate(air.reshape(-1,nz).astype('u1'),np.ones((1,3),'u1')).reshape(air.shape)
            touches=exposed.astype('f')+np.roll(air,1,1)+np.roll(air,-1,1)+np.roll(air,1,0)+np.roll(air,-1,0)
            # Avoid eroding closed voids until the front has reached them.
            near=positions<=np.argmax(intact,axis=2)[:,:,None]+1.1
            drive=(.17 if n<3 else .34)*(1+.36*(gap<1.36))*(.62+local*.87)
            remaining-=near*drive*touches
            failed=(remaining<=0)&intact
            chips+=int(failed.sum());intact[failed]=False
            if n not in (2,7):continue
            name='course' if n==2 else 'split'
            h=intact.argmax(2)
            def top(a):return np.take_along_axis(a,h[:,:,None],axis=2)[:,:,0]
            mineral_id=top(label);kind=top(phase);frac=top(remaining)/np.maximum(top(resistance),.001)
            stone=kind==3
            fresh=mineral[mineral_id]
            # Densely graded filler, sub-1 mm minerals and interstitial pores.
            # An individual fine fragment has a separate mineral reflectance.
            fineAlbedo=rng.lognormal(-3.26,.60,kind.shape).clip(.012,.19)
            surfacecoat=np.clip(.46+.39*frac+.25*top(local),.3,.95)
            
            rough=np.select([stone,kind==2],[.47+.19*frac,.72],default=.79)
            tint=np.where(stone,hue[mineral_id],.022)
            # Partial oxide/mastic skin retained on the rolled surface.
            exposedStone=np.clip(1.06-.68*frac+.68*top(local),.18,1.)
            albedo=np.where(stone,.019+(fresh-.019)*exposedStone,np.where(kind==2,fineAlbedo,.017))
            if name=='split':albedo=np.where(stone,fresh*.86,albedo*.69)
            albedo*=np.clip(1+top(local)*.81,.54,1.58)
            heights=-(h-2+(.75-frac)*.69+top(local)*.94).astype('f')*.00048
            a=result[name][startrow:startrow+128]
            a[:,:,:3]=albedo[:,:,None]*np.stack((1+tint,1-.18*tint,1-1.03*tint),2)
            a[:,:,3]=rough;a[:,:,4]=heights;a[:,:,5]=kind
        dust=result['dust'][startrow:startrow+128]
        # Released grains embedded in smaller particles of fill. A layer of
        # fine dust covers the low parts between exposed aggregate crowns.
        broken=result['split'][startrow:startrow+128]
        depth=broken[:,:,4]
        fill=np.clip((-depth-.00037)/.0014,0.,.88)
        debris=rng.lognormal(-2.66,.48,dust.shape[:2]).astype('f')
        dust[:,:,:3]=broken[:,:,:3]*(1-fill[:,:,None])+(fill*debris)[:,:,None]*[1.14,1.,.81]
        dust[:,:,3]=broken[:,:,3]+(.86-broken[:,:,3])*fill
        dust[:,:,4]=np.maximum(depth,-.00145+debris*.0016)
        dust[:,:,5]=1
    for k,a in result.items():
        # Map filtering in linear space at the footprint of a voxel.
        h=gaussian_filter(a[:,:,4],.57,mode='wrap')
        h=np.clip(h,np.percentile(h,1),np.percentile(h,99.9))
        gy,gx=np.gradient(h,.00048)
        normal=np.stack((-gx,gy,np.ones_like(gx)),2)
        normal/=np.linalg.norm(normal,axis=2)[:,:,None]
        rgb=np.maximum(a[:,:,:3],.003)
        rgb=np.where(rgb<.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
        mr=np.stack([np.ones_like(gx),a[:,:,3],np.zeros_like(gx)],2)
        for name,img in [('color',rgb),('mr',mr),('normal',.5+.5*normal)]:
            assert cv2.imwrite(str(out/(k+'-'+name+'.png')),np.clip(img[:,:,::-1]*255+.5,0,255).astype('u1'))
        cv2.imwrite(str(out/(k+'-height.png')),np.clip(32768.+h*4.e6,0,65535).astype('u2'))
        print(k,'average',a[:,:,:3].mean((0,1)),np.percentile(h,[5,95]),flush=True)
    rec=dict(air_filler_fines_coarse=(total/total.sum()).tolist(),lost=chips,seconds=time.monotonic()-start)
    print(rec);(out/'mix.json').write_text(json.dumps(rec,indent=2))
if __name__=='__main__':mix()
