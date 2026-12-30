#!/usr/bin/env python3
"""Build a crisp 16-bit pixel-art animated WebP (assets/mona_docker.webp)
featuring GitHub's modern Mona mascot and Docker's Moby Dock whale swimming
together across None116's real 52x7 2026 GitHub contribution wall.

Design highlights:
  - Unified 2x integer pixel grid (480x120 logical -> 960x240 display)
  - Mona: head-aligned frame-by-frame swim & wave sprites (32-color palette)
  - Moby Dock: official devicon docker-original.svg silhouette re-outlined in
    Mona's plum-indigo (#1d1734), crisp hand-pixelled 4-2-1 container pyramid,
    animated tail wave, flipper, open/blink/'^' eye, blush cheek, and spout
  - True transparent background (RGBA 0,0,0,0) -> ZERO box seam on #0d1117
  - Seamless 15.0s loop @ 12 fps (180 frames), lossless animated WebP
"""

from __future__ import annotations

import collections
import json
import math
import re
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
OUT_WEBP = ROOT / "assets" / "mona_docker.webp"
WORK = ROOT.parent / "mona_docker_build"
DOCKER_DIR = ROOT.parent / "docker_ref"
ARTIFACT_DIR = Path(
    r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0"
)
SWIM_SHEET = ARTIFACT_DIR / "mona_octocat_swim_4x4_spritesheet_1798625595676.jpg"
FRONT_SHEET = ARTIFACT_DIR / "mona_octocat_4x4_spritesheet_1798625611841.jpg"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# Logical pixel canvas scaled 2x nearest-neighbor -> 960x240 display pixels
LW, LH = 480, 120
SCALE = 2
SW, SH = LW * SCALE, LH * SCALE
FPS = 12
TOTAL_FRAMES = 180  # 15.0s seamless loop

# Mona sprite extraction params
SHEET_SIZE = 1024
SWIM_BOX = (50, 32, 226, 234)
FRONT_BOX = (30, 32, 226, 234)
MONA_H = 64

# Cohesive palette matching Mona + Docker + GitHub Dark
OUTLINE = (29, 23, 52)
WHALE_MID = (28, 138, 232)
WHALE_HI = (78, 194, 255)
WHALE_SH = (22, 102, 188)
CHIN_LIGHT = (218, 242, 255)
WATER_HI = (232, 248, 255)
WATER_MID = (108, 212, 255)
WATER_DIM = (58, 158, 232)

PINK = (255, 143, 168)
PINK_HI = (255, 194, 209)
PINK_SH = (214, 92, 126)
HEART_OUT = (52, 34, 68)
VIOLET = (176, 124, 255)
VIOLET_DIM = (118, 78, 186)
MINT = (126, 231, 135)
WHITE_SOFT = (238, 244, 255)

TILE_OFF = (22, 27, 34)
TILE_IDLE = [
    (22, 27, 34),
    (25, 44, 38),
    (26, 58, 44),
    (31, 79, 52),
    (40, 102, 62),
]
GH_GREENS = [
    (22, 27, 34),
    (14, 68, 41),
    (0, 109, 50),
    (38, 166, 65),
    (57, 211, 83),
]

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
                vis[p] = 1; q.append(p)
    for y in range(bh):
        for x in (0, bw - 1):
            p = y * bw + x
            if not vis[p] and is_bg(p * 4):
                vis[p] = 1; q.append(p)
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

    for y in range(bh):
        for x in range(bw):
            p = y * bw + x
            if crop[p * 4 + 3] == 0 or vis[p]:
                continue
            i = p * 4
            rr, gg, bb = crop[i], crop[i + 1], crop[i + 2]
            if min(rr, gg, bb) >= 225 and (max(rr, gg, bb) - min(rr, gg, bb)) <= 20:
                comp = [p]; vis[p] = 1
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
                                vis[v] = 1; cq.append(v); comp.append(v)
                if min_y_c > bh * 0.62 or max_x_c < bw * 0.16 or min_x_c > bw * 0.88:
                    for u in comp:
                        crop[u * 4 + 3] = 0

    th = target_h
    tw = max(1, round(bw * th / bh))
    out = bytearray(tw * th * 4)
    sx_f, sy_f = bw / tw, bh / th
    for ty in range(th):
        sy0 = int(round(ty * sy_f)); sy1 = max(sy0 + 1, int(round((ty + 1) * sy_f)))
        for tx in range(tw):
            sx0 = int(round(tx * sx_f)); sx1 = max(sx0 + 1, int(round((tx + 1) * sx_f)))
            rs, gs, bs = [], [], []
            tot = 0
            for yy in range(sy0, min(bh, sy1)):
                for xx in range(sx0, min(bw, sx1)):
                    tot += 1
                    ii = (yy * bw + xx) * 4
                    if crop[ii + 3] > 0:
                        rs.append(crop[ii]); gs.append(crop[ii + 1]); bs.append(crop[ii + 2])
            oi = (ty * tw + tx) * 4
            if len(rs) * 2 >= tot and rs:
                rs.sort(); gs.sort(); bs.sort()
                mid = len(rs) // 2
                out[oi], out[oi + 1], out[oi + 2], out[oi + 3] = rs[mid], gs[mid], bs[mid], 255
    return out, tw, th


