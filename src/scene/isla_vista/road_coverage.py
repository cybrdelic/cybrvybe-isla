"""Plan diagnostic. Map fracture masks and actual patch face coverage in road coordinates."""
from road_survey import *
from front_install import live
from PIL import ImageDraw,ImageFont
import cv2
def plan():
    g,r=get(live)
    n=next(n for n in g['nodes'] if n['name']=='G | Running surface')
    pr=g['meshes'][n['mesh']]['primitives'][-1]
    assert g['materials'][pr['material']]['name']=='6570 repair'
    s,d,z=axes(local(n,r(pr['attributes']['POSITION'])))
    ids=r(pr['indices']).reshape(-1,3)
    u,v=s[ids],d[ids]
    areas=np.abs((u[:,1]-u[:,0])*(v[:,2]-v[:,0])-(u[:,2]-u[:,0])*(v[:,1]-v[:,0]))*.5
    x,y=u.mean(1),v.mean(1)
    centers=np.array([[3.3,6.4],[6.1,1.6],[10.94,4.33],[20.94,1.03]])
    groups=np.argmin((x[:,None]-centers[:,0])**2+(y[:,None]-centers[:,1])**2,axis=1)
    measured=[]
    for i in range(4):
        a=areas[groups==i].sum()
        assert a>.07 and a<2.5
        measured.append(round(float(a),4))
    print('Repair areas in m2',measured)
    (basepath/'repairs.json').write_text(json.dumps(measured))
    board=Image.new('RGB',(1512,1152),'#141e21');draw=ImageDraw.Draw(board)
    for row in range(2):
        data=np.zeros((480,1440),'f')
        if row:
            sources=json.loads((basepath/'clusters.json').read_text())
        else:sources=[('first/fatigue.npz',8.26,1.32,.002,2.72,1.13)]
        for name,x0,y0,step,w,h in sources:
            a=np.load(basepath/name)['depth'];rr,cc=np.nonzero(a>.00035)
            cy=np.rint(60*(y0+rr*step)).astype(int);cx=np.rint(60*(x0+cc*step)).astype(int)
            valid=(cx>=0)&(cx<1440)&(cy>=0)&(cy<480)
            np.maximum.at(data,(cy[valid],cx[valid]),a[rr[valid],cc[valid]])
        heat=np.clip(cv2.dilate(data,np.ones((2,2),'uint8'))/.009,0,1)
        rgb=(np.array([37,52,58])+heat[...,None]*np.array([215,146,69])).astype('uint8')
        if row:
            rgb[np.rint(y*60).astype(int),np.rint(x*60).astype(int)]=[80,192,196]
        top=65+row*552
        board.paste(Image.fromarray(rgb),(36,top))
        draw.text((36,top-45),['First pass   /   fracture field','Revision   /   fracture field and four fresh repairs'][row],font=ImageFont.truetype('segoeuib.ttf',22),fill='white')
        draw.text((940,top-42),'Amber   ·   cracks and loss        Teal   ·   fresh asphalt',fill='#bfced4',font=ImageFont.truetype('segoeui.ttf',19))
    draw.text((36,1112),'Road plan   /   24 m × 8 m     •     6570 sidewalk along the top     •     Line widths enlarged for clarity',fill='#c9d8dd',font=ImageFont.truetype('segoeui.ttf',19))
    board.save(basepath/'Plan.jpg',quality=96,subsampling=0)
if __name__=='__main__':plan()
