"""Fast 4-view raw GPU verification of Isla Vista v4.2 (real instanced block.gltf trees, smooth Santa Ynez foothills, 4-wave ocean, procedural turf)."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "build-fast" / "cybrvybe_engine.exe"
OUT = ROOT / "out" / "gpu_audit_v42"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1600, 900

VIEWS = [
    ("05_sea_lookout_ocean_v42",  "28.0,10.0,48.0,28.0,10.0,48.0,20.0,-2.0,78.0,20.0,-2.0,78.0,17.0,0,2", 44),
    ("07_ucsb_lagoon_storke_v42", "824.0,72.0,227.0,824.0,72.0,227.0,724.0,10.0,61.0,724.0,10.0,61.0,18.0,0,2", 44),
    ("08_ucsb_storke_plaza_v42",  "756.0,6.0,62.0,756.0,6.0,62.0,722.0,16.0,6.0,722.0,16.0,6.0,22.0,0,2", 44),
    ("09_delplaya_supra_roofs",   "104.5,11.2,36.5,104.5,11.2,36.5,88.0,6.2,16.5,88.0,6.2,16.5,28.0,0,2", 44),
]


def main():
    assert EXE.is_file(), f"Missing {EXE}"
    for slug, kino, nframes in VIEWS:
        env = os.environ.copy()
        for k in ("IV_FORCE_STORM", "IV_RESIDUAL_WET", "IV_CLASS_A_VEHICLES", "IV_LOW_POLY_VEHICLES", "CYBR_KINO_SHOT"):
            env.pop(k, None)
        env["CYBRVYBE_AGENT_SESSION"] = f"audit42_{slug}"
        env["CYBRVYBE_LIVE_CHECK"] = "1"
        env["CYBRVYBE_CHECK_WALK"] = "1"
        env["CYBR_KINO_SHOT"] = kino
        out_png = OUT / f"{slug}.png"
        cmd = [
            str(EXE), "--scene", "isla-vista", "--realtime", "--dlss", "rr",
            "--width", str(W), "--height", str(H), "--cam-preset", "32",
            "--isla-avatar", "--exit-after-frames", str(nframes), "--capture-on-exit", str(out_png),
        ]
        t0 = time.perf_counter()
        res = subprocess.run(cmd, cwd=EXE.parent, env=env, capture_output=True, text=True)
        dt = time.perf_counter() - t0
        combined = res.stdout + "\n" + res.stderr
        (OUT / f"{slug}.log").write_text(combined, encoding="utf-8", errors="ignore")
        fps_lines = [ln.strip() for ln in combined.splitlines() if "FPS" in ln or "ERROR" in ln or "WARN" in ln]
        print(f"[{slug}] rc={res.returncode} wall={dt:.1f}s png={'OK' if out_png.is_file() else 'MISSING'} | {fps_lines[-1] if fps_lines else ''}", flush=True)


if __name__ == "__main__":
    main()
