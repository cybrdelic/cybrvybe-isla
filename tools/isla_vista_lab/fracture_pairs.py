"""Matched camera comparison boards for the installed Cybrvybe renders."""
from front_install import read,lab,digest,stage,live
from PIL import Image,ImageDraw,ImageFont
import json,re
w=lab/'fracture-uv'
def boards():
    a,b=[read(w,v+'.json') for v in ['before','revised']]
    assert a['angles']==b['angles']
    assert b['scene']==digest(stage/'block.gltf')==digest(live/'block.gltf')
    font=ImageFont.truetype('segoeuib.ttf',19)
    names={'Lip':'Fracture lip','AcrossLip':'Reverse angle','Break':'Breakout','Traffic':'Street view','Gutter':'Gutter','Detail':'Crack wall   /   native crop'}
    for key,title in names.items():
        size=(766,862) if key=='Detail' else (786,524)
        board=Image.new('RGB',(size[0]*2+12,size[1]+48),'#101a23')
        draw=ImageDraw.Draw(board)
        for i,variant in enumerate(['before','revised']):
            f=w/f"{variant}-{'Lip' if key=='Detail' else key}.png"
            assert f.stat().st_mtime_ns>(w/(variant+'.json')).stat().st_mtime_ns
            im=Image.open(f).convert('RGB')
            assert im.size==(1536,1024)
            if key=='Detail':im=im.crop((237,146,1003,1008))
            else:
                if i:im.save(w/(key+'.jpg'),quality=95,subsampling=0)
                im=im.resize(size,Image.Resampling.LANCZOS)
            x=4+i*(size[0]+4)
            draw.text((x+8,8),('Before','Revised')[i]+'     /     '+title,font=font,fill='#f4f3ee')
            board.paste(im,(x,44))
        board.save(w/f'{key}-pair.jpg',quality=96,subsampling=0)
    times={}
    for v in ['before','revised']:
        log=(w/(v+'.log')).read_text(errors='replace')
        times[v]={k:int(t) for t,k in re.findall(r'OK shot .*?wall_ms=(\d+).*?-(\w+).png',log)}
        assert len(times[v])==6
    (w/'times.json').write_text(json.dumps(times,indent=2))
    print(len(names),'pairs',times)
if __name__=='__main__':boards()
