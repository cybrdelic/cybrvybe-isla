"""Tiller groups with folded margins, parallel veins and split age classes."""
for ob in list(s.objects):
 if ob.name.startswith('6570 / Fescue'):free(ob)
exec(t0[t0.index('def boundary('):t0.index('def wallpoint(')])
exec(t0[t0.index('def backline('):t0.index('def sod(')])
random.seed(7314)
for n,a,c in [('green','425315','93a739'),('lime','7f9025','b3bb46'),('deep','253e12','698333'),('straw','876138','c2a96e'),('moss','455025','7a7835')]:
 mat('Tiller '+n,a,c,36,.56 if n!='straw' else .78,.000035)
pitch=.394
library=[]
for patch in range(24):
 su=start('Sward '+str(patch))
 for j in range(102):
  x,y=rand(-.5,.5)*pitch,rand(-.5,.5)*pitch
  phase=rand(0,2*pi);base=rand(.045,.089);dry=random.random()<.086
  for k in range(5):
   a=phase+k*2.39996+rand(-.4,.4)
   along=V((cos(a),sin(a),0));across=V((-sin(a),cos(a),0))
   root=V((x,y,-.008))+along*.002*k
   if k==4 or dry:
    m=random.choice(['straw','moss','moss']);bend=rand(.7,1.1);fall=rand(.79,1.18)
   else:
    m=random.choice(['green','green','lime','deep','deep']);bend=rand(.21,.94);fall=.73*bend*bend
   width=rand(.00124,.00284);length=base*rand(.74,1.3);twist=rand(-1.48,1.48)
   prev=None
   for t in (0.,.35,.69,.907,1.):
    # Integrate the rib to the clipped tip, increasing droop toward the ends.
    q=root+length*(along*(bend*t*t)+Z*(t-fall*t**2.65))+across*(twist*.004*t*t)
    side=across*cos(twist*t)+(Z*t-along*(1-t))*sin(twist*t)
    w=width*(.84+.17*sin(pi*t)-.792*t**5)
    row=su.points([q-side*w,q+along*(w*.36)+Z*w*.11,q+side*w])
    if prev:
     for i in [0,1]:su.face((prev[i],prev[i+1],row[i+1],row[i]),'Tiller '+m,True)
    prev=row
 # A second generation of stolons, stubble and bent straw below the cut tips.
 # Independent stream keeps the upright layer identical for matched tests.
 state=random.getstate();random.seed(1527+patch)
 for j in range(700):
  p=V((rand(-.5,.5)*pitch,rand(-.5,.5)*pitch,-.006))
  a=rand(-pi,pi);axis=V((cos(a),sin(a),0));side=axis.cross(Z)
  m=random.choice(['moss','straw','deep','green','moss'])
  w=rand(.001,.0029);length=rand(.016,.062);h=rand(.013,.041)
  fall=rand(.4,1.13)
  su.loft('Tiller '+m,[[p+axis*length*t**1.5+Z*h*(1.9*t-fall*t*t)+side*(w*sign*(1.22-t)+.004*sin(pi*t))+Z*w*sign*t for sign in [-1,1]] for t in [0,.39,.77,1]],False,False,True)
 random.setstate(state)
 ob=su.bake();library.append(ob.data);free(ob)
total=0
for a,c in [(-.926,8.72),(8.72,12.77),(12.77,22.582)]:
 nx=round((c-a)/pitch)
 dx=(c-a)/nx
 for x in np.linspace(a+dx/2,c-dx/2,nx):
  startY=boundary(x)+.19;span=backline(x)-startY-.021
  ny=round(span/pitch);dy=span/ny
  for j in range(ny):
   y=startY+dy*(j+.5)
   slopeX=(rise(x+.1,y)-rise(x-.1,y))/.2;slopeY=(rise(x,y+.1)-rise(x,y-.1))/.2
   height=rand(.92,1.13)+.17*sin(2.14*x+1.34*y)+.09*cos(3.41*y-2.95*x)
   ex=XH+Z*slopeX;ey=YH+Z*slopeY
   ob=obj('6570 | Sod tillers',random.choice(library))
   # tangent frame follows the earth with a slight root burial for attachment
   ob.matrix_world=Matrix((ex.normalized()*dx/pitch,ey.normalized()*dy/pitch,ex.cross(ey).normalized()*height)).transposed().to_4x4() @ Matrix.Rotation(random.randrange(4)*pi/2,4,'Z')
   ob.location=at(x,y,rise(x,y)-.001)
   total+=510
print('Sward',total,'blades',total*16,'instanced tris',flush=True)
(out/'sward.json').write_text(json.dumps(dict(blades=total,understory=total//510*700,triangles=total*16+total//510*4200,uniquePatches=len(library),old=97800)))
