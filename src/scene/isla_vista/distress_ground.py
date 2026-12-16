from distress_survey import *
from PIL import ImageDraw,ImageFont
def audit():
 g,r=get(stage)
 selected=[276,277,443,2974,2975,2981,2983,260,278]
 mask=np.zeros((920,3000),np.uint8)
 from district_check import mark
 for i in selected:
    n=g['nodes'][i]
    for j,q in enumerate(g['meshes'][n['mesh']]['primitives']):
        name=g['materials'][q['material']]['name']
        s,d,h=axes(local(n,r(q['attributes']['POSITION'])))
        ix=r(q['indices']).reshape(-1,3)
        good=(s>-16)&(s<40)&(d> -10)&(d<1)
        if not good.any():continue
        img=np.zeros_like(mask)
        p=np.c_[(s+16)*50,h,(d+10)*80]
        mark(img,p,ix,1)
        bit={276:1,277:2,443:4,2974:8,2975:16,2981:32,2983:64,260:128}.get(i,0)
        print(i,j,name,np.round([s[good].min(),s[good].max(),d[good].min(),d[good].max(),h[good].min(),h[good].max()],3),'m2',round(img.sum()/4000,2),'prior',dict(zip(*[v.tolist() for v in np.unique(mask[img==1],return_counts=True)])))
        mask|=img*bit
 colors=np.array([[122,148,161],[248,176,111],[254,233,183],[253,133,139],[58,194,183],[185,74,87],[187,121,235],[104,129,73]])
 im=np.zeros((*mask.shape,3),'uint8')
 for i,c in enumerate(colors):im[mask==1<<i]=c
 im[(mask&(mask-1))!=0]=255
 m=Image.fromarray(im).resize((1500,460))
 m.save(folder/'ground.jpg',quality=93)
if __name__=='__main__':audit()
