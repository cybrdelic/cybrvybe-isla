"""Summarize actual paired Studio presents. Keep unrelated host builds separate."""
import json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
root=Path(__file__).resolve().parents[1]
agents=root/'out/agents'
out=agents/'solar-range'
def sample(path):
    r=json.loads(path.read_text())
    m=r['measurements']
    log=path.with_name('game.log').read_text(errors='replace')
    mode=re.search(r'Created DLSS .*?\((.+?)\)',log)[1]
    p=path.with_name('profile.txt').read_text().splitlines()[m['warmup']:]
    rows=[[(k,float(v)) for k,v in (s.split('=') for s in line.split())] for line in p if 'PathTrace_GI_RT=' in line]
    if not rows:raise RuntimeError(str(path))
    def val(key):
        return np.array([sum(v for k,v in row if k==key) for row in rows])
    gi=val('PathTrace_GI_RT')
    gpu=np.array([sum(v for k,v in row if k[0].isupper()) for row in rows])
    q=lambda x:np.percentile(x,[10,50,90]).round(3).tolist()
    return dict(folder=path.parent.name,host=r['host'][:10],mode=mode,frames=r['frames'],warmup=m['warmup'],
        fps=m['fps'],frame=q(val('frame')),gi=q(gi),di=q(val('ReSTIR_DI_Spat')),total_lighting=q(gi+val('ReSTIR_DI_Spat')),
        pass_sum=q(gpu),position=re.search(r'Captured current view at (.+)',log)[1])
records=[]
for pattern in ['skyperf-*/result.json','giperf-*/result.json','gifixed-*/result.json','giload-*/result.json']:
    for path in sorted(agents.glob(pattern)):
        item=sample(path)
        records.append(item)
        print(item['folder'],item['host'],item['gi'],item['di'][1],item['total_lighting'][1],item['pass_sum'][1],item['fps'])
(out/'walk.json').write_text(json.dumps(records,indent=2))
if len(sys.argv)==3:
    def get(key):
        return next(i for i in records if i['folder'].startswith('gifixed-'+key+'-'))
    a,b=map(get,sys.argv[1:])
    for key in ['host','mode','frames','warmup','position']:
        assert a[key]==b[key],(key,a[key],b[key])
    x,y=[Image.open(agents/d['folder']/'frame.png').convert('RGB') for d in (a,b)]
    assert x.size==y.size==(1280,960)
    diff=np.abs(np.array(x,dtype=float)-np.array(y,dtype=float))
    print('8-bit channel MAE and p95',round(diff.mean(),3),np.percentile(diff,95))
    im=Image.new('RGB',(1560,652),'#10181f')
    draw=ImageDraw.Draw(im)
    for off,title,img,r in [(8,'Original',x,a),(784,'Optimized',y,b)]:
        im.paste(img.resize((768,576),Image.Resampling.LANCZOS),(off,66))
        draw.text((off+5,14),title,fill='white',font=ImageFont.truetype('segoeuib.ttf',22))
        draw.text((off+760,21),f"GI   {r['gi'][1]:.2f} ms     /     Direct   {r['di'][1]:.2f} ms",anchor='ra',fill='#c2d6e1',font=ImageFont.truetype('segoeui.ttf',18))
    im.save(out/'fixed.jpg',quality=95,subsampling=0)
