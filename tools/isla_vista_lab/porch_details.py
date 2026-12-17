"""Bent-frame patio seating and balcony cover visible above the upper rail."""
# Invoked from survey6570.py with local construction axes.
t0=Path('src/porch.py').read_text('utf8')
exec(t0[t0.index('def line('):t0.index('def S(')])
su=batch('6570 / West court and balcony seating')
# Individual patio pieces with bent rails, fabric sag and a hem sewn back around each rail.
for x,y,z,angle,w,rake,col in [(1.27,1.386,.091,-.54,.269,.186,'Toprail'),(6.75,1.746,.078,.364,.235,.142,'Dark cane'),(17.265,-.527,3.221,-.39,.323,.246,'Honey cane'),(20.843,-1.187,3.221,.519,.282,.17,'Split cane')]:
 def q(a,d,h):return at(x+a*cos(angle)-d*sin(angle),y+d*cos(angle)+a*sin(angle),z+h)
 for side in [-1,1]:
  def bent(seq):line(su,'Dark cane',[q(side*(w+offset),d,h) for offset,d,h in seq],.021,8)
  bent([(0,-.267,.006),(.01,-.258,.034),(.013,-.218,.39),(.012,-.166,.423),(.005,.137,.427),(0,.184,.481),(0,.189+rake,.88)])
  bent([(.028,.286,.005),(.027,.279,.035),(.011,.082,.413),(.008,-.086,.593),(.008,-.085,.622),(.008,.199+rake*.37,.641)])
  line(su,col,[q(side*(w+.013),d,h)for d,h in [(-.23,.602),(-.203,.63),(-.104,.632),(.182+rake*.44,.649)]],.024,9)
 def sling(t,u):
  drop=(1-u*u)
  if t<.41:return q(w*u,-.218+t,.43-.052*drop-.021*sin(t/.41*pi))
  a=(t-.41)/.59
  return q(w*u,.192+rake*a+.037*drop*sin(pi*a),.426+a*.456-.044*drop*(1-a))
 points=np.r_[np.linspace(0,.41,10),np.linspace(.45,1,17)]
 su.loft(col,[[sling(t,u)for u in np.linspace(-1,1,16)]for t in points],False,False,True)
 for t in (0.,1.):line(su,'Dark cane',[sling(t,u) for u in np.linspace(-1,1,16)],.016)
 for sign in (-1,1):line(su,col,[sling(t,sign*.962)for t in points],.008)
# Gathered turquoise outdoor textile behind the eastern balcony balusters.
su.loft('Pacific dye',[[at(18.68+u*1.082,-1.412+.037*cos(31*u+.82*t)+.021*sin(45*u),3.222+t*(1.632+.033*sin(8*u)))for u in np.linspace(0,1,72)]for t in np.linspace(0,1,14)],False,False,True)
su.bake()
