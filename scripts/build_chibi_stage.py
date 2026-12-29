#!/usr/bin/env python3
"""Build an upgraded, long, lively GitHub-Dark pixel-art chibi magic stage
(assets/chibi_v2.webp) using the MIT-licensed chibi witch moveset from
Mayzmei/kiki-pixel-gif (idle -> basic bolt -> lunge attack -> emerald serpent
ultimate -> calm idle) casting live magic VFX onto None116's real 52x7 GitHub
contribution wall (data/stats.json).

V2 upgrades:
  - True transparent sky (RGBA 0,0,0,0) + lossless animated WebP -> ZERO box seam!
  - Smart trapped-white pocket cleanup (clears hair/robe curl triangles, keeps collar/eyes)
  - Real anime anticipation/hitstop variable frame durations (not robotic flat fps!)
  - Lunge/recoil X choreography + micro commit-wall shake on spell impact
  - Connecting wand-to-wall emerald bolts, white-core shockwave, & dual-tone dragon surge
  - Layered pixel stone terrace floor, swaying moss tufts, warm flickering #f78166 lantern,
    drifting fireflies, and subtle boot/tile floor reflections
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
OUT_WEBP = ROOT / "assets" / "chibi_v2.webp"
WORK = ROOT.parent / "chibi_v2_build"
ARTIFACT_DIR = Path(r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0")

SW, SH = 960, 260
SPR_SZ = 236
SPR_Y = 12

FLOOR = (33, 38, 45)      # #21262d
FLOOR_HI = (48, 54, 61)   # #30363d
FLOOR2 = (22, 27, 34)     # #161b22
TILE_OFF = (22, 27, 34)   # #161b22
CORAL = (247, 129, 102)   # #f78166 GitHub Overview accent
GOLD = (242, 204, 96)     # #f2cc60 warm lantern core
GH_GREENS = [
    (22, 27, 34),   # 0: #161b22
    (14, 68, 41),   # 1: #0e4429
    (0, 109, 50),   # 2: #006d32
    (38, 166, 65),  # 3: #26a641
    (57, 211, 83),  # 4: #39d353
]

# Authentic anime anticipation/hitstop timing (seconds per frame) from kiki-pixel-gif
DUR_IDLE = [0.15] * 16
DUR_BASIC = [0.22, 0.16, 0.11, 0.10, 0.08, 0.08, 0.09, 0.22, 0.10, 0.10, 0.10, 0.11, 0.12, 0.13, 0.16, 0.22]
DUR_ATK = [0.18, 0.12, 0.10, 0.09, 0.08, 0.08, 0.09, 0.20, 0.10, 0.10, 0.11, 0.12, 0.13, 0.14, 0.16, 0.20]
DUR_ULT = [0.22, 0.13, 0.13, 0.16, 0.18, 0.10, 0.09, 0.10, 0.30, 0.12, 0.12, 0.13, 0.13, 0.14, 0.16, 0.22]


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


def extract_frames(gif_path: Path, sz: int, flood_white: bool, clear_pockets: bool) -> list[bytearray]:
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(gif_path),
            "-fps_mode", "passthrough",
            "-vf", f"scale={sz}:{sz}:flags=neighbor",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]
    )
    frame_bytes = sz * sz * 4
    n = min(16, len(raw) // frame_bytes)
    frames: list[bytearray] = []
    for i in range(n):
        buf = bytearray(raw[i * frame_bytes:(i + 1) * frame_bytes])
        if flood_white:
            remove_outer_white(buf, sz, sz, clear_pockets=clear_pockets)
        frames.append(buf)
    print(f"  {gif_path.name}: {len(frames)} frames", flush=True)
    return frames


def remove_outer_white(buf: bytearray, w: int, h: int, clear_pockets: bool = True) -> None:
    def is_bg_cand(idx: int) -> bool:
        if buf[idx + 3] < 16:
            return True
        r, g, b = buf[idx], buf[idx + 1], buf[idx + 2]
        return r >= 232 and g >= 232 and b >= 232 and max(r, g, b) - min(r, g, b) <= 22

    vis = bytearray(w * h)
    q: collections.deque[int] = collections.deque()

    for x in range(w):
        for y in (0, h - 1):
            p = y * w + x
            if not vis[p] and is_bg_cand(p * 4):
                vis[p] = 1; q.append(p)
    for y in range(h):
        for x in (0, w - 1):
            p = y * w + x
            if not vis[p] and is_bg_cand(p * 4):
                vis[p] = 1; q.append(p)

    while q:
        p = q.popleft()
        buf[p * 4 + 3] = 0
        x, y = p % w, p // w
        if x > 0 and not vis[p - 1] and is_bg_cand((p - 1) * 4):
            vis[p - 1] = 1; q.append(p - 1)
        if x + 1 < w and not vis[p + 1] and is_bg_cand((p + 1) * 4):
            vis[p + 1] = 1; q.append(p + 1)
        if y > 0 and not vis[p - w] and is_bg_cand((p - w) * 4):
            vis[p - w] = 1; q.append(p - w)
        if y + 1 < h and not vis[p + w] and is_bg_cand((p + w) * 4):
            vis[p + w] = 1; q.append(p + w)

    # Clear enclosed pure-white curl gaps inside hair/robe WITHOUT touching eyes or shirt collar!
    if clear_pockets:
        pvis = bytearray(w * h)
        for y in range(h):
            for x in range(w):
                p = y * w + x
                i = p * 4
                if pvis[p] or buf[i + 3] == 0:
                    continue
                r, g, b = buf[i], buf[i + 1], buf[i + 2]
                if not (r >= 244 and g >= 244 and b >= 244 and max(r, g, b) - min(r, g, b) <= 14):
                    continue
                dq: collections.deque[int] = collections.deque([p])
                pvis[p] = 1
                pts: list[tuple[int, int]] = []
                touches_skin = False
                while dq:
                    c = dq.popleft()
                    cx, cy = c % w, c // w
                    pts.append((cx, cy))
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h:
                            np = ny * w + nx
                            ni = np * 4
                            if buf[ni + 3] > 0:
                                nr, ng, nb = buf[ni], buf[ni + 1], buf[ni + 2]
                                if nr > 210 and ng < 210 and nr - nb > 28:
                                    touches_skin = True
                                if not pvis[np] and nr >= 242 and ng >= 242 and nb >= 242 and max(nr, ng, nb) - min(nr, ng, nb) <= 16:
                                    pvis[np] = 1; dq.append(np)
                if len(pts) >= 16 and not touches_skin:
                    avg_y = sum(t[1] for t in pts) / len(pts)
                    avg_x = sum(t[0] for t in pts) / len(pts)
                    # Keep center shirt/collar zone safe; clear outer hair/robe gaps!
                    in_shirt = (90 <= avg_x <= 136 and 100 <= avg_y <= 150)
                    if not in_shirt and (avg_y >= 110 or avg_x <= 68 or avg_x >= 152):
                        for (px, py) in pts:
                            buf[(py * w + px) * 4 + 3] = 0

    # Soft 1px defringe on bright edge pixels touching transparent background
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


def put_px(dst: bytearray, dw: int, dh: int, x: int, y: int, r: int, g: int, b: int, a: float) -> None:
    if not (0 <= x < dw and 0 <= y < dh) or a <= 0.002:
        return
    i = (y * dw + x) * 4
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


def fill_rect(dst: bytearray, dw: int, dh: int, x: int, y: int, rw: int, rh: int, r: int, g: int, b: int, a: float = 1.0) -> None:
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dw, x + rw), min(dh, y + rh)
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            put_px(dst, dw, dh, xx, yy, r, g, b, a)


def draw_glow_disc(dst: bytearray, dw: int, dh: int, cx: float, cy: float, rad: float, rgb: tuple[int, int, int], max_a: float) -> None:
    r_i = int(rad) + 1
    for yy in range(max(0, int(cy) - r_i), min(dh, int(cy) + r_i + 1)):
        for xx in range(max(0, int(cx) - r_i), min(dw, int(cx) + r_i + 1)):
            d = math.hypot(xx - cx, yy - cy)
            if d < rad:
                k = (1.0 - d / rad) ** 2.0
                put_px(dst, dw, dh, xx, yy, rgb[0], rgb[1], rgb[2], max_a * k)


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


def apply_rounded_bottom(buf: bytearray, w: int, h: int, rad: int = 12) -> None:
    for y in range(rad):
        for x in range(rad):
            dist = math.hypot(rad - 0.5 - x, rad - 0.5 - y)
            if dist > rad - 0.5:
                alpha = max(0.0, min(1.0, (rad + 0.5 - dist)))
                for (px, py) in ((x, h - 1 - y), (w - 1 - x, h - 1 - y)):
                    i = (py * w + px) * 4
                    buf[i + 3] = int(buf[i + 3] * alpha)


def draw_lantern(buf: bytearray, fi: int) -> None:
    """Cozy pixel-art post lantern at right end glowing warm coral-amber #f78166!"""
    lx, base_y = 924, 232
    flicker = 0.85 + 0.15 * math.sin(fi * 0.9) + 0.08 * math.cos(fi * 2.1)
    # Soft warm halo behind glass
    draw_glow_disc(buf, SW, SH, lx + 4, base_y - 36, 44, CORAL, 0.22 * flicker)
    draw_glow_disc(buf, SW, SH, lx + 4, base_y - 36, 18, GOLD, 0.34 * flicker)
    # Iron post + cap + warm lantern housing
    fill_rect(buf, SW, SH, lx + 3, base_y - 32, 2, 32, 48, 54, 61, 1.0)
    fill_rect(buf, SW, SH, lx + 1, base_y - 3, 6, 3, 33, 38, 45, 1.0)
    fill_rect(buf, SW, SH, lx, base_y - 42, 8, 2, 48, 54, 61, 1.0)
    fill_rect(buf, SW, SH, lx + 2, base_y - 44, 4, 2, 60, 68, 76, 1.0)
    fill_rect(buf, SW, SH, lx + 1, base_y - 40, 6, 8, 247, 129, 102, 0.95)
    fill_rect(buf, SW, SH, lx + 2, base_y - 38, 4, 4, 255, 224, 150, 0.98)
    # Soft warm pool reflected on stone terrace floor
    draw_glow_disc(buf, SW, SH, lx + 4, base_y + 4, 34, CORAL, 0.14 * flicker)


