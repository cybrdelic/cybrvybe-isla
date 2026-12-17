"""Side-by-side comparison of the three actual game runs at identical crops."""
from edge_gallery import *
from PIL import Image
def triptych(names,file):
    pic=Image.new('RGB',(1584,57+len(names)*374),'#0e181a')
    dr=ImageDraw.Draw(pic)
    for i,(folder,title) in enumerate(zip([work/'after',work/'edge/severe',work/'breaks/severe'],['Previous road','Deep fragmented edge','Wider surface loss'])):
        x=10+i*524
        dr.text((x,7),title,font=font(26),fill='#f8ca8a' if i==2 else '#e9eeee')
        for j,k in enumerate(names):
            y=52+j*374
            a=Image.open(folder/(k+'.png')).convert('RGB')
            dr.text((x,y),labels[k][0],font=font(18),fill='#cdd7d9')
            dr.text((x+509,y),str(round(labels[k][2]+151))+' m',anchor='ra',font=font(18),fill='#aac0bf')
            pic.paste(a.resize((514,342),Image.Resampling.LANCZOS),(x,y+26))
    pic.save(out/file,quality=94,subsampling=0)
if __name__=='__main__':
    triptych(['Block','WestBend','East','End'],'Three-streets.jpg')
    triptych(['Joint','Ravel','Lift','Sink'],'Three-edges.jpg')
