#!/usr/bin/env python3
"""Render a full-drama seamless looping relativistic black hole (singularity.gif)
with swirling dual-layer Keplerian plasma, orbiting glowing sparks, twinkling
Einstein-lensed starfield, and exact #0d1117 edge melt.

Usage:
  python scripts/render_eclipse.py --preview   # renders 1 crisp PNG preview
  python scripts/render_eclipse.py             # renders full 60-frame GIF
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
WORK_DIR = ROOT.parent / "singularity_build"

WIDTH = 800
HEIGHT = 420
SUPERSAMPLE = 1.25
FPS = 18
FRAMES = 56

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


def load_weeks_normalized() -> list[float]:
    stats = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    weeks = stats["contributions"]["weeks"][-53:]
    totals = [sum(cnt for _, cnt in wk) for wk in weeks]
    peak = max(totals) if totals and max(totals) > 0 else 1
    norm = [t / peak for t in totals]
    smoothed = []
    n = len(norm)
    for i in range(n):
        v = 0.22 * norm[(i - 1) % n] + 0.56 * norm[i] + 0.22 * norm[(i + 1) % n]
        smoothed.append(round(v, 4))
    while len(smoothed) < 53:
        smoothed.append(0.0)
    return smoothed[:53]


def build_html(weeks: list[float], total_frames: int, preview_only: bool) -> str:
    rw = int(round(WIDTH * SUPERSAMPLE))
    rh = int(round(HEIGHT * SUPERSAMPLE))
    weeks_js = json.dumps(weeks)

    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:#0d1117;overflow:hidden;}}</style></head>
<body>
<canvas id="c" width="{rw}" height="{rh}"></canvas>
<script>
const TOTAL_FRAMES = {total_frames};
const PREVIEW_ONLY = {"true" if preview_only else "false"};
const WEEKS = {weeks_js};

const canvas = document.getElementById('c');
const gl = canvas.getContext('webgl2', {{ preserveDrawingBuffer: true, antialias: false }})
        || canvas.getContext('webgl', {{ preserveDrawingBuffer: true, antialias: false }});
if (!gl) {{
  fetch('/error', {{ method: 'POST', body: 'no webgl' }});
  throw new Error('no webgl');
}}

const VS = `
attribute vec2 aPos;
void main() {{ gl_Position = vec4(aPos, 0.0, 1.0); }}
`;

const FS = `
precision highp float;

uniform vec2 uRes;
uniform float uPhase;      // [0..1) strictly seamless periodic phase
uniform float uWeeks[53];  // real commit activity around 360 deg

const float PI = 3.14159265359;
const float TAU = 6.28318530718;

float hash21(vec2 p) {{
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}}

float vnoise2(vec2 p) {{
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash21(i + vec2(0.0, 0.0)), hash21(i + vec2(1.0, 0.0)), u.x),
    mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}}

// Strictly periodic angular fBM for zero seam at phi=0/TAU
float fbmPeriodic(float r, float phi, float rScale, float tShift) {{
  float val = 0.0;
  float amp = 0.54;
  float freq = 1.0;
  for (int i = 0; i < 5; i++) {{
    float a = phi * freq + tShift * (1.0 + float(i) * 0.42);
    vec2 p = vec2(cos(a), sin(a)) * (1.85 + r * rScale * 0.46)
           + vec2(r * rScale * freq * 0.65, float(i) * 17.3);
    val += amp * vnoise2(p);
    freq *= 2.0;
    amp *= 0.49;
  }}
  return val;
}}

float sampleCommitRing(float u) {{
  float x = fract(u) * 53.0;
  int i0 = int(floor(x));
  float f = fract(x);
  int i1 = i0 + 1;
  if (i1 >= 53) i1 = 0;
  float a = 0.0;
  float b = 0.0;
  for (int k = 0; k < 53; k++) {{
    if (k == i0) a = uWeeks[k];
    if (k == i1) b = uWeeks[k];
  }}
  return mix(a, b, f * f * (3.0 - 2.0 * f));
}}

// High-energy dual-phase Keplerian plasma with bright sweeping arcs!
float diskNoise(float r, float phi, float phase) {{
  float swirl = 4.2 * log(max(r, 0.5)) - 0.52 * r;
  float angBase = phi + swirl;
  // Energetic loop-safe flow: integer multiples in periodic space
  float p1 = fract(phase);
  float p2 = fract(phase + 0.5);
  float w2 = abs(2.0 * p1 - 1.0);

  // Full 2*PI revolution per loop feels dynamically alive & hypnotic!
  float n1 = fbmPeriodic(r, angBase, 2.05, -TAU * p1 * 1.0);
  float n2 = fbmPeriodic(r, angBase + 1.57, 2.05, -TAU * p2 * 1.0);
  float f1 = fbmPeriodic(r, angBase, 3.65, -TAU * p1 * 2.0);
  float f2 = fbmPeriodic(r, angBase + 2.35, 3.65, -TAU * p2 * 2.0);

  float coarse = mix(n1, n2, w2);
  float fine = mix(f1, f2, w2);

  // Sharp luminous silk streams + traveling golden wave crest
  float bandA = 0.5 + 0.5 * sin(r * 11.2 + coarse * 4.2 - phase * TAU * 1.0);
  float bandB = 0.5 + 0.5 * sin(r * 18.8 - fine * 3.1 + phi * 2.0 - phase * TAU * 2.0);
  float bands = pow(bandA, 1.45) * 0.62 + pow(bandB, 2.0) * 0.48;

  // Real None116 53-week commit flare orbiting smoothly around the corona
  float yearMod = sampleCommitRing(phi / TAU - phase);
  float flarePulse = 0.78 + 1.25 * yearMod;

  float base = pow(max(0.0, coarse * 0.64 + fine * 0.46), 1.32);
  return base * (0.46 + 0.96 * bands) * flarePulse;
}}

vec3 blackbodyTint(float temp) {{
  // Dramatic cinematic palette: obsidian crimson -> molten copper -> blazing gold -> pure ivory -> electric ice rim
  vec3 c0 = vec3(0.24, 0.03, 0.04);
  vec3 c1 = vec3(0.98, 0.30, 0.06);
  vec3 c2 = vec3(1.00, 0.64, 0.22);
  vec3 c3 = vec3(1.00, 0.93, 0.78);
  vec3 c4 = vec3(0.80, 0.92, 1.00);
  vec3 col = mix(c0, c1, smoothstep(0.00, 0.25, temp));
  col = mix(col, c2, smoothstep(0.22, 0.52, temp));
  col = mix(col, c3, smoothstep(0.48, 0.78, temp));
  col = mix(col, c4, smoothstep(0.75, 1.12, temp));
  return col;
}}

// Crisp twinkling deep-space starfield + breathing sapphire-indigo nebula
vec3 starfield(vec3 d, float phase) {{
  vec3 ad = abs(d);
  vec2 uv = (ad.x > ad.y && ad.x > ad.z) ? d.yz / ad.x :
            (ad.y > ad.z) ? d.xz / ad.y : d.xy / ad.z;
  vec3 col = vec3(0.0);
  for (int i = 0; i < 3; i++) {{
    float scale = (i == 0) ? 46.0 : (i == 1) ? 98.0 : 185.0;
    vec2 gv = fract(uv * scale) - 0.5;
    vec2 id = floor(uv * scale) + float(i) * 41.3;
    float h = hash21(id);
    float thresh = (i == 0) ? 0.980 : (i == 1) ? 0.978 : 0.976;
    if (h > thresh) {{
      vec2 off = (vec2(hash21(id + 3.1), hash21(id + 7.4)) - 0.5) * 0.55;
      float dist = length(gv - off);
      float rad = (i == 0) ? 0.11 : 0.088;
      float tw = 0.68 + 0.32 * sin(phase * TAU * (1.0 + floor(h * 3.0)) + h * 19.7);
      float bright = smoothstep(rad, 0.0, dist) * ((h - thresh) / (1.0 - thresh)) * tw;
      float tint = hash21(id + 11.9);
      vec3 scol = mix(vec3(0.72, 0.86, 1.0), vec3(1.0, 0.86, 0.66), tint);
      float w = (i == 0) ? 1.45 : (i == 1) ? 0.85 : 0.45;
      col += scol * bright * w;
    }}
  }}
  // Subtle dramatic sapphire-violet galactic band curving behind the singularity
  float band = exp(-pow(d.y * 3.2 - d.x * 0.85, 2.0));
  float neb = vnoise2(d.xz * 3.6 + vec2(cos(phase * TAU), sin(phase * TAU)) * 0.08)
            * vnoise2(d.xy * 7.2 + d.z * 2.0);
  col += vec3(0.085, 0.115, 0.235) * band * neb * 1.35;
  col += vec3(0.10, 0.055, 0.145) * exp(-pow(d.y * 2.6 + d.x * 1.2, 2.0)) * neb * 0.65;
  return col;
}}

// Razor-crisp orbiting luminous stardust streaks (continuous segment SDF, no double-dots!)
vec3 orbitingSparks(vec2 ruv, float phase) {{
  vec3 col = vec3(0.0);
  for (int i = 0; i < 24; i++) {{
    float fi = float(i);
    float seed = hash21(vec2(fi * 1.73, fi * 9.17));
    float seed2 = hash21(vec2(fi * 5.41, fi * 2.93));
    float seed3 = hash21(vec2(fi * 3.19, fi * 7.61));
    float speed = (seed > 0.58) ? 2.0 : 1.0;
    float ang = seed * TAU - phase * TAU * speed;
    float a = mix(0.32, 0.88, seed2);
    float b = mix(0.085, 0.255, seed3);
    float tilt = (seed2 - 0.5) * 0.22;
    float ct = cos(tilt), st = sin(tilt);
    float z = sin(ang);
    vec2 p0 = vec2(cos(ang) * a, z * b);
    vec2 vel = normalize(vec2(-sin(ang) * a, cos(ang) * b));
    float streakLen = mix(0.016, 0.042, seed3) * speed;
    vec2 p1 = p0 - vel * streakLen;
    // Rotate orbit slightly around X/Y for rich 3D parallax
    vec2 sp = mat2(ct, -st, st, ct) * p0;
    vec2 sp1 = mat2(ct, -st, st, ct) * p1;

    float behindShadow = (z > 0.0 && length(sp) < 0.235) ? 0.0 : 1.0;
    // Exact distance to tapered line segment
    vec2 ba = sp1 - sp;
    float h = clamp(dot(ruv - sp, ba) / max(1e-5, dot(ba, ba)), 0.0, 1.0);
    float d = length((ruv - sp) - ba * h);
    float taper = pow(1.0 - h, 1.6);
    float rHead = mix(0.0020, 0.0038, seed3);
    float core = exp(-d / rHead * 1.45) * taper;
    float halo = exp(-d / (rHead * 3.2) * 1.6) * taper * 0.32;
    float headDot = exp(-length(ruv - sp) / (rHead * 1.25) * 1.6) * 0.85;
    vec3 sc = mix(vec3(1.0, 0.78, 0.42), vec3(0.80, 0.91, 1.0), step(0.55, seed));
    col += sc * (core + halo + headDot) * behindShadow * mix(0.45, 1.05, seed2);
  }}
  return col;
}}

vec3 aces(vec3 x) {{
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}}

void main() {{
  vec2 uv = (gl_FragCoord.xy - 0.5 * uRes) / uRes.y;

  // Monumental cinematic tilt with gentle organic camera drift
  float roll = -0.15 + sin(uPhase * TAU) * 0.012;
  float cr = cos(roll), sr = sin(roll);
  vec2 ruv = mat2(cr, -sr, sr, cr) * uv;

  float camElev = 0.145 + cos(uPhase * TAU) * 0.012;
  float camDist = 25.0;
  vec3 ro = vec3(0.0, camElev * camDist, -camDist);
  vec3 forward = normalize(-ro);
  vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), forward));
  vec3 up = cross(forward, right);

  vec3 rd = normalize(forward * 1.84 + right * ruv.x + up * ruv.y);

  // Schwarzschild curved photon geodesic raymarch
  const float RS = 1.0;
  const float R_HORIZON = 1.06;
  const float R_IN = 1.80;
  const float R_OUT = 9.2;

  vec3 pos = ro;
  vec3 vel = rd;
  float h2 = dot(cross(pos, vel), cross(pos, vel));

  vec3 accum = vec3(0.0);
  float alpha = 0.0;
  bool absorbed = false;
  float photonGlow = 0.0;

  for (int i = 0; i < 168; i++) {{
    float r2 = dot(pos, pos);
    float r = sqrt(r2);

    if (r < R_HORIZON) {{
      absorbed = true;
      break;
    }}
    if (r > 36.0 && dot(pos, vel) > 0.0) {{
      break;
    }}

    float diskDist = abs(pos.y);
    float stepLen = clamp(r * 0.068, 0.032, 0.70);
    if (r > R_IN - 0.5 && r < R_OUT + 0.6) {{
      stepLen = min(stepLen, max(0.025, diskDist * 0.25 + 0.018));
    }}

    vec3 acc = -1.5 * RS * h2 * pos / (r2 * r2 * r);
    vel = normalize(vel + acc * stepLen);
    vec3 nextPos = pos + vel * stepLen;

    // Breathing incandescent photon sphere rim
    float ringDist = abs(r - 1.54);
    float ringPulse = 1.0 + 0.14 * sin(uPhase * TAU * 2.0);
    photonGlow += exp(-ringDist * 11.2) * stepLen * 0.042 * ringPulse;

    float yAbs = abs(pos.y);
    float thickness = mix(0.088, 0.30, smoothstep(R_IN, R_OUT, r));
    if (r > R_IN - 0.22 && r < R_OUT + 0.35 && yAbs < thickness * 2.6) {{
      float vProfile = exp(-pow(yAbs / thickness, 2.0) * 1.9);
      float rNorm = clamp((r - R_IN) / (R_OUT - R_IN), 0.0, 1.0);
      float rFade = smoothstep(0.0, 0.08, rNorm) * pow(1.0 - rNorm, 1.38);

      float phi = atan(pos.z, pos.x);
      float n = diskNoise(r, phi, uPhase);

      vec3 tangent = normalize(vec3(-pos.z, 0.0, pos.x));
      float doppler = dot(tangent, -vel);
      float beam = pow(clamp(1.0 + doppler * 0.35, 0.62, 1.64), 1.42);

      float temp = mix(1.12, 0.12, pow(rNorm, 0.78)) * (0.86 + 0.32 * doppler) + n * 0.28;
      vec3 emitCol = blackbodyTint(temp);

      float density = n * vProfile * rFade * 1.24 * stepLen;
      vec3 contrib = emitCol * beam * density * 3.45;

      float T = 1.0 - alpha;
      accum += T * contrib;
      alpha += T * clamp(density * 1.42, 0.0, 0.96);
    }}

    pos = nextPos;
    if (alpha > 0.992) break;
  }}

  vec3 bgStars = absorbed ? vec3(0.0) : starfield(normalize(vel), uPhase);

  // Hot white-gold photon sphere ring
  float pRingSmooth = pow(max(0.0, photonGlow), 1.08);
  vec3 photonCol = vec3(1.0, 0.89, 0.72) * pRingSmooth * 1.65;

  // Dramatic outer corona bloom + orbiting luminous sparks (keeps center shadow velvet black!)
  float outsideShadow = absorbed ? 0.0 : 1.0;
  float pulse = 0.92 + 0.12 * sin(uPhase * TAU);
  float coreHalo = exp(-dot(ruv * vec2(0.54, 1.15), ruv * vec2(0.54, 1.15)) * 4.4);
  float warmGlow = exp(-dot(ruv * vec2(0.80, 2.05), ruv * vec2(0.80, 2.05)) * 6.2);
  vec3 flare = (vec3(1.0, 0.68, 0.34) * warmGlow * 0.11
              + vec3(0.42, 0.58, 1.0) * coreHalo * 0.075) * pulse * (outsideShadow * 0.88 + alpha * 0.62);

  // Crisp subtle horizontal anamorphic glint across the blazing bright core
  float anam = exp(-abs(ruv.y) * 44.0) * exp(-abs(ruv.x) * 1.55) * outsideShadow;
  vec3 anamCol = vec3(1.0, 0.88, 0.68) * anam * 0.14 * pulse;

  vec3 sparks = orbitingSparks(ruv, uPhase);

  vec3 col = bgStars * (1.0 - alpha * 0.94) + accum + photonCol + flare + anamCol + sparks;

  col = aces(col * 1.28);
  col = pow(col, vec3(0.90));

  // Seamless elliptical melt into exact GitHub Dark (#0d1117)
  vec3 ghDark = vec3(13.0 / 255.0, 17.0 / 255.0, 23.0 / 255.0);
  vec2 q = (gl_FragCoord.xy / uRes) * 2.0 - 1.0;
  float rEll = length(q * vec2(0.92, 0.96));
  float vig = smoothstep(1.02, 0.50, rEll);
  col = mix(ghDark, col, vig);

  float dither = (hash21(gl_FragCoord.xy + uPhase * 91.7) - 0.5) * (0.6 / 255.0);
  col = clamp(col + dither, 0.0, 1.0);

  gl_FragColor = vec4(col, 1.0);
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
const uWeeks = gl.getUniformLocation(prog, 'uWeeks');

gl.viewport(0, 0, canvas.width, canvas.height);
gl.uniform2f(uRes, canvas.width, canvas.height);
gl.uniform1fv(uWeeks, new Float32Array(WEEKS));

async function renderAndUpload(idx) {{
  gl.uniform1f(uPhase, idx / TOTAL_FRAMES);
  gl.drawArrays(gl.TRIANGLES, 0, 6);
  gl.finish();
  const blob = await new Promise(res => canvas.toBlob(res, 'image/png'));
  await fetch('/frame/' + idx, {{ method: 'POST', body: blob }});
}}

(async () => {{
  if (PREVIEW_ONLY) {{
    await renderAndUpload(0);
  }} else {{
    for (let i = 0; i < TOTAL_FRAMES; i++) {{
      await renderAndUpload(i);
    }}
  }}
  await fetch('/done', {{ method: 'POST', body: 'ok' }});
}})().catch(e => fetch('/error', {{ method: 'POST', body: String(e) }}));
</script>
</body>
</html>
"""


