"""Del Playa load paths. Run in the district builder's metric construction frame.
6521-00, 6511DelPlaya-1, 6529DelPlaya-1, 6531DelPlaya-1 and 6533DelPlaya-7
constrain adjacency, light pattern and finish. Undersides and hidden spans inferred.
Each record is ground and upper bay order, deck limits, projection and material.
"""
ocean_sections={
 199:('sps','pss',.036,.96,1.80,'Cedar'),
 200:('ps','sp',.02,.98,1.41,'Surf white'),
 201:('sp','sp',.28,.986,1.62,'Cedar'),
 202:('ps','ps',.019,.68,1.32,'IV2_DarkBronze'),
 204:('ssp','sps',.23,.994,1.84,'Ash deck'),
 205:('sps','pss',.012,.989,1.68,'Cedar'),
 206:('pss','ssp',.025,.975,1.57,'Surf white'),
 207:('p','p',.056,.945,1.23,'Surf white'),
 251427482-42753000:('sp','ps',.022,.978,1.56,'Cedar')}
def bearing(q,x,d,foot,head,mat,r):
 # Eased corners and folded metal standoff foot.
 section=[(-1,-.81),(-.81,-1),(.81,-1),(1,-.81),(1,.81),(.81,1),(-.81,1),(-1,.81)]
 for m,base,end,radius in [('IV70 flashing',foot,foot+.112,r+.011),(mat,foot+.112,head,r)]:
  sweep(m,lambda t,u,v:q(x+u,base+t,d+v),[(u*radius,v*radius) for u,v in section],end-base,caps=True)
def exposed_frame(q,l,r,y,depth,m,foot):
 # Deck underside y-.18. Joists terminate on the outer rim and ledger.
 beam=depth-.171
 for at,b in [(.002,.047),(depth-.057,.057)]:
  sweep(m,lambda t,d,h:q(l+t,y-.18+h,d+at),[(0,0),(b,0),(b,-.125),(b-.008,-.136),(0,-.136)],r-l,caps=True)
 for at in np.linspace(l+.052,r-.052,math.ceil((r-l)/.465)+1):
  sweep(m,lambda t,x,h:q(at+x,y-.18+h,.049+t),[(-.024,0),(-.024,-.125),(-.018,-.136),(.024,-.136),(.024,0)],depth-.106,caps=True)
  sweep('IV70 flashing',lambda t,d,h:q(at-.029+t,y-.18+h,d+.046),[(.004,-.092),(.009,-.135),(.086,-.137),(.086,-.142),(.003,-.141),(.001,-.094)],.058,caps=True)
 sweep(m,lambda t,d,h:q(l+t,y-.316+h,beam+d),[(-.071,0),(.071,0),(.071,-.172),(.059,-.184),(-.071,-.184)],r-l,caps=True)
 for at in np.linspace(l+.141,r-.141,max(2,1+math.ceil((r-l)/4.12))):
  bearing(q,at,beam,foot,y-.5,m,.068)
  for s in [-1,1]:
   if l<at+s*.64<r:
    sweep(m,lambda t,x,h:q(at+s*x,y-.50+h,beam-.05+t),[(.068,-.56),(.068,-.418),(.486,0),(.628,0)],.10,caps=True)
def gallery(q,w,fl,spec,floors):
 lower,upperBay,a,b,depth,finish=spec
 l,r=w*a,w*b
 # Balcony ends are measured independently of the street-side entrance.
 for i in range(floors):
  y=fl+i*3-.009
  ext=depth+(.14 if i==0 else 0)
  deck(q,l,r,y,ext,finish)
  if i:exposed_frame(q,l,r,y,depth,finish,y-3)
  else:
   sweep('Concrete',lambda t,d,h:q(l+.02+t,y+h,d+ext-.165),[(0,-.18),(.126,-.18),(.115,-.42),(0,-.42)],r-l-.04,caps=True)
def stepped_hood(q,l,r,h,run,roof):
 # Folded kick-out drips and the sloping soffit wrap the sheltered window.
 sweep(roof,lambda t,d,b:q(l+t,h+b,d),
       [(.001,.075),(run,-.24),(run+.029,-.248),(run+.024,-.278),(run,-.269),(run,-.364),(.001,-.053)],r-l,caps=True)
 sweep('Surf white',lambda t,d,b:q(l+t,h+b,run+d),[(0,-.271),(.018,-.271),(.018,-.383),(-.024,-.383),(-.024,-.365),(0,-.365)],r-l,caps=True)

