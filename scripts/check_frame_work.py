"""CPU regression checks and optional fixed-camera visual comparisons. No profiling."""
from pathlib import Path
from subprocess import run, STDOUT
import json, sys, tempfile
from build_play import root, dev


def cpu():
    ninja = (root/'build-fast/build.ninja').read_text()
    target = ninja.split('renderer.cpp.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
    includes = next(l.split(' = ')[1] for l in target.splitlines() if l.startswith('  INCLUDES'))
    with tempfile.TemporaryDirectory(dir=root/'out') as tmp:
        source = root/'scripts/check_frame_work.cpp'
        cmd = f'call "{dev}" >nul && cl /nologo /std:c++20 /O2 /EHsc /DNOMINMAX {includes} "{source}"'
        with (root/'out/frame-work-check.log').open('w') as log:
            run(cmd,cwd=tmp,shell=True,stdout=log,stderr=STDOUT,check=True)
        run([str(Path(tmp)/'check_frame_work.exe')],cwd=tmp,check=True)


def sky_reduction():
    # Independent, double-precision reference for nonnegative radiance and
    # extinction. Six single-precision additions along each reduction path.
    import math, random, struct
    rnd=random.Random(6570)
    def f32(x):
        return struct.unpack('f',struct.pack('f',x))[0]
    def reduce(samples, lanes):
        shared = list(samples) + [float('nan')] * (lanes-64)
        for stride in (32,16,8,4,2,1):
            for i in range(stride):
                shared[i]=f32(shared[i]+shared[i+stride])
        return shared[0]/64
    for scale in (0., .001, 1., 32., 1e4):
        for _ in range(128):
            samples = [f32(scale*rnd.random()) for _ in range(64)]
            mean = math.fsum(samples)/64
            got = reduce(samples,256)
            assert got == reduce(samples,64)
            # 6 x 2^-24 plus margin for the independent computation.
            assert math.isclose(got,mean,rel_tol=4e-7)
            assert abs(math.exp(-got)-math.exp(-mean)) < 2e-7
    print('PASS 640 reductions, matching lane order, radiance and transmission bounds')


def compare(a,b):
    from PIL import Image, ImageChops, ImageStat
    old,new=[json.loads((d/'result.json').read_text()) for d in (a,b)]
    for key in ('host','preset','frames','mode','simulation_step','daylight'):
        assert old.get(key)==new.get(key), key
    assert (old['render_check'],new['render_check'])==('reference','optimized')
    assert not any((p/'profile.txt').exists() for p in (a,b))
    ims=[Image.open(d/'frame.png').convert('RGB') for d in (a,b)]
    assert ims[0].size==ims[1].size
    diff=ImageChops.difference(*ims)
    stat=ImageStat.Stat(diff)
    print(a.name,b.name,'mean abs RGB',stat.mean,'max',stat.extrema)
    # One code value allows a final 8-bit rounding boundary. Escalate any
    # larger deviation for investigation, even with a tiny global mean.
    assert max(high for low,high in stat.extrema)<=1


if __name__=='__main__':
    if len(sys.argv)==1:
        cpu()
        sky_reduction()
    else:
        compare(*map(Path,sys.argv[1:]))
