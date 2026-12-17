"""CPU depth rasterization of decoded IVC packets. No graphics API."""
import json
from functools import lru_cache
from math import sin,cos,radians
import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont
from .mesh import ROOT, palette
from .survey import assets, block_faces

out=ROOT/'out/coast_v7_qa'
out.mkdir(exist_ok=True)
colors={m:np.power(rgb[:3],.56)*240 for m,rgb in palette.items()}
colors.update(sand=(223,192,148),ridge=(163,151,120),water=(56,131,140),
              sward=(131,164,84),ochre=(174,133,83),stone=(219,200,167),
              precast=(227,217,197),pane=(29,37,49),tread=(175,125,82),
              cedar=(144,95,56),crib=(158,135,104),leaf=(69,102,49))


@njit(cache=True)
def draw(t,db,ids,offset,perspective):
    height,width=db.shape
    for i in range(len(t)):
        x,y,z=t[i,0]
        u,v,w=t[i,1]
        a,b,c=t[i,2]
        if perspective and min(z,w,c)<.03:continue
        left=max(0,int(np.ceil(min(x,u,a))))
        right=min(width-1,int(max(x,u,a)))
        top=max(0,int(np.ceil(min(y,v,b))))
        bottom=min(height-1,int(max(y,v,b)))
        if right<left or bottom<top:continue
        u-=x
        v-=y
        a-=x
        b-=y
        det=u*b-v*a
        if abs(det)<1.e-9:continue
        if perspective:z,w,c=-1/z,-1/w,-1/c
        for iy in range(top,bottom+1):
            for ix in range(left,right+1):
                q=((ix-x)*b-(iy-y)*a)/det
                r=((iy-y)*u-(ix-x)*v)/det
                if min(q,r)>=-1.e-6 and q+r<=1.000001:
                    d=z+q*(w-z)+r*(c-z)
                    if d<db[iy,ix]:
                        db[iy,ix]=d
                        ids[iy,ix]=offset+i


def unit(x):
    return x/np.linalg.norm(x)


def basis(v):
    v=unit(np.array(v,dtype=np.float32))
    r=unit(np.cross(v,[0,1,0] if abs(v[1])<.999 else [0,0,-1]))
    # Screen Y increases downwards. Keep projection and the shadow
    # reconstruction in the same frame. North (-Z) is up in plan.
    up=unit(np.cross(r,v))
    frame=np.column_stack((r,-up,v)).astype(np.float32)
    if abs(v[1])<.999:assert frame[1,1]<0
    else:assert frame[2,1]>0
    return frame


@lru_cache(None)
def tree(palm):
    # Cluster vertices of real block meshes for distant crown coverage.
    # Use one representative palm and one broadleaf in these CPU plates.
    d=json.loads((assets/'block.gltf').read_text(encoding='utf8'))
    def array(idx):
        a=d['accessors'][idx]
        v=d['bufferViews'][a['bufferView']]
        return np.memmap(assets/'block.bin',{5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],
                         'r',offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                         shape=(a['count'],3 if a['type']=='VEC3' else 1))
    def mesh(name):
        return next(m for m in d['meshes'] if m['name']==name)
    result=[]
    origin=np.zeros(3,np.float32)
    for name in (['6570 / West specimen stem','6570 / West specimen crown'] if palm else ['T | Street crown 1']):
        for j,p in enumerate(mesh(name)['primitives']):
            wood=name.endswith('stem') or (not palm and j==0)
            if palm and wood and j>0:continue
            v=array(p['attributes']['POSITION'])
            if wood and palm:
                origin=v[v[:,1]<v[:,1].min()+.003].mean(0,dtype=np.float64).astype(np.float32)
            step=(.13 if wood else .37) if palm else (.24 if wood else .48)
            # Keep actual positions, collapsing only triangles whose vertices
            # occupy the same voxel. No proxy geometry enters the bake.
            pts=v-origin
            key=np.floor(pts/step).astype(np.int32)@np.array([1,1024,1048576],np.int32)
            _,indices,inv=np.unique(key,return_index=True,return_inverse=True)
            f=inv[array(p['indices']).reshape(-1,3)]
            f=f[(f[:,0]!=f[:,1])&(f[:,0]!=f[:,2])&(f[:,1]!=f[:,2])]
            result.append(('bark' if wood else 'leaf',pts[indices[np.unique(f,axis=0)]]))
    return result


