from road_survey import *
from collections import Counter
g,r=get(stage)
def family(k):
    if k.startswith('Render /') or k in ['Plaster','White render','IV70 shell','IV70 return','6570 ochre','Rear white']:return 'render'
    if k in ['Chip seal','Court tar','6570 asphalt','6570 repair','Cold patch','Traffic','Seal']:return 'asphalt'
    if k in ['Drain pan','Kerb','Fire lane','6570 rolled']:return 'edge'
    if k.startswith('Cast ') or k in ['Walk','Concrete','Concrete.001','6570 broom']:return 'walk'
    if k in ['Ash','Mastic','Fissure']:return 'lines'
def report():
    groups={}
    for i,n in enumerate(g['nodes']):
        for p in g['meshes'][n['mesh']]['primitives']:
            m=g['materials'][p['material']];k=m['name'];t=family(k)
            if not t:continue
            a=g['accessors'][p['attributes']['POSITION']]
            if k.startswith('Render /'):k='Render / ...'
            row=groups.setdefault(k,[0,0,0,[],0,0])
            row[0]+=1;row[1]+=a['count'];row[2]+=g['accessors'][p['indices']]['count']//3
            if len(row[3])<4:row[3].append(str(i)+' '+n['name'][:29])
            row[4]+=int(not np.allclose(np.eye(4),np.array(n['matrix']).reshape(4,4)));row[5]+=int('COLOR_0'in p['attributes'])
    for k,v in groups.items():print(k,*v)
    print('other',[(i,n['name']) for i,n in enumerate(g['nodes']) if any(a in n['name'].lower() for a in ['asphalt','stucco','curb','sidewalk','gutter','paving','cast walk'])][:24])
if __name__=='__main__':report()
