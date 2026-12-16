# Way-specific construction schedules, indexed by survey identity. Each
# break is a measured fraction of the depth reserved for a return wall.
inland={
157:('Render / Bone','Roof frost',.61,.045,'sfep',1,[.18,.36,.52,.68,.84]),
158:('Render / Sand dollar','Shingle',.45,.17,'sesp',-1,[.36,.71]),
159:('Render / White render','Roof sand',.48,.21,'feds',1,[.3,.58,.79]),
160:('Render / Sand dollar','Roof basalt',.54,.16,'fe',1,[.29,.63]),
161:('Render / Lime','Roof taupe',.47,.23,'sefd',1,[.27,.55,.78]),
162:('Render / Dune','Roof shale',.56,.22,'edfp',-1,[.43,.68]),
163:('Render / Bone','Roof sand',.48,.24,'fsed',1,[.32,.59]),
164:('Render / Sand dollar','Roof pearl',.55,.19,'ef',-1,[.36,.59]),
165:('Render / Cameo','Roof frost',.64,.28,'spef',-1,[.33,.73]),
166:('White render','Roof sand',.41,.1,'edsp',1,[.29,.65]),
167:('Render / Dune','Roof smoke',.53,.235,'pdes',-1,[.31,.55,.81]),
168:('White render','Shingle',.47,.245,'fepd',-1,[.16,.32,.5,.66,.82]),
169:('Render / Bone','Shingle',.51,.25,'dpef',1,[.18,.34,.51,.67,.84]),
170:('Render / Bone','Roof smoke',.36,.29,'eps',1,[.53]),
171:('Render / White render','Roof smoke',.42,.22,'psedf',-1,[.42]),
172:('White render','Shingle',.36,.44,'sep',-1,[.39,.62]),
173:('Render / Cameo','Roof basalt',.59,.27,'fep',1,[.46]),
174:('Render / Bone','Roof taupe',.51,.28,'dfes',1,[.24,.59,.8]),
175:('Render / Lime','Roof shale',.33,.24,'esd',-1,[.38,.76]),
177:('Slate','Shingle',.49,.19,'pes',1,[.34,.68]),
188:('Render / Sand dollar','Roof pearl',.62,.1,'espf',1,[.55]),
190:('Render / Lime','Roof frost',.36,.045,'epsd',-1,[.31,.67]),
191:('Render / Dune','Shingle',.41,.37,'psef',1,[.46]),
192:('Render / Cameo','Roof shale',.61,.29,'dspe',-1,[.37,.64]),
193:('White render','Roof pearl',.57,.33,'ep',1,[.41,.73])}
# Identified front elevations and materials on the ocean street.
for suffix,wall,roof,ridge,pitch,pattern in [
 (195,'Render / Marigold','Shingle',.45,.37,'pde'),(189,'Render / Lime','Shingle',.51,.34,'sef'),
 (185,'Slate','Roof frost',.43,.11,'sep'),(186,'Slate light','Roof smoke',.66,.38,'sep'),
 (205,'Render / Bone','Roof smoke',.58,.09,'sepd'),(206,'White render','Shingle',.5,.31,'psed')]:
 plans[42753000+suffix]=(wall,roof,ridge,pitch,pattern,*plans[42753000+suffix][5:])
