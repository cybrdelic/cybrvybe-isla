"""Joinery, bent sheet profiles, porch planting and surfboard shaping."""
from .garden import blade, flesh
from .shop import *

def downspout():
    # Fold beads into each face of the rolled rectangular seam.
    sec=[]
    for j in range(4):
        u,v=cos(j*pi/2),sin(j*pi/2)
        w,h=(.052,.038) if j%2==0 else (.038,.052)
        for x in np.linspace(-w+.004,w-.004,25):
            y=-h+.0035*max(0,cos(x*pi*4/(w-.004)))
            sec.append([x*u-y*v,x*v+y*u])
    path=V([[0,.096,.32],[0,.141,.212],[0,.176,.154],[0,.218,.119],[0,.264,.105],
        [0,.32,.104],[0,4.73,.104],[0,4.79,.111],[0,4.84,.138],[0,4.96,.294],
        [0,5.012,.329],[0,5.066,.34],[0,5.2,.34]])
    def rim(o,a,s=1):
        return o+V(sec)*s@V([X,unit(np.cross(a,X))])
    rings=[rim(o,a) for o,a in zip(path,np.gradient(path,axis=0))]
    loft(M,rings,'ede4d0',caps=False)
    for j in [1,5,6,10,12]:
        a=unit(np.gradient(path,axis=0)[j])
        loft(M,[rim(path[j]+a*t,a,s) for t,s in [(-.013,1),(-.01,1.055),(0,1.055)]],'d8cdb8',caps=False)
    for y in [.54,1.86,3.21,4.55]:
        p=Y*y
        strip=V([[-.126,0],[-.077,0],[-.06,.018],[-.056,.138],[-.049,.146],[.049,.146],[.056,.138],[.06,.018],[.077,0],[.126,0]])
        grid(G,[[p+X*x+Z*(z+s)+Y*t for x,z in strip] for t,s in [(-.021,0),(-.018,.003),(.018,.003),(.021,0)]],flat=True)
        for x in [-.099,.099]:bolt(p+x*X,Z,.009)
        bolt(p+.149*Z,Z,.007)
    rows=[]
    for t in ts(6):
        row=[]
        for x in np.linspace(-1,1,33):
            lip=max(0,abs(x)-.81)*.203
            row.append([x*(.143+.038*t),(.046-.026*t)+lip+.005*cos(x*8*pi)+.026*(t==0),.054+.631*t])
        rows.append(row)
    grid(C,rows,flip=True)
    for edge in [rows[0][::-1],rows[-1],[r[0] for r in rows],[r[-1] for r in rows[::-1]]]:
        grid(C,[edge,[[x,0,z] for x,y,z in edge]],flip=True)

def post(o,h,w):
    ring=chamfer(w,w,.006)@V([X,-Z])
    loft(R,[o+t*Y+s*ring for t,s in [(0,1),(h-.036,1),(h-.014,.93),(h,.54)]],flat=True)

def foot(o,w):
    rail(G,o,o+Y*.011,w+.12,w+.12,bevel=.011,end=.002)
    for sign in [-1,1]:
        rail(G,o+Z*sign*(w/2+.003),o+Z*sign*(w/2+.003)+.174*Y,w+.009,.008)
        for y in [.047,.134]:bolt(o+Z*sign*(w/2+.007)+Y*y,Z*sign,.014,stud=True)
        for x in [-1,1]:bolt(o+(.033+w/2)*(x*X+sign*Z)+Y*.011,Y,.013,stud=True)

def address(o,c,letter):
    # Raised segmented stencil following the door plane.
    for j,digit in enumerate('6570'+letter):
        a=o+X*(j-2)*.032
        pts=[(-1,2),(1,2),(1,0),(1,-2),(-1,-2),(-1,0)]
        for k in {'6':'acdefg','5':'acdfg','7':'abc','0':'abcdef','A':'abcefg','B':'cdefg'}[digit]:
            i=ord(k)-97
            l,r=(5,2) if i==6 else (i,(i+1)%6)
            p,q=[a+.011*(pts[s][0]*X+pts[s][1]*Y) for s in [l,r]]
            v=unit(np.cross(Z,q-p))*.0026
            grid(M,[[p-v,p+v],[q-v,q+v]],c,flip=True)

