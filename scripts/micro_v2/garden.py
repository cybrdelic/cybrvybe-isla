"""Clump architecture and individual leaf, peduncle and floral profiles."""
from .shop import *

def blade(m,o,d,h,l,b,w,c,n=7,k=4,shape=.75,curl=.0,fold=.24,ruffle=0,split=False):
    # d is radial. h is tip elevation, b is arch above the base-tip chord.
    side=np.cross(d,Y)
    rows=[];cols=[];path=[]
    for i,t in enumerate(ts(n)):
        p=o+d*l*t+Y*(h*t+4*b*t*(1-t))+side*curl*t*t
        path.append(p)
        normal=unit(l*Y-(h+4*b*(1-2*t))*d)
        width=w*(.023+sin(pi*t)**shape)*(1.3-.67*t if shape>.8 else 1)
        row=[];color=[]
        for j,z in enumerate(np.linspace(-1,1,k+1)):
            tear=split and ((i==4 and z<0) or (i==n-3 and z>0))
            edge=abs(z)**3
            offset=fold*abs(z)+.21*z*sin(5*t)+edge*ruffle*sin(29*t+z)
            v=p+width*(side*z*(1-.87*tear*edge)+normal*offset)
            if m.endswith('Macrocystis'):
                v[1]=max(.002,v[1]+.008*sin(17*t)*edge)
                v+=side*z*width*.079*(-1)**i
            row.append(v)
            color.append(rgb(c)*(.62+.42*t+.16*abs(z)+.19*(z==0)))
        rows.append(row);cols.append(color)
    grid(m,rows,cols)
    return V(path)

def flesh(o,d,h,l,b,w,c,mat=leaf+'Rosette',n=8):
    side=np.cross(d,Y)
    rings=[]
    for t in ts(n):
        p=o+Y*(h*t+b*4*t*(1-t))+l*t*d+side*.17*w*sin(t*pi)
        norm=unit(l*Y-(h+4*b*(1-2*t))*d)
        size=w*(.025+.27*(1-t)+sin(pi*t**1.28)**.76)
        rings.append([p+size*(side*x+norm*(z+.24*abs(x))) for x,z in
            [(-1,0),(-.68,.165),(0,.08),(.68,.165),(1,0),(.79,-.19),(0,-.32),(-.79,-.19)]])
    loft(mat,rings,c)

def paradise():
    for i in range(17):
        a=i*2.4; d=radial(a);u=i/16
        c=random.choice(['367769','337261','528659','417866'])
        foot=d*.078
        reach=.32-.21*u
        p=d*reach+Y*(.34+.57*u+ran(-.07,.04))
        pipe(stem+'Petioles',[foot,foot+.31*p,p-.19*(p-foot),p],[.015,.011,.009,.006],9,'829653',aspect=.79,side=d)
        path=blade(leaf+'Paddle',p,d,.30*u-.115+.087,.29-.15*u,.109,.098,c,16,8,.62,ran(-.1,.1),.26,.086,i%3!=0)
        pipe(stem+'Rib',path[::2],np.linspace(.005,.0008,9),5,'b9c584')
    for i in range(6):
        d=radial(1.15+i*2.4)
        p=Y*(.85+.047*i)+d*(.265 if i%2==0 else .13)
        pipe(stem+'Petioles',[.042*d,p*.55-.05*d,p],[.011,.009,.006],6,'95aa5e')
        flesh(p-.043*d,d,.023,.228,-.006,.029,'a94332',bloom+'Spathe',7)
        blade(leaf+'Bract',p-.039*d,d,.012,.22,-.018,.035,'7d883d',8,4,.82,fold=.46)
        for j in range(4):
            blade(petal+'Sepal',p+d*(.012+.013*j),radial(1.15+i*2.4+.18*(j-2)),.147-.013*j,
                  -.06+.053*j,.014,.017,['ff7910','ff900e','ffad0b','ff6207'][j],8,4,1,.018*(-1)**j,.54)
        for j in range(2):
            flesh(p+.032*d,d,.048+j*.03,.133-.034*j,.007,.011,'3630ec' if j else '3321ab',petal+'Tongue',4)

def agave():
    turn(W,Y*0,Y,[(0,.084),(.09,.118),(.24,.081)],13)
    for i in range(38):
        t=max(0,(i-6)/31)
        d=radial(i*2.399963)
        if i<6:
            flesh(.115*Y,d,-.07,ran(.31,.46),.013,.054,'9a7141',leaf+'Dry',6)
        else:
            flesh(Y*(.157+.14*t),d,-.073+.51*t,(.62-.55*t*t)*ran(.94,1.06),.14-.10*t,
                  .09-.036*t,random.choice(['80ac8a','74a688','90b397','72a198','699881']),n=9)
    for a in [.52,2.59,4.9]:
        o=radial(a)*.515
        pipe(stem+'Cork',[o,o+.083*Y],[.031,.022],8,'85613d')
        for i in range(16):
            t=i/16
            flesh(o+Y*(.079+.036*t),radial(i*2.4),.025+.106*t,.142-.109*t,.006,.034,
                random.choice(['99ae49','b7be56','84933c']),leaf+'Pup',4)

