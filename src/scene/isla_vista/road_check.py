"""Read the published bytes back. Compare the projected mesh, section and profiles."""
from road_survey import *
from front_install import live
from joint_clay import raster
from PIL import ImageDraw,ImageFont
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
def diagnose():
    g,r=get(live)
    node=next(n for n in g['nodes'] if n['name']=='G | Running surface')
    parts=g['meshes'][node['mesh']]['primitives'][1:]
    pr=parts[0]
    assert g['materials'][pr['material']]['name']=='6570 asphalt'
    pos=local(node,r(pr['attributes']['POSITION']))
    f=r(pr['indices']).reshape(-1,3)
    if len(parts)==2:
        second=parts[1]
        assert g['materials'][second['material']]['name']=='6570 repair'
        other=local(node,r(second['attributes']['POSITION']))
        f=np.vstack((f,r(second['indices']).reshape(-1,3)+len(pos)))
        pos=np.vstack((pos,other))
    area=0
    for ix in np.array_split(f,20):
        a,b,c=pos[ix].transpose(1,0,2)
        up=np.cross(b-a,c-a)[:,2]
        assert up.min()>0
        area+=.5*up.sum()
    reference=json.loads((basepath/'surface.json').read_text())['oldArea']
    assert abs(area-reference)<.001
    s,d,z=axes(pos);z=z+.482
    fracture=json.loads((basepath/'fracture.json').read_text())
    center=np.array(fracture['center'])
    dist=np.hypot(s-center[0],d-center[1])
    m=dist<.24
    cut=-z[m].min()
    # Compare max mesh depth with the source fracture field allowing for
    # the independent road grade, wheel depression and sampling error.
    assert abs(cut*1000-fracture['maxDepth_mm'])<8
    inside=np.flatnonzero(dist<.36)
    tree=cKDTree(np.c_[s[inside],d[inside]])
    x=np.arange(-.245,.246,.001)
    section=z[inside[tree.query(center+np.c_[x,x*0])[1]]]*1000
    # Validate MPD again on previously unsampled vertical traces, using
    # the saved, quantized 16-bit height file instead of the generator.
    h=(np.array(Image.open(basepath/'height.png'),float)-32768)/14000
    a=gaussian_filter1d(h[:,5::31].T,.44*2048/1000,axis=1,mode='wrap')
    results=[]
    for v in a:
        for row in np.split(v[64:1900],9):
            xx=np.arange(len(row));t=row-np.polyval(np.polyfit(xx,row,1),xx)
            results.append((t[:102].max()+t[102:].max())*.5)
    assert .4<np.mean(results)<.8
    report=dict(projectedArea=float(area),triangleCount=len(f),removed_mm=float(cut*1000),independentMPD_mm=float(np.mean(results)),independentSegments=len(results))
    print(report,flush=True)
    (basepath/'audit.json').write_text(json.dumps(report,indent=2))
    board=Image.new('RGB',(1500,1080),'#141e21')
    draw=ImageDraw.Draw(board);font=ImageFont.truetype('segoeuib.ttf',19)
    for j,(az,el,width) in enumerate([(.13,1.36,2.74),(-.78,.57,.68)]):
        view=np.array([np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)])
        right=np.array([np.cos(az),np.sin(az),0])
        mat=np.column_stack([right,np.cross(right,view),view])
        img=np.full((814,3000),27,np.uint8);buf=np.full(img.shape,-1e15)
        ids=f[(dist[f[:,0]]<width*1.09)]
        pts=np.stack([s-(9.52 if not j else center[0]),d-(1.925 if not j else center[1]),z+.014],1)
        xyz=pts@mat*(3000/width)+[1500,407,0]
        raster(xyz,ids,buf,img)
        board.paste(Image.fromarray(img).resize((1500,407),Image.Resampling.LANCZOS),(0,46+460*j))
        draw.text((16,10+460*j),['Wheel path   /   mesh only, 2.74 m across','Fractured lip and floor   /   mesh only, 68 cm across'][j],fill='white',font=font)
    draw.text((15,922),'Section through the missing fragment   /   nearest vertices, 49 cm across',fill='white',font=font)
    for mm in [0,20,40]:
        y=960+mm*2.5
        draw.line([(105,y),(1490,y)],fill='#3a555d')
        draw.text((17,y-11),f'{mm} mm',fill='#c3d4d8',font=font)
    draw.line([(105+i*1385/(len(section)-1),960-t*2.5) for i,t in enumerate(section)],fill='#feae71',width=3)
    board.save(basepath/'Mesh.jpg',quality=95)
if __name__=='__main__':diagnose()
