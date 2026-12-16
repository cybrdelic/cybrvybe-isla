"""Compile two independent module generations and reject a malformed DLL between them."""
import subprocess
import tempfile
from pathlib import Path
from build_play import root, dev, source

with tempfile.TemporaryDirectory(dir=root/'out') as tmp:
    work=Path(tmp)
    (work/'build-fast/gameplay').mkdir(parents=True)
    for name,arm in [('a',4),('b',5)]:
        (work/f'{name}.cpp').write_text(source.read_text().replace('f.arm = 3.55f;',f'f.arm = {arm}.f;'))
    (work/'bad.dll').write_text('incomplete')
    compile=f'cl /nologo /std:c++20 /EHsc /MT /DNOMINMAX /I"{root}/src" /I"{root}/src/gameplay"'
    commands=[f'call "{dev}" >nul',
              f'{compile} /LD /DISLA_LIVE_MODULE a.cpp /Fe:a.dll',
              f'{compile} /LD /DISLA_LIVE_MODULE b.cpp /Fe:b.dll',
              f'{compile} "{root}/scripts/check_live_play.cpp" "{root}/src/core/log.cpp" /Fe:host.exe',
              'host.exe .']
    subprocess.run(' && '.join(commands),shell=True,cwd=work,check=True)
