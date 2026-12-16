from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
work=Path(__file__).resolve().parents[3]/'renders/6570/growth/frontage/mineral'
board=Image.new('RGB',(1548,1276),'#111d21')
draw=ImageDraw.Draw(board)
for col,title in enumerate(['Material and geometry','Geometry only']):
    draw.text((16+col*764,12),title,fill='#faf7ef',font=ImageFont.truetype('segoeuib.ttf',26))
    for row,kind in enumerate(('cap','nose')):
        f=work/f'{kind}-{"gray" if col else "second"}.png'
        image=Image.open(f).convert('RGB')
        assert image.size==(752,456)
        board.paste(image,(16+764*col,61+469*row))
im=Image.open(work/'joint-second.png').convert('RGB')
board.paste(im.crop((0,90,752,350)),(16,1000))
draw.multiline_text((811,1028),'6570     /     Wear at exposed edges\n\nWall cap, curb and sidewalk joint\nCycles render of the exported surfaces\nJoint filler and surroundings omitted',fill='#f0f1eb',font=ImageFont.truetype('segoeui.ttf',27),spacing=7)
board.save(work/'Breakage.jpg',quality=94)
board.thumbnail((1030,880));board.save(work/'break-sm.jpg',quality=91)
print('Breakage.jpg')
