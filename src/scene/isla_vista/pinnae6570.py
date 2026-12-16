"""One rachis and two staggered ranks of pinnae per frond, parameterized by age."""
su=batch('6570 / '+label+' crown')
uv=[];tint=[]
for j in range(count):
 age=(j+.43)/count
 ang=2.399963*j+rand(-.22,.22)+seed*.81
 axis=unit(ang);side=unit(ang+pi/2)
 reach=span*rand(.81,1.098)*(.692+.328*sin(age*pi)-.69*age**6)
 lift=span*(.652+1.065*age);fall=span*(1.046-.818*age)*rand(.921,1.09)
 bow=rand(-.245,.22);curl=rand(-.44,.42)
 t0=.885+.113*age
 root=atStem(t0)+axis*(radius(t0)-.013)
 def blade(t):return root+axis*(reach*(t+.096*sin(pi*t)))+Z*(lift*t-fall*t*t)+side*(bow*t*t+.032*sin(4*t)*t)
 def frame(t):
  tang=(blade(t+.0003)-blade(t-.0003)).normalized()
  normal=tang.cross(side).normalized()
  lateral=normal.cross(tang).normalized()
  a=curl*(.21+.88*t)
  return tang,cos(a)*lateral+sin(a)*normal,cos(a)*normal-sin(a)*lateral
 def breadth(t):return (.066*(1-t)**1.74+.00153)*span/3
 rows=[]
 for t in np.linspace(0,1,33):
  v,u,n=frame(t);w=breadth(t)
  rows.append([blade(t)+u*w*k+n*w*d for k,d in [(-1,.16),(-.89,-.21),(-.63,-.46),(0,-.684),(.63,-.46),(.89,-.21),(1,.16),(.55,.384),(0,.102),(-.55,.384)]])
  uv.extend((k*.021+j*.363,t*span/1.41,0) for k in range(10))
  tint.extend([(.69+.29*t,.74+.23*t,.63+.34*t)]*10)
 su.loft('Palm 70 Leaf rib' if j>1 else '6570 skirt',rows,True,True,True)
 color='6570 '+random.choice(['canopy','spear','canopy','spring'] if age<.72 else ['spear','spring','backlit'])
 for sign in (-1,1):
  num=int(27*span)
  for l in range(num):
   if random.random()<.015+.024*(1-age):continue
   t=.137+.858*(l+rand(.13,.862))/num
   v,u,n=frame(t)
   d=blade(t)+sign*u*breadth(t)*.968+n*breadth(t)*.168
   L=span*(.077+.208*sin(t*pi)**.73)*(1-.68*t**6)*rand(.76,1.11)
   elevation=age*.59+.16*cos(17*t)+rand(-.22,.22)
   bias=.177+.71*t*t+rand(-.08,.13)
   slump=rand(.59,.975)*(1.34-.78*age)
   width=rand(.0091,.0162)*span/2.84
   cross=(v-u*sign*bias+n*.158).normalized()
   tw=rand(-.64,.51);shift=rand(-.07,.07);dead=rand(0.,1.)<.292*(1-age)**3
   prev=None
   for q in (0.,.16,.354,.56,.732,.858,.938,1):
    mid=d+L*(u*sign*(q-.272*q*q)+v*bias*q+Z*(elevation*q-slump*q*q)+n*shift*sin(pi*q))
    w=width*(.018+sin(pi*(.087+.913*q))**.59)
    across=cross*cos(tw*q)+n*sin(tw*q)
    row=su.points([mid+w*(across*offset+n*ridge) for offset,ridge in [(-1,-.071),(-.16,.201),(0,.395),(.16,.201),(1,-.133)]])
    for offset in [-1,-.16,0,.16,1]:
     uv.append((l*.237+sign*.1+offset*width/.122,q*L/.69+j*.284,0))
     val=.84+.115*sin(34*l+ang)+.04*q
     tint.append((min(1.,val+.11*q**6),val,val-.095*q**5))
    if prev:
     for m in range(4):
      tone='6570 skirt' if dead and q>.83 else color
      su.face([prev[m],row[m],row[m+1],prev[m+1]],tone,True)
    prev=row
payload(su.bake(),uv,tint)
