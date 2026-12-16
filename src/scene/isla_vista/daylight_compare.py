"""Compare two private Studio results, using only the original captured pixels."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import argparse,hashlib,json,re
import numpy as np

root=Path(__file__).resolve().parents[3]/'out/agents'
def read(label):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',label):
        raise ValueError('Expected the private session directory name')
    folder=root/label
    receipt=json.loads((folder/'result.json').read_text())
    frame=folder/'frame.png'
    if hashlib.sha256(frame.read_bytes()).hexdigest()!=receipt['frame']:
        raise ValueError('Capture checksum mismatch')
    log=(folder/'game.log').read_text(errors='replace')
    for field,pattern in [('camera',r'Captured current view at ([^\n]+)'),
                          ('scene',r'Loaded cooked .*? s \(([^)]+)\) from (.+)')]:
        receipt[field]=re.findall(pattern,log)[-1]
    return receipt,Image.open(frame).convert('RGB')

def compare(base,study):
    a,b=map(read,(base,study))
    for key in ('host','frames','camera','preset','scene','mode'):
        if a[0][key]!=b[0][key]:
            raise RuntimeError('Mismatched '+key)
    if a[0].get('daylight','studio')!='studio' or b[0].get('daylight','studio')=='studio':
        raise ValueError('Supply a default view followed by a lighting study')
    w,h=a[1].size
    assert b[1].size==(w,h)
    canvas=Image.new('RGB',(w*2+36,h+64),'#101c22')
    draw=ImageDraw.Draw(canvas)
    f=ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf',21)
    for i,(frame,title) in enumerate([(a[1],'Current'),(b[1],'High sun · '+b[0]['daylight'].title())]):
        x=12+i*(w+12)
        canvas.paste(frame,(x,52))
        draw.text((x,11),title,font=f,fill='#fff2dc')
    dest=root/study
    canvas.save(dest/'compare.png',optimize=True)
    delta=abs(np.asarray(a[1],float)-np.asarray(b[1],float)).mean(2)
    stats=dict(base=base,study=study,mean_channel_difference=float(delta.mean()),
               fraction_over_15=float((delta>15).mean()))
    (dest/'comparison.json').write_text(json.dumps(stats,indent=2))
    print(stats)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline')
    p.add_argument('study')
    args=p.parse_args()
    compare(args.baseline,args.study)
