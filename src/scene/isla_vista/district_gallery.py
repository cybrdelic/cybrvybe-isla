"""Matched, archive-verified pairs of the last published district scene."""
from front_install import stage,lab,digest
from PIL import Image,ImageDraw,ImageFont
import json,re,sys,zipfile
from pathlib import Path
work=lab/'district'
road=lab/'asphalt'
def build():
    info=json.loads((work/'new.json').read_text())
    old=json.loads((work/'baseline.json').read_text())
    previous=json.loads((road/'after.json').read_text())
    assert info['scene']==digest(stage/'block.gltf')
    assert old['scene']==previous['scene']
    cards=[];files=[];good=[]
    names={'Street':'6570 from above','East':'East end of Del Playa','Opposite':'Oceanside frontage','Edge':'Curb, walk and gutter','West':'Western approach','Facade':'Stucco and footpath','Traffic':'Wheel-path damage','Patches':'Looking east','Repair':'New asphalt','Break':'Missing fragment','Along':'At road height','Gutter':'Surface at the gutter','Across':'Full house','Aggregate':'Exposed aggregate'}
    sheet=Image.new('RGB',(1484,1400),'#14212a')
    for label,title in names.items():
        if label in old['angles']:
            src=work/f'baseline-{label}.png';cam=old
        else:src=road/f'after-{label}.png';cam=previous
        dst=work/f'new-{label}.png'
        if not dst.is_file() or dst.stat().st_mtime_ns<(work/'new.json').stat().st_mtime_ns:continue
        assert info['angles'][label]==cam['angles'][label]
        a=Image.open(src).convert('RGB');b=Image.open(dst).convert('RGB')
        assert a.size==b.size==(1536,1024)
        b.save(work/f'new-{label}.jpg',quality=94,subsampling=0)
        board=Image.new('RGB',(1588,580),'#101b22')
        for j,p in enumerate((a,b)):
            x=8+790*j
            board.paste(p.resize((782,521),Image.Resampling.LANCZOS),(x,48))
            ImageDraw.Draw(board).text((x+5,9),('Before','After')[j]+'    /    '+title,font=ImageFont.truetype('segoeuib.ttf',19),fill='white')
        pair=work/f'{label}-pair.jpg';board.save(pair,quality=96,subsampling=0)
        i=len(good);x=3+i%3*494;y=6+i//3*278
        sheet.paste(b.resize((413,275)),(x,y))
        good.append(label)
        cards.append(f'<article id="{label}"><h2>{title}</h2><img src="{pair.name}" alt="Original and revised {title.lower()}"><a href="{src.relative_to(lab).as_posix().replace("district/","").replace("asphalt/","../asphalt/")}">Original PNG</a> &nbsp; <a href="{dst.name}">Revised PNG</a></article>')
        files.extend((src,dst,pair))
    sheet.save(work/'Overview.jpg',quality=89)
    print('Compared',len(good),good,flush=True)
    if '--partial' in sys.argv:return
    assert len(good)==len(names)
    times={}
    for log in [work/'baseline.log',road/'after.log',work/'new.log']:
        times[log.parent.name+'/'+log.name]=[int(v) for v in re.findall('OK shot .*?wall_ms=([0-9]+)',log.read_text(errors='replace'))]
    assert len(times['district/new.log'])==15
    (work/'timing-ms.json').write_text(json.dumps(times))
    html='''<!doctype html><html lang="en"><meta charset="UTF-8"><meta name="viewport" content="width=device-width"><title>Del Playa • comparison gallery</title><style>body{margin:0 auto;max-width:1588px;background:#101b22;color:#fafafa;padding:2vw;font:16px system-ui}h1{font-size:clamp(26px,3.5vw,54px);letter-spacing:-.04em}nav{display:flex;gap:8px;flex-wrap:wrap}nav a{border-radius:3px;padding:8px 11px;background:#243743;text-decoration:none}a{color:#f8c388}article{margin-top:46px}img{width:100%}p{color:#b8cfda}</style><h1>Del Playa • surface review</h1><p>Cybrvybe • same camera pairs • 1536 × 1024 • DLSS Ray Reconstruction • 36 static frames per shot</p><nav>'''+''.join(f'<a href="#{k}">{v}</a>'for k,v in names.items())+'</nav>'+''.join(cards)+'</html>'
    html=html.replace('</nav>','<a href="#geometry">Mesh only</a><a href="Notes.md">Test notes</a></nav>')
    html=html.replace('</html>', '<article id="geometry"><h2>Geometry without textures</h2><img src="Mesh.jpg" alt="East end slab joints and gutter from two angles"></article><article><h2>Open Studio session</h2><img src="Studio.jpg" alt="Current camera after hot reload"></article></html>')
    (work/'Compare.html').write_text(html,encoding='utf8')
    files.extend(work/k for k in ['Compare.html','results.json','filter.json','baseline.json','new.json','timing-ms.json','Notes.md','Answer.md','Mesh.jpg','Studio.jpg','district.json','filtered/filter.json','filtered/new.json','filtered/new-Facade.png','filtered/new-Edge.png','new-Repeat.png'])
    files.append(road/'after.json')
    files.append(work/'measurements.json')
    assert all((work/url).exists() for url in re.findall(r'(?:src|href)="(?!#)([^"]+)"',html))
    dest=work/'Del-Playa.zip'
    with zipfile.ZipFile(dest,'w') as z:
        for file in files:z.write(file,file.relative_to(lab).as_posix())
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
    print('Checked',len(files),'files',dest.stat().st_size)
if __name__=='__main__':build()
