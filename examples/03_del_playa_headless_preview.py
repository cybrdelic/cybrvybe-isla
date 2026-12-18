"""Example 03 — Del Playa / Isla Vista Headless RT Preview (or Live Studio Launch).

Captures a 960x540 Vulkan 1.3 path-traced frame of Del Playa (`--scene isla-vista
--cam-preset 0`) into `examples/out/03_del_playa_preview.png`, or launches the live
interactive `cybrvybe_studio.exe` window when `--interactive` is passed.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = Path(__file__).resolve().parent / "out"


def _find_exe(name: str) -> Path:
    for cand in (
        REPO_ROOT / "build-fast" / name,
        REPO_ROOT / "build" / "Release" / name,
        REPO_ROOT / "build" / name,
    ):
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"{name} not found under build-fast/ or build/")


def main() -> int:
    ap = argparse.ArgumentParser(description="CYBRVYBE Isla Example 03: Del Playa RT Preview")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--interactive", action="store_true", help="Launch live interactive Isla Vista Studio")
    ap.add_argument("--show", action="store_true", help="Open rendered preview PNG")
    args = ap.parse_args()

    t0 = time.perf_counter()
    if args.interactive:
        studio = _find_exe("cybrvybe_studio.exe")
        print(f"[LAUNCH] Interactive Isla Vista Studio: {studio}")
        return subprocess.call([str(studio), "--scene", "isla-vista"], cwd=str(studio.parent))

    exe = _find_exe("cybrvybe_isla.exe")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_png = args.out_dir / "03_del_playa_preview.png"
    if out_png.is_file():
        out_png.unlink()

    cmd = [
        str(exe), "--headless", "--scene", "isla-vista",
        "--cam-preset", "0",
        "--width", "960", "--height", "540", "--samples", "12",
        "--render-frame", str(out_png),
    ]
    proc = subprocess.run(cmd, cwd=str(exe.parent))
    assert proc.returncode == 0 and out_png.is_file() and out_png.stat().st_size > 8192
    print(f"[PASS] 03_del_playa_headless_preview ({time.perf_counter()-t0:.2f}s) -> {out_png}")
    if args.show and sys.platform == "win32":
        os.startfile(str(out_png))  # type: ignore[attr-defined]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