def snap_gif_border(gif_path: Path, target_rgb: tuple[int, int, int] = (13, 17, 23)) -> None:
    """Force the GIF outer corner palette slot to exact #0d1117 so there is zero seam."""
    raw = subprocess.check_output(
        [
            "ffmpeg", "-loglevel", "error", "-i", str(gif_path),
            "-frames:v", "1", "-vf", "crop=1:1:2:2",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
    )
    old = tuple(raw[:3])
    data = bytearray(gif_path.read_bytes())
    assert data[:6] in (b"GIF89a", b"GIF87a")
    packed = data[10]
    gct_size = 3 * (1 << ((packed & 0x07) + 1))
    replaced = 0
    for i in range(13, 13 + gct_size, 3):
        if tuple(data[i:i + 3]) == old:
            data[i:i + 3] = bytes(target_rgb)
            replaced += 1
    gif_path.write_bytes(data)
    print(f"Snapped {replaced} GCT slot(s) from {old} -> {target_rgb}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()

    weeks = load_weeks_normalized()
    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    html = build_html(weeks, FRAMES, args.preview)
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
                if received % 10 == 0 or args.preview:
                    print(f"Captured frame {idx:03d} ({received}/{'1' if args.preview else FRAMES})", flush=True)
                self.send_response(200)
                self.end_headers()
            elif self.path == "/done":
                self.send_response(200)
                self.end_headers()
                done_evt.set()
            elif self.path == "/error":
                errors.append(data.decode("utf-8", errors="replace"))
                print("SHADER/JS ERROR:", errors[-1], flush=True)
                self.send_response(200)
                self.end_headers()
                done_evt.set()
            else:
                self.send_response(404)
                self.end_headers()

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    chrome = find_chrome()
    profile_dir = WORK_DIR / "chrome-prof"
    profile_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            chrome,
            "--headless=new",
            "--use-gl=angle",
            "--use-angle=swiftshader-webgl",
            "--enable-unsafe-swiftshader",
            "--ignore-gpu-blocklist",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--user-data-dir={profile_dir}",
            f"--window-size={int(WIDTH * SUPERSAMPLE)},{int(HEIGHT * SUPERSAMPLE)}",
            f"http://127.0.0.1:{port}/index.html",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    t0 = time.time()
    finished = done_evt.wait(timeout=600)
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    httpd.shutdown()

    if not finished:
        raise SystemExit("Timed out waiting for Chrome WebGL render")
    if errors:
        raise SystemExit(f"Render failed: {errors[0]}")
    print(f"Rendered {received} frame(s) in {time.time() - t0:.1f}s", flush=True)

    if args.preview:
        preview_out = WORK_DIR / "singularity_preview.png"
        shutil.copy2(frames_dir / "frame_000.png", preview_out)
        print(f"Saved preview: {preview_out}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "singularity.gif"
    vf_scale = f"fps={FPS},scale={WIDTH}:{HEIGHT}:flags=lanczos"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-vf", f"{vf_scale},palettegen=max_colors=128:reserve_transparent=0:stats_mode=single",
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
    snap_gif_border(out_gif, (13, 17, 23))
    size_mb = out_gif.stat().st_size / (1024 * 1024)
    print(f"Encoded {out_gif} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
