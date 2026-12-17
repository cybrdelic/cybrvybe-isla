"""Individual coastal inflorescences, branching herbs and meadow tillers. SI units."""
from microcraft import *
from random import Random
rng=Random(6570)
rand=rng.uniform
leaf,stem,petal,seed,puff='Flora_Leaf_Lamina','Flora_Leaf_Stem','Flora_Petal_Corolla','Flora_Petal_Pollen','Flora_Petal_Pappus'
green=('294420','92a443'); sage=('213e30','729374'); yellow=('ec8206','ffdf32')
dry=('766329','e5c779');pink=('a41546','ff639b');white=('da9396','fff5d9')
M=Model()
def finish(name):
    global M
    M.export('flora_'+name);M=Model()
def blend(colors,t):
    return rgb(colors[0])*(1-t)+rgb(colors[1])*t
def angles(n):
    return [i*tau/n+rand(-.65,.65)/n for i in range(n)]
def stalk(a,b,r,bow=0*X,n=4,k=4,col=green,part=stem,end=.54):
    steps=np.linspace(0,1,k+1)
    path=[a+(b-a)*t+bow*4*t*(1-t) for t in steps]
    sweep(M,part,path,r*(1-(1-end)*steps),n,[blend(col,t) for t in steps])
    return V(path)
def foil(p,a,l,w,h,arch,col=green,m=leaf,k=5,n=2,axis=Y,style='point',bend=.1):
    u,v,z=frame(axis);d=u*cos(a)+v*sin(a);s=np.cross(z,d)
    rows=[];colors=[];tilt=rand(-.42,.42);phase=rand(0,tau);light=rand(.78,1)
    for i,t in enumerate(np.linspace(0,1,k+1)):
        width=.055+.95*sin(pi*t)**.72
        if style=='cup':width=.06+sin(t*1.84)*.97
        if style=='ray':width=.08+sin(t*2.77)**.7
        if style=='grass':width=(1-t**1.52)*.96+.017
        if style=='lobe':width*=1 if i%2 else .55
        if style=='spoon':width=.06+sin(t**1.52*pi)**.56
        row=[];c=[]
        for b in np.linspace(-1,1,n+1):
            span=b*w*width
            fall=.49*w*abs(b)*width
            reach=l*t
            if style=='cup':
                reach=l*(1-(1-t)**1.62)-b*b*w*width*.35
                fall=w*(b*b*.08+.062*sin(b*9+phase)*t**2+.09*b)
            if style=='lobe':reach-=abs(span)*(.34 if i%2 else .06)
            if style=='grass':fall*=.68
            if style=='ray':fall*=.48
            row.append(p+d*reach+s*(span+l*bend*t*t)+z*(h*t+arch*4*t*(1-t)+fall+tilt*span*t))
            c.append(blend(col,t)*light*(1-.17*abs(b)))
        rows.append(row);colors.append(c)
    M.grid(m,rows,colors,flip=True)
def bloom(p,r,count,col,levels=1,k=3,axis=Y):
    for j in range(levels):
        for a in angles(count):
            foil(p+axis*r*.04*j,a+1.4*j,rand(.88,1.08)*r*(1-.23*j),r*2.85/count,r*rand(.06,.4)+r*.18*j,
                 r*rand(.01,.21),col,petal,k,1,axis,'ray',rand(-.13,.13))
def pollen(p,r,count,axis=Y):
    u,v,z=frame(axis)
    for a in angles(count):
        d=u*cos(a)+v*sin(a)
        stalk(p+d*r*.18,p+d*r*.8+z*r*rand(.86,1.36),r*.17,d*r*.14,3,2,yellow,seed,1.38)
def poppy():
    for j,a in enumerate(angles(7)):
        b=radial(a);o=b*.028;p=b*rand(.064,.117)+Y*rand(.195,.34)
        line=stalk(o,p,.0024,radial(a+1.4)*.021,6,7,sage)
        for i in range(1,5):
            d=radial(a+i*2.4);start=line[i]
            twig=stalk(start,start+.056*d+Y*.031,.0012,.011*Y,4,4,sage)
            for h in range(1,5):
                for sign in (-1,1):
                    foil(twig[h],-a-i*2.4+sign*(1.25-.2*h)+pi,.028,.0031,rand(.01,.028),.006,sage,k=3,n=1)
        if j>=5:
            tip=p+.026*b-.014*Y
            stalk(p,tip,.0016,.023*Y,5,6,sage)
            sweep(M,leaf,[tip+t*(.01*b-.038*Y) for t in np.linspace(0,1,5)],[.002,.008,.007,.004,.0004],7,
                  [blend(sage,t) for t in np.linspace(0,1,5)])
            continue
        axis=unit(Y+.44*radial(a+.9))
        stalk(p-.006*Y,p+.001*axis,.0025,0*X,8,2,sage,end=2.25)
        for i in range(4):
            foil(p,a+i*pi/2,.032,.029,rand(.027,.042),-.003,('ffbc0a','ff6810'),petal,6,7,axis,'cup')
        pollen(p,.009,12,axis)
        stalk(p,p+.017*axis,.002,0*X,5,3,('659032','c3d064'),seed)
    finish('california_poppy')
