"""Read back height change in all six failed runs. Also pair the old edge trial and new street."""
from edge_gallery import *
from strata import bands
def across():
    import cv2
    pic=Image.new('RGB',(1550,1282),'#0e181b')
    dr=ImageDraw.Draw(pic)
    dr.text((20,12),'Del Playa    /    Six cross-road failures',font=font(34),fill='#f3f1ea')
    dr.text((20,69),'Additional loss in the 12 m around each station. The scale is the same in every view.',font=font(20),fill='#bbc9cc')
    heat=np.zeros((6,458,720),'f')
    for j in range(3):
        t=np.load(out/f'pos{j}.npz');s=t['s'];d=t['d'];z=t['delta']
        ids=(z<-.0001)&(d>=0)&(d<7.615)
        s=s[ids];d=d[ids];z=z[ids]
        for i,(x,ln,*_) in enumerate(bands):
            use=abs(s-x)<5.999
            np.maximum.at(heat[i],((d[use]*60).astype(int),((s[use]-x+6)*60).astype(int)),-1000*z[use])
    for i,(x,ln,*_) in enumerate(bands):
        px=20+i%2*770;py=113+(i//2)*367
        dr.text((px,py),f'{151+x:g} m   /   {ln:g} m reach',font=font(20),fill='#ffcf96')
        m=cv2.dilate(heat[i],np.ones((3,3),'u1'))
        color=np.stack([np.interp(m,[0,5,20,50,80],c) for c in ([33,52,133,238,255],[45,80,110,113,223],[48,93,73,47,178])],2)
        pic.paste(Image.fromarray(color.astype('u1')).resize((731,315),Image.Resampling.LANCZOS),(px,py+32))
    for i,(x,color) in enumerate(zip(['Unchanged','5 mm','20 mm','50 mm','80 mm'],['#212d30','#34505d','#856e49','#ee712f','#ffdfb2'])):
        px=26+290*i;dr.rectangle([px,1232,px+56,1255],fill=color);dr.text((px+68,1229),x,font=font(19),fill='#eee')
    pic.save(out/'Crossings.jpg',quality=93,subsampling=0)
def revision(name,keys):
    pic=Image.new('RGB',(1566,1580),'#101819')
    dr=ImageDraw.Draw(pic)
    for i,(folder,title) in enumerate([(work/'breaks/severe','Earlier edge trial'),(out/'severe','Cross-lane breaks and debris')]):
        dx=11+i*778
        dr.text((dx,7),title,font=font(27),fill=['#e6e8e7','#ffc989'][i])
        for j,k in enumerate(keys):
            y=51+j*508
            f=labels[k];dr.text((dx+1,y+3),f[0],font=font(18),fill='#d1dcdb')
            dr.text((dx+764,y+3),str(round(f[2]+151))+' m',font=font(18),anchor='ra',fill='#91bcb9')
            a=Image.open(folder/(k+'.png')).convert('RGB')
            pic.paste(ImageOps.fit(a,(768,468),method=Image.Resampling.LANCZOS,centering=(.5,.93)),(dx,y+31))
    pic.save(out/(name+'.jpg'),quality=93,subsampling=0)
def publish():
    if variant in ('cut','fines','detail'):
        pic=Image.new('RGB',(1566,1580),'#101819')
        dr=ImageDraw.Draw(pic)
        for i,(folder,title) in enumerate([(work/'strata/micro','First debris pass'),(out/'micro','Finer debris and corrected UVs')]):
            dx=11+i*778
            dr.text((dx,7),title,font=font(27),fill='#e6e8e7' if not i else '#ffc989')
            for j,(key,name) in enumerate([('Lip','119 m    /    Gutter lip'),('Base','193 m    /    Exposed base'),('Outer','326 m    /    Wheel path')]):
                y=51+j*508
                dr.text((dx+1,y+3),name,font=font(18),fill='#d1dcdb')
                frame=Image.open(folder/(key+'.png')).convert('RGB')
                pic.paste(ImageOps.fit(frame,(768,468),method=Image.Resampling.LANCZOS),(dx,y+31))
        pic.save(out/'Grit.jpg',quality=93,subsampling=0)
    revision('Curb',['Joint','Sink','Ravel'])
    revision('Spread',['Block','West','End'])
    revision('Lane',['WestBend','Pair','Overlook'])
    html=out/'Del-Playa.html'
    s=html.read_text(encoding='utf8')
    if 'Close.jpg' not in s:
        s=s.replace('<footer>','<footer>'+''.join(f'<a href="{k}.jpg">{v}</a>' for k,v in [('Close','Low cameras'),('Crossings','Depth map'),('Spread','Street revisions'),('Lane','Lane revisions'),('Curb','Curb revisions')]))
        html.write_text(s,encoding='utf8')
    if variant in ('cut','fines','detail') and 'Grit.jpg' not in s:
        html.write_text(s.replace('<footer>','<footer><a href="Grit.jpg">Particle comparison</a>'),encoding='utf8')
    for k in ('Lip','Base','Outer','Band'):
        shutil.copyfile(out/'micro'/(k+'.jpg'),out/(k+'.jpg'))
    package()
if __name__=='__main__':across() if 'map' in sys.argv else publish()


