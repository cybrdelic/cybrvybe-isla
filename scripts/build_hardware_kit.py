"""Architectural hardware. Fabrication dimensions in mm, output metres."""
from microcraft import *
import shapely as sh
from scipy.interpolate import CubicSpline
G,I,B,S,R='GalvSteel','CastIron','Brass','Stainless','Rubber'
M=Model()
def finish(name):
    global M
    for parts in M.parts.values():
        for p,*_ in parts:p[:]/=1000
    M.export('hw_'+name);M=Model()

def turn(m,o,a,profile,n=20,sharp=False):
    """Turn radial/axial section. Return through bore or centre line."""
    u,v,a=frame(a)
    circ=V([cos(t)*u+sin(t)*v for t in np.linspace(0,tau,n+1)])
    for (r,h),(s,k) in zip(profile,profile[1:]+profile[:1]):
        if r==s==0:continue
        if r*s==0:
            f=[[0,j,j+1] for j in range(1,n-1)]
            M.patch(m,o+(r or s)*circ[:-1]+(h if r else k)*a,f if r else np.fliplr(f),
                [[.5+.5*cos(t),.5-.5*sin(t)] for t in np.arange(n)*tau/n])
        else:
            M.grid(m,[o+r*circ+h*a,o+s*circ+k*a],wrap=True,flat=sharp)
def outline(w,h,b):
    x=w/2;y=h/2
    return V([[-x+b,-y],[x-b,-y],[x,-y+b],[x,y-b],[x-b,y],[-x+b,y],[-x,y-b],[-x,-y+b]])
def press(m,o,u,v,poly,t,b,holes=()):
    """Fold edge bevels round a punched blank. Holes are (x,y,radius)."""
    a=np.cross(u,v);poly=V(poly)
    if not sh.Polygon(poly).exterior.is_ccw:poly=poly[::-1]
    inner=V(sh.Polygon(poly).buffer(-b,join_style='mitre').exterior.coords)[:-1][::-1]
    inner=np.roll(inner,-np.linalg.norm(inner-poly[0],axis=1).argmin(),axis=0)
    assert inner.shape==poly.shape
    def pos(p,h):return o+p[...,0,None]*u+p[...,1,None]*v+h*a
    def wall(q,r,h,k):
        M.grid(m,[pos(np.vstack([s,s[0]]),z) for s,z in [(q,h),(r,k)]],flat=True)
    wall(inner,poly,0,b);wall(poly,poly,b,t-b);wall(poly,inner,t-b,t)
    bores=[]
    for x,y,r in holes:
        ring=V([(x+r*cos(j*tau/8),y-r*sin(j*tau/8)) for j in range(8)])
        bores.append(ring);wall(ring,ring,0,t)
    tri=sh.constrained_delaunay_triangles(sh.Polygon(inner,bores))
    for geom in tri.geoms:
        q=V(geom.exterior.coords)[:3]
        if not geom.exterior.is_ccw:q=q[::-1]
        uv=(q-poly.min(0))/np.ptp(poly,axis=0)
        for h in (0,t):M.patch(m,pos(q,h),[[0,1,2] if h else [2,1,0]],uv)
def bolt(o,a,s=1,nut=False,m=G,pan=False,slot=False):
    def profile(q,n,hard=False,off=0):
        turn(m,o,a,[(r*s,(h+off)*s) for r,h in q],n,hard)
    if pan:
        profile([(0,0),(6,0),(6,1.8),(4.6,3.4),(2.8,4),(0,4)],10)
        if slot:
            u,v,_=frame(a)
            M.grid('Well',[[o+s*(u*x+v*y+a*4.03) for x in (-2.7,2.7)] for y in (-.58,.58)])
        return
    profile([(5,0),(12,0),(12,1.65),(11.45,2),(5,2)],12)
    profile([(0,0),(8.6,0),(9.3,.7),(9.3,6.1),(8.1,7),(0,7)],6,True,2)
    if nut:
        profile([(0,9),(4.55,9),(4.55,15),(4,15.5),(0,15.5)],10)
        u,v,_=frame(a)
        M.grid(m,[[o+s*((4.52+d)*(u*cos(t)+v*sin(t))+a*(9.35+t*1.55/tau+z)) for t in np.linspace(0,3.25*tau,28)] for d,z in [(0,.53),(.51,0),(0,-.34)]])
