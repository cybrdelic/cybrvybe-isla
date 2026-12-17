"""Photographs only appear in these comparison boards, never in the scene."""
from compare import root,font
from PIL import Image,ImageOps,ImageDraw
from pathlib import Path
import shutil
folder=Path(__file__).resolve().parents[5]/'.codex-attachments/1b566789-1960-454c-a745-ff9d6d3d3c8d'
def photo(i,box):return Image.open(next(folder.rglob(str(i)+'.jpg'))).convert('RGB').crop(box)
def frame(s,box=None):
    im=Image.open(root/('final-'+s+'.png')).convert('RGB')
    return im.crop(box) if box else im
def grid(title,rows,path,foot):
    w=730;h=412
    im=Image.new('RGB',(1500,1492),'#10191e')
    b=ImageDraw.Draw(im)
    b.text((16,8),title,font=font(29),fill='#ffd18f')
    for n,row in enumerate(rows):
        for col,(label,pic) in enumerate(row):
            x=14+col*742;y=54+n*463
            b.text((x,y),label,font=font(21),fill='white')
            im.paste(ImageOps.fit(pic,(w,h),method=Image.Resampling.LANCZOS),(x,y+34))
    b.text((14,1443),foot,font=font(18),fill='#c2ced0')
    im.save(root/path,quality=94,subsampling=0)
shutil.copyfile(root.parent/'fracture-uv/Break.jpg',root/'Break.jpg')
grid('Reference photographs     /     Del Playa study',[
[('Curtis Paving    ·    linked fissures',photo(1000221369,(0,750,320,968))),('Cycles    ·    first connections',frame('3-low',(0,150,1050,743)))],
[('Driveway    ·    Asphalt Repair Solutions',photo(1000221375,(7,90,647,390))),('Cycles    ·    wheel path breakup',frame('4',(0,215,1536,1024)))],
[('Lost surface    ·    Envirotac',photo(1000221371,(7,83,647,399))),('Cycles    ·    exposed base',frame('5-low'))]],'Field.jpg','Photographs from your screenshots. Different locations, light and scale. The reference driveway is wet and the study is dry.')
grid('6570 Del Playa     /     Same camera and sun',[
[('Isla Vista road mesh    ·    Cycles',frame('installed')),('Load study    ·    stage 04',frame('3'))],
[('Isla Vista road mesh    ·    Cycles close-up',frame('installed-low')),('Load study    ·    stage 04 close-up',frame('3-low'))],
[('Rejected fill    ·    stage 06',Image.open(root/'first-fill.jpg')),('Revised fill    ·    stage 06',frame('5-low'))]],'Benchmark.jpg','Top two rows compare the street mesh with the study. The last row isolates changes to the damaged surface and fill.')
