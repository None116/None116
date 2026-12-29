#!/usr/bin/env python3
"""Convert any real cinema .mp4/.mov/.webm into a GitHub-ready <5 MiB seamless GIF.

Automatically scales to 16:9, applies optional minimal Palatino/Georgia serif
end-card text in the final hold, and steps down palette presets until < 4.90 MiB.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nokey=1:noprint_wrappers=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--duration", type=float, default=10.0)
    ap.add_argument("--title", default="")
    ap.add_argument("--sub", default="")
    ap.add_argument("--max-mib", type=float, default=4.88)
    args = ap.parse_args()

    src = args.input.resolve()
    out = args.output.resolve()
    if not src.exists():
        raise SystemExit(f"Input not found: {src}")

    dur = min(args.duration, max(0.5, probe_duration(src) - args.start))
    work = out.parent / ".gif_tmp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    pal = work / "palette.png"

    font_path = r"C\:/Windows/Fonts/pala.ttf"
    text_filter = ""
    if args.title:
        t0 = max(0.0, dur - 2.6)
        safe_t = args.title.replace("'", "\\'").replace(":", "\\:")
        text_filter += (
            f",drawtext=fontfile='{font_path}':text='{safe_t}':fontsize=54:"
            f"fontcolor=0xf7f5f0:x=(w-text_w)/2:y=h*0.36:"
            f"shadowcolor=black@0.45:shadowx=0:shadowy=2:"
            f"enable='between(t,{t0:.2f},{dur:.2f})'"
        )
    if args.sub:
        t0 = max(0.0, dur - 2.4)
        safe_s = args.sub.replace("'", "\\'").replace(":", "\\:")
        text_filter += (
            f",drawtext=fontfile='{font_path}':text='{safe_s}':fontsize=18:"
            f"fontcolor=0xe8e4dc@0.85:x=(w-text_w)/2:y=h*0.36+58:"
            f"shadowcolor=black@0.40:shadowx=0:shadowy=1:"
            f"enable='between(t,{t0:.2f},{dur:.2f})'"
        )

    presets = [
        (680, 382, 12, 192, 2),
        (640, 360, 12, 192, 2),
        (640, 360, 12, 160, 3),
        (640, 360, 10, 160, 3),
        (640, 360, 10, 128, 3),
        (600, 338, 10, 96, 4),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    for w, h, fps, cols, bayer in presets:
        vf = f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}{text_filter}"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{args.start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
                "-vf", f"{vf},palettegen=max_colors={cols}:reserve_transparent=0:stats_mode=diff",
                "-frames:v", "1", "-update", "1", str(pal),
            ],
            check=True,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{args.start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
                "-i", str(pal),
                "-lavfi", f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale={bayer}:diff_mode=rectangle",
                "-loop", "0", str(out),
            ],
            check=True,
        )
        mib = out.stat().st_size / (1024 * 1024)
        print(f"Encoded {w}x{h} @{fps}fps {cols}c bayer={bayer} -> {mib:.2f} MiB", flush=True)
        if mib <= args.max_mib:
            break

    shutil.rmtree(work, ignore_errors=True)
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
