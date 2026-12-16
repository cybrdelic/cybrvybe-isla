"""Upper-floor use is inferred, including the desk hardware and books."""
def study_corner(x,z,y,length,sid,index):
    grain=['Oak','Walnut','Cedar'][(sid+index)%3]
    width=min(2.31,length)
    def board(h,d,w,start=0):
        sweep(grain,lambda t,a,b:(x+start+t,y+h+b,z-a),
              [(.057,0),(d-.008,0),(d,-.008),(d,-.027),(d-.011,-.039),(.057,-.039)],w,caps=True)
    board(.762,.664,width)
    for j in [.067,width-.122]:
        # Bent trestle, splayed around a clear knee space.
        sweep('IV2_DarkBronze',lambda t,d,h:(x+j+t,y+h,z-d),
              [(.074,.723),(.133,.723),(.199,.069),(.537,.069),(.59,.723),(.65,.723),(.586,.003),(.145,.003)],.055,caps=True)
    for j in [.145,width-.166]:
        sweep('IV70 flashing',lambda t,u,v:(x+j+u,y+1.22+t,z-v),
              [(0,.052),(.024,.052),(.024,.076),(.017,.081),(.006,.081),(0,.074)],1.01,caps=True)
        for h in [1.49,2.08]:
            sweep('IV70 flashing',lambda t,d,b:(x+j+t,y+h+b,z-d),
                  [(.081,-.245),(.266,-.059),(.311,-.059),(.311,-.039),(.081,-.039)],.024,caps=True)
    stream=np.random.default_rng(sid*27+index)
    for h in (1.49,2.08):
        board(h,.324,width)
        pos=.204 if h<2 else width*.42
        for i in range(int(stream.integers(4,11))):
            w=stream.uniform(.022,.063);height=stream.uniform(.192,.33);d=stream.uniform(.263,.314)
            if pos+w>width-.2:break
            # Folded cloth spine wraps around the paper block.
            sweep(stream.choice(['Marine blue','Flax','Clay linen','Bay linen','Walnut']),
                  lambda t,u,v:(x+pos+u,y+h+t,z-d+v),
                  [(0,.173),(0,.008),(.006,0),(w-.006,0),(w,.008),(w,.173),(w-.003,.173),(w-.003,.008),(.003,.008),(.003,.173)],height,caps=True)
            sweep('Crema',lambda t,u,v:(x+pos+u,y+h+.003+t,z-d+v),
                  [(.003,.008),(.003,.168),(w-.003,.168),(w-.003,.008)],height-.006,caps=True)
            pos+=w+.002
    # Hardcover notebook with layered fore-edge, resting on the worktop.
    sweep('Marine blue',lambda t,u,v:(x+width*.52+u+.17*t,y+.762+v,z-.55+t),
          [(0,0),(.212,0),(.212,.003),(.006,.003),(.006,.023),(.212,.023),(.212,.026),(0,.026)],.284,caps=True)
    sweep('Crema',lambda t,u,v:(x+width*.52+u+.17*t,y+.762+v,z-.55+t),
          [(.006,.003),(.21,.003),(.21,.023),(.006,.023)],.28,caps=True)

