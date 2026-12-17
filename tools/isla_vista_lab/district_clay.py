"""Inspect the actual installed position/index buffers with flat geometric normals."""
from joint_clay import raster
from front_install import lab,stage,read
from PIL import Image,ImageDraw,ImageFont
import numpy as np
work=lab/'district'
def show():
    data=np.memmap(stage/'block.bin','u1','r')
    g=read(stage,'block.gltf')
    def fetch(k):
        a=g['accessors'][k];buf=g['bufferViews'][a['bufferView']]
        return np.frombuffer(data,'I' if a['type']=='SCALAR' else 'f',buf['byteLength']//4,buf['byteOffset']).reshape(-1,3)
    board=Image.new('RGB',(1504,1030),'#101b22')
    focus=np.array([129.78,-.398,32.73])
    for ix,(az,el,width,label) in enumerate([(.64,.41,5.7,'East end   /   slab returns and road edge'),(-.24,1.03,6.6,'East end   /   pour joints and gutter')]):
        view=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
        right=np.array([np.cos(az),0,-np.sin(az)])
        basis=np.column_stack([right,np.cross(right,view),view])
        img=np.full((924,3008),27,np.uint8)
        depth=np.full(img.shape,-1e15)
        for i,node in enumerate(g['nodes']):
            if i not in (276,277,2973,2979,2983):continue
            for pr in g['meshes'][node['mesh']]['primitives']:
                p=fetch(pr['attributes']['POSITION'])
                f=fetch(pr['indices'])
                near=(np.abs(p[:,0]-focus[0])<6)&(np.abs(p[:,2]-focus[2])<6)
                f=f[near[f].any(1)]
                if not len(f):continue
                idx,remap=np.unique(f.ravel(),return_inverse=True)
                xyz=(p[idx]-focus)@basis*(3008/width)+[1504,462,0]
                raster(xyz,remap.reshape(-1,3),depth,img)
        board.paste(Image.fromarray(img).resize((1504,462),Image.Resampling.LANCZOS),(0,ix*515+46))
        ImageDraw.Draw(board).text((14,ix*515+8),label+'   •   mesh only',fill='white',font=ImageFont.truetype('segoeuib.ttf',19))
    board.save(work/'Mesh.jpg',quality=95)
if __name__=='__main__':show()
