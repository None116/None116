#!/usr/bin/env python3
"""Render a hypnotic, zero-slop 3D isometric kinetic sculpture (assets/sculpture.gif).

Every single column of the 53x7 grid is a real day from None116's 2026 GitHub
contribution calendar, rendered as a matte anodized aluminum pin-block with
subtle top-cap GitHub greens. A continuous harmonic traveling wave sweeps
diagonally across the sculpture like a physical motorized pin-screen.

Zero text inside the artwork. Zero glows, zero particles, zero HUD, zero slop.
Exact GitHub Dark (#0d1117) canvas, seamless loop (96 frames @ 16 fps = 6.0s).
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
ASSETS_DIR = ROOT / "assets"
WORK_DIR = ROOT.parent / "sculpture_build"

OUT_W = 860
OUT_H = 390
RENDER_W = 1290   # 1.5x crisp supersampling
RENDER_H = 585
FPS = 16
TOTAL_FRAMES = 96  # 6.00s seamless periodic loop

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    found = shutil.which("chrome") or shutil.which("google-chrome") or shutil.which("chromium")
    if found:
        return found
    raise SystemExit("Chrome executable not found")


def load_grid() -> list[list[int]]:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    weeks = s["contributions"]["weeks"][-53:]
    grid = []
    for wk in weeks:
        col = [cnt for _, cnt in wk]
        while len(col) < 7:
            col.append(0)
        grid.append(col[:7])
    return grid


def build_html(grid: list[list[int]], frame_indices: list[int]) -> str:
    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:#0d1117;overflow:hidden;}}</style></head>
<body>
<canvas id="c" width="{RENDER_W}" height="{RENDER_H}"></canvas>
<script>
const W = {RENDER_W};
const H = {RENDER_H};
const TOTAL = {TOTAL_FRAMES};
const INDICES = {json.dumps(frame_indices)};
const GRID = {json.dumps(grid)}; // [53][7]

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

const BG = '#0d1117';
const COLS = GRID.length; // 53
const ROWS = 7;
const TAU = Math.PI * 2;

let MAX_CNT = 1;
for (let c = 0; c < COLS; c++)
  for (let r = 0; r < ROWS; r++)
    if (GRID[c][r] > MAX_CNT) MAX_CNT = GRID[c][r];

function hexRgb(h) {{
  return [parseInt(h.slice(1,3),16), parseInt(h.slice(3,5),16), parseInt(h.slice(5,7),16)];
}}
function mixCol(c1, c2, t) {{
  const u = Math.max(0, Math.min(1, t));
  return `rgb(${{Math.round(c1[0]+(c2[0]-c1[0])*u)}},${{Math.round(c1[1]+(c2[1]-c1[1])*u)}},${{Math.round(c1[2]+(c2[2]-c1[2])*u)}})`;
}}

// Calibrated physical anodized matte aluminum + GitHub green enamel caps
const BASE_TOP = hexRgb('#1c232d');
const G1_TOP = hexRgb('#134c2f');
const G2_TOP = hexRgb('#19753c');
const G3_TOP = hexRgb('#2ea043');
const G4_TOP = hexRgb('#56d364');
const HI_TOP = hexRgb('#9be9a8');

const SIDE_L_DARK = hexRgb('#141a23');
const SIDE_L_LIT = hexRgb('#2b4f3d');
const SIDE_R_DARK = hexRgb('#090d12');
const SIDE_R_LIT = hexRgb('#11221b');

function topBaseColor(cnt) {{
  if (cnt <= 0) return BASE_TOP;
  const q = Math.sqrt(cnt / MAX_CNT);
  if (q < 0.30) return G1_TOP;
  if (q < 0.54) return G2_TOP;
  if (q < 0.78) return G3_TOP;
  return G4_TOP;
}}

// Oblique architectural axonometric projection tailored so 53x7 sweeps dramatically across the full 860x390 frame!
// Week axis runs gently down-right; Weekday axis runs down-left for crisp depth & visible 3-face geometry.
const VX_C = 18.0, VY_C = 4.15;     // balanced breathing room on left & right margins
const VX_R = -16.0, VY_R = 13.6;
const BW = 0.78;

const cxOff = (c) => c - (COLS - 1) / 2;
const ryOff = (r) => r - (ROWS - 1) / 2;

function proj(c, r, z) {{
  const dc = cxOff(c);
  const dr = ryOff(r);
  const x = W * 0.5 + dc * VX_C + dr * VX_R;
  const y = H * 0.63 + dc * VY_C + dr * VY_R - z;
  return [x, y];
}}

function drawPoly(pts, fill, stroke=null, lw=0.6) {{
  ctx.beginPath();
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {{
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lw;
    ctx.stroke();
  }}
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1) strictly periodic
  ctx.fillStyle = BG;
  ctx.fillRect(0, 0, W, H);

  // Subtle recessed base shadow plane right beneath the floating pin-screen
  const basePts = [
    proj(-0.9, -0.9, -6),
    proj(COLS - 0.1, -0.9, -6),
    proj(COLS - 0.1, ROWS - 0.1, -6),
    proj(-0.9, ROWS - 0.1, -6),
  ];
  drawPoly(basePts, '#080b10', '#181f29', 1.2);

  // Painter's algorithm sort strictly back-to-front by screen base Y so occlusion is 100% physically exact!
  const items = [];
  for (let c = 0; c < COLS; c++) {{
    for (let r = 0; r < ROWS; r++) {{
      const depthKey = c * VY_C + r * VY_R;
      items.push({{ c, r, depthKey }});
    }}
  }}
  items.sort((a, b) => a.depthKey - b.depthKey);

  const half = BW / 2;

  for (const {{ c, r }} of items) {{
    const cnt = GRID[c][r];
    const u = c / (COLS - 1);
    const v = r / (ROWS - 1);

    // Real commit height baseline + dual-harmonic mechanical traveling wave (strictly periodic in t!)
    const dataH = cnt > 0 ? (18 + Math.pow(cnt / MAX_CNT, 0.62) * 145) : 0;

    // Primary smooth traveling wave sweeping left-to-right across the year (1 full cycle per loop)
    const ph1 = (u * 2.2 + v * 0.42 - t) * TAU;
    const wave1 = (0.5 + 0.5 * Math.sin(ph1));
    // Secondary crisp mechanical crest harmonic (2 cycles per loop)
    const ph2 = (u * 1.15 - v * 0.85 - t * 2.0) * TAU;
    const wave2 = 0.5 + 0.5 * Math.cos(ph2);

    // Sculpted physical actuation: dormant days breathe gently; active commit towers surge majestically!
    const crest = Math.pow(wave1, 2.2) * 0.72 + Math.pow(wave2, 3.0) * 0.28;
    const idleLift = 10 + 18 * Math.pow(wave1, 2.6);
    const z = idleLift + dataH * (0.48 + 0.72 * crest);

    // Subtle specular sheen riding strictly the crest of the physical wave
    const sheen = Math.pow(crest, 2.0);
    const actFrac = cnt > 0 ? Math.min(1, Math.sqrt(cnt / MAX_CNT) * 0.9 + 0.15) : 0;

    // Top 4 corners (at elevation z) & bottom 4 corners (at z = 0)
    const tNW = proj(c - half, r - half, z);
    const tNE = proj(c + half, r - half, z);
    const tSE = proj(c + half, r + half, z);
    const tSW = proj(c - half, r + half, z);

    const bNE = proj(c + half, r - half, 0);
    const bSE = proj(c + half, r + half, 0);
    const bSW = proj(c - half, r + half, 0);

    // Depth-calibrated side shading (real studio key light from upper-left!)
    const lTint = mixCol(SIDE_L_DARK, SIDE_L_LIT, actFrac * (0.35 + 0.65 * sheen));
    const rTint = mixCol(SIDE_R_DARK, SIDE_R_LIT, actFrac * (0.28 + 0.55 * sheen));

    // Front-left face (facing camera-left-front): SW -> SE
    drawPoly([tSW, tSE, bSE, bSW], lTint, '#0d1218', 0.45);
    // Front-right face (in deeper studio shadow): SE -> NE
    drawPoly([tSE, tNE, bNE, bSE], rTint, '#080b0f', 0.45);

    // Top enamel cap (receives crisp overhead studio key light on wave crest!)
    const rawTop = topBaseColor(cnt);
    const topFill = cnt > 0
      ? mixCol(rawTop, HI_TOP, sheen * 0.46)
      : mixCol(BASE_TOP, hexRgb('#2a3442'), sheen * 0.62);
    drawPoly([tNW, tNE, tSE, tSW], topFill, null);

    // Razor 0.9px machined chamfer highlight along leading upper-left edge (physical CNC gleam!)
    ctx.strokeStyle = cnt > 0
      ? `rgba(210,255,220,${{(0.16 + 0.34 * sheen).toFixed(2)}})`
      : `rgba(180,200,225,${{(0.06 + 0.14 * sheen).toFixed(2)}})`;
    ctx.lineWidth = 0.9;
    ctx.beginPath();
    ctx.moveTo(tSW[0], tSW[1]);
    ctx.lineTo(tNW[0], tNW[1]);
    ctx.lineTo(tNE[0], tNE[1]);
    ctx.stroke();

    // Subtle dark front lip bevel for crisp separation between stacked rows
    ctx.strokeStyle = 'rgba(0,0,0,0.42)';
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    ctx.moveTo(tSW[0], tSW[1]);
    ctx.lineTo(tSE[0], tSE[1]);
    ctx.lineTo(tNE[0], tNE[1]);
    ctx.stroke();
  }}
}}

(async () => {{
  for (const fi of INDICES) {{
    renderFrame(fi);
    const blob = await new Promise(res => canvas.toBlob(res, 'image/png'));
    await fetch('/frame/' + fi, {{ method: 'POST', body: blob }});
  }}
  await fetch('/done', {{ method: 'POST', body: 'ok' }});
}})().catch(e => fetch('/error', {{ method: 'POST', body: String(e) }}));
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()

    grid = load_grid()
    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    indices = [0] if args.preview else list(range(TOTAL_FRAMES))
    html = build_html(grid, indices)
    (WORK_DIR / "index.html").write_text(html, encoding="utf-8")

    done_evt = threading.Event()
    errors: list[str] = []
    received = 0

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):
            pass

        def do_GET(self):
            if self.path == "/" or self.path.startswith("/index.html"):
                body = (WORK_DIR / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            nonlocal received
            length = int(self.headers.get("Content-Length", "0"))
            data = self.rfile.read(length) if length > 0 else b""
            if self.path.startswith("/frame/"):
                idx = int(self.path.split("/")[-1])
                (frames_dir / f"frame_{idx:03d}.png").write_bytes(data)
                received += 1
                if args.preview or received % 16 == 0 or received == len(indices):
                    print(f"Captured frame {idx:03d} ({received}/{len(indices)})", flush=True)
                self.send_response(200)
                self.end_headers()
            elif self.path == "/done":
                self.send_response(200)
                self.end_headers()
                done_evt.set()
            elif self.path == "/error":
                errors.append(data.decode("utf-8", errors="replace"))
                print("JS ERROR:", errors[-1], flush=True)
                self.send_response(200)
                self.end_headers()
                done_evt.set()

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    chrome = find_chrome()
    prof = WORK_DIR / "chrome-prof"
    prof.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--disable-dev-shm-usage", f"--user-data-dir={prof}",
            f"--window-size={RENDER_W},{RENDER_H}",
            f"http://127.0.0.1:{port}/index.html",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    t0 = time.time()
    ok = done_evt.wait(timeout=180)
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    httpd.shutdown()

    if not ok:
        raise SystemExit("Timed out")
    if errors:
        raise SystemExit(errors[0])
    print(f"Rendered {received} frame(s) in {time.time() - t0:.1f}s", flush=True)

    if args.preview:
        prev = WORK_DIR / "sculpture_preview.png"
        shutil.copy2(frames_dir / "frame_000.png", prev)
        print(f"Saved {prev}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "sculpture.gif"
    vf_scale = f"fps={FPS},scale={OUT_W}:{OUT_H}:flags=lanczos"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-vf", f"{vf_scale},palettegen=max_colors=96:reserve_transparent=0:stats_mode=diff",
            "-frames:v", "1", "-update", "1",
            str(palette),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-i", str(palette),
            "-lavfi", f"{vf_scale}[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle",
            "-loop", "0",
            str(out_gif),
        ],
        check=True,
    )

    raw = subprocess.check_output(
        ["ffmpeg", "-loglevel", "error", "-i", str(out_gif), "-frames:v", "1",
         "-vf", "crop=1:1:4:4", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    old = tuple(raw[:3])
    data = bytearray(out_gif.read_bytes())
    gct_size = 3 * (1 << ((data[10] & 0x07) + 1))
    n = 0
    for i in range(13, 13 + gct_size, 3):
        if tuple(data[i:i + 3]) == old:
            data[i:i + 3] = bytes((13, 17, 23))
            n += 1
    out_gif.write_bytes(data)
    print(f"Snapped {n} slot(s) {old} -> (13, 17, 23) | sculpture.gif: {len(data)/(1024*1024):.2f} MB")


if __name__ == "__main__":
    main()
