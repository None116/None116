#!/usr/bin/env python3
"""Build a crisp 16-bit pixel-art animated WebP (assets/mona_pixel.webp) of
GitHub's modern Mona mascot matching brand.github.com/graphic-elements/mascots,
using head-aligned frame-by-frame swim and wave sprite sheets composited on a
single integer pixel grid (480x120 logical -> 960x240 display via 2x nearest).

Design goals:
  - True frame-by-frame sprite animation (NOT static PNG crossfade!)
  - Single unified 32-color 16-bit palette across all sprites (zero JPEG noise)
  - Zero mixels: background contribution wall, bubbles, sparkles, and heart all
    share the exact same 2x integer pixel grid as Mona
  - True transparent background (RGBA 0,0,0,0) -> ZERO box seam on #0d1117
  - Frame 0 starts with Mona ALREADY visible on stage waving beside the wall
  - Seamless 14.0s loop @ 12 fps (168 frames), lossless animated WebP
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
OUT_WEBP = ROOT / "assets" / "mona_pixel.webp"
WORK = ROOT.parent / "mona_pixel_build"
ARTIFACT_DIR = Path(
    r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0"
)
SWIM_SHEET = ARTIFACT_DIR / "mona_octocat_swim_4x4_spritesheet_1798625595676.jpg"
FRONT_SHEET = ARTIFACT_DIR / "mona_octocat_4x4_spritesheet_1798625611841.jpg"

# Logical pixel canvas scaled 2x nearest-neighbor -> 960x240 display pixels
LW, LH = 480, 120
SCALE = 2
SW, SH = LW * SCALE, LH * SCALE
FPS = 12
TOTAL_FRAMES = 168  # 14.0s exact seamless loop

# Unified cell boxes measured across all 16 cells of each 1024x1024 sheet
# (head_cx is rock-solid at 0.0-0.5px jitter across every cell!)
SHEET_SIZE = 1024
SWIM_BOX = (50, 32, 226, 234)   # 176x202
FRONT_BOX = (30, 32, 226, 234)  # 196x202
SPRITE_H = 64                   # logical px height -> 128px display height

# Palette accents (strictly derived from Mona's colors + GitHub Dark)
PINK = (255, 143, 168)
PINK_HI = (255, 194, 209)
PINK_SH = (214, 92, 126)
HEART_OUT = (52, 34, 68)
VIOLET = (176, 124, 255)
VIOLET_DIM = (118, 78, 186)
MINT = (126, 231, 135)
WHITE_SOFT = (232, 238, 248)
TILE_OFF = (22, 27, 34)       # #161b22
TILE_IDLE = [
    (22, 27, 34),
    (25, 44, 38),
    (26, 58, 44),
    (31, 79, 52),
    (40, 102, 62),
]
GH_GREENS = [
    (22, 27, 34),     # 0: #161b22
    (14, 68, 41),     # 1: #0e4429
    (0, 109, 50),     # 2: #006d32
    (38, 166, 65),    # 3: #26a641
    (57, 211, 83),    # 4: #39d353
]

# Classic crisp 7x6 pixel heart bitmap
HEART_ART = [
    ".##.##.",
    "#######",
    "#######",
    ".#####.",
    "..###..",
    "...#...",
]


def load_grid() -> tuple[list[list[int]], int]:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    weeks = s["contributions"].get("weeks", [])[-52:]
    grid: list[list[int]] = []
    peak_w, peak_cnt = 17, -1
    for wi, w in enumerate(weeks):
        col: list[int] = []
        for _dt, cnt in w:
            if cnt > peak_cnt:
                peak_cnt = cnt
                peak_w = wi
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
    return grid, peak_w


def extract_cell(raw: bytes, idx: int, box_local: tuple[int, int, int, int], target_h: int) -> tuple[bytearray, int, int]:
    r, c = idx // 4, idx % 4
    cw = SHEET_SIZE // 4
    ox, oy = c * cw + box_local[0], r * cw + box_local[1]
    bw, bh = box_local[2] - box_local[0], box_local[3] - box_local[1]
    crop = bytearray(bw * bh * 4)
    for y in range(bh):
        sr = ((oy + y) * SHEET_SIZE + ox) * 4
        crop[y * bw * 4 : (y + 1) * bw * 4] = raw[sr : sr + bw * 4]
        for x in range(bw):
            crop[(y * bw + x) * 4 + 3] = 255

    def is_bg(i: int) -> bool:
        rr, gg, bb = crop[i], crop[i + 1], crop[i + 2]
        return min(rr, gg, bb) >= 216 and (max(rr, gg, bb) - min(rr, gg, bb)) <= 28

    vis = bytearray(bw * bh)
    q: collections.deque[int] = collections.deque()
    for x in range(bw):
        for y in (0, bh - 1):
            p = y * bw + x
            if not vis[p] and is_bg(p * 4):
                vis[p] = 1
                q.append(p)
    for y in range(bh):
        for x in (0, bw - 1):
            p = y * bw + x
            if not vis[p] and is_bg(p * 4):
                vis[p] = 1
                q.append(p)
    while q:
        p = q.popleft()
        crop[p * 4 + 3] = 0
        x, y = p % bw, p // bw
        if x > 0 and not vis[p - 1] and is_bg((p - 1) * 4):
            vis[p - 1] = 1; q.append(p - 1)
        if x + 1 < bw and not vis[p + 1] and is_bg((p + 1) * 4):
            vis[p + 1] = 1; q.append(p + 1)
        if y > 0 and not vis[p - bw] and is_bg((p - bw) * 4):
            vis[p - bw] = 1; q.append(p - bw)
        if y + 1 < bh and not vis[p + bw] and is_bg((p + bw) * 4):
            vis[p + bw] = 1; q.append(p + bw)

    # Defringe 2 passes of bright neutral JPEG fringe adjacent to transparent sky
    for _ in range(2):
        kill: list[int] = []
        for y in range(1, bh - 1):
            for x in range(1, bw - 1):
                p = y * bw + x
                i = p * 4
                if crop[i + 3] == 0:
                    continue
                if (
                    crop[(p - 1) * 4 + 3] == 0
                    or crop[(p + 1) * 4 + 3] == 0
                    or crop[(p - bw) * 4 + 3] == 0
                    or crop[(p + bw) * 4 + 3] == 0
                ):
                    rr, gg, bb = crop[i], crop[i + 1], crop[i + 2]
                    if rr + gg + bb > 340 and (max(rr, gg, bb) - min(rr, gg, bb)) < 65:
                        kill.append(i)
        for i in kill:
            crop[i + 3] = 0

    # Remove enclosed white pockets trapped between tentacles / whiskers
    # (never touches eye catchlights inside the upper-middle face region!)
    for y in range(bh):
        for x in range(bw):
            p = y * bw + x
            if crop[p * 4 + 3] == 0 or vis[p]:
                continue
            i = p * 4
            rr, gg, bb = crop[i], crop[i + 1], crop[i + 2]
            if min(rr, gg, bb) >= 225 and (max(rr, gg, bb) - min(rr, gg, bb)) <= 20:
                comp = [p]
                vis[p] = 1
                cq = collections.deque([p])
                min_y_c, min_x_c, max_x_c = y, x, x
                while cq:
                    u = cq.popleft()
                    ux, uy = u % bw, u // bw
                    if uy < min_y_c: min_y_c = uy
                    if ux < min_x_c: min_x_c = ux
                    if ux > max_x_c: max_x_c = ux
                    for v in (
                        u - 1 if ux > 0 else -1,
                        u + 1 if ux + 1 < bw else -1,
                        u - bw if uy > 0 else -1,
                        u + bw if uy + 1 < bh else -1,
                    ):
                        if v >= 0 and not vis[v] and crop[v * 4 + 3] > 0:
                            vi = v * 4
                            if min(crop[vi], crop[vi + 1], crop[vi + 2]) >= 220 and (
                                max(crop[vi], crop[vi + 1], crop[vi + 2])
                                - min(crop[vi], crop[vi + 1], crop[vi + 2])
                            ) <= 24:
                                vis[v] = 1
                                cq.append(v)
                                comp.append(v)
                if min_y_c > bh * 0.62 or max_x_c < bw * 0.16 or min_x_c > bw * 0.88:
                    for u in comp:
                        crop[u * 4 + 3] = 0

    # Downsample to exact logical pixel grid via median RGB inside each cell
    th = target_h
    tw = max(1, round(bw * th / bh))
    out = bytearray(tw * th * 4)
    sx_f, sy_f = bw / tw, bh / th
    for ty in range(th):
        sy0 = int(round(ty * sy_f))
        sy1 = max(sy0 + 1, int(round((ty + 1) * sy_f)))
        for tx in range(tw):
            sx0 = int(round(tx * sx_f))
            sx1 = max(sx0 + 1, int(round((tx + 1) * sx_f)))
            rs, gs, bs = [], [], []
            tot = 0
            for yy in range(sy0, min(bh, sy1)):
                for xx in range(sx0, min(bw, sx1)):
                    tot += 1
                    ii = (yy * bw + xx) * 4
                    if crop[ii + 3] > 0:
                        rs.append(crop[ii])
                        gs.append(crop[ii + 1])
                        bs.append(crop[ii + 2])
            oi = (ty * tw + tx) * 4
            if len(rs) * 2 >= tot and rs:
                rs.sort()
                gs.sort()
                bs.sort()
                mid = len(rs) // 2
                out[oi] = rs[mid]
                out[oi + 1] = gs[mid]
                out[oi + 2] = bs[mid]
                out[oi + 3] = 255
    return out, tw, th


def build_palette(sprites: list[tuple[bytearray, int, int]], n_colors: int = 31) -> list[tuple[int, int, int]]:
    """Deterministic median-cut palette over all opaque sprite pixels + pinned pure white."""
    samples: list[tuple[int, int, int]] = []
    for buf, w, h in sprites:
        for i in range(0, w * h * 4, 4):
            if buf[i + 3] > 0:
                rr, gg, bb = buf[i], buf[i + 1], buf[i + 2]
                if rr + gg + bb < 720:
                    samples.append((rr, gg, bb))
    buckets = [samples]
    while len(buckets) < n_colors:
        # Split bucket with largest range * sqrt(size) so small bright hues (blush, violet) stay crisp!
        best_idx, best_score, best_ch = 0, -1.0, 0
        for bi, b in enumerate(buckets):
            if len(b) < 4:
                continue
            for ch in (0, 1, 2):
                vals = [p[ch] for p in b]
                rng = max(vals) - min(vals)
                score = rng * math.sqrt(len(b))
                if score > best_score:
                    best_score = score
                    best_idx = bi
                    best_ch = ch
        if best_score <= 0:
            break
        b = buckets.pop(best_idx)
        b.sort(key=lambda p: p[best_ch])
        mid = len(b) // 2
        buckets.append(b[:mid])
        buckets.append(b[mid:])
    pal = []
    for b in buckets:
        if not b:
            continue
        n = len(b)
        pal.append((sum(p[0] for p in b) // n, sum(p[1] for p in b) // n, sum(p[2] for p in b) // n))
    pal.append((252, 248, 255))  # crisp sparkling white eye catchlights
    return pal


def quantize_sprite(buf: bytearray, w: int, h: int, pal: list[tuple[int, int, int]]) -> bytearray:
    out = bytearray(buf)
    cache: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    for i in range(0, w * h * 4, 4):
        if out[i + 3] == 0:
            continue
        key = (out[i], out[i + 1], out[i + 2])
        mapped = cache.get(key)
        if mapped is None:
            r, g, b = key
            best = pal[0]
            bd = 10**9
            for pr, pg, pb in pal:
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if d < bd:
                    bd = d
                    best = (pr, pg, pb)
            cache[key] = best
            mapped = best
        out[i], out[i + 1], out[i + 2] = mapped
    return out


def flip_h(buf: bytearray, w: int, h: int) -> bytearray:
    out = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            si = (y * w + x) * 4
            di = (y * w + (w - 1 - x)) * 4
            out[di : di + 4] = buf[si : si + 4]
    return out


def measure_head_cx(buf: bytearray, w: int, h: int) -> float:
    """Measure center-X of the upper head/ears so L/R flips align seamlessly!"""
    top_h = int(h * 0.56)
    minx, maxx = w, 0
    for y in range(top_h):
        for x in range(w):
            if buf[(y * w + x) * 4 + 3] > 0:
                if x < minx: minx = x
                if x > maxx: maxx = x
    return (minx + maxx) / 2.0 if maxx >= minx else w / 2.0


def put_lpx(dst: bytearray, x: int, y: int, rgb: tuple[int, int, int], a: int = 255) -> None:
    if 0 <= x < LW and 0 <= y < LH and a > 0:
        i = (y * LW + x) * 4
        if a >= 255 or dst[i + 3] == 0:
            dst[i], dst[i + 1], dst[i + 2], dst[i + 3] = rgb[0], rgb[1], rgb[2], a
        else:
            fa = a / 255.0
            da = dst[i + 3] / 255.0
            oa = fa + da * (1.0 - fa)
            dst[i] = int((rgb[0] * fa + dst[i] * da * (1.0 - fa)) / oa)
            dst[i + 1] = int((rgb[1] * fa + dst[i + 1] * da * (1.0 - fa)) / oa)
            dst[i + 2] = int((rgb[2] * fa + dst[i + 2] * da * (1.0 - fa)) / oa)
            dst[i + 3] = int(oa * 255)


def fill_tile(dst: bytearray, x: int, y: int, size: int, rgb: tuple[int, int, int], a: int = 255) -> None:
    """Crisp solid pixel square (no corner notch on 4x4, which turns into diamonds!)."""
    for dy in range(size):
        for dx in range(size):
            put_lpx(dst, x + dx, y + dy, rgb, a)


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * t)),
        int(round(c0[1] + (c1[1] - c0[1]) * t)),
        int(round(c0[2] + (c1[2] - c0[2]) * t)),
    )


def draw_sparkle(dst: bytearray, cx: int, cy: int, stage: int, rgb: tuple[int, int, int]) -> None:
    """Crisp 16-bit pixel '+' twinkle star (stage 0=dot, 1=small +, 2=big +, 3=hollow)."""
    if stage == 0:
        put_lpx(dst, cx, cy, rgb)
    elif stage == 1:
        put_lpx(dst, cx, cy, WHITE_SOFT)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            put_lpx(dst, cx + dx, cy + dy, rgb)
    elif stage == 2:
        put_lpx(dst, cx, cy, WHITE_SOFT)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            put_lpx(dst, cx + dx, cy + dy, rgb)
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            put_lpx(dst, cx + dx, cy + dy, rgb, 185)
    elif stage == 3:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            put_lpx(dst, cx + dx, cy + dy, rgb, 175)


def draw_bubble(dst: bytearray, cx: int, cy: int, size: int, rgb: tuple[int, int, int], a: int = 235) -> None:
    if size == 1:
        put_lpx(dst, cx, cy, rgb, a)
    elif size == 2:
        put_lpx(dst, cx, cy, WHITE_SOFT, a)
        put_lpx(dst, cx + 1, cy, rgb, a)
        put_lpx(dst, cx, cy + 1, rgb, a)
        put_lpx(dst, cx + 1, cy + 1, VIOLET_DIM, a)
    else:
        for dx, dy in ((1, 0), (2, 0), (0, 1), (3, 1), (0, 2), (3, 2), (1, 3), (2, 3)):
            put_lpx(dst, cx + dx - 1, cy + dy - 1, rgb, a)
        put_lpx(dst, cx, cy, WHITE_SOFT, a)


def draw_heart(dst: bytearray, cx: int, cy: int, a: int = 255) -> None:
    """Crisp 7x6 pixel heart with 1px plum outline and peach-pink highlight."""
    ox, oy = cx - 3, cy - 3
    h_map = {(x, y) for y, row in enumerate(HEART_ART) for x, ch in enumerate(row) if ch == "#"}
    for x, y in h_map:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + dy) not in h_map:
                put_lpx(dst, ox + x + dx, oy + y + dy, HEART_OUT, a)
    for x, y in h_map:
        if y == 1 and x in (1, 2):
            c = PINK_HI
        elif y >= 4 or (y == 3 and x in (1, 5)):
            c = PINK_SH
        else:
            c = PINK
        put_lpx(dst, ox + x, oy + y, c, a)


def blit_sprite(dst: bytearray, spr: bytearray, sw: int, sh: int, x0: int, y0: int) -> None:
    for y in range(sh):
        py = y0 + y
        if not (0 <= py < LH):
            continue
        for x in range(sw):
            px = x0 + x
            if not (0 <= px < LW):
                continue
            si = (y * sw + x) * 4
            if spr[si + 3] > 0:
                di = (py * LW + px) * 4
                dst[di : di + 4] = spr[si : si + 4]


def upscale_2x(logical: bytearray) -> bytearray:
    out = bytearray(SW * SH * 4)
    for y in range(LH):
        dst_r0 = (y * 2) * SW * 4
        dst_r1 = (y * 2 + 1) * SW * 4
        row = bytearray(SW * 4)
        for x in range(LW):
            si = (y * LW + x) * 4
            px = logical[si : si + 4]
            di = x * 8
            row[di : di + 4] = px
            row[di + 4 : di + 8] = px
        out[dst_r0 : dst_r0 + SW * 4] = row
        out[dst_r1 : dst_r1 + SW * 4] = row
    return out


def write_png(path: Path, buf: bytearray, w: int, h: int) -> None:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(buf[y * stride : (y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 4))
        + chunk(b"IEND", b"")
    )


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def main() -> None:
    grid, peak_w = load_grid()
    print(f"Loaded 52x7 real contribution wall (peak day at week {peak_w})", flush=True)

    raw_swim = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(SWIM_SHEET), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    )
    raw_front = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(FRONT_SHEET), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    )

    swim_raw = [extract_cell(raw_swim, i, SWIM_BOX, SPRITE_H) for i in range(16)]
    front_raw = [extract_cell(raw_front, i, FRONT_BOX, SPRITE_H) for i in range(16)]

    # Unify into one crisp 32-color 16-bit palette across ALL 32 frames
    pal = build_palette(swim_raw + front_raw, n_colors=31)
    swim_r = [(quantize_sprite(b, w, h, pal), w, h) for b, w, h in swim_raw]
    front_l = [(quantize_sprite(b, w, h, pal), w, h) for b, w, h in front_raw]
    swim_l = [(flip_h(b, w, h), w, h) for b, w, h in swim_r]
    front_r = [(flip_h(b, w, h), w, h) for b, w, h in front_l]

    cx_swim_r = round(measure_head_cx(*swim_r[0]))
    cx_swim_l = swim_r[0][1] - 1 - cx_swim_r
    cx_front_l = round(measure_head_cx(*front_l[0]))
    cx_front_r = front_l[0][1] - 1 - cx_front_l
    print(
        f"Sprites: swim={swim_r[0][1]}x{swim_r[0][2]} (cx R={cx_swim_r}, L={cx_swim_l}), "
        f"front={front_l[0][1]}x{front_l[0][2]} (cx={cx_front_l}), palette={len(pal)} colors",
        flush=True,
    )

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Stage geometry on 480x120 logical grid (2x -> 960x240)
    gx0, gy0 = 110, 46
    tile, gap = 4, 1  # 52*5-1 = 259 wide (110..369), 7*5-1 = 34 tall (46..80)
    peak_x = gx0 + peak_w * (tile + gap) + 2
    LEFT_X, RIGHT_X = 55, 425
    BASE_Y = 28  # head top y (64px tall -> y=28..92, centered on wall y=46..80!)

    # Deterministic ambient twinkling pixel stars in margins (never noisy!)
    stars = [
        (22, 18, 0, PINK), (88, 102, 17, VIOLET), (168, 18, 35, MINT),
        (254, 104, 52, VIOLET), (344, 17, 74, PINK), (402, 104, 96, MINT),
        (456, 22, 118, VIOLET), (132, 100, 140, PINK), (312, 102, 10, VIOLET),
        (44, 106, 62, PINK), (382, 20, 130, VIOLET),
    ]

    # Choreography (168 frames @ 12 fps = 14.0s exact seamless loop):
    #   [  0.. 15] Left wing wave (facing viewer, flipped so inner tentacle waves toward wall)
    #   [ 16.. 75] Swim L -> R (60 frames), lighting up the real 2026 contribution wall + May peak blink!
    #   [ 76..107] Right wing greeting (facing viewer, waves, blinks U U, smiles ^ ^, pixel heart!)
    #   [108..167] Swim R -> L (60 frames), gently calming tiles back toward frame 0's restful state!
    swim_cycle = [0, 1, 2, 3, 4, 5, 9, 10]
    wave_left_seq = [0, 0, 2, 2, 3, 3, 4, 4, 3, 3, 2, 2, 0, 0, 0, 0]
    wave_right_seq = [
        0, 0, 2, 2, 3, 3, 6, 6, 7, 7, 8, 8, 9, 9, 8, 8,
        7, 7, 8, 8, 9, 9, 6, 6, 3, 3, 2, 2, 0, 0, 0, 0,
    ]

    # Active pixel bubbles spawned along swim wakes (simulated deterministically for seamless loop!)
    bubbles: list[dict[str, float]] = []

    # Pre-simulate frame positions so we know exact wake trajectories
    mona_states: list[tuple[int, int, str, int]] = []
    for fi in range(TOTAL_FRAMES):
        if fi < 16:
            bob = round(math.sin(fi / 16.0 * math.pi * 2.0) * 1.0)
            mona_states.append((LEFT_X, BASE_Y + bob, "front_r", wave_left_seq[fi]))
        elif fi < 76:
            t = (fi - 16) / 60.0
            mx = round(LEFT_X + (RIGHT_X - LEFT_X) * ease_in_out(t))
            bob = round(math.sin(t * math.pi * 6.0) * 2.2)
            # Cute happy swim blink-smile right over the May 2026 peak week!
            if 35 <= fi <= 42:
                idx = [6, 6, 7, 7, 7, 7, 6, 6][fi - 35]
            else:
                idx = swim_cycle[((fi - 16) // 2) % len(swim_cycle)]
            mona_states.append((mx, BASE_Y + bob, "swim_r", idx))
        elif fi < 108:
            t = (fi - 76) / 32.0
            bob = round(math.sin(t * math.pi * 4.0) * 1.2)
            mona_states.append((RIGHT_X, BASE_Y + bob, "front_l", wave_right_seq[fi - 76]))
        else:
            t = (fi - 108) / 60.0
            mx = round(RIGHT_X + (LEFT_X - RIGHT_X) * ease_in_out(t))
            bob = round(math.sin(t * math.pi * 6.0) * 2.2)
            idx = swim_cycle[((fi - 108) // 2) % len(swim_cycle)]
            mona_states.append((mx, BASE_Y + bob, "swim_l", idx))

    # Build deterministic bubble trail schedule (wrap-safe by spawning every 4 ticks during swim)
    for fi in range(TOTAL_FRAMES):
        mx, my, kind, _ = mona_states[fi]
        if kind == "swim_r" and (fi - 16) % 4 == 0:
            bubbles.append({
                "born": fi,
                "life": 18 + (fi % 7),
                "x": mx - 24,
                "y": my + 42 + ((fi * 7) % 14),
                "vx": -0.35,
                "vy": -0.75 - ((fi % 3) * 0.15),
                "sz": 3 if (fi // 4) % 3 == 0 else (2 if (fi // 4) % 2 == 0 else 1),
                "c": VIOLET if (fi // 4) % 2 == 0 else PINK,
            })
        elif kind == "swim_l" and (fi - 108) % 4 == 0:
            bubbles.append({
                "born": fi,
                "life": 18 + (fi % 7),
                "x": mx + 24,
                "y": my + 42 + ((fi * 7) % 14),
                "vx": 0.35,
                "vy": -0.75 - ((fi % 3) * 0.15),
                "sz": 3 if (fi // 4) % 3 == 0 else (2 if (fi // 4) % 2 == 0 else 1),
                "c": VIOLET if (fi // 4) % 2 == 0 else PINK,
            })

    for fi in range(TOTAL_FRAMES):
        lbuf = bytearray(LW * LH * 4)
        mx, my, kind, idx = mona_states[fi]

        # 1) Ambient pixel twinkle stars
        for sx, sy, phase, sc in stars:
            age = (fi - phase) % TOTAL_FRAMES
            if age < 22:
                st = 0 if age < 4 else (1 if age < 8 else (2 if age < 14 else (1 if age < 18 else 3)))
                draw_sparkle(lbuf, sx, sy, st, sc)

        # 2) Real 52x7 2026 GitHub contribution wall (behind Mona)
        for wi, col in enumerate(grid):
            tx = gx0 + wi * (tile + gap)
            tcx = tx + 2
            if fi < 16:
                lit = 0.0
                pulse = 0.0
            elif fi < 76:
                diff = mx - tcx
                if diff < -14:
                    lit, pulse = 0.0, 0.0
                elif diff < 22:
                    lit = 1.0
                    pulse = max(0.0, 1.0 - abs(diff - 2) / 22.0)
                else:
                    lit, pulse = 1.0, 0.0
            elif fi < 108:
                t = (fi - 76) / 32.0
                wave = 0.5 + 0.5 * math.sin(t * math.pi * 2.0 - wi * 0.22)
                lit = 1.0
                pulse = 0.32 * (wave ** 2)
            else:
                # Swim R -> L gently calms the lit wall back to restful slate-green for seamless loop!
                diff = tcx - mx
                if diff < -14:
                    lit, pulse = 1.0, 0.0
                elif diff < 22:
                    lit = max(0.0, 1.0 - (diff + 14) / 36.0)
                    pulse = max(0.0, 1.0 - abs(diff - 2) / 20.0) * 0.55
                else:
                    lit, pulse = 0.0, 0.0

            for di, lvl in enumerate(col):
                ty = gy0 + di * (tile + gap)
                if lvl == 0:
                    rgb = TILE_OFF
                    if pulse > 0.35:
                        rgb = lerp_rgb(TILE_OFF, (40, 32, 58), pulse * 0.65)
                else:
                    rgb = lerp_rgb(TILE_IDLE[lvl], GH_GREENS[lvl], lit)
                    if pulse > 0.15:
                        hi = PINK if lvl == 4 else (VIOLET if fi >= 108 else MINT)
                        rgb = lerp_rgb(rgb, hi, pulse * (0.62 if lvl >= 3 else 0.36))
                fill_tile(lbuf, tx, ty, tile, rgb, 255)
                # Subtle 1px crisp top glint on lit high-activity tiles
                if lvl >= 3 and lit > 0.7:
                    g_hi = lerp_rgb(rgb, WHITE_SOFT, 0.28)
                    put_lpx(lbuf, tx + 1, ty, g_hi)
                    put_lpx(lbuf, tx + 2, ty, g_hi)

        # Peak week 2026-05-09 crisp pixel celebration sparkles as Mona blinks past!
        if 34 <= fi <= 50:
            age = fi - 34
            st = 0 if age < 3 else (1 if age < 6 else (2 if age < 11 else 3))
            draw_sparkle(lbuf, peak_x, 34 - age // 3, st, PINK)
            if 36 <= fi <= 48:
                a2 = fi - 36
                st2 = 1 if a2 < 4 else (2 if a2 < 8 else 3)
                draw_sparkle(lbuf, peak_x + 12, 39 - a2 // 4, st2, MINT)

        # 3) Trailing swim pixel bubbles (wrap-aware modulo TOTAL_FRAMES for seamless loop!)
        for b in bubbles:
            age = (fi - int(b["born"])) % TOTAL_FRAMES
            life = int(b["life"])
            if 0 <= age < life:
                bx = round(b["x"] + b["vx"] * age + math.sin(age * 0.55) * 1.6)
                by = round(b["y"] + b["vy"] * age)
                if age >= life - 3:
                    draw_sparkle(lbuf, bx, by, 3, b["c"])  # cute pop!
                else:
                    fade = 235 if age < life - 6 else 145
                    draw_bubble(lbuf, bx, by, int(b["sz"]), b["c"], fade)

        # 4) Mona crisp pixel sprite (head-aligned, zero jitter, binary alpha!)
        if kind == "front_r":
            spr, sw, sh = front_r[idx]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_front_r, my)
        elif kind == "front_l":
            spr, sw, sh = front_l[idx]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_front_l, my)
        elif kind == "swim_r":
            spr, sw, sh = swim_r[idx]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_swim_r, my)
        else:
            spr, sw, sh = swim_l[idx]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_swim_l, my)

        # 5) Cute floating pixel heart during Right Wing happy smile (^ ^)!
        if 84 <= fi <= 104:
            age = fi - 84
            hx = mx - 1 + round(math.sin(age * 0.45) * 1.5)
            hy = my - 7 - age // 2
            ha = 255 if age < 15 else max(0, 255 - (age - 15) * 42)
            draw_heart(lbuf, hx, hy, ha)
            if 4 <= age <= 14:
                draw_sparkle(lbuf, mx + 26, my - 1 - (age - 4) // 3, 1 if age < 10 else 3, PINK_HI)
                draw_sparkle(lbuf, mx - 28, my + 4 - (age - 4) // 4, 0 if age < 7 else 1, VIOLET)

        # Subtle sparkle over Left Wing greeting wave (clear of ears)
        if 4 <= fi <= 12:
            a_l = fi - 4
            draw_sparkle(lbuf, mx + 28, my + 4 - a_l // 3, 0 if a_l < 2 else (1 if a_l < 6 else 3), VIOLET)

        # Scale 2x nearest-neighbor -> 960x240 razor-sharp pixel art!
        full = upscale_2x(lbuf)
        write_png(frames_dir / f"f_{fi:03d}.png", full, SW, SH)

    # Encode TRUE LOSSLESS transparent animated WebP (razor-sharp pixels, zero color shift!)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-c:v", "libwebp_anim", "-lossless", "1", "-compression_level", "5",
            "-loop", "0", "-an", str(OUT_WEBP),
        ],
        check=True,
    )
    mib = OUT_WEBP.stat().st_size / (1024 * 1024)
    print(f"Encoded lossless pixel Mona WebP -> {OUT_WEBP.name}: {mib:.2f} MiB ({OUT_WEBP.stat().st_size:,} bytes)", flush=True)
    if mib > 4.50:
        print("Exceeds 4.50 MiB, retrying compression_level 6...")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                "-i", str(frames_dir / "f_%03d.png"),
                "-c:v", "libwebp_anim", "-lossless", "1", "-compression_level", "6",
                "-loop", "0", "-an", str(OUT_WEBP),
            ],
            check=True,
        )
        print(f"Retried -> {OUT_WEBP.stat().st_size / (1024 * 1024):.2f} MiB", flush=True)

    # Build verification contact sheet composited DIRECTLY on GitHub Dark #0d1117 at true 12fps!
    sheet = ARTIFACT_DIR / "mona_pixel_sheet.png"
    kf = [0, 8, 24, 38, 62, 88, 96, 136]
    sel = "+".join(f"eq(n,{k})" for k in kf)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%03d.png"),
            "-f", "lavfi", "-i", f"color=c=#0d1117:r={FPS}:s={SW}x{SH}",
            "-filter_complex",
            f"[1:v][0:v]overlay=shortest=1,select='{sel}',scale=640:-1,tile=2x4",
            "-frames:v", "1", "-update", "1", str(sheet),
        ],
        check=True,
    )
    print(f"Saved contact sheet: {sheet}", flush=True)

    # Also build a tight zoomed head strip across swim_r, peak smile, right-wing heart, and swim_l
    strip = ARTIFACT_DIR / "mona_pixel_zoom.png"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(frames_dir / "f_024.png"),
            "-i", str(frames_dir / "f_038.png"),
            "-i", str(frames_dir / "f_092.png"),
            "-i", str(frames_dir / "f_136.png"),
            "-f", "lavfi", "-i", f"color=c=#0d1117:s={SW}x{SH}",
            "-filter_complex",
            "[4:v][0:v]overlay,crop=200:220:60:10[a];"
            "[4:v][1:v]overlay,crop=200:220:260:10[b];"
            "[4:v][2:v]overlay,crop=200:220:745:10[c];"
            "[4:v][3:v]overlay,crop=200:220:410:10[d];"
            "[a][b][c][d]hstack=4",
            "-frames:v", "1", "-update", "1", str(strip),
        ],
        check=True,
    )
    print(f"Saved zoom strip: {strip}", flush=True)


if __name__ == "__main__":
    main()
