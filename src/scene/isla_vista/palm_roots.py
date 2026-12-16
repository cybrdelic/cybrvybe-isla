"""Run in palm6570's Blender context. Advancing adventitious tips, then a
shallow-soil displacement kernel. Local model only, no soil survey."""
porch=Path('src/porch.py').read_text('utf8')
exec(porch[porch.index('def boundary('):porch.index('def wallpoint(')])
exec(porch[porch.index('def backline('):porch.index('def sod(')])
step=.008
fields=[]
def grow(label,x,y,r,seed,h,surface):
 rng=random.Random(1100+seed)
 su=batch('6570 / '+label+' absorbing zone')
 uv=[];tint=[];lift=np.zeros((257,257),'f')
 n=int(680*r)
 # Root length drives displaced volume. Spread the displaced soil by depth.
 volume=0.;progress=[]
 for j in range(n):
  a=j*2.39996323+rng.uniform(-.018,.018)
  w=rng.uniform(.003,.0061)
  height=rise(x,y)+rng.uniform(-.021,.036)+.008*sin(5*a+seed)+.005*cos(12*a)
  q=surface(a,(height+.044)/h)
  axis=unit(a)
  p=q-axis*.016
  direction=(axis+unit(a+pi/2)*rng.uniform(-.84,.84)-Z*rng.uniform(.34,1.02)).normalized()
  rows=[];side=unit(a+pi/2)
  for i in range(36):
   X0,Y0,H=local(p)
   d=rise(X0,Y0)-H
   if d>.138:break
   # Only render the near-surface reach. The buried continuation still heaves soil.
   if d<.041:
    side=(side-direction*side.dot(direction)).normalized()
    normal=direction.cross(side)
    row=[]
    for k in range(10):
     ang=k*2*pi/9
     row.append(p+(side*cos(ang)+normal*(sin(ang)*.928))*w*(1+.065*cos(ang*3+i*.47)))
     uv.append((.028*k/9+j*.135,.012*i+.076*j,0))
     v=(.137+.059*sin(j)+.03*cos(ang+i*.71))*(.78+.22*cos(i*.82+j))
     tint.append((v+.049,v,.69*v))
    rows.append(row)
   dl=.008 if i<7 else .016
   if d>-.015:
    sigma=.018+.52*max(0.,d)
    X1=(X0-x)/step+128;Y1=(Y0-y)/step+128
    rad=math.ceil(3.3*sigma/step)
    lo=max(0,int(X1)-rad);hi=min(257,int(X1)+rad+1)
    bot=max(0,int(Y1)-rad);top=min(257,int(Y1)+rad+1)
    mass=pi*w*w*dl*.7*exp(-max(d,0)/.079)
    volume+=mass
    u=(np.arange(lo,hi)-X1)*step/sigma;v=(np.arange(bot,top)-Y1)*step/sigma
    lift[lo:hi,bot:top]+=np.outer(np.exp(-.5*u*u),np.exp(-.5*v*v))*(mass/(2*pi*sigma*sigma))
   # Persistent apical direction, local heterogeneity and positive gravitropism.
   direction=(direction+side*(rng.uniform(-.21,.21)+.044*sin(51*X0+23*Y0))-Z*(.047+rng.uniform(-.108,.103))).normalized()
   p+=direction*dl
  if len(rows)>1:su.loft('Palm 70 Cortex',rows,False,False,True)
  elif rows:del uv[-10:];del tint[-10:]
  if j in (n//4,n//2,n-1):progress.append((j+1,float(lift.sum()*step**2)))
 assert abs(lift.sum()*step**2-volume)<volume*.01
 assert 0<progress[0][1]<progress[1][1]<progress[2][1]
 payload(su.bake(),uv,tint)
 # Saturating compaction response, bounded even when multiple roots converge.
 lift=.051*np.tanh(lift/.051)
 fields.append((x,y,r,lift))
 report[label].update(rootCount=n,soilPeakMM=float(1000*lift.max()),volumeStages=progress)
def heave(x,y):
 result=np.zeros(np.broadcast(x,y).shape)
 for a,c,r,m in fields:
  u=np.clip((x-a)/step+128,0,255.9999);v=np.clip((y-c)/step+128,0,255.9999)
  i=u.astype(int);j=v.astype(int);u-=i;v-=j
  result+=(1-u)*((1-v)*m[i,j]+v*m[i,j+1])+u*((1-v)*m[i+1,j]+v*m[i+1,j+1])
 return result
def settle():
 # Resample the existing grade continuously. The wall and driveway keep their limits.
 free(s.objects['6570 / Courtyard sod'])
 su=batch('6570 / Courtyard sod')
 for l,r in [(-.935,8.72),(8.72,12.77),(12.77,22.624)]:
  zones=[(x,y) for x,y,_,_ in fields if l<x<r]
  xx=np.linspace(l,r,round((r-l)*8));vv=np.linspace(0,1,53)
  for x,y in zones:
   xx=np.union1d(xx,np.arange(x-.733,x+.733,.012))
   v=(y-boundary(x)-.104)/(backline(x)-boundary(x)-.104)
   vv=np.union1d(vv,np.arange(max(.001,v-.145),min(.999,v+.145),.00185))
  def thin(v,eps):
   keep=v[np.r_[True,np.diff(v)>eps]]
   if keep[-1]<v[-1]:keep[-1]=v[-1]
   return keep
  rows=[]
  for x in thin(xx,.001):
   y0=boundary(x)+.104;ys=y0+(backline(x)-y0)*thin(vv,.00018)
   dz=heave(x,ys)
   rows.append([at(x,y,rise(x,y)+d) for y,d in zip(ys,dz)])
  su.loft('Lawn turf',rows,False,False,True)
  for row in [rows[0],rows[-1],[a[-1]for a in rows]]:
   su.loft('Fescue',[row,[p-Z*.14 for p in row]])
 su.bake()
 # Only local patches lose instancing. Translate each intact blade by its foot.
 changed=0
 for ob in list(s.objects):
  if not ob.name.startswith('6570 | Sod tillers'):continue
  x,y,_=local(ob.location)
  if all(math.hypot(x-a,y-c)>r*1.35+.69 for a,c,r,_ in fields):continue
  ob.data=ob.data.copy();me=ob.data;pts=np.empty((len(me.vertices),3),'f');me.vertices.foreach_get('co',pts.ravel())
  M=np.asarray(ob.matrix_world)
  feet=np.r_[np.repeat(np.arange(0,510*15,15),15),np.repeat(np.arange(510*15,len(pts),8),8)]
  q=pts[feet]@M[:3,:3].T+M[:3,3]-np.asarray(O)
  px=q@np.asarray(XH);py=q@np.asarray(YH)
  dz=heave(px,py)
  for a,c,r,_ in fields:
   gap=np.hypot(px-a,py-c)-1.27*r
   dz-=.16*np.clip((.029+.009*np.sin(px*53+py*32)-gap)/.055,0,1)
  if np.max(abs(dz))<.00001:continue
  pts+=dz[:,None]*np.linalg.inv(M[:3,:3])[:,2]
  me.vertices.foreach_set('co',pts.ravel());me.update()
  changed+=1
 assert changed>0
 print('Conformed patches',changed,flush=True)
