from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
work=Path(__file__).resolve().parents[3]/'renders/6570/growth/frontage/mineral'
canvas=Image.new('RGB',(1552,1598),'#152027')
draw=ImageDraw.Draw(canvas)
for x,label in [(16,'Earlier finish'),(784,'New finish')]:
    draw.text((x,10),label,font=ImageFont.truetype('segoeuib.ttf',30),fill='#f7f6ef')
for row,name in enumerate(['wall','walk','curb']):
    y=65+row*507
    for col,which in enumerate(['first','second']):
        frame=Image.open(work/f'{name}-{which}.png').convert('RGB')
        assert frame.size==(752,456)
        canvas.paste(frame,(16+col*768,y))
    draw.text((16,y+459),['Cement plaster   /   float strokes','Sidewalk   /   broom finish','Curb   /   exposed aggregate'][row],font=ImageFont.truetype('segoeuib.ttf',22),fill='#f7f6ef')
canvas.save(work/'Comparison.jpg',quality=94)
canvas.thumbnail((1050,1080));canvas.save(work/'small.jpg',quality=90)
gray=Image.new('RGB',(1520,456),'#152027')
for i,name in enumerate(['wall','walk']):gray.paste(Image.open(work/f'{name}-gray.png'),(768*i,0))
gray.save(work/'Relief.jpg',quality=94)
print('Comparison.jpg, Relief.jpg')