def build_palette(sprites: list[tuple[bytearray, int, int]], n_colors: int = 31) -> list[tuple[int, int, int]]:
    samples: list[tuple[int, int, int]] = []
    for buf, w, h in sprites:
        for i in range(0, w * h * 4, 4):
            if buf[i + 3] > 0:
                rr, gg, bb = buf[i], buf[i + 1], buf[i + 2]
                if rr + gg + bb < 720:
                    samples.append((rr, gg, bb))
    buckets = [samples]
    while len(buckets) < n_colors:
        best_idx, best_score, best_ch = 0, -1.0, 0
        for bi, b in enumerate(buckets):
            if len(b) < 4:
                continue
            for ch in (0, 1, 2):
                vals = [p[ch] for p in b]
                rng = max(vals) - min(vals)
                score = rng * math.sqrt(len(b))
                if score > best_score:
                    best_score, best_idx, best_ch = score, bi, ch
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
    pal.append((252, 248, 255))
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
            best, bd = pal[0], 10**9
            for pr, pg, pb in pal:
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if d < bd:
                    bd, best = d, (pr, pg, pb)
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
    top_h = int(h * 0.56)
    minx, maxx = w, 0
    for y in range(top_h):
        for x in range(w):
            if buf[(y * w + x) * 4 + 3] > 0:
                if x < minx: minx = x
                if x > maxx: maxx = x
    return (minx + maxx) / 2.0 if maxx >= minx else w / 2.0


