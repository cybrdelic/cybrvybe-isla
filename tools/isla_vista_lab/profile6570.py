from front_audit import *
def get(rootdir):
 g=json.loads((rootdir/'block.gltf').read_text())
 data=np.memmap(rootdir/'block.bin','u1','r')
 def read(k):
    a=g['accessors'][k]
    return np.frombuffer(data,{'5126':'f','5125':'I','5123':'H'}[str(a['componentType'])],a['count']*{'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']],g['bufferViews'][a['bufferView']]['byteOffset']+a.get('byteOffset',0))
 return g,read
def local(node,p):
 M=np.array(node['matrix']).reshape(4,4).T
 v=p.reshape(-1,3)@M[:3,:3].T+M[:3,3]
 h=v[:,[0,2]]*[1,-1]-origin
 return np.c_[h@XH,h@YH,v[:,1]]
if __name__=='__main__':
 g,read=get(source)
 for i in [276,277,443,2972,2973,2974,2975,2983,4860]:
    node=g['nodes'][i]
    print(i,node['name'],node['matrix'][:4])
    for prim in g['meshes'][node['mesh']]['primitives']:
        p=local(node,read(prim['attributes']['POSITION']));t=read(prim['indices']).reshape(-1,3)
        if i==443:print(np.unique(p.round(3),axis=0)[:24])
        mask=(p[:,0]>=0)&(p[:,0]<22)&(p[:,1]<-5.8)&(p[:,1]>-15)
        if not mask.any():continue
        q=p[mask]; print(g['materials'][prim['material']]['name'],len(q),q.min(0).round(3),q.max(0).round(3))
        print('samples',[(x,np.round(a[:,1].min(),3).item(),np.round(a[:,1].max(),3).item())for x in (1,6,11,16,21) if len(a:=q[abs(q[:,0]-x)<.29])])
        if i==4860:print(q[::max(1,len(q)//14)].round(3))
