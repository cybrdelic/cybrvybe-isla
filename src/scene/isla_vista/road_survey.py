"""Use only indexed triangles from the installed street. Coordinate system metres."""
from profile6570 import *
from front_install import stage,lab
from PIL import Image
basepath=lab/'asphalt'
basepath.mkdir(exist_ok=True)
def axes(p):
    x,y,z=p.T
    return (x-.17665*y)/1.01549,(-y-.17665*x-9.163)/1.01549,z
def study():
    g,r=get(stage)
    for j in [2973,2979]:
        n=g['nodes'][j]
        print(n['name'],n['matrix'])
        for pr in g['meshes'][n['mesh']]['primitives']:
            p=local(n,r(pr['attributes']['POSITION']))
            f=r(pr['indices']).reshape(-1,3)
            s,d,z=axes(p)
            i=(s>0)&(s<24)&(d>-.25)&(d<10)
            if not i.any():continue
            print(g['materials'][pr['material']]['name'],pr['attributes'],sum(i),np.round(np.percentile(d[i],[0,50,100]),3),np.round(np.percentile(z[i],[0,50,100]),4))
            if j==2973:
                a=p[f[i[f].any(1)]]
                print('sides',np.percentile(np.linalg.norm(a-np.roll(a,1,axis=1),axis=2),[0,10,50,90,100]))
                print('profile',[(round(float(t),3),round(float(h),4)) for t,h in sorted(zip(d[i&(s>10)&(s<10.27)],z[i&(s>10)&(s<10.27)]))[:35]])
                for key,k in pr['attributes'].items():
                    v=r(k).reshape(len(p),-1)[i]
                    print(key,v[:2].round(3).tolist(),v.min(0).round(3),v.max(0).round(3))
                for im in g['images'][21:24]:
                    with Image.open(stage/im['uri']) as img:
                        a=np.asarray(img)
                        print(im['uri'],a.shape,np.percentile(a[::10,::10],[1,50,99],axis=(0,1)).tolist())
if __name__=='__main__':study()
