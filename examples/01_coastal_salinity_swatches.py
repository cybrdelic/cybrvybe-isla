"""Example 01 — Non-Destructive Del Playa Coastal Salinity & Fan-Palm PBR Swatches.

Synthesizes 512x512 native `california_fan_palm` bark + California coastal stucco in a
temporary workspace (never modifying live `maps_v2/`), runs `simulature.climate` at
coastal_salinity = 0.00 / 0.50 / 0.90, verifies monotonic salt-spray efflorescence, and
exports a 6-panel comparison contact sheet.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from simulature.climate import ClimateConfig, apply_climate_weathering, solve_climate_fields
from simulature.matter.architectural import gen_stucco_california
from simulature.matter.bark import BarkRecipe, generate_bark_pbr

OUT_DIR = Path(__file__).resolve().parent / "out"


def _solve_pacific_bluff_climate(salinity: float, size: int = 256, seed: int = 6570) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.rfftfreq(size)[None, :]
    f2 = fx * fx + fy * fy
    raw1 = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
    raw2 = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
    g_mac = np.exp(-2.0 * (math.pi ** 2) * (12.0 ** 2) * f2).astype(np.float32)
    g_med = np.exp(-2.0 * (math.pi ** 2) * (3.5 ** 2) * f2).astype(np.float32)
    h = (
        np.fft.irfft2(np.fft.rfft2(raw1) * g_mac, s=(size, size)) * 1.2
        + np.fft.irfft2(np.fft.rfft2(raw2) * g_med, s=(size, size)) * 0.35
    ).astype(np.float32)
    h = (h - h.mean()) / max(float(h.std()), 1e-5) * 0.35
    cfg = ClimateConfig(
        wind_dir_deg=250.0,
        wind_speed_ms=7.8,
        annual_precip_mm=430.0,
        coastal_salinity=salinity,
        mean_temp_c=16.8,
        years=32.0,
        cell_size_m=0.40,
    )
    fields = solve_climate_fields(h, cfg=cfg, canopy_cover=None, runoff_steps=36)
    return {k: v.detach().cpu().numpy().astype(np.float32) for k, v in fields.items()}


def _lin_to_u8(lin: np.ndarray) -> np.ndarray:
    return (np.power(np.clip(lin, 0.0, 1.0), 1.0 / 2.2) * 255.0).round().astype(np.uint8)


def main() -> int:
    ap = argparse.ArgumentParser(description="CYBRVYBE Isla Example 01: Coastal Salinity PBR Swatches")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--show", action="store_true", help="Open generated contact sheet PNG")
    args = ap.parse_args()

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="isla_ex01_") as td:
        tmp = Path(td)
        palm_dir = tmp / "palm"
        generate_bark_pbr(BarkRecipe(species="california_fan_palm", res=512, seed=6570), palm_dir)
        p_alb_lin = np.power(np.asarray(Image.open(palm_dir / "basecolor.png").convert("RGB"), dtype=np.float32) / 255.0, 2.2)
        p_rgh = np.asarray(Image.open(palm_dir / "roughness.png").convert("L"), dtype=np.float32) / 255.0
        p_ao = np.asarray(Image.open(palm_dir / "ao.png").convert("L"), dtype=np.float32) / 255.0

        stucco_dir = tmp / "stucco"
        gen_stucco_california(stucco_dir, res=512, seed=6570)
        s_alb_lin = np.power(np.asarray(Image.open(stucco_dir / "stucco_2k_albedo.png").convert("RGB"), dtype=np.float32) / 255.0, 2.2)
        s_mr = np.asarray(Image.open(stucco_dir / "stucco_2k_mr.png").convert("RGB"), dtype=np.float32) / 255.0
        s_ao, s_rgh = s_mr[..., 0], s_mr[..., 1]

    salinities = (0.0, 0.50, 0.90)
    palm_panels = []
    stucco_panels = []
    salt_means = []

    for sal in salinities:
        fields = _solve_pacific_bluff_climate(sal)
        wp = apply_climate_weathering(p_alb_lin, p_rgh, p_ao, fields, strength=0.65, porosity=0.62)
        ws = apply_climate_weathering(s_alb_lin, s_rgh, s_ao, fields, strength=0.72, porosity=0.58)
        s_mean = float(ws["salt_mask"].mean().item())
        salt_means.append(s_mean)
        palm_panels.append((f"Fan Palm Bark (salinity={sal:.2f}, salt={float(wp['salt_mask'].mean()):.3f})", _lin_to_u8(wp["albedo_lin"].cpu().numpy())))
        stucco_panels.append((f"Del Playa Stucco (salinity={sal:.2f}, salt={s_mean:.3f})", _lin_to_u8(ws["albedo_lin"].cpu().numpy())))

    assert salt_means[0] < 1e-4 and salt_means[0] < salt_means[1] < salt_means[2], f"Non-monotonic salt: {salt_means}"

    panels = palm_panels + stucco_panels
    tw, th, pad, hdr, lbl = 360, 360, 12, 36, 26
    canvas = Image.new("RGB", (pad * 4 + tw * 3, hdr + pad + 2 * (th + lbl + pad)), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad, 10),
        f"CYBRVYBE Isla 01 - Coastal Salinity Sweep (0.00 -> 0.50 -> 0.90 | salt={salt_means[0]:.3f} -> {salt_means[1]:.3f} -> {salt_means[2]:.3f})",
        fill=(235, 240, 246),
    )
    for idx, (title, arr) in enumerate(panels):
        r, c = divmod(idx, 3)
        ox = pad + c * (tw + pad)
        oy = hdr + pad + r * (th + lbl + pad)
        draw.rectangle([ox, oy, ox + tw, oy + lbl - 2], fill=(30, 34, 42))
        draw.text((ox + 8, oy + 5), title, fill=(224, 232, 240))
        im = Image.fromarray(arr, mode="RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canvas.paste(im, (ox, oy + lbl))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_png = args.out_dir / "01_coastal_salinity_swatches.png"
    canvas.save(out_png)
    print(
        f"[PASS] 01_coastal_salinity_swatches | salt_means={[round(x, 4) for x in salt_means]} "
        f"({time.perf_counter()-t0:.2f}s) -> {out_png}"
    )
    if args.show and sys.platform == "win32":
        os.startfile(str(out_png))  # type: ignore[attr-defined]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