def iceplant():
    for j,a in enumerate(angles(9)):
        direction=radial(a)
        length=rand(.82,1)
        path=[direction*[.488,0,.315]*length*t+radial(a+1.57)*.043*sin(6*t)+Y*(.009+.05*sin(pi*t)+.008*t) for t in np.linspace(0,1,12)]
        sweep(M,stem,path,np.linspace(.008,.004,12),5,[blend(('683823','929334'),t) for t in np.linspace(0,1,12)])
        for i,p in enumerate(path[1:]):
            for sign in (-1,1):
                d=radial(a+sign*(.68+.56*(i%2)))
                v=.081*d+.053*Y
                sweep(M,leaf,[p,p+v*.39+.009*Y,p+v*.83,p+v],[.005,.018,.011,.001],3,
                    [rgb('274524'),rgb('618036'),rgb('979340'),rgb('b3472b')])
        p=path[6+j%5];q=p+direction*.036+Y*.087
        stalk(p,q,.005,k=2)
        bloom(q,.044,14,pink if j%3 else ('ffbb23','fff3bb'),2,3,unit(Y+direction*.34))
        pollen(q,.011,6)
    finish('iceplant_bloom')
def mustard():
    for j,a in enumerate(angles(5)):
        b=radial(a);o=.073*b
        line=stalk(o,b*rand(.12,.21)+Y*rand(.48,.82),.003,radial(a+1.7)*.062,5,9)
        for i in range(6):
            foil(line[i],-a+i*2.4,.118-.009*i,.022,.032,.016,k=10,style='lobe')
        for i in range(5,9):
            d=radial(a+i*2.4)
            arm=stalk(line[i],line[i]+.068*d+.1*Y,.0015,d*.012,k=4)
            for k in (2,3,4):
                p=arm[k];z=unit(Y+radial(k*2)*.7)
                if j==4:
                    for u in angles(6):
                        q=p+.012*radial(u)+Y*rand(.006,.019)
                        stalk(p,q,.0006,n=3,k=1)
                        bloom(q,.0046,5,white,k=2)
                else:
                    bloom(p,.012,4,yellow,k=3,axis=z)
                    stalk(p,p+.004*z,.0014,n=3,k=1,col=yellow,part=seed)
    finish('wild_mustard')
def scape(o,p,r,bow):
    # Continuous hollow stem with annular returns at receptacle and root.
    rows=[];cols=[]
    for t in np.linspace(0,1,4):
        origin=o+(p-o)*t+4*t*(1-t)*bow
        u,v,_=frame(p-o+4*(1-2*t)*bow)
        section=V([u*cos(a)+v*sin(a) for a in np.linspace(0,tau,6)])
        rows.append([origin+r*(1-.31*t)*s*section for s in (1,.69)])
        cols.append(np.tile(blend(green,t),(6,1)))
    outer,inner=V(rows).transpose(1,0,2,3)
    M.grid(stem,outer,cols,True)
    M.grid(stem,inner,V(cols)*.54,True,flip=True)
    for i in (0,-1):
        M.grid(stem,[outer[i],inner[i]],[cols[i],cols[i]*.54],True,flip=i==0)

def dandelion():
    for j in (-1,0,1):
        o=.075*j*X
        for a in angles(9):
            foil(o+.005*Y,a,.062,.013,rand(.005,.018),rand(.004,.014),('1f4415','79a12d'),k=12,style='lobe')
        p=o+Y*rand(.079,.127)+.015*radial(j*2)
        scape(o,p,.002,radial(j*2+1)*.012)
        for a in angles(6):foil(p,a,.009,.003,-.006,.003,k=2,n=1)
        bloom(p,.021,18,yellow,3,3)
        pollen(p,.005,6)
    p=V([.041,.157,.008]);scape(.02*X,p,.0018,-.014*X)
    for j in range(53):
        y=1-(j+.5)*2/53;d=radial(j*2.399963)*np.sqrt(1-y*y)+Y*y
        q=p+d*.019
        stalk(p,q,.00028,n=3,k=1,col=('9e7754','fffadf'),part=puff)
        for a in angles(3):
            foil(q,a,.0049,.00053,.004,.0008,('ded4bc','fffffb'),puff,2,1,d)
    finish('crack_dandelion')
def oat(o,d,h):
    line=stalk(o,o+d*h*.45+Y*h,.00145,-d*h*.085+Y*h*.13,5,9,dry)
    for i in range(4,10):
        b=radial(i*2.4);p=line[i];q=p+.022*b+.004*Y
        stalk(p,q,.00056,.007*Y,3,2,dry)
        sweep(M,seed,[q,q+.005*b-.006*Y,q+.009*b-.019*Y,q+.014*b-.039*Y],[.0007,.003,.001,.00013],4,[blend(dry,t) for t in (0,.3,.7,1)])
