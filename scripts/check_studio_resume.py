"""A real hidden Vulkan window in a separate session, using the full Isla Vista export."""
import os
import sys
import uuid
from pathlib import Path
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"src/scene/isla_vista"))
from studio_queue import reserve,GPU
exe = root / "build-fast/cybrvybe_studio.exe"
env = dict(os.environ, CYBRVYBE_LIVE_CHECK="1", CYBRVYBE_AGENT_SESSION=uuid.uuid4().hex)


def check(folder):
    def command(flag):
        return subprocess.run([exe, flag], cwd=folder, env=env, timeout=10).returncode
    if command("--isla-status") != 3:
        raise RuntimeError("Another isolated Studio test owns this session")
    log = folder / "cybrvybe_engine.log"
    args = [exe, "--scene", "isla-vista", "--realtime", "--dlss", "rr",
            "--width", "960", "--height", "540", "--exit-after-frames", "1500"]
    proc = subprocess.Popen(args, cwd=folder, env=env)

    def wait(text, number=1, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and proc.poll() is None:
            if log.exists():
                data = log.read_text(errors="replace")
                if data.count(text) >= number:
                    return next(x for x in reversed(data.splitlines()) if text in x)
            time.sleep(.005)
        raise TimeoutError(text)

    try:
        print(wait("First interactive frame", timeout=240), flush=True)
        for trial in range(1, 5):
            assert command("--isla-test-park") == 0
            wait("Standby, rendering paused", trial)
            time.sleep(.45)
            t = time.perf_counter()
            subprocess.run(args, cwd=folder, env=env, check=True, timeout=10)
            line = wait("Shortcut request to interactive frame", trial)
            print(round((time.perf_counter()-t)*1000, 1), "ms", line, flush=True)
        assert log.read_text().count("Loaded showcase") == 1
        assert command("--isla-test-park") == 0
        wait("Standby, rendering paused", 5)
        assert command("--isla-upgrade") == 0
        assert proc.wait(timeout=60) == 0
        (root / "out/resume-session.log").write_text(log.read_text())
        print("PASS standby, four resumes, single import and release on upgrade")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    with reserve(root/"build-fast",[GPU]), tempfile.TemporaryDirectory(dir=root / "out") as temp:
        # Empty working directory resolves to the main authored street and
        # keeps the session log separate from the desktop growth view.
        check(Path(temp))
