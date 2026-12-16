"""Restore only whole, position-connected windshield islands. Never cut at a plane."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def split(doc,buf,p):
 def array(index):
  acc=doc['accessors'][index];view=doc['bufferViews'][acc['bufferView']]
  assert 'byteStride' not in view
  width={'SCALAR':1,'VEC2':2,'VEC3':3}[acc['type']]
  return np.frombuffer(buf,{5123:'<u2',5125:'<u4',5126:'<f4'}[acc['componentType']],acc['count']*width,
              view.get('byteOffset',0)+acc.get('byteOffset',0)).copy().reshape(-1,width)
 data={k:array(i) for k,i in p['attributes'].items()}
 v=data['POSITION'];ix=array(p['indices']).reshape(-1,3)
 _,inv=np.unique(v,axis=0,return_inverse=True)
 e=inv.reshape(-1)[ix];n=int(e.max())+1
 graph=coo_matrix((np.ones(e.size,dtype='uint8'),(e.ravel(),np.roll(e,1,axis=1).ravel())),shape=(n,n))
 count,components=connected_components(graph,directed=False)
 ids=components[e[:,0]]
 lo=np.full((count,3),np.inf);hi=-lo
 np.minimum.at(lo,ids,v[ix].min(1));np.maximum.at(hi,ids,v[ix].max(1))
 mask=(lo[:,1]>.95)&(lo[:,2]>-.24)&(hi[:,2]<.36)&(hi[:,1]>1.064)
 return data,ix,mask[ids]

def restore_frame(a,buf,p,b,source,q):
 old,indices,m=split(a,buf,p);new,detail,k=split(b,source,q)
 if not m.any() or k.sum()<=m.sum():return
 def extent(v,faces):
  xyz=v['POSITION'][faces].reshape(-1,3)
  return np.r_[xyz.min(0),xyz.max(0)]
 gap=abs(extent(old,indices[m])-extent(new,detail[k])).max()
 print('islands',m.sum(),k.sum(),round(float(gap),4))
 if gap>.03:return
 def append(data,index=False):
  arr=np.ascontiguousarray(data,dtype='<u4' if index else '<f4')
  buf.extend(bytes(-len(buf)%4))
  a['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=arr.nbytes,target=34963 if index else 34962))
  buf.extend(arr.tobytes())
  acc=dict(bufferView=len(a['bufferViews'])-1,componentType=5125 if index else 5126,count=len(arr),type='SCALAR' if index else 'VEC'+str(arr.shape[1]))
  if not index:acc.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
  a['accessors'].append(acc)
  return len(a['accessors'])-1
 u,i=np.unique(indices[~m],return_inverse=True)
 v,j=np.unique(detail[k],return_inverse=True)
 p['indices']=append(np.r_[i.ravel(),j.ravel()+len(u)],True)
 p['attributes']={name:append(np.vstack([old[name][u],new[name][v]])) for name in old}
 return int(m.sum()),int(k.sum())
