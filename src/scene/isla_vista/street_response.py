"""Fixed, seam-free pixel windows and band-pass RMS. Use the repeat as a noise control."""
import numpy as np, json
from PIL import Image, ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter
from street_trials import test,out,lab
panels=[('Joint','slab',(1006,740,1296,909)),('Joint','plaster',(1018,406,1250,443)),
        ('Together','slab',(835,705,1088,752)),('Together','plaster',(1167,531,1362,561))]
def analyze():
    report={}
    versions=['archive','control','repeat','native','lowfill','fine','coarse','restored','new','new-repeat','matched','matched-repeat']
    for cam,material,crop in panels:
        name=cam+' '+material
        result=report[name]={}
        residuals={}
        for v in versions:
            path=out/(cam+'.png') if v=='archive' else test/(v+'-'+cam+'.png')
            if not path.is_file():continue
            a=np.asarray(Image.open(path).convert('L').crop(crop)).astype(float)
            r=a/np.mean(a)
            hf=r-gaussian_filter(r,1.6)
            mf=r-hf-gaussian_filter(r,7.)
            residuals[v]=hf
            result[v]=[round(a.mean(),2),round(float(100*hf.std()),3),round(float(100*mf.std()),3)]
        for label,first,second in [('before','control','repeat'),('after','matched','matched-repeat'),('live','new','new-repeat')]:
            if first in residuals and second in residuals:
                x,y=residuals[first],residuals[second]
                cov=float(np.mean((x-x.mean())*(y-y.mean())))
                result[label+' shared high %']=round(100*max(0.,cov)**.5,3)
                result[label+' correlation']=round(cov/max(1e-12,x.std()*y.std()),4)
        print(name,'[mean,high%,mid%]',result)
    (test/'bands.json').write_text(json.dumps(report,indent=2))
    chart=Image.new('RGB',(1380,740),'#172023')
    d=ImageDraw.Draw(chart)
    for n,(tag,label) in enumerate([('control','Baseline   /   DLSS RR'),('native','Native TSR'),('lowfill','40% sky fill'),('fine','One mip finer'),('coarse','One mip coarser'),('matched','Revised concrete')]):
        file=test/(tag+'-Joint.png')
        if not file.exists():continue
        frame=Image.open(file).convert('RGB')
        x=10+(n%3)*458;y=20+(n//3)*360
        chart.paste(frame.crop((860,620,1306,928)),(x,y))
        d.text((x,y+311),label,font=ImageFont.truetype('segoeuib.ttf',19),fill='white')
    chart.save(test/'Filters.jpg',quality=97,subsampling=0)
if __name__=='__main__':analyze()
