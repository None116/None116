#!/usr/bin/env python3
"""Build a silky 24fps transparent GitHub-Dark animation (assets/mona_brand.webp)
using the exact 5 official GitHub Mona poses from brand.github.com/graphic-elements/mascots
(mascots-01.cb1a5a11.png), swimming smoothly past None116's real 52x7 2026 GitHub
contribution wall (data/stats.json) and turning to smile at the viewer.

Key quality details:
  - Clean color-distance + outer flood-fill alpha matting on uniform #e1e1e1 bg
    with 1px dark defringe so ZERO gray halo appears on #0d1117
  - Soft subtle blush-pink / violet rim backlight behind Mona so her dark cat-ear
    silhouette reads crisply on #0d1117 without neon slop
  - Smooth cosine float, gentle pitch tilt, and soft crossfades between official poses
  - True transparent background (RGBA 0,0,0,0) -> ZERO box seam!
  - Frame 0 starts with Mona ALREADY visible on stage!
"""

from __future__ import annotations

import collections
import json
import math
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
SRC_PNG = ROOT.parent / "octo_refs" / "brand_mascot.png"
OUT_WEBP = ROOT / "assets" / "mona_brand.webp"
WORK = ROOT.parent / "mona_brand_build"
ARTIFACT_DIR = Path(r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0")

SRC_W, SRC_H = 1510, 848
SW, SH = 960, 240
FPS = 24
TOTAL_FRAMES = 192  # 8.00s silky 24fps seamless loop

PINK = (255, 146, 168)    # Mona's real cheek blush
VIOLET = (163, 113, 247)  # Mona's real tentacle violet
CORAL = (247, 129, 102)   # #f78166 GitHub Overview tab accent
TILE_OFF = (22, 27, 34)   # #161b22
GH_GREENS = [
    (22, 27, 34),   # 0: #161b22
    (14, 68, 41),   # 1: #0e4429
    (0, 109, 50),   # 2: #006d32
    (38, 166, 65),  # 3: #26a641
    (57, 211, 83),  # 4: #39d353
]

# Exact bounding boxes found on brand_mascot.png (with generous padding)
POSES_RAW = {
    "front": (96, 142, 636, 734),
    "swim1": (764, 78, 1040, 438),
    "swim2": (764, 454, 1040, 800),
    "prof1": (1126, 78, 1378, 438),
    "prof2": (1132, 474, 1384, 796),
}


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


def extract_pose(raw_all: bytes, box: tuple[int, int, int, int], target_h: int) -> tuple[bytearray, int, int]:
    x0, y0, x1, y1 = box
    cw, ch = x1 - x0, y1 - y0
    crop = bytearray(cw * ch * 4)
    for y in range(ch):
        src_row = (y0 + y) * SRC_W * 4 + x0 * 4
        dst_row = y * cw * 4
        crop[dst_row:dst_row + cw * 4] = raw_all[src_row:src_row + cw * 4]

    # Exact background is uniform (225, 225, 225) — soft alpha feather via outer flood-fill!
    def is_bg_dist(i: int) -> float:
        r, g, b = crop[i], crop[i + 1], crop[i + 2]
        return math.sqrt((r - 225) ** 2 + (g - 225) ** 2 + (b - 225) ** 2)

    vis = bytearray(cw * ch)
    q: collections.deque[int] = collections.deque()
    for x in range(cw):
        for y in (0, ch - 1):
            p = y * cw + x
            if not vis[p] and is_bg_dist(p * 4) < 26:
                vis[p] = 1; q.append(p)
    for y in range(ch):
        for x in (0, cw - 1):
            p = y * cw + x
            if not vis[p] and is_bg_dist(p * 4) < 26:
                vis[p] = 1; q.append(p)

    while q:
        p = q.popleft()
        crop[p * 4 + 3] = 0
        x, y = p % cw, p // cw
        if x > 0 and not vis[p - 1] and is_bg_dist((p - 1) * 4) < 26:
            vis[p - 1] = 1; q.append(p - 1)
        if x + 1 < cw and not vis[p + 1] and is_bg_dist((p + 1) * 4) < 26:
            vis[p + 1] = 1; q.append(p + 1)
        if y > 0 and not vis[p - cw] and is_bg_dist((p - cw) * 4) < 26:
            vis[p - cw] = 1; q.append(p - cw)
        if y + 1 < ch and not vis[p + cw] and is_bg_dist((p + cw) * 4) < 26:
            vis[p + cw] = 1; q.append(p + cw)

    # Smooth 2px anti-halo edge defringe against #0d1117!
    for y in range(1, ch - 1):
        for x in range(1, cw - 1):
            p = y * cw + x
            i = p * 4
            if crop[i + 3] == 0: continue
            adj = (crop[(p - 1) * 4 + 3] == 0 or crop[(p + 1) * 4 + 3] == 0 or
                   crop[(p - cw) * 4 + 3] == 0 or crop[(p + cw) * 4 + 3] == 0)
            if adj:
                d = is_bg_dist(i)
                if d < 120:
                    k = max(0.0, (d - 22.0) / 98.0)
                    crop[i + 3] = int(255 * k)
                    crop[i] = int(crop[i] * 0.45 + 22 * 0.55)
                    crop[i + 1] = int(crop[i + 1] * 0.45 + 14 * 0.55)
                    crop[i + 2] = int(crop[i + 2] * 0.45 + 32 * 0.55)

    # Downscale smoothly via ffmpeg lanczos -> razor-clean pose sprite!
    tw = max(1, round(cw * target_h / ch))
    proc = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
            "-s", f"{cw}x{ch}", "-i", "-",
            "-vf", f"scale={tw}:{target_h}:flags=lanczos",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ],
        input=bytes(crop), stdout=subprocess.PIPE, check=True,
    )
    return bytearray(proc.stdout), tw, target_h


