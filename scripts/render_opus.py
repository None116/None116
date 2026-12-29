#!/usr/bin/env python3
"""Render a tactile, filmic launch banner/loop (assets/opus.gif) inspired by
Anthropic's 'Introducing Claude Opus 5.5' film (youtu.be/1f13Bl1sYkw):

  - Deep obsidian negative space melting into exact #0d1117
  - A huge, slowly rotating tactile macro-horizon sphere in the lower third
    with real 3D normal-mapped surface relief, micro-pitted glaze bubbles,
    subsurface rim warmth, and subtle 35mm film grain
  - Transitions seamlessly across 3 material states:
      1. Warm Golden Amber glaze  ->  'Semoof'
      2. Raw Terracotta surface   ->  '2,674'  (contributions · 194 days · 30d streak)
      3. Deep Slate-Teal mist     ->  'None116' (JavaScript 43.7% · TypeScript 39.3% · 15 repos)
  - Calm editorial serif typography dead-center above the horizon (normal case,
    zero caps mono, zero '//', zero corner brackets, zero status dots, zero neon).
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
WORK_DIR = ROOT.parent / "opus_build"

OUT_W = 720
OUT_H = 378
RENDER_W = 1000   # 1.39x crisp supersample
RENDER_H = 525
FPS = 15
TOTAL_FRAMES = 135  # 9.00s calm, deliberate cinema loop (3.0s per material act)

PREVIEW_FRAMES = [16, 66, 112]  # 1 sample from each of the 3 acts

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


def load_stats() -> dict:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    c = s["contributions"]
    r = s["repos"]
    raw_langs = list(s["languages_bytes"].items())
    tot_b = max(1, sum(v for _, v in raw_langs))
    js_pct = round(dict(raw_langs).get("JavaScript", 0) / tot_b * 100.0, 1)
    ts_pct = round(dict(raw_langs).get("TypeScript", 0) / tot_b * 100.0, 1)
    return {
        "login": s["login"],
        "total": c["total"],
        "active_days": c["active_days"],
        "max_streak": c["max_streak"],
        "repos_total": r["total"],
        "repos_priv": r["private"],
        "js_pct": js_pct,
        "ts_pct": ts_pct,
    }


def build_html(stats: dict, frame_indices: list[int]) -> str:
    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:#0d1117;overflow:hidden;}}</style></head>
<body>
<canvas id="gl" width="{RENDER_W}" height="{RENDER_H}" style="display:none"></canvas>
<canvas id="out" width="{RENDER_W}" height="{RENDER_H}"></canvas>
<script>
const W = {RENDER_W};
const H = {RENDER_H};
const TOTAL = {TOTAL_FRAMES};
const INDICES = {json.dumps(frame_indices)};
const S = {json.dumps(stats)};

const glCanvas = document.getElementById('gl');
const gl = glCanvas.getContext('webgl2', {{ preserveDrawingBuffer: true }})
        || glCanvas.getContext('webgl', {{ preserveDrawingBuffer: true }});
if (!gl) {{
  fetch('/error', {{ method: 'POST', body: 'no webgl' }});
  throw new Error('no webgl');
}}

const outCanvas = document.getElementById('out');
const ctx = outCanvas.getContext('2d', {{ alpha: false }});

const VS = `attribute vec2 aPos; void main() {{ gl_Position = vec4(aPos, 0.0, 1.0); }}`;

const FS = `
precision highp float;

uniform vec2 uRes;
uniform float uPhase;  // [0..1) seamless full cycle

const float TAU = 6.28318530718;

float hash21(vec2 p) {{
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}}

float vnoise(vec2 p) {{
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash21(i + vec2(0.0, 0.0)), hash21(i + vec2(1.0, 0.0)), u.x),
    mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}}

float fbm(vec2 p) {{
  float v = 0.0;
  float a = 0.5;
  mat2 m = mat2(0.80, -0.60, 0.60, 0.80);
  for (int i = 0; i < 5; i++) {{
    v += a * vnoise(p);
    p = m * p * 2.03 + vec2(11.3, 7.1);
    a *= 0.5;
  }}
  return v;
}}

// Cellular micro-droplets / pitted ceramic bubbles (exact tactile feel of Opus 5.5 amber glaze!)
float bubbles(vec2 p, float density, float maxRad) {{
  vec2 i = floor(p);
  vec2 f = fract(p) - 0.5;
  float minD = 9.0;
  float pit = 0.0;
  for (int y = -1; y <= 1; y++) {{
    for (int x = -1; x <= 1; x++) {{
      vec2 g = vec2(float(x), float(y));
      vec2 id = i + g;
      float h = hash21(id);
      if (h > density) {{
        vec2 off = (vec2(hash21(id + 3.7), hash21(id + 9.2)) - 0.5) * 0.56;
        float r = maxRad * mix(0.28, 1.0, hash21(id + 5.1));
        float d = length(f - g - off);
        if (d < r) {{
          float q = d / r;
          // Crisp dimple rim + recessed dark interior pit
          float rim = smoothstep(0.62, 0.90, q) * (1.0 - smoothstep(0.90, 1.0, q));
          float hole = 1.0 - smoothstep(0.0, 0.72, q);
          pit = max(pit, rim * 0.85 - hole * 1.15);
          // Subtle downward oil-drip tail on largest amber droplets
          minD = min(minD, q);
        }} else if (d < r * 1.45) {{
          pit -= (1.0 - smoothstep(r, r * 1.45, d)) * 0.14;
        }}
      }}
    }}
  }}
  return pit;
}}

// Smooth periodic 3-state material weights across uPhase in [0..1)
// State 0 (0.00-0.33): Golden Amber Glaze (Opus 5.5 hero thumbnail!)
// State 1 (0.33-0.67): Warm Raw Terracotta Ceramic (Opus 5.5 frame 2!)
// State 2 (0.67-1.00): Deep Slate-Teal Atmospheric Horizon (Opus 5.5 frame 3!)
vec3 materialWeights(float phase) {{
  float p = fract(phase);
  // Soft cosine-windowed crossfades centered at 0.0, 0.333, 0.667
  float d0 = min(abs(p - 0.165), 1.0 - abs(p - 0.165));
  float d1 = min(abs(p - 0.500), 1.0 - abs(p - 0.500));
  float d2 = min(abs(p - 0.835), 1.0 - abs(p - 0.835));
  float w0 = exp(-pow(d0 / 0.17, 4.0));
  float w1 = exp(-pow(d1 / 0.17, 4.0));
  float w2 = exp(-pow(d2 / 0.17, 4.0));
  float sum = w0 + w1 + w2 + 1e-5;
  return vec3(w0, w1, w2) / sum;
}}

void main() {{
  vec2 uv = gl_FragCoord.xy / uRes;
  float aspect = uRes.x / uRes.y;
  vec2 p = vec2((uv.x - 0.5) * aspect, uv.y - 0.5);

  vec3 mw = materialWeights(uPhase);

  // Subtle seamless rotation domain using circular loop motion (zero pop!)
  vec2 rotFlow = vec2(cos(uPhase * TAU), sin(uPhase * TAU)) * 0.62;
  float subtleDrift = sin(uPhase * TAU) * 0.14;

  // Vast curved tactile macro-sphere filling lower third of frame
  float R = 2.08;
  vec2 sc = vec2(subtleDrift * 0.18, -2.02 - mw.z * 0.18);
  vec2 d = p - sc;
  float dist = length(d);

  // Deep cinema pitch-black obsidian sky (matches Opus 5.5 framing with zero blue top seam!)
  vec3 skyBlack = vec3(0.008, 0.008, 0.010);
  vec3 ghDark = vec3(13.0 / 255.0, 17.0 / 255.0, 23.0 / 255.0);
  // State 2 atmospheric teal-slate mist rising smoothly from bottom edge (exact opus55_frame_3 look!)
  float mistGrad = exp(-pow(uv.y * 2.35, 1.35));
  float mistNoise = fbm(vec2(uv.x * 2.8 + rotFlow.x * 0.5, uv.y * 2.2 + rotFlow.y * 0.35));
  vec3 state2Bg = mix(vec3(0.032, 0.052, 0.062), vec3(0.28, 0.41, 0.46), mistGrad * (0.68 + 0.32 * mistNoise));
  vec3 bg = mix(skyBlack, state2Bg, mw.z);

  // Soft curved amber/terracotta horizon limb halo strictly behind sphere
  float rimDist = dist - R;
  float atmos = exp(-max(0.0, rimDist) / 0.065) * step(-0.02, rimDist) * (1.0 - mw.z);
  vec3 atmosAmber = vec3(0.72, 0.28, 0.025) * 0.55;
  vec3 atmosClay  = vec3(0.62, 0.22, 0.12) * 0.38;
  vec3 atmosCol = atmosAmber * mw.x + atmosClay * mw.y;

  vec3 col = bg + atmosCol * atmos * (1.0 - smoothstep(0.0, 0.72, abs(p.x)));

  float sphereMask = mw.x + mw.y;
  if (dist < R && sphereMask > 0.01) {{
    vec2 xy = d / R;
    float z = sqrt(max(0.0, 1.0 - dot(xy, xy)));
    vec3 N = normalize(vec3(xy.x, xy.y, z));

    vec2 suv = vec2(atan(N.x, N.z) * 1.75, N.y * 2.4) * 2.8 + rotFlow * 1.05;

    // 1. Rich honey-amber oil glaze + crisp dark micro-pinholes (exact Opus 5.5 macro feel!)
    float flow1 = fbm(suv * 1.45 + vec2(fbm(suv * 2.0) * 0.55));
    float flow2 = fbm(suv * 3.4 - rotFlow * 0.65);
    float b1 = bubbles(suv * 7.2, 0.90, 0.24);
    float b2 = bubbles(suv * 14.5 + 3.1, 0.88, 0.19);
    float bAmt = b1 + b2 * 0.70;

    // 2. Sculpted matte terracotta clay grain
    float clayGrain = fbm(suv * 4.8 + 7.2) * 0.55 + fbm(suv * 11.5) * 0.32;
    float clayRipple = sin(N.y * 24.0 + fbm(suv * 2.6) * 3.2) * 0.5 + 0.5;

    vec3 Np = normalize(N + vec3(
      bAmt * 0.14 * mw.x + (clayRipple - 0.5) * 0.07 * mw.y,
      (flow2 - 0.5) * 0.09 + bAmt * 0.12 * mw.x,
      0.0
    ));

    vec3 L = normalize(vec3(-0.22 + sin(uPhase * TAU) * 0.08, 0.58, 0.76));
    vec3 V = vec3(0.0, 0.0, 1.0);
    vec3 H = normalize(L + V);
    float diff = max(0.0, dot(Np, L));
    float spec = pow(max(0.0, dot(Np, H)), mix(42.0, 14.0, mw.y));
    float fres = pow(1.0 - max(0.0, dot(N, V)), 2.8);
    float edgeDark = smoothstep(-0.002, 0.085, -rimDist);

    // State 0: Deep Burnished Honey-Amber (moody, rich, zero lemon-yellow!)
    vec3 ambDark = vec3(0.16, 0.05, 0.005);
    vec3 ambMid  = vec3(0.64, 0.33, 0.03);
    vec3 ambHi   = vec3(0.92, 0.60, 0.10);
    vec3 colAmber = mix(ambDark, ambMid, smoothstep(0.05, 0.68, diff * 0.88 + flow1 * 0.30));
    colAmber = mix(colAmber, ambHi, smoothstep(0.55, 1.0, diff * 0.84 + flow1 * 0.34));
    // Rich dark pinholes & subtle warm glaze rim
    colAmber *= (1.0 + clamp(bAmt, -0.88, 0.25) * 0.96);
    colAmber += vec3(1.0, 0.76, 0.28) * spec * 0.32;
    // Deep burnt crimson-brown falloff along the curved horizon lip
    colAmber = mix(vec3(0.26, 0.045, 0.01), colAmber, edgeDark);
    colAmber *= (0.44 + 0.64 * (1.0 - fres * 0.50));
    colAmber *= (0.93 + 0.14 * flow2);

    // State 1: Warm Raw Terracotta Clay
    vec3 clayDark = vec3(0.14, 0.05, 0.035);
    vec3 clayMid  = vec3(0.58, 0.26, 0.16);
    vec3 clayHi   = vec3(0.80, 0.46, 0.32);
    vec3 colClay = mix(clayDark, clayMid, smoothstep(0.06, 0.72, diff * 0.95 + clayGrain * 0.28));
    colClay = mix(colClay, clayHi, smoothstep(0.58, 1.0, diff * 0.85 + clayRipple * 0.20));
    colClay = mix(vec3(0.08, 0.035, 0.028), colClay, edgeDark);
    colClay *= (0.74 + 0.26 * clayGrain);
    colClay += vec3(1.0, 0.74, 0.60) * spec * 0.10;

    vec3 sphereCol = (colAmber * mw.x + colClay * mw.y) / max(0.001, sphereMask);
    float aa = smoothstep(0.004, -0.004, rimDist);
    col = mix(col, sphereCol, aa * sphereMask);
  }}

  // Keep tiny subtle organic texture (low enough for velvety compact GIF encoding)
  float grain = (hash21(gl_FragCoord.xy + floor(uPhase * 135.0) * 19.3) - 0.5) * 0.012;
  col += grain * smoothstep(0.0, 0.08, length(col) + 0.03);

  // Crisp subtle rounded cinema aperture corners melting directly into #0d1117
  vec2 cUv = uv * 2.0 - 1.0;
  vec2 bDist = abs(cUv) - vec2(0.955, 0.935);
  float rCorner = length(max(bDist, 0.0)) + min(max(bDist.x, bDist.y), 0.0);
  float frameMask = 1.0 - smoothstep(0.036, 0.044, rCorner);
  col = mix(ghDark, clamp(col, 0.0, 1.0), frameMask);

  gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}}
`;

function compile(type, src) {{
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {{
    const err = gl.getShaderInfoLog(s);
    fetch('/error', {{ method: 'POST', body: err }});
    throw new Error(err);
  }}
  return s;
}}

const prog = gl.createProgram();
gl.attachShader(prog, compile(gl.VERTEX_SHADER, VS));
gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FS));
gl.linkProgram(prog);
if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {{
  const err = gl.getProgramInfoLog(prog);
  fetch('/error', {{ method: 'POST', body: err }});
  throw new Error(err);
}}
gl.useProgram(prog);

const buf = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
const loc = gl.getAttribLocation(prog, 'aPos');
gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

const uRes = gl.getUniformLocation(prog, 'uRes');
const uPhase = gl.getUniformLocation(prog, 'uPhase');
gl.viewport(0, 0, W, H);
gl.uniform2f(uRes, W, H);

const SERIF = "'Palatino Linotype', 'Book Antiqua', Georgia, 'Times New Roman', serif";
const SANS = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const norm = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const easeOutQuint = t => 1 - Math.pow(1 - t, 5);
const easeInCubic = t => t * t * t;

function drawCenteredSerif(title, sub, alpha, yShift=0) {{
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = clamp(alpha);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';

  // Soft filmic shadow behind white serif so it hovers cleanly over the horizon lip
  ctx.shadowColor = 'rgba(0,0,0,0.45)';
  ctx.shadowBlur = 16;
  ctx.font = `400 106px ${{SERIF}}`;
  ctx.fillStyle = '#f8f6f0';
  ctx.fillText(title, W * 0.5, H * 0.35 + yShift);

  if (sub) {{
    ctx.shadowBlur = 10;
    ctx.font = `400 21px ${{SANS}}`;
    ctx.fillStyle = 'rgba(244,240,232,0.78)';
    ctx.fillText(sub, W * 0.5, H * 0.35 + 68 + yShift);
  }}
  ctx.restore();
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0..1)
  gl.uniform1f(uPhase, t);
  gl.drawArrays(gl.TRIANGLES, 0, 6);
  gl.finish();

  ctx.drawImage(glCanvas, 0, 0);

  // Act 1 (0.00 - 0.33): Golden Amber Glaze -> 'Semoof'
  const a1 = easeOutQuint(norm(t, 0.01, 0.08)) * (1 - easeInCubic(norm(t, 0.25, 0.325)));
  const y1 = (1 - easeOutQuint(norm(t, 0.01, 0.09))) * 14 - easeInCubic(norm(t, 0.25, 0.325)) * 10;
  drawCenteredSerif('Semoof', null, a1, y1);

  // Act 2 (0.33 - 0.67): Terracotta Ceramic -> '2,674' + calm single line
  const a2 = easeOutQuint(norm(t, 0.34, 0.415)) * (1 - easeInCubic(norm(t, 0.585, 0.66)));
  const y2 = (1 - easeOutQuint(norm(t, 0.34, 0.42))) * 14 - easeInCubic(norm(t, 0.585, 0.66)) * 10;
  drawCenteredSerif(
    S.total.toLocaleString('en-US'),
    `contributions  ·  ${{S.active_days}} days  ·  ${{S.max_streak}}d streak`,
    a2, y2
  );

  // Act 3 (0.67 - 1.00): Slate-Teal Mist -> 'None116' + language summary
  const a3 = easeOutQuint(norm(t, 0.675, 0.75)) * (1 - easeInCubic(norm(t, 0.92, 0.99)));
  const y3 = (1 - easeOutQuint(norm(t, 0.675, 0.755))) * 14 - easeInCubic(norm(t, 0.92, 0.99)) * 10;
  drawCenteredSerif(
    S.login,
    `JavaScript ${{S.js_pct.toFixed(1)}}%  ·  TypeScript ${{S.ts_pct.toFixed(1)}}%  ·  ${{S.repos_total}} repos`,
    a3, y3
  );
}}

(async () => {{
  for (const fi of INDICES) {{
    renderFrame(fi);
    const blob = await new Promise(res => outCanvas.toBlob(res, 'image/png'));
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

    stats = load_stats()
    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    indices = PREVIEW_FRAMES if args.preview else list(range(TOTAL_FRAMES))
    html = build_html(stats, indices)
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
                if args.preview or received % 20 == 0 or received == len(indices):
                    print(f"Captured frame {idx:03d} ({received}/{len(indices)})", flush=True)
                self.send_response(200)
                self.end_headers()
            elif self.path == "/done":
                self.send_response(200)
                self.end_headers()
                done_evt.set()
            elif self.path == "/error":
                errors.append(data.decode("utf-8", errors="replace"))
                print("ERROR:", errors[-1], flush=True)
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
            chrome, "--headless=new",
            "--use-gl=angle", "--use-angle=swiftshader-webgl",
            "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
            "--no-sandbox", "--disable-dev-shm-usage",
            f"--user-data-dir={prof}",
            f"--window-size={RENDER_W},{RENDER_H}",
            f"http://127.0.0.1:{port}/index.html",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    t0 = time.time()
    ok = done_evt.wait(timeout=360)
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
        sheet = WORK_DIR / "opus_preview_trio.png"
        inputs = []
        for idx in PREVIEW_FRAMES:
            inputs.extend(["-i", str(frames_dir / f"frame_{idx:03d}.png")])
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex", "[0:v][1:v][2:v]hstack=3,scale=1800:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved {sheet}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "opus.gif"
    vf_scale = f"fps={FPS},scale={OUT_W}:{OUT_H}:flags=lanczos"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-vf", f"{vf_scale},palettegen=max_colors=112:reserve_transparent=0:stats_mode=diff",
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
    print(f"Snapped {n} slot(s) {old} -> (13, 17, 23) | opus.gif: {len(data)/(1024*1024):.2f} MB")


if __name__ == "__main__":
    main()
