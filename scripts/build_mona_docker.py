#!/usr/bin/env python3
"""Build a crisp, thoroughly QA-verified 16-bit pixel-art animated WebP
(assets/mona_docker.webp) featuring GitHub's modern Mona mascot and Docker's
Moby Dock whale swimming together across None116's real 52x7 2026 GitHub
contribution wall.

Animation craft & fixes included:
  - Unified 2x integer pixel grid (480x120 logical -> 960x240 display)
  - Smooth ping-pong swim cycle ([0,1,2,3,4,5,4,3,2,1]) -> zero tentacle snap
  - 2-frame horizontal squash/turn anticipation at every flip + seamless settle
    before loop wrap (frames 175..179 -> 0)
  - Snappy 1-tick half-blink into happy '^ ^' smile over May 2026 peak week
  - Generous separation between Mona & Moby in wings & mid-cruise (zero overlap)
  - Refined Moby Dock (56px wide): silky low-notch tail bend, continuous dark
    outline, rounded teardrop flipper, lifted eye + blush, containers flush on deck
  - Blowhole spout mathematically anchored on Moby's open forehead (never over
    containers) and velocity-matched while swimming
  - Clean bubble/droplet cutoff before idle wings (zero orphan dots at wrap)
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
TOTAL_FRAMES = 180  # 15.0s exact seamless loop

SHEET_SIZE = 1024
SWIM_BOX = (50, 32, 226, 234)
FRONT_BOX = (30, 32, 226, 234)
MONA_H = 64

OUTLINE = (29, 23, 52)
WHALE_MID = (28, 138, 232)
WHALE_HI = (78, 194, 255)
WHALE_SH = (22, 102, 188)
CHIN_LIGHT = (218, 242, 255)
WATER_HI = (232, 248, 255)
WATER_MID = (108, 212, 255)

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


def squash_h(buf: bytearray, w: int, h: int, factor: float = 0.78) -> tuple[bytearray, int, int]:
    """Crisp nearest-neighbor horizontal squash for weighted 16-bit turn frames."""
    nw = max(4, round(w * factor))
    out = bytearray(nw * h * 4)
    for y in range(h):
        for nx in range(nw):
            sx = min(w - 1, int(nx / factor))
            si = (y * w + sx) * 4
            di = (y * nw + nx) * 4
            out[di : di + 4] = buf[si : si + 4]
    return out, nw, h


def measure_head_cx(buf: bytearray, w: int, h: int) -> float:
    top_h = int(h * 0.56)
    minx, maxx = w, 0
    for y in range(top_h):
        for x in range(w):
            if buf[(y * w + x) * 4 + 3] > 0:
                if x < minx: minx = x
                if x > maxx: maxx = x
    return (minx + maxx) / 2.0 if maxx >= minx else w / 2.0


def build_moby_base(target_w: int = 56) -> tuple[bytearray, int, int, int, int]:
    """Build pixelized Moby Dock base sprite from devicon docker-original.svg.
    Returns (buf, w, h, deck_y, blowhole_dx_from_center)."""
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
                elif xx == 2:
                    c = lo
                elif yy == 1:
                    c = tuple(min(255, v + 32) for v in hi)
                else:
                    c = hi
                di = (py * tw + px) * 4
                full[di], full[di + 1], full[di + 2], full[di + 3] = c[0], c[1], c[2], 255

    # Sit containers 1px higher (d - 6) so bottom outline sits flush on deck line!
    d = deck_y + top_pad
    x_start = int(tw * 0.27)
    # Compact 4-2-1 containers (6x6 with 5px pitch = 21px wide -> leaves generous flat forehead!)
    cw, ch, pitch = 6, 6, 5
    draw_box(x_start + 0 * pitch, d - 6, cw, ch, (36, 150, 237), (22, 108, 192))
    draw_box(x_start + 1 * pitch, d - 6, cw, ch, (76, 194, 255), (36, 146, 224))
    draw_box(x_start + 2 * pitch, d - 6, cw, ch, (163, 113, 247), (118, 76, 194))
    draw_box(x_start + 3 * pitch, d - 6, cw, ch, (62, 204, 92), (32, 144, 58))
    draw_box(x_start + 1 * pitch, d - 11, cw, ch, (36, 150, 237), (22, 108, 192))
    draw_box(x_start + 2 * pitch, d - 11, cw, ch, (76, 194, 255), (36, 146, 224))
    draw_box(x_start + 2 * pitch, d - 16, cw, ch, (255, 148, 174), (218, 98, 134))

    # Open forehead blowhole sits cleanly halfway between rightmost container and nose tip!
    container_right = x_start + 3 * pitch + cw
    blowhole_x = (container_right + tw - 2) // 2
    blowhole_dx = blowhole_x - tw // 2
    return full, tw, nh, d, blowhole_dx


def make_moby_pose(base: bytearray, w: int, h: int, deck_y: int, tail_dy: int, eye_mode: str, fin_down: bool) -> bytearray:
    out = bytearray(w * h * 4)
    tail_pivot_x = int(w * 0.25)
    for y in range(h):
        for x in range(w):
            si = (y * w + x) * 4
            if base[si + 3] == 0:
                continue
            dy = 0
            if x < tail_pivot_x:
                # Gentler exponent (1.5) eliminates staircase kink right at the joint!
                k = (tail_pivot_x - x) / float(tail_pivot_x)
                dy = round(tail_dy * (k ** 1.5))
            ny = y + dy
            if 0 <= ny < h:
                di = (ny * w + x) * 4
                out[di : di + 4] = base[si : si + 4]

    # Heal 1px vertical gaps inside bent tail
    for x in range(tail_pivot_x):
        for y in range(1, h - 1):
            i = (y * w + x) * 4
            if out[i + 3] == 0:
                up = ((y - 1) * w + x) * 4
                dn = ((y + 1) * w + x) * 4
                if out[up + 3] > 0 and out[dn + 3] > 0:
                    out[i : i + 4] = out[up : up + 4]

    # Re-ensure crisp 1px dark outline along bent tail boundary so no pixel turns blue on edge
    snap = bytearray(out)
    for y in range(h):
        for x in range(tail_pivot_x + 1):
            if snap[(y * w + x) * 4 + 3] == 0:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or snap[(ny * w + nx) * 4 + 3] == 0:
                    di = (y * w + x) * 4
                    out[di], out[di + 1], out[di + 2], out[di + 3] = OUTLINE[0], OUTLINE[1], OUTLINE[2], 255
                    break

    def set_px(px: int, py: int, rgb: tuple[int, int, int]) -> None:
        if 0 <= px < w and 0 <= py < h:
            di = (py * w + px) * 4
            out[di], out[di + 1], out[di + 2], out[di + 3] = rgb[0], rgb[1], rgb[2], 255

    # Clean raised cute eye (open / blink / happy '^')
    ecx = int(w * 0.72)
    ecy = deck_y + 6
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

    # Rosy cheek blush neatly separated from eye!
    bx, by = ecx - 5, ecy + 2
    for dx in (0, 1, 2):
        set_px(bx + dx, by, PINK)
    set_px(bx + 1, by + 1, PINK_SH)

    # Clean soft rounded teardrop flipper (2 gentle rock positions, zero weird hook!)
    fx, fy = int(w * 0.56), deck_y + 11
    if fin_down:
        fin = [(0, 0), (-1, 0), (-2, 0), (-3, 1), (-2, 1), (-1, 1), (0, 1), (-2, 2), (-1, 2)]
    else:
        fin = [(0, 0), (-1, 0), (-2, 0), (-3, 0), (-3, 1), (-2, 1), (-1, 1), (0, 1)]
    fin_set = set(fin)
    for dx, dy in fin:
        is_bot = (dx, dy + 1) not in fin_set
        is_left = (dx - 1, dy) not in fin_set
        is_top = (dx, dy - 1) not in fin_set
        if is_bot:
            c = OUTLINE
        elif is_top:
            c = WHALE_HI
        elif is_left:
            c = WHALE_SH
        else:
            c = WHALE_MID
        set_px(fx + dx, fy + dy, c)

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

    moby_base, moby_w, moby_h, moby_deck, blowhole_dx = build_moby_base(target_w=56)
    tail_seq = [-2, -1, 0, 1, 2, 1, 0, -1]
    fin_seq = [False, False, True, True, True, True, False, False]
    moby_r_open = [make_moby_pose(moby_base, moby_w, moby_h, moby_deck, tail_seq[i], "open", fin_seq[i]) for i in range(8)]
    moby_r_blink = [make_moby_pose(moby_base, moby_w, moby_h, moby_deck, tail_seq[i], "blink", fin_seq[i]) for i in range(8)]
    moby_r_happy = [make_moby_pose(moby_base, moby_w, moby_h, moby_deck, tail_seq[i], "happy", fin_seq[i]) for i in range(8)]
    moby_l_open = [flip_h(b, moby_w, moby_h) for b in moby_r_open]
    moby_l_blink = [flip_h(b, moby_w, moby_h) for b in moby_r_blink]
    moby_l_happy = [flip_h(b, moby_w, moby_h) for b in moby_r_happy]
    print(f"Mona={swim_r[0][1]}x{swim_r[0][2]}/front={front_l[0][1]}x{front_l[0][2]}, Moby={moby_w}x{moby_h}, blowhole_dx={blowhole_dx}", flush=True)

    frames_dir = WORK / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    OUT_WEBP.parent.mkdir(parents=True, exist_ok=True)

    # Real 52x7 wall centered with generous wings for BOTH Mona & Moby!
    gx0, gy0 = 137, 50
    tile, gap = 3, 1  # 207x27 logical (137..344, 50..77)
    peak_x = gx0 + peak_w * (tile + gap) + 1

    # Wide clean wing positions (zero overlap between Mona, Moby, wall, and edges!)
    MONA_L, MOBY_L = 31, 99    # Mona x=1..62, Moby x=71..127 -> 9px gap, 10px before wall!
    MONA_R, MOBY_R = 380, 449  # Mona x=350..411, Moby x=421..477 -> 10px gap!
    MONA_Y = 26
    MOBY_Y = 40

    # Ambient stars strictly clear of ears & containers
    stars = [
        (16, 15, 0, PINK), (144, 16, 22, WATER_MID), (192, 16, 48, MINT),
        (272, 104, 72, VIOLET), (336, 16, 96, PINK), (464, 15, 122, WATER_MID),
        (78, 106, 148, VIOLET), (218, 106, 15, MINT), (408, 106, 86, PINK),
    ]

    # Silky ping-pong swim cycle (zero abrupt tuck->open jump!)
    swim_cycle = [0, 1, 2, 3, 4, 5, 4, 3, 2, 1]
    wave_left_seq = [0, 0, 2, 2, 3, 3, 4, 4, 3, 3, 2, 2, 0, 0, 0, 0, 0, 0]
    wave_right_seq = [
        0, 0, 2, 2, 3, 3, 6, 6, 7, 7, 8, 8, 9, 9, 8, 8, 7, 7, 8, 8, 9,
        9, 8, 8, 7, 7, 6, 6, 3, 3, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0,
    ]

    # Precompute 180-frame choreography WITH 2-frame turn squash anticipation & seamless settle!
    #   [  0.. 17] Left wing greeting (frame 0 matches frame 179 settle!)
    #   [ 18.. 75] Swim L -> R (58 frames; 18=squash turn, 75=squash settle)
    #   [ 76..115] Right wing celebration (40 frames; Mona waves + heart, Moby faces LEFT smiling!)
    #   [116..173] Swim R -> L (58 frames; 116=squash turn, 173=squash settle)
    #   [174..179] Smooth left wing turn-back settle (Moby squashes & turns right, Mona faces forward!)
    states: list[dict] = []
    for fi in range(TOTAL_FRAMES):
        if fi < 18:
            bob_m = round(math.sin(fi / 18.0 * math.pi * 2.0) * 1.0)
            bob_d = round(math.cos(fi / 18.0 * math.pi * 2.0) * 1.0)
            m_squash = 0.78 if fi == 17 else 1.0
            states.append({
                "mona_x": MONA_L, "mona_y": MONA_Y + bob_m, "mona_kind": "front_r",
                "mona_idx": wave_left_seq[fi], "mona_sq": m_squash,
                "moby_x": MOBY_L, "moby_y": MOBY_Y + bob_d, "moby_dir": "r",
                "moby_idx": (fi // 2) % 8, "moby_eye": "blink" if fi in (8, 9) else "open",
                "moby_sq": 1.0,
                "spout": fi in (3, 4, 5, 6, 11, 12, 13, 14),
                "spout_tall": False,
            })
        elif fi < 76:
            t = (fi - 18) / 57.0
            e = ease_in_out(t)
            # Subtle +6px lead-out gap mid-swim so noses & tentacles have extra breathing room!
            lead_extra = round(math.sin(t * math.pi) * 5.0)
            mona_x = round(MONA_L + (MONA_R - MONA_L) * e) - lead_extra // 2
            moby_x = round(MOBY_L + (MOBY_R - MOBY_L) * e) + (lead_extra - lead_extra // 2)
            bob_m = round(math.sin(t * math.pi * 6.0) * 2.0)
            bob_d = round(math.sin(t * math.pi * 6.0 + 1.0) * 2.0)
            # Snappy 1-tick half-blink into bright happy '^ ^' smile over May peak!
            if 36 <= fi <= 42:
                m_idx = [6, 7, 7, 7, 7, 7, 6][fi - 36]
            else:
                m_idx = swim_cycle[((fi - 18) // 2) % len(swim_cycle)]
            peak_d = 30 <= fi <= 39
            d_eye = "happy" if peak_d else ("blink" if fi in (56, 57) else "open")
            m_squash = 0.78 if fi in (18, 75) else 1.0
            d_squash = 0.80 if fi == 75 else 1.0
            states.append({
                "mona_x": mona_x, "mona_y": MONA_Y + bob_m, "mona_kind": "swim_r",
                "mona_idx": m_idx, "mona_sq": m_squash,
                "moby_x": moby_x, "moby_y": MOBY_Y + bob_d, "moby_dir": "r",
                "moby_idx": ((fi - 18) // 2) % 8, "moby_eye": d_eye,
                "moby_sq": d_squash,
                "spout": (peak_d or ((fi - 18) % 14) < 5) and fi < 69,
                "spout_tall": peak_d,
            })
        elif fi < 116:
            t = (fi - 76) / 40.0
            bob_m = round(math.sin(t * math.pi * 4.0) * 1.0)
            bob_d = round(math.sin(t * math.pi * 4.0 + 1.1) * 1.2)
            m_eye = "happy" if 84 <= fi <= 106 else ("blink" if fi in (82, 83, 107, 108) else "open")
            m_squash = 0.78 if fi in (76, 115) else 1.0
            d_squash = 0.80 if fi == 76 else 1.0
            states.append({
                "mona_x": MONA_R, "mona_y": MONA_Y + bob_m, "mona_kind": "front_l",
                "mona_idx": wave_right_seq[fi - 76], "mona_sq": m_squash,
                "moby_x": MOBY_R, "moby_y": MOBY_Y + bob_d, "moby_dir": "l",
                "moby_idx": ((fi - 76) // 2) % 8, "moby_eye": m_eye,
                "moby_sq": d_squash,
                "spout": ((fi - 76) % 12 < 6) and fi < 110,
                "spout_tall": 86 <= fi <= 102,
            })
        elif fi < 174:
            t = (fi - 116) / 57.0
            e = ease_in_out(t)
            lead_extra = round(math.sin(t * math.pi) * 5.0)
            mona_x = round(MONA_R + (MONA_L - MONA_R) * e) - lead_extra // 2
            moby_x = round(MOBY_R + (MOBY_L - MOBY_R) * e) + (lead_extra - lead_extra // 2)
            bob_m = round(math.sin(t * math.pi * 6.0) * 2.0)
            bob_d = round(math.sin(t * math.pi * 6.0 + 1.0) * 2.0)
            m_idx = swim_cycle[((fi - 116) // 2) % len(swim_cycle)]
            m_squash = 0.78 if fi in (116, 173) else 1.0
            d_squash = 0.80 if fi == 173 else 1.0
            states.append({
                "mona_x": mona_x, "mona_y": MONA_Y + bob_m, "mona_kind": "swim_l",
                "mona_idx": m_idx, "mona_sq": m_squash,
                "moby_x": moby_x, "moby_y": MOBY_Y + bob_d, "moby_dir": "l",
                "moby_idx": ((fi - 116) // 2) % 8,
                "moby_eye": "blink" if fi in (144, 145) else "open",
                "moby_sq": d_squash,
                "spout": (((fi - 116) % 16) < 5) and fi < 166,
                "spout_tall": False,
            })
        else:
            # Frames 174..179: smooth turn-around settle on left wing -> seamless handoff to Frame 0!
            sub = fi - 174
            bob_m = round(math.sin(sub / 6.0 * math.pi) * -1.0)
            bob_d = round(math.sin(sub / 6.0 * math.pi) * 1.0)
            m_squash = 0.78 if sub == 0 else 1.0
            d_squash = 0.80 if sub == 0 else 1.0
            states.append({
                "mona_x": MONA_L, "mona_y": MONA_Y + bob_m, "mona_kind": "front_r",
                "mona_idx": 0, "mona_sq": m_squash,
                "moby_x": MOBY_L, "moby_y": MOBY_Y + bob_d, "moby_dir": "r",
                "moby_idx": (sub // 2) % 8, "moby_eye": "open",
                "moby_sq": d_squash,
                "spout": False,
                "spout_tall": False,
            })

    # Pre-schedule water spout droplets (in Moby's LOCAL reference frame so the twin V-fountain
    # stays cleanly over his open forehead even at full swimming speed!) + swim bubbles
    particles: list[dict] = []
    for fi, st in enumerate(states):
        if st["spout"]:
            tall = st["spout_tall"]
            for side in (-1, 1):
                particles.append({
                    "born": fi, "life": 8 if tall else 6, "kind": "drop",
                    "local_moby": True,
                    "ox": blowhole_dx if st["moby_dir"] == "r" else -blowhole_dx,
                    "oy": moby_deck - 1,
                    "vx": side * (0.72 if tall else 0.54),
                    "vy": -1.95 if tall else -1.32,
                    "g": 0.30,
                    "c": WATER_HI if fi % 2 == 0 else WATER_MID,
                })
        # Swim bubbles stop 12 ticks BEFORE stopping so wings stay crisp & spotless!
        if 20 <= fi <= 62 and (fi - 20) % 5 == 0:
            particles.append({
                "born": fi, "life": 13, "kind": "bubble",
                "x": st["mona_x"] - 24, "y": st["mona_y"] + 42 + ((fi * 5) % 10),
                "vx": -0.25, "vy": -0.65, "sz": 2 if fi % 2 == 0 else 3,
                "c": VIOLET if (fi // 5) % 2 == 0 else PINK,
            })
        elif 118 <= fi <= 160 and (fi - 118) % 5 == 0:
            particles.append({
                "born": fi, "life": 13, "kind": "bubble",
                "x": st["mona_x"] + 24, "y": st["mona_y"] + 42 + ((fi * 5) % 10),
                "vx": 0.25, "vy": -0.65, "sz": 2 if fi % 2 == 0 else 3,
                "c": VIOLET if (fi // 5) % 2 == 0 else PINK,
            })
        if 20 <= fi <= 62 and (fi - 20) % 7 == 0:
            particles.append({
                "born": fi, "life": 12, "kind": "bubble",
                "x": st["moby_x"] - 26, "y": st["moby_y"] + 34,
                "vx": -0.22, "vy": -0.58, "sz": 2, "c": WATER_MID,
            })
        elif 118 <= fi <= 160 and (fi - 118) % 7 == 0:
            particles.append({
                "born": fi, "life": 12, "kind": "bubble",
                "x": st["moby_x"] + 26, "y": st["moby_y"] + 34,
                "vx": 0.22, "vy": -0.58, "sz": 2, "c": WATER_MID,
            })

    for fi in range(TOTAL_FRAMES):
        lbuf = bytearray(LW * LH * 4)
        st = states[fi]
        mx, my = st["mona_x"], st["mona_y"]
        dx, dy = st["moby_x"], st["moby_y"]

        # 1) Twinkling corner stars
        for sx, sy, phase, sc in stars:
            age = (fi - phase) % TOTAL_FRAMES
            if age < 22:
                stg = 0 if age < 4 else (1 if age < 8 else (2 if age < 14 else (1 if age < 18 else 3)))
                draw_sparkle(lbuf, sx, sy, stg, sc)

        # 2) Real 52x7 2026 GitHub contribution wall (solid 3x3 crisp squares!)
        for wi, col in enumerate(grid):
            tx = gx0 + wi * (tile + gap)
            tcx = tx + 1
            if fi < 18 or fi >= 174:
                lit, pulse = 0.0, 0.0
            elif fi < 76:
                diff = dx - tcx  # Moby leads the light-up wake!
                if diff < -14:
                    lit, pulse = 0.0, 0.0
                elif diff < 22:
                    lit = 1.0
                    pulse = max(0.0, 1.0 - abs(diff - 2) / 22.0)
                else:
                    lit, pulse = 1.0, 0.0
            elif fi < 116:
                t = (fi - 76) / 40.0
                wave = 0.5 + 0.5 * math.sin(t * math.pi * 2.0 - wi * 0.22)
                lit = 1.0
                pulse = 0.34 * (wave ** 2)
            else:
                # Calming wave trails cleanly behind Moby on R->L return pass!
                diff = tcx - dx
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
                        rgb = lerp_rgb(TILE_OFF, (28, 48, 72) if fi < 76 else (40, 32, 58), pulse * 0.72)
                else:
                    rgb = lerp_rgb(TILE_IDLE[lvl], GH_GREENS[lvl], lit)
                    if pulse > 0.15:
                        hi = WATER_MID if fi < 76 else (PINK if lvl == 4 else VIOLET)
                        rgb = lerp_rgb(rgb, hi, pulse * (0.58 if lvl >= 3 else 0.36))
                fill_tile(lbuf, tx, ty, tile, rgb)
                if lvl >= 3 and lit > 0.7:
                    put_lpx(lbuf, tx + 1, ty, lerp_rgb(rgb, WHITE_SOFT, 0.28))

        # Peak week sparkles over 2026-05-09
        if 30 <= fi <= 48:
            age = fi - 30
            stg = 0 if age < 3 else (1 if age < 6 else (2 if age < 11 else 3))
            draw_sparkle(lbuf, peak_x, 38 - age // 3, stg, WATER_MID)
            if 34 <= fi <= 48:
                a2 = fi - 34
                draw_sparkle(lbuf, peak_x + 12, 34 - a2 // 3, 1 if a2 < 4 else (2 if a2 < 9 else 3), PINK)

        # 3) Particles (droplets locked to Moby's forehead + world-space bubbles)
        for p in particles:
            age = fi - p["born"]
            if 0 <= age < p["life"]:
                if p["kind"] == "drop":
                    px = round(dx + p["ox"] + p["vx"] * age)
                    py = round(dy + p["oy"] + p["vy"] * age + 0.5 * p["g"] * age * age)
                    fade = 255 if age < p["life"] - 2 else 145
                    put_lpx(lbuf, px, py, p["c"], fade)
                else:
                    px = round(p["x"] + p["vx"] * age + math.sin(age * 0.55) * 1.4)
                    py = round(p["y"] + p["vy"] * age)
                    if age >= p["life"] - 2:
                        draw_sparkle(lbuf, px, py, 3, p["c"])
                    else:
                        draw_bubble(lbuf, px, py, p["sz"], p["c"], 235 if age < p["life"] - 5 else 145)

        # 4) Mona (with 2-frame horizontal squash on flips!)
        mk, mi = st["mona_kind"], st["mona_idx"]
        if mk == "front_r":
            spr, sw, sh, hcx = *front_r[mi], cx_front_r
        elif mk == "front_l":
            spr, sw, sh, hcx = *front_l[mi], cx_front_l
        elif mk == "swim_r":
            spr, sw, sh, hcx = *swim_r[mi], cx_swim_r
        else:
            spr, sw, sh, hcx = *swim_l[mi], cx_swim_l
        if st["mona_sq"] < 0.99:
            spr, sw, sh = squash_h(spr, sw, sh, st["mona_sq"])
            hcx = round(hcx * st["mona_sq"])
        blit_sprite(lbuf, spr, sw, sh, mx - hcx, my)

        # 5) Moby Dock (with 2-frame squash on flips!)
        di_m, de = st["moby_idx"], st["moby_eye"]
        if st["moby_dir"] == "r":
            mspr = moby_r_happy[di_m] if de == "happy" else (moby_r_blink[di_m] if de == "blink" else moby_r_open[di_m])
        else:
            mspr = moby_l_happy[di_m] if de == "happy" else (moby_l_blink[di_m] if de == "blink" else moby_l_open[di_m])
        mw_draw, mh_draw = moby_w, moby_h
        if st["moby_sq"] < 0.99:
            mspr, mw_draw, mh_draw = squash_h(mspr, moby_w, moby_h, st["moby_sq"])
        blit_sprite(lbuf, mspr, mw_draw, mh_draw, dx - mw_draw // 2, dy)

        # 6) Celebration pixel heart above Mona & clear side sparkles
        if 86 <= fi <= 108:
            age = fi - 86
            hx = mx + round(math.sin(age * 0.45) * 1.5)
            hy = my - 7 - age // 2
            ha = 255 if age < 16 else max(0, 255 - (age - 16) * 40)
            draw_heart(lbuf, hx, hy, ha)
            if 4 <= age <= 15:
                draw_sparkle(lbuf, mx - 26, my + 2 - (age - 4) // 4, 1 if age < 10 else 3, VIOLET)
                draw_sparkle(lbuf, dx + 22, dy + 8 - (age - 4) // 3, 0 if age < 8 else 1, WATER_HI)

        write_png(frames_dir / f"f_{fi:03d}.png", upscale_2x(lbuf), SW, SH)

    # Encode TRUE LOSSLESS transparent animated WebP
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

    # Contact sheet at TRUE 12fps on #0d1117
    sheet = ARTIFACT_DIR / "mona_docker_sheet.png"
    kf = [0, 10, 28, 38, 64, 92, 102, 148]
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

    # Tight zoomed strip: Left Wing (f_006), Peak Swim (f_038), Right Wing Celebration (f_094)
    zoom = ARTIFACT_DIR / "mona_docker_zoom.png"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(frames_dir / "f_006.png"),
            "-i", str(frames_dir / "f_038.png"),
            "-i", str(frames_dir / "f_094.png"),
            "-f", "lavfi", "-i", f"color=c=#0d1117:s={SW}x{SH}",
            "-filter_complex",
            "[3:v][0:v]overlay,crop=300:220:0:10[a];"
            "[3:v][1:v]overlay,crop=300:220:180:10[b];"
            "[3:v][2:v]overlay,crop=300:220:660:10[c];"
            "[a][b][c]hstack=3",
            "-frames:v", "1", "-update", "1", str(zoom),
        ],
        check=True,
    )
    print(f"Saved zoom strip: {zoom}", flush=True)


if __name__ == "__main__":
    main()
