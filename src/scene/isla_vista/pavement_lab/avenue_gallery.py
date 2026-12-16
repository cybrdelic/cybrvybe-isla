"""Package actual game captures without color or texture changes."""
from avenue_shots import work,views
from PIL import Image,ImageOps,ImageFont,ImageDraw
import json,re,sys,hashlib,zipfile
import numpy as np
from pathlib import Path
labels={
'Joint':('Gutter joint','Small splits develop where the asphalt meets the concrete.',-32),
'Sink':('Settlement','The asphalt drops beside the gutter while the concrete stays fixed.',42),
'Lift':('Uplift','A short ridge rises at the opposite edge. The cause is hypothetical.',64),
'Ravel':('Raveling','Patches lose surface grains and binder near the edge.',-60),
'Ruts':('Wheel ruts','The low camera looks along shallow tracks with changing wheel positions.',82),
'Split':('Transverse split','A fracture crosses the traveled lane.',109),
'Fatigue':('Fatigue cracks','A network of small interconnected cracks along a loaded wheel path.',-13),
'Holes':('Potholes','Local areas of material loss grow around the existing break.',9.9),
'WestBend':('West bend','The road curves toward the first junction.',-137),
'Crossing':('Western junction','The gutter treatment tapers at the side street.',-79),
'West':('Western frontage','Street-level view past the first intersection.',-53),
'Pair':('West of 6570','A cluster of fractures against a longer stretch of intact road.',-8),
'Block':('6570 Del Playa','The central stretch in its street context.',24),
'Central':('Middle frontage','Looking toward the area with edge settlement.',36),
'East':('Opposite curb','Looking back toward the raised margin.',71),
'Overlook':('Eastern overview','A higher view along the two wheel paths.',115),
'Junction':('Eastern junction','Looking back through the intersection.',150),
'End':('East end','A return view from the last section of the modeled road.',184),
'Return':('Reverse angle','Looking back across the broken surface near 6570.',9.9),
'Above':('Above 6570','The old repair and new wear in plan.',10)}
route=['WestBend','Crossing','West','Pair','Block','Central','East','Overlook','Junction','End']
types=list(labels)[:8]
def font(n):return ImageFont.truetype('segoeuib.ttf',n)
def shot(k,where='after'):return Image.open(work/where/(k+'.png')).convert('RGB')
def board(file,items,rows,cols=2):
    w=round(1536/cols)-12
    h=min(round(w*2/3),int(1584/rows)-46)
    image=Image.new('RGB',((w+10)*cols+2,(h+45)*rows+2),'#10181b')
    draw=ImageDraw.Draw(image)
    for i,item in enumerate(items):
        if type(item)==tuple:k,title,where=item
        else:
            k=item;where='after';title=labels[k][0]
        dx=6+(i%cols)*(w+10);dy=3+i//cols*(h+45)
        draw.text((dx+5,dy+4),title,font=font(21),fill='#f1ede4')
        if k in labels:
            stamp=str(round(labels[k][2]+151))+' m'
            draw.text((dx+w-6,dy+5),stamp,font=font(19),fill='#f3bf7a',anchor='ra')
        image.paste(ImageOps.fit(shot(k,where),(w,h),method=Image.Resampling.LANCZOS,centering=(.5,({'Block':.95,'End':.99,'Overlook':.88,'Junction':.87,'Crossing':.73,'West':.76,'Pair':.72,'Central':.85,'WestBend':.84,'East':.85}.get(k,.56) if file=='Drive' else .56))),(dx,dy+36))
    image.save(work/(file+'.jpg'),quality=93,subsampling=0)
def report(folder):
    w=work/folder
    rec=json.loads((w/'receipt.json').read_text())
    log=(w/'engine.log').read_text(errors='replace')
    times=re.findall(r'OK shot .*?wall_ms=(\d+).*?[/\\]([A-Za-z]+)\.png',log)
    rec['times_ms']={k:int(ms) for ms,k in times}
    rec['captures']={}
    for k in rec['views']:
        a=shot(k,folder)
        assert a.size==(1344,896)
        small=np.asarray(a.resize((180,120))).astype(float)
        rec['captures'][k]=dict(hash=hashlib.sha256(a.tobytes()).hexdigest(),mean=round(small.mean(),2),sd=round(small.std(),2))
        assert small.std()>5 and 5<small.mean()<248,(k,small.mean(),small.std())
    rec['repeat_MAE']=round(float(np.mean(abs(np.array(shot('Holes',folder),float)-np.array(shot('Repeat',folder),float)))),3)
    print(folder,len(times),len(rec['captures']),rec['repeat_MAE'],rec['times_ms'].get('Holes'),rec['times_ms'].get('Repeat'))
    return rec
def make():
    old,new=map(report,['before','after'])
    assert old['host']==new['host']
    assert all(new['views'][k]==v for k,v in old['views'].items())
    meta=json.loads((work/'mesh.json').read_text())
    assert meta['old']==old['scene'] and meta['new']==new['scene']
    (work/'captures.json').write_text(json.dumps(dict(before=old,after=new),indent=2))
    board('Damage',types,4)
    board('Gutter',types[:4],2)
    board('Tracks',types[4:],2)
    board('Drive',route,5)
    board('West',route[:6],3)
    board('East',route[4:],3)
    board('Ground',['Holes','Return','Above','Block'],2)
    board('Compare',[(k,labels[k][0]+('   /   Existing' if w=='before' else '   /   Varied'),w) for k in ('Joint','Lift','Fatigue','Holes') for w in ('before','after')],4)
    rows={k:dict(name=v[0],detail=v[1],m=round(v[2]+151),pair=k in old['views'],type=k in types) for k,v in labels.items()}
    source=Path(__file__).with_name('avenue.html').read_text(encoding='utf-8-sig')
    (work/'Del-Playa.html').write_text(source.replace('@@FRAMES@@',json.dumps(rows)),encoding='utf8')
def pack():
    paths=[f for ext in ['*.md','*.html','*.jpg','*.json','before/*.jpg','after/*.jpg'] for f in work.glob(ext)]
    with zipfile.ZipFile(work/'Del-Playa.zip','w') as z:
        for f in paths:z.write(f,f.relative_to(work))
    with zipfile.ZipFile(work/'Del-Playa.zip') as z:assert z.testzip() is None
    print(len(paths),(work/'Del-Playa.zip').stat().st_size)
if __name__=='__main__':pack() if '--pack' in sys.argv else make()

