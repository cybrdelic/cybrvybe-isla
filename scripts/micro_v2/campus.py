"""Mechanical equipment, coastal park furniture and canopy sewing pattern."""
from .shop import *

def hvac():
    for x in [-.508,.508]:
        for z in [-.38,.38]:
            p=x*X+z*Z
            rail(U,p,p+.041*Y,.173,.155,bevel=.019,end=.006)
            bolt(p+.058*X+.052*Y,Y,.013,stud=True)
        rail(G,x*X+.071*Y-.53*Z,x*X+.071*Y+.53*Z,.08,.06)
        rail(G,x*X+.046*Y-.52*Z,x*X+.046*Y+.52*Z,.158,.012)
    rail(G,.097*Y,.879*Y,1.34,1.02,'939992',.023,end=.019)
    for y in [.121,.851]:
        rail(G,(y-.017)*Y,(y+.017)*Y,1.36,1.042,bevel=.023,end=.006)
    # Hemmed folded vent banks on all four returns, one shortened for service.
    for axis,w in [(Z,.76),(-Z,1.204),(X,.873),(-X,.873)]:
        u=np.cross(Y,axis)
        p=axis*(.515 if axis[2] else .675)
        if axis[2]==1:p-=.229*X
        rail(I,p+.185*Y,p+.799*Y,w,.012,side=u)
        for j in range(24):
            q=p+(.202+.025*j)*Y
            sec=V([q+.006*axis,q-.012*Y+.026*axis,q-.018*Y+.026*axis,q-.018*Y+.021*axis])
            grid(G,[sec-u*w*.5,sec+u*w*.5],flat=True)
        for s in [-1,0,1]:
            q=p+s*w*.5*u+.019*axis
            rail(G,q+.164*Y,q+.825*Y,.023,.029,side=u)
    p=.407*X+.523*Z
    rail(G,p+.179*Y,p+.808*Y,.394,.028,'c8c7bb',end=.014)
    for s in [-1,1]:
        rail(G,p+s*.191*X+.019*Z+.166*Y,p+s*.191*X+.019*Z+.819*Y,.018,.018)
        q=p+(.492+.319*s)*Y+.019*Z
        rail(G,q-.186*X,q+.186*X,.018,.018)
    for x in [-.168,.168]:
        for y in [.204,.484,.782]:bolt(p+x*X+y*Y+.014*Z,Z,.008)
    for j in range(5):
        rail(I,p-.117*X+(.588+.018*j)*Y+.015*Z,p+.108*X+(.588+.018*j)*Y+.015*Z,.005,.007)
    o=-.102*X+.879*Y
    turn(U,o,Y,[(0,.434),(.009,.431)],48)
    turn(G,o,Y,[(0,.46),(.047,.449),(.066,.434),(.066,.409),(.049,.404),(.003,.404)],52,caps=False)
    turn(I,o,Y,[(0,.091),(.047,.087),(.061,.063),(.064,.03)],24)
    for a in arc(4):
        rows=[]
        for t in ts(12):
            r=.069+.323*t
            rows.append([o+r*radial(a+.43*t*t+s*(.43-.15*t)*(.19+.81*sin(pi*t)**.41))+
                        Y*(.032+.019*s+.008*sin(pi*t)*(1-s*s)) for s in np.linspace(-1,1,7)])
        grid(A,rows,'b5b6ac')
    for r in np.linspace(.071,.389,9):
        grid(K,[[o+Y*(.069+.0034*sin(a))+radial(b)*(r+.0034*cos(a))
                for a in tau*ts(5)] for b in ts(44)*tau],wrap=True)
    for a in arc(10):
        pipe(K,[o+.047*radial(a)+.076*Y,o+.42*radial(a)+.076*Y],.004,5)
    turn(G,o+.067*Y,Y,[(0,.064),(.014,.061),(.021,.054)],20)
    for a in arc(4):bolt(o+.425*radial(a)+.067*Y,Y,.009)
    for j,(m,r,c) in enumerate([(U,.024,None),(B,.011,'bc6638'),(G,.014,None)]):
        p=.67*X+(.238+.129*j)*Y+.28*Z
        turn(B,p,X,[(0,.029),(.012,.031),(.038,.031),(.043,.023)],6,flat=True)
        pipe(m,[p+.041*X,p+.094*X,p+.113*X-.019*Z,p+.113*X-.109*Z-.061*Y,p+.113*X-.19*Z-.09*Y,
                p+.112*X-.247*Z-.085*Y,p+.094*X-.274*Z-.07*Y,p-.274*Z-.07*Y],r,10,c)
        if j==2:
            for t in ts(9):
                turn(G,p+.109*X-.113*Z-.063*Y+(-.076*Z-.027*Y)*t,unit(-Z-.36*Y),[(0,.016),(.004,.016)],8)