plans[782269255]=('White render','Roof pearl',.65,.11,'esp',1,[.45,.72])
def return_stair(q,at,run,y,direction,through=False,landing=2.45):
 # Open steel stringers, folded nosing, sloped guard and sockets.
 def step(t,h,d):return q(at+direction*t,y+h,d)
 for j in range(17):
  sweep('Concrete',lambda t,b,h:step(run*j/17+b,3*(j+1)/17+h,.06+t),
    [(-.014,-.022),(-.008,0),(run/17,0),(run/17,-.062),(0,-.062)] [::-1 if direction>0 else 1],1.06,caps=True)
 for depth in [.115,1.061]:
  sweep('IV2_DarkBronze',lambda t,b,d:step(t,3*t/run+b,depth+d),[(-.136,-.028),(.045,-.028),(.045,.028),(-.136,.028)],run)
  sweep('IV2_DarkBronze',lambda t,b,d:step(t,3*t/run+.99+b,depth+d),[(.026*math.cos(i*math.pi/5),.026*math.sin(i*math.pi/5)) for i in range(10)],run)
  for i in range(33):
   sweep('IV2_DarkBronze',lambda t,b,d:step(run*i/32+b,3*i/32+t,depth+d),[(-.012,-.012),(-.012,.012),(.012,.012),(.012,-.012)],.99)
 sweep(wood,lambda t,b,h:step(run+t,3+h,b),[(0,-.14),(1.24,-.14),(1.27,-.1),(1.27,0),(0,0)][::-1 if direction>0 else 1],landing,caps=True)
 rail(lambda t,h,d:step(run+t,h-y,1.19+d),landing,y+3,'IV2_DarkBronze')
 if not through:rail(lambda t,h,d:step(run+landing-.05+d,h-y,t),1.2,y+3,'IV2_DarkBronze')
def ledgestone(q,u,y,width,mat,seed):
 # Joint offsets are cut into a bonded field rather than painted lines.
 gen=np.random.default_rng(seed)
 boundary=outline(0,0,width,5.985)
 # Jittered masonry courses avoid arbitrarily close random seed pairs.
 seeds=sh.MultiPoint([(width*(i+gen.uniform(.22,.78))/4,5.985*(j+gen.uniform(.15,.85))/21)
                       for i in range(4) for j in range(21)])
 for i,cell in enumerate(sh.get_parts(sh.voronoi_polygons(seeds,extend_to=boundary))):
  for p in polygons(cell.intersection(boundary).buffer(-.006,join_style='bevel')):
   d=gen.uniform(.052,.076)
   sheet(mat[i%len(mat)],p,lambda x,h:q(u+x,y+h,d),True)
   for a,b in ring(p):
    face(mat[i%len(mat)],*(q(u+t[0],y+t[1],v) for t,v in [(a,.001),(b,.001),(b,d),(a,d)]))

