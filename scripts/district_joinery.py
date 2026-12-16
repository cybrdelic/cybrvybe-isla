"""Fitted millwork, fixtures and site-specific exterior details used by the district compiler."""
def wet_counter(x,z,fl,length,variant,counter):
 # All holes run through both skins. Shared vertices along the rolled lip and
 # apron keep the basin live even at grazing angles.
 cx=x+length*(.37 if variant%2 else .63)
 cz=z-.394
 work=outline(x,z-.663,x+length,z-.054)
 bowl=outline(cx-.216,cz-.114,cx+.216,cz+.114).buffer(.083,quad_segs=4)
 top(counter,work.difference(bowl),fl+.909)
 top(counter,outline(x,z-.659,x+length,z-.054).difference(bowl),fl+.86,False)
 def rim(p,h):
  return [(cx+(a-cx)*p,fl+h,cz+(b-cz)*p) for a,b in list(bowl.exterior.coords)[:-1]]
 previous=rim(1,.909)
 for scale,h in [(1.034,.915),(1.017,.921),(.994,.922),(.958,.911),(.923,.763),(.88,.738),(.8,.725)]:
  row=rim(scale,h)
  for i in range(len(row)):face('IV70 flashing',previous[i-1],row[i-1],row[i],previous[i])
  previous=row
 top('IV70 flashing',Polygon([(a,c) for a,_,c in previous]),fl+.725)
 turned('IV2_DarkBronze',cx,fl+.725,cz,[(.046,0),(.042,.002),(.033,.003),(.03,.001),(0,.001)],14)
 # Folded goose-neck centreline and varying brass tube section.
 brass='Brass' if variant%3==0 else 'IV70 flashing'
 turned(brass,cx,fl+.909,z-.136,[(.04,0),(.04,.008),(.025,.014),(.024,.098),(.017,.11)],12)
 def pipe(t,k):
  a=t*math.pi/14;phi=k*math.pi/5
  r=.103+.013*math.sin(phi)
  return cx+.013*math.cos(phi),fl+1.111+r*math.sin(a),z-.239+r*math.cos(a)
 for j in range(14):
  for k in range(10):face(brass,pipe(j,k),pipe(j,k+1),pipe(j+1,k+1),pipe(j+1,k))
 turned(brass,cx,fl+.996,z-.136,[(.015,0),(.015,.04),(.013,.076),(.013,.115)],10)
 turned(brass,cx,fl+1.072,z-.342,[(.018,0),(.018,.021),(.013,.026),(.013,.039)],10)
 if length<2.18:return
 mid=x+length*(.78 if variant%2 else .22)
 hob=outline(mid-.29,z-.568,mid+.29,z-.148).buffer(.025)
 skin('IV2_DarkBronze',hob,fl+.909,fl+.92)
 top('IV2_DarkBronze',hob,fl+.92)
 for u,r in [(-.14,.119),(.134,.091)]:
  turned('IV70 flashing',mid+u,fl+.92,z-.36,[(r,0),(r,.002),(r-.005,.002),(r-.005,0)],22)

def bedside(x,y,z,left):
 # Bent ply wall nightstand with a rolled lip and shaded reading lamp.
 sign=-1 if left else 1
 sweep('Walnut',lambda t,v,h:(x+sign*t,y+h,z+v),
       [(.008,.22),(.008,.614),(.024,.632),(.35,.632),(.369,.622),(.363,.596),(.055,.58),(.034,.22)],.382,caps=True)
 turned('Brass',x+sign*.194,y+.632,z+.176,[(.108,0),(.104,.01),(.055,.022),(.023,.057),(.012,.203),(.03,.229)],14)
 turned('Flax',x+sign*.194,y+.632,z+.176,[(.143,.143),(.142,.153),(.091,.323),(.086,.323),(.137,.143)],18)

def rain_goods(q,width,y):
 # Half-round hanging gutter, returned lip and a bent leader to the wall.
 section=[(.66+.074*math.cos(a),.04-.074*math.sin(a)) for a in np.linspace(0,math.pi,10)]
 section+=[(.66+.066*math.cos(a),.04-.066*math.sin(a)) for a in np.linspace(math.pi,0,10)]
 sweep('IV2_DarkBronze',lambda t,d,h:q(t-.57,y+h,d),section,width+1.14,caps=True)
 at=1.105
 path=[(.66,-.02),(.66,-.142),(.634,-.194),(.104,-.453),(.063,-.502),(.063,-y+.014),(.091,-y-.056),(.21,-y-.12)]
 for i,(d,h) in enumerate(path):
  dv,hv=np.subtract(path[min(i+1,len(path)-1)],path[max(0,i-1)])
  length=math.hypot(dv,hv)
  row=[q(at+.036*math.cos(a),y+h+.036*dv/length*math.sin(a),d-.036*hv/length*math.sin(a)) for a in np.arange(12)*math.pi/6]
  if i:
   for j in range(12):face('Anodized white',prev[j-1],prev[j],row[j],row[j-1])
  prev=row

def woven_return(q,x):
 # Fence return on the stair side. Leave the gate path along the main walk.
 for base in [-.305,1.396]:
  sweep('IV70 flashing',lambda t,d,h:q(x+d,base+h,t),[(.023*math.cos(i*math.pi/4),.023*math.sin(i*math.pi/4)) for i in range(8)],2.735,caps=True)
 for s in (-1,1):
  for pos in np.arange(-1.68,2.735,.132):
   a=max(0,pos);b=min(2.735,pos+1.68)
   if b-a>.01:
    sweep('IV70 flashing',lambda t,d,h:q(x+d+.002*s,(-.296 if s>0 else 1.385)+s*(a+t-pos)+h,a+t),
          [(-.002,0),(0,.003),(.002,0),(0,-.003)],b-a)

