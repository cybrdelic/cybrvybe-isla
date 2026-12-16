"""Exercise Studio's real ImGui drawing and input code without opening a GPU window.

Run after publishing the Windows build-fast target. Use its exact object files
and defines so the check cannot rebuild or replace the interactive Studio.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from build_play import dev, root

sys.path.insert(0, str(root / "src/scene/isla_vista"))
from publish_studio import BUILD, exclusive


def run(source="check_studio_ui.cpp", cwd=root, *, camera_only=False):
    with tempfile.TemporaryDirectory(dir=root / "out", ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        with exclusive(BUILD / "publish-studio.lock"):
            graph = (BUILD / "build.ninja").read_text()
            # The existing console check exposes the same native dependencies.
            unit = graph.split("check_walk.cpp.obj: ", 1)[1].split("\n\n", 1)[0]
            flags = re.findall(r"^  (?:DEFINES|FLAGS|INCLUDES) = (.*)$", unit, re.M)
            rule = graph.split("build check_walk.exe: ", 1)[1].split("\n\n", 1)[0]
            objs = rule.split(" | ", 1)[0].split()[1:-1]
            libs = rule.split("  LINK_LIBRARIES = ", 1)[1].splitlines()[0]
            if len(flags) != 3 or not any(x.endswith("ui.cpp.obj") for x in objs):
                raise RuntimeError("Expected build-fast with the check_walk target")
            if camera_only:
                objs = [x for x in objs if x.endswith(("cmake_pch.cxx.obj", "log.cpp.obj", "camera.cpp.obj"))]
                libs = "_deps_local/glm-build/glm/glm.lib user32.lib gdi32.lib"
            args = [
                "/nologo", *flags, f'"{root}/scripts/{source}"',
                f'/Fo"{work}/check.obj"', f'/Fe"{work}/check.exe"',
                "/link /incremental:no /subsystem:console", *objs, libs,
            ]
            (work / "options.rsp").write_text("\n".join(args))
            subprocess.run(f'call "{dev}" >nul && cl @"{work}/options.rsp"',
                           shell=True, cwd=BUILD, check=True)
        env = dict(os.environ, PATH=str(BUILD) + os.pathsep + os.environ["PATH"])
        subprocess.run([work / "check.exe"], check=True, cwd=cwd, env=env)


if __name__ == "__main__":
    run()
