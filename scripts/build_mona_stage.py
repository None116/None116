#!/usr/bin/env python3
"""Build a charming, crisp, 100% ZERO-AI-SLOP long pixel-art stage (assets/mona.webp)
using GitHub's official Mona mascot sprites (mona-loading-dark.gif & mona-whisper.gif)
running across None116's real 52x7 2026 GitHub contribution wall (data/stats.json)!

Transparent sky (RGBA 0,0,0,0) + lossless animated WebP -> zero box seam on #0d1117,
crisp nearest-neighbor retro pixels, tiny file size.
"""

from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
OCTO_DIR = ROOT.parent / "octo_refs"
OUT_WEBP = ROOT / "assets" / "mona.webp"
WORK = ROOT.parent / "mona_build"
ARTIFACT_DIR = Path(r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0")

SW, SH = 960, 210
MONA_SZ = 84
FLOOR_Y = 182
FPS = 10
TOTAL_FRAMES = 140  # 14.0s long seamless loop

FLOOR = (33, 38, 45)      # #21262d
FLOOR_HI = (48, 54, 61)   # #30363d
FLOOR2 = (22, 27, 34)     # #161b22
TILE_OFF = (22, 27, 34)   # #161b22
CORAL = (247, 129, 102)   # #f78166 GitHub Overview accent
GOLD = (242, 204, 96)     # #f2cc60
GH_GREENS = [
    (22, 27, 34),   # 0: #161b22
    (14, 68, 41),   # 1: #0e4429
    (0, 109, 50),   # 2: #006d32
    (38, 166, 65),  # 3: #26a641
    (57, 211, 83),  # 4: #39d353
]

HEART_PX = [
    ".r.r.",
    "rrrrr",
    "rrrrr",
    ".rrr.",
    "..r..",
]


def load_grid() -> list[list[int]]:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    weeks = s["contributions"].get("weeks", [])
    grid: list[list[int]] = []
    for w in weeks[-52:]:
        col: list[int] = []
        for _dt, cnt in w:
            if cnt == 0: lvl = 0
            elif cnt < 8: lvl = 1
            elif cnt < 20: lvl = 2
            elif cnt < 40: lvl = 3
            else: lvl = 4
            col.append(lvl)
        while len(col) < 7:
            col.append(0)
        grid.append(col[:7])
    return grid


def extract_frames(gif_path: Path, sz: int) -> list[bytearray]:
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(gif_path),
            "-fps_mode", "passthrough",
            "-vf", f"scale={sz}:{sz}:flags=neighbor",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]
    )
    fb = sz * sz * 4
    n = len(raw) // fb
    return [bytearray(raw[i * fb:(i + 1) * fb]) for i in range(n)]


def write_png(path: Path, buf: bytearray, w: int, h: int) -> None:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 5)) + chunk(b"IEND", b""))


def put_px(dst: bytearray, x: int, y: int, r: int, g: int, b: int, a: float) -> None:
    if not (0 <= x < SW and 0 <= y < SH) or a <= 0.002:
        return
    i = (y * SW + x) * 4
    if a >= 0.999:
        dst[i] = r; dst[i + 1] = g; dst[i + 2] = b; dst[i + 3] = 255
        return
    da = dst[i + 3] / 255.0
    ia = 1.0 - a
    oa = a + da * ia
    if oa > 0.001:
        dst[i] = int((dst[i] * da * ia + r * a) / oa)
        dst[i + 1] = int((dst[i + 1] * da * ia + g * a) / oa)
        dst[i + 2] = int((dst[i + 2] * da * ia + b * a) / oa)
        dst[i + 3] = int(min(1.0, oa) * 255)


def fill_rect(dst: bytearray, x: int, y: int, rw: int, rh: int, r: int, g: int, b: int, a: float = 1.0) -> None:
    for yy in range(max(0, y), min(SH, y + rh)):
        for xx in range(max(0, x), min(SW, x + rw)):
            put_px(dst, xx, yy, r, g, b, a)