def scene(chunks,bounds,mode):
    x,z,X,Z=bounds
    for k,m,t,poses in chunks:
        if mode=='range' and k not in ('NorthIV','Plain','Ynez','Cheadle','NorthHall','Campbell','Henley','Campus') and m!='botanical':continue
        if mode=='campus' and k in ('Ynez','Pacific'):continue
        for u,h,v,yaw,s in poses:
            if m=='botanical' and k in ('hedge','rosette'):continue
            if m=='botanical' or yaw or u or v:
                if not x-9<u<X+9 or not z-9<v<Z+9:continue
                parts=tree(k=='palm') if m=='botanical' else [(m,t)]
                matrix=s*np.array([[cos(yaw),0,-sin(yaw)],[0,1,0],[sin(yaw),0,cos(yaw)]],np.float32)
                for mat,faces in parts:
                    yield mat,(faces.reshape(-1,3)@matrix+np.array([u,h,v],np.float32)).reshape(-1,3,3)
            else:
                if t[:,:,0].min()>X or t[:,:,0].max()<x or t[:,:,2].min()>Z or t[:,:,2].max()<z:continue
                yield m,t
    if mode=='shore':
        for suffix,m in [('Recesses','ochre'),('Tide line','sand')]:
            yield m,block_faces('14 · '+suffix)


def clip_near(t,view):
    # Clip crossing faces in camera space. Dropping a whole triangle when
    # one vertex is behind the viewer opens false holes in water and paving.
    depth=view[:,:,2]
    inside=depth>=.04
    if inside.all():return t,view
    keep=inside.all(axis=1)
    crossing=np.flatnonzero(~keep & inside.any(axis=1))
    fragments=[]
    parents=[]
    for i in crossing:
        poly=[]
        for j in range(3):
            a,b=view[i,j-1],view[i,j]
            if inside[i,j-1]!=inside[i,j]:
                poly.append(a+(b-a)*((.04-a[2])/(b[2]-a[2])))
            if inside[i,j]:poly.append(b)
        for j in range(1,len(poly)-1):
            fragments.append([poly[0],poly[j],poly[j+1]])
            parents.append(i)
    if not fragments:return t[keep],view[keep]
    return np.concatenate([t[keep],t[parents]]),np.concatenate([view[keep],fragments])