def mixed():
    o=-.106*X
    for a in angles(11):foil(o,a,.055,.015,rand(.013,.05),.013,k=6,n=4,style='spoon')
    for j in range(4):
        a=(.19,1.06,2.83,5.28)[j];d=radial(a);line=stalk(.04*X+.001*d,.04*X+d*[.122,0,.05]+.006*Y,.001,.006*Y+radial(a+pi/2)*.012,4,6,('8d3226','ae6547'))
        for p in line[1:]:
            for s in (-1,1):
                foil(p,pi+s*1.3-a,.016,.004,.006,.004,('6b3425','78904c'),k=4,style='spoon')
    for i in range(6):
        o=(.052+.015*i)*X
        p=o+.032*radial(i*2.4)+Y*rand(.034,.063)
        stalk(o,p,.001,k=3)
        for a in angles(3):foil(p,a+i,.016,.009,.006,.004,('21542c','7aac52'),style='spoon',k=4)
        if i in (1,5):
            q=p+.02*Y;stalk(p,q,.0008,k=2)
            for a in angles(19):foil(q,a,.009,.0028,rand(-.003,.013),.004,white,petal,4,1,style='ray')
    for j in range(3):oat(X*(-.047+.027*j),unit(X+.32*Z*(-1)**j),rand(.137,.22))
    finish('crack_weeds_mixed')
def garden():
    for j,a in enumerate(angles(8)):
        d=radial(a);o=d*.064
        path=stalk(o,d*[.26,0,.154]+Y*rand(.14,.28),.004,.066*Y,6,8)
        for i in (3,6,8):
            p=path[i];v=radial(a+i*2.4)
            q=p+.065*v+Y*rand(.026,.065)
            stalk(p,q,.0017,k=2)
            if j<5:
                rows=[];c=[]
                for t in (.014,.46,1):
                    row=[];col=[]
                    for u in np.linspace(0,tau,15):
                        row.append(q+.056*t*(radial(u)*(1+.1*sin(5*u))+.22*v)+Y*t*(.009+.005*sin(7*u)+.014*cos(u+a)))
                        col.append(blend(('94ae55','247043'),t)*(.8+.19*cos(9*u)))
                    rows.append(row);c.append(col)
                M.grid(leaf,rows,c,True)
                p=p+.055*Y;stalk(p-.055*Y,p,.0018,k=3)
                axis=unit(Y+.84*v)
                stalk(p-.019*axis,p,.0009,n=5,k=2,col=yellow,end=5)
                for u in angles(5):
                    foil(p,u+a,.025,.015,.022,.002,('ffca19','f33a0c' if i!=6 else 'ff8011'),petal,4,3,axis,'cup')
                pollen(p,.005,3,axis)
            else:
                foil(q,a,.071,.024,-.016,.016,style='spoon',k=6)
                for u in angles(2):
                    r=q+radial(u)*.033+.017*Y
                    stalk(q,r,.001,k=2)
                    for b in angles(3):foil(r,b+u,.025,.016,rand(.018,.032),.006,('a70d32','f03482'),petal,4,2)
                    stalk(r,r+.022*Y,.0013,n=4,k=2,col=white,part=petal,end=2.1)
    finish('coastal_garden_blooms')
def lawn(drier):
    # Compact ~1k-tri coastal grass clump matched to Coast sward olive-sage palette (zero polka-dot clashing & ~7x faster RT!)
    roots=[]
    grass_mat='Flora_Grass_Lamina'
    while len(roots)<155:
        a=rand(0,tau);r=rand(0,1)**.66
        p=radial(a)*r*(.56+.095*sin(3*a+1.1)+.055*cos(5*a))
        if any(np.linalg.norm(p-q)<.034+.022*r*r for q in roots):continue
        roots.append(p)
        t=(1-r)**.55
        l=rand(.034,.130)*(.44+t)
        h=rand(.055,.155)*(.28+t)
        colors=rng.choice([('2d3417','7f7d3d'),('383a19','8f8846'),('2f3315','78783a')] if drier else
                          [('1c2e12','5d7835'),('223014','6c7e3d'),('263417','647838'),('303619','7b8042')])
        foil(p,rand(0,tau),l,rand(.0055,.0095),h,.28*h,colors,grass_mat,k=3,n=1,style='grass',bend=rand(-.35,.35))
    if drier:
        for j in range(3):oat(roots[j],radial(j*2.4),rand(.21,.31))
    finish('grass_clump_b' if drier else 'grass_clump_feathered')
if __name__=='__main__':
    poppy();iceplant();mustard();dandelion();mixed();garden();lawn(False);lawn(True)




