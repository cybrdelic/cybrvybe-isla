"""Lot widths for drive aprons. Approximate curb cuts, kept distinct from OSM links.
6522, 6529, 6531 parking courts from listing photos. Other aprons inferred.
"""
driveLots={
 180:(260.8,264.1,269.4,3.85),181:(280.4,282.2,285.9,2.05),
 584113787-42753000:(290.8,294.5,297.7,2.6),
 584113786-42753000:(307.6,311,314.5,2.5),
 184:(319.9,322.2,325,1.85),186:(349.4,354.9,361.9,3.57),
 187:(371.5,374.3,377.8,2.61),189:(380.7,383,386.3,1.87),
 196:(427.4,431.3,433.5,2.14),199:(397.9,401.5,406.6,2.82),
 200:(372,374.8,377,2.15),202:(386.6,389.7,392.7,2.26),
 204:(340.6,343,346.4,2.18),205:(319.35,325,332,3.33),
 206:(304,309,317,3.71),207:(295,298.5,301.2,2.48)}
courts=[]
footpaths=sh.union_all(paths)
for record,(footprint,door,outside,south) in zip(meta,lots):
 sid=record['way']-42753000
 if sid not in driveLots:continue
 a0,c,b0,throat=driveLots[sid]
 side=1 if south else -1
 def curb(x,d):return x,line_at(x,side,d)
 back=footprint.bounds[1 if south else 3]+side*.18
 if side*(back-center(c))<6.3:continue
 # The return tapers to the lowered section. Saw cuts end at the lot limit.
 apron=Polygon([curb(c-throat,5.3),curb(c+throat,5.3),curb(c+throat+.57,6.07),
                (b0,back),(a0,back),curb(c-throat-.57,6.07)]).buffer(0)
 apron=apron.difference(sh.union_all([p for p,*_ in lots]))
 paths.append(apron);cuts.append((c,side,throat));courts.append((apron,a0,b0,side,sid,c,throat))
def pour(access):
 # Subtract the actual joints and recessed meter castings before triangulation.
 joints=[];lids=[]
 for i,(apron,l,r,s,*_) in enumerate(courts):
  _,lo,_,hi=apron.bounds
  for x in np.linspace(l,r,math.ceil((r-l)/3.35)+1)[1:-1]:
   joints.append(apron.intersection(LineString([(x,lo),(x,hi)]).buffer(.008)))
  for z in np.arange(lo+2.87,hi-.42,3.43):
   joints.append(apron.intersection(LineString([(l-1,z),(r+1,z+.19)]).buffer(.008)))
  if i%3==1:
   c=apron.representative_point()
   lid=outline(c.x-.167,c.y-.254,c.x+.167,c.y+.254).buffer(.038,quad_segs=3)
   if access.contains(lid):lids.append(lid)
 cast=sh.union_all(lids)
 cut=sh.union_all(joints).intersection(access).difference(cast)
 top('6570 broom',access.difference(cut).difference(cast),-.317)
 top('Ash',cut,-.321);skin('6570 broom',cut,-.321,-.317)
 for lid in lids:
  inside=lid.buffer(-.028)
  top('IV2_DarkBronze',lid.difference(inside),-.317)
  skin('IV2_DarkBronze',inside,-.321,-.317)
  top('IV70 flashing',inside,-.321)
 skin('6570 rolled',access,-.59,-.317)

