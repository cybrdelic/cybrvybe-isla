"""Upgrade Isla Vista 2K architectural & palm bark PBR packs using Simulature v0.3.0.

1. Synthesizes native 2048^2 `california_fan_palm` annular fibrous bark via
   `simulature.matter.generate_bark_pbr(...)` and packs it into `maps_v2/palm_bark_2k_{albedo,normal,mr}.png`
   matching the exact glTF ORM (`R=AO, G=Roughness, B=Metallic`) + OpenGL normal convention.
2. Solves a periodic Pacific oceanfront coastal climate field (`coastal_salinity=0.90`)
   via `simulature.climate.solve_climate_fields(...)` and applies salt-spray efflorescence,
   UV bleaching, and marine moisture weathering onto `stucco_2k`, `concrete_broom_2k`,
   `coastal_bark_2k`, and `wood_fence_weathered_2k` (backing up unweathered originals once
   to `maps_v2_pre_v030/` so re-runs are 100% idempotent!).

Usage:
    python scripts/upgrade_coastal_pbr.py [--salinity 0.90]
"""
from __future__ import annotations

import argparse
import math
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

from simulature.climate import ClimateConfig, apply_climate_weathering, solve_climate_fields
from simulature.matter.bark import BarkRecipe, generate_bark_pbr


WEATHER_TARGETS: tuple[tuple[str, float, float], ...] = (
    # (stem, strength, porosity)
    ("stucco_2k",               0.42, 0.58),
    ("concrete_broom_2k",       0.38, 0.52),
    ("coastal_bark_2k",         0.34, 0.68),
    ("wood_fence_weathered_2k", 0.44, 0.72),
)


def _solve_del_playa_climate(size: int = 256, salinity: float = 0.90, seed: int = 6570) -> dict[str, np.ndarray]:
    """Solve periodic Pacific bluff climate fields (WSW ocean spray, salt aerosol, coastal UV)."""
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


def generate_palm_bark_triplet(maps_dir: Path, climate_fields: dict[str, np.ndarray], res: int = 2048) -> None:
    """Synthesize native 2K California Fan Palm bark + light coastal salt weathering into maps_v2/palm_bark_2k_*."""
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="sim_palm_bark_") as tmp:
        tmp_dir = Path(tmp)
        rec = BarkRecipe(
            species="california_fan_palm",
            res=res,
            trunk_circumference_mm=950.0,
            trunk_height_mm=950.0,
            flaking=0.48,
            lichen=0.06,
            seed=6570,
            export_macro_disp=False,
            export_mechanics=False,
        )
        meta = generate_bark_pbr(rec, tmp_dir)

        alb_srgb = np.asarray(Image.open(tmp_dir / "basecolor.png").convert("RGB"), dtype=np.float32) / 255.0
        nrm_u8 = np.asarray(Image.open(tmp_dir / "normalGL.png").convert("RGB"), dtype=np.uint8)
        rgh = np.asarray(Image.open(tmp_dir / "roughness.png").convert("L"), dtype=np.float32) / 255.0
        ao = np.asarray(Image.open(tmp_dir / "ao.png").convert("L"), dtype=np.float32) / 255.0

        alb_lin = np.power(np.clip(alb_srgb, 0.0, 1.0), 2.2)
        w = apply_climate_weathering(alb_lin, rgh, ao, climate_fields, strength=0.32, porosity=0.62)
        w_alb_lin = w["albedo_lin"].detach().cpu().numpy()
        w_rgh = np.clip(w["roughness"].detach().cpu().numpy(), 0.72, 0.98)
        w_ao = np.clip(w["ao"].detach().cpu().numpy(), 0.14, 1.0)

        # Calibrate silvery-tan coastal Washingtonia cortex with baked crevice AO
        w_alb_lin = np.clip(w_alb_lin * (0.62 + 0.38 * w_ao[..., None]), 0.004, 0.88)
        w_alb_u8 = (np.power(w_alb_lin, 1.0 / 2.2) * 255.0).round().astype(np.uint8)

        mr_u8 = np.zeros((res, res, 3), dtype=np.uint8)
        mr_u8[..., 0] = (w_ao * 255.0).round().astype(np.uint8)
        mr_u8[..., 1] = (w_rgh * 255.0).round().astype(np.uint8)
        mr_u8[..., 2] = 0

        Image.fromarray(w_alb_u8, mode="RGB").save(maps_dir / "palm_bark_2k_albedo.png")
        Image.fromarray(nrm_u8, mode="RGB").save(maps_dir / "palm_bark_2k_normal.png")
        Image.fromarray(mr_u8, mode="RGB").save(maps_dir / "palm_bark_2k_mr.png")

    print(
        f"[Isla Coastal PBR] Generated native {res}^2 palm_bark_2k "
        f"(fissure={meta['fissure_fraction']:.3f}) in {time.perf_counter()-t0:.2f}s"
    )