def lavender():
    for i in range(12):
        d=radial(i*2.4)
        root=d*.04
        p=d*ran(.119,.206)+ran(.085,.155)*Y
        pipe(W,[root,root*.65+p*.35+.015*radial(i),root*.22+p*.78+.014*radial(i*7),p],[.018,.014,.011,.008],5)
        for j in range(4):
            a=i*2.4+(j-1.6)*.39
            u=radial(a)
            q=u*ran(.244,.445)+ran(.27,.39)*Y if j!=0 else .55*p+.355*Y
            top=q+Y*ran(.089,.156)+u*ran(.018,.062)
            pipe(stem+'Sage',[p,q,top+.096*Y],[.005,.003,.0014],4,'899957',caps=False)
            for k in range(13):
                r=p+(q-p)*(.02+k*.081)
                blade(leaf+'Silver',r,radial(k*2.4+a),ran(.013,.06),ran(.063,.106),.013,.011,
                    random.choice(['869957','739062','9ba776']),2,2,.72,fold=.62)
            for k in range(5):
                t=k/5
                # Evaluate on the leaning stalk so every whorl touches its axis.
                end=top+.096*Y
                v=end-(end-q)*(.096*(1-t)/(end[1]-q[1]))
                for j2 in range(3):
                    fl=radial(a+k*1.37+j2*tau/3)
                    blade(bloom+'Lavandula',v,fl,.022,.015-.009*t,.003,.01,
                        random.choice(['6334a1','9956d6','a570ef','753fb9']),2,2,fold=.8)

def cattails():
    for i in range(19):
        o=scatter(Y*0,.41); d=radial(i*2.4)
        a=unit(Y+d*ran(.02,.19))
        h=ran(.89,1.25)
        pipe(stem+'Tule',[o,o+h*a,o+(h+.26)*a],[.007,.004,.0013],6,'939347')
        r=ran(.011,.016)
        turn(bloom+'Typha',o+h*a,a,[(0,.006),(.013,r),(.16,r),(.178,.008),(.18,.004)],9,random.choice(['693d24','502e1e','60331c']))
        turn(bloom+'Pollen',o+(h+.187)*a,a,[(0,.0028),(.046,.003),(.071,.0009)],5,'a57945')
        for j in range(4):
            dry=random.random()<.23
            blade(grass+'Reeds',o,radial(i+j*1.57),ran(.19,.55) if dry else ran(.57,1.32),
                ran(.11,.35),ran(.06,.275),ran(.011,.023),
                random.choice(['cc9c4d','c89a52','ac7c3c'] if dry else ['749534','72903d','597929','8eaa40']),
                12,3,1.03,ran(-.09,.09),.38)

def gumnut(o,d):
    turn(W,o,d,[(0,.003),(.007,.011),(.015,.012),(.018,.008),(.018,.006),(.011,.003)],6,'87644a',caps=False)

def litter():
    for i in range(92):
        o=V([ran(-.652,.652),0,ran(-.366,.366)])
        d=radial(ran(0,tau))
        h=ran(.002,.031)
        blade(leaf+'Gum',o,d,h,ran(.087,.218),ran(.004,.024),ran(.009,.022),
              random.choice(['b8854d','806534','985234','d8ba7e','aea28c','868049']),
              9,2,.77,ran(-.109,.109),.52,.28)
    for j in range(12):
        o=V([ran(-.58,.58),.004,ran(-.3,.3)])
        d=radial(j*2.4)
        p=o+d*.13+Y*ran(.012,.033)
        pipe(W,[o,p-.08*d+.01*Y,p,p+d*.085-.012*Y],[.005,.0038,.0028,.0016],5,'785035')
        for i in range(2):
            a=unit(Y+radial(i*3+j))
            gumnut(p+.011*a,a)
            pipe(W,[p,p+.012*a],.0017,4)

def wrack():
    def wood(path,width,n):
        rings=[]
        for i,(o,s) in enumerate(zip(path,width)):
            u,v=axes(np.gradient(path,axis=0)[i],Y)
            rings.append([o+s*(u*cos(a)+v*sin(a))*(1+.14*sin(5*a+i*.27)+.072*cos(11*a)+ran(-.06,.06))
                +X*(ran(-.069,.07) if i in (0,len(path)-1) else 0) for a in arc(n)])
        for row in rings:
            for p in row:p[1]=max(0,p[1])
        loft(W,rings,'cab29a')
        for j in range(1,n,4):
            pipe(W,[o+.95*(r[j]-o) for o,r in zip(path,rings)],.004,4,'8f7460')
    wood([V([2*t-1,.124+.037*cos(t*9),-.12+.079*sin(9*t)]) for t in ts(19)],
         [.111+.045*sin(t*5)+.017*cos(t*13) for t in ts(19)],32)
    wood([V([-.57+t*.39,.134+.135*t,-.103-.33*t+.05*sin(t*7)]) for t in ts(7)],np.linspace(.094,.04,8),12)
    for i in range(7):
        o=V([[-.92,-.74,-.33,.13,.45,.73,.809][i],0,ran(.205,.437)])
        r=ran(.043,.105)
        turn(C,o,Y,[(t*r,s*r) for t,s in [(0,.46),(.13,.83),(.39,1),(.66,.91),(.81,.59),(.86,.21)]],10,
            random.choice(['736454','554f49','c49e7b','8f8677']))
    for j in range(3):
        path=[]
        for t in ts(18):
            x=-.81+1.41*t+.096*j
            z=.172+.231*sin(9*t+j*1.6)
            distance=z+.12-.079*sin(9*(x+1)/2)
            height=.124+.037*cos(4.5*(x+1))+.111+.045*sin((x+1)*2.5)+.017*cos((x+1)*6.5)
            path.append(V([x,.008+height*np.exp(-(distance/.18)**2),z]))
        pipe(H,path,.006,6)
        for i in range(1,18,2):
            p=path[i]
            a=ran(.1,3.04)
            d=radial(a)
            pipe(H,[p+d*t+.014*Y*sin(pi*t/.057) for t in [0,.013,.035,.057]],[.003,.011,.013,.004],7,'a38423')
            blade(leaf+'Macrocystis',p+d*.057,d,.006-p[1],ran(.17,.316),ran(-.008,.022),.043,
                 random.choice(['85721c','967219','67561d']),15,3,.6,ran(-.08,.08),.18,.49)