def post():
    press('Concrete',V([0,0,0]),X,-Z,outline(360,360,16),140,7)
    holes=[(x,z,6) for x in (-121,121) for z in (-62,62)]
    press(G,140*Y,X,-Z,outline(292,182,12),8,1.2,holes)
    for x,z,_ in holes:
        bolt(V([x,148,z]),Y,1.12,True)
        turn(G,V([x,140,z]),Y,[(0,0),(5.5,0),(5.5,10),(0,10)],8)
    for side in (-1,1):
        o=side*90*X+148*Y
        holes=[(-56,40,6),(56,40,6),(0,116,6)]
        press(G,o,-side*Z,Y,[(-90,0),(90,0),(90,91),(50,157),(35,166),(-35,166),(-50,157),(-90,91)],7,1,holes)
        for z,y,_ in holes:
            p=o+side*(X*7-Z*z)+Y*y
            bolt(p,side*X,1.18)
            turn(G,p,-side*X,[(0,0),(5.95,0),(5.95,7),(0,7)],8)
        path=[o+side*X*(7+9*(1-cos(t)))+Y*(9*(1-sin(t))) for t in np.linspace(0,pi/2,6)]
        M.grid(G,[[p+j*Z for j in (-86,86)] for p in path],flip=side<0)
    finish('simpson_post_base')
def angle():
    for a,v,h in [(-Z,Y,220),(Y,-Z,136)]:
        holes=[(x,y,5.8) for x in (-108,108) for y in (32,h-29)]
        press(G,V([0,0,0]),-X if h==220 else X,v,[(-140,0),(140,0),(140,h-16),(124,h),(-124,h),(-140,h-16)],6,1,holes)
        for x,y,_ in holes:
            p=x*X+y*v
            bolt(p+6*a,a,1,True)
            turn(G,p,a,[(0,0),(5,0),(5,8),(0,8)],6)
            turn(G,p,-a,[(0,0),(9.3,0),(9.3,5.5),(8,6.4),(0,6.4)],6,True)
    press(G,-4*X,Y,Z,[(6,-6),(184,-6),(184,-17),(26,-117),(6,-117)],8,1.1)
    finish('steel_bracket_bolted')
def rail():
    turn(S,0*Y,Y,[(17,0),(53,0),(55,2),(55,6),(53,8),(32,8),(28,10),(25,14),(25,38),(23,40),(19,40),(19,7),(17,7)],32)
    turn(S,0*Y,Y,[(16,7),(19,7),(19,159),(18,160),(16,160)],24)
    for j in range(4):bolt(41*radial(pi/4+j*pi/2)+8*Y,Y,.78,m=S)
    turn(S,25*Y+23*Z,Z,[(3,0),(8,0),(8,6),(7,7),(3,7)],12)
    turn(I,25*Y+30*Z,Z,[(2,0),(4,0),(4,2),(2,2)],6,True)
    finish('handrail_flange')
def fence():
    for j in (-1,1):
        o=21*j*X+80*Y
        press(G,o,-j*Z,Y,[(-92,-48),(0,-48),(0,48),(-92,48),(-108,31),(-108,-31)],4,.72,[(-74,0,5)])
        bolt(o+j*(4*X+74*Z),j*X,.88,j==1)
        press(G,j*21*X+80*Y,j*X,Y*j,outline(38,96,6)+[19,0],4,.7,[(20,-29,4),(20,29,4)])
        for y in (-29,29):bolt(j*41*X+(80+y)*Y+4*Z,Z,1.3,pan=True,slot=True)
    press(G,32*Y,X,Z,outline(50,108,5)+[0,54],4,.65)
    p=V([61,80,10])
    press(G,p,X,Y,[(0,-29),(50,-29),(213,-13),(231,-5),(231,5),(213,13),(50,29),(0,29)],5,.7,[(x,0,4) for x in (29,86,151,205)])
    for x in (29,86,151,205):
        o=p+x*X+5*Z
        turn(G,o,Z,[(4,0),(10,0),(10,1.4),(4,1.4)],10)
        turn(G,o,Z,[(0,1.4),(8,1.4),(8,3),(6,5),(3,6.4),(0,6.4)],9)
    for y in (-30,-10,10):turn(G,p+y*Y,Y,[(4,0),(9,0),(9,18),(8,19),(4,19)],9)
    turn(S,p-34*Y,Y,[(0,0),(6,0),(6,4),(4,4),(4,66),(7,66),(7,69),(5,71),(0,71)],9)
    finish('fence_hardware')