def weather_existing_triplet(
    maps_dir: Path,
    backup_dir: Path,
    stem: str,
    climate_fields: dict[str, np.ndarray],
    *,
    strength: float,
    porosity: float,
) -> None:
    """Apply idempotent GPU coastal salt-spray/UV weathering to a maps_v2 triplet (backing up originals once)."""
    alb_p = maps_dir / f"{stem}_albedo.png"
    nrm_p = maps_dir / f"{stem}_normal.png"
    mr_p = maps_dir / f"{stem}_mr.png"
    if not alb_p.is_file() or not mr_p.is_file():
        print(f"[Isla Coastal PBR] Skipping missing triplet: {stem}")
        return

    backup_dir.mkdir(parents=True, exist_ok=True)
    src_alb = backup_dir / f"{stem}_albedo.png"
    src_nrm = backup_dir / f"{stem}_normal.png"
    src_mr = backup_dir / f"{stem}_mr.png"
    if not src_alb.is_file():
        shutil.copy2(alb_p, src_alb)
    if nrm_p.is_file() and not src_nrm.is_file():
        shutil.copy2(nrm_p, src_nrm)
    if not src_mr.is_file():
        shutil.copy2(mr_p, src_mr)

    alb_srgb = np.asarray(Image.open(src_alb).convert("RGB"), dtype=np.float32) / 255.0
    nrm_in = np.asarray(Image.open(src_nrm).convert("RGB"), dtype=np.float32) / 255.0 if src_nrm.is_file() else None
    mr_src = np.asarray(Image.open(src_mr).convert("RGB"), dtype=np.uint8)
    ao = mr_src[..., 0].astype(np.float32) / 255.0
    rgh = mr_src[..., 1].astype(np.float32) / 255.0
    met_u8 = mr_src[..., 2]

    alb_lin = np.power(np.clip(alb_srgb, 0.0, 1.0), 2.2)
    w = apply_climate_weathering(alb_lin, rgh, ao, climate_fields, strength=strength, porosity=porosity, normal_gl=nrm_in)
    out_alb_lin = np.clip(w["albedo_lin"].detach().cpu().numpy(), 0.004, 0.96)
    out_rgh = np.clip(w["roughness"].detach().cpu().numpy(), 0.35, 0.99)
    out_ao = np.clip(w["ao"].detach().cpu().numpy(), 0.08, 1.0)

    out_alb_u8 = (np.power(out_alb_lin, 1.0 / 2.2) * 255.0).round().astype(np.uint8)
    out_mr_u8 = np.stack(
        [
            (out_ao * 255.0).round().astype(np.uint8),
            (out_rgh * 255.0).round().astype(np.uint8),
            met_u8,
        ],
        axis=-1,
    )
    Image.fromarray(out_alb_u8, mode="RGB").save(alb_p)
    if nrm_in is not None and "normal_gl" in w:
        out_nrm_u8 = (np.clip(w["normal_gl"].detach().cpu().numpy(), 0.0, 1.0) * 255.0).round().astype(np.uint8)
        Image.fromarray(out_nrm_u8, mode="RGB").save(nrm_p)
    Image.fromarray(out_mr_u8, mode="RGB").save(mr_p)
    print(
        f"[Isla Coastal PBR] Weathered {stem} "
        f"(salt_mean={float(w['salt_mask'].mean()):.3f}, wet_mean={float(w['wet_mask'].mean()):.3f})"
    )


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description="Upgrade Isla Vista maps_v2 with Simulature v0.3.0 palm bark & coastal weathering")
    ap.add_argument("--maps-dir", type=Path, default=repo_root / "assets" / "isla_vista" / "maps_v2")
    ap.add_argument("--salinity", type=float, default=0.90)
    ap.add_argument("--res", type=int, default=2048)
    args = ap.parse_args()

    maps_dir = args.maps_dir.resolve()
    backup_dir = maps_dir.parent / "maps_v2_pre_v030"
    t0 = time.perf_counter()
    climate = _solve_del_playa_climate(size=256, salinity=args.salinity)
    generate_palm_bark_triplet(maps_dir, climate, res=args.res)
    for stem, strength, porosity in WEATHER_TARGETS:
        weather_existing_triplet(maps_dir, backup_dir, stem, climate, strength=strength, porosity=porosity)
    print(f"[Isla Coastal PBR] Complete in {time.perf_counter()-t0:.2f}s -> {maps_dir}")


if __name__ == "__main__":
    main()
