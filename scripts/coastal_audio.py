"""Derive periodic engine orders from the 37 firing pulses in the CC0 loop."""
from pathlib import Path
import wave
import numpy as np
root=Path(__file__).resolve().parents[1]/"assets/audio/engines"
with wave.open(str(root/"source.wav")) as w:
    assert w.getparams()[:4]==(1,2,44100,38106)
    x=np.frombuffer(w.readframes(38106),"<i2").astype(float)
spec=np.fft.rfft(x-x.mean())
pulses=int(np.argmax(abs(spec)))
assert pulses==37
phase=np.angle(spec[pulses])
for name,cyl,pipe,cutoff in [("supra",6,153,4100),("rav4",4,122,3200),("willys",4,93,2550)]:
    bank=[]
    for rpm in (900,3000,6000):
        for load in (0,1):
            orders=np.zeros(513,complex)
            for i in range(1,121):
                # Pick the closest recorded order and remove the common delay.
                k=round(i*pulses/cyl)
                hz=i*rpm/120
                resonance=1+1.6/(1+((hz-pipe)/46)**2)
                air=1+load*1.9*hz/(hz+225)
                orders[i]=spec[k]*np.exp(-1j*i*phase/cyl)*air*resonance/(1+(hz/cutoff)**4)
            row=np.fft.irfft(orders,n=1024)
            bank.append(row/np.std(row)*(.58+.42*load))
    a=np.array(bank)
    assert np.isfinite(a).all() and abs(a.mean(axis=1)).max()<1e-6
    (root/(name+".iva")).write_bytes(b"IVA1"+np.rint(a*28500/abs(a).max()).astype("<i2").tobytes())
    print(name,len(bank),round(float(np.std(a)),3))
