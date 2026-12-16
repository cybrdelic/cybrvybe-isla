from distress_modes import *
from district_scan import g,r,local,axes
from front_audit import XH,YH,origin
from PIL import Image,ImageDraw,ImageFont
from numba import njit
work=lab/'avenue'
work.mkdir(exist_ok=True)
def read(i,j):
    n=g['nodes'][i];prim=g['meshes'][n['mesh']]['primitives'][j]
    return prim,np.array(axes(local(n,r(prim['attributes']['POSITION'])))).T,r(prim['indices']).reshape(-1,3)
@njit(cache=True)
def draw(img,p,f,x0,y0,scale,value):
    for i,j,k in f:
        ax=(p[i,0]-x0)*scale;ay=(p[i,1]-y0)*scale
        bx=(p[j,0]-x0)*scale;by=(p[j,1]-y0)*scale
        cx=(p[k,0]-x0)*scale;cy=(p[k,1]-y0)*scale
        det=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
        if abs(det)<1e-13:continue
        for y in range(max(0,int(np.ceil(min(ay,by,cy)))),min(len(img),int(max(ay,by,cy))+1)):
            for x in range(max(0,int(np.ceil(min(ax,bx,cx)))),min(img.shape[1],int(max(ax,bx,cx))+1)):
                u=((x-ax)*(cy-ay)-(y-ay)*(cx-ax))/det
                v=((y-ay)*(bx-ax)-(x-ax)*(by-ay))/det
                if u>=-1e-5 and v>=-1e-5 and u+v<=1.00001:img[y,x]=value
if __name__=='__main__':
    plan=np.zeros((3460,7440),'u1')
    for i,j,v in [(2973,0,120),(2973,1,185),(2973,2,220),(2979,0,250),(2979,1,55),(2979,2,55),(276,1,80)]:
        pr,p,f=read(i,j)
        draw(plan,p,f,-170.,-147.,20.,v)
        tri=p[f[::10],:2];length=np.linalg.norm(tri-np.roll(tri,1,axis=1),axis=2).max(1)
        print(i,j,len(f),np.percentile(length,[25,50,95,99,100]).round(3),np.round(np.percentile(p[:,2],[1,25,90]),4),flush=True)
        if i==2973 and j==2:
            cv2.imwrite(str(work/'coverage.png'),plan)
    im=Image.fromarray(plan).resize((1488,692));d=ImageDraw.Draw(im)
    for t in range(-160,201,10):
        x=(t+170)*4
        d.text((x,652),str(t),fill=255);d.line((x,642,x,651),fill=240)
    im.save(work/'survey.png')
    for s in range(-160,200,10):
        row=plan[:,20*(170+s)]
        a=np.where((row>100)&(np.arange(len(row))>2600))[0]
        if len(a):print(s,' '.join('%.2f..%.2f'%(q[0]/20-147,q[-1]/20-147) for q in np.split(a,np.flatnonzero(np.diff(a)>1)+1) if len(q)>5))
