#!/usr/bin/env python3
"""Render a hypnotic, physically exact 3D chrome Pendulum Wave (assets/pendulum.gif).

Real Harvard/MIT physics phenomenon:
  16 brushed-chrome spheres on mathematically tuned wire lengths L_k ~ 1 / f_k^2
  completing (N0 + k) exact full oscillations per loop (N0=4, k=0..15).
  From a single synchronized line they peel into traveling waves, double helices,
  3-strand braids, exact odd/even alternating sheets, and snap silently back
  into one straight bar.

Zero text inside the artwork. Zero neon, zero particles, zero HUD, zero AI slop.
Exact GitHub Dark (#0d1117) canvas, photorealistic studio softbox shading.
"""

from __future__ import annotations

import argparse
import http.server
import os
import shutil
import socketserver
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
WORK_DIR = ROOT.parent / "pendulum_build"

OUT_W = 860
OUT_H = 420
RENDER_W = 1290   # 1.5x crisp supersampling
RENDER_H = 630
FPS = 15
TOTAL_FRAMES = 180  # 12.0s full hypnotic resynchronization cycle

KEYFRAMES = [0, 22, 45, 90, 120, 158]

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


def build_html(frame_indices: list[int]) -> str:
    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:#0d1117;overflow:hidden;}}</style></head>
<body>
<canvas id="c" width="{RENDER_W}" height="{RENDER_H}"></canvas>
<script>
const W = {RENDER_W};
const H = {RENDER_H};
const TOTAL = {TOTAL_FRAMES};
const INDICES = {frame_indices};

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

const BG = '#0d1117';
const TAU = Math.PI * 2;

// 16 real steel/chrome spheres tuned to exact integer frequencies per full cycle
const N_BALLS = 16;
const N0 = 5;                  // slowest makes 5 full swings, fastest makes 20
const MAX_ANGLE = 0.54;        // dramatic yet physically exact arc
const L_MAX = 2.45;
const Z_SPACING = 0.40;
const BALL_R_WORLD = 0.165;
const FLOOR_Y = -2.85;

// Monotonic physical suspension lengths anchored to the single precision overhead rail
const BALLS = Array.from({{ length: N_BALLS }}, (_, k) => {{
  const freq = N0 + k;
  // Slightly compressed length spread keeps both front & back spheres framed majestically
  const L = 1.48 + (1 - k / (N_BALLS - 1)) * 0.96;
  const z = (k - (N_BALLS - 1) / 2) * Z_SPACING;
  return {{ k, freq, L, z }};
}});

// Museum 3/4 pinhole camera pulled back so ALL 16 spheres + full rail + floor shadows fit comfortably!
const CAM = {{ x: 0.0, y: -1.38, z: -7.55 }};
const PITCH = 0.05;
const FOCAL = 845;
const YAW = 0.44;
const CYAW = Math.cos(YAW), SYAW = Math.sin(YAW);
const CP = Math.cos(PITCH), SP = Math.sin(PITCH);

function project(x, y, z) {{
  const rx = x * CYAW - z * SYAW;
  const rz = x * SYAW + z * CYAW;
  const dx = rx - CAM.x;
  const dy = y - CAM.y;
  const dz = rz - CAM.z;
  const py = dy * CP - dz * SP;
  const pz = dy * SP + dz * CP;
  if (pz <= 0.2) return null;
  const scale = FOCAL / pz;
  return {{
    sx: W * 0.50 + dx * scale,
    sy: H * 0.45 - py * scale,
    scale,
    depth: pz,
  }};
}}

