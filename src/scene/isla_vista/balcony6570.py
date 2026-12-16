"""Fitted balcony perimeter, folded nosing, routed rails and newels. Executed by fabric6570."""
for i,(a,c,y,base,window,door,(lo,hi),turn) in enumerate(sections):
 su=start('Veranda '+str(i))
 z=base+3.09;L=a-.22;R=c+.61
 def footprint(d,h):
  return [at(x,y+v,z+h)for x,v in [(L+d,-.01-d),(lo-.014-d,-.01-d),(lo-.014-d,-1.041-d),(hi+.014+d,-1.041-d),(hi+.014+d,-.01-d),(R-d,-.01-d),(R-d,-2.058+d),(turn+d,-2.058+d),(turn+d,-1.23+d),(L+d,-1.23+d)]]
 su.loft('IV70 soffit',[footprint(d,h)for d,h in [(.016,0),(.005,-.003),(0,-.011),(0,-.031),(.012,-.035),(.012,-.041),(.003,-.044),(.003,-.21),(.009,-.217),(.009,-.239),(.015,-.248)]],True,True)
 def turned(x,v,steps,m):
  su.loft(m,[[at(x+p,y+v+q,z+h)for p,q in soft(w,w,r)]for h,w,r in steps],True,True)
 for x,v in [(a+.205,-1.115),(turn+(.186 if not i else .576),-1.937),(c+.31,-1.937)]:
  foot=.079-.011*abs(v)/(2.27 if i else 2.69)+.0006
  turned(x,v,[(foot-z,.183,.01),(.139-z,.183,.01),(.164-z,.153,.007),(.17-z,.146,.007),(-.544,.146,.007),(-.534,.16,.007),(-.52,.16,.007),(-.509,.152,.006),(-.486,.154,.006),(-.343,.201,.009),(-.318,.213,.012),(-.249,.213,.012)],'IV70 chalk')
 path=[(L+.092,-.109),(L+.092,-1.143),((L+turn)/2,-1.143),(turn+.086,-1.143),(turn+.086,-1.968),((turn+R)/2,-1.968),(R-.092,-1.968),(R-.092,-1.026),(R-.092,-.109)]
 for x,v in path:
  turned(x,v,[(.001,.137,.005),(.044,.137,.005),(.056,.112,.004),(1.177,.112,.004),(1.181,.138,.006),(1.196,.138,.006),(1.201,.147,.005),(1.221,.147,.005),(1.24,.095,.003)],'IV70 satin')
  if v==-1.968 or (v==-1.143 and x<turn):
   for h in [.099,1.122]:screw(su,x,y+v-.0563,z+h,.0065)
 for (x0,y0),(x1,y1) in zip(path,path[1:]):
  length=math.hypot(x1-x0,y1-y0);dx=(x1-x0)/length;dy=(y1-y0)/length
  def rail(section,m):
   su.loft(m,[[at(x0+dx*t-dy*p,y+y0+dy*t+dx*p,z+v)for p,v in section]for t in (.057,length-.057)],True,True)
  rail([(-.033,.068),(.033,.068),(.036,.072),(.036,.127),(.031,.139),(-.031,.139),(-.036,.127),(-.036,.072)],'IV70 chalk')
  rail([(-.036,1.067),(.036,1.067),(.04,1.073),(.04,1.118),(.049,1.124),(.049,1.143),(.042,1.152),(.027,1.157),(0,1.16),(-.027,1.157),(-.042,1.152),(-.049,1.143),(-.049,1.124),(-.04,1.118),(-.04,1.073)],'IV70 satin')
  n=math.ceil((length-.112)/.149)
  for t in np.linspace(.056,length-.056,n+1)[1:-1]:
   vertical(su,'IV70 chalk',x0+dx*t,y+y0+dy*t,z+.14,z+1.066,soft(.048,.048,.004))
 finish(su)