def mailbox():
    post(Y*0,.952,.101)
    foot(Y*0,.101)
    rail(R,-.44*X+.867*Y,.44*X+.867*Y,.128,.103,end=.006)
    for s in [-1,1]:
        rail(R,.05*s*X+.514*Y,.341*s*X+.821*Y,.079,.076,end=.007)
        for x,y in [(.09,.556),(.31,.782),(.31,.866)]:
            bolt(s*x*X+y*Y-(.064 if y>.8 else .0395)*Z,-Z,.011,stud=True)
            bolt(s*x*X+y*Y+(.064 if y>.8 else .0395)*Z,Z,.011,stud=True)
        o=.229*s*X+.943*Y
        for x in [-.073,.073]:rail(W,o+x*X-.262*Z-.012*Y,o+x*X+.25*Z-.012*Y,.046,.028)
        c='353736' if s<0 else 'b3bdba'
        m=M if s<0 else G
        sec=[(.106,0),(.11,.005),(.11,.085)]+[(.11*cos(a),.16+.11*sin(a)) for a in ts(22)*pi]+[(-.11,.085),(-.11,.005),(-.106,0)]
        def shell(z,r=1):
            return [o+Z*z+X*(x*r-(.006 if s>0 and x>.1 and y==.085 and z==.099 else 0))+Y*y*r for x,y in sec]
        loft(m,[shell(z) for z in [-.26,-.246,-.221,.03,.099,.17,.247]],c)
        for z in [-.24,.228]:
            loft(m,[shell(z+t,r) for t,r in [(0,1),(.003,1.011),(.009,1.011),(.012,1)]],c,caps=False)
        loft(m,[shell(.247,1.035),shell(.261,1.035),shell(.266,1.006)],c)
        address(o+.267*Z+.112*Y,'e5dbbd' if s<0 else '322b24','A' if s<0 else 'B')
        pipe(S,[o-.072*X+.257*Z,o+.072*X+.257*Z],.008,12)
        rail(G,o+.238*Z+.277*Y,o+.308*Z+.277*Y,.036,.011)
        rail(G,o+.277*Z+.231*Y,o+.277*Z+.277*Y,.033,.008)
        pivot=o+.116*X+.123*Y+.095*Z
        rail(M,pivot,pivot+.228*Y,.022,.008,'dc3627',side=Z)
        rail(M,pivot+.195*Y,pivot+.195*Y+.089*Z,.066,.008,'ec3526',side=Y)
        bolt(pivot+.004*X,X,.012)

def shower():
    for z in [-.367,.367]:rail(W,-.463*X+.026*Y+z*Z,.463*X+.026*Y+z*Z,.066,.052)
    for j in range(12):
        x=(j-5.5)*.079
        o=x*X+.069*Y
        rail(R,o-.476*Z,o+.476*Z,.072,.034,random.choice(['ae7651','9c6a4a','ba865f']),end=.004)
        for z in [-.367,.367]:
            turn(S,o+z*Z+.086*Y,Y,[(0,.004),(.001,.0034)],8)
    p=.086*Y-.302*Z
    rail(C,p,p+.093*Y,.331,.331,bevel=.023,end=.009)
    p+=.093*Y
    post(p,2.077,.15);foot(p,.15)
    o=p+.112*Z
    pipe(G,[o,o+1.89*Y,o+1.929*Y+.008*Z,o+1.951*Y+.033*Z,o+1.96*Y+.063*Z,
            o+1.96*Y+.349*Z,o+1.952*Y+.37*Z,o+1.901*Y+.426*Z],.014,12)
    for h in [.362,1.107,1.71]:
        a=o+h*Y
        band=[a+.016*(X*cos(t)+Z*sin(t)) for t in ts(10)*pi]
        band=[a+X*.058-Z*.037,a+X*.029-Z*.037,a+.017*X-.026*Z]+band+[a-X*.017-.026*Z,a-X*.029-Z*.037,a-X*.058-Z*.037]
        grid(G,[V(band)+t*Y for t in [-.013,.013]],flip=True)
        for s in [-1,1]:bolt(a+s*.042*X-.037*Z,Z,.007)
    a=o+.86*Y
    for y in [-.052,.052]:
        turn(B,a+y*Y,Y,[(-.013,.019),(-.01,.025),(.01,.025),(.013,.019)],6,flat=True)
    turn(B,a,Y,[(-.046,.024),(-.033,.029),(.033,.029),(.046,.024)])
    turn(B,a,Z,[(0,.029),(.043,.032),(.05,.036),(.061,.036),(.065,.025),(.079,.022)],16)
    turn(S,a+.079*Z,Z,[(0,.021),(.009,.021),(.013,.017)])
    b=o+1.901*Y+.426*Z;axis=unit(Z-Y)
    turn(S,b,axis,[(0,.018),(.029,.021),(.048,.039),(.061,.058),(.071,.059),(.076,.053)],24)
    for angle in arc(14):
        centre=b+.076*axis+.041*(X*cos(angle)+unit(Z+Y)*sin(angle))
        turn(U,centre,axis,[(0,.0026),(.004,.0016)],5)

