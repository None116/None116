#!/usr/bin/env python3
"""Render a seamless looping relativistic black hole (eclipse.gif) driven by
None116's real 53-week commit calendar via headless Chrome WebGL + ffmpeg.

Usage:
  python scripts/render_eclipse.py --preview   # renders 1 crisp PNG preview
  python scripts/render_eclipse.py             # renders 80-frame seamless GIF
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
ASSETS_DIR = ROOT / "assets"
WORK_DIR = ROOT.parent / "eclipse_build"

WIDTH = 860
HEIGHT = 400
SUPERSAMPLE = 1.2  # render at 1032x480 then Lanczos downsample for razor AA
FPS = 18
FRAMES = 56        # 3.1s silky seamless loop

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
    # Smooth lightly so adjacent weeks flow optically into plasma filaments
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
uniform float uPhase;      // [0..1) seamless loop phase
uniform float uWeeks[53];  // real commit activity around 360 deg

const float PI = 3.14159265359;
const float TAU = 6.28318530718;

// Fast deterministic hash & value noise
float hash21(vec2 p) {{
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}}

float hash31(vec3 p) {{
  p = fract(p * 0.1031);
  p += dot(p, p.zyx + 31.32);
  return fract((p.x + p.y) * p.z);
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

// Seamless angular fBM: wraps cleanly at phi = 0 / TAU
float fbmPeriodic(float r, float phi, float rScale, float tShift) {{
  float val = 0.0;
  float amp = 0.52;
  float freq = 1.0;
  for (int i = 0; i < 5; i++) {{
    // Circle sampling in angle -> strictly periodic in phi!
    vec2 p = vec2(cos(phi * freq + tShift * (1.0 + float(i) * 0.35)),
                  sin(phi * freq + tShift * (1.0 + float(i) * 0.35))) * (1.6 + r * rScale * 0.42)
             + vec2(r * rScale * freq * 0.72, float(i) * 13.7);
    val += amp * vnoise2(p);
    freq *= 2.0;
    amp *= 0.5;
  }}
  return val;
}}

// Sample None116 real weekly commits smoothly around 360 degrees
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

// Dual-phase flow advection -> silky-smooth Gargantua Keplerian streams, zero moire!
float diskNoise(float r, float phi, float phase) {{
  float swirl = 3.8 * log(max(r, 0.5)) - 0.48 * r;
  float angBase = phi + swirl;
  float omega = 1.0 + 1.85 / (0.6 + r * 0.45);

  float p1 = fract(phase);
  float p2 = fract(phase + 0.5);
  float w1 = 1.0 - abs(2.0 * p1 - 1.0);
  float w2 = 1.0 - w1;

  float n1 = fbmPeriodic(r, angBase, 1.95, TAU * p1 * 0.5 * omega);
  float n2 = fbmPeriodic(r, angBase + 1.57, 1.95, TAU * p2 * 0.5 * omega);
  float f1 = fbmPeriodic(r, angBase * 1.0 + 0.9, 3.4, TAU * p1 * 0.5 * omega);
  float f2 = fbmPeriodic(r, angBase * 1.0 + 2.4, 3.4, TAU * p2 * 0.5 * omega);

  float coarse = mix(n1, n2, w2);
  float fine = mix(f1, f2, w2);

  // Smooth concentric silk bands (frequency chosen below Nyquist -> zero aliasing!)
  float bandA = 0.5 + 0.5 * sin(r * 10.5 + coarse * 3.8);
  float bandB = 0.5 + 0.5 * sin(r * 17.5 - fine * 2.8);
  float bands = pow(bandA, 1.5) * 0.65 + pow(bandB, 1.8) * 0.42;

  float yearMod = sampleCommitRing(phi / TAU - phase);
  float base = pow(max(0.0, coarse * 0.66 + fine * 0.42), 1.35);
  return base * (0.50 + 0.85 * bands) * (0.76 + 1.08 * yearMod);
}}

vec3 blackbodyTint(float temp) {{
  // Rich cinema Gargantua ramp: deep ember -> molten copper -> warm gold -> incandescent ivory -> ice hint
  vec3 c0 = vec3(0.28, 0.06, 0.03);
  vec3 c1 = vec3(0.95, 0.34, 0.08);
  vec3 c2 = vec3(1.00, 0.66, 0.28);
  vec3 c3 = vec3(1.00, 0.90, 0.74);
  vec3 c4 = vec3(0.86, 0.93, 1.00);
  vec3 col = mix(c0, c1, smoothstep(0.00, 0.26, temp));
  col = mix(col, c2, smoothstep(0.22, 0.52, temp));
  col = mix(col, c3, smoothstep(0.48, 0.80, temp));
  col = mix(col, c4, smoothstep(0.76, 1.12, temp));
  return col;
}}

vec3 starfield(vec3 d) {{
  vec3 ad = abs(d);
  vec2 uv = (ad.x > ad.y && ad.x > ad.z) ? d.yz / ad.x :
            (ad.y > ad.z) ? d.xz / ad.y : d.xy / ad.z;
  vec3 col = vec3(0.0);
  for (int i = 0; i < 3; i++) {{
    float scale = (i == 0) ? 58.0 : (i == 1) ? 115.0 : 210.0;
    vec2 gv = fract(uv * scale) - 0.5;
    vec2 id = floor(uv * scale) + float(i) * 41.3;
    float h = hash21(id);
    float thresh = (i == 0) ? 0.985 : 0.981;
    if (h > thresh) {{
      vec2 off = (vec2(hash21(id + 3.1), hash21(id + 7.4)) - 0.5) * 0.55;
      float dist = length(gv - off);
      float rad = (i == 0) ? 0.105 : 0.085;
      float bright = smoothstep(rad, 0.0, dist) * ((h - thresh) / (1.0 - thresh));
      float tint = hash21(id + 11.9);
      vec3 scol = mix(vec3(0.76, 0.85, 1.0), vec3(1.0, 0.86, 0.68), tint);
      float w = (i == 0) ? 0.95 : (i == 1) ? 0.58 : 0.32;
      col += scol * bright * w;
    }}
  }}
  // Subtle deep cosmic dust haze
  float band = exp(-pow(d.y * 3.8 - d.x * 0.9, 2.0));
  float haze = vnoise2(d.xz * 4.0 + d.y * 2.0) * vnoise2(d.xy * 8.0);
  col += vec3(0.055, 0.068, 0.115) * band * haze * 1.15;
  return col;
}}

vec3 aces(vec3 x) {{
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}}

void main() {{
  vec2 uv = (gl_FragCoord.xy - 0.5 * uRes) / uRes.y;

  // Wide cinematic tilt so sweeping accretion wings stretch gracefully across banner
  float roll = -0.135;
  float cr = cos(roll), sr = sin(roll);
  vec2 ruv = mat2(cr, -sr, sr, cr) * uv;

  float camElev = 0.145;
  vec3 ro = vec3(0.0, camElev * 26.5, -26.5);
  vec3 forward = normalize(-ro);
  vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), forward));
  vec3 up = cross(forward, right);

  // Subtle hypnotic breathing parallax
  ruv.y += sin(uPhase * TAU) * 0.007;

  vec3 rd = normalize(forward * 1.92 + right * ruv.x + up * ruv.y);

  // Raymarch curved Schwarzschild photon geodesic
  const float RS = 1.0;
  const float R_HORIZON = 1.08;
  const float R_IN = 1.82;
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
    if (r > 38.0 && dot(pos, vel) > 0.0) {{
      break;
    }}

    float diskDist = abs(pos.y);
    float stepLen = clamp(r * 0.068, 0.032, 0.72);
    if (r > R_IN - 0.5 && r < R_OUT + 0.6) {{
      stepLen = min(stepLen, max(0.024, diskDist * 0.25 + 0.018));
    }}

    vec3 acc = -1.5 * RS * h2 * pos / (r2 * r2 * r);
    vel = normalize(vel + acc * stepLen);
    vec3 nextPos = pos + vel * stepLen;

    // Smooth continuous photon sphere glow
    float ringDist = abs(r - 1.54);
    photonGlow += exp(-ringDist * 11.0) * stepLen * 0.036;

    // Volumetric accretion disk (crisp yet silky, zero hard horizon notch!)
    float yAbs = abs(pos.y);
    float thickness = mix(0.085, 0.28, smoothstep(R_IN, R_OUT, r));
    if (r > R_IN - 0.22 && r < R_OUT + 0.35 && yAbs < thickness * 2.5) {{
      float vProfile = exp(-pow(yAbs / thickness, 2.0) * 1.95);
      float rNorm = clamp((r - R_IN) / (R_OUT - R_IN), 0.0, 1.0);
      float rFade = smoothstep(0.0, 0.09, rNorm) * pow(1.0 - rNorm, 1.45);

      float phi = atan(pos.z, pos.x);
      float n = diskNoise(r, phi, uPhase);

      vec3 tangent = normalize(vec3(-pos.z, 0.0, pos.x));
      float doppler = dot(tangent, -vel);
      float beam = pow(clamp(1.0 + doppler * 0.38, 0.62, 1.62), 1.42);

      float temp = mix(1.08, 0.14, pow(rNorm, 0.80)) * (0.84 + 0.28 * doppler) + n * 0.24;
      vec3 emitCol = blackbodyTint(temp);

      float density = n * vProfile * rFade * 1.18 * stepLen;
      vec3 contrib = emitCol * beam * density * 3.15;

      float T = 1.0 - alpha;
      accum += T * contrib;
      alpha += T * clamp(density * 1.38, 0.0, 0.96);
    }}

    pos = nextPos;
    if (alpha > 0.99) break;
  }}

  vec3 bgStars = absorbed ? vec3(0.0) : starfield(normalize(vel)) * 1.25;

  // Crisp glowing photon ring hugging the black hole shadow
  float pRingSmooth = pow(max(0.0, photonGlow), 1.12);
  vec3 photonCol = vec3(1.0, 0.88, 0.70) * pRingSmooth * 1.45;

  // Keep shadow sphere terrifyingly pitch-black; gentle bloom only outside the disk
  float outsideShadow = absorbed ? 0.0 : 1.0;
  float coreHalo = exp(-dot(ruv * vec2(0.55, 1.30), ruv * vec2(0.55, 1.30)) * 5.2);
  float warmGlow = exp(-dot(ruv * vec2(0.85, 2.20), ruv * vec2(0.85, 2.20)) * 7.5);
  vec3 flare = (vec3(1.0, 0.72, 0.42) * warmGlow * 0.075
              + vec3(0.46, 0.60, 0.94) * coreHalo * 0.048) * (outsideShadow * 0.85 + alpha * 0.55);

  vec3 col = bgStars * (1.0 - alpha * 0.94) + accum + photonCol + flare;

  // ACES filmic tone mapping
  col = aces(col * 1.24);
  col = pow(col, vec3(0.92));

  // Smooth elliptical melt into exact GitHub Dark (#0d1117) — zero box edge!
  vec3 ghDark = vec3(13.0 / 255.0, 17.0 / 255.0, 23.0 / 255.0);
  vec2 q = (gl_FragCoord.xy / uRes) * 2.0 - 1.0;
  float rEll = length(q * vec2(0.90, 1.02));
  float vig = smoothstep(1.04, 0.50, rEll);
  col = mix(ghDark, col, vig);

  float dither = (hash21(gl_FragCoord.xy + uPhase * 91.7) - 0.5) * (0.7 / 255.0);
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
  const phase = idx / TOTAL_FRAMES;
  gl.uniform1f(uPhase, phase);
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
        preview_out = WORK_DIR / "eclipse_preview.png"
        shutil.copy2(frames_dir / "frame_000.png", preview_out)
        print(f"Saved preview: {preview_out}")
        return

    # Encode crisp, low-banding seamless looping GIF via ffmpeg 2-pass palettegen/paletteuse
    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "eclipse.gif"
    vf_scale = f"fps={FPS},scale={WIDTH}:{HEIGHT}:flags=lanczos"

    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-vf", f"{vf_scale},palettegen=max_colors=160:stats_mode=diff",
            str(palette),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-i", str(palette),
            "-lavfi", f"{vf_scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
            "-loop", "0",
            str(out_gif),
        ],
        check=True,
    )
    size_mb = out_gif.stat().st_size / (1024 * 1024)
    print(f"Encoded {out_gif} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