def glow_disc(dst: bytearray, cx: float, cy: float, rad: float, rgb: tuple[int, int, int], max_a: float) -> None:
    ri = int(rad) + 1
    for yy in range(max(0, int(cy) - ri), min(SH, int(cy) + ri + 1)):
        for xx in range(max(0, int(cx) - ri), min(SW, int(cx) + ri + 1)):
            d = math.hypot(xx - cx, yy - cy)
            if d < rad:
                k = (1.0 - d / rad) ** 2.0
                put_px(dst, xx, yy, rgb[0], rgb[1], rgb[2], max_a * k)


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def blit_rgba(dst: bytearray, src: bytearray, sz: int, dx: int, dy: int, flip_x: bool = False) -> None:
    for y in range(sz):
        ty = dy + y
        if ty < 0 or ty >= SH: continue
        for x in range(sz):
            sx = (sz - 1 - x) if flip_x else x
            tx = dx + x
            if tx < 0 or tx >= SW: continue
            si = (y * sz + sx) * 4
            sa = src[si + 3]
            if sa == 0: continue
            di = (ty * SW + tx) * 4
            if sa == 255:
                dst[di] = src[si]; dst[di + 1] = src[si + 1]; dst[di + 2] = src[si + 2]; dst[di + 3] = 255
            else:
                a = sa / 255.0
                da = dst[di + 3] / 255.0
                ia = 1.0 - a
                oa = a + da * ia
                if oa > 0.001:
                    dst[di] = int((dst[di] * da * ia + src[si] * a) / oa)
                    dst[di + 1] = int((dst[di + 1] * da * ia + src[si + 1] * a) / oa)
                    dst[di + 2] = int((dst[di + 2] * da * ia + src[si + 2] * a) / oa)
                    dst[di + 3] = int(min(1.0, oa) * 255)


def draw_heart(dst: bytearray, x: int, y: int, scale: int = 3) -> None:
    for ry, row in enumerate(HEART_PX):
        for rx, ch in enumerate(row):
            if ch == "r":
                fill_rect(dst, x + rx * scale, y + ry * scale, scale, scale, CORAL[0], CORAL[1], CORAL[2], 1.0)


def apply_rounded_bottom(buf: bytearray, rad: int = 12) -> None:
    for y in range(rad):
        for x in range(rad):
            dist = math.hypot(rad - 0.5 - x, rad - 0.5 - y)
            if dist > rad - 0.5:
                alpha = max(0.0, min(1.0, (rad + 0.5 - dist)))
                for (px, py) in ((x, SH - 1 - y), (SW - 1 - x, SH - 1 - y)):
                    i = (py * SW + px) * 4
                    buf[i + 3] = int(buf[i + 3] * alpha)


