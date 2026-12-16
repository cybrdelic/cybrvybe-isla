"""Seat existing detailed assets against the actual aprons with a clear vehicle aisle."""
from shapely.affinity import rotate,translate
def site_equipment():
    dims={'bicycles':(1.26,.96,-.00143),'surf':(.78,.42,.0025)}
    excluded=sh.union_all([footpaths.buffer(.31),reserve.buffer(.75),
        *[p.buffer(.54) for p,*_ in lots],*[Point(u,v).buffer(.91) for u,v,_ in trees]])
    placed=[]
    for apron,l,r,side,sid,c,throat in courts:
        item={186:'bicycles',199:'bicycles',206:'bicycles',180:'surf',205:'surf',187:'surf',204:'surf',196:'surf'}.get(sid)
        if not item:continue
        u,v,offset=dims[item]
        clear=apron.difference(excluded).difference(outline(c-1.61,0,c+1.61,155))
        sh.prepare(clear)
        lo,hi=apron.bounds[1::2]
        for z in np.arange(hi-.58,lo,-.2) if side>0 else np.arange(lo+.58,hi,.2):
            found=False
            for yaw in (91.+sid%6,(-3. if side<0 else 177.)+sid%7):
                shape=rotate(outline(-u-.052,-v-.052,u+.052,v+.052),-yaw)
                for x in np.arange(l+.42,r,.16):
                    if not sh.contains_xy(clear,x,z):continue
                    bounds=translate(shape,x,z)
                    if clear.contains(bounds):
                        placed.append((item,x,-.317-offset,z,yaw))
                        excluded=excluded.union(bounds.buffer(.36));found=True;break
                if found:break
            if found:break
    with open('src/scene/isla_vista/east_props.inl','w') as output:
        for name,x,y,z,angle in placed:
            print(f'        {{"isla_{name}.glb", {{{x:.4f}f, {y:.5f}f, {z:.4f}f}}, {angle:.2f}f}},',file=output)
    print('DP outdoor props',len(placed))
site_equipment()