def draw_terrace_floor(buf: bytearray, fi: int) -> None:
    floor_y = 232
    # Crisp 2px top curb highlighting stone terrace
    fill_rect(buf, SW, SH, 0, floor_y, SW, 1, FLOOR_HI[0], FLOOR_HI[1], FLOOR_HI[2], 1.0)
    fill_rect(buf, SW, SH, 0, floor_y + 1, SW, 2, FLOOR[0], FLOOR[1], FLOOR[2], 1.0)
    fill_rect(buf, SW, SH, 0, floor_y + 3, SW, SH - floor_y - 3, FLOOR2[0], FLOOR2[1], FLOOR2[2], 1.0)
    # Subtle stone flagstone seams for handcrafted pixel texture
    for tx in range(18, SW, 48):
        fill_rect(buf, SW, SH, tx, floor_y + 3, 1, 10, 14, 18, 23, 0.75)
        fill_rect(buf, SW, SH, tx + 24, floor_y + 13, 1, 15, 14, 18, 23, 0.75)
    fill_rect(buf, SW, SH, 0, floor_y + 13, SW, 1, 30, 36, 44, 0.85)
    # Cute tiny swaying pixel moss/grass tufts tucked along curb!
    tufts = [18, 28, 294, 306, 512, 742, 898, 908]
    sway = 1 if (fi // 6) % 2 == 0 else 0
    for ti, gx in enumerate(tufts):
        col1 = (38, 166, 65) if ti % 2 == 0 else (14, 68, 41)
        col2 = (57, 211, 83) if ti % 3 == 0 else (38, 166, 65)
        fill_rect(buf, SW, SH, gx, floor_y - 2, 2, 2, col1[0], col1[1], col1[2], 1.0)
        fill_rect(buf, SW, SH, gx + 1 + sway, floor_y - 4, 2, 2, col2[0], col2[1], col2[2], 0.92)


def main() -> None:
    grid = load_grid()
    print("Extracting & cleaning sprites...", flush=True)
    f_idle = extract_frames(SPRITE_DIR / "mv_idle.gif", SPR_SZ, flood_white=True, clear_pockets=True)
    f_basic = extract_frames(SPRITE_DIR / "mv_basic.gif", SPR_SZ, flood_white=True, clear_pockets=True)
    f_atk = extract_frames(SPRITE_DIR / "malfoid_attack.gif", SPR_SZ, flood_white=False, clear_pockets=False)
    f_ult = extract_frames(SPRITE_DIR / "mv_ultimate.gif", SPR_SZ, flood_white=True, clear_pockets=True)

    # Full dramatic choreographed sequence (96 unique frames, ~13.4s with variable anime hitstop timing!)
    seq: list[tuple[str, int, bytearray, float]] = []
    for i, f in enumerate(f_idle):  seq.append(("idle0", i, f, DUR_IDLE[i]))
    for i, f in enumerate(f_basic): seq.append(("basic", i, f, DUR_BASIC[i]))
    for i, f in enumerate(f_idle):  seq.append(("idle1", i, f, DUR_IDLE[i]))
    for i, f in enumerate(f_atk):   seq.append(("atk", i, f, DUR_ATK[i]))
    for i, f in enumerate(f_ult):   seq.append(("ult", i, f, DUR_ULT[i]))
    for i, f in enumerate(f_idle):  seq.append(("idle2", i, f, DUR_IDLE[i]))
    total = len(seq)
    total_s = sum(d for *_r, d in seq)

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Subtle drifting firefly positions
    flies = [
        (360, 180, 0), (470, 52, 1), (560, 198, 2), (650, 44, 3),
        (760, 188, 0), (850, 58, 1), (310, 82, 2), (912, 148, 3),
    ]

    gx0_base, gy0_base = 338, 92
    cell, gap = 8, 3

    concat_lines: list[str] = []
    for fi, (phase, local_i, spr, dur) in enumerate(seq):
        # True transparent sky -> sits directly on GitHub #0d1117 / Dimmed / Light card with ZERO seam!
        buf = bytearray(4 * SW * SH)

        # Choreographed X lunge & recoil (living animation instead of standing frozen at x=48!)
        lp = local_i / 15.0
        spr_x = 48
        if phase == "basic":
            spr_x = int(48 + 18 * math.sin(lp * math.pi))
        elif phase == "idle1":
            spr_x = 50
        elif phase == "atk":
            spr_x = int(50 + 34 * math.sin(lp * math.pi) ** 0.7)
        elif phase == "ult":
            # Dramatic recoil as emerald dragon erupts!
            spr_x = int(60 - 16 * math.sin(lp * math.pi))
        elif phase == "idle2":
            spr_x = int(48 + 2 * (1.0 - lp))

        # Micro 2px horizontal shake on the commit wall right at spell impact!
        shake_x = 0
        if (phase == "atk" and local_i in (6, 7, 8)) or (phase == "ult" and local_i in (7, 8, 9, 10)):
            shake_x = 2 if local_i % 2 == 0 else -2
        gx0, gy0 = gx0_base + shake_x, gy0_base

        # Soft drifting fireflies in upper sky (warm coral #f78166 + emerald #39d353 + blue #58a6ff)
        for idx, (fx0, fy0, kind) in enumerate(flies):
            fx = int(fx0 + math.sin(fi * 0.14 + idx * 1.3) * 14)
            fy = int(fy0 + math.cos(fi * 0.11 + idx * 1.7) * 9)
            a = 0.25 + 0.55 * (0.5 + 0.5 * math.sin(fi * 0.28 + idx * 2.1))
            fc = CORAL if kind == 0 else ((57, 211, 83) if kind == 1 else (88, 166, 255))
            draw_glow_disc(buf, SW, SH, fx, fy, 6, fc, a * 0.35)
            put_px(buf, SW, SH, fx, fy, fc[0], fc[1], fc[2], a)
            put_px(buf, SW, SH, fx + 1, fy, fc[0], fc[1], fc[2], a * 0.8)

        # Layered pixel terrace floor + lantern
        draw_terrace_floor(buf, fi)
        draw_lantern(buf, fi)

        # Dynamic floor shadow & emerald ambient pool beneath chibi boots
        cast_pow = {
            "idle0": 0.08, "basic": 0.45, "idle1": 0.20,
            "atk": 0.72, "ult": 1.0, "idle2": 0.40 * (1.0 - lp),
        }[phase]
        draw_glow_disc(buf, SW, SH, spr_x + 118, 232, 86, (57, 211, 83), 0.16 * cast_pow)
        fill_rect(buf, SW, SH, spr_x + 74, 231, 88, 3, 5, 8, 12, 0.55)

        # Compute live illumination wave sweeping across real 52x7 GitHub commit wall
        wave_x = -1.0
        base_lit = 0.16
        if phase == "idle0":
            base_lit = 0.16 + 0.05 * math.sin(lp * math.pi * 2)
        elif phase == "basic":
            wave_x = max(-0.2, (lp - 0.16) * 1.45)
            base_lit = 0.30
        elif phase == "idle1":
            base_lit = 0.38
        elif phase == "atk":
            wave_x = max(-0.2, (lp - 0.12) * 1.50)
            base_lit = 0.56
        elif phase == "ult":
            wave_x = max(-0.2, (lp - 0.08) * 1.38)
            base_lit = 1.00
        elif phase == "idle2":
            base_lit = 1.00 * (1.0 - lp) + 0.16 * lp

        for wi, col in enumerate(grid):
            wn = wi / max(1, len(grid) - 1)
            pulse = 0.0
            if wave_x >= 0.0:
                pulse = math.exp(-((wn - wave_x) / 0.13) ** 2) * 0.92
            lit = min(1.0, base_lit + pulse)
            tx = gx0 + wi * (cell + gap)
            for di, lvl in enumerate(col):
                ty = gy0 + di * (cell + gap)
                target = GH_GREENS[lvl]
                if lvl == 4 and phase in ("atk", "ult") and pulse > 0.30:
                    target = lerp_rgb(target, CORAL, pulse * 0.68)
                elif pulse > 0.65 and lvl >= 2:
                    target = lerp_rgb(target, (215, 255, 222), (pulse - 0.65) * 1.4)
                rgb = lerp_rgb(TILE_OFF, target, lit if lvl > 0 else 0.0)
                if lvl == 0 and pulse > 0.28:
                    rgb = lerp_rgb(rgb, (34, 52, 42), pulse * 0.55)
                fill_rect(buf, SW, SH, tx, ty, cell, cell, rgb[0], rgb[1], rgb[2], 1.0)
                if lvl >= 3 and lit > 0.62:
                    fill_rect(buf, SW, SH, tx, ty, cell, 1, min(255, rgb[0] + 42), min(255, rgb[1] + 42), min(255, rgb[2] + 30), 0.72)

        # Connecting dramatic magic VFX from wand tip right into the contribution wall!
        if phase == "basic" and 0.18 <= lp <= 0.78:
            bp = (lp - 0.18) / 0.60
            bx = spr_x + 178 + bp * 420
            by = 128 + math.sin(bp * math.pi * 2) * 8
            draw_glow_disc(buf, SW, SH, bx, by, 22, (57, 211, 83), 0.52 * (1.0 - bp * 0.4))
            draw_glow_disc(buf, SW, SH, bx, by, 7, (240, 255, 240), 0.92)
            # Crisp trailing emerald bolt pixels
            for tr in range(1, 6):
                fill_rect(buf, SW, SH, int(bx - tr * 11), int(by + math.sin(tr) * 2), 6 - tr, 3, 57, 211, 83, 0.75 - tr * 0.12)
        elif phase == "atk" and 0.15 <= lp <= 0.85:
            ap = (lp - 0.15) / 0.70
            # Sweeping horizontal emerald beam + bright white core slicing straight across wall!
            bx_head = int(spr_x + 188 + ap * 680)
            bx_tail = int(max(spr_x + 168, bx_head - 190))
            for xx in range(bx_tail, min(915, bx_head), 3):
                t_b = (xx - bx_tail) / max(1, bx_head - bx_tail)
                put_px(buf, SW, SH, xx, 128, 57, 211, 83, t_b * 0.82)
                fill_rect(buf, SW, SH, xx, 125, 3, 7, 57, 211, 83, t_b * 0.28)
                fill_rect(buf, SW, SH, xx, 127, 3, 2, 235, 255, 238, t_b * 0.85)
            draw_glow_disc(buf, SW, SH, min(910, bx_head), 128, 30, (57, 211, 83), 0.55)
        elif phase == "ult":
            # Cascading dual-tone emerald + #f78166 coral-amber dragon embers streaming across wall!
            for k in range(16):
                tp = (lp * 1.4 + k * 0.08) % 1.0
                ex = int(spr_x + 195 + tp * 680)
                ey = int(112 + math.sin(tp * 6.5 + k * 1.4) * 42)
                ec = CORAL if k % 4 == 0 else (GOLD if k % 7 == 0 else (57, 211, 83))
                draw_glow_disc(buf, SW, SH, ex, ey, 9, ec, 0.34 * (1.0 - tp * 0.6))
                fill_rect(buf, SW, SH, ex, ey, 3 if k % 2 == 0 else 2, 3 if k % 2 == 0 else 2, ec[0], ec[1], ec[2], 0.95 * (1.0 - tp * 0.5))

        # Blit crisp pixel-art chibi witch right onto the terrace!
        blit_rgba(buf, SW, SH, spr, SPR_SZ, SPR_SZ, spr_x, SPR_Y)

        # Round ONLY bottom corners cleanly (top sky is already 100% transparent!)
        apply_rounded_bottom(buf, SW, SH, 12)
        fpath = frames_dir / f"f_{fi:03d}.png"
        write_png(fpath, buf, SW, SH)
        concat_lines.append(f"file '{fpath.as_posix()}'")
        concat_lines.append(f"duration {dur:.4f}")
    concat_lines.append(f"file '{(frames_dir / f'f_{total-1:03d}.png').as_posix()}'")
    concat_file = WORK / "concat.txt"
    concat_file.write_text("\n".join(concat_lines), encoding="utf-8")

    # Encode TRUE transparent lossless WebP honoring authentic variable anime hitstop durations!
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
            "-i", str(concat_file),
            "-c:v", "libwebp_anim", "-lossless", "1", "-compression_level", "4",
            "-loop", "0", "-an", str(OUT_WEBP),
        ],
        check=True,
    )
    mib = OUT_WEBP.stat().st_size / (1024 * 1024)
    print(f"Saved {OUT_WEBP} ({SW}x{SH}, {total}f, {total_s:.2f}s variable hitstop) -> {mib:.2f} MiB", flush=True)

    # Extract 8-panel verification sheet covering EVERY move + VFX + pocket cleanup!
    sheet = ARTIFACT_DIR / "chibi_v2_sheet.png"
    kf = [4, 22, 26, 54, 58, 70, 72, 90]
    sel = "+".join(f"eq(n,{k})" for k in kf)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", "8",
            "-i", str(frames_dir / "f_%03d.png"),
            "-vf", f"select='{sel}',scale=600:-1,tile=2x4",
            "-frames:v", "1", "-update", "1", str(sheet),
        ],
        check=True,
    )
    print(f"Saved {sheet}")


if __name__ == "__main__":
    main()