def solar():
    slope=.184
    v=unit(-Z+slope*Y); n=np.cross(X,v)
    def point(x,d):return X*x+Y*.343+v*d
    for h in [-.62,.62]:
        p=point(0,h)-.073*n
        rail(A,p-1.71*X,p+1.71*X,.063,.052,side=n,end=.009)
        for x in [-1.41,0,1.41]:
            q=x*X+Z*p[2]
            rail(G,q,q+.012*Y,.212,.192,bevel=.023,end=.003)
            rail(A,q+.018*Y-.071*Z,q+.018*Y+.071*Z,.097,.012)
            rail(A,q+.038*Z+.018*Y,p+x*X+.038*Z,.087,.014)
            bolt(q-.04*Z+.024*Y,Y,.014,stud=True)
            bolt(p+x*X+.045*Z,Z,.012)
        for x in [-1.686,0,1.686]:
            a=point(x,h)
            rail(A,a-.043*n,a+.022*n,.021,.05)
            rail(A,a-.039*X+.022*n,a+.039*X+.022*n,.066,.012,side=v)
            bolt(a+.028*n,n,.011)
    for x in [-.851,.851]:
        p=point(x,0)
        rail(U,p-.039*n,p-.002*n,1.626,1.846,side=X)
        grid(P,[[p+a*.814*X+b*.923*v for a in [-1,1]] for b in [-1,1]])
        for s in [-1,1]:
            q=p+.821*X*s-.013*n
            rail(A,q-.947*v,q+.947*v,.022,.048,end=.008,side=X)
            q=p+.934*v*s-.013*n
            rail(A,q-.811*X,q+.811*X,.023,.048,end=.008,side=v)
            a=p+.746*X*s-.049*n
            rail(U,a-.117*v,a+.117*v,.13,.032,side=X)
            pipe(U,[a,a-.066*n,a-.142*n-.16*v,a-.155*n-.301*v,a-.093*n-.54*v,a-.063*n-.619*v],.009,8)
    o=point(.364,.619)-.143*n
    rail(G,o-.184*X,o+.184*X,.23,.082,side=v,end=.016)
    for sign in [-1,1]:bolt(o+sign*.165*X-.042*n,-n,.009)
    for j in range(14):
        a=o+(.021*j-.135)*X-.049*n
        rail(A,a-.098*v,a+.098*v,.008,.023)
    pipe(G,[o+.171*X,o+.923*X,o+.971*X-.033*Z,o+.996*X-.09*Z,o+.996*X-.188*Z-.088*Y],.018,12)

def waste():
    for s in [-1,1]:
        p=.333*s*X
        c='205bad' if s==1 else '363738'
        for sign in [-1,1]:
            q=p+.264*sign*X
            rail(K,q-.296*Z+.012*Y,q+.296*Z+.012*Y,.098,.024,end=.005)
            for z in [-.243,.243]:bolt(q+z*Z+.024*Y,Y,.014,stud=True)
            rail(K,q+.024*Y,q+.925*Y,.05,.052)
        turn(U,p,Y,[(.07,.245),(.736,.27),(.758,.268),(.758,.251),(.712,.245),(.117,.236)],28)
        for y in [.102,.689,.754]:
            turn(K,p,Y,[(y-.023,.289),(y+.021,.289),(y+.025,.278),(y+.025,.256)],32,caps=False)
        for a in arc(24):
            q=p+.268*radial(a)
            rail(R,q+.057*Y,q+.728*Y,.061,.029,random.choice(['ae744a','8c5839','b47a51','9d6241']),.004,side=radial(a+pi/2))
            turn(K,q+.015*radial(a)+.652*Y,radial(a),[(0,.005),(.002,.004)],6)
        # Folded octagonal hood, raised rolled opening on the blue side.
        rows=[]
        for h,r in [(.916,.324),(.956,.324),(.975,.303),(1.034,.174),(1.04,.141),(1.04,.094 if s>0 else .138),(.995,.091 if s>0 else .138)]:
            rows.append([p+r*radial(a)+Y*(h-.166*r*sin(a)) for a in arc(32)])
        loft(M,[row[::-1] for row in rows],c,caps=False)
        if s==1:
            # Enamel plaque with three folded recycling arrows.
            center=p+.467*Y+.293*Z
            rail(M,center-.092*Y,center+.092*Y,.182,.008,c,end=.006)
            for a in arc(3):
                tip=Y*cos(a)+X*sin(a)
                side=X*cos(a)-Y*sin(a)
                q=center+tip*.04+.0045*Z
                grid(M,[[q+side*t+tip*k for k in [-.011,.011]] for t in [-.047,.021]],'fffeeb')
                grid(M,[[q+side*t+tip*k*r for k in [-1,1]] for t,r in [(.018,.025),(.046,.001)]],'fffeeb')
            for sign in [-1,1]:bolt(center+.074*X*sign+.004*Z,Z,.006)
            # Recessed guide throat behind the bottle opening.
            turn(K,p,Y,[(.772,.117),(.97,.084),(1.013,.09)],28,caps=False)
        for a in [0,pi]:
            d=radial(a)
            rail(K,p+.235*d+.741*Y,p+.272*d+.954*Y,.061,.042,side=Z)
            bolt(p+.29*d+.94*Y,d,.013)

