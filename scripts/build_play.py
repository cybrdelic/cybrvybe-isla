"""Build the small gameplay library away from the active Studio executable."""
import hashlib
import msvcrt
import time
import os
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / 'build-fast/gameplay'
folder.mkdir(parents=True, exist_ok=True)
source = root / 'src/gameplay/live_rules.cpp'
dev = Path('C:/VSBuildTools/VC/Auxiliary/Build/vcvars64.bat')

def fingerprint():
    return hashlib.sha256(source.read_bytes()+source.with_suffix('.hpp').read_bytes()+Path(__file__).read_bytes()).hexdigest()

def compile_module(initial):
    # A Windows indexer can briefly hold a handle to an empty build directory.
    # Cleanup after os.replace must not turn a successful swap into a failure.
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        # Run only the local compiler, with fixed arguments and a private output directory.
        command = f'call "{dev}" >nul && cl /nologo /std:c++20 /O2 /EHsc /MT /LD /DISLA_LIVE_MODULE "{source}" /Fe:isla_play.dll'
        with (folder / 'build.log').open('w') as log:
            subprocess.run(command, shell=True, check=True, cwd=work, stdout=log, stderr=subprocess.STDOUT)
        if fingerprint() != initial:
            return False
        os.replace(work / 'isla_play.dll', folder / 'isla_play.dll')

        return True

def build():
    # The frame watcher and a full publish may race. Only publish a stable pair.
    stamp = folder/'source.sha256'
    with (folder/'compile.lock').open('a+b') as handle:
        deadline = time.monotonic() + 300
        while True:
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(.15)
        for _ in range(6):
            initial = fingerprint()
            if stamp.exists() and stamp.read_text()==initial and (folder/'isla_play.dll').exists():
                return
            if compile_module(initial):
                stamp.write_text(initial)
                return
        raise RuntimeError('Gameplay source is still changing')

if __name__ == '__main__':
    try:
        build()
    except Exception:
        import traceback
        with (folder/'build.log').open('a') as log:
            traceback.print_exc(file=log)
        raise
