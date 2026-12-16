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
OUT_ROOT = ROOT / "renders" / "kino_isla"
PREVIEW_DIR = OUT_ROOT / "preview"
SEQ_DIR = OUT_ROOT / "frames"
OUT_MP4 = ROOT / "renders" / "CybrVybe_IslaVista_Kino_Trailer_1080p.mp4"
AUDIO_QA = Path(r"C:\Users\alexf\.gemini\antigravity\brain\3995dd2c-3925-4cb1-9b93-0be63586c48a\scratch\audio_qa")

FPS = 24
W, H = 1920, 804  # True 2.39:1 CinemaScope active image

# Astra 6.3 LOOKDEV_SPEC 6-shot Kino storyboard (world meters, Y up, 36mm horizontal gate)
# Format: (slug, n_frames, env_extra, kino_shot_str_or_None, preset)
SHOTS = [
    # 01 (00-04s): Del Playa Roofline — descending golden-hour dolly through palm parallax onto 6570 balconies & street
    ("s01_roofline", 96, {},
     "111.50,10.40,34.50,105.50,5.60,31.20,91.00,2.80,18.00,90.50,2.40,18.50,28.0", 32),
    # 02 (04-07s): DEL PLAYA DR — 65mm telephoto glide onto weathered coastal street blade
    ("s02_sign", 72, {},
     "114.30,2.30,29.40,113.30,2.30,28.80,108.50,2.45,27.07,108.50,2.45,27.07,65.0", 32),
    # 03 (07-11s): 6570 Terrace — 32mm sunlit surfboard rack & occupied coastal porch slider
    ("s03_terrace", 96, {},
     "94.45,1.08,19.96,94.03,1.10,20.30,95.83,1.02,18.85,95.83,1.02,18.85,32.0", 32),
    # 04 (11-15s): 6570 Walk Edge — coastal storm wet gutter reflections + 65mm raindrop rings beside granular concrete!
    ("s04_storm_curb", 96, {"IV_FORCE_STORM": "1"},
     "97.20,0.58,29.60,91.80,0.58,28.65,84.50,0.38,24.80,82.00,0.38,24.40,38.0", 32),
    # 05 (15-19s): Play driving — live red Toyota Supra 2JZ-GTE acceleration/drift down weathered Del Playa!
    ("s05_drive", 96, {"CYBR_TEST_DRIVE": "0", "CYBR_TEST_DRIFT": "1"},
     None, 32),
    # 06 (19-23s): 6570 Afternoon after rain — residual wet asphalt glistening under 18-deg low golden sun
    ("s06_after_rain", 96, {"IV_RESIDUAL_WET": "1"},
     "88.94,2.17,31.61,90.14,2.42,31.83,90.40,2.85,19.75,90.40,2.85,19.75,24.0", 32),
]


def locate_studio_exe() -> Path:
    cands = [
        ROOT / "build-fast" / "cybrvybe_studio.exe",
        ROOT / "build-fast" / "Release" / "cybrvybe_studio.exe",
        STUDIO_DIR / "cybrvybe_studio.exe",
    ]
    for p in cands:
        if p.is_file():
            return p
    raise FileNotFoundError(f"cybrvybe_studio.exe not found in {cands}")


def run_shot(exe: Path, slug: str, n_frames: int, env_extra: dict, kino_spec: str | None,
             preset: int, preview: bool) -> list[Path]:
    warmup = 28
    shot_dir = (PREVIEW_DIR if preview else (SEQ_DIR / slug))
    shot_dir.mkdir(parents=True, exist_ok=True)
    if not preview:
        for old in shot_dir.glob("f_*.png"):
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


def build_kino_soundtrack(total_sec: float, shot_bounds: list[tuple[str, float, float]]) -> Path:
    sr = 48000
    n = int(round(total_sec * sr))
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(2026)

    # 1. Warm California coastal Pacific surf + subtle cinematic sub-harmonic pad (D2 / A2 / F#3)
    white = rng.standard_normal(n).astype(np.float32)
    surf = np.convolve(white, np.ones(64, dtype=np.float32) / 64.0, mode="same")
    swell = 0.055 + 0.035 * np.sin(2.0 * math.pi * 0.14 * t + 0.4)
    drone = (0.048 * np.sin(2.0 * math.pi * 73.42 * t)
             + 0.026 * np.sin(2.0 * math.pi * 110.00 * t + 0.3)
             + 0.014 * np.sin(2.0 * math.pi * 146.83 * t + 1.1)
             + 0.009 * np.sin(2.0 * math.pi * 220.00 * t) * (0.5 + 0.5 * np.sin(2.0 * math.pi * 0.09 * t)))
    L = surf * swell + drone * 0.85
    R = np.roll(surf, 310) * swell + drone * 0.85

    # 2. Shot-motivated foley: coastal storm rain on Shot 4, authentic 2JZ-GTE Supra rev on Shot 5
    for slug, t0, t1 in shot_bounds:
        i0, i1 = max(0, int(t0 * sr)), min(n, int(t1 * sr))
        ln = i1 - i0
        if ln <= 0:
            continue
        env = np.ones(ln, dtype=np.float32)
        fd = min(int(0.35 * sr), ln // 4)
        env[:fd] = np.linspace(0.0, 1.0, fd)
        env[-fd:] = np.linspace(1.0, 0.0, fd)
        if slug == "s04_storm_curb":
            rn = rng.standard_normal(ln).astype(np.float32)
            rain = np.convolve(rn, np.ones(7, dtype=np.float32) / 7.0, mode="same") * 0.14
            L[i0:i1] += rain * env
            R[i0:i1] += np.roll(rain, 95) * env
        elif slug == "s05_drive":
            supra = load_wav_mono(AUDIO_QA / "engine_supra_i6.wav")
            if supra is not None and len(supra) > 0:
                tiled = np.tile(supra, int(math.ceil(ln / len(supra))))[:ln]
                L[i0:i1] += tiled * 0.40 * env
                R[i0:i1] += tiled * 0.40 * env

    # Master fade in/out & warm soft limiting
    mf = min(int(0.8 * sr), n // 6)
    L[:mf] *= np.linspace(0.0, 1.0, mf); R[:mf] *= np.linspace(0.0, 1.0, mf)
    L[-mf:] *= np.linspace(1.0, 0.0, mf); R[-mf:] *= np.linspace(1.0, 0.0, mf)
    stereo = np.stack([np.tanh(L * 1.15) * 0.86, np.tanh(R * 1.15) * 0.86], axis=1)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype("<i2")
    wav_path = OUT_ROOT / "isla_kino_score.wav"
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
    title("DEL PLAYA DRIVE", 4.30, 6.80, 1008, 18, 0.72)
    title("COASTAL STORM", 11.30, 14.60, 1008, 18, 0.72)
    title("CYBRVYBE  ·  ISLA VISTA", total_sec - 1.25, total_sec - 0.05, 540, 38, 0.96)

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
        frames = run_shot(exe, slug, n_frames, env_extra, kino_spec, preset, preview)
        all_frames.extend(frames)
        shot_bounds.append((slug, cursor_f / FPS, (cursor_f + len(frames)) / FPS))
        cursor_f += len(frames)
    if not preview and only_set is None:
        encode_trailer(all_frames, shot_bounds)


if __name__ == "__main__":
    main()
