"""Generate seamless, physically calibrated PBR texture sets for Isla Vista v2
(2K stucco, cedar shakes, white oak planks, built-up gravel roof; 1K porcelain tile,
honed quartz, woven linen/boucle, satin architectural wood millwork).

Outputs to assets/isla_vista/maps_v2/ (never touches block.gltf or maps/ so
block.gltf.authored.aether stays valid and load times stay fast).
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image


REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "assets" / "isla_vista" / "maps_v2"


def tileable_noise(h: int, w: int, gy: int, gx: int, seed: int) -> np.ndarray:
    """Fast tileable bilinear-quintic value noise on a (gy, gx) lattice."""
    rng = np.random.default_rng(seed)
    grid = rng.random((gy, gx), dtype=np.float32)
    ys = (np.arange(h, dtype=np.float32) / h) * gy
    xs = (np.arange(w, dtype=np.float32) / w) * gx
    y0 = np.floor(ys).astype(np.int32) % gy
    x0 = np.floor(xs).astype(np.int32) % gx
    y1 = (y0 + 1) % gy
    x1 = (x0 + 1) % gx
    fy = ys - np.floor(ys)
    fx = xs - np.floor(xs)
    # Quintic smoothstep
    fy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    fx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    v00 = grid[np.ix_(y0, x0)]
    v10 = grid[np.ix_(y0, x1)]
    v01 = grid[np.ix_(y1, x0)]
    v11 = grid[np.ix_(y1, x1)]
    a = v00 + (v10 - v00) * fx[None, :]
    b = v01 + (v11 - v01) * fx[None, :]
    return a + (b - a) * fy[:, None]


def fbm(h: int, w: int, octaves: list[tuple[int, int, float]], seed: int) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for idx, (gy, gx, amp) in enumerate(octaves):
        acc += tileable_noise(h, w, gy, gx, seed + idx * 97) * amp
        wsum += amp
    return acc / max(wsum, 1e-6)


def height_to_normal(height: np.ndarray, strength: float) -> np.ndarray:
    """Tileable central-difference height -> tangent-space RGB normal map (OpenGL +Y up)."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * (0.5 * strength)
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * (0.5 * strength)
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def save_pbr(stem: str, albedo_rgb: np.ndarray, height: np.ndarray, rough: np.ndarray,
             normal_strength: float, metallic: np.ndarray | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    alb_u8 = np.clip(albedo_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    nrm_u8 = height_to_normal(height, normal_strength)
    h, w = rough.shape
    ao = np.clip(0.82 + 0.24 * (height - height.mean()) / max(height.std(), 1e-4), 0.55, 1.0)
    met = np.zeros((h, w), dtype=np.float32) if metallic is None else metallic
    mr = np.stack([ao, np.clip(rough, 0.04, 0.99), np.clip(met, 0.0, 1.0)], axis=-1)
    mr_u8 = np.clip(mr * 255.0 + 0.5, 0, 255).astype(np.uint8)

    Image.fromarray(alb_u8, mode="RGB").save(OUT / f"{stem}_albedo.png", optimize=True)
    Image.fromarray(nrm_u8, mode="RGB").save(OUT / f"{stem}_normal.png", optimize=True)
    Image.fromarray(mr_u8, mode="RGB").save(OUT / f"{stem}_mr.png", optimize=True)
    print(f"  wrote {stem} ({w}x{h})")


def build_stucco_2k() -> None:
    s = 2048
    broad = fbm(s, s, [(4, 4, 0.45), (10, 10, 0.35), (24, 24, 0.20)], 101)
    trowel = fbm(s, s, [(6, 14, 0.5), (16, 36, 0.35), (42, 72, 0.15)], 137)
    sand = fbm(s, s, [(96, 96, 0.45), (220, 220, 0.35), (512, 512, 0.20)], 179)
    pores = np.clip((tileable_noise(s, s, 180, 180, 211) - 0.72) * 3.5, 0.0, 1.0)
    height = broad * 0.22 + trowel * 0.30 + sand * 0.48 - pores * 0.28
    # Neutral warm-white base (multiplied by each house's authored stucco tint)
    lum = np.clip(0.86 + (broad - 0.5) * 0.14 + (trowel - 0.5) * 0.09 + (sand - 0.5) * 0.08 - pores * 0.12, 0.62, 0.99)
    albedo = np.stack([lum * 1.01, lum * 0.995, lum * 0.975], axis=-1)
    rough = np.clip(0.78 + (0.5 - trowel) * 0.14 + (sand - 0.5) * 0.16 + pores * 0.12, 0.58, 0.96)
    save_pbr("stucco_2k", albedo, height, rough, normal_strength=6.5)


def build_cedar_shake_2k() -> None:
    s = 2048
    courses = 12
    cols = 16
    yy = np.arange(s, dtype=np.float32)[:, None] / s
    xx = np.arange(s, dtype=np.float32)[None, :] / s
    course_f = yy * courses
    course_i = np.floor(course_f).astype(np.int32)
    cf = course_f - course_i

    # Staggered vertical shake seams per course
    rng = np.random.default_rng(307)
    stagger = rng.random(courses).astype(np.float32)
    x_shift = (xx + stagger[course_i]) % 1.0
    col_f = x_shift * cols
    col_i = np.floor(col_f).astype(np.int32)
    xf = col_f - col_i

    # Per-shake random shade, tilt, and warm/silver coastal weathering
    shake_val = rng.random((courses, cols), dtype=np.float32)[course_i, col_i]
    shake_warm = rng.random((courses, cols), dtype=np.float32)[course_i, col_i]
    shake_thick = rng.random((courses, cols), dtype=np.float32)[course_i, col_i]

    grain = fbm(s, s, [(12, 140, 0.45), (28, 320, 0.35), (64, 512, 0.20)], 353)
    moss = np.clip((fbm(s, s, [(8, 8, 0.6), (24, 24, 0.4)], 389) - 0.58) * 2.6, 0.0, 1.0) * np.clip(1.0 - cf * 2.6, 0.0, 1.0)

    # Gap grooves between shakes + butt-lap overhang step
    gap_x = np.minimum(xf, 1.0 - xf)
    seam_x = np.clip(gap_x / 0.045, 0.0, 1.0)
    lap_step = np.clip(cf / 0.11, 0.0, 1.0)
    butt_slope = 0.25 + 0.75 * (1.0 - cf)

    height = (butt_slope * (0.65 + 0.35 * shake_thick) + (grain - 0.5) * 0.22) * seam_x * (0.28 + 0.72 * lap_step)
    # Rich coastal weathered cedar (umber-taupe to silvered driftwood)
    base_r = 0.34 + 0.20 * shake_val + 0.08 * shake_warm
    base_g = 0.27 + 0.17 * shake_val + 0.04 * shake_warm
    base_b = 0.21 + 0.14 * shake_val - 0.02 * shake_warm
    shade = (0.78 + 0.32 * grain) * (0.52 + 0.48 * lap_step) * (0.55 + 0.45 * seam_x)
    albedo = np.stack([base_r * shade, base_g * shade, base_b * shade], axis=-1)
    # Subtle coastal lichen/moss tint in shaded butt laps
    moss_col = np.array([0.22, 0.27, 0.18], dtype=np.float32)
    albedo = albedo * (1.0 - moss[..., None] * 0.38) + moss_col * (moss[..., None] * 0.38)
    rough = np.clip(0.76 + (0.5 - grain) * 0.18 + (1.0 - seam_x) * 0.16, 0.54, 0.96)
    save_pbr("cedar_shake_2k", albedo, height, rough, normal_strength=10.5)


def build_oak_plank_2k() -> None:
    s = 2048
    n_planks_y = 14
    n_boards_x = 3
    yy = np.arange(s, dtype=np.float32)[:, None] / s
    xx = np.arange(s, dtype=np.float32)[None, :] / s
    py_f = yy * n_planks_y
    py_i = np.floor(py_f).astype(np.int32)
    yf = py_f - py_i

    rng = np.random.default_rng(509)
    stagger = rng.random(n_planks_y).astype(np.float32)
    px_f = ((xx + stagger[py_i]) % 1.0) * n_boards_x
    px_i = np.floor(px_f).astype(np.int32)
    xf = px_f - px_i

    p_tone = rng.random((n_planks_y, n_boards_x), dtype=np.float32)[py_i, px_i]
    p_warm = rng.random((n_planks_y, n_boards_x), dtype=np.float32)[py_i, px_i]
    p_off = rng.random((n_planks_y, n_boards_x), dtype=np.float32)[py_i, px_i]

    # Cathedral oak wood grain warped along plank length
    warp = fbm(s, s, [(14, 4, 0.6), (36, 10, 0.4)], 541)
    ring_coord = (yf * 6.5 + p_off * 12.0 + warp * 2.8) * math.pi * 2.0
    cathedral = 0.5 + 0.5 * np.sin(ring_coord)
    fine_pore = fbm(s, s, [(160, 16, 0.55), (380, 40, 0.45)], 577)

    # Micro-beveled V-groove seams
    by = np.clip(np.minimum(yf, 1.0 - yf) / 0.032, 0.0, 1.0)
    bx = np.clip(np.minimum(xf, 1.0 - xf) / 0.009, 0.0, 1.0)
    bevel = np.minimum(by, bx)

    height = (0.78 + 0.14 * cathedral + 0.08 * fine_pore) * (0.38 + 0.62 * bevel)
    # Warm sun-bleached California white oak
    r = (0.58 + 0.14 * p_tone + 0.05 * p_warm) * (0.86 + 0.18 * cathedral) * (0.92 + 0.14 * fine_pore)
    g = (0.45 + 0.12 * p_tone + 0.02 * p_warm) * (0.85 + 0.19 * cathedral) * (0.91 + 0.15 * fine_pore)
    b = (0.31 + 0.09 * p_tone - 0.01 * p_warm) * (0.84 + 0.18 * cathedral) * (0.90 + 0.15 * fine_pore)
    seam_dark = 0.58 + 0.42 * bevel
    albedo = np.stack([r * seam_dark, g * seam_dark, b * seam_dark], axis=-1)
    rough = np.clip(0.42 + (0.5 - cathedral) * 0.08 + (1.0 - fine_pore) * 0.09 + (1.0 - bevel) * 0.25, 0.39, 0.82)
    save_pbr("oak_plank_2k", albedo, height, rough, normal_strength=6.0)


def build_roof_gravel_2k() -> None:
    s = 2048
    broad = fbm(s, s, [(4, 4, 0.50), (12, 12, 0.32), (28, 28, 0.18)], 701)
    peb1 = tileable_noise(s, s, 140, 140, 733)
    peb2 = tileable_noise(s, s, 280, 280, 769)
    peb3 = tileable_noise(s, s, 512, 512, 797)
    pebbles = peb1 * 0.44 + peb2 * 0.36 + peb3 * 0.20

    # Organic seamless coastal built-up mineral/pea-gravel membrane (ZERO harsh tile/grid seams!)
    height = broad * 0.24 + pebbles * 0.76
    # Warm sun-baked California coastal mineral-gravel roof finish
    v = 0.34 + 0.16 * pebbles + (broad - 0.5) * 0.11
    albedo = np.stack([v * 1.04, v * 1.00, v * 0.94], axis=-1)
    rough = np.clip(0.82 + (pebbles - 0.5) * 0.16, 0.66, 0.96)
    save_pbr("roof_gravel_2k", albedo, height, rough, normal_strength=7.5)


def build_porcelain_tile_1k() -> None:
    s = 1024
    tiles = 4
    yy = np.arange(s, dtype=np.float32)[:, None] / s
    xx = np.arange(s, dtype=np.float32)[None, :] / s
    ty_i = np.floor(yy * tiles).astype(np.int32)
    tx_i = np.floor(xx * tiles).astype(np.int32)
    yf = (yy * tiles) - ty_i
    xf = (xx * tiles) - tx_i
    rng = np.random.default_rng(907)
    t_var = rng.random((tiles, tiles), dtype=np.float32)[ty_i, tx_i]

    gy = np.clip(np.minimum(yf, 1.0 - yf) / 0.016, 0.0, 1.0)
    gx = np.clip(np.minimum(xf, 1.0 - xf) / 0.016, 0.0, 1.0)
    tile_mask = np.minimum(gy, gx)

    stone = fbm(s, s, [(8, 8, 0.45), (24, 24, 0.35), (80, 80, 0.20)], 941)
    fine = tileable_noise(s, s, 220, 220, 977)
    height = tile_mask * (0.85 + 0.10 * stone + 0.05 * fine) + (1.0 - tile_mask) * (0.28 + 0.12 * fine)
    # Warm coastal sand-limestone porcelain tile + darker mortar grout
    tile_col = np.stack([
        (0.68 + 0.07 * t_var + (stone - 0.5) * 0.09),
        (0.64 + 0.06 * t_var + (stone - 0.5) * 0.08),
        (0.57 + 0.05 * t_var + (stone - 0.5) * 0.07),
    ], axis=-1)
    grout_col = np.array([0.36, 0.34, 0.31], dtype=np.float32)
    albedo = tile_col * tile_mask[..., None] + grout_col * (1.0 - tile_mask[..., None])
    rough = tile_mask * np.clip(0.44 + (0.5 - stone) * 0.10, 0.39, 0.58) + (1.0 - tile_mask) * 0.88
    save_pbr("porcelain_tile_2k", albedo, height, rough, normal_strength=6.5)


def build_quartz_vein_1k() -> None:
    s = 1024
    w1 = fbm(s, s, [(4, 4, 0.5), (12, 12, 0.35), (32, 32, 0.15)], 1103)
    w2 = fbm(s, s, [(6, 6, 0.5), (18, 18, 0.35), (48, 48, 0.15)], 1151)
    yy = np.arange(s, dtype=np.float32)[:, None] / s
    xx = np.arange(s, dtype=np.float32)[None, :] / s
    vein_f = np.abs(np.sin((xx * 2.0 + yy * 1.0 + w1 * 1.85) * math.pi))
    vein = np.power(1.0 - np.clip(vein_f / 0.22, 0.0, 1.0), 2.4) * (0.45 + 0.55 * w2)
    fine = tileable_noise(s, s, 180, 180, 1187)
    height = 0.85 + 0.08 * w2 - 0.04 * vein + 0.03 * fine
    base = np.array([0.87, 0.855, 0.825], dtype=np.float32)
    vcol = np.array([0.56, 0.54, 0.52], dtype=np.float32)
    albedo = base * (0.96 + 0.06 * w1[..., None]) * (1.0 - vein[..., None] * 0.42) + vcol * (vein[..., None] * 0.42)
    rough = np.clip(0.40 + vein * 0.06 + (0.5 - fine) * 0.03, 0.39, 0.52)
    save_pbr("quartz_vein_2k", albedo, height, rough, normal_strength=2.2)


def build_boucle_linen_1k() -> None:
    s = 1024
    yy = np.arange(s, dtype=np.float32)[:, None] / s
    xx = np.arange(s, dtype=np.float32)[None, :] / s
    slub = fbm(s, s, [(18, 64, 0.5), (64, 18, 0.5)], 1301)
    warp = 0.5 + 0.5 * np.sin((xx * 180.0 + slub * 1.4) * math.pi * 2.0)
    weft = 0.5 + 0.5 * np.sin((yy * 180.0 - slub * 1.4) * math.pi * 2.0)
    checker = (np.floor(xx * 180.0).astype(np.int32) + np.floor(yy * 180.0).astype(np.int32)) & 1
    weave = np.where(checker == 0, warp, weft)
    fuzz = fbm(s, s, [(32, 32, 0.5), (128, 128, 0.5)], 1367)
    height = weave * 0.65 + fuzz * 0.35
    lum = 0.78 + (weave - 0.5) * 0.14 + (fuzz - 0.5) * 0.12
    albedo = np.stack([lum * 1.03, lum * 0.99, lum * 0.93], axis=-1)
    rough = np.clip(0.84 + (0.5 - weave) * 0.12, 0.70, 0.96)
    save_pbr("boucle_linen_2k", albedo, height, rough, normal_strength=7.5)


def build_shaker_wood_1k() -> None:
    s = 1024
    grain = fbm(s, s, [(12, 120, 0.5), (32, 260, 0.35), (64, 420, 0.15)], 1511)
    brush = tileable_noise(s, s, 8, 220, 1559)
    height = grain * 0.55 + brush * 0.45
    lum = 0.90 + (grain - 0.5) * 0.06 + (brush - 0.5) * 0.04
    albedo = np.stack([lum * 1.01, lum * 1.00, lum * 0.98], axis=-1)
    rough = np.clip(0.43 + (0.5 - brush) * 0.08, 0.39, 0.56)
    save_pbr("shaker_wood_2k", albedo, height, rough, normal_strength=2.8)


def main() -> None:
    print(f"Generating Isla Vista v2 PBR textures into {OUT}...")
    build_stucco_2k()
    build_cedar_shake_2k()
    build_oak_plank_2k()
    build_roof_gravel_2k()
    build_porcelain_tile_1k()
    build_quartz_vein_1k()
    build_boucle_linen_1k()
    build_shaker_wood_1k()
    total_mb = sum(p.stat().st_size for p in OUT.glob("*.png")) / (1024 * 1024)
    print(f"Done! {len(list(OUT.glob('*.png')))} PNGs, {total_mb:.1f} MB total.")


if __name__ == "__main__":
    main()