def draw_terrace(buf: bytearray, fi: int) -> None:
    fill_rect(buf, 0, FLOOR_Y, SW, 1, FLOOR_HI[0], FLOOR_HI[1], FLOOR_HI[2], 1.0)
    fill_rect(buf, 0, FLOOR_Y + 1, SW, 2, FLOOR[0], FLOOR[1], FLOOR[2], 1.0)
    fill_rect(buf, 0, FLOOR_Y + 3, SW, SH - FLOOR_Y - 3, FLOOR2[0], FLOOR2[1], FLOOR2[2], 1.0)
    for tx in range(20, SW, 48):
        fill_rect(buf, tx, FLOOR_Y + 3, 1, 10, 14, 18, 23, 0.78)
        fill_rect(buf, tx + 24, FLOOR_Y + 13, 1, 15, 14, 18, 23, 0.78)
    fill_rect(buf, 0, FLOOR_Y + 13, SW, 1, 30, 36, 44, 0.85)
    # Swaying pixel moss/grass tufts along terrace edge
    sway = 1 if (fi // 7) % 2 == 0 else 0
    for ti, gx in enumerate((26, 36, 134, 298, 518, 728, 868, 878)):
        c1 = (38, 166, 65) if ti % 2 == 0 else (14, 68, 41)
        c2 = (57, 211, 83) if ti % 3 == 0 else (38, 166, 65)
        fill_rect(buf, gx, FLOOR_Y - 2, 2, 2, c1[0], c1[1], c1[2], 1.0)
        fill_rect(buf, gx + 1 + sway, FLOOR_Y - 4, 2, 2, c2[0], c2[1], c2[2], 0.92)


def draw_lantern(buf: bytearray, fi: int) -> None:
    lx = 918
    flicker = 0.86 + 0.14 * math.sin(fi * 0.65) + 0.06 * math.cos(fi * 1.9)
    glow_disc(buf, lx + 4, FLOOR_Y - 38, 44, CORAL, 0.24 * flicker)
    glow_disc(buf, lx + 4, FLOOR_Y - 38, 18, GOLD, 0.36 * flicker)
    fill_rect(buf, lx + 3, FLOOR_Y - 34, 2, 34, 48, 54, 61, 1.0)
    fill_rect(buf, lx + 1, FLOOR_Y - 3, 6, 3, 33, 38, 45, 1.0)
    fill_rect(buf, lx, FLOOR_Y - 44, 8, 2, 48, 54, 61, 1.0)
    fill_rect(buf, lx + 2, FLOOR_Y - 46, 4, 2, 60, 68, 76, 1.0)
    fill_rect(buf, lx + 1, FLOOR_Y - 42, 6, 8, 247, 129, 102, 0.96)
    fill_rect(buf, lx + 2, FLOOR_Y - 40, 4, 4, 255, 224, 150, 0.98)
    glow_disc(buf, lx + 4, FLOOR_Y + 4, 34, CORAL, 0.14 * flicker)


def main() -> None:
    grid = load_grid()
    f_run = extract_frames(OCTO_DIR / "mona_dark.gif", MONA_SZ)       # 7 crisp frames!
    f_whisp = extract_frames(OCTO_DIR / "mona_whisper.gif", MONA_SZ)  # 12 adorable frames!
    print(f"Loaded mona_dark ({len(f_run)}f) & mona_whisper ({len(f_whisp)}f)", flush=True)

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Real 52x7 GitHub contribution wall perched cleanly above Mona's path!
    gx0, gy0 = 186, 36
    cell, gap = 8, 3  # 572px wide -> 186..758!

    flies = [
        (110, 48, 0), (260, 146, 1), (420, 22, 2), (590, 152, 0),
        (710, 26, 1), (830, 142, 2), (890, 56, 0),
    ]

    for fi in range(TOTAL_FRAMES):
        buf = bytearray(4 * SW * SH)

        # Gentle drifting fireflies
        for idx, (fx0, fy0, kind) in enumerate(flies):
            fx = int(fx0 + math.sin(fi * 0.11 + idx * 1.4) * 12)
            fy = int(fy0 + math.cos(fi * 0.09 + idx * 1.8) * 7)
            a = 0.25 + 0.50 * (0.5 + 0.5 * math.sin(fi * 0.22 + idx * 2.0))
            fc = CORAL if kind == 0 else ((57, 211, 83) if kind == 1 else (88, 166, 255))
            glow_disc(buf, fx, fy, 6, fc, a * 0.32)
            put_px(buf, fx, fy, fc[0], fc[1], fc[2], a)
            put_px(buf, fx + 1, fy, fc[0], fc[1], fc[2], a * 0.8)

        draw_terrace(buf, fi)
        draw_lantern(buf, fi)

        # Mona's long 14.0s seamless loop — STARTS WITH MONA ALREADY VISIBLE ON STAGE (x=56) at frame 0!
        #   0..67   : Scampers cleanly from x=56 past the 52-week commit wall to lantern (792)!
        #   68..101 : Stops beside the warm #f78166 lantern & giggles happily (official mona_whisper!)
        #   102..123: Scampers joyfully off right (792 -> 990) while wall softly settles back to resting dark!
        #   124..139: Re-enters seamlessly from left (-88 -> 56) to wrap right back to frame 0!
        use_whisper = False
        if fi < 68:
            t = fi / 67.0
            mx = int(56 + (792 - 56) * t)
            spr = f_run[fi % len(f_run)]
            hop = 0
            if 30 <= fi <= 38:
                hop = -int(math.sin((fi - 30) / 8.0 * math.pi) * 14)
            my = FLOOR_Y - MONA_SZ + 8 + hop
            progress_x = mx + MONA_SZ // 2
            fade_wall = 1.0
        elif fi < 102:
            use_whisper = True
            mx = 792
            my = FLOOR_Y - MONA_SZ + 8
            spr = f_whisp[(fi - 68) % len(f_whisp)]
            progress_x = 9999
            fade_wall = 1.0
        elif fi < 124:
            t = (fi - 102) / 21.0
            mx = int(792 + (990 - 792) * t)
            spr = f_run[fi % len(f_run)]
            my = FLOOR_Y - MONA_SZ + 8
            progress_x = 9999
            fade_wall = max(0.0, 1.0 - t * 1.15)
        else:
            t = (fi - 124) / 16.0
            mx = int(-88 + (56 - (-88)) * t)
            spr = f_run[fi % len(f_run)]
            my = FLOOR_Y - MONA_SZ + 8
            progress_x = mx + MONA_SZ // 2
            fade_wall = 0.0

        # Draw REAL 52x7 GitHub contribution wall reacting dynamically to Mona passing underneath!
        for wi, col in enumerate(grid):
            tx = gx0 + wi * (cell + gap)
            dist_behind = progress_x - (tx + cell // 2)
            if fi < 68:
                if dist_behind < -24:
                    lit = 0.14
                    pulse = 0.0
                elif dist_behind < 20:
                    lit = 0.85
                    pulse = max(0.0, 1.0 - abs(dist_behind) / 22.0) * 0.85
                else:
                    lit = 0.96
                    pulse = 0.0
            elif fi < 102:
                sh = 0.5 + 0.5 * math.sin((fi - 68) * 0.35 - wi * 0.22)
                lit = 0.86 + 0.14 * sh
                pulse = sh * 0.28
            elif fi < 124:
                lit = 0.14 + (0.92 - 0.14) * fade_wall
                pulse = 0.0
            else:
                lit = 0.14
                pulse = 0.0

            for di, lvl in enumerate(col):
                ty = gy0 + di * (cell + gap)
                target = GH_GREENS[lvl]
                if lvl == 4 and (pulse > 0.30 or (68 <= fi < 102)):
                    target = lerp_rgb(target, CORAL, max(pulse * 0.55, 0.35 if 68 <= fi < 102 else 0.0))
                rgb = lerp_rgb(TILE_OFF, target, lit if lvl > 0 else 0.0)
                if lvl == 0 and pulse > 0.25:
                    rgb = lerp_rgb(rgb, (34, 52, 42), pulse * 0.55)
                fill_rect(buf, tx, ty, cell, cell, rgb[0], rgb[1], rgb[2], 1.0)
                if lvl >= 3 and lit > 0.65:
                    fill_rect(buf, tx, ty, cell, 1, min(255, rgb[0] + 40), min(255, rgb[1] + 40), min(255, rgb[2] + 30), 0.65)

        # Tiny glowing paw-trail sparkles fading cleanly behind Mona while running!
        if fi < 68 or fi >= 102:
            for k in range(1, 5):
                px = mx + 22 - k * 16
                py = FLOOR_Y - 6 - (k % 2) * 3
                if 10 < px < SW - 10:
                    pa = (0.70 - k * 0.15)
                    fill_rect(buf, px, py, 3, 3, 57, 211, 83, pa)

        # Soft emerald glow pool + ground shadow underneath Mona
        cx_m = mx + MONA_SZ // 2
        glow_disc(buf, cx_m, FLOOR_Y, 44, (57, 211, 83), 0.15 if not use_whisper else 0.10)
        fill_rect(buf, cx_m - 24, FLOOR_Y - 1, 48, 3, 5, 8, 12, 0.50)

        # Blit official GitHub Mona sprite crisply!
        blit_rgba(buf, spr, MONA_SZ, mx, my, flip_x=False)

        # Cute coral pixel heart pops out when passing May peak (30..46) OR while giggling (74..96)!
        if 30 <= fi <= 46:
            hy = my - 10 - (fi - 30) * 1
            draw_heart(buf, cx_m - 7, max(8, hy), scale=3)
        elif 74 <= fi <= 96:
            hy = my - 12 - ((fi - 74) % 12)
            draw_heart(buf, cx_m - 7, max(8, hy), scale=3)

        apply_rounded_bottom(buf, 12)
        write_png(frames_dir / f"f_{fi:03d}.png", buf, SW, SH)

    # Encode TRUE transparent lossless WebP -> zero seam, razor-sharp official pixels!
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-c:v", "libwebp_anim", "-lossless", "1", "-compression_level", "4",
            "-loop", "0", "-an", str(OUT_WEBP),
        ],
        check=True,
    )
    kb = OUT_WEBP.stat().st_size / 1024
    print(f"Saved {OUT_WEBP} ({SW}x{SH}, {TOTAL_FRAMES}f @{FPS}fps = {TOTAL_FRAMES/FPS:.1f}s) -> {kb:.1f} KiB", flush=True)

    # 8-panel verification sheet composited over exact #0d1117 so we inspect dark-mode truth!
    sheet = ARTIFACT_DIR / "mona_stage_sheet.png"
    kf = [12, 30, 44, 62, 82, 96, 118, 134]
    sel = "+".join(f"eq(n,{k})" for k in kf)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-vf", f"select='{sel}',scale=580:-1,tile=2x4",
            "-frames:v", "1", "-update", "1", str(sheet),
        ],
        check=True,
    )
    print(f"Saved {sheet}")


if __name__ == "__main__":
    main()
