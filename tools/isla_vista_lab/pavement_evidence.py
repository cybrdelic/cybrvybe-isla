"""Reproducible offline diagnostics against the archived surface and maps."""
import json
import numpy as np
from pathlib import Path
from PIL import Image,ImageDraw
from pavement_gallery import font,root
from scipy.ndimage import map_coordinates
out=root/'diagnosis'
def show():
    cases=[('control','Original model'),('no_traffic','No traffic'),('no_centers','Four preset weak spots removed'),('locked','Fragment release disabled'),('neither','No traffic or preset weak spots'),('no_wet','Moisture noise removed')]
    img=Image.new('RGB',(1500,1080),'#10181c');pen=ImageDraw.Draw(img)
    def label(x,y,text,sz=21,ink='#f3f1e9',bold=False):pen.text((x,y),text,font=font(sz,bold),fill=ink)
    label(19,10,'What drives the final stage?',34,bold=True)
    label(20,60,'Same section of Del Playa  /  Stage 06  /  Modeled vertical loss, viewed from above',20)
    colors=np.array([[30,44,50],[58,86,96],[104,175,171],[243,204,135],[215,107,56],[241,231,218]])
    ticks=[0,2,10,30,70,150]
    for j,k in enumerate(ticks):
        x=21+j*150
        pen.rectangle((x,103,x+26,124),fill=tuple(colors[j]))
        label(x+36,99,str(k)+('+' if j==5 else '')+' mm',17)
    for i,(name,title) in enumerate(cases):
        x=17+i%3*493;y=148+i//3*453
        grid=np.load(out/(name+'.npy'))*1000
        rgb=np.stack([np.interp(grid,ticks,c) for c in colors.T],axis=2).astype('uint8')
        img.paste(Image.fromarray(rgb).resize((477,371),Image.Resampling.LANCZOS),(x,y+36))
        item=json.loads((out/(name+'.json')).read_text())[-1]
        label(x,y,title,21,bold=True)
        label(x,y+410,f"{item['above10']:.1f}% over 10 mm     /     {item['max_mm']:.1f} mm peak",18,'#f1c292')
    img.save(out/'Causes.jpg',quality=94)
def align():
    # Independently reconstruct the packed X normal from the mix height. X is
    # unaffected by a green-channel convention and is a clean test for V mirroring.
    h=np.load(root.parent/'asphalt/mm.npy')
    maps=root.parent/'assets/isla_vista/maps'
    m=np.asarray(Image.open(maps/'asphalt-normal.png'))[:,:,0].astype('f')/127.5-1
    y,x=[(np.roll(h,-1,i)-np.roll(h,1,i))/.9765625 for i in (0,1)]
    ideal=-x/np.sqrt(x*x+y*y+1)
    corr=lambda a,b:round(float(np.corrcoef(a.ravel(),b.ravel())[0,1]),6)
    z=np.load(root/'step-0.npz');f=z['f'][::5];p=z['p'][f]
    uv=z['uv'][::5]
    s=p[:,:,0]+9.9;d=-p[:,:,1]
    mask=(abs(p[:,:,0])<1.33)&(d>.06)&(d<2.13)
    from road_failure import uv as mixuv
    q=mixuv(s[mask],d[mask])
    def tex(a,uv):
        return map_coordinates(a,[uv[:,1]*2048-.5,uv[:,0]*2048-.5],order=1,mode='grid-wrap')
    old=uv[mask]
    fixed=old.copy();fixed[:,1]=1-fixed[:,1]
    target=tex(ideal,q)
    report=dict(raw=corr(ideal,m),flipped=corr(ideal,m[::-1]),corners=len(q),asRendered=corr(target,tex(m[::-1],old)),flipV=corr(target,tex(m[::-1],fixed)),matchedUV=corr(target,tex(m,q)),offsetOverOneTexelPct=round(float(100*np.mean(np.linalg.norm((old-q+.5)%1-.5,axis=1)>1/2048)),2))
    print(report)
    (out/'uv.json').write_text(json.dumps(report,indent=2))
    card=Image.new('RGB',(1500,475),'#10181c')
    pen=ImageDraw.Draw(card)
    for j,(t,a) in enumerate([('Mix height → normal X',ideal),('Cycles UVs as supplied',m[::-1]),('With V converted',m)]):
        pen.text((18+495*j,10),t,font=font(22,True),fill='white')
        card.paste(Image.fromarray(np.clip(128+145*a[850:1058,411:651],0,255).astype('uint8')).resize((480,416),Image.Resampling.BILINEAR),(15+495*j,47))
    card.save(out/'Alignment.jpg',quality=95)
if __name__=='__main__':show();align()
