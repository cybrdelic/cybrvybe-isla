from PIL import Image,ImageDraw,ImageFont
from front_install import stage,live,lab,read,digest
import re,sys,json
d=lab/'distress'
labels={'Traffic':'6570  /  street view','East':'East neighbor','West':'West neighbor','Walk':'Panel transition','Length':'Looking along Del Playa','Street':'Elevated','Plan':'Overhead','Repair':'Cutback and rim','Break':'Breakout','Gutter':'Gutter'}
font=ImageFont.truetype('segoeuib.ttf',19)
def show():
    pre=read(d,'baseline.json')
    post=read(d,'revised.json')
    assert pre['angles']==post['angles']
    assert post['scene']==digest(stage/'block.gltf')==digest(live/'block.gltf')
    cards=[]
    sheet=Image.new('RGB',(1472,1416),'#111a22')
    for key,title in labels.items():
        file=d/f'revised-{key}.png'
        if not file.exists() or file.stat().st_mtime_ns<(d/'revised.json').stat().st_mtime_ns:continue
        im=Image.open(file).convert('RGB')
        im.save(d/(key+'.jpg'),quality=94,subsampling=0)
        board=Image.new('RGB',(1584,572),'#111a22')
        for i,p in enumerate([Image.open(d/f'baseline-{key}.png').convert('RGB'),im]):
            assert p.size==(1536,1024)
            board.paste(p.resize((784,523),Image.Resampling.LANCZOS),(4+i*792,44))
            ImageDraw.Draw(board).text((11+i*792,8),['Before','Revised'][i]+'    /    '+title,font=font,fill='white')
        board.save(d/f'{key}-pair.jpg',quality=95,subsampling=0)
        j=len(cards)
        if j<9:sheet.paste(im.resize((484,322),Image.Resampling.LANCZOS),(4+j%3*489,4+j//3*327))
        cards.append(f'<article id="{key}"><h2>{title}</h2><img src="{key}-pair.jpg"><a href="baseline-{key}.png">Before</a> · <a href="revised-{key}.png">Revised full resolution</a></article>')
    sheet.crop((0,0,1472,985)).save(d/'Review.jpg',quality=93)
    print('Ready',len(cards))
    if '--partial' in sys.argv:return
    assert len(cards)==len(labels)
    times={}
    for variant in ('baseline','revised'):
        pairs=re.findall(r'OK shot .*?wall_ms=(\d+).*?-(\w+).png',(d/f'{variant}.log').read_text(errors='replace'))
        assert len(pairs)==11
        times[variant]={label:int(t) for t,label in pairs}
    print(times)
    (d/'time.json').write_text(json.dumps(times,indent=2))
    html='''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Del Playa | Road and concrete</title><style>body{background:#111a22;color:#edf0ef;max-width:1600px;margin:auto;padding:4%;font:16px system-ui}img{width:100%}a{color:#efbd84}h1{font-size:clamp(26px,5vw,64px);letter-spacing:-.04em}article{margin:3em 0}h2{font-weight:500}</style><h1>Del Playa / road repairs</h1><p>Cybrvybe Vulkan · DLSS RR · 1536 × 1024 · 36 static frames per capture</p>'''+ ' · '.join(f'<a href="#{k}">{k}</a>' for k in labels)+''.join(cards)+'<h2>Fracture model before mesh sampling</h2><img src="Damage.jpg"><a href="Notes.md">Checks and limitations</a></html>'
    (d/'Compare.html').write_text(html,encoding='utf-8')
if __name__=='__main__':show()