# The carriageway is one connected polygon. The two junctions, bend and
# curb offsets share vertices, so separate ribbons never cross at grade.
def campus_roads():
 global owner
 owner="El Nido and Sabado"
 north=project(geo(by[16262054]))[::-1]
 bend=project(geo(by[16257888]))
 loop=LineString([(211,-62.31),*north,*bend[-2::-1]])
 enclosure=outline(222.35,5.55,247,18.75).union(outline(247,-73,456,20).union(outline(217.5,-67.72,247,-56.82)))
 # One return joins the retained Sabado road at x=247, the other the
 # east carriageway edge of El Embarcadero. Allow a dipped apron here.
 asphalt=loop.buffer(3.72,quad_segs=12).intersection(enclosure)
 rim=loop.buffer(4.01,quad_segs=12).intersection(enclosure)
 border=loop.buffer(4.18,quad_segs=12).intersection(enclosure)
 walk=loop.buffer(5.48,quad_segs=12).intersection(enclosure)
 sites=sh.union_all([p for p,*_ in lots])
 parking=[Polygon(project(geo(by[k]))) for k in (627434829,627434830,627434831)]
 routes=list(parking);gaps=[]
 routes.append(outline(395.58,3.54,407.24,6.64))
 routes.append(outline(393.05,2.87,395.68,6.78))
 for row in by.values():
  kind=row.get('tags',{}).get('highway')
  if kind not in ['service','footway','cycleway']:continue
  line=LineString(project(geo(row)))
  if not (222<line.centroid.x<455 and -65<line.centroid.y<43):continue
  if line.length>110:continue
  w=1.48 if kind=='service' else .83
  routes.append(line.buffer(w,quad_segs=5))
  links.append(dict(way=row['id'],kind=kind,points=list(line.coords)))
  gaps.append(line.buffer(w+.24))
 for p,door,outside,south in lots[26:]:
  x,z=outside[0],outside[2]
  target=loop.interpolate(loop.project(Point(x,z)))
  if x<245 and z<-25: target=Point(223,z)
  path=LineString([(door[0],door[2]),(x,z),target.coords[0]])
  routes.append(path.buffer(.76))
  gaps.append(path.buffer(.89))
 routes.append(outline(405.69,-52.2,412.84,-38.74).difference(LineString([(409.23,-45.65),(409.23,-43.68)]).buffer(1.28)))
 routes.append(outline(408.2,-57.3,410.21,-51.95))
 gaps.append(routes[-1])
 # Ramp the last part of each walk down to the gutter. Densify the
 # boundary before triangulating so a driveway cannot span a high curb.
 mouths=sh.union_all(gaps+[outline(220,7,224,17),outline(216,-69,224,-55)])
 def sill(x,z):return -.445+.128*min(1,mouths.distance(Point(x,z))/.91)
 def finish(x,z):
  t=np.clip((loop.distance(Point(x,z))-4.18)/1.29,0,1)
  return sill(x,z)*(1-t)-.317*t
 top('6570 asphalt',asphalt,-.479)
 top('Drain pan',rim.difference(asphalt),lambda x,z:-.48+.028*(loop.distance(Point(x,z))-3.72))
 edge=sh.segmentize(border.difference(rim),.33)
 # Cut the rolled return at common offset contours. Consecutive profiles share
 # the same polygon, including the bend and the clipped street ends.
 prev=rim
 for radius,dh in [(4.021,.031),(4.036,.013),(4.054,.003),(4.078,0),(4.18,0)]:
  nxt=border if radius==4.18 else loop.buffer(radius,quad_segs=12).intersection(enclosure)
  inner=prev.boundary
  band=sh.segmentize(nxt.difference(prev),.33)
  def grade(x,z):
   if inner.distance(Point(x,z))<.00001:
    return -.47188 if radius==4.021 else sill(x,z)-previousDrop
   return sill(x,z)-dh
  top('6570 rolled',band,grade)
  previousDrop=dh;prev=nxt
 skin('6570 rolled',border,-.498,sill)
 pavement=sh.segmentize(walk.difference(border),.33)
 # Form the same contraction joints as the older tooled sidewalk panels.
 dividers=[]
 for u in np.arange(222.5,448,1.61):
  for v in (-62.,12.):
   dividers.append(outline(u-.007,v-5.6,u+.007,v+5.6))
 for v in np.arange(-60,11,1.61):
  dividers.append(outline(442.11,v-.007,453.8,v+.007))
 joints=sh.union_all(dividers).intersection(pavement)
 top('6570 broom',pavement.difference(joints),finish)
 top('Ash',joints,lambda x,z:finish(x,z)-.003)
 skin('6570 broom',joints,lambda x,z:finish(x,z)-.003,finish)
 for p in polygons(pavement):
  for u,v in ring(p):
   if min(loop.distance(Point(u)),loop.distance(Point(v)))>5.44:
    face('6570 rolled',(u[0],-.58,u[1]),(u[0],-.317,u[1]),(v[0],-.317,v[1]),(v[0],-.58,v[1]))
 aprons=sh.union_all(routes).difference(sites).difference(walk).difference(access).difference(reserve).intersection(outline(224,-71,456,61))
 parkingSurface=sh.union_all(parking).intersection(aprons)
 crossing=aprons.intersection(outline(393.05,3.1,395.67,6.5))
 court=aprons.intersection(outline(405.69,-52.2,412.84,-38.74))
 top('6570 broom',aprons.difference(parkingSurface).difference(crossing).difference(court),-.317)
 # Chamfered running bond, clipped at the actual planting and route boundaries.
 for area,tint in [(crossing,'Brick a'),(court,'Brick b')]:
  if area.is_empty:continue
  top('Ash',area,-.326)
  l,b,r,h=area.bounds
  for i,z in enumerate(np.arange(b,h,.21)):
   for j,x in enumerate(np.arange(l-(i%2)*.195,r,.39)):
    bed=area.intersection(outline(x+.003,z+.003,x+.387,z+.207))
    if bed.area<.001:continue
    mat=tint if (i+j*3)%5 in (0,2) else 'Concrete'
    top(mat,bed,-.317);skin(mat,bed,-.326,-.317)
 top('6570 asphalt',parkingSurface,-.317)
 skin('6570 rolled',aprons,-.56,-.317)
 # Planted court and apron, from the 6511 wing cut-out.
 # The actual access road terminates behind these buildings.
 # Individual approach trees recovered from crown returns along the inland verge.
 # Keep only isolated peaks at least 3 m from a wall and off mapped paths.
 candidates=[]
 for x in np.arange(249,447,2.):
  for z in np.arange(-54,28,2.):
   pt=Point(x,z)
   if walk.distance(pt)<.92 or sites.distance(pt)<3.15 or aprons.distance(pt)<1:continue
   h=float(sample(np.array([x]),np.array([z]),'surface')[0]-sample(np.array([x]),np.array([z]))[0])
   if 5<h<19:candidates.append((h,x,z))
 for h,x,z in sorted(candidates,reverse=True):
  if all((x-a)**2+(z-b)**2>36 for a,b,_ in trees):
   trees.append([x,z,min(h/8,1.62)])
 # Keep the original coast below the south verge.
 top('Dune grass',outline(282,-76,456,8).difference(walk),-.38)
 top('Concrete',walk,-.581)
 top('Concrete',outline(216,-68,248,-56),-.591)
 top('Concrete',outline(221,6,248,18),-.591)
 for obj in o:
  if obj['type']!='node' or obj.get('tags',{}).get('natural')!='tree':continue
  x,z=project(np.array([[obj['lon'],obj['lat']]]))[0]
  if not(248<x<449 and -55<z<26):continue
  pt=Point(x,z)
  if walk.distance(pt)<.7 or aprons.distance(pt)<.6 or sites.distance(pt)<2.8:continue
  trees.append([x,z,float(np.clip((sample(np.array([x]),np.array([z]),'surface')[0]-sample(np.array([x]),np.array([z]))[0])/8,.73,1.7))])
 trees[:]=[v for v in trees if aprons.distance(Point(v[0],v[1]))>.69 and walk.distance(Point(v[0],v[1]))>.63]
 # Compare the real imported grove, including manually planted trees
 # missing from the OSM file. Preserve valid specimens in place.
 gltf=json.loads((a/'block.gltf').read_text())
 old=[]
 for node in gltf['nodes']:
  if 'mesh' not in node or not gltf['meshes'][node['mesh']]['name'].startswith('T | Street crown'):continue
  x,y,z=node['matrix'][12:15]
  if 225<x<282 and -70<z<105:old.append((x,z))
 trees[:]=[v for v in trees if min(math.hypot(v[0]-x,v[1]-z) for x,z in old)>1.3]
 forbidden=sh.union_all([walk.buffer(1.),aprons.buffer(.95),reserve.buffer(1.),access.buffer(.95),
  sites.buffer(3.23),*[Point(e['hinge'][0],e['hinge'][2]).buffer(5.35) for e in balconies],*[Polygon(np.array(b['ring'])*[1,-1]).buffer(3.17) for b in d['buildings'] if max(c[0] for c in b['ring'])>215]])
 sh.prepare(forbidden)
 def blocked(x,z):return bool(sh.contains_xy(forbidden,x,z))
 moves=[];occupied=[(x,z) for x,z in old if not blocked(x,z)]+[(x,z) for x,z,_ in trees]
 xx,zz=np.meshgrid(np.arange(227,320,.6),np.arange(-54.7,47,.6))
 pool=np.stack([xx,zz],axis=-1)[~sh.contains_xy(forbidden,xx,zz)]
 for x,z in old:
  if not blocked(x,z):continue
  mask=np.ones(len(pool),bool)
  for ax,az in occupied:mask &= (pool[:,0]-ax)**2+(pool[:,1]-az)**2>4.1**2
  free=pool[mask]
  target=free[np.argmin(np.sum((free-[x,z])**2,axis=1))]
  occupied.append(tuple(target));moves.append((x,z,*target))
 with open('src/scene/isla_vista/east_trees.inl','w') as f:
  for item in moves:print('        {'+', '.join(f'{v:.5f}f' for v in item)+'},',file=f)
 print('verified tree sites',len(trees),'relocated',len(moves))
 # The original formation under the west seam is lower than the new lots.
 top('Dune grass',outline(226,-55,282,47).difference(walk).difference(reserve),-.38)
 return walk