def build_moby_base(target_w: int = 60) -> tuple[bytearray, int, int, int]:
    """Build pixelized Moby Dock base sprite from devicon docker-original.svg."""
    png_p = DOCKER_DIR / "moby_body.png"
    if not png_p.exists():
        svg = (DOCKER_DIR / "docker-original.svg").read_text(encoding="utf-8")
        paths = re.findall(r"<path[^>]*/>", svg)
        body = "".join([paths[1], paths[2], paths[3], paths[4], paths[14], paths[15]])
        for old, new in [
            ("#00AADA", "#1c8ae8"), ("#28B8EB", "#4ec2ff"),
            ("#028BB8", "#1666bc"), ("#019BC6", "#1d77d0"),
            ("#BFDBE0", "#bfe8ff"), ("#D4EEF1", "#e6f6ff"),
        ]:
            body = body.replace(old, new)
        svg_p = DOCKER_DIR / "moby_body.svg"
        svg_p.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="256" height="256">'
            '<g transform="translate(128,0) scale(-1,1)">'
            f'<g stroke="#1d1734" stroke-width="5.2" stroke-linejoin="round" stroke-linecap="round">{paths[1]}</g>'
            f"{body}</g></svg>",
            encoding="utf-8",
        )
        html_p = DOCKER_DIR / "render.html"
        html_p.write_text(
            "<!doctype html><html><head><style>html,body{margin:0;background:transparent;overflow:hidden;}"
            "img{display:block;width:256px;height:256px;}</style></head>"
            f"<body><img src='file:///{svg_p.as_posix()}'/></body></html>",
            encoding="utf-8",
        )
        subprocess.run(
            [
                CHROME, "--headless=new", "--disable-gpu", "--no-first-run",
                "--no-default-browser-check", f"--user-data-dir={DOCKER_DIR / 'chrome_tmp'}",
                f"--screenshot={png_p}", "--window-size=256,256",
                "--default-background-color=00000000", f"file:///{html_p.as_posix()}",
            ],
            check=True,
        )

    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(png_p), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    )
    src = 256
    minx, miny, maxx, maxy = src, src, 0, 0
    for y in range(src):
        for x in range(src):
            if raw[(y * src + x) * 4 + 3] > 80:
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y
    bw, bh = maxx - minx + 1, maxy - miny + 1
    tw = target_w
    th = max(1, round(bh * tw / bw))
    body = bytearray(tw * th * 4)
    sx_f, sy_f = bw / tw, bh / th
    for ty in range(th):
        sy0 = int(round(ty * sy_f)); sy1 = max(sy0 + 1, int(round((ty + 1) * sy_f)))
        for tx in range(tw):
            sx0 = int(round(tx * sx_f)); sx1 = max(sx0 + 1, int(round((tx + 1) * sx_f)))
            op = []
            tot = 0
            for yy in range(sy0, min(bh, sy1)):
                for xx in range(sx0, min(bw, sx1)):
                    tot += 1
                    si = ((miny + yy) * src + (minx + xx)) * 4
                    if raw[si + 3] > 110:
                        op.append((raw[si], raw[si + 1], raw[si + 2]))
            if len(op) * 2 >= tot and op:
                darks = [p for p in op if p[0] + p[1] + p[2] < 130]
                if len(darks) * 2 >= len(op):
                    c = OUTLINE
                else:
                    r = sorted(p[0] for p in op)[len(op) // 2]
                    g = sorted(p[1] for p in op)[len(op) // 2]
                    b = sorted(p[2] for p in op)[len(op) // 2]
                    if r > 180 and g > 210:
                        c = CHIN_LIGHT
                    elif g > 165 and b > 235:
                        c = WHALE_HI
                    elif b > 210:
                        c = WHALE_MID
                    elif b > 155:
                        c = WHALE_SH
                    else:
                        c = OUTLINE
                oi = (ty * tw + tx) * 4
                body[oi], body[oi + 1], body[oi + 2], body[oi + 3] = c[0], c[1], c[2], 255

    # Guarantee crisp 1px dark outline around entire whale silhouette
    outlined = bytearray(body)
    for y in range(th):
        for x in range(tw):
            if body[(y * tw + x) * 4 + 3] == 0:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < tw and 0 <= ny < th) or body[(ny * tw + nx) * 4 + 3] == 0:
                    di = (y * tw + x) * 4
                    outlined[di], outlined[di + 1], outlined[di + 2], outlined[di + 3] = OUTLINE[0], OUTLINE[1], OUTLINE[2], 255
                    break

    deck_ys = []
    for x in range(int(tw * 0.35), int(tw * 0.78)):
        for y in range(th):
            if outlined[(y * tw + x) * 4 + 3] > 0:
                deck_ys.append(y)
                break
    deck_y = sorted(deck_ys)[len(deck_ys) // 2]

    top_pad, bot_pad = 16, 4
    nh = th + top_pad + bot_pad
    full = bytearray(tw * nh * 4)
    for y in range(th):
        for x in range(tw):
            si = (y * tw + x) * 4
            if outlined[si + 3] > 0:
                di = ((y + top_pad) * tw + x) * 4
                full[di : di + 4] = outlined[si : si + 4]

    def draw_box(bx: int, by: int, bw_c: int, bh_c: int, hi: tuple[int, int, int], lo: tuple[int, int, int]) -> None:
        for yy in range(bh_c):
            for xx in range(bw_c):
                px, py = bx + xx, by + yy
                if not (0 <= px < tw and 0 <= py < nh):
                    continue
                if xx in (0, bw_c - 1) or yy in (0, bh_c - 1):
                    c = OUTLINE
                elif xx in (2, 4):
                    c = lo
                elif yy == 1:
                    c = tuple(min(255, v + 32) for v in hi)
                else:
                    c = hi
                di = (py * tw + px) * 4
                full[di], full[di + 1], full[di + 2], full[di + 3] = c[0], c[1], c[2], 255

    d = deck_y + top_pad
    x_start = int(tw * 0.30)  # centered cleanly above Moby's flat back
    draw_box(x_start + 0 * 6, d - 5, 7, 6, (36, 150, 237), (22, 108, 192))
    draw_box(x_start + 1 * 6, d - 5, 7, 6, (76, 194, 255), (36, 146, 224))
    draw_box(x_start + 2 * 6, d - 5, 7, 6, (163, 113, 247), (118, 76, 194))
    draw_box(x_start + 3 * 6, d - 5, 7, 6, (62, 204, 92), (32, 144, 58))
    draw_box(x_start + 1 * 6, d - 10, 7, 6, (36, 150, 237), (22, 108, 192))
    draw_box(x_start + 2 * 6, d - 10, 7, 6, (76, 194, 255), (36, 146, 224))
    draw_box(x_start + 2 * 6, d - 15, 7, 6, (255, 148, 174), (218, 98, 134))

    return full, tw, nh, d


def make_moby_pose(base: bytearray, w: int, h: int, deck_y: int, tail_dy: int, eye_mode: str, fin_phase: int) -> bytearray:
    out = bytearray(w * h * 4)
    tail_pivot_x = int(w * 0.24)
    for y in range(h):
        for x in range(w):
            si = (y * w + x) * 4
            if base[si + 3] == 0:
                continue
            dy = 0
            if x < tail_pivot_x:
                k = (tail_pivot_x - x) / float(tail_pivot_x)
                dy = round(tail_dy * (k ** 1.15))
            ny = y + dy
            if 0 <= ny < h:
                di = (ny * w + x) * 4
                out[di : di + 4] = base[si : si + 4]

    for x in range(tail_pivot_x):
        for y in range(1, h - 1):
            i = (y * w + x) * 4
            if out[i + 3] == 0:
                up = ((y - 1) * w + x) * 4
                dn = ((y + 1) * w + x) * 4
                if out[up + 3] > 0 and out[dn + 3] > 0:
                    out[i : i + 4] = out[up : up + 4]

    def set_px(px: int, py: int, rgb: tuple[int, int, int]) -> None:
        if 0 <= px < w and 0 <= py < h:
            di = (py * w + px) * 4
            out[di], out[di + 1], out[di + 2], out[di + 3] = rgb[0], rgb[1], rgb[2], 255

    # Cute eye (open / blink / happy '^')
    ecx = int(w * 0.72)
    ecy = deck_y + 7
    if eye_mode == "open":
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if abs(dx) == 1 and abs(dy) == 1:
                    continue
                set_px(ecx + dx, ecy + dy, OUTLINE)
        set_px(ecx, ecy, OUTLINE)
        set_px(ecx + 1, ecy - 1, WHITE_SOFT)
    elif eye_mode == "blink":
        for dx in (-1, 0, 1, 2):
            set_px(ecx + dx, ecy, OUTLINE)
    elif eye_mode == "happy":
        set_px(ecx - 2, ecy + 1, OUTLINE)
        set_px(ecx - 1, ecy, OUTLINE)
        set_px(ecx, ecy - 1, OUTLINE)
        set_px(ecx + 1, ecy, OUTLINE)
        set_px(ecx + 2, ecy + 1, OUTLINE)

    # Matching rosy blush cheek
    bx, by = ecx - 4, ecy + 2
    for dx in (0, 1, 2):
        set_px(bx + dx, by, PINK)
    set_px(bx + 1, by + 1, PINK_SH)

    # Clean solid rounded side flipper (no broken stray speck!)
    fx, fy = int(w * 0.56), deck_y + 11
    if fin_phase == 0:
        fin = [(0, 0), (-1, 0), (-2, 0), (-3, 1), (-2, 1), (-1, 1), (0, 1)]
    elif fin_phase == 1:
        fin = [(0, 0), (-1, 1), (-2, 1), (-3, 2), (-2, 2), (-1, 2), (0, 1)]
    else:
        fin = [(0, 0), (-1, 0), (-2, 1), (-3, 1), (-2, 2), (-1, 1)]
    fin_set = set(fin)
    for dx, dy in fin:
        is_top = (dx, dy - 1) not in fin_set
        is_bot = (dx, dy + 1) not in fin_set
        set_px(fx + dx, fy + dy, OUTLINE if is_bot else (WHALE_HI if is_top else WHALE_MID))

    return out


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


def fill_tile(dst: bytearray, x: int, y: int, size: int, rgb: tuple[int, int, int]) -> None:
    for dy in range(size):
        for dx in range(size):
            put_lpx(dst, x + dx, y + dy, rgb, 255)


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * t)),
        int(round(c0[1] + (c1[1] - c0[1]) * t)),
        int(round(c0[2] + (c1[2] - c0[2]) * t)),
    )


