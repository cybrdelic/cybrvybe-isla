"""Run the desktop handoff protocol with two isolated, GPU-free test hosts."""
import os
import uuid
from pathlib import Path
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
dev = Path('C:/VSBuildTools/VC/Auxiliary/Build/vcvars64.bat')
deps = Path(os.getenv('AETHER_DEPS_DIR') or Path.home()/'.cache/aether_deps')
with tempfile.TemporaryDirectory(dir=root/'out') as temp:
    work=Path(temp)
    (work/'renders/6570/growth').mkdir(parents=True)
    (work/'build-fast').mkdir()
    (work/'shaders').mkdir()
    paths=[root/'src',deps/'cgltf-src',deps/'glm-src',deps/'vulkan_headers-src/include',
           deps/'volk-src',deps/'vma-src/include',root/'third_party/cybr-motion/include']
    flags=' '.join(f'/I"{p}"' for p in paths)
    exe=work/'build-fast/cybrvybe_studio.exe'
    cmd=(f'call "{dev}" >nul && cl /nologo /std:c++20 /EHsc /MT /DNOMINMAX /DWIN32_LEAN_AND_MEAN '
         f'/DGLM_ENABLE_EXPERIMENTAL {flags} "{root}/scripts/check_handoff.cpp" /Fe:"{exe}"')
    subprocess.run(cmd,cwd=work,shell=True,check=True)
    env=dict(os.environ,IV_TEST_SHADER_PATH=str(work/'shaders'),CYBRVYBE_LIVE_CHECK='1',CYBRVYBE_AGENT_SESSION=uuid.uuid4().hex)
    subprocess.run([exe],env=env,cwd=work,timeout=15,check=True)
    time.sleep(.15)
    assert (work/'restored').read_text()=='OK'
    print('PASS exclusive lease, one-shot upgrade, corrupt view rejection, variant, camera and controls')
