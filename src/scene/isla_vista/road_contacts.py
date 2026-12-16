from road_survey import *
g,r=get(stage)
for j,n in enumerate(g['nodes']):
    if n['name'].startswith('T |'):continue
    M=np.array(n['matrix']).reshape(4,4).T
    for p in g['meshes'][n['mesh']]['primitives']:
        a=g['accessors'][p['attributes']['POSITION']]
        if len(a.get('min',[]))!=3:continue
        v=np.array(np.meshgrid(*zip(a['min'],a['max']))).reshape(3,-1).T@M[:3,:3].T+M[:3,3]
        if v[:,1].min()>-.459 or v[:,1].max()<-.55 or v[:,0].min()>104 or v[:,0].max()<74 or v[:,2].max()<21 or v[:,2].min()>37:continue
        x=local(n,r(p['attributes']['POSITION']))
        s,d,z=axes(x)
        m=(s>=0)&(s<=24)&(d>.01)&(d<8)&(z<-.453)&(z>-.57)
        if not m.any():continue
        print(j,n['name'][:34],g['materials'][p['material']]['name'],m.sum(),np.percentile(s[m],[0,50,100]).round(2),np.percentile(d[m],[0,50,100]).round(2),np.percentile(z[m],[0,100]).round(4))
        if j==2979:
            print('near site',np.c_[s,d][m&(abs(s-10)<3)&(d<3)][::13][:8].round(2).tolist())