def gate():
    for i in range(10):
        x=(i-4.5)*.114
        h=1.457+ran(-.018,.018)
        o=x*X+.056*Z
        rail(R,o,o+h*Y,.11,.028,random.choice(['ac6c42','b47c59','a86745','956044']),.004,end=.009)
        for y in [.286,1.18]:
            for s in [-1,1]:
                turn(I,x*X+y*Y+.07*Z+.034*s*X,Z,[(0,.004),(.001,.004),(.002,.002)],7)
    for y in [.232,1.24]:
        rail(W,-.568*X+y*Y+.021*Z,.568*X+y*Y+.021*Z,.042,.134,end=.008)
        o=-.514*X+y*Y+.078*Z
        rail(K,o-.129*Y,o+.129*Y,.087,.016,end=.006)
        turn(K,o+.055*X,Y,[(-.12,.011),(-.107,.018),(.107,.018),(.12,.011)],12)
        for h in [-.085,0,.085]:
            turn(I,o+.055*X+h*Y,Y,[(-.023,.021),(.023,.021)],10)
        sec=chamfer(.015,.106,.004)@V([Z,-Y])
        loft(K,[o+X*x+sec*V([1,s,1]) for x,s in [(.06,1),(.142,.9),(.355,.44),(.389,.68),(.42,.44),(.452,.08)]],flat=True)
        for x,h in [(0,-.08),(0,.08),(.106,0),(.219,0),(.391,0)]:
            p=o+x*X+h*Y
            turn(K,p+.008*Z,Z,[(0,.016),(.004,.015),(.009,.011),(.011,.005)],10)
            bolt(p-.078*Z,-Z,.013,stud=True)
        for x in [-.45,.45]:
            rail(W,x*X-.055*Y+y*Y-.009*Z,x*X+.055*Y+y*Y-.009*Z,.104,.018)
    rail(W,-.417*X+.299*Y+.021*Z,.523*X+1.173*Y+.021*Z,.042,.112,side=Z)
    o=.389*X+.782*Y+.079*Z
    rail(K,o-.164*Y,o+.142*Y,.073,.018,end=.008)
    pipe(K,[o-.114*Y,o-.091*Y+.051*Z,o-.061*Y+.065*Z,o+.056*Y+.065*Z,o+.084*Y+.052*Z,o+.096*Y],.012,10)
    for h in [-.13,.119]:bolt(o+h*Y+.009*Z,Z,.009)
    rail(K,o+.082*Y+.023*Z,o+.198*X+.099*Y+.023*Z,.017,.025)
    rail(K,o+.157*X,o+.157*X+.133*Y,.046,.021)
    rail(K,o+.157*X+.071*Y,o+.157*X+.071*Y+.052*Z,.043,.02)
    rail(K,o+.157*X+.071*Y+.047*Z,o+.157*X+.114*Y+.047*Z,.043,.011)
    bolt(o+.082*Y+.033*Z,Z,.012)
    rail(K,o+.106*Y+.011*Z,o+.094*Y+.093*Z,.035,.01)