def write_png(path: Path, buf: bytearray, w: int, h: int) -> None:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 4)) + chunk(b"IEND", b""))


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


def fill_round_rect(dst: bytearray, x: int, y: int, rw: int, rh: int, r: int, g: int, b: int, a: float = 1.0) -> None:
    for yy in range(y, y + rh):
        for xx in range(x, x + rw):
            if (xx == x or xx == x + rw - 1) and (yy == y or yy == y + rh - 1):
                put_px(dst, xx, yy, r, g, b, a * 0.45)
            else:
                put_px(dst, xx, yy, r, g, b, a)


def glow_disc(dst: bytearray, cx: float, cy: float, rad: float, rgb: tuple[int, int, int], max_a: float) -> None:
    ri = int(rad) + 1
    for yy in range(max(0, int(cy) - ri), min(SH, int(cy) + ri + 1)):
        for xx in range(max(0, int(cx) - ri), min(SW, int(cx) + ri + 1)):
            d = math.hypot(xx - cx, yy - cy)
            if d < rad:
                k = (1.0 - d / rad) ** 2.2
                put_px(dst, xx, yy, rgb[0], rgb[1], rgb[2], max_a * k)


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def blit_rotated(dst: bytearray, src: bytearray, sw: int, sh: int, cx: float, cy: float, angle_rad: float, alpha_mul: float = 1.0, scale: float = 1.0) -> None:
    if alpha_mul <= 0.01:
        return
    ca, sa = math.cos(-angle_rad), math.sin(-angle_rad)
    hs = max(sw, sh) * 0.72 * scale
    x0, x1 = max(0, int(cx - hs)), min(SW, int(cx + hs) + 1)
    y0, y1 = max(0, int(cy - hs)), min(SH, int(cy + hs) + 1)
    inv_s = 1.0 / scale
    half_w, half_h = sw * 0.5, sh * 0.5
    for y in range(y0, y1):
        dy = (y - cy) * inv_s
        for x in range(x0, x1):
            dx = (x - cx) * inv_s
            sx = dx * ca - dy * sa + half_w
            sy = dx * sa + dy * ca + half_h
            ix, iy = int(math.floor(sx)), int(math.floor(sy))
            if 0 <= ix < sw - 1 and 0 <= iy < sh - 1:
                fx, fy = sx - ix, sy - iy
                i00 = (iy * sw + ix) * 4
                i10 = i00 + 4
                i01 = i00 + sw * 4
                i11 = i01 + 4
                a00, a10, a01, a11 = src[i00 + 3], src[i10 + 3], src[i01 + 3], src[i11 + 3]
                if a00 == 0 and a10 == 0 and a01 == 0 and a11 == 0:
                    continue
                w00 = (1 - fx) * (1 - fy)
                w10 = fx * (1 - fy)
                w01 = (1 - fx) * fy
                w11 = fx * fy
                a_out = (a00 * w00 + a10 * w10 + a01 * w01 + a11 * w11) / 255.0 * alpha_mul
                if a_out <= 0.008:
                    continue
                # Premultiplied-safe bilinear RGB interpolation
                pa = max(1e-4, a00 * w00 + a10 * w10 + a01 * w01 + a11 * w11)
                r = int((src[i00] * a00 * w00 + src[i10] * a10 * w10 + src[i01] * a01 * w01 + src[i11] * a11 * w11) / pa)
                g = int((src[i00 + 1] * a00 * w00 + src[i10 + 1] * a10 * w10 + src[i01 + 1] * a01 * w01 + src[i11 + 1] * a11 * w11) / pa)
                b = int((src[i00 + 2] * a00 * w00 + src[i10 + 2] * a10 * w10 + src[i01 + 2] * a01 * w01 + src[i11 + 2] * a11 * w11) / pa)
                put_px(dst, x, y, r, g, b, a_out)


