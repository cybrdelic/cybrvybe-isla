"""Transfer the volume's exposed microrelief to the glTF. Run once after the bake."""
from course_road import *
from scipy.ndimage import map_coordinates
def transfer(court_only=False):
    m=json.loads((out/'course.gltf').read_text())
    if 'extras' in m['asset'] and not court_only:raise RuntimeError('finish already applied')
    buf=np.memmap(out/'course.bin',mode='r+',dtype='u1')
    def view(k):
        acc=m['accessors'][k];v=m['bufferViews'][acc['bufferView']]
        return np.frombuffer(buf,'I' if acc['type']=='SCALAR' else 'f',count=v['byteLength']//4,offset=v['byteOffset']).reshape(acc['count'],-1)
    heights=[]
    for name in ('course','split','dust'):
        h=(cv2.imread(str(out/(name+'-height.png')),-1).astype('f')-32768)/4.e6
        heights.append(h-h.mean())
    # Cap each frequency's transfer to mesh samples using a filtered
    # footprint, and keep detail below the sample spacing in the normal map.
    top,cut,dust=[cv2.GaussianBlur(h,(9,9),1.27) for h in heights]
    def depth(p,base):
        y=p[:,1];under=base-y
        pos=np.stack((p[:,2],p[:,0]))/.00048
        layer=sat((under-.003)/.019)
        upper=map_coordinates(top,pos,order=1,mode='grid-wrap')
        lower=map_coordinates(cut,pos,order=1,mode='grid-wrap')
        return np.clip(layer*lower+(1-layer)*upper,-.00042,.00042)
    for p in m['meshes'][0]['primitives']:
        tag=p['extras']['source'];att=p['attributes']
        if court_only and tag!='2976-0':continue
        x=view(att['POSITION']);uv=view(att['TEXCOORD_0']);f=view(p['indices']).reshape(-1,3)
        if tag.startswith('2973-') and tag!='2973-2':
            for chunk in np.array_split(x,1+len(x)//90000):
                chunk[:,1]+=depth(chunk,-.482)
        # Keep detached bodies rigid. The substrate moves less than 0.42 mm.
        if tag.startswith('2973-') and tag!='2973-2' and p['material']!=1:
            colour=view(att['COLOR_0'])
            for ix in np.array_split(np.arange(len(x)),1+len(x)//120000):
                h=-.482-x[ix,1]
                film=1-sat((h-.003)/.023)
                # Residual bitumen film absorbs more on the unstripped top.
                colour[ix,:3]*=np.exp(-.49*film[:,None])
            m['accessors'][att['COLOR_0']].update(min=colour.min(0).tolist(),max=colour.max(0).tolist())
        # The glTF color attribute must be normalized. Preserve variation
        # in bright, exposed grains while compressing the high tail.
        if max(m['accessors'][att['COLOR_0']]['max'])>1:
            col=view(att['COLOR_0'])
            if tag=='deposits':
                col[:,:3]=1-np.exp(-1.55*col[:,:3])
            np.clip(col,0.,1.,out=col)
            m['accessors'][att['COLOR_0']].update(min=col.min(0).tolist(),max=col.max(0).tolist())
        if p['material']==1:
            assert len(x)==f.size
            assert np.array_equal(f.ravel(),np.arange(len(x)))
            for ix in np.array_split(f,1+len(f)//70000):
                xyz=x[ix].astype(float)
                _,sm,bg=metric(xyz,uv[ix].astype(float)*.98304)
                which=(sm<.975)|(bg>1.025)
                if not which.any():continue
                t=xyz[which];ids=ix[which]
                # Use the longest edge as the axis, with origin near the short edge.
                # A micrometre-wide triangle loses precision near UV 1.
                e=np.roll(t,-1,axis=1)-t
                k=np.argmax((e*e).sum(2),1)
                order=(k[:,None]+np.arange(3))%3
                ii=np.arange(len(t))[:,None]
                q=t[ii,order];s=q[:,1]-q[:,0];b=q[:,2]-q[:,0]
                length=np.linalg.norm(s,axis=1);along=(s*b).sum(1)/length
                alt=np.linalg.norm(np.cross(s,b),axis=1)/length
                new=np.zeros((len(t),3,2),'d')
                new[:,1,0]=length;new[:,2,0]=along;new[:,2,1]=-alt
                if tag=='2976-0':new[along>length/2,:,0]-=length[along>length/2,None]
                # Preserve UV phase on ordinary faces. Tiny slivers need
                # near-zero UV coordinates to retain the short dimension.
                offset=uv[ids[ii,order][:,0]].astype('d')
                offset[alt<.00012]=0.
                uv[ids[ii,order]]=new/.98304+offset[:,None]
        m['accessors'][att['POSITION']].update(min=x.min(0).tolist(),max=x.max(0).tolist())
        m['accessors'][att['TEXCOORD_0']].update(min=uv.min(0).tolist(),max=uv.max(0).tolist())
        print(tag,p['material'],flush=True)
    buf.flush()
    # At oblique angles, an aggregate-rich surface is rough at both the
    # voxel and the unresolved mineral scale. Retain complete normal contrast.
    for mat,scale in zip(m['materials'],[.90,.80,.61]):
        mat['normalTexture']['scale']=scale
    m['asset']['extras']=dict(relief='voxel surface transfer')
    (out/'course.gltf').write_text(json.dumps(m,separators=(',',':')))
if __name__=='__main__':transfer()





