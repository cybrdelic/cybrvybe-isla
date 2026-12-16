from road_cameras import folder,angles
from front_install import digest,stage
from PIL import Image,ImageDraw,ImageFont
import json,numpy as np,re
from scipy.ndimage import gaussian_filter
def gallery():
    labels={'Break':'Fracture','Along':'At road height','Aggregate':'Exposed stone','Gutter':'At the gutter','Traffic':'Street level','Across':'Full frontage'}
    pre=json.loads((folder/'before.json').read_text());post=json.loads((folder/'after.json').read_text())
    survey=json.loads((folder/'survey.json').read_text())
    assert post['scene']==digest(stage/'block.gltf') and pre['scene']==survey['scene']!=post['scene']
    table={}
    for k in ('before','survey','after'):
        log=(folder/(k+'.log')).read_text(errors='replace')
        a=[int(v) for v in re.findall('OK shot .*?wall_ms=([0-9]+)',log)]
        assert len(a)=={'before':5,'survey':2,'after':10}[k]
        table[k]=a
    (folder/'timings-ms.json').write_text(json.dumps(table,indent=2))
    print('Static shot time in ms',table)
    pairs=['<h2>Across the road</h2><a href="after-Street.png"><img src="after-Street.png" alt="Looking over the road and repairs"></a>']
    pairs.append('<h2>Damage distribution</h2><a href="Plan.jpg"><img src="Plan.jpg" alt="Plan of fracture fields and the four repairs"></a>')
    for key,title in [('Patches','Looking east'),('Repair','Rolled repair')]:
        assert (folder/f'after-{key}.png').stat().st_mtime_ns>(folder/'after.json').stat().st_mtime_ns
        pairs.append(f'<h2>{title}</h2><a href="after-{key}.png"><img src="after-{key}.png" alt="{title}"></a>')
    for name,label in labels.items():
        earlier='before' if name in pre['angles'] else 'survey'
        assert (pre if earlier=='before' else survey)['angles'][name]==post['angles'][name]
        pics=[]
        for prefix in (earlier,'after'):
            src=folder/(prefix+'-'+name+'.png')
            assert src.stat().st_mtime_ns>=(folder/(prefix+'.json')).stat().st_mtime_ns
            pic=Image.open(src).convert('RGB')
            assert pic.size==(1536,1024)
            pics.append(pic)
        def pair(images,path):
            board=Image.new('RGB',(1588,579),'#111d24')
            draw=ImageDraw.Draw(board)
            for i,im in enumerate(images):
                im=im.copy()
                im.thumbnail((782,523),Image.Resampling.LANCZOS)
                board.paste(im,(8+i*790,46))
                draw.text((13+i*790,10),['Before','After'][i]+'    /    '+label,fill='white',font=ImageFont.truetype('segoeuib.ttf',19))
            board.save(folder/path,quality=96,subsampling=0)
        pair(pics,name+'-pair.jpg')
        if name in ('Traffic','Break','Along'):
            first=Image.open(folder/'first'/('after-'+name+'.png')).convert('RGB')
            pair([first,pics[1]],name+'-revision.jpg')
            pairs.append(f'<h2>{label} • first fracture pass and revised network</h2><img src="{name}-revision.jpg" alt="Initial and revised fracture geometry">')
        if name in ('Gutter','Aggregate','Break'):pair([im.crop((385,326,1167,849)) for im in pics],name+'-detail.jpg')
        pairs.append(f'<h2>{label}</h2><img src="{name}-pair.jpg" alt="Before and after at {label}"><p>Original PNGs &nbsp; <a href="{earlier}-{name}.png">Before</a> &nbsp; <a href="after-{name}.png">After</a></p>')
    (folder/'Compare.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Del Playa / Asphalt</title><style>body{font:16px system-ui;background:#111d24;color:white;max-width:1588px;margin:auto;padding:2vw}h1{font-size:clamp(22px,3vw,48px)}img{width:100%;display:block}h2{margin:2em 0 .3em}a{color:#ffbc84}p{color:#bbcfdd}</style><h1>6570 Del Playa &nbsp; / &nbsp; Asphalt</h1><p>Cybrvybe • six fixed cameras • 1536 × 1024 • native DLSS Ray Reconstruction • 36 frames per shot</p><a href="Mesh.jpg">Untextured geometry and depth profile</a> &nbsp; <a href="Notes.md">Methods and limitations</a>'''+''.join(pairs)+'<h2>Geometry</h2><img src="Mesh.jpg" alt="Untextured pavement and section"></html>',encoding='utf8')
    for p in ['before','after']:
        def high(name):
            a=np.asarray(Image.open(folder/(p+'-'+name+'.png')).convert('L').crop((431,716,1100,953)),float)
            return (a-gaussian_filter(a,1.6))/a.mean()
        a=high('Gutter');b=high('Repeat')
        print(p,'Gutter shared high contrast %',100*np.sqrt(max(0,np.mean(a*b))))
if __name__=='__main__':gallery()