def cafe():
    turn(I,0*Y,Y,[(0,.254),(.018,.265),(.039,.239),(.059,.126),(.087,.063),(.163,.043)],32)
    for a in arc(4):bolt(.204*radial(a)+.046*Y,Y,.014)
    turn(A,0*Y,Y,[(.116,.026),(2.399,.026),(2.43,.017)])
    for y in [1.144,1.826,2.268]:
        turn(G,Y*y,Y,[(-.041,.034),(-.033,.046),(.034,.046),(.045,.032)],12)
    pipe(S,[1.144*Y,1.144*Y+.076*X,1.039*Y+.076*X,1.039*Y+.133*X],.008,8)
    turn(W,1.039*Y+.118*X,X,[(0,.015),(.054,.014),(.061,.01)],8)
    for j in range(-6,7):
        p=.749*Y+j*.082*X
        l=sqrt(.552**2-(abs(j)*.082+.027)**2)
        for s in [-1,1]:
            rail(R,p+(.05 if j==0 else .001)*Z*s,p+l*Z*s,.077,.037,end=.005)
    for a in arc(4):
        d=radial(a+.17);u=radial(a+.17+pi/2)
        pipe(K,[.32*d+.014*Y,.225*d+.114*Y,.156*d+.61*Y,.193*d+.685*Y,.405*d+.728*Y],.019,8)
        rail(K,.109*d+.712*Y,.49*d+.712*Y,.035,.046,side=u)
        o=.897*d
        for s in [-1,1]:
            p=o+s*.185*u
            pipe(K,[p-.212*d+.002*Y,p-.174*d+.363*Y,p-.171*d+.416*Y,p+.169*d+.416*Y,p+.183*d+.381*Y,p+.211*d+.002*Y],.015,8)
            pipe(K,[p+.143*d+.374*Y,p+.194*d+.506*Y,p+.248*d+.844*Y],.014,8)
            for heel in [-.212,.211]:
                turn(U,p+heel*d,Y,[(0,.019),(.021,.018)],5)
            for h in [.608,.788]:bolt(p+d*(.195+.16*(h-.506))+Y*h,s*u,.008)
        for j in range(6):
            p=o+(j-2.5)*.067*d+(.443+.00022*(j-2.5)**2)*Y
            rail(W,p-.219*u,p+.219*u,.061,.026,side=d)
        for j in range(4):
            p=o+(.175+.011*j)*d+(.606+.064*j)*Y
            rail(R,p-.217*u,p+.217*u,.058,.026,side=Y)
    for j,a in enumerate(arc(8)):
        d,e=radial(a),radial(a+pi/4)
        def cloth(t,s,cap=False):
            r=.336*t if cap else .208+1.098*t
            drop=.091*t if cap else .388*t
            return (d*(1-s)+e*s)*r+Y*((2.427 if cap else 2.278)-drop-.052*r*sin(s*pi)*(.68+.32*t)-.025*sin(t*pi))
        for cap in [True,False]:
            rows=[[cloth(t,s,cap) for s in ts(9)] for t in ts(4 if cap else 7)]
            if not cap:
                rows.extend([[p-Y*(.023+h+.014*sin(5*pi*s)) for p,s in zip(rows[-1],ts(9))] for h in [0,.089]])
            grid(F,rows,'feefd2' if j%2==0 else '253f62')
            pipe(F,[row[0] for row in rows],.004,4,'f2dfb4',caps=False)
        pipe(R,[.025*d+2.293*Y]+[cloth(t,0)-.014*Y for t in ts(5)],.014,6)
        rail(R,1.823*Y+.028*d,cloth(.429,0)-.026*Y,.025,.024)
        rail(R,2.406*Y+.017*d,cloth(1,0,True)-.018*Y,.019,.019)
    turn(B,2.386*Y,Y,[(0,.027),(.031,.036),(.054,.024),(.067,.007)],12)





