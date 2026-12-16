from edge_failure import *
from avenue_shots import shot
from PIL import Image,ImageDraw,ImageFont
def macro():
    shots.work=out
    shots.views.update({'Lip':shot((-31.47,.62,.19),(-32,.47,-.014),42),
                        'Base':shot((42.44,.75,.16),(42.01,.51,-.042),47),
                        'Outer':shot((175.65,5.93,.27),(175.08,6.15,-.032),42),
                        'Band':shot((18.63,3.68,1.29),(15.8,3.53,0),24)})
    shots.capture('micro',['Lip','Base','Outer','Band'])
def board():
    pic=Image.new('RGB',(1552,1116),'#101819');dr=ImageDraw.Draw(pic)
    font=ImageFont.truetype('segoeuib.ttf',22)
    for i,(name,title) in enumerate([('Lip','Gutter lip   /   119 m'),('Base','Exposed base   /   193 m'),('Outer','Outer wheel path   /   326 m'),('Band','Cross-lane fracture   /   167 m')]):
        x=6+(i%2)*774;y=4+(i//2)*553
        dr.text((x+3,y),title,font=font,fill='#ffcd86')
        frame=Image.open(out/'micro'/(name+'.png')).convert('RGB')
        assert frame.size==(1344,896)
        pic.paste(frame.resize((766,511),Image.Resampling.LANCZOS),(x,y+34))
    pic.save(out/'Close.jpg',quality=95,subsampling=0)
def relief():
    from avenue_relief import run as inspect
    inspect(source=dest,output=out/'Relief.jpg',custom_cams=[(-44,6.45,3.1,.08),(-32,.62,.84,.12),(16,3.7,4.2,.21),(16,3.7,4.2,3.35),(42,.68,.86,.17),(175,6.11,.67,3.32)])
if __name__=='__main__':
    import sys
    if 'clay' in sys.argv:relief()
    elif 'board' in sys.argv:board()
    else:macro();board()
