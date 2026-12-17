"""Comprehensive 8-view raw RTX 4060 GPU visual verification of CybrVybe Isla Vista v5:
  - 6570 H-plan cedar roof from Front-Right 3/4, Rear-Left 3/4, and High Top-Down Plan!
  - Sea Lookout Park (100% hero 6570 palms + 100% real 3D Sod tillers grass + zero pole palms)
  - Sandy beach looking up Camino Pescadero stairs
  - UCSB Storke Plaza (ground-level first-block PBR craft, colonnades, glass, planters, bikes, palms, grass)
  - UCSB Campus Lagoon (3/4 elevated view: rocky reed banks, boardwalk, curbed bikeways, campus, foothills)
  - Class-A Supra mirror-smooth check
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "build-fast" / "cybrvybe_engine.exe"
OUT = ROOT / "out" / "gpu_audit_v5"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1600, 900

VIEWS = [
    # 6570 roof from ALL 3 elevated/multi angles! (6570 spans X[77.8..100.9], Z[-8.6..15.6])
    ("01_6570_roof_front_aerial", "109.0,12.2,35.5,109.0,12.2,35.5,89.0,6.6,5.0,89.0,6.6,5.0,28.0,0,2", 44),
    ("02_6570_roof_rear_aerial",  "69.5,12.8,-22.5,69.5,12.8,-22.5,89.5,6.4,3.5,89.5,6.4,3.5,28.0,0,2", 44),
    ("03_6570_roof_top_plan",     "89.3,34.0,8.5,89.3,34.0,8.5,89.3,6.5,3.5,89.3,6.5,3.5,32.0,0,2", 44),
    # Sea Lookout Park: 100% hero 6570 palms + 100% 3D Sod tillers grass + Pacific Ocean!
    ("04_sea_lookout_palms_grass", "28.0,10.0,48.0,28.0,10.0,48.0,20.0,-1.5,76.0,20.0,-1.5,76.0,17.0,0,2", 44),
    # Sandy beach looking up Camino Pescadero stairs
    ("05_beach_stairs_up",         "30.0,-8.65,93.0,30.0,-8.65,93.0,21.0,-4.4,80.5,21.0,-4.4,80.5,17.0,0,2", 44),
    # UCSB Storke Plaza ground-level (eye height ~4.5m -> colonnades, glass, brick, planters, bikes, palms, grass, Tower!)
    ("06_ucsb_storke_plaza_v5",    "772.0,4.8,64.0,772.0,4.8,64.0,722.0,16.0,6.0,722.0,16.0,6.0,20.0,0,2", 44),
    # UCSB Campus Lagoon elevated 3/4 view (rocky reed shoreline, boardwalk, curbed bikeways, Storke Tower, foothills!)
    ("07_ucsb_lagoon_v5",          "790.0,32.0,192.0,790.0,32.0,192.0,722.0,12.0,32.0,722.0,12.0,32.0,22.0,0,2", 44),
    # Class-A Toyota Supra mirror-smooth check
    ("08_supra_class_a_v5",        "98.8,1.35,35.2,98.8,1.35,35.2,103.6,0.72,32.1,103.6,0.72,32.1,32.0,0,2", 44),
]


def main():
    assert EXE.is_file(), f"Missing {EXE}"
    for slug, kino, nframes in VIEWS:
        env = os.environ.copy()
        for k in ("IV_FORCE_STORM", "IV_RESIDUAL_WET", "IV_CLASS_A_VEHICLES", "IV_LOW_POLY_VEHICLES", "CYBR_KINO_SHOT"):
            env.pop(k, None)
        env["CYBRVYBE_AGENT_SESSION"] = f"audit5_{slug}"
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
        fps_lines = [ln.strip() for ln in combined.splitlines() if "FPS" in ln or "Botanical" in ln or "ERROR" in ln]
        tail = " | ".join(fps_lines[-2:]) if fps_lines else ""
        print(f"[{slug}] rc={res.returncode} wall={dt:.1f}s png={'OK' if out_png.is_file() else 'MISSING'} | {tail}", flush=True)


if __name__ == "__main__":
    main()
