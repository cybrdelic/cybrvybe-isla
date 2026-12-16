"""Ocean Road and the campus approaches. Source is survey/openstreetmap.json.
Partition the terrain before triangulating. No pavement planes over grass.
Widths inferred from road class, only centre lines are surveyed here.
"""
def campus_surface():
    from scipy.ndimage import gaussian_filter
    from scipy.interpolate import RegularGridInterpolator
    boundary=outline(456,-76,608,140)
    roads=[];paths=[];turns=[];accepted=[]
    for obj in by.values():
        kind=obj.get('tags',{}).get('highway')
        if kind not in ('service','residential','footway','cycleway','path','tertiary','pedestrian'):continue
        xy=project(geo(obj))
        if len(xy)<2:continue
        route=LineString(xy)
        if not route.intersects(boundary):continue
        r={'service':1.98,'residential':3.65,'footway':.91,'cycleway':1.52,'path':.76,'tertiary':4.2,'pedestrian':1.67}[kind]
        pavement=route.buffer(r,quad_segs=5).intersection(boundary)
        if pavement.area<.01:continue
        if kind in ('residential','tertiary','service'):roads.append(pavement)
        elif kind=='cycleway':turns.append(pavement)
        else:paths.append(pavement)
        accepted.append(dict(way=obj['id'],kind=kind,width=r,points=xy.tolist()))
    links.extend(accepted)
    carriage=sh.union_all(roads)
    bike=sh.union_all(turns).difference(carriage)
    walkable=sh.union_all(paths).difference(carriage).difference(bike)
    border=carriage.buffer(.29,quad_segs=3).intersection(boundary).difference(carriage).difference(bike).difference(walkable)
    network=sh.union_all([carriage,bike,walkable,border])
    soils=boundary.difference(network)
    field=gaussian_filter(ground.astype(float),sigma=2.)
    field[:,:2]=-.38
    interp=RegularGridInterpolator((gz[:,0],gx[0]),field,bounds_error=False,fill_value=None)
    def level(x,z):
        return float(interp([[min(140,max(-76,z)),min(608,max(456,x))]])[0])
    for mat,region in [('6570 asphalt',carriage),('Drain pan',border),('Chip seal',bike),
                       ('6570 broom',walkable),('Dune grass',soils)]:
        # Clip all material contours against a shared metre grid. At a junction
        # the two edge samples are the same even at a four-way intersection.
        sh.prepare(region)
        for x in range(456,608,4):
            for z in range(-76,140,4):
                cell=outline(x,z,x+4,z+4)
                if not region.intersects(cell):continue
                fragment=cell if region.contains(cell) else region.intersection(cell)
                # Triangulate on the same float32 lattice Studio receives.
                # Narrow wedges can change winding if rounded after triangulation.
                rounded=sh.transform(fragment,lambda xy:xy.astype('f4').astype('f8'))
                if not rounded.is_valid:rounded=sh.make_valid(rounded)
                # make_valid may return nested MultiPolygons plus lines. Retain
                # every polygonal component, ignoring only zero-area contacts.
                pending=[rounded]
                while pending:
                    piece=pending.pop()
                    if piece.geom_type=='Polygon':
                        top(mat,piece,level)
                    elif hasattr(piece,'geoms'):
                        pending.extend(piece.geoms)
    if not {70346780,1192221642,121294975}.issubset({row['way'] for row in accepted}):
        raise ValueError("Survey dropped an Ocean Road connection")
    print('Campus road links',len(accepted),'paved area',round(network.area,2))
    return field
ground=campus_surface()