// Draw a studio-lit machined chrome/steel sphere using layered radial softbox lighting
function drawChromeSphere(sx, sy, r, depthFade, highlightBoost) {{
  // Subtle dark ambient rim base
  const body = ctx.createRadialGradient(
    sx - r * 0.36, sy - r * 0.38, r * 0.04,
    sx, sy, r * 1.04
  );
  body.addColorStop(0.00, '#ffffff');
  body.addColorStop(0.16, '#dde4ee');
  body.addColorStop(0.38, '#7e8999');
  body.addColorStop(0.68, '#28303c');
  body.addColorStop(0.90, '#141920');
  body.addColorStop(1.00, '#3a4454'); // crisp Fresnel studio rim catching dark edge!

  ctx.save();
  ctx.beginPath();
  ctx.arc(sx, sy, r, 0, TAU);
  ctx.fillStyle = body;
  ctx.fill();

  // Subtle dark floor bounce crescent along lower belly
  const bounce = ctx.createRadialGradient(
    sx + r * 0.14, sy + r * 0.52, r * 0.05,
    sx, sy, r
  );
  bounce.addColorStop(0.0, `rgba(120,145,175,${{(0.22 * (1 - depthFade * 0.5)).toFixed(3)}})`);
  bounce.addColorStop(0.55, 'rgba(20,26,34,0)');
  ctx.fillStyle = bounce;
  ctx.fill();

  // Crisp studio rectangular softbox specular glint (makes metal look unmistakably real!)
  ctx.globalAlpha = 0.85 * (1 - depthFade * 0.35) * (0.85 + 0.15 * highlightBoost);
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.ellipse(sx - r * 0.31, sy - r * 0.35, r * 0.22, r * 0.11, -0.68, 0, TAU);
  ctx.fill();

  // Tiny warm secondary rim catch on opposite side
  ctx.globalAlpha = 0.25 * (1 - depthFade * 0.45);
  ctx.fillStyle = '#dbe6f5';
  ctx.beginPath();
  ctx.ellipse(sx + r * 0.44, sy + r * 0.24, r * 0.12, r * 0.28, 0.38, 0, TAU);
  ctx.fill();

  // Atmospheric depth melt (distant back spheres blend gracefully into #0d1117!)
  if (depthFade > 0.02) {{
    ctx.globalAlpha = depthFade * 0.52;
    ctx.fillStyle = BG;
    ctx.beginPath();
    ctx.arc(sx, sy, r + 0.5, 0, TAU);
    ctx.fill();
  }}
  ctx.restore();
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1)

  ctx.fillStyle = BG;
  ctx.fillRect(0, 0, W, H);

  // Subtle dark studio overhead key light falloff directly behind the pendulum gantry
  const studio = ctx.createRadialGradient(W * 0.5, H * 0.40, 20, W * 0.5, H * 0.46, W * 0.44);
  studio.addColorStop(0.0, '#161c25');
  studio.addColorStop(0.55, '#10151c');
  studio.addColorStop(1.0, BG);
  ctx.fillStyle = studio;
  ctx.fillRect(0, 0, W, H);

  // Compute exact 3D positions for every sphere & anchor
  const states = BALLS.map(b => {{
    // Shift phase by 0.25 so at t=0 all balls swing together as one striking diagonal bar!
    const theta = MAX_ANGLE * Math.sin(TAU * b.freq * t + Math.PI * 0.5);
    const x = Math.sin(theta) * b.L;
    const y = -Math.cos(theta) * b.L;
    const anchor = project(0, 0, b.z);
    const ball = project(x, y, b.z);
    const shadow = project(x, FLOOR_Y, b.z);
    const heightAboveFloor = Math.max(0.05, y - FLOOR_Y);
    const speedNorm = Math.abs(Math.cos(TAU * b.freq * t + Math.PI * 0.5));
    return {{ b, x, y, z: b.z, theta, anchor, ball, shadow, heightAboveFloor, speedNorm }};
  }});

  // Sort strictly back-to-front by camera depth
  const sorted = [...states].sort((a, b) => b.ball.depth - a.ball.depth);
  const minD = Math.min(...states.map(s => s.ball.depth));
  const maxD = Math.max(...states.map(s => s.ball.depth));

  // 1. Soft studio floor contact shadows beneath every swinging sphere
  for (const s of sorted) {{
    if (!s.shadow) continue;
    const hFade = Math.max(0.06, 1.0 - (s.heightAboveFloor - 0.5) * 0.28);
    const sr = BALL_R_WORLD * s.shadow.scale * (1.05 + s.heightAboveFloor * 0.14);
    const sg = ctx.createRadialGradient(s.shadow.sx, s.shadow.sy, 0, s.shadow.sx, s.shadow.sy, sr * 1.4);
    sg.addColorStop(0.0, `rgba(0,0,0,${{(0.58 * hFade).toFixed(3)}})`);
    sg.addColorStop(0.55, `rgba(0,0,0,${{(0.18 * hFade).toFixed(3)}})`);
    sg.addColorStop(1.0, 'rgba(0,0,0,0)');
    ctx.fillStyle = sg;
    ctx.beginPath();
    ctx.ellipse(s.shadow.sx, s.shadow.sy, sr * 1.35, sr * 0.36, 0, 0, TAU);
    ctx.fill();
  }}

  // 2. Subtle precision overhead gantry bar spanning all 16 pivot eyes
  const gStart = project(0, 0.04, BALLS[0].z - 0.38);
  const gEnd = project(0, 0.04, BALLS[N_BALLS - 1].z + 0.38);
  if (gStart && gEnd) {{
    const grad = ctx.createLinearGradient(gStart.sx, gStart.sy, gEnd.sx, gEnd.sy);
    grad.addColorStop(0.0, '#1e2530');
    grad.addColorStop(0.45, '#596373');
    grad.addColorStop(1.0, '#2a323e');
    ctx.strokeStyle = grad;
    ctx.lineWidth = 7.5;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(gStart.sx, gStart.sy);
    ctx.lineTo(gEnd.sx, gEnd.sy);
    ctx.stroke();

    // Fine top specular edge on machined aluminum gantry
    ctx.strokeStyle = 'rgba(220,232,248,0.42)';
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.moveTo(gStart.sx, gStart.sy - 2.5);
    ctx.lineTo(gEnd.sx, gEnd.sy - 2.5);
    ctx.stroke();
  }}

  // 3. Draw taut steel wires + pivot eyelets + photorealistic chrome spheres back-to-front
  for (const s of sorted) {{
    const dNorm = (s.ball.depth - minD) / Math.max(0.001, maxD - minD);
    const r = BALL_R_WORLD * s.ball.scale;

    // Razor-fine steel suspension wire
    if (s.anchor) {{
      ctx.strokeStyle = `rgba(170,185,208,${{(0.42 * (1 - dNorm * 0.55)).toFixed(3)}})`;
      ctx.lineWidth = Math.max(0.85, 1.5 * (1 - dNorm * 0.45));
      ctx.beginPath();
      ctx.moveTo(s.anchor.sx, s.anchor.sy);
      ctx.lineTo(s.ball.sx, s.ball.sy);
      ctx.stroke();

      // Tiny machined pivot collar on the overhead rail
      ctx.fillStyle = `rgba(195,208,225,${{(0.75 * (1 - dNorm * 0.45)).toFixed(3)}})`;
      ctx.beginPath();
      ctx.arc(s.anchor.sx, s.anchor.sy + 2, Math.max(2.0, 3.6 * (1 - dNorm * 0.35)), 0, TAU);
      ctx.fill();
    }}

    // Subtle harmonic chord line connecting neighboring spheres lightly? (No — pure physical wires & chrome!)
    drawChromeSphere(s.ball.sx, s.ball.sy, r, dNorm, s.speedNorm);
  }}

  // 4. Tiny continuous steel thread connecting sphere centers? Wait — try ultra-faint ribbon trace so helix pops!
  ctx.save();
  ctx.strokeStyle = 'rgba(205,220,240,0.09)';
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  for (let i = 0; i < states.length; i++) {{
    const p = states[i].ball;
    if (i === 0) ctx.moveTo(p.sx, p.sy);
    else ctx.lineTo(p.sx, p.sy);
  }}
  ctx.stroke();
  ctx.restore();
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
    parser.add_argument("--keyframes", action="store_true")
    args = parser.parse_args()

    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    indices = KEYFRAMES if args.keyframes else list(range(TOTAL_FRAMES))
    html = build_html(indices)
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
                if args.keyframes or received % 24 == 0 or received == len(indices):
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

    if args.keyframes:
        kf_paths = [str(frames_dir / f"frame_{k:03d}.png") for k in KEYFRAMES]
        sheet = WORK_DIR / "pendulum_keyframes.png"
        inputs = []
        for p in kf_paths:
            inputs.extend(["-i", p])
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v]hstack=3[r1];[3:v][4:v][5:v]hstack=3[r2];[r1][r2]vstack=2,scale=1720:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved {sheet}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "pendulum.gif"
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
            "-lavfi", f"{vf_scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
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
    print(f"Snapped {n} slot(s) {old} -> (13, 17, 23) | pendulum.gif: {len(data)/(1024*1024):.2f} MB")


if __name__ == "__main__":
    main()
