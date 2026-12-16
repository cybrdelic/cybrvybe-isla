"""Compile six steady, phase-trimmed engine WAV loops into one vehicle bank.
Input names use the form 900-coast.wav or 3000-load.wav. Trim each file to
whole 720 degree cycles, beginning at the same point in the firing order.
"""
from pathlib import Path
import argparse, math, struct, wave

def cycle(path, rpm):
    with wave.open(str(path), "rb") as src:
        n, rate, channels = src.getnframes(), src.getframerate(), src.getnchannels()
        if src.getsampwidth()!=2 or channels not in (1,2) or n<128 or n>rate*30:
            raise ValueError(f"{path} requires 16 bit mono or stereo PCM, maximum 30 seconds")
        count = round(n*rpm/(120*rate))
        if count<1 or abs(n*rpm/(120*rate)-count)>.04:
            raise ValueError(f"Trim {path} to a whole number of engine cycles")
        raw = struct.unpack(f"<{n*channels}h",src.readframes(n))
    mono=[sum(raw[i:i+channels])/channels for i in range(0,len(raw),channels)]
    avg=sum(mono)/n
    def sample(t):
        i=int(t)
        return mono[i%n]+(mono[(i+1)%n]-mono[i%n])*(t-i)
    values=[sum(sample((j+i/1024)*n/count) for j in range(count))/count-avg for i in range(1024)]
    # Limit harmonics to avoid folding near the top of the engine range.
    spectrum=[]
    for order in range(1,121):
        a=order*math.tau/1024
        spectrum.append((sum(v*math.cos(i*a) for i,v in enumerate(values))/512,
                         sum(v*math.sin(i*a) for i,v in enumerate(values))/512))
    return [sum(c*math.cos(k*i*math.tau/1024)+s*math.sin(k*i*math.tau/1024)
                for k,(c,s) in enumerate(spectrum,1)) for i in range(1024)]

def build(folder, dest):
    bank=[cycle(folder/f"{rpm}-{load}.wav",rpm)
          for rpm in (900,3000,6000) for load in ("coast","load")]
    peak=max(abs(v) for row in bank for v in row)
    if peak<10: raise ValueError("No coherent engine signal")
    data=b"IVA1"+struct.pack("<6144h",*(round(v*27000/peak) for row in bank for v in row))
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(data)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("dest",type=Path)
    args=parser.parse_args()
    build(args.folder,args.dest)