def grate():
    # Cast rebate and undercut throat
    rings=[]
    for w,h,y in [(780,480,0),(780,480,60),(774,474,63),(714,414,63),(708,408,59),(708,408,38),(682,382,38),(682,382,0),(780,480,0)]:
        rings.append([[x,y,-z] for x,z in outline(w,h,17)[[0,1,2,3,4,5,6,7,0]]])
    M.grid(I,rings,flat=True)
    press('Well',0*Y,X,-Z,outline(698,398,18),7,1)
    for x in range(-320,321,40):
        press(I,x*X+38*Y,X,-Z,outline(19,402,3),24,2)
        for z in (-152,-54,54,152):
            turn(I,x*X+z*Z+62*Y,Y,[(0,0),(6,0),(4.7,2.4),(0,2.4)],5)
    for z in (-116,0,116):
        press(I,z*Z+25*Y,X,-Z,outline(690,16,3),13,2)
    for x in (-366,366):
        for z in (-213,213):
            o=x*X+z*Z+63*Y
            turn(I,o,Y,[(6,0),(16,0),(14,3),(6,3)],10)
            bolt(o+3*Y,Y,.8,m=I)
    finish('curb_storm_grate')
def roof(pipe):
    size=380 if pipe else 540
    press(G,0*Y,X,-Z,outline(size,size,12),3,.6,[(0,0,54 if pipe else 157)])
    for j in range(4):
        for k in (-1,1):
            o=radial(j*pi/2)*(size/2-21)+radial(j*pi/2+pi/2)*k*(size/2-58)+3*Y
            turn(R,o,Y,[(0,0),(8,0),(8,2),(0,2)],10)
            bolt(o+2*Y,Y,.58)
    if pipe:
        turn(G,0*Y,Y,[(52,3),(139,3),(137,8),(120,10),(77,99),(73,104),(55,104),(55,100),(73,98),(117,7),(52,6)],24)
        turn(R,0*Y,Y,[(44,93),(76,93),(78,100),(75,108),(66,110),(54,130),(55,132),(55,137),(50,139),(48,150),(44,150)],24)
        turn(I,0*Y,Y,[(39,0),(44,0),(44,346),(42,348),(39,348)],24)
    else:
        turn(G,0*Y,Y,[(149,3),(187,3),(185,10),(158,20),(155,26),(155,121),(163,125),(163,132),(149,132)],28)
        for i in range(16):
            rows=[]
            for t in np.linspace(0,1,9):
                row=[]
                for u in [0,.47,.93,1]:
                    r=158+59*sin(pi*t)+17*u+4*sin(pi*u)
                    row.append(Y*(130+234*t)+r*radial(i*tau/16+.58*t+.402*u+.038*sin(pi*t)))
                rows.append(row)
            M.grid(S,rows,flip=True)
        turn(S,0*Y,Y,[(145,120),(174,120),(179,125),(179,135),(175,139),(145,139)],32)
        turn(S,0*Y,Y,[(0,358),(173,358),(181,362),(181,371),(173,376),(151,382),(105,402),(57,414),(20,418),(0,418)],32)
        bolt(418*Y,Y,1.35,m=S)
    finish('roof_pipe_boot' if pipe else 'roof_turbine_boot')

