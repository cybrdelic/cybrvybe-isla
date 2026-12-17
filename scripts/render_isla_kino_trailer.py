"""Render True 2.39:1 Kino Release Trailer for CybrVybe Isla Vista (Astra 6.3 LOOKDEV_SPEC).

Captures native 1920x804 CinemaScope Vulkan Hardware Path-Traced moving camera dollies
directly from the published cybrvybe_studio.exe, then masters a 1920x1080 letterboxed
24 fps cinema release trailer with layered 48 kHz coastal sound design and minimal cinema titles.

Usage:
  Scout 6 hero frames (visual gate): python scripts/render_isla_kino_trailer.py --preview-stills
  Full 6-shot 2.39:1 Kino trailer:   python scripts/render_isla_kino_trailer.py
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT / "build-fast" / "published"
OUT_ROOT = ROOT / "renders" / "kino_isla_v5"
PREVIEW_DIR = OUT_ROOT / "preview"
SEQ_DIR = OUT_ROOT / "frames"
OUT_MP4 = ROOT / "renders" / "CybrVybe_IslaVista_v5_Kino_Trailer_1080p.mp4"
AUDIO_QA = Path(r"C:\Users\alexf\.gemini\antigravity\brain\3995dd2c-3925-4cb1-9b93-0be63586c48a\scratch\audio_qa")

FPS = 24
W, H = 1920, 804  # True 2.39:1 CinemaScope active image

# CybrVybe Isla Vista v4.2 8-shot 30s CinemaScope Kino storyboard (world meters, Y up, 36mm gate)
# Showcases: 53 overhauled roofs + 6570 cedar mansards, Class-A mirror-smooth Supra (parked & drifting),
# Sea Lookout blufftop park & 4-wave Pacific Ocean, Camino Pescadero beach stairs from the sand,
# coastal storm wet gutter reflections, glassy UCSB Lagoon + foothills, and Storke Plaza + 53m Storke Tower!
# Format: (slug, n_frames, env_extra, kino_shot_str_or_None, preset)
SHOTS = [
    # 01 (00.0-04.0s): Del Playa Roofline — golden-hour aerial dolly across 6570 overlapping cedar shakes & overhauled roofs
    ("s01_roofline", 96, {},
     "108.50,11.60,37.80,101.50,9.40,35.20,89.50,6.20,17.00,87.50,5.60,16.00,28.0", 32),
    # 02 (04.0-07.5s): Class-A Toyota Supra — low 32mm full-body mirror-smooth clearcoat showcase along Del Playa
    ("s02_supra_hero", 84, {},
     "97.40,1.38,35.60,100.60,1.28,34.90,103.60,0.72,32.10,103.40,0.76,32.00,32.0", 32),
    # 03 (07.5-11.5s): Live Class-A Supra Drive — 2JZ-GTE acceleration & drift down weathered Del Playa
    ("s03_supra_drive", 96, {"CYBR_TEST_DRIVE": "0", "CYBR_TEST_DRIFT": "1"},
     None, 32),
    # 04 (11.5-15.5s): Sea Lookout Blufftop Park -> Camino Pescadero Stairs -> 4-wave Pacific Ocean swells
    ("s04_lookout_ocean", 96, {},
     "32.00,10.20,46.00,24.80,9.50,50.50,20.00,-2.00,78.00,18.00,-2.30,82.00,18.0", 32),
    # 05 (15.5-19.0s): Sandy Beach Looking Up — switchback timber stair tower & 10.2m sandstone bluffs
    ("s05_beach_stairs", 84, {},
     "32.00,-8.55,94.00,27.00,-8.40,91.80,21.20,-4.20,80.50,20.60,-3.60,79.80,18.0", 32),
    # 06 (19.0-22.5s): Coastal Storm — wet gutter reflections & raindrop rings beside granular concrete
    ("s06_storm_curb", 84, {"IV_FORCE_STORM": "1"},
     "97.20,0.58,29.60,91.80,0.58,28.65,84.50,0.38,24.80,82.00,0.38,24.40,38.0", 32),
    # 07 (22.5-26.0s): UCSB Campus Lagoon — sweeping coastal glide over glassy teal lagoon, footbridge, bike roundabouts & Storke Tower
    ("s07_ucsb_lagoon", 84, {},
     "816.00,44.00,208.00,792.00,36.00,182.00,724.00,14.00,48.00,722.00,17.00,38.00,20.0", 32),
    # 08 (26.0-30.0s): UCSB Storke Plaza — golden-hour wide push-in framing full brick plaza, hero palms & full 53m fluted Storke Tower
    ("s08_storke_plaza", 96, {},
     "780.00,9.50,88.00,768.00,8.20,74.00,722.00,19.00,6.00,722.00,22.00,6.00,18.0", 32),
]


def locate_studio_exe() -> Path:
    cands = [
        ROOT / "build-fast" / "cybrvybe_engine.exe",
        ROOT / "build-fast" / "cybrvybe_studio.exe",
        ROOT / "build-fast" / "Release" / "cybrvybe_engine.exe",
        STUDIO_DIR / "cybrvybe_studio.exe",
    ]
    for p in cands:
        if p.is_file():
            return p
    raise FileNotFoundError(f"cybrvybe_engine.exe not found in {cands}")


def run_shot(exe: Path, slug: str, n_frames: int, env_extra: dict, kino_spec: str | None,
             preset: int, preview: bool, resume: bool = False) -> list[Path]:
    warmup = 28
    shot_dir = (PREVIEW_DIR if preview else (SEQ_DIR / slug))
    shot_dir.mkdir(parents=True, exist_ok=True)
    if not preview:
        existing = sorted(shot_dir.glob("f_*.png"))
        if resume and len(existing) >= n_frames:
            print(f"=== [{slug}] RESUMED ({len(existing)}/{n_frames}f cached) ===", flush=True)
            return existing[:n_frames]
        for old in existing:
            old.unlink()

    env = os.environ.copy()
    for k in (
        "IV_FORCE_STORM", "IV_RESIDUAL_WET", "CYBR_TEST_WEAPON", "CYBR_TEST_ADS_FP",
        "CYBR_TEST_DRIVE", "CYBR_TEST_DRIFT", "IV_CHECK_RESIDENT", "CYBR_KINO_SHOT",
        "CYBR_VIDEO_SEQ_DIR", "CYBR_VIDEO_START", "CYBR_VIDEO_STEP",
    ):
        env.pop(k, None)

    env["CYBRVYBE_AGENT_SESSION"] = f"kino_{slug}"
    env["CYBRVYBE_LIVE_CHECK"] = "1"
    # Keep live street pedestrians & storm headlights ticking on all shots (app_entry hides player avatar on non-driving dollies!)
    env["CYBRVYBE_CHECK_WALK"] = "1"
    env.update(env_extra)

    if preview:
        total_frames = warmup + (52 if "CYBR_TEST_DRIVE" in env_extra else 10)
        if kino_spec:
            # Midpoint of dolly for scout preview
            env["CYBR_KINO_SHOT"] = f"{kino_spec},0,2"
        out_png = PREVIEW_DIR / f"{slug}.png"
    else:
        total_frames = warmup + n_frames
        if kino_spec:
            env["CYBR_KINO_SHOT"] = f"{kino_spec},{warmup},{n_frames}"
        env["CYBR_VIDEO_SEQ_DIR"] = str(shot_dir)
        env["CYBR_VIDEO_START"] = str(warmup + 1)
        env["CYBR_VIDEO_STEP"] = "1"
        out_png = shot_dir / "last.png"

    cmd = [
        str(exe),
        "--scene", "isla-vista",
        "--realtime",
        "--dlss", "rr",
        "--width", str(W),
        "--height", str(H),
        "--cam-preset", str(preset),
        "--isla-avatar",
        "--exit-after-frames", str(total_frames),
        "--capture-on-exit", str(out_png),
    ]
    print(f"=== [{slug}] {'PREVIEW' if preview else f'{n_frames}f'} ({W}x{H}) ===", flush=True)
    t0 = time.perf_counter()
    res = subprocess.run(cmd, cwd=exe.parent, env=env, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    if res.returncode != 0:
        print(res.stdout[-1500:])
        print(res.stderr[-1500:])
        raise RuntimeError(f"Shot {slug} failed (rc={res.returncode})")
    print(f"  done in {dt:.1f}s", flush=True)
    if preview:
        return [out_png]
    frames = sorted(shot_dir.glob("f_*.png"))
    if len(frames) < n_frames - 2:
        raise RuntimeError(f"Shot {slug} captured only {len(frames)}/{n_frames} frames")
    return frames[:n_frames]


def load_wav_mono(path: Path) -> np.ndarray | None:
    if not path.is_file():
        return None
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2:
            return None
        ch = wf.getnchannels()
        arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return arr.reshape(-1, ch).mean(axis=1) if ch > 1 else arr


def tile_crossfade(clip: np.ndarray, target_len: int, fade_samples: int = 2400) -> np.ndarray:
    """Seamlessly loop an audio clip using raised-cosine crossfades (zero splice clicks!)."""
    if len(clip) == 0:
        return np.zeros(target_len, dtype=np.float32)
    if len(clip) >= target_len:
        return clip[:target_len].copy()
    xf = min(fade_samples, len(clip) // 4)
    step = len(clip) - xf
    out = np.zeros(target_len + len(clip), dtype=np.float32)
    w = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, xf, dtype=np.float32))
    pos = 0
    first = True
    while pos < target_len:
        seg = clip.copy()
        if not first and xf > 0:
            seg[:xf] *= w
        if pos + len(seg) < target_len and xf > 0:
            seg[-xf:] *= (1.0 - w)
        out[pos:pos + len(seg)] += seg
        pos += step
        first = False
    return out[:target_len]


def build_kino_soundtrack(total_sec: float, shot_bounds: list[tuple[str, float, float]]) -> Path:
    import json
    sr = 48000
    n = int(round(total_sec * sr))
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(2026)

    # 1. Warm California coastal Pacific surf + subtle airy ocean breeze (>2 kHz crispness!) + cinematic sub-harmonic pad (D2/A2/D3/A3)
    white = rng.standard_normal(n).astype(np.float32)
    surf_lo = np.convolve(white, np.ones(64, dtype=np.float32) / 64.0, mode="same")
    # Crisp sunlit ocean foam & palm frond breeze air (bandpass 2.2-6.5 kHz)
    freq = np.fft.rfftfreq(n, 1.0 / sr)
    w_fft = np.fft.rfft(white)
    air_hi = np.fft.irfft(w_fft * np.exp(-((freq - 3800.0) / 1650.0) ** 2), n=n).astype(np.float32)
    swell = 0.085 + 0.048 * np.sin(2.0 * math.pi * 0.14 * t + 0.4)
    breeze_env = 0.022 + 0.014 * np.sin(2.0 * math.pi * 0.21 * t + 1.2)
    drone = (0.072 * np.sin(2.0 * math.pi * 73.42 * t)
             + 0.040 * np.sin(2.0 * math.pi * 110.00 * t + 0.3)
             + 0.022 * np.sin(2.0 * math.pi * 146.83 * t + 1.1)
             + 0.014 * np.sin(2.0 * math.pi * 220.00 * t) * (0.5 + 0.5 * np.sin(2.0 * math.pi * 0.09 * t)))
    L = surf_lo * swell + air_hi * breeze_env + drone * 0.85
    R = np.roll(surf_lo, 310) * swell + np.roll(air_hi, 140) * breeze_env + drone * 0.85

    # 2. Shot-motivated foley: coastal storm rain on Shot 4, crossfaded authentic 2JZ-GTE Supra rev on Shot 5
    for slug, t0, t1 in shot_bounds:
        i0, i1 = max(0, int(t0 * sr)), min(n, int(t1 * sr))
        ln = i1 - i0
        if ln <= 0:
            continue
        env = np.ones(ln, dtype=np.float32)
        fd = min(int(0.40 * sr), ln // 4)
        env[:fd] = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fd, dtype=np.float32))
        env[-fd:] = 0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, fd, dtype=np.float32))
        if slug == "s06_storm_curb":
            rn = rng.standard_normal(ln).astype(np.float32)
            rain_lo = np.convolve(rn, np.ones(7, dtype=np.float32) / 7.0, mode="same") * 0.20
            rain_hi = (rn - np.convolve(rn, np.ones(5, dtype=np.float32) / 5.0, mode="same")) * 0.085
            rain = rain_lo + rain_hi
            L[i0:i1] += rain * env
            R[i0:i1] += np.roll(rain, 95) * env
        elif slug == "s03_supra_drive":
            supra = load_wav_mono(AUDIO_QA / "engine_supra_i6.wav")
            if supra is not None and len(supra) > 0:
                smooth_loop = tile_crossfade(supra, ln, fade_samples=2400)
                L[i0:i1] += smooth_loop * 0.44 * env
                R[i0:i1] += smooth_loop * 0.44 * env
        elif slug in ("s04_lookout_ocean", "s05_beach_stairs"):
            # Swell Pacific surf slightly closer on coastal bluff & sandy beach shots
            L[i0:i1] += surf_lo[i0:i1] * 0.14 * env
            R[i0:i1] += np.roll(surf_lo, 310)[i0:i1] * 0.14 * env

    # Master cosine fade in/out + two-pass EBU R128 loudnorm (-14 LUFS, -1.5 dBTP, ZERO clicks!)
    mf = min(int(0.85 * sr), n // 6)
    f_in = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, mf, dtype=np.float32))
    f_out = 0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, mf, dtype=np.float32))
    L[:mf] *= f_in; R[:mf] *= f_in
    L[-mf:] *= f_out; R[-mf:] *= f_out
    stereo = np.stack([L, R], axis=1).astype("<f4")

    ffmpeg = shutil.which("ffmpeg")
    wav_path = OUT_ROOT / "isla_kino_score.wav"
    if ffmpeg:
        raw = stereo.tobytes()
        cmd = [ffmpeg, "-hide_banner", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "pipe:0", "-af"]
        norm = "loudnorm=I=-14:TP=-1.5:LRA=11"
        rep = subprocess.run(cmd + [norm + ":print_format=json", "-f", "null", "-"],
                             input=raw, stderr=subprocess.PIPE, check=True).stderr.decode()
        m = json.loads(rep[rep.rindex("{"):rep.rindex("}") + 1])
        for k in ("I", "TP", "LRA", "thresh"):
            norm += f":measured_{k}=" + m["input_" + k.lower()]
        norm += ":linear=true:offset=" + m["target_offset"]
        subprocess.run(cmd + [norm, "-ar", str(sr), "-c:a", "pcm_s24le", str(wav_path)], input=raw, check=True)
    else:
        pcm = (np.clip(np.tanh(stereo * 1.4), -1.0, 1.0) * 32767.0).astype("<i2")
        with wave.open(str(wav_path), "wb") as wf:
            wf.setparams((2, 2, sr, n, "NONE", "not compressed"))
            wf.writeframes(pcm.tobytes())
    return wav_path


def encode_trailer(all_frames: list[Path], shot_bounds: list[tuple[str, float, float]]) -> None:
    ffmpeg = shutil.which("ffmpeg")
    font = Path("C:/Windows/Fonts/segoeui.ttf")
    if not ffmpeg or not font.is_file():
        raise RuntimeError("ffmpeg on PATH and Segoe UI font required")

    concat_dir = OUT_ROOT / "master_seq"
    if concat_dir.exists():
        shutil.rmtree(concat_dir)
    concat_dir.mkdir(parents=True, exist_ok=True)
    for idx, src in enumerate(all_frames):
        shutil.copy2(src, concat_dir / f"{idx:04d}.png")

    total_sec = len(all_frames) / FPS
    wav = build_kino_soundtrack(total_sec, shot_bounds)

    # True 2.39:1 CinemaScope letterbox (1920x804 -> 1920x1080), ZERO HUD/PowerPoint boxes, whisper cinema titles only!
    filters = [
        "fade=in:st=0:d=0.65",
        f"fade=out:st={total_sec - 1.35:.2f}:d=0.85",
        "pad=1920:1080:0:138:black",
        "setsar=1",
    ]

    def title(text: str, t0: float, t1: float, y: int, size: int, op: float = 0.88):
        alpha = f"clip(min((t-{t0:.2f})/0.45,({t1:.2f}-t)/0.45),0,1)*{op:.2f}"
        filters.append(
            f"drawtext=fontfile='{font.name}':text='{text}':fontsize={size}:"
            f"fontcolor=0xF3ECE0:x=(w-tw)/2:y={y}-th/2:alpha='{alpha}'"
        )

    title("I S L A   V I S T A", 0.35, 3.60, 72, 26, 0.90)
    title("DEL PLAYA DRIVE", 4.30, 7.20, 1008, 18, 0.72)
    title("PACIFIC BLUFFS  &  BEACH ACCESS", 11.80, 18.60, 1008, 18, 0.72)
    title("COASTAL STORM", 19.30, 22.10, 1008, 18, 0.72)
    title("UC SANTA BARBARA  ·  STORKE PLAZA", 22.80, 28.40, 1008, 18, 0.74)
    title("CYBRVYBE  ·  ISLA VISTA", total_sec - 1.35, total_sec - 0.05, 540, 38, 0.96)

    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "warning", "-y",
        "-framerate", str(FPS), "-start_number", "0", "-i", str(concat_dir / "%04d.png"),
        "-i", str(wav),
        "-vf", ",".join(filters),
        "-t", f"{total_sec:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    subprocess.run(cmd, cwd=font.parent, check=True)
    sz = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE: {OUT_MP4} ({len(all_frames)}f, {total_sec:.1f}s, {sz:.2f} MB)", flush=True)


def main() -> None:
    preview = "--preview-stills" in sys.argv
    resume = "--resume" in sys.argv
    only_set: set[str] | None = None
    if "--only" in sys.argv:
        idx = sys.argv.index("--only")
        if idx + 1 < len(sys.argv):
            only_set = {s.strip() for s in sys.argv[idx + 1].split(",") if s.strip()}
    exe = locate_studio_exe()
    all_frames: list[Path] = []
    shot_bounds: list[tuple[str, float, float]] = []
    cursor_f = 0
    for slug, n_frames, env_extra, kino_spec, preset in SHOTS:
        if only_set is not None and slug not in only_set:
            continue
        frames = run_shot(exe, slug, n_frames, env_extra, kino_spec, preset, preview, resume=resume)
        all_frames.extend(frames)
        shot_bounds.append((slug, cursor_f / FPS, (cursor_f + len(frames)) / FPS))
        cursor_f += len(frames)
    if not preview and only_set is None:
        encode_trailer(all_frames, shot_bounds)


if __name__ == "__main__":
    main()