def render(chunks,mode,bounds,eye,at,span,size,ortho=False,clay=False):
    w,h=size
    w*=2
    h*=2
    eye,at=np.array(eye,np.float32),np.array(at,np.float32)
    cam=basis(at-eye)
    focal=w/span*(1 if ortho else np.linalg.norm(at-eye))
    light=unit(np.array([.83,.417,.98] if mode=='range' else
                        [-.76,1,-.74] if mode=='shore' and eye[2]<65 else [-.76,1,.57],np.float32))
    sun=basis(-light)
    n=2304
    width=(13000 if mode=='range' and span>1000 else span*1.65)
    shadow=np.full((n,n),1e7,np.float32)
    dummy=np.zeros((n,n),np.int32)
    depth=np.full((h,w),1e7,np.float32)
    ids=np.zeros((h,w),np.int32)
    swatches=[np.array([[0,0,0]],np.float32)]
    offset=1
    for mat,t in scene(chunks,bounds,mode):
        if not len(t):continue
        a=(t.reshape(-1,3)-at)@sun
        a[:,:2]*=n/width
        a[:,:2]+=n*.5
        draw(a.reshape(-1,3,3),shadow,dummy,0,False)
        a=(t.reshape(-1,3)-eye)@cam
        if not ortho:
            t,a=clip_near(t,a.reshape(-1,3,3))
            if not len(t):continue
            a=a.reshape(-1,3)
            a[:,:2]/=a[:,2:]
        a[:,:2]*=focal
        a[:,:2]+=[w*.5,h*.5]
        draw(a.reshape(-1,3,3),depth,ids,offset,not ortho)
        norm=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-9)
        facing=np.sign(np.sum(norm*(eye-t[:,0]),1))
        tint=np.array([207,200,188] if clay else colors[mat],np.float32)
        lit=np.maximum(0,(norm@light)*facing)
        swatches.append(tint*(.59+.53*lit[:,None]+.066*abs(norm[:,1:2])))
        offset+=len(t)
    lut=np.concatenate(swatches)
    rgb=lut[ids]
    for start in range(0,h,100):
        stop=min(start+100,h)
        patch=rgb[start:stop]
        iy,ix=np.where(ids[start:stop]>0)
        d=depth[start+iy,ix]
        if not ortho:d=-1/d
        rel=np.column_stack(((ix-w*.5)/focal,(iy+start-h*.5)/focal)).astype(np.float32)
        if not ortho:rel*=d[:,None]
        pts=np.column_stack((rel,d))@cam.T+eye-at
        sunpos=pts@sun
        a,b=np.round(sunpos[:,:2]*n/width+n*.5).astype(int).clip(0,n-1).T
        shade=(sunpos[:,2]-shadow[b,a]>width/n*1.75)
        obj=patch[iy,ix]
        obj[shade]*=[.68,.733,.81]
        fog=(1-np.exp(-np.maximum(0,d)/(8500 if mode=='range' else 2300)))[:,None]
        patch[iy,ix]=obj*(1-fog)+fog*[153,185,209]
        patch[ids[start:stop]==0]=[197,219,231]
    return Image.fromarray(rgb.clip(0,255).astype('uint8')).resize((w//2,h//2),Image.Resampling.LANCZOS)


def plate(name,title,rows):
    W=1560
    H=79+sum(max(img.height for desc,img in row)+49 for row in rows)
    board=Image.new('RGB',(W,H),(23,34,40))
    d=ImageDraw.Draw(board)
    fonts='C:/Windows/Fonts/'
    d.text((22,18),title,font=ImageFont.truetype(fonts+'segoeuib.ttf',29),fill='#f8f5e8')
    d.text((W-22,30),'IVC2   /   CPU GEOMETRY STUDY',anchor='ra',font=ImageFont.truetype(fonts+'consola.ttf',16),fill='#98c7c2')
    y=72
    for row in rows:
        x=20
        for desc,img in row:
            board.paste(img,(x,y))
            d.text((x,y+img.height+7),desc,font=ImageFont.truetype(fonts+'segoeui.ttf',18),fill='#e0e9e9')
            x+=img.width+12
        y+=img.height+49
    board.save(out/name)
    print(name,board.size,flush=True)


def build(chunks):
    def bluff(*args,**kw):
        return render(chunks,'shore',(0,58,42,103),*args,**kw)
    plate('bluff_stairs.png','01   /   Camino Pescadero     •     beach access',[
        [('From the tide line    /    Three switchback flights and the timber retaining wall',
          bluff((30,-7.45,98),(21,-5.3,81),34,(1520,604)))],
        [('Bearing seats and tie rods    /    sand level',bluff((14,-8.48,91),(17,-8.9,85),6.5,(754,418))),
         ('Untextured    /    west elevation',bluff((2,-4.4,87),(21,-5.3,82),22.5,(754,418),True,True))]])
    plate('lookout_and_bank.png','04   /   Sea Lookout and the lagoon edge',[
        [('Sea Lookout    /    sign from inland',bluff((22,1.54,59),(24,1,65),5,(754,430))),
         ('Lawn margins and path',render(chunks,'shore',(6,25,36,79),(21,11,35),(21,0,58),25,(754,430)))],
        [('Viewing deck and bridge',render(chunks,'campus',(591,117,653,192),(643,10,171),(619,-.81,157),35,(754,455))),
         ('Riprap and emergent planting',render(chunks,'campus',(646,85,752,163),(720,3,147),(690,1,126),51,(754,455)))]])
    ridge=np.concatenate([t for k,m,t,p in chunks if k=='Ynez']).reshape(-1,3)
    def angle(x,z):
        return np.degrees(np.arctan2(ridge[:,1]-1.3,np.hypot(ridge[:,0]-x,ridge[:,2]-z))).max()
    def hills(x,z):
        return render(chunks,'range',(-4800,-6400,6800,-70),(x,23,z),(x,330,-4910),7150,(1520,400))
    plate('ynez_skyline.png','02   /   Santa Ynez     •     north across Isla Vista',[
        [(f'Del Playa    /    X 21     Z 66     •     23 m camera     •     peak {angle(21,66):.2f}° at eye level',hills(21,66))],
        [(f'UCSB    /    X 719     Z 5     •     23 m camera     •     peak {angle(719,5):.2f}° at eye level',hills(719,5))],
        [('Untextured orthographic relief    /    11.6 km west to east',
          render(chunks,'range',(-4800,-6400,6800,-1599),(1000,4200,1600),(1000,330,-3900),12100,(1520,385),True,True))]])
    plate('courts.png','05   /   North IV and Storke Plaza',[
        [('North IV    /    roof courts and recessed bays',
          render(chunks,'range',(-215,-625,260,-110),(19,24,-86),(31,6,-157),119,(1520,530)))],
        [('Storke    /    lower approach',render(chunks,'campus',(678,-45,789,52),(758,-.74,7),(718,3,4),55,(754,472))),
         ('Upper court    /    untextured',render(chunks,'campus',(675,-49,789,63),(761,23,62),(722,2,11),82,(754,472),False,True))]])
    def quad(bounds,*args,**kw):
        return render(chunks,'campus',bounds,*args,**kw)
    plate('ucsb_campus_plan_and_34.png','03   /   UCSB     •     from the lagoon to the bell tower',[
        [('Campus plan    /    North up     •     Manzanita Village, boardwalk, lagoon and Campus Point',
          quad((445,-95,925,240),(683,480,75),(683,0,75),498,(754,510),True)),
         ('Storke, UCen and Davidson    /    southeast view',
          quad((620,-60,853,81),(795,83,160),(733,12,1),215,(754,510)))],
        [('Manzanita    /    tiled courtyard wings',quad((448,90,560,158),(491,62,177),(505,4,125),113,(754,383))),
         ('Lagoon    /    boardwalk and planted bank',quad((550,92,737,224),(673,37,192),(619,0,159),97,(754,383)))],
        [('Untextured    /    vaulted walk and carillon',quad((682,-42,765,62),(772,21,38),(719,25,5),103,(754,475),False,True)),
         ('Reading podium and slab shades',quad((772,-66,853,62),(847,27,65),(809,11,-7),87,(754,475)))]])

