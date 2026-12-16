"""Compare the unchanged scene with the user's photo references."""
from compare import root,font
from PIL import Image,ImageOps,ImageDraw
from pathlib import Path
folder=Path(__file__).resolve().parents[5]/'.codex-attachments/1b566789-1960-454c-a745-ff9d6d3d3c8d'
def photo(i,box):return Image.open(next(folder.rglob(str(i)+'.jpg'))).convert('RGB').crop(box)
def pic(s,box):return Image.open(root/('final-installed'+s+'.png')).convert('RGB').crop(box)
im=Image.new('RGB',(1520,1138),'#10191e')
b=ImageDraw.Draw(im)
b.text((16,14),'Road photographs     /     Existing Isla Vista mesh in Cycles',font=font(29),fill='#ffd18f')
rows=[
[('Curtis Paving   /   crack junction',photo(1000221369,(0,748,321,975))),('Del Playa   /   intact surface',pic('-low',(55,65,1045,720)))],
[('Pavement Interactive   /   exposed aggregate',Image.open(root/'refs/pothole-2.jpg')),('Del Playa   /   broken edge',pic('-low',(0,438,915,1024)))]]
for n,row in enumerate(rows):
    for col,(label,img) in enumerate(row):
        x=14+col*752;y=61+n*514
        b.text((x,y),label,font=font(21),fill='white')
        im.paste(ImageOps.fit(img,(740,464),method=Image.Resampling.LANCZOS),(x,y+35))
b.text((14,1096),'Different sites and camera angles. Compare opening width, edge height and the transition to loose stone.',font=font(18),fill='#c2ced0')
im.save(root/'Street.jpg',quality=94,subsampling=0)
