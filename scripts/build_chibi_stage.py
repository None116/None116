#!/usr/bin/env python3
"""Build a wide, long, seamless GitHub-Dark (#0d1117) pixel-art chibi magic stage
(assets/chibi.webp) using the MIT-licensed chibi witch moveset from
Mayzmei/kiki-pixel-gif (idle -> basic spark -> attack burst -> emerald serpent
ultimate -> calm idle) casting magic waves onto None116's real 52x7 GitHub
contribution grid (data/stats.json)!

Uses pure Python border flood-fill (preserving white shirt collar & eye shines)
+ 1px halo defringe so the sprites sit seamlessly on #0d1117 with zero white edge.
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
SPRITE_DIR = ROOT.parent / "kiki_refs"
OUT_WEBP = ROOT / "assets" / "chibi.webp"
WORK = ROOT.parent / "chibi_stage_build"
ARTIFACT_DIR = Path(r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0")

SW, SH = 960, 260
SPR_SZ = 236
SPR_X = 48
SPR_Y = 12
FPS = 8  # crisp classic pixel-art anime cadence (80 frames = 10.0s; repeat idle/hold = 12.0s)

BG = (13, 17, 23)       # #0d1117 exact GitHub Dark
FLOOR = (33, 38, 45)    # #21262d
FLOOR2 = (22, 27, 34)   # #161b22
TILE_OFF = (22, 27, 34) # #161b22
GH_GREENS = [
    (22, 27, 34),   # 0: #161b22
    (14, 68, 41),   # 1: #0e4429
    (0, 109, 50),   # 2: #006d32
    (38, 166, 65),  # 3: #26a641
    (57, 211, 83),  # 4: #39d353
]


def load_grid() -> list[list[int]]:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    weeks = s["contributions"].get("weeks", [])
    grid: list[list[int]] = []
    for w in weeks[-52:]:
        col: list[int] = []
        for _dt, cnt in w:
            if cnt == 0:
                lvl = 0
            elif cnt < 8:
                lvl = 1
            elif cnt < 20:
                lvl = 2
            elif cnt < 40:
                lvl = 3
            else:
                lvl = 4
            col.append(lvl)
        while len(col) < 7:
            col.append(0)
        grid.append(col[:7])
    return grid


def extract_frames(gif_path: Path, sz: int, flood_white: bool) -> list[bytearray]:
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(gif_path),
            "-fps_mode", "passthrough",
            "-vf", f"scale={sz}:{sz}:flags=neighbor",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]
    )
    frame_bytes = sz * sz * 4
    n = len(raw) // frame_bytes
    frames: list[bytearray] = []
    for i in range(n):
        buf = bytearray(raw[i * frame_bytes:(i + 1) * frame_bytes])
        if flood_white:
            remove_outer_white(buf, sz, sz)
        frames.append(buf)
    print(f"  {gif_path.name}: {len(frames)} unique frames", flush=True)
    return frames


def remove_outer_white(buf: bytearray, w: int, h: int) -> None:
    """4-connected flood-fill from image borders to remove connected near-white bg
    WITHOUT touching her white collar, socks, or sparkling eye catchlights!"""
    def is_bg_cand(idx: int) -> bool:
        a = buf[idx + 3]
        if a < 16:
            return True
        r, g, b = buf[idx], buf[idx + 1], buf[idx + 2]
        return r >= 232 and g >= 232 and b >= 232 and max(r, g, b) - min(r, g, b) <= 22

    vis = bytearray(w * h)
    q: collections.deque[int] = collections.deque()

    for x in range(w):
        for y in (0, h - 1):
            p = y * w + x
            if not vis[p] and is_bg_cand(p * 4):
                vis[p] = 1
                q.append(p)
    for y in range(h):
        for x in (0, w - 1):
            p = y * w + x
            if not vis[p] and is_bg_cand(p * 4):
                vis[p] = 1
                q.append(p)

    while q:
        p = q.popleft()
        buf[p * 4 + 3] = 0
        x = p % w
        y = p // w
        if x > 0:
            np = p - 1
            if not vis[np] and is_bg_cand(np * 4):
                vis[np] = 1; q.append(np)
        if x + 1 < w:
            np = p + 1
            if not vis[np] and is_bg_cand(np * 4):
                vis[np] = 1; q.append(np)
        if y > 0:
            np = p - w
            if not vis[np] and is_bg_cand(np * 4):
                vis[np] = 1; q.append(np)
        if y + 1 < h:
            np = p + w
            if not vis[np] and is_bg_cand(np * 4):
                vis[np] = 1; q.append(np)

    # Soft 1px defringe on bright pixels directly touching newly transparent edge
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            p = y * w + x
            i = p * 4
            if buf[i + 3] == 0:
                continue
            adj_t = (buf[(p - 1) * 4 + 3] == 0 or buf[(p + 1) * 4 + 3] == 0 or
                     buf[(p - w) * 4 + 3] == 0 or buf[(p + w) * 4 + 3] == 0)
            if adj_t:
                r, g, b = buf[i], buf[i + 1], buf[i + 2]
                lum = (r + g + b) / 3.0
                if lum > 175:
                    # Blend edge gently toward dark outline so zero white halo appears on #0d1117!
                    k = max(0.0, 1.0 - (lum - 175) / 85.0)
                    buf[i] = int(r * k * 0.65)
                    buf[i + 1] = int(g * k * 0.65)
                    buf[i + 2] = int(b * k * 0.65)
                    buf[i + 3] = int(buf[i + 3] * max(0.35, k))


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


def fill_rect_blend(dst: bytearray, dw: int, dh: int, x: int, y: int, rw: int, rh: int, r: int, g: int, b: int, a: float = 1.0) -> None:
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dw, x + rw), min(dh, y + rh)
    ia = 1.0 - a
    for yy in range(y0, y1):
        row = yy * dw * 4
        for xx in range(x0, x1):
            i = row + xx * 4
            if a >= 0.999:
                dst[i] = r; dst[i + 1] = g; dst[i + 2] = b; dst[i + 3] = 255
            else:
                out_a = a + (dst[i + 3] / 255.0) * ia
                if out_a > 0.001:
                    da = dst[i + 3] / 255.0
                    dst[i] = int((dst[i] * da * ia + r * a) / out_a)
                    dst[i + 1] = int((dst[i + 1] * da * ia + g * a) / out_a)
                    dst[i + 2] = int((dst[i + 2] * da * ia + b * a) / out_a)
                    dst[i + 3] = int(min(1.0, out_a) * 255)


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


def blit_rgba(dst: bytearray, dw: int, dh: int, src: bytearray, sw: int, sh: int, dx: int, dy: int) -> None:
    for y in range(sh):
        ty = dy + y
        if ty < 0 or ty >= dh:
            continue
        srow = y * sw * 4
        drow = ty * dw * 4
        for x in range(sw):
            tx = dx + x
            if tx < 0 or tx >= dw:
                continue
            si = srow + x * 4
            sa = src[si + 3]
            if sa == 0:
                continue
            di = drow + tx * 4
            if sa == 255:
                dst[di] = src[si]
                dst[di + 1] = src[si + 1]
                dst[di + 2] = src[si + 2]
                dst[di + 3] = 255
            else:
                a = sa / 255.0
                da = dst[di + 3] / 255.0
                ia = 1.0 - a
                out_a = a + da * ia
                if out_a > 0.001:
                    dst[di] = int((dst[di] * da * ia + src[si] * a) / out_a)
                    dst[di + 1] = int((dst[di + 1] * da * ia + src[si + 1] * a) / out_a)
                    dst[di + 2] = int((dst[di + 2] * da * ia + src[si + 2] * a) / out_a)
                    dst[di + 3] = int(min(1.0, out_a) * 255)


def apply_rounded_corners(buf: bytearray, w: int, h: int, rad: int = 12) -> None:
    for y in range(rad):
        for x in range(rad):
            dist = math.hypot(rad - 0.5 - x, rad - 0.5 - y)
            if dist > rad - 0.5:
                alpha = int(max(0.0, min(1.0, (rad + 0.5 - dist))) * 255)
                for (px, py) in ((x, y), (w - 1 - x, y), (x, h - 1 - y), (w - 1 - x, h - 1 - y)):
                    buf[(py * w + px) * 4 + 3] = alpha


def main() -> None:
    grid = load_grid()
    print("Extracting & defringing sprites...", flush=True)
    f_idle = extract_frames(SPRITE_DIR / "mv_idle.gif", SPR_SZ, flood_white=True)
    f_basic = extract_frames(SPRITE_DIR / "mv_basic.gif", SPR_SZ, flood_white=True)
    f_atk = extract_frames(SPRITE_DIR / "malfoid_attack.gif", SPR_SZ, flood_white=False)
    f_ult = extract_frames(SPRITE_DIR / "mv_ultimate.gif", SPR_SZ, flood_white=True)

    # Long, varied, seamless 96-frame story loop (12.0s @ 8 fps):
    #   0-15  : calm idle twirling wand (grid resting dark)
    #   16-31 : basic emerald spark flick (first wave ripples across grid!)
    #   32-47 : idle breather holding half-lit shimmering wall
    #   48-63 : dynamic whip-cast magic burst (wave lights May peak!)
    #   64-79 : ULTIMATE emerald serpent surge (FULL 2026 grid blazing bright!)
    #   80-95 : calm idle exhale fading grid gently back to resting dark -> seamless loop!
    # Cap each move gracefully at 16 frames just in case any source GIF has extra duplicates
    f_idle = f_idle[:16]
    f_basic = f_basic[:16]
    f_atk = f_atk[:16]
    f_ult = f_ult[:16]
    seq: list[tuple[str, bytearray]] = []
    for f in f_idle:  seq.append(("idle0", f))
    for f in f_basic: seq.append(("basic", f))
    for f in f_idle:  seq.append(("idle1", f))
    for f in f_atk:   seq.append(("atk", f))
    for f in f_ult:   seq.append(("ult", f))
    for f in f_idle:  seq.append(("idle2", f))
    total = len(seq)  # 96 frames = 12.0s!

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Subtle ambient twinkling stars (fixed positions)
    stars = [
        (338, 28), (412, 46), (520, 22), (618, 38), (740, 24),
        (824, 42), (910, 26), (370, 210), (490, 224), (860, 216),
    ]

    # Contribution wall placement right across from the chibi witch!
    gx0, gy0 = 336, 94
    cell, gap = 8, 3  # 52*11 = 572px wide -> 336..908!

    for fi, (phase, spr) in enumerate(seq):
        # True transparent sky so chibi literally stands directly on GitHub's native README card (ZERO dark box seam!)
        buf = bytearray([0, 0, 0, 0]) * (SW * SH)

        # Subtle grounded dark pixel floor strip with soft rounded bottom corners
        fill_rect_blend(buf, SW, SH, 0, 232, SW, 1, FLOOR[0], FLOOR[1], FLOOR[2], 1.0)
        fill_rect_blend(buf, SW, SH, 0, 233, SW, SH - 233, FLOOR2[0], FLOOR2[1], FLOOR2[2], 1.0)

        # Subtle emerald ambient floor glow underneath her boots when casting!
        cast_pow = 0.0
        if phase == "basic": cast_pow = 0.35
        elif phase == "idle1": cast_pow = 0.16
        elif phase == "atk": cast_pow = 0.58
        elif phase == "ult": cast_pow = 0.85
        elif phase == "idle2": cast_pow = 0.35 * max(0.0, 1.0 - (fi - 80) / 15.0)

        if cast_pow > 0.02:
            cx_f = SPR_X + SPR_SZ // 2
            for rad, alpha in ((98, 0.07), (64, 0.12), (34, 0.18)):
                fill_rect_blend(buf, SW, SH, cx_f - rad, 229, rad * 2, 4, 63, 185, 80, alpha * cast_pow)

        # Gentle twinkling stars
        for si, (sx, sy) in enumerate(stars):
            tw = (fi + si * 5) % 16
            if tw < 10:
                c = (57, 211, 83) if (phase == "ult" and si % 2 == 0) else (48, 54, 61) if tw < 6 else (88, 166, 255)
                fill_rect_blend(buf, SW, SH, sx, sy, 2, 2, c[0], c[1], c[2], 0.65)

        # Subtle 1px dark shadow ellipse on floor under her boots
        fill_rect_blend(buf, SW, SH, SPR_X + 74, 231, 88, 3, 5, 8, 12, 0.55)

        # Wave illumination across None116's REAL 52x7 GitHub contribution wall!
        wave_x = -1.0
        base_lit = 0.14
        if phase == "idle0":
            base_lit = 0.14
        elif phase == "basic":
            wave_x = (fi - 16) / 15.0 * 1.15
            base_lit = 0.28
        elif phase == "idle1":
            base_lit = 0.36
        elif phase == "atk":
            wave_x = (fi - 48) / 15.0 * 1.25
            base_lit = 0.52
        elif phase == "ult":
            wave_x = (fi - 64) / 15.0 * 1.20
            base_lit = 0.96
        elif phase == "idle2":
            t_out = (fi - 80) / 15.0
            base_lit = 0.96 * (1.0 - t_out) + 0.14 * t_out

        for wi, col in enumerate(grid):
            wn = wi / max(1, len(grid) - 1)
            # Traveling bright magic wave front
            pulse = 0.0
            if wave_x >= 0.0:
                pulse = math.exp(-((wn - wave_x) / 0.14) ** 2) * 0.85
            lit = min(1.0, base_lit + pulse)
            tx = gx0 + wi * (cell + gap)
            for di, lvl in enumerate(col):
                ty = gy0 + di * (cell + gap)
                target = GH_GREENS[lvl]
                # Peak commit days subtly glint warm #f78166 coral-amber right at ultimate crest!
                if lvl == 4 and phase == "ult" and pulse > 0.35:
                    target = lerp_rgb(target, (247, 129, 102), pulse * 0.55)
                col_rgb = lerp_rgb(TILE_OFF, target, lit if lvl > 0 else 0.0)
                if lvl == 0 and pulse > 0.25:
                    col_rgb = lerp_rgb(col_rgb, (28, 42, 34), pulse * 0.55)
                fill_rect_blend(buf, SW, SH, tx, ty, cell, cell, col_rgb[0], col_rgb[1], col_rgb[2], 1.0)
                # Subtle bright pixel rim highlight on active lit tiles
                if lvl >= 3 and lit > 0.65:
                    fill_rect_blend(buf, SW, SH, tx, ty, cell, 1, min(255, col_rgb[0] + 35), min(255, col_rgb[1] + 35), min(255, col_rgb[2] + 25), 0.55)

        # Tiny pixel emerald magic sparks shooting from wand toward contribution wall during spells!
        if phase in ("basic", "atk", "ult"):
            lp = (fi % 16) / 15.0
            n_sp = 4 if phase == "basic" else (7 if phase == "atk" else 11)
            for k in range(n_sp):
                t_p = (lp + k * 0.13) % 1.0
                sx = int(218 + t_p * 260)
                sy = int(124 + math.sin(t_p * 7.0 + k * 1.9) * 28)
                sc = (247, 129, 102) if (phase == "ult" and k % 4 == 0) else (57, 211, 83)
                fill_rect_blend(buf, SW, SH, sx, sy, 3 if k % 2 == 0 else 2, 3 if k % 2 == 0 else 2, sc[0], sc[1], sc[2], 0.92 * (1.0 - t_p * 0.7))

        # Blit crisp pixel-art chibi witch right on the stage!
        blit_rgba(buf, SW, SH, spr, SPR_SZ, SPR_SZ, SPR_X, SPR_Y)

        # Clean rounded transparent corners matching opus.webp directly above!
        apply_rounded_corners(buf, SW, SH, 12)
        write_png(frames_dir / f"f_{fi:03d}.png", buf, SW, SH)

    # Encode crisp animated WebP (lossless keeps exact RGB + alpha with ZERO dark box shift!)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-c:v", "libwebp_anim", "-lossless", "1", "-compression_level", "4",
            "-loop", "0", "-an", str(OUT_WEBP),
        ],
        check=True,
    )
    mib = OUT_WEBP.stat().st_size / (1024 * 1024)
    print(f"Saved {OUT_WEBP} ({SW}x{SH}, {total}f @{FPS}fps = {total/FPS:.1f}s) -> {mib:.2f} MiB", flush=True)

    # Extract 8-frame contact sheet across ALL story beats!
    sheet = ARTIFACT_DIR / "chibi_stage_sheet.png"
    kf = [4, 22, 34, 54, 70, 72, 75, 90]
    sel = "+".join(f"eq(n,{k})" for k in kf)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-vf", f"select='{sel}',scale=600:-1,tile=2x4",
            "-frames:v", "1", "-update", "1", str(sheet),
        ],
        check=True,
    )
    print(f"Saved {sheet}")


if __name__ == "__main__":
    main()