def draw_sparkle(dst: bytearray, cx: int, cy: int, stage: int, rgb: tuple[int, int, int]) -> None:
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
    ox, oy = cx - 3, cy - 3
    h_map = {(x, y) for y, row in enumerate(HEART_ART) for x, ch in enumerate(row) if ch == "#"}
    for x, y in h_map:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + dy) not in h_map:
                put_lpx(dst, ox + x + dx, oy + y + dy, HEART_OUT, a)
    for x, y in h_map:
        c = PINK_HI if (y == 1 and x in (1, 2)) else (PINK_SH if (y >= 4 or (y == 3 and x in (1, 5))) else PINK)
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
        row = bytearray(SW * 4)
        for x in range(LW):
            si = (y * LW + x) * 4
            px = logical[si : si + 4]
            row[x * 8 : x * 8 + 4] = px
            row[x * 8 + 4 : x * 8 + 8] = px
        out[(y * 2) * SW * 4 : (y * 2 + 1) * SW * 4] = row
        out[(y * 2 + 1) * SW * 4 : (y * 2 + 2) * SW * 4] = row
    return out


def write_png(path: Path, buf: bytearray, w: int, h: int) -> None:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(buf[y * stride : (y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 4)) + chunk(b"IEND", b""))


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def main() -> None:
    grid, peak_w = load_grid()
    print(f"Loaded 52x7 wall (peak day week {peak_w})", flush=True)

    # Extract Mona sprites (32-color unified palette)
    raw_swim = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(SWIM_SHEET), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    )
    raw_front = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(FRONT_SHEET), "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    )
    swim_raw = [extract_cell(raw_swim, i, SWIM_BOX, MONA_H) for i in range(16)]
    front_raw = [extract_cell(raw_front, i, FRONT_BOX, MONA_H) for i in range(16)]
    pal = build_palette(swim_raw + front_raw, n_colors=31)
    swim_r = [(quantize_sprite(b, w, h, pal), w, h) for b, w, h in swim_raw]
    front_l = [(quantize_sprite(b, w, h, pal), w, h) for b, w, h in front_raw]
    swim_l = [(flip_h(b, w, h), w, h) for b, w, h in swim_r]
    front_r = [(flip_h(b, w, h), w, h) for b, w, h in front_l]
    cx_swim_r = round(measure_head_cx(*swim_r[0]))
    cx_swim_l = swim_r[0][1] - 1 - cx_swim_r
    cx_front_l = round(measure_head_cx(*front_l[0]))
    cx_front_r = front_l[0][1] - 1 - cx_front_l

    # Build Moby Dock animated poses (8 tail-wave frames + happy/blink variants, both R & L!)
    moby_base, moby_w, moby_h, moby_deck = build_moby_base(target_w=60)
    tail_seq = [-3, -2, 0, 2, 3, 2, 0, -2]
    fin_seq = [0, 1, 2, 1, 0, 1, 2, 1]
    moby_r_open = [make_moby_pose(moby_base, moby_w, moby_h, moby_deck, tail_seq[i], "open", fin_seq[i]) for i in range(8)]
    moby_r_blink = [make_moby_pose(moby_base, moby_w, moby_h, moby_deck, tail_seq[i], "blink", fin_seq[i]) for i in range(8)]
    moby_r_happy = [make_moby_pose(moby_base, moby_w, moby_h, moby_deck, tail_seq[i], "happy", fin_seq[i]) for i in range(8)]
    moby_l_open = [flip_h(b, moby_w, moby_h) for b in moby_r_open]
    moby_l_blink = [flip_h(b, moby_w, moby_h) for b in moby_r_blink]
    moby_l_happy = [flip_h(b, moby_w, moby_h) for b in moby_r_happy]
    print(f"Mona={swim_r[0][1]}x{swim_r[0][2]} / front={front_l[0][1]}x{front_l[0][2]}, Moby={moby_w}x{moby_h}", flush=True)

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Real 52x7 wall sized cleanly so BOTH Mona + Moby sit side-by-side in each wing!
    gx0, gy0 = 136, 50
    tile, gap = 3, 1  # 52*4-1 = 207 wide (136..343), 7*4-1 = 27 tall (50..77)
    peak_x = gx0 + peak_w * (tile + gap) + 1

    # Wing positions: zero overlap, clean 5-8px gaps between Mona, Moby, wall, and edges!
    MONA_L, MOBY_L = 33, 99     # Left wing: Mona x=3..64, Moby x=69..129
    MONA_R, MOBY_R = 381, 447   # Right wing: Mona x=351..412, Moby x=417..477
    MONA_Y = 26                 # y=26..90
    MOBY_Y = 39                 # y=39..92 (baseline matches Mona!)

    stars = [
        (16, 16, 0, PINK), (124, 18, 22, WATER_MID), (188, 16, 48, MINT),
        (272, 104, 72, VIOLET), (356, 18, 96, PINK), (464, 16, 122, WATER_MID),
        (78, 106, 148, VIOLET), (218, 106, 15, MINT), (408, 106, 86, PINK),
    ]

    swim_cycle = [0, 1, 2, 3, 4, 5, 9, 10]
    wave_left_seq = [0, 0, 2, 2, 3, 3, 4, 4, 3, 3, 2, 2, 0, 0, 0, 0, 0, 0]
    wave_right_seq = [
        0, 0, 2, 2, 3, 3, 6, 6, 7, 7, 8, 8, 9, 9, 8, 8, 7, 7, 8, 8, 9,
        9, 8, 8, 7, 7, 6, 6, 3, 3, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    ]

    # Precompute duo positions & poses for every frame
    states: list[dict] = []
    for fi in range(TOTAL_FRAMES):
        if fi < 18:
            # Left wing welcome: Mona waves, Moby faces right toward wall puffing!
            bob_m = round(math.sin(fi / 18.0 * math.pi * 2.0) * 1.0)
            bob_d = round(math.cos(fi / 18.0 * math.pi * 2.0) * 1.2)
            mi = (fi // 2) % 8
            m_eye = "blink" if fi in (8, 9) else "open"
            states.append({
                "mona_x": MONA_L, "mona_y": MONA_Y + bob_m, "mona_kind": "front_r", "mona_idx": wave_left_seq[fi],
                "moby_x": MOBY_L, "moby_y": MOBY_Y + bob_d, "moby_dir": "r", "moby_idx": mi, "moby_eye": m_eye,
                "spout": fi in (4, 5, 6, 7, 8, 12, 13, 14, 15),
                "spout_tall": False,
            })
        elif fi < 78:
            # Swim L -> R together: Moby leads right lighting up wall, Mona swims behind!
            t = (fi - 18) / 60.0
            e = ease_in_out(t)
            mona_x = round(MONA_L + (MONA_R - MONA_L) * e)
            moby_x = round(MOBY_L + (MOBY_R - MOBY_L) * e)
            bob_m = round(math.sin(t * math.pi * 6.0) * 2.2)
            bob_d = round(math.sin(t * math.pi * 6.0 + 1.1) * 2.4)
            # Peak week celebration right around wi=17 (~fi=34..42)!
            peak_m = 37 <= fi <= 44
            peak_d = 30 <= fi <= 38
            if peak_m:
                m_idx = [6, 6, 7, 7, 7, 7, 6, 6][fi - 37]
            else:
                m_idx = swim_cycle[((fi - 18) // 2) % len(swim_cycle)]
            d_eye = "happy" if peak_d else ("blink" if fi in (56, 57) else "open")
            states.append({
                "mona_x": mona_x, "mona_y": MONA_Y + bob_m, "mona_kind": "swim_r", "mona_idx": m_idx,
                "moby_x": moby_x, "moby_y": MOBY_Y + bob_d, "moby_dir": "r", "moby_idx": ((fi - 18) // 2) % 8, "moby_eye": d_eye,
                "spout": peak_d or ((fi - 18) % 14) < 6,
                "spout_tall": peak_d,
            })
        elif fi < 120:
            # Right wing celebration: Mona waves + heart (^ ^), Moby faces LEFT smiling at Mona!
            t = (fi - 78) / 42.0
            bob_m = round(math.sin(t * math.pi * 4.0) * 1.2)
            bob_d = round(math.sin(t * math.pi * 4.0 + 1.2) * 1.4)
            m_eye = "happy" if 86 <= fi <= 108 else ("blink" if fi in (84, 85, 109, 110) else "open")
            states.append({
                "mona_x": MONA_R, "mona_y": MONA_Y + bob_m, "mona_kind": "front_l", "mona_idx": wave_right_seq[fi - 78],
                "moby_x": MOBY_R, "moby_y": MOBY_Y + bob_d, "moby_dir": "l", "moby_idx": ((fi - 78) // 2) % 8, "moby_eye": m_eye,
                "spout": (fi - 78) % 12 < 7,
                "spout_tall": 88 <= fi <= 104,
            })
        else:
            # Swim R -> L home: Mona leads left, Moby follows left resetting wall smoothly!
            t = (fi - 120) / 60.0
            e = ease_in_out(t)
            mona_x = round(MONA_R + (MONA_L - MONA_R) * e)
            moby_x = round(MOBY_R + (MOBY_L - MOBY_R) * e)
            bob_m = round(math.sin(t * math.pi * 6.0) * 2.2)
            bob_d = round(math.sin(t * math.pi * 6.0 + 1.1) * 2.4)
            m_idx = swim_cycle[((fi - 120) // 2) % len(swim_cycle)]
            d_eye = "blink" if fi in (146, 147) else "open"
            states.append({
                "mona_x": mona_x, "mona_y": MONA_Y + bob_m, "mona_kind": "swim_l", "mona_idx": m_idx,
                "moby_x": moby_x, "moby_y": MOBY_Y + bob_d, "moby_dir": "l", "moby_idx": ((fi - 120) // 2) % 8, "moby_eye": d_eye,
                "spout": ((fi - 120) % 16) < 6,
                "spout_tall": False,
            })

    # Pre-schedule water spout droplets + swimming bubble wake (wrap-safe!)
    particles: list[dict] = []
    for fi, st in enumerate(states):
        if st["spout"]:
            bh_x = st["moby_x"] + (18 if st["moby_dir"] == "r" else -18)
            bh_y = st["moby_y"] + moby_deck - 2
            tall = st["spout_tall"]
            # Inherit part of Moby's horizontal swim velocity so droplets arc cleanly over his forehead
            # instead of drifting back into Mona's face!
            next_x = states[(fi + 1) % TOTAL_FRAMES]["moby_x"]
            prev_x = states[(fi - 1) % TOTAL_FRAMES]["moby_x"]
            moby_vx = (next_x - prev_x) * 0.5
            if abs(moby_vx) > 12:
                moby_vx = 0.0
            for side in (-1, 1):
                particles.append({
                    "born": fi, "life": 8 if tall else 6, "kind": "drop",
                    "x": bh_x, "y": bh_y,
                    "vx": moby_vx * 0.72 + side * (0.78 if tall else 0.58),
                    "vy": -1.85 if tall else -1.25,
                    "g": 0.30,
                    "c": WATER_HI if fi % 2 == 0 else WATER_MID,
                })
        if st["mona_kind"] == "swim_r" and (fi - 18) % 5 == 0:
            particles.append({
                "born": fi, "life": 18, "kind": "bubble",
                "x": st["mona_x"] - 22, "y": st["mona_y"] + 42 + ((fi * 5) % 12),
                "vx": -0.3, "vy": -0.7, "sz": 2 if fi % 2 == 0 else 3,
                "c": VIOLET if (fi // 5) % 2 == 0 else PINK,
            })
        elif st["mona_kind"] == "swim_l" and (fi - 120) % 5 == 0:
            particles.append({
                "born": fi, "life": 18, "kind": "bubble",
                "x": st["mona_x"] + 22, "y": st["mona_y"] + 42 + ((fi * 5) % 12),
                "vx": 0.3, "vy": -0.7, "sz": 2 if fi % 2 == 0 else 3,
                "c": VIOLET if (fi // 5) % 2 == 0 else PINK,
            })
        # Subtle trailing blue bubble behind Moby's tail during swim!
        if 18 <= fi < 78 and (fi - 18) % 6 == 0:
            particles.append({
                "born": fi, "life": 16, "kind": "bubble",
                "x": st["moby_x"] - 28, "y": st["moby_y"] + 34,
                "vx": -0.25, "vy": -0.6, "sz": 2, "c": WATER_MID,
            })
        elif 120 <= fi and (fi - 120) % 6 == 0:
            particles.append({
                "born": fi, "life": 16, "kind": "bubble",
                "x": st["moby_x"] + 28, "y": st["moby_y"] + 34,
                "vx": 0.25, "vy": -0.6, "sz": 2, "c": WATER_MID,
            })

    for fi in range(TOTAL_FRAMES):
        lbuf = bytearray(LW * LH * 4)
        st = states[fi]
        mx, my = st["mona_x"], st["mona_y"]
        dx, dy = st["moby_x"], st["moby_y"]

        # 1) Ambient corner twinkle stars
        for sx, sy, phase, sc in stars:
            age = (fi - phase) % TOTAL_FRAMES
            if age < 22:
                stg = 0 if age < 4 else (1 if age < 8 else (2 if age < 14 else (1 if age < 18 else 3)))
                draw_sparkle(lbuf, sx, sy, stg, sc)

        # 2) Real 52x7 2026 GitHub contribution wall (solid 3x3 crisp squares!)
        for wi, col in enumerate(grid):
            tx = gx0 + wi * (tile + gap)
            tcx = tx + 1
            if fi < 18:
                lit, pulse = 0.0, 0.0
            elif fi < 78:
                diff = dx - tcx  # Moby leads the light-up wake!
                if diff < -14:
                    lit, pulse = 0.0, 0.0
                elif diff < 22:
                    lit = 1.0
                    pulse = max(0.0, 1.0 - abs(diff - 2) / 22.0)
                else:
                    lit, pulse = 1.0, 0.0
            elif fi < 120:
                t = (fi - 78) / 42.0
                wave = 0.5 + 0.5 * math.sin(t * math.pi * 2.0 - wi * 0.22)
                lit = 1.0
                pulse = 0.34 * (wave ** 2)
            else:
                diff = tcx - mx  # Mona leads the calming return pass!
                if diff < -14:
                    lit, pulse = 1.0, 0.0
                elif diff < 22:
                    lit = max(0.0, 1.0 - (diff + 14) / 36.0)
                    pulse = max(0.0, 1.0 - abs(diff - 2) / 20.0) * 0.52
                else:
                    lit, pulse = 0.0, 0.0

            for di, lvl in enumerate(col):
                ty = gy0 + di * (tile + gap)
                if lvl == 0:
                    rgb = TILE_OFF
                    if pulse > 0.35:
                        rgb = lerp_rgb(TILE_OFF, (28, 48, 72) if fi < 78 else (40, 32, 58), pulse * 0.72)
                else:
                    rgb = lerp_rgb(TILE_IDLE[lvl], GH_GREENS[lvl], lit)
                    if pulse > 0.15:
                        hi = WATER_MID if fi < 78 else (PINK if lvl == 4 else VIOLET)
                        rgb = lerp_rgb(rgb, hi, pulse * (0.58 if lvl >= 3 else 0.36))
                fill_tile(lbuf, tx, ty, tile, rgb)
                if lvl >= 3 and lit > 0.7:
                    g_hi = lerp_rgb(rgb, WHITE_SOFT, 0.28)
                    put_lpx(lbuf, tx + 1, ty, g_hi)

        # Peak week sparkles over 2026-05-09
        if 30 <= fi <= 48:
            age = fi - 30
            stg = 0 if age < 3 else (1 if age < 6 else (2 if age < 11 else 3))
            draw_sparkle(lbuf, peak_x, 40 - age // 3, stg, WATER_MID)
            if 34 <= fi <= 48:
                a2 = fi - 34
                draw_sparkle(lbuf, peak_x + 12, 36 - a2 // 3, 1 if a2 < 4 else (2 if a2 < 9 else 3), PINK)

        # 3) Bubbles & Moby spout droplets (behind sprites or splashing cleanly!)
        for p in particles:
            age = (fi - p["born"]) % TOTAL_FRAMES
            if 0 <= age < p["life"]:
                if p["kind"] == "drop":
                    px = round(p["x"] + p["vx"] * age)
                    py = round(p["y"] + p["vy"] * age + 0.5 * p["g"] * age * age)
                    fade = 255 if age < p["life"] - 3 else 145
                    put_lpx(lbuf, px, py, p["c"], fade)
                else:
                    px = round(p["x"] + p["vx"] * age + math.sin(age * 0.55) * 1.4)
                    py = round(p["y"] + p["vy"] * age)
                    if age >= p["life"] - 3:
                        draw_sparkle(lbuf, px, py, 3, p["c"])
                    else:
                        draw_bubble(lbuf, px, py, p["sz"], p["c"], 235 if age < p["life"] - 6 else 145)

        # 4) Draw Mona
        mk = st["mona_kind"]
        mi = st["mona_idx"]
        if mk == "front_r":
            spr, sw, sh = front_r[mi]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_front_r, my)
        elif mk == "front_l":
            spr, sw, sh = front_l[mi]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_front_l, my)
        elif mk == "swim_r":
            spr, sw, sh = swim_r[mi]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_swim_r, my)
        else:
            spr, sw, sh = swim_l[mi]
            blit_sprite(lbuf, spr, sw, sh, mx - cx_swim_l, my)

        # 5) Draw Moby Dock
        di_m = st["moby_idx"]
        de = st["moby_eye"]
        if st["moby_dir"] == "r":
            mspr = moby_r_happy[di_m] if de == "happy" else (moby_r_blink[di_m] if de == "blink" else moby_r_open[di_m])
        else:
            mspr = moby_l_happy[di_m] if de == "happy" else (moby_l_blink[di_m] if de == "blink" else moby_l_open[di_m])
        blit_sprite(lbuf, mspr, moby_w, moby_h, dx - moby_w // 2, dy)

        # 6) Cute floating pixel heart above Mona & sparkles clear of her ears during celebration!
        if 88 <= fi <= 112:
            age = fi - 88
            hx = mx + 2 + round(math.sin(age * 0.45) * 1.5)
            hy = my - 7 - age // 2
            ha = 255 if age < 17 else max(0, 255 - (age - 17) * 40)
            draw_heart(lbuf, hx, hy, ha)
            if 4 <= age <= 16:
                draw_sparkle(lbuf, mx - 26, my + 2 - (age - 4) // 4, 1 if age < 11 else 3, VIOLET)
                draw_sparkle(lbuf, dx + 22, dy + 8 - (age - 4) // 3, 0 if age < 8 else 1, WATER_HI)

        write_png(frames_dir / f"f_{fi:03d}.png", upscale_2x(lbuf), SW, SH)

    # Encode TRUE LOSSLESS transparent animated WebP!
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
    print(f"Encoded lossless Mona+Docker WebP -> {OUT_WEBP.name}: {mib:.2f} MiB ({OUT_WEBP.stat().st_size:,} bytes)", flush=True)

    # Verification contact sheet at TRUE 12fps on GitHub Dark #0d1117!
    sheet = ARTIFACT_DIR / "mona_docker_sheet.png"
    kf = [0, 10, 28, 38, 66, 94, 104, 148]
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

    # Tight zoomed crop of Left Wing (f_006), Peak Swim (f_036), Right Wing Celebration (f_096)
    zoom = ARTIFACT_DIR / "mona_docker_zoom.png"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(frames_dir / "f_006.png"),
            "-i", str(frames_dir / "f_036.png"),
            "-i", str(frames_dir / "f_096.png"),
            "-f", "lavfi", "-i", f"color=c=#0d1117:s={SW}x{SH}",
            "-filter_complex",
            "[3:v][0:v]overlay,crop=300:220:0:10[a];"
            "[3:v][1:v]overlay,crop=300:220:160:10[b];"
            "[3:v][2:v]overlay,crop=300:220:660:10[c];"
            "[a][b][c]hstack=3",
            "-frames:v", "1", "-update", "1", str(zoom),
        ],
        check=True,
    )
    print(f"Saved zoom strip: {zoom}", flush=True)


if __name__ == "__main__":
    main()
