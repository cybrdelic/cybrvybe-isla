"""Build a CPU-only release check in out/. Never links Studio or opens a window."""
from pathlib import Path
import os
import struct
import subprocess as sp
import sys

root=Path(__file__).resolve().parents[1]
folder=root/'out'/'collision-cache-check'
folder.mkdir(exist_ok=True,parents=True)
rule=(root/'build-fast/build.ninja').read_text().split('physics.cpp.obj: CXX_COMPILER',1)[1].split('\n\n')[0]
flags=' '.join(l.split(' = ')[1] for l in rule.splitlines() if l.startswith(('  DEFINES','  INCLUDES')))
dev=r'call C:\VSBuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64 >nul'
common=f'{dev} && cl /nologo /EHsc /O2 /std:c++20 /DNDEBUG /MD /bigobj {flags}'
with (folder/'build.log').open('w') as log:
    def build(cmd):
        sp.run(common+' '+cmd,cwd=folder,shell=True,check=True,stdout=log,stderr=sp.STDOUT)
    build(f'/c "{root}/src/physics/physics.cpp"')
    if '--compile-only' in sys.argv:
        sys.exit()
    build(f'"{root}/scripts/check_collision_cache.cpp"')
cache=Path(os.environ['USERPROFILE'])/'AppData/Local/Temp/aether_bvh'
args=[]
for path in cache.glob('*.bvh'):
    if path.stat().st_size<8_000_000:
        continue
    with path.open('rb') as f:
        h=f.read(24)
    if len(h)==24 and struct.unpack('<8sQII',h)[2]==2360004:
        args=[path]
        break
sp.run([folder/'check_collision_cache.exe',*args],cwd=folder,check=True)
