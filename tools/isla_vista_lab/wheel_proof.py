"""Inspect published position buffers and matched pavement shots."""
from front_install import stage,lab,live,read,digest,manifest
from road_survey import get,axes,local
from joint_clay import raster
from PIL import Image,ImageFont,ImageDraw
import numpy as np,json,re,sys
folder=lab/'road-restore'/'paths'
font=ImageFont.truetype('segoeuib.ttf',20)
def verify():
    g,r=get(stage)
    assert digest(stage/'block.gltf')==digest(live/'block.gltf')==read(stage,manifest)['scene']
    earlier=read(folder/'desktop','block.gltf')
    assert g['nodes']==earlier['nodes'] and g['materials']==earlier['materials']
    assert g['images']==earlier['images']
    assert g['buffers'][0]['byteLength']==(stage/'block.bin').stat().st_size
    for mesh,prior in zip(g['meshes'],earlier['meshes']):
        assert len(mesh['primitives'])==len(prior['primitives'])
        for a,b in zip(mesh['primitives'],prior['primitives']):
            if a==b:continue
            assert a['indices']==b['indices'] and a['material']==b['material']
            assert a['attributes']['TEXCOORD_0']==b['attributes']['TEXCOORD_0']
            assert g['materials'][a['material']]['name'] in ('6570 asphalt','Chip seal')
    node=next(n for n in g['nodes'] if n['name']=='G | Running surface')
    def surface(scene):
        return next(pr for pr in scene['meshes'][node['mesh']]['primitives'] if scene['materials'][pr['material']]['name']=='6570 asphalt')
    old=surface(earlier);new=surface(g)
    p=r(new['attributes']['POSITION']).reshape(-1,3)
    original=r(old['attributes']['POSITION']).reshape(-1,3)
    assert np.array_equal(p[:,[0,2]],original[:,[0,2]])
    f=r(new['indices']).reshape(-1,3)
    s,d,h=axes(local(node,p))
    print('Road faces',len(f),'Range',float(s.min()),float(s.max()),'m')
    board=Image.new('RGB',(1480,1056),'#15212a')
    for j,positions in enumerate((original,p)):
        # Positions only. Fixed side light, 5x height exaggeration.
        xyz=np.column_stack((s*60+20,d*60+6,(positions[:,1]+.482)*300))
        img=np.full((474,1480),25,np.uint8)
        raster(xyz,f,np.full(img.shape,-1e15),img)
        board.paste(Image.fromarray(img),(0,j*528+48))
        ImageDraw.Draw(board).text((16,12+j*528),['Before','Revised'][j]+'    /    untextured running surface, vertical scale ×5    /    repair inserts omitted',font=font,fill='white')
    board.save(folder/'Relief.jpg',quality=94)
    print('Verified unchanged footprints, UVs, bindings and indices.')
def gallery():
    old=read(folder.parent,'wear.json')
    new=read(folder,'paths.json')
    assert new['scene']==digest(stage/'block.gltf')
    for key in new['angles']:
        file=folder/f'paths-{key}.png'
        if not file.exists() and '--partial' in sys.argv:continue
        x=Image.open(file).convert('RGB')
        assert x.size==(1536,1024)
        x.save(folder/(key+'.jpg'),quality=94,subsampling=0)
        if key not in ('Traffic','Street'):continue
        assert old['angles'][key]==new['angles'][key]
        board=Image.new('RGB',(1588,576),'#14212a')
        for j,pic in enumerate((Image.open(folder.parent/f'wear-{key}.png').convert('RGB'),x)):
            board.paste(pic.resize((784,523),Image.Resampling.LANCZOS),(6+j*792,47))
            ImageDraw.Draw(board).text((12+j*792,9),['Before','Revised'][j]+'    /    '+('6570 Del Playa' if key=='Traffic' else 'Above the street'),font=font,fill='white')
        board.save(folder/(key+'-pair.jpg'),quality=95,subsampling=0)
    if '--partial' in sys.argv:return
    measurements={}
    for path in (folder.parent/'wear.log',folder/'paths.log'):
        pairs=re.findall(r'OK shot .*?wall_ms=(\d+).*?-(\w+).png',path.read_text(errors='replace'))
        measurements[path.name]={key:int(t) for t,key in pairs}
    assert len(measurements['paths.log'])==6
    (folder/'measurements.json').write_text(json.dumps(measurements,indent=2))
    print(measurements)
if __name__=='__main__':
    if '--check' in sys.argv:verify()
    else:gallery()
