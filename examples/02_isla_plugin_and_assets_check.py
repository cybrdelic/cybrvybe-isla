"""Example 02 — Isla Vista Plugin Registration, Zero-Copy Asset Links & Engine Self-Test.

Verifies `scripts/sync_assets.py --check` (D:/cybr-assets junctions) and runs
`cybrvybe_isla.exe --self-test`, confirming Isla Vista world catalog registration
and full Vulkan SPIR-V shader compilation.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _find_isla_exe() -> Path:
    for cand in (
        REPO_ROOT / "build-fast" / "cybrvybe_isla.exe",
        REPO_ROOT / "build" / "Release" / "cybrvybe_isla.exe",
        REPO_ROOT / "build" / "cybrvybe_isla.exe",
    ):
        if cand.is_file():
            return cand
    raise FileNotFoundError("cybrvybe_isla.exe not found under build-fast/ or build/")


def main() -> int:
    ap = argparse.ArgumentParser(description="CYBRVYBE Isla Example 02: Plugin & Assets Check")
    ap.add_argument("--pause", action="store_true", help="Wait for Enter before exiting")
    args = ap.parse_args()

    t0 = time.perf_counter()
    print("=== CYBRVYBE Isla Example 02: Asset Junctions & World Plugin Self-Test ===")

    chk = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "sync_assets.py"), "--check"], cwd=str(REPO_ROOT))
    assert chk.returncode == 0, "scripts/sync_assets.py --check failed"

    exe = _find_isla_exe()
    st = subprocess.run([str(exe), "--self-test"], cwd=str(exe.parent))
    assert st.returncode == 0, f"{exe.name} --self-test failed (rc={st.returncode})"

    print(f"[PASS] 02_isla_plugin_and_assets_check | assets OK + self-test PASS ({time.perf_counter()-t0:.2f}s)")
    if args.pause:
        input("\nPress Enter to close...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
