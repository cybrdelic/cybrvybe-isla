"""Raw GPU visual & RTX 4060 VRAM/FPS audit for CybrVybe Isla Vista v4 (I4-A + I4-B + I4-C)."""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "build-fast" / "cybrvybe_engine.exe"
OUT = ROOT / "out" / "gpu_audit_v4"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1600, 900

VIEWS = [
    # (slug, env_extra, kino_shot_str, frames)
    ("01_supra_class_a", {"IV_CLASS_A_VEHICLES": "1"},
     "100.2,1.32,34.4,100.2,1.32,34.4,103.8,0.68,32.1,103.8,0.68,32.1,45.0,0,2", 44),
    ("01b_supra_default_opt", {},
     "100.2,1.32,34.4,100.2,1.32,34.4,103.8,0.68,32.1,103.8,0.68,32.1,45.0,0,2", 44),
    ("02_rav4_class_a", {"IV_CLASS_A_VEHICLES": "1"},
     "114.3,1.46,35.4,114.3,1.46,35.4,110.8,0.88,33.0,110.8,0.88,33.0,45.0,0,2", 44),
    ("03_roofs_6570_6574", {"IV_CLASS_A_VEHICLES": "1"},
     "104.5,11.2,36.5,104.5,11.2,36.5,88.0,6.2,16.5,88.0,6.2,16.5,28.0,0,2", 44),
    ("04_roofs_delplaya_aerial", {"IV_CLASS_A_VEHICLES": "1"},
     "128.0,32.0,66.0,128.0,32.0,66.0,152.0,4.0,22.0,152.0,4.0,22.0,22.0,0,2", 44),
    ("05_sea_lookout_stairs", {"IV_CLASS_A_VEHICLES": "1"},
     "28.0,10.0,48.0,28.0,10.0,48.0,20.0,-2.0,78.0,20.0,-2.0,78.0,17.0,0,2", 44),
    ("06_beach_looking_up", {"IV_CLASS_A_VEHICLES": "1"},
     "30.0,-8.65,93.0,30.0,-8.65,93.0,21.0,-4.4,80.5,21.0,-4.4,80.5,17.0,0,2", 44),
    ("07_ucsb_lagoon_storke", {"IV_CLASS_A_VEHICLES": "1"},
     "824.0,72.0,227.0,824.0,72.0,227.0,724.0,10.0,61.0,724.0,10.0,61.0,18.0,0,2", 44),
    ("08_ucsb_storke_plaza", {"IV_CLASS_A_VEHICLES": "1"},
     "756.0,6.0,62.0,756.0,6.0,62.0,722.0,16.0,6.0,722.0,16.0,6.0,22.0,0,2", 44),
    ("09_bench_dry_class_a", {"IV_CLASS_A_VEHICLES": "1"},
     None, 120),
]


def main():
    assert EXE.is_file(), f"Missing {EXE}"
    summary_lines = []
    for slug, extra, kino, nframes in VIEWS:
        env = os.environ.copy()
        for k in (
            "IV_FORCE_STORM", "IV_RESIDUAL_WET", "IV_CLASS_A_VEHICLES", "CYBR_KINO_SHOT",
            "CYBR_VIDEO_SEQ_DIR", "CYBR_TEST_DRIVE", "CYBR_TEST_DRIFT",
        ):
            env.pop(k, None)
        env["CYBRVYBE_AGENT_SESSION"] = f"audit_{slug}"
        env["CYBRVYBE_LIVE_CHECK"] = "1"
        env["CYBRVYBE_CHECK_WALK"] = "1"
        if kino:
            env["CYBR_KINO_SHOT"] = kino
        env.update(extra)

        out_png = OUT / f"{slug}.png"
        cmd = [
            str(EXE),
            "--scene", "isla-vista",
            "--realtime",
            "--dlss", "rr",
            "--width", str(W),
            "--height", str(H),
            "--cam-preset", "32",
            "--isla-avatar",
            "--exit-after-frames", str(nframes),
            "--capture-on-exit", str(out_png),
        ]
        t0 = time.perf_counter()
        res = subprocess.run(cmd, cwd=EXE.parent, env=env, capture_output=True, text=True)
        dt = time.perf_counter() - t0
        combined = res.stdout + "\n" + res.stderr
        (OUT / f"{slug}.log").write_text(combined, encoding="utf-8", errors="ignore")
        # Extract key telemetry lines (VRAM, FPS, ms, East, Coast, Vehicle)
        tel = [
            ln.strip() for ln in combined.splitlines()
            if any(tok in ln for tok in ("FPS", "fps", "VRAM", "MiB", "GiB", "memory", "Budget", "East", "Coast", "vehicle", "Vehicle", "ERROR", "WARN", "avg="))
        ]
        line = f"[{slug}] rc={res.returncode} wall={dt:.1f}s png={'OK' if out_png.is_file() else 'MISSING'}"
        print(line, flush=True)
        for t in tel[-8:]:
            print(f"   {t}", flush=True)
        summary_lines.append(line + "\n" + "\n".join("   " + t for t in tel[-10:]))

    (OUT / "summary.txt").write_text("\n\n".join(summary_lines), encoding="utf-8")
    print(f"=== GPU audit complete -> {OUT} ===")


if __name__ == "__main__":
    main()