def main() -> None:
    grid = load_grid()
    print("Extracting 5 official Mona poses from brand_mascot.png...", flush=True)
    raw_all = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(SRC_PNG), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    )
    poses = {
        k: extract_pose(raw_all, box, 152 if k == "front" else 148)
        for k, box in POSES_RAW.items()
    }
    for k, (_b, pw, ph) in poses.items():
        print(f"  {k}: {pw}x{ph}", flush=True)

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Clean real 52x7 GitHub contribution wall floating centered vertically
    gx0, gy0 = 200, 82
    cell, gap = 8, 3  # 572px wide -> 200..772

    # Subtle periodic drifting sparkles using Mona's exact palette
    motes = [
        (80, 48, 0), (190, 198, 1), (320, 44, 2), (460, 206, 0),
        (590, 38, 1), (720, 204, 2), (835, 52, 0), (910, 186, 1),
    ]

    for fi in range(TOTAL_FRAMES):
        ph = fi / TOTAL_FRAMES  # 0..1 exact seamless 8.0s loop!
        buf = bytearray(4 * SW * SH)

        # Mona swims smoothly in front-visible loop:
        #   0.00..0.52: Glides smoothly LEFT -> RIGHT (x=108 -> 846) cycling swimming/reaching poses!
        #   0.52..0.78: Pauses & turns smoothly into her adorable 'front' portrait smiling right at us!
        #   0.78..0.90: Glides off RIGHT (846 -> 1060)
        #   0.90..1.00: Glides smoothly back IN from LEFT (-100 -> 108) -> exact match to Frame 0!
        if ph < 0.52:
            t = ph / 0.52
            mx = 108.0 + (846.0 - 108.0) * (t * t * (3 - 2 * t))
            my = 124.0 + math.sin(t * math.pi * 4.0) * 14.0
            tilt = math.cos(t * math.pi * 4.0) * 0.09
            # Smooth cycling through official swimming poses: swim1 -> prof1 -> swim2 -> prof2
            cycle = (t * 4.0) % 4.0
            idx_a = int(cycle)
            frac = cycle - idx_a
            names = ["swim1", "prof1", "swim2", "prof2"]
            p_a, p_b = names[idx_a], names[(idx_a + 1) % 4]
            blend = max(0.0, (frac - 0.65) / 0.35)
            prog_x = mx + 20.0
            wall_fade = 1.0
        elif ph < 0.78:
            t = (ph - 0.52) / 0.26
            mx = 846.0
            my = 124.0 + math.sin(t * math.pi * 2.0) * 7.0
            tilt = math.sin(t * math.pi * 2.0) * 0.03
            p_a, p_b = "prof1", "front"
            blend = min(1.0, t / 0.22) if t < 0.78 else max(0.0, (1.0 - t) / 0.22)
            prog_x = 9999.0
            wall_fade = 1.0
        elif ph < 0.90:
            t = (ph - 0.78) / 0.12
            mx = 846.0 + (1070.0 - 846.0) * (t * t)
            my = 124.0 + math.sin(t * math.pi * 2.0) * 8.0
            tilt = 0.08
            p_a, p_b, blend = "prof2", "prof2", 0.0
            prog_x = 9999.0
            wall_fade = max(0.0, 1.0 - t * 1.15)
        else:
            t = (ph - 0.90) / 0.10
            mx = -110.0 + (108.0 - (-110.0)) * (1.0 - (1.0 - t) ** 2)
            my = 124.0 + math.sin(t * math.pi * 2.0) * 6.0
            tilt = 0.06
            p_a, p_b, blend = "swim1", "swim1", 0.0
            prog_x = mx + 20.0
            wall_fade = 0.0

        # Subtle drifting sparkles matching Mona's exact palette
        for idx, (sx0, sy0, kind) in enumerate(motes):
            sx = int(sx0 + math.sin(ph * math.pi * 2 + idx * 1.2) * 10)
            sy = int(sy0 + math.cos(ph * math.pi * 2 + idx * 1.6) * 7)
            a = 0.22 + 0.44 * (0.5 + 0.5 * math.sin(ph * math.pi * 4 + idx * 1.9))
            mc = PINK if kind == 0 else (VIOLET if kind == 1 else (57, 211, 83))
            glow_disc(buf, sx, sy, 6, mc, a * 0.34)
            put_px(buf, sx, sy, mc[0], mc[1], mc[2], a)

        # Draw REAL 52x7 GitHub contribution wall smoothly lit as Mona swims past!
        for wi, col in enumerate(grid):
            tx = gx0 + wi * (cell + gap)
            dist_behind = prog_x - (tx + cell // 2)
            if ph < 0.52:
                if dist_behind < -28:
                    lit, pulse = 0.14, 0.0
                elif dist_behind < 24:
                    lit = 0.88
                    pulse = max(0.0, 1.0 - abs(dist_behind) / 26.0) * 0.85
                else:
                    lit, pulse = 0.94, 0.0
            elif ph < 0.78:
                sh = 0.5 + 0.5 * math.sin(ph * math.pi * 8 - wi * 0.20)
                lit = 0.82 + 0.18 * sh
                pulse = sh * 0.32
            elif ph < 0.90:
                lit = 0.14 + (0.90 - 0.14) * wall_fade
                pulse = 0.0
            else:
                lit, pulse = 0.14, 0.0

            for di, lvl in enumerate(col):
                ty = gy0 + di * (cell + gap)
                target = GH_GREENS[lvl]
                if lvl == 4 and (pulse > 0.30 or 0.52 <= ph < 0.78):
                    target = lerp_rgb(target, PINK, max(pulse * 0.55, 0.35 if ph >= 0.52 else 0.0))
                rgb = lerp_rgb(TILE_OFF, target, lit if lvl > 0 else 0.0)
                if lvl == 0 and pulse > 0.28:
                    rgb = lerp_rgb(rgb, (36, 30, 52), pulse * 0.55)
                fill_round_rect(buf, tx, ty, cell, cell, rgb[0], rgb[1], rgb[2], 1.0)
                if lvl >= 3 and lit > 0.68:
                    fill_round_rect(buf, tx, ty, cell, 1, min(255, rgb[0] + 40), min(255, rgb[1] + 40), min(255, rgb[2] + 32), 0.65)

        # Delicate sparkling trail behind Mona as she swims across!
        if ph < 0.52 or ph >= 0.78:
            for k in range(1, 6):
                tx_p = mx - 24 - k * 22
                ty_p = my + 12 + math.sin(fi * 0.2 + k) * 14
                if 10 < tx_p < SW - 10:
                    tc = VIOLET if k % 2 == 0 else PINK
                    ta = 0.72 - k * 0.12
                    glow_disc(buf, tx_p, ty_p, 8, tc, ta * 0.42)
                    fill_round_rect(buf, int(tx_p), int(ty_p), 3, 3, tc[0], tc[1], tc[2], ta)

        # Soft backlit studio aura behind Mona so her dark cat-ears pop effortlessly on #0d1117!
        if -80 < mx < SW + 80:
            glow_disc(buf, mx, my + 8, 86, VIOLET, 0.22)
            glow_disc(buf, mx + 6, my - 6, 62, PINK, 0.15)
            # Subtle warm rim arc when smiling at viewer
            ba, wa, ha = poses[p_a]
            bb, wb, hb = poses[p_b]
            sc = 1.0 + 0.04 * math.sin(ph * math.pi * 6)
            blit_rotated(buf, ba, wa, ha, mx, my, tilt, 1.0 - blend, sc)
            if blend > 0.01:
                blit_rotated(buf, bb, wb, hb, mx, my, tilt, blend, sc)

        write_png(frames_dir / f"f_{fi:03d}.png", buf, SW, SH)

    # Encode silky 24fps transparent animated WebP (< 4.5 MiB)
    for q in (84, 76, 68):
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                "-i", str(frames_dir / "f_%03d.png"),
                "-c:v", "libwebp_anim", "-lossless", "0", "-compression_level", "4",
                "-q:v", str(q), "-loop", "0", "-an", str(OUT_WEBP),
            ],
            check=True,
        )
        mib = OUT_WEBP.stat().st_size / (1024 * 1024)
        print(f"Encoded brand Mona 24fps WebP q={q} -> {mib:.2f} MiB", flush=True)
        if mib < 4.50:
            break

    # Verification contact sheet composited DIRECTLY on GitHub Dark #0d1117!
    sheet = ARTIFACT_DIR / "mona_brand_sheet.png"
    kf = [0, 32, 68, 92, 118, 140, 162, 184]
    sel = "+".join(f"eq(n,{k})" for k in kf)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-f", "lavfi", "-i", f"color=c=#0d1117:s={SW}x{SH}",
            "-filter_complex",
            f"[1:v][0:v]overlay=shortest=1,select='{sel}',scale=600:-1,tile=2x4",
            "-frames:v", "1", "-update", "1", str(sheet),
        ],
        check=True,
    )
    print(f"Saved {sheet}")


if __name__ == "__main__":
    main()
