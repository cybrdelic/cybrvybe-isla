"""Crush the thin intact bridges between nearby load fractures.
Subcritical surface fissures stop short of separating a whole chip."""
from grow import *
def transverse(i,x,d):
    trace=np.zeros((H,W),np.uint8)
    rock=np.load(out/'mix-profile.npy')
    rng=np.random.default_rng(861)
    for num in (9,14,28)[:i-2]:
        z=np.load(out/f'cycle-{num}.npz')
        cut=(z['aperture']>.0008)|(trace>0)
        if not np.any(cut):continue
        r,idx=cv2.distanceTransformWithLabels((~cut).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
        # At a neck the two facing banks have opposing normals.
        yr,xr=np.nonzero(cut)

        gone=z['gone']
        keep=(r>16)&(r<76)&(gone==0)&(r==cv2.dilate(r,np.ones((9,9),'u1')))
        yy,xx=np.nonzero(keep)
        weight=interp(z['fatigue'],left+xx*pitch,yy*pitch,float(z['x0']),float(z['y0']),float(z['dx']))
        used=[]
        for k in np.argsort(-weight*rng.uniform(.55,1.1,len(weight))):
            y,x0=yy[k],xx[k]
            if weight[k]<.8 or min(y,x0,H-y,W-x0)<10:continue
            if any((y-v)**2+(x0-u)**2<45**2 for u,v in used):continue
            ids=np.unique(idx[y-3:y+4,x0-3:x0+4])-1
            if len(ids)<2:continue
            points=np.c_[xr[ids],yr[ids]]
            sep=np.linalg.norm(points[:,None]-points[None,:],axis=-1)
            if sep.max()<r[y,x0]*1.54:continue
            start,end=points[np.unravel_index(np.argmax(sep),sep.shape)[0]],points[np.unravel_index(np.argmax(sep),sep.shape)[1]]
            # Search a narrow band for a low resistance path, paying
            # a length cost for deviations around tough stones.
            line=end-start;L=np.linalg.norm(line)
            axis=np.array([-line[1],line[0]])/L
            w=9
            chord=np.linspace(start,end,int(L/2)+1)
            band=np.rint(chord[:,None]+axis[None,None,:]*np.arange(-w,w+1)[None,:,None]).astype(int)
            if band.min()<0 or band[:,:,0].max()>=W or band[:,:,1].max()>=H:continue
            bx,by=band.transpose(2,0,1)
            cost=rock[by,bx]*.8+rng.normal(0,.19,bx.shape)
            penalty=np.subtract.outer(np.arange(2*w+1),np.arange(2*w+1))**2*.17
            prev=np.zeros_like(bx)
            cost[0]=penalty[w]*100
            for j in range(1,len(chord)):
                work=penalty+cost[j-1]
                prev[j]=work.argmin(1);cost[j]+=work.min(1)
            path=[];u=w
            for j in range(len(chord)-1,-1,-1):
                path.append(band[j,u]);u=prev[j,u]
            if np.mean([gone[v,u] for u,v in path])>.05:continue
            cv2.polylines(trace,[np.array(path,'i')],False,255,1)
            used.append((x0,y))
        print('bridges',num,len(used),flush=True)
    dist=cv2.distanceTransform(1-(trace>0).astype('u1'),cv2.DIST_L2,5)
    return sat(1-interp(dist,x,d,left,0,pitch)/2.3)
