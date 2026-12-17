"""Check the restored material and the single colour-buffer change, then compare captures."""
from front_install import lab,stage,live,read,digest,manifest
import sys, re, json
from PIL import Image,ImageDraw,ImageFont
import numpy as np
d=lab/'road-restore'
dest=d/'wear'
def verify():
    g=read(stage,'block.gltf')
    last=read(dest/'desktop','block.gltf')
    orig=read(lab/'district/prior/main','block.gltf')
    assert digest(stage/'block.gltf')==read(live,manifest)['scene']==digest(live/'block.gltf')
    assert digest(dest/'desktop'/'block.gltf')==read(d,'restored.json')['scene']
    node=next(n for n in g['nodes'] if n['name']=='G | Running surface')
    def road(scene):
        return next(p for p in scene['meshes'][node['mesh']]['primitives'] if scene['materials'][p['material']]['name']=='6570 asphalt')
    p=road(g)
    assert g['materials'][p['material']]==orig['materials'][p['material']]
    index=p['attributes']['COLOR_0']
    assert index==len(g['accessors'])-1
    buf=g['bufferViews'].pop()
    acc=g['accessors'].pop()
    assert acc['bufferView']==len(g['bufferViews'])
    assert buf['byteOffset']==last['buffers'][0]['byteLength']
    assert acc['count']==1852648 and acc['count']*12==buf['byteLength']
    for path in [stage,live]:
        with (path/'block.bin').open('rb') as f:
            f.seek(buf['byteOffset'])
            assert f.read()==(dest/'tones.bin').read_bytes()
    p['attributes']['COLOR_0']=road(last)['attributes']['COLOR_0']
    g['buffers'][0]['byteLength']-=buf['byteLength']
    assert p==road(orig) and g==last
    print('Only the 6570 asphalt COLOR_0 changed. Prior response, faces and UVs match.')
def compare():
    conf=read(d,'wear.json')
    assert digest(stage/'block.gltf')==conf['scene']
    labels={'Traffic':'6570  /  wheel paths','Street':'Del Playa  /  elevated','Along':'Road level','Break':'Fracture detail','Close':'Closer to the curb','Aggregate':'Exposed aggregate','Gutter':'Gutter'}
    board=Image.new('RGB',(1504,3*537),'#131a21')
    font=ImageFont.truetype('segoeuib.ttf',19)
    grid=['Traffic','Street','Along','Break','Close','Aggregate']
    stats={}
    for key,title in labels.items():
        src=d/f'wear-{key}.png'
        if not src.is_file() and '--partial' in sys.argv:continue
        assert src.stat().st_mtime_ns>(d/'wear.json').stat().st_mtime_ns
        x=Image.open(src).convert('RGB')
        assert x.size==(1536,1024)
        x.save(dest/(key+'.jpg'),quality=95,subsampling=0)
        if key in grid:
            i=grid.index(key);u=752*(i%2);v=537*(i//2)
            board.paste(x.resize((744,496),Image.Resampling.LANCZOS),(u+4,v+37))
            ImageDraw.Draw(board).text((u+8,v+5),title,font=font,fill='white')
        if key in ['Traffic','Street','Along']:
            sheet=Image.new('RGB',(1580,570),'#131a21')
            for j,(stage_name,label) in enumerate([('restored','Earlier asphalt'),('wear','Subtler tire wear')]):
                assert read(d,stage_name+'.json')['angles'][key]==conf['angles'][key]
                image=Image.open(d/f'{stage_name}-{key}.png').convert('RGB')
                sheet.paste(image.resize((782,521),Image.Resampling.LANCZOS),(4+790*j,44))
                ImageDraw.Draw(sheet).text((9+790*j,8),label,font=font,fill='white')
            sheet.save(dest/(key+'-pair.jpg'),quality=95,subsampling=0)
    if '--partial' in sys.argv:return
    board.thumbnail((1490,1592),Image.Resampling.LANCZOS)
    board.save(dest/'Views.jpg',quality=92)
    for name in ['flat','restored','wear']:
        pairs=re.findall(r'OK shot .*?wall_ms=(\d+).*?-(\w+).png',(d/(name+'.log')).read_text(errors='replace'))
        stats[name]={key:int(ms) for ms,key in pairs}
        assert len(pairs)==len(read(d,name+'.json')['angles'])+1
    (dest/'timings.json').write_text(json.dumps(stats,indent=2))
    print(stats)
if __name__=='__main__':
    verify()
    if '--check' not in sys.argv:compare()
