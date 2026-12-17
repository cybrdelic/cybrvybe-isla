"""Warm transport timings with and without load. Time copies outside the loop."""
from course_flow import *
from PIL import Image,ImageDraw,ImageFont
import platform,os
def bench():
    rng=np.random.default_rng(6570)
    n=384
    grade=np.broadcast_to(np.linspace(.1,.0,n),(n,n)).copy()
    valid=np.ones_like(grade,bool);valid[[0,-1]]=False;valid[:,[0,-1]]=False
    choices=[np.zeros_like(grade),rng.random(grade.shape)]
    initial=rng.uniform(0.,.0005,(3,n,n))*valid
    opened=rng.random(grade.shape)
    timings=[[],[]]
    for repeat in range(6):
        for j in [0,1] if repeat%2==0 else [1,0]:
            film=valid*.009;bed=initial.copy()
            begin=time.perf_counter()
            sink,drain,spill,crushed=transport(grade,valid,film,bed,choices[j],opened,.1,14)
            duration=time.perf_counter()-begin
            assert abs(bed.sum()+spill-initial.sum())<1.e-8 and bed.min()>=0
            if repeat:timings[j].append(round(duration*1000,3))
    data=dict(processor=platform.processor(),python=sys.version,mesh=[n,n],steps=14,ms_no_tires=timings[0],ms_tires=timings[1])
    print(timings)
    (out/'timings.json').write_text(json.dumps(data,indent=2))
def plot():
    def font(size):return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',size)
    def read(key):return np.load(out/(key+'.npy')).astype('f')
    valid=read('rr')>0
    bg='#111a1f'
    sheet=Image.new('RGB',(1550,904),bg);dr=ImageDraw.Draw(sheet)
    dr.text((18,10),'Del Playa    /    Simulated history',font=font(30),fill='#fff8ec')
    dr.text((18,57),'Each view uses its own scale.   Light marks higher values.   The street geometry is shared.',font=font(20),fill='#afc3c9')
    for i,(title,key) in enumerate([('Tyre exposure','track'),('Accumulated fatigue','fatigue'),('Stripped fraction','strip'),('Retained fines and sand','fine')]):
        value=read(key)
        if i==3:value=(value+read('sand'))*1000.
        maxval=float(np.percentile(value[valid],99.5))
        scale=sat(value/maxval)
        color=np.array([[39,69,83],[48,129,136],[148,188,159],[239,180,99],[255,226,183]])
        lut=np.array([np.interp(np.linspace(0,4,256),np.arange(5),q) for q in color.T]).T
        img=lut[(255*scale).astype('u1')].astype('u1')
        img[~valid]=[17,26,31]
        x=16+(i%2)*765;y=109+(i//2)*393
        dr.text((x,y),title,font=font(21),fill='white')
        dr.text((x+515,y+1),f'0   –   {maxval:.2f}'+(' mm' if i==3 else ''),font=font(19),fill='#fee3b7')
        sheet.paste(Image.fromarray(img).resize((750,362),Image.Resampling.LANCZOS),(x,y+31))
    sheet.save(out/'History.png')
if __name__=='__main__':bench();plot()
