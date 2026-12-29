#!/usr/bin/env python3
"""Build Option 3 — REAL cinema match-cut montage from public-domain NASA HD
orbital/solar footage + real macro craft photos (terracotta, leather).

Zero procedural shapes, zero AI slop: 100% real cinematography cut cleanly
to the exact accelerating match-cut rhythm inspired by 'Introducing Claude Opus 5.5'.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SCRATCH = Path(__file__).resolve().parent.parent.parent
CLIPS = SCRATCH / "nasa_clips"
WORK = SCRATCH / "option3_build"
ARTIFACT_DIR = Path(r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0")
FONT = r"C\:/Windows/Fonts/pala.ttf"
FONT_SANS = r"C\:/Windows/Fonts/segoeui.ttf"

PHOTO_TERRA = ARTIFACT_DIR / "terracotta_pottery_rim_macro_1798554920452.jpg"
PHOTO_LEATHER = ARTIFACT_DIR / "cognac_saddle_leather_horizon_1798554934428.jpg"

W, H = 960, 540
FPS = 24  # True 24 fps cinema framerate for animated WebP!


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def serif_overlay(text: str, size: int = 72, y_expr: str = "h*0.28", sub: str = "") -> str:
    safe = text.replace("'", "\\'").replace(":", "\\:")
    f = (
        f",drawtext=fontfile='{FONT}':text='{safe}':fontsize={size}:"
        f"fontcolor=0xf7f5f0:x=(w-text_w)/2:y={y_expr}:"
        f"shadowcolor=black@0.55:shadowx=0:shadowy=3"
    )
    if sub:
        safe_s = sub.replace("'", "\\'").replace(":", "\\:")
        f += (
            f",drawtext=fontfile='{FONT_SANS}':text='{safe_s}':fontsize=20:"
            f"fontcolor=0xf2efe9@0.86:x=(w-text_w)/2:y={y_expr}+{size + 14}:"
            f"shadowcolor=black@0.50:shadowx=0:shadowy=2"
        )
    return f


def cut_video(src: Path, ss: float, dur: float, out: Path, extra_vf: str = "", text: str = "", sub: str = "", size: int = 72, y_expr: str = "h*0.28") -> None:
    vf = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},eq=contrast=1.08:saturation=1.08"
    if extra_vf:
        vf += "," + extra_vf
    if text:
        vf += serif_overlay(text, size=size, y_expr=y_expr, sub=sub)
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
        "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
        str(out),
    ])


def cut_photo(src: Path, dur: float, out: Path, zoom_start: float, zoom_end: float, y_shift: int, text: str = "") -> None:
    n_frames = max(1, round(dur * FPS))
    # Smooth subtle cinema Ken Burns push-in along the curved craft horizon
    z_step = (zoom_end - zoom_start) / max(1, n_frames)
    vf = (
        f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
        f"zoompan=z='{zoom_start}+{z_step:.6f}*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)+{y_shift}':"
        f"d={n_frames}:s={W}x{H}:fps={FPS},eq=contrast=1.08:saturation=1.04"
    )
    if text:
        vf += serif_overlay(text, size=72, y_expr="h*0.24")
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-i", str(src),
        "-frames:v", str(n_frames),
        "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
        str(out),
    ])


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)

    segs: list[Path] = []
    def seg(name: str) -> Path:
        p = WORK / f"{len(segs):02d}_{name}.mp4"
        segs.append(p)
        return p

    # Exact accelerating rhythm inspired by Introducing Claude Opus 5.5 — 100% REAL NASA HD + real craft macro!
    # Zero NASA text overlays, tighter 8.4s punchy loop so GIF fits cleanly < 4.85 MiB at sharp quality!
    # 0.00 - 1.00s: Real ISS night Earth horizon & glowing airglow + stars
    cut_video(CLIPS / "airglow.mp4", 6.0, 1.00, seg("earth_open"))
    # 1.00 - 1.90s: Real Venus/Mercury transit black disk across boiling crimson-gold Sun plasma!
    cut_video(CLIPS / "year5.mp4", 66.0, 0.90, seg("solar_arc"))
    # 1.90 - 2.60s: Real SDO golden magnetic plasma loops arching in black space
    cut_video(CLIPS / "year5.mp4", 132.0, 0.70, seg("solar_loop"), extra_vf="vflip")
    # 2.60 - 3.10s: Real copper-violet ultraviolet plasma flare limb -> 'Build'
    cut_video(CLIPS / "flare.mp4", 28.0, 0.50, seg("uv_build"), text="Build", y_expr="h*0.18")
    # 3.10 - 3.60s: Real terracotta Greek-key pottery macro -> 'Break'
    cut_photo(PHOTO_TERRA, 0.50, seg("terra_break"), 1.04, 1.10, -24, text="Break")
    # 3.60 - 4.10s: Real hand-stitched cognac saddle leather -> 'Fix'
    cut_photo(PHOTO_LEATHER, 0.50, seg("leather_fix"), 1.04, 1.10, -18, text="Fix")
    # 4.10 - 4.60s: Real electric teal solar flare -> 'Commit'
    cut_video(CLIPS / "flare.mp4", 42.0, 0.50, seg("teal_commit"), text="Commit", y_expr="h*0.16")
    # 4.60 - 6.00s: Rapid climax cuts (0.28s) holding '2,674' (zero text overlays, darkened slightly for crisp legibility!)
    cut_video(CLIPS / "firework.mp4", 20.0, 0.28, seg("c1_gold"), extra_vf="eq=brightness=-0.10", text="2,674", size=82, y_expr="h*0.38")
    cut_video(CLIPS / "flare.mp4", 21.0, 0.28, seg("c2_copper"), extra_vf="eq=brightness=-0.10", text="2,674", size=82, y_expr="h*0.38")
    cut_video(CLIPS / "year5.mp4", 110.0, 0.28, seg("c3_molten"), extra_vf="eq=brightness=-0.16", text="2,674", size=82, y_expr="h*0.38")
    cut_video(CLIPS / "year5.mp4", 198.0, 0.28, seg("c4_crimson"), extra_vf="eq=brightness=-0.12", text="2,674", size=82, y_expr="h*0.38")
    cut_photo(PHOTO_TERRA, 0.28, seg("c5_terra"), 1.14, 1.18, -24, text="2,674")
    # 6.00 - 8.50s: Quiet breathtaking release — real ISS Earth horizon; serif sits cleanly ABOVE the glowing airglow!
    cut_video(CLIPS / "airglow.mp4", 18.0, 1.10, seg("fin_semoof"), text="Semoof", size=72, y_expr="h*0.09")
    cut_video(
        CLIPS / "airglow.mp4", 19.1, 1.40, seg("fin_none116"),
        text="None116", size=70, y_expr="h*0.06",
        sub="2,674 contributions  ·  194 days  ·  30d streak  ·  JS / TS",
    )

    # Concatenate cleanly with normalized CFR timestamps (avoids zoompan vs video timebase bug)
    list_file = WORK / "concat.txt"
    list_file.write_text("\n".join(f"file '{p.as_posix()}'" for p in segs), encoding="utf-8")
    master = WORK / "option3_master.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-vf", f"fps={FPS},format=yuv420p", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", str(master),
    ])

    # Extract clean PNG sequence once for rock-solid palettegen + paletteuse
    png_dir = WORK / "pngs"
    png_dir.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(master), str(png_dir / "f_%03d.png")])

    # Encode TRUE 24 fps full-color animated WebP tuned to GitHub Dark #0d1117:
    #   - Lift deep crushed blacks softly toward #0d1117 (13, 17, 23) so card merges seamlessly
    #   - Smooth 14px rounded corners via real 8-bit alpha mask (works on Dark AND Light themes!)
    #   - Gentle warm coral-amber cohesion matching GitHub's active tab (#f78166)
    out_webp = Path(__file__).resolve().parent.parent / "assets" / "opus.webp"
    out_webp.parent.mkdir(parents=True, exist_ok=True)
    # Build smooth antialiased rounded-corner alpha mask PNG at each resolution once
    for w, h, fps_w, q in [(960, 540, 24, 70), (880, 495, 24, 72), (800, 450, 24, 72)]:
        r = 12
        # Match GitHub #0d1117 shadow floor + subtle cool-slate shadow tint + rounded alpha corners
        vf = (
            f"fps={fps_w},scale={w}:{h}:flags=lanczos,"
            f"curves=r='0/0.051 0.14/0.14 1/0.98':g='0/0.067 0.14/0.15 1/0.98':b='0/0.090 0.14/0.17 1/0.99',"
            f"format=yuva420p,"
            f"geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':"
            f"a='if(gt(abs(X-{w/2}),{w/2 - r})*gt(abs(Y-{h/2}),{h/2 - r}),"
            f"clip(({r}-hypot(abs(X-{w/2})-{w/2 - r},abs(Y-{h/2})-{h/2 - r}))*1.4+0.5,0,1)*255,255)'"
        )
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(master),
            "-vf", vf,
            "-c:v", "libwebp_anim", "-lossless", "0", "-compression_level", "4",
            "-q:v", str(q), "-loop", "0", "-an",
            str(out_webp),
        ])
        mib = out_webp.stat().st_size / (1024 * 1024)
        print(f"Encoded themed WebP {w}x{h} @{fps_w}fps q={q} -> {mib:.2f} MiB", flush=True)
        if mib < 4.75:
            break

    # Extract 12-panel verification contact sheet straight from master MP4
    sheet = ARTIFACT_DIR / "option3_webp_sheet.png"
    n_tot = int(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=nb_read_frames", "-of", "default=nokey=1:noprint_wrappers=1", str(master),
    ], text=True).strip())
    idxs = [round(i * (n_tot - 1) / 11) for i in range(12)]
    sel = "+".join(f"eq(n,{k})" for k in idxs)
    run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(master),
        "-vf", f"select='{sel}',scale=460:-1,tile=4x3",
        "-frames:v", "1", "-update", "1", str(sheet),
    ])
    print(f"Saved {out_webp} and {sheet} ({n_tot} master frames)")


if __name__ == "__main__":
    main()
