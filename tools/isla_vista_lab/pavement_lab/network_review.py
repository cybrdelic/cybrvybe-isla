"""QA images from the serialized mesh, no procedural fields re-evaluated."""
from network_wear import *
from avenue_check import font
from PIL import Image,ImageDraw
from avenue_mesh import coords
import avenue_relief
dest=dest if (dest/"block.bin").exists() else stage
cams=[(-32,.56,1.12,.17),(174.98,6.13,1.12,-.38),(16.,3.64,6.15,.31),(16.,3.64,6.15,3.45),(-79,3.8,9.,.56),(36,3.7,8.,-.75)]
def relief():
    for folder,label in [(dest,'Relief'),(src,'Prior')]:
        avenue_relief.run(source=folder,output=out/(label+'.jpg'),custom_cams=cams)
def board():
    pairs=[('Lip','Gutter lip    /    119 m'),('Outer','Outer wheel path    /    326 m'),('Band','Across the lane    /    167 m')]
    board=Image.new('RGB',(1560,1464),'#10191b')
    d=ImageDraw.Draw(board)
    for x,text in [(12,'Prior study'),(786,'Network revision')]:
        d.text((x,10),text,font=font(26),fill='#efc88b' if x>700 else '#d6e3e7')
    for j,(key,label) in enumerate(pairs):
        y=50+j*500
        d.text((12,y),label,font=font(19),fill='white')
        for x,name in [(12,'study'),(786,'network')]:
            im=Image.open(out/f'{name}-{key}.png').convert('RGB')
            board.paste(im.crop((0,210 if j==2 else 45,1024,667)).resize((762,340 if j==2 else 463),Image.Resampling.LANCZOS),(x,y+29))
    board.save(out/'Compare.jpg',quality=94)
def coverage():
    m,r=get(dest);img=np.zeros((4250,8800),'u1')
    block=np.zeros((208,3),'d')
    for i,j in roads:
        pr=parts(m,i)[j];x=r(pr['attributes']['POSITION']).reshape(-1,3);f=r(pr['indices']).reshape(-1,3)
        xy=np.ascontiguousarray(x[:,::2])
        draw(img,xy,f,-78.,-100.,25.,1)
        for chunk in np.array_split(f,1+len(f)//130000):
            t=x[chunk].astype('d')
            loss=(-.314 if i==2976 else -.482)-t[:,:,1].mean(1)
            for k,threshold in enumerate([.004,.011,.020]):
                draw(img,xy,chunk[loss>threshold],-78.,-100.,25.,2+k)
    colors=np.array([[15,24,28],[86,117,125],[152,179,171],[238,180,100],[234,83,47]],'u1')
    board=Image.new('RGB',(1580,892),'#0f181c');dr=ImageDraw.Draw(board)
    dr.text((20,14),'Isla Vista    /    Measured road surface',font=font(32),fill='#ffffff')
    dr.text((20,63),'Triangle depth below nominal grade     ·     includes pre-existing settlement',font=font(21),fill='#c8d6db')
    for k,label in enumerate(['0–4 mm or raised','4–11 mm','11–20 mm','Over 20 mm']):
        x=22+335*k;dr.rectangle((x,107,x+27,131),fill=tuple(colors[k+1]))
        dr.text((x+38,103),label,font=font(22),fill='#dce5e4')
    board.paste(Image.fromarray(colors[img]).resize((1550,748),Image.Resampling.LANCZOS),(15,142))
    board.save(out/'Coverage.png')
if __name__=='__main__':
    for key in sys.argv[1:]:dict(relief=relief,board=board,coverage=coverage)[key]()