# clipped twin-plane lattice in the court
su=start('Garden lattice')
for sign in [-1,1]:
 for h in np.arange(-4,6,.188):
  l=max(0,(-h if sign>0 else h-2.04));r=min(3.89,2.04-h if sign>0 else h)
  if r-l<.035:continue
  profile(su,'IV70 chalk',[lambda p,q,x=x:(8.817+x-p*sign*.707,1.054+sign*.009+q,.145+h+sign*x+p*.707)for x in (l,r)],soft(.037,.014,.002))
finish(su)
views=[]
for name,eye,look,lens in [('Sash',(13.59,-1.66,1.455),(15.09,.04,1.647),48),('Drip',(14.46,-.58,1.205),(14.944,-.016,1.245),60),('Crown',(16.78,-2.655,4.338),(18.62,-1.91,4.085),41),('Court',(11.48,-5.56,1.38),(16.56,-.43,2.47),28),('Grass',(14.24,-4.68,.184),(14.7,-3.62,.064),51)]:
 cam=obj('IV70 '+name,b.data.cameras.new(name));cam.data.lens=lens;cam.data.clip_start=.009
 cam.location=at(*eye);cam.rotation_euler=(at(*look)-cam.location).to_track_quat('-Z','Y').to_euler()
 def xyz(v):return ' '.join('%.7f'%k for k in (v.x,v.z,-v.y))
 views.append(f'{name} cam {xyz(at(*eye))} {xyz(at(*look))} {lens}')
(out/'views.txt').write_text('\n'.join(views))
chairs=s.objects['6570 / West court and balcony seating']
for v in chairs.data.vertices:
 x,y,z=local(v.co)
 if 16.55<x<17.94 and z>3.15:v.co-=XH*1.807+YH*.183
chairs.data.update()
trees={};errors={}
for ob in s.objects:
 if ob.name.startswith(('6570 / West court and balcony seating','6570 / Rolled armchair','6570 / Cane settee','6570 / Capped garden wall','6570 / Cedar apron','6570 / Porch thresholds','6570 / custom masonry.001')):
  trees[ob.name]=BVHTree.FromObject(ob,b.context.evaluated_depsgraph_get())
for ob in objects:
 mesh=ob.data;mesh.calc_loop_triangles()
 faces=[tuple(t.vertices)for t in mesh.loop_triangles]
 vertices=[v.co.copy()for v in mesh.vertices]
 tree=BVHTree.FromPolygons(vertices,faces,all_triangles=True)
 trees[ob.name]=tree
 for n,other in trees.items():
  pairs=[(i,j) for i,j in tree.overlap(other) if n!=ob.name or (i<j and set(faces[i]).isdisjoint(faces[j]))]
  if pairs:
   if n!=ob.name:
    old=s.objects[n];tally=collections.Counter(old.material_slots[old.data.polygons[j].material_index].material.name for i,j in pairs)
    print('PAIR',ob.name,n,tally.most_common(10),flush=True)
    for k,_ in tally.most_common(7):
     j=next(j for i,j in pairs if old.material_slots[old.data.polygons[j].material_index].material.name==k)
     print('OFF',k,[tuple(round(d,3) for d in local(old.data.vertices[l].co))for l in old.data.polygons[j].vertices[:4]],flush=True)
   errors[ob.name+' vs '+n]=[len(pairs),[list(map(lambda u:round(u,5),local(vertices[faces[i][0]])))for i,j in pairs[:3]]]
print('Audit',str(errors)[:960],flush=True)
(out/'audit.json').write_text(json.dumps(dict(objects=[o.name for o in objects],against=list(trees)[:-len(objects)],errors=errors),indent=2))
for ob in s.objects:
 if ob.name.startswith('6570 /') and ob.type=='MESH':print(ob.name,len(ob.data.polygons),flush=True)
grass=Path(__file__).with_name('sward6570.py')
if grass.exists():exec(grass.read_text('utf8'))
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(tour/'6570 Fabric.blend'),compress=True)