def pots():
    for i,(x,z,r,h) in enumerate([(-.21,-.111,.21,.384),(.234,-.048,.158,.283),(.043,.211,.117,.212)]):
        o=X*x+Z*z
        m=M if i==1 else T
        c=['cf7852','234f99','d99462'][i]
        turn(m,o,Y,[(0,.68*r),(.012,.78*r),(.044,.86*r),(.043,.78*r),(.016,.73*r),(.016,.59*r)],18,c,caps=False)
        turn(m,o,Y,[(.014,.63*r),(.033,.65*r),(h-.07,.93*r),(h-.064,r),(h-.017,r),
            (h-.008,1.018*r),(h,r),(h,.919*r),(h-.013,.887*r),(h-.07,.861*r)],22,c,caps=False)
        p=o+Y*(h-.031)
        turn(C,p,Y,[(-.026,.89*r),(0,.9*r),(.009,.54*r)],24,'483127')
        for j in range(8):
            a=scatter(p,r*.86)+.007*Y
            turn(C,a,Y,[(-.004,.005),(.002,.006),(.005,.003)],4,random.choice(['dbccb0','715040','674d38']))
        if i==0:
            for j in range(14):
                d=radial(2.4*j)
                q=p+d*ran(.108,.21)+Y*ran(.035,.19)
                pipe(stem+'Geranium',[p,q-.032*Y,q],[.006,.003,.002],5,'679133')
                # Lobed fan with a basal sinus and pleated scalloped edge.
                ring=[]
                for a in np.linspace(-2.74,2.74,21):
                    v=(d*cos(a)+np.cross(d,Y)*sin(a))
                    ring.append((v+.115*Y*cos(7*a)+Y*.14)*(.068+.006*sin(a*9)))
                grid(leaf+'Zonal',[[q+v*t-.027*Y*t*t for v in ring] for t in [.018,.64,.78,1]],
                     [[rgb(c)]*21 for c in ['709737','47732a','365628','5c8e32']])
            for j in range(6):
                q=p+radial(j*2.4)*ran(.065,.165)+Y*ran(.243,.354)
                pipe(stem+'Geranium',[p,q-.089*Y,q],[.006,.004,.003],6,'8c9942')
                for k in range(7):
                    u=radial(k*2.4)
                    a=q+u*.046*sqrt(k/9)+(.044-.004*k)*Y
                    pipe(stem+'Geranium',[q,a],.0017,3,'8f7749',caps=False)
                    for angle in arc(5):
                        blade(petal+'Coral',a,radial(angle+j),.009,.023,.005,.011,
                            random.choice(['ff442c','ef2927','ff694b']),2,2,fold=.56)
        elif i==1:
            for j in range(15):
                t=j/15
                flesh(p,radial(j*2.4),.067+t*.33,.234-.211*t,.06,.036,
                      random.choice(['6a9952','719045','9ca343']),leaf+'Aloe',5)
        else:
            for a in arc(5):
                d=radial(a)
                path=[p,p+.098*d+.075*Y,p+.147*d+.031*Y,p+.165*d-.124*Y]
                pipe(stem+'Jade',path,[.005,.004,.003,.002],5,'934d37')
                for j in range(7):
                    t=(j%3)/3 if j<6 else 1.
                    origin=path[1+min(j//3,1)]*(1-t)+path[2+min(j//3,1)]*t
                    flesh(origin,radial(a+(-1)**j),.018,.053,.009,.021,'72a648',leaf+'Jade',3)

def rack():
    for s in [-1,1]:
        p=.636*s*X
        rail(R,p-.327*Z+.036*Y,p+.327*Z+.036*Y,.084,.072,end=.007)
        rail(R,p-.22*Z+.072*Y,p-.22*Z+1.186*Y,.078,.074,end=.008)
        rail(R,p+.218*Z+.07*Y,p-.188*Z+.61*Y,.06,.066)
        for z,y in [(.177,.123),(-.14,.55),(-.22,.122),(-.22,1.08)]:
            q=p+Z*z+Y*y
            rail(G,q+.044*s*X-.046*Y,q+.044*s*X+.046*Y,.06,.008,side=Z)
            for t in [-.026,.026]:bolt(q+.048*s*X+t*Y,s*X,.011,stud=True)
        rail(G,p- .18*Z+.079*Y,p+.016*Z+.079*Y,.081,.012)
    for z in [-.127,.064]:
        rail(R,-.604*X+z*Z+.063*Y,.604*X+z*Z+.063*Y,.125,.085)
        rail(U,-.6*X+z*Z+.114*Y,.6*X+z*Z+.114*Y,.121,.018)
    rail(R,-.684*X-.269*Z+1.073*Y,.684*X-.269*Z+1.073*Y,.051,.114,end=.006)
    for x in [-.6,-.203,.203,.6]:
        q=X*x+1.087*Y
        pipe(G,[q-.266*Z,q+.302*Z],.014,10)
        turn(U,q,Z,[(-.24,.019),(-.211,.022),(.288,.022),(.31,.019)],12)
    for i,(length,width,color) in enumerate([(2.7432,.575,'ffedbd'),(1.9304,.54,'f1f2dd'),(1.8034,.467,'fffaf4')]):
        u=radial(.982);v=np.cross(u,Y)
        o=((i-1)*.405-.017)*X+.123*Y+.033*Z
        def point(t,x,face):
            if i==0: w=(1-(2*t-1)**4)**.46*(.87+.13*sin(t*pi))
            elif i==1:w=(.65*(1-t)+.79*sin(pi*t)**.71)*(1- .18*t)
            else:w=sin(t*pi)**.57*(1.09-.31*t)+.125*(1-t)
            w=max(w,.017)
            swallow=.065*max(1-t*18,0)*(1-abs(x)) if i==1 else 0
            rocker=.033*(1-t)**6+.097*t**6-.069*t
            thick=.008+.027*sin(t*pi)**.56
            return o+Y*(length*t+swallow)+u*(w*x*width*.5)+v*(rocker+thick*face)
        section=[(-1,0),(-.973,.56),(-.86,.81),(-.62,.934),(-.14,1),(-.011,1),(.011,1),(.14,1),(.62,.934),(.86,.81),(.973,.56),(1,0),(.975,-.48),(.86,-.77),(.62,-.91),(.14,-.998),(.011,-1),(-.011,-1),(-.14,-.998),(-.62,-.91),(-.86,-.77),(-.975,-.48)]
        samples=.5-.5*np.cos(ts(36)*pi)
        rows=V([[point(t,x,z) for x,z in section] for t in samples])
        shoulders=rows[np.abs(rows[:,0,1]-1.087)<.075]
        clearance=abs(shoulders[:,:,0,None]-V([-.6,-.203,.203,.6]))
        assert clearance.min()>.022
        loft(M,rows,color)
        # Duplicate the rail seam for each contrasting glass inlay. Share normals.
        pts,norm,uv,col,idx=model.parts[M][-3]
        strip=(idx%23).min(axis=1)
        bands=({0,1,9,10,11,12,20,21},{3,7,14,18},set())[i]
        for seams,shade in [(bands,('e4ac31','20b7b8','ffffff')[i]),({5,16},'a97843')]:
            if not seams:continue
            pick=np.isin(strip,list(seams))
            original,new=np.unique(idx[pick],return_inverse=True)
            idx[pick]=new.reshape(-1,3)+len(pts)
            pts,norm,uv=[np.vstack([v,v[original]]) for v in (pts,norm,uv)]
            col=np.vstack([col,np.tile(rgb(shade),(len(original),1))])
        model.parts[M][-3]=(pts,norm,uv,col,idx)
        if i==1:
            # Bridge each deck/rail pair independently so the V is open to the tail.
            del model.parts[M][-2]
            tail=rows[0]
            grid(M,[tail[:12],tail[[0,21,20,19,18,17,16,15,14,13,12,11]]],color,flat=True,flip=True)
        for j in range(i+1):
            pos=[0] if i==0 else [-.56,.56,0]
            t=.123 if j<2 and i>0 else .048
            a=point(t,pos[j],.86)
            # Swept foil leading edge with tapered base chord and washed-out tip.
            rings=[]
            for s in ts(9):
                size=(1-s**1.7)**.64+.026
                chord=(.154 if not i else .113)*size
                rings.append([a+v*s*(.195 if not i else .113)+Y*(chord*(.5+.5*cos(k))-.084*s*s)
                     +u*(-.006*sin(k)*size+.015*s*pos[j]) for k in arc(10)])
            loft(M,rings,'ab6223' if i==0 else '1a474a')
        if i==2:
            for j in [-1,0,1]:
                grid(U,[[point(t,.409*j+x,-1.046+.12*(.409*j+x)**2) for x in [-.19,.19]]
                       for t in np.linspace(.049,.213,11)],flip=True)








