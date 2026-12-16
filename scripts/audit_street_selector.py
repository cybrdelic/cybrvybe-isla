"""Reproduce selector divergence and inspect installed SPIR-V. No GPU or renderer."""
import json
from pathlib import Path
import struct
from collections import Counter
import numpy as np

base=Path(__file__).resolve().parents[1]
dest=base/'out/gi-audit'
shaders=base/'build-fast/shaders'


def binary(path):
    blob=path.read_bytes()
    words=struct.unpack(f'<{len(blob)//4}I',blob)
    assert words[0]==0x07230203
    cursor=5
    counts=Counter()
    while cursor<len(words):
        n,op=divmod(words[cursor],65536)
        assert n>0
        counts[op]+=1
        cursor+=n
    assert cursor==len(words)
    return dict(file=path.name,words=len(words),reorder=counts[5279]+counts[5280],
                traceRay=counts[4445],rayQueryInit=counts[4473],ballot=counts[339])


def scalar(x,y,i):
    # Independent arbitrary precision implementation with explicit truncation.
    h=54*374761393
    for v in x,y,i:
        r=(h+v*3266489917)%2**32
        h=((r%32768)*131072+r//32768)*668265263%2**32
    for shift,m in [(15,2246822519),(13,3266489917),(16,1)]:
        h=(h^(h//2**shift))*m%2**32
    return h


def selector():
    source=(shaders/'pathtrace_gi_body.glsl').read_text()
    assert 'uSettings.frameIndex, 53u' in source and 'earlyWarm) ? 3u : 7u' in source
    y,x=np.indices((556,742),dtype=np.uint32)
    def mix(h,v):
        k=h+np.multiply(v,3266489917,dtype=np.uint32)
        return ((k<<17)|(k>>15))*np.uint32(668265263)
    seed=mix(mix(np.uint32((54*374761393)%2**32),x),y)
    results={}
    for mask in (7,3):
        rows=[]
        for frame in range(36,100):
            h=mix(seed,np.uint32(frame))
            h=(h^(h>>15))*np.uint32(2246822519)
            h=(h^(h>>13))*np.uint32(3266489917)
            h^=h>>16
            assert int(h[frame,3*frame])==scalar(frame*3,frame,frame)
            record=(h&mask)==0
            values=[float(record.mean())]
            for height,width in ((1,32),(4,8),(8,4)):
                view=record[:556//height*height,:742//width*width]
                tiles=view.reshape(len(view)//height,height,-1,width).sum((1,3))
                values.append(float(((tiles>0)&(tiles<32)).mean()))
            rows.append(values)
        results[str(mask)]={key:np.round(100*fn(rows,axis=0),4).tolist() for key,fn in
                            [('mean',np.mean),('min',np.min),('max',np.max)]}
    return results


if __name__=='__main__':
    dest.mkdir(parents=True,exist_ok=True)
    result={}
    for name in ['pathtrace_gi','pathtrace_spec','gbuffer']:
        paths=list((shaders/'.cache').glob(name+'.rgen.*.spv'))
        if len(paths)!=1:
            raise ValueError(f'Need a unique pipeline binary for {name}, found {len(paths)}')
        result[name]=binary(paths[0])
    result['selector_percent_record_32x1_8x4_4x8']=selector()
    print(result)
    (dest/'selector.json').write_text(json.dumps(result,indent=2))