def meter():
    # gasket land, die cast shoulder, spun meter lock ring
    for x,y,w,h in [(0,580,264,332),(283,329,152,192)]:
        o=x*X+y*Y
        for m,z,t,d in [(G,0,68,0),(R,68,4,3),(G,72,9,0)]:
            press(m,o+z*Z,X,Y,outline(w-d,h-d,12),t,min(2.2,t/4))
        for i in (-1,1):
            for j in (-1,1):bolt(o+i*(w/2-17)*X+j*(h/2-17)*Y+81*Z,Z,.56)
    o=580*Y+81*Z
    turn(S,o,Z,[(83,0),(120,0),(120,4),(109,8),(106,28),(112,31),(112,42),(108,46),(89,46),(83,37)],32)
    turn(R,o,Z,[(0,0),(88,0),(88,34),(0,34)],28)
    turn('Dial',o,Z,[(0,34),(83,34),(83,36),(0,36)],40)
    turn('GlassMeter',o,Z,[(0,37),(96,37),(95,68),(90,88),(79,99),(64,104),(0,107)],36)
    path=[283*X+Y*h+22*Z for h in (0,160,233)]
    sweep(M,G,path,11,14)
    sweep(M,G,[Y*h+22*Z for h in (0,200,414)],11,16)
    sweep(M,G,[Y*h+22*Z for h in (746,982,1160)],11,16)
    bend=[V([283,425,22]),V([283,495,22])]+[V([213+70*cos(a),505+70*sin(a),22]) for a in np.linspace(0,pi/2,10)]+[V([132,575,22])]
    sweep(M,G,bend,11,14,side=Z)
    for x,y,a in [(0,414,-Y),(0,746,Y),(283,425,Y),(283,233,-Y),(132,575,X)]:
        turn(G,V([x,y,22]),a,[(10,0),(18,0),(18,7),(15,9),(15,27),(13,30),(10,30)],10,True)
    for x,y in [(0,98),(0,332),(0,840),(0,1100),(283,105)]:
        o=x*X+y*Y
        section=[(-40,1),(-21,1),(-16,4),(-12,23),(-10,29),(-6,33),(0,35),(6,33),(10,29),(12,23),(16,4),(21,1),(40,1)]
        M.grid(G,[[o+V([u,v,z]) for u,z in section] for v in (-10,10)])
        for u in (-30,30):bolt(o+u*X+Z,Z,1.12,pan=True,slot=True)
    finish('wall_conduit_meter')
def bibb():
    o=V([0,375,0])
    turn(B,o,Z,[(0,0),(42,0),(42,3),(39,5),(22,7),(18,13),(14,17),(14,59),(18,69),(18,84),(14,91),(0,94)],16)
    turn(B,o,Z,[(13,21),(20,21),(22,24),(22,38),(19,40),(13,40)],6,True)
    for x in (-30,30):bolt(o+6*Z+x*X,Z,1.22,m=S,pan=True,slot=True)
    p=o+74*Z
    turn(B,p,Y,[(0,0),(17,0),(19,13),(16,23),(13,26),(10,31),(6,32),(6,53),(0,53)],14)
    turn(B,p,Y,[(6,26),(14,26),(14,37),(11,39),(6,39)],6,True)
    hub=p+53*Y
    turn('Enamel',hub,Y,[(3,-6),(12,-6),(12,6),(9,8),(3,8)],12)
    for i in range(5):
        sweep(M,'Enamel',[hub+r*radial(i*tau/5+t)+Y*h for r,t,h in [(9,0,0),(23,.14,-4),(36,.17,-2)]],[5,4,5],6)
    sweep(M,'Enamel',[hub+(37+2.7*sin(t*5))*radial(t)-2*Y for t in np.linspace(0,tau,41)],5.3,7,closed=False,side=Y)
    bolt(hub+8*Y,Y,1.24,m=B,pan=True,slot=True)
    down=unit(-Y+.52*Z)
    turn(B,p,down,[(0,0),(16,0),(16,25),(18,28),(18,34),(13,36),(13,54),(0,54)],14)
    u,v,_=frame(down)
    M.grid(B,[[p+down*(36+2*t/tau+z)+(13+r)*(u*cos(t)+v*sin(t)) for t in np.linspace(0,5*tau,56)] for z,r in [(.8,0),(0,1),(-.8,0)]])
    def ferrule(p,a):
        turn(B,p,a,[(9,0),(17,0),(18,3),(18,14),(16,17),(12,20),(12,36),(13,37),(13,40),(9,40)],12)
    ferrule(p+46*down,down)
    start=p+85*down
    coil=[V([128*sin(t),146+128*cos(t),137+21*t/tau]) for t in np.linspace(0,tau*3,94)]
    path=[start,start+down*11]+coil+[V([66,272,207]),V([147,245,205]),V([175,173,189]),V([173,90,168])]
    q=CubicSpline(np.arange(len(path)),path)
    sweep(M,'Hose',q(np.arange(0,len(path)-1+.01,1)),9.4,7)
    ferrule(path[-1]+40*down,-down)
    finish('hose_bibb')

if __name__=='__main__':
    post();angle();rail();fence();grate();roof(True);roof(False);meter();bibb()



