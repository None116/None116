#!/usr/bin/env python3
"""Render a faithful match-cut launch loop (assets/opus.gif) modeled directly
on the real rhythm and mechanics of 'Introducing Claude Opus 5.5':

  - One exact convex horizon arc locked across every single shot
  - HARD graphic match-cuts (NOT slow crossfades!) accelerating in tempo:
      0.0-2.2s  Measured opening (~1.1s holds): Earth sunset -> Amber dome
      2.2-5.2s  Building momentum (~0.5s cuts): porcelain, blueprint, ink,
                terracotta pottery, cognac leather, botanical leaf on cream
                (Build -> Break -> Fix -> Commit)
      5.2-7.2s  Rapid-fire climax (~0.25s cuts) holding '2,674' across crystal,
                ochre sand, amber, terracotta, ink, leather -> ink sketch on paper
      7.2-11.0s Quiet breathing release: dark slate misty horizon holding
                'Semoof' -> 'None116' -> rises seamlessly back into Earth sunset!

Combines 3 real generated macro photographs (Earth sunset, Greek-key terracotta
pottery, stitched cognac leather) with crisp GLSL/Canvas2D tactile plates.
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
ARTIFACT_DIR = Path(r"C:\Users\Semoof\.gemini\antigravity\brain\87f89c8e-3490-408f-a7b5-5a34ce6e0ef0")
WORK_DIR = ROOT.parent / "opus_cuts_build"

PHOTO_MAP = {
    "earth": ARTIFACT_DIR / "earth_horizon_sunset_1798554917903.jpg",
    "terracotta": ARTIFACT_DIR / "terracotta_pottery_rim_macro_1798554920452.jpg",
    "leather": ARTIFACT_DIR / "cognac_saddle_leather_horizon_1798554934428.jpg",
}

OUT_W = 700
OUT_H = 394        # clean 16:9 cinema frame
RENDER_W = 1050
RENDER_H = 591
FPS = 12
TOTAL_FRAMES = 132  # 11.00s exact Opus 5.5 pacing arc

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
    raw_langs = dict(s["languages_bytes"])
    tot_b = max(1, sum(raw_langs.values()))
    return {
        "login": s["login"],
        "total": c["total"],
        "active_days": c["active_days"],
        "max_streak": c["max_streak"],
        "repos_total": r["total"],
        "js_pct": round(raw_langs.get("JavaScript", 0) / tot_b * 100.0, 1),
        "ts_pct": round(raw_langs.get("TypeScript", 0) / tot_b * 100.0, 1),
    }


def build_html(stats: dict, sheet_mode: bool) -> str:
    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:#0d1117;overflow:hidden;}}</style></head>
<body>
<canvas id="gl" width="{RENDER_W}" height="{RENDER_H}" style="display:none"></canvas>
<canvas id="out" width="{RENDER_W}" height="{RENDER_H}"></canvas>
<script>
const W = {RENDER_W};
const H = {RENDER_H};
const FPS = {FPS};
const TOTAL = {TOTAL_FRAMES};
const SHEET_MODE = {"true" if sheet_mode else "false"};
const S = {json.dumps(stats)};

const outCanvas = document.getElementById('out');
const ctx = outCanvas.getContext('2d', {{ alpha: false }});
const glCanvas = document.getElementById('gl');
const gl = glCanvas.getContext('webgl2', {{ preserveDrawingBuffer: true }})
        || glCanvas.getContext('webgl', {{ preserveDrawingBuffer: true }});
if (!gl) {{
  fetch('/error', {{ method: 'POST', body: 'no webgl' }});
  throw new Error('no webgl');
}}

// Master locked convex horizon arc shared across ALL match-cuts!
const ARC_R = W * 1.18;
const ARC_CX = W * 0.50;
const ARC_Y_PEAK = H * 0.625;    // crown of convex horizon in every shot
const ARC_CY = ARC_Y_PEAK + ARC_R;

const SERIF = "'Palatino Linotype', 'Book Antiqua', Georgia, 'Times New Roman', serif";
const SANS = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

const VS = `attribute vec2 aPos; void main() {{ gl_Position = vec4(aPos, 0.0, 1.0); }}`;
const FS = `
precision highp float;
uniform vec2 uRes;
uniform float uTime;
uniform int uMode; // 0=amber, 1=porcelain, 2=ink, 3=sand, 4=crystal, 5=leaf, 6=slate_finale

float hash21(vec2 p) {{
  p = fract(p * vec2(127.1, 311.7));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}}
vec2 hash22(vec2 p) {{
  p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
  return fract(sin(p) * 43758.5453);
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
  float v = 0.0, a = 0.5;
  mat2 m = mat2(0.80, -0.60, 0.60, 0.80);
  for (int i = 0; i < 5; i++) {{
    v += a * vnoise(p);
    p = m * p * 2.04 + vec2(11.3, 7.1);
    a *= 0.5;
  }}
  return v;
}}
// Real Voronoi edge distance for authentic crackle porcelain glaze!
float voronoiEdge(vec2 p) {{
  vec2 n = floor(p);
  vec2 f = fract(p);
  vec2 mg, mr;
  float md = 8.0;
  for (int j = -1; j <= 1; j++) {{
    for (int i = -1; i <= 1; i++) {{
      vec2 g = vec2(float(i), float(j));
      vec2 o = hash22(n + g);
      vec2 r = g + o - f;
      float d = dot(r, r);
      if (d < md) {{ md = d; mr = r; mg = g; }}
    }}
  }}
  md = 8.0;
  for (int j = -1; j <= 1; j++) {{
    for (int i = -1; i <= 1; i++) {{
      vec2 g = mg + vec2(float(i), float(j));
      vec2 o = hash22(n + g);
      vec2 r = g + o - f;
      if (dot(mr - r, mr - r) > 0.00001) {{
        md = min(md, dot(0.5 * (mr + r), normalize(r - mr)));
      }}
    }}
  }}
  return md;
}}

void main() {{
  vec2 uv = gl_FragCoord.xy / uRes;
  vec2 px = gl_FragCoord.xy;
  // Exact same convex horizon circle in pixel coords matching Canvas2D clip!
  float R = uRes.x * 1.18;
  vec2 c = vec2(uRes.x * 0.50, uRes.y * (1.0 - 0.625) - R);
  float dist = length(px - c);
  float rim = dist - R; // negative = inside horizon dome, positive = sky above
  float aa = smoothstep(1.8, -1.8, rim);
  float edgeAO = smoothstep(0.0, 52.0, -rim);

  vec3 col = vec3(0.015, 0.015, 0.018);

  if (uMode == 0) {{
    // Amber liquid dome with rising droplets + hero funnel bubble (exact Opus 5.5 0:02-0:03!)
    vec3 sky = vec3(0.008, 0.008, 0.010);
    float halo = exp(-max(0.0, rim) / 26.0) * step(-2.0, rim);
    vec3 dome = mix(vec3(0.66, 0.36, 0.04), vec3(0.95, 0.66, 0.14), smoothstep(0.0, 0.85, uv.y * 1.55));
    float f = fbm(uv * vec2(7.0, 4.0) + vec2(uTime * 0.25, -uTime * 0.12));
    dome *= (0.86 + 0.26 * f);
    // Crisp dark-rimmed suspended micro-droplets rising gently
    float drops = 0.0;
    for (int k = 0; k < 28; k++) {{
      float fk = float(k);
      vec2 seed = hash22(vec2(fk * 3.17, fk * 7.41));
      float rx = 0.06 + seed.x * 0.88;
      float ry = fract(seed.y * 0.42 + uTime * (0.04 + seed.x * 0.05)) * 0.44 - 0.02;
      float rad = mix(0.003, 0.0095, pow(seed.x, 2.2));
      float d = length((uv - vec2(rx, ry)) * vec2(uRes.x / uRes.y, 1.0));
      float rimD = smoothstep(rad * 1.15, rad * 0.72, d) - smoothstep(rad * 0.65, rad * 0.25, d);
      float darkD = smoothstep(rad * 0.62, 0.0, d);
      drops = max(drops, rimD * 0.6 + darkD * 0.9);
    }}
    // Signature prominent funnel/mushroom bubble rising right-of-center!
    vec2 fb = vec2(0.60, 0.18 + uTime * 0.035);
    vec2 dfb = (uv - fb) * vec2(uRes.x / uRes.y, 1.0);
    float head = smoothstep(0.028, 0.004, length(dfb * vec2(1.0, 1.55)));
    float stem = smoothstep(0.012, 0.001, abs(dfb.x)) * smoothstep(-0.18, -0.01, dfb.y) * smoothstep(0.01, -0.03, dfb.y) * (0.4 + 0.6 * smoothstep(-0.18, 0.0, dfb.y));
    float fRing = smoothstep(0.030, 0.022, length(dfb * vec2(1.0, 1.55))) - smoothstep(0.022, 0.015, length(dfb * vec2(1.0, 1.55)));
    dome = mix(dome, vec3(0.08, 0.025, 0.005), clamp(drops * 0.85 + head * 0.88 + stem * 0.72, 0.0, 0.92));
    dome += vec3(1.0, 0.86, 0.50) * fRing * 0.8;
    dome = mix(vec3(0.28, 0.055, 0.01), dome, smoothstep(0.0, 42.0, -rim));
    col = mix(sky + vec3(0.75, 0.28, 0.03) * halo * 0.55, dome, aa);
  }} else if (uMode == 1) {{
    // Glossy pale blue-and-white crackle celadon porcelain glaze
    vec3 sky = vec3(0.015, 0.018, 0.024);
    vec2 sp = uv * vec2(12.0, 7.0) + vec2(fbm(uv * 5.0) * 0.35);
    float e1 = voronoiEdge(sp);
    float e2 = voronoiEdge(sp * 2.1 + 4.3);
    float crack = smoothstep(0.045, 0.008, e1) * 0.85 + smoothstep(0.04, 0.008, e2) * 0.42;
    float sheen = fbm(uv * vec2(4.0, 3.0) + vec2(uTime * 0.1, 0.0));
    vec3 base = mix(vec3(0.62, 0.74, 0.78), vec3(0.90, 0.94, 0.95), sheen);
    vec3 porc = mix(base, vec3(0.18, 0.23, 0.26), clamp(crack, 0.0, 0.92));
    porc *= (0.48 + 0.52 * edgeAO);
    porc += vec3(0.95, 0.98, 1.0) * pow(max(0.0, 1.0 - abs(uv.x - 0.38) * 2.1), 3.0) * smoothstep(100.0, 10.0, -rim) * 0.24;
    col = mix(sky, porc, aa);
  }} else if (uMode == 2) {{
    // High-contrast monochrome swirling sumi ink / marbling fluid
    vec3 sky = vec3(0.01, 0.01, 0.012);
    vec2 q = uv * vec2(5.5, 3.8);
    vec2 warp = vec2(fbm(q + uTime * 0.2), fbm(q + vec2(5.2, 1.3)));
    float ink = fbm(q + warp * 2.6);
    float rib = 0.5 + 0.5 * sin(ink * 18.0 + q.x * 2.0);
    float val = smoothstep(0.25, 0.82, mix(ink, rib, 0.55));
    vec3 mono = vec3(mix(0.03, 0.92, val)) * (0.55 + 0.45 * edgeAO);
    col = mix(sky, mono, aa);
  }} else if (uMode == 3) {{
    // Sunlit golden-ochre wind-carved sand dune ripples (fine natural low-contrast ridges)
    vec3 sky = vec3(0.010, 0.009, 0.008);
    float macroN = fbm(uv * vec2(3.6, 2.8) + vec2(1.4, 0.7));
    float slope = uv.y * 165.0 + uv.x * 22.0 + macroN * 14.0 + uTime * 0.35;
    float wave = sin(slope) * 0.65 + sin(slope * 2.0 + 0.9) * 0.22 + sin(slope * 0.5 + macroN * 4.0) * 0.13;
    float light = smoothstep(-0.85, 0.95, wave);
    float grain = (hash21(px * 0.85) - 0.5) * 0.055;
    float duneShade = smoothstep(0.0, 1.0, 0.35 + macroN * 0.65);
    vec3 shadow = vec3(0.36, 0.22, 0.09);
    vec3 mid = vec3(0.68, 0.46, 0.20);
    vec3 lit = vec3(0.89, 0.69, 0.36);
    vec3 sand = mix(shadow, mid, smoothstep(0.0, 0.62, light));
    sand = mix(sand, lit, smoothstep(0.55, 1.0, light) * (0.6 + 0.4 * duneShade));
    sand += grain;
    sand *= (0.72 + 0.28 * duneShade) * (0.42 + 0.58 * edgeAO);
    col = mix(sky, sand, aa);
  }} else if (uMode == 4) {{
    // Dark obsidian crystal geode facets vs dusty mauve sky (exact Opus 5.5 0:12!)
    vec3 sky = mix(vec3(0.28, 0.16, 0.26), vec3(0.54, 0.33, 0.43), 1.0 - uv.y * 1.15);
    vec2 fp1 = uv * vec2(32.0, 20.0) + 1.7;
    vec2 fp2 = uv * vec2(58.0, 36.0) + 5.2;
    float f1 = voronoiEdge(fp1);
    float f2 = voronoiEdge(fp2);
    float spark1 = smoothstep(0.065, 0.004, f1) * step(0.32, hash21(floor(fp1)));
    float spark2 = smoothstep(0.05, 0.004, f2) * step(0.58, hash21(floor(fp2)));
    float body = fbm(uv * vec2(15.0, 10.0));
    vec3 rock = mix(vec3(0.04, 0.03, 0.06), vec3(0.19, 0.12, 0.24), body);
    rock += vec3(0.86, 0.72, 0.90) * spark1 * 0.72;
    rock += vec3(1.0, 0.92, 1.0) * pow(spark2, 1.1) * 1.15;
    rock *= (0.48 + 0.52 * edgeAO);
    col = mix(sky, rock, aa);
  }} else if (uMode == 5) {{
    // Fresh botanical emerald leaf macro against warm cream paper (#f4f2ec)
    vec3 sky = vec3(0.957, 0.949, 0.925);
    // Natural arching secondary veins fanning gently across the curved blade
    vec2 lp = uv - vec2(0.50, -0.08);
    float curve = lp.y * 1.45 - lp.x * lp.x * 0.55;
    float warp = fbm(uv * vec2(7.0, 5.0)) * 0.055;
    float veinDist = abs(fract((lp.x * 9.5 - curve * 8.5 + warp * 8.0)) - 0.5) * 2.0;
    float sharpVein = smoothstep(0.14, 0.015, veinDist);
    float fineVein = smoothstep(0.22, 0.03, abs(fract((lp.y * 42.0 + lp.x * 8.0 + warp * 12.0)) - 0.5) * 2.0) * 0.28;
    float sunGrad = smoothstep(0.12, 0.95, 1.0 - abs(uv.x - 0.44) * 1.35) * (0.55 + 0.45 * smoothstep(0.0, 0.42, uv.y));
    float leafN = fbm(uv * vec2(12.0, 8.0));
    vec3 deepG = vec3(0.07, 0.28, 0.11);
    vec3 midG = vec3(0.19, 0.49, 0.19);
    vec3 litG = vec3(0.42, 0.69, 0.28);
    vec3 green = mix(deepG, midG, 0.35 + 0.65 * leafN);
    green = mix(green, litG, sunGrad * 0.48);
    green = mix(green, vec3(0.58, 0.80, 0.39), clamp(sharpVein * 0.48 + fineVein, 0.0, 0.62));
    // Crisp dark rim occlusion on leaf edge against bright paper
    green *= (0.56 + 0.44 * smoothstep(0.0, 38.0, -rim));
    col = mix(sky, green, aa);
  }} else if (uMode == 6) {{
    // Calm dark slate-blue misty finale horizon (exact Opus 5.5 0:16-0:20!)
    float rise = clamp(uTime, 0.0, 1.0);
    float mist = fbm(vec2(uv.x * 2.6 + rise * 0.15, uv.y * 2.0));
    float glow = exp(-pow(uv.y * (2.6 - rise * 1.1), 1.35));
    col = mix(vec3(0.025, 0.036, 0.048), vec3(0.28, 0.41, 0.47), glow * (0.65 + 0.35 * mist));
    // Fade sky darker toward pure black as the curved Earth horizon rim awakens for seamless loop into frame 0!
    float dusk = smoothstep(0.55, 1.0, rise);
    col = mix(col, vec3(0.012, 0.014, 0.018), dusk * smoothstep(0.0, 0.35, rim / 180.0 + 0.35));
    float arcLine = exp(-pow((rim + (1.0 - dusk) * 85.0) / mix(18.0, 7.5, dusk), 2.0));
    float arcHalo = exp(-max(0.0, rim + (1.0 - dusk) * 85.0) / 38.0) * smoothstep(-35.0, 10.0, rim + (1.0 - dusk) * 85.0);
    float xFade = smoothstep(0.95, 0.18, abs(uv.x - 0.5) * 2.0);
    vec3 rimCol = mix(vec3(0.88, 0.40, 0.11), vec3(1.0, 0.72, 0.36), smoothstep(0.65, 1.0, arcLine));
    col += (rimCol * arcLine * 0.95 + vec3(0.26, 0.42, 0.56) * arcHalo * 0.45) * dusk * xFade;
    // Deepen planet body below the glowing rim to match Earth sunset dark silhouette
    col = mix(col, vec3(0.03, 0.025, 0.02) + vec3(0.08, 0.045, 0.02) * mist, dusk * smoothstep(2.0, -24.0, rim));
  }}

  // Subtle authentic 35mm film grain unifying every single plate!
  float g = (hash21(px + floor(uTime * 12.0) * 17.3) - 0.5) * 0.028;
  col += g;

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
gl.useProgram(prog);

const buf = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
const loc = gl.getAttribLocation(prog, 'aPos');
gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

const uRes = gl.getUniformLocation(prog, 'uRes');
const uTime = gl.getUniformLocation(prog, 'uTime');
const uMode = gl.getUniformLocation(prog, 'uMode');
gl.viewport(0, 0, W, H);
gl.uniform2f(uRes, W, H);

// Clip strictly to the EXACT shared convex horizon arc
function clipHorizon() {{
  ctx.beginPath();
  ctx.arc(ARC_CX, ARC_CY, ARC_R, 0, Math.PI * 2);
  ctx.clip();
}}

// Draw a real photorealistic plate scaled & aligned so its horizon matches ARC_Y_PEAK!
const PHOTOS = {{}};
async function loadPhotos() {{
  const keys = ['earth', 'terracotta', 'leather'];
  await Promise.all(keys.map(k => new Promise((res, rej) => {{
    const img = new Image();
    img.onload = () => {{ PHOTOS[k] = img; res(); }};
    img.onerror = rej;
    img.src = '/photo/' + k;
  }})));
}}

function drawPhoto(key, yOffset=0, zoom=1.0) {{
  ctx.fillStyle = '#030305';
  ctx.fillRect(0, 0, W, H);
  const img = PHOTOS[key];
  const dw = W * zoom;
  const dh = (dw * img.height) / img.width;
  const dy = (H - dh) / 2 + yOffset;
  ctx.drawImage(img, (W - dw) / 2, dy, dw, dh);
  // Feather top seam smoothly into pure black sky if pushed downward for arc alignment
  if (dy > 0) {{
    const g = ctx.createLinearGradient(0, dy, 0, dy + 42);
    g.addColorStop(0, '#030305');
    g.addColorStop(1, 'rgba(3,3,5,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, dy, W, 42);
  }}
}}

// Canvas2D high-craft Cyanotype Blueprint Horizon (crisp white drafting lines on Prussian blue!)
function drawBlueprintPlate(timeSec) {{
  ctx.fillStyle = '#080a0f';
  ctx.fillRect(0, 0, W, H);
  ctx.save();
  clipHorizon();
  const bg = ctx.createLinearGradient(0, ARC_Y_PEAK, 0, H);
  bg.addColorStop(0.0, '#10345c');
  bg.addColorStop(1.0, '#0b223d');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  // Crisp white drafting concentric arcs & radial ticks
  ctx.strokeStyle = 'rgba(232,244,255,0.42)';
  ctx.lineWidth = 1.25;
  for (let i = 0; i < 6; i++) {{
    ctx.beginPath();
    ctx.arc(ARC_CX, ARC_CY, ARC_R - 14 - i * 36, Math.PI * 1.2, Math.PI * 1.8);
    ctx.stroke();
  }}
  ctx.strokeStyle = 'rgba(232,244,255,0.28)';
  for (let a = -0.34; a <= 0.34; a += 0.032) {{
    const ang = -Math.PI * 0.5 + a + Math.sin(timeSec * 0.6) * 0.008;
    const x1 = ARC_CX + Math.cos(ang) * (ARC_R - 8);
    const y1 = ARC_CY + Math.sin(ang) * (ARC_R - 8);
    const x2 = ARC_CX + Math.cos(ang) * (ARC_R - (Math.abs(a * 100) % 6 < 1 ? 58 : 28));
    const y2 = ARC_CY + Math.sin(ang) * (ARC_R - (Math.abs(a * 100) % 6 < 1 ? 58 : 28));
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  }}
  ctx.strokeStyle = 'rgba(255,255,255,0.72)';
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.arc(ARC_CX, ARC_CY, ARC_R - 2, Math.PI * 1.2, Math.PI * 1.8);
  ctx.stroke();
  ctx.restore();
}}

// Canvas2D Hand-drawn Black Ink Contour Sketch on Warm Cream Archival Paper (exact Opus 5.5 0:15!)
function drawInkSketchPlate() {{
  ctx.fillStyle = '#efe9dc';
  ctx.fillRect(0, 0, W, H);
  // Subtle paper tooth dots
  ctx.fillStyle = 'rgba(80,68,48,0.04)';
  for (let i = 0; i < 650; i++) {{
    const x = ((i * 7919) % 1000) / 1000 * W;
    const y = ((i * 6271) % 1000) / 1000 * H;
    ctx.fillRect(x, y, 2, 2);
  }}
  ctx.save();
  clipHorizon();
  ctx.fillStyle = '#e7dfd0';
  ctx.fillRect(0, 0, W, H);
  // Dense expressive black fountain-pen contour hatching following convex arc
  ctx.strokeStyle = '#181614';
  for (let row = 0; row < 28; row++) {{
    const dr = row * 9.5 + 1.5;
    ctx.lineWidth = row === 0 ? 2.4 : (row < 4 ? 1.5 : 0.95);
    ctx.globalAlpha = row === 0 ? 0.92 : Math.max(0.22, 0.78 - row * 0.022);
    ctx.beginPath();
    for (let deg = -0.45; deg <= 0.45; deg += 0.009) {{
      const jitter = Math.sin(deg * 42 + row * 1.7) * 2.2 + Math.cos(deg * 85 - row * 0.9) * 1.1;
      const rr = ARC_R - dr + jitter;
      const ang = -Math.PI * 0.5 + deg;
      const x = ARC_CX + Math.cos(ang) * rr;
      const y = ARC_CY + Math.sin(ang) * rr;
      if (deg === -0.45) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}
  ctx.restore();
  ctx.globalAlpha = 1;
}}

function drawGLPlate(mode, tVal) {{
  gl.uniform1i(uMode, mode);
  gl.uniform1f(uTime, tVal);
  gl.drawArrays(gl.TRIANGLES, 0, 6);
  gl.finish();
  ctx.drawImage(glCanvas, 0, 0);
}}

function drawCenteredSerif(text, darkInk=false, sub=null, alpha=1.0, yShift=0) {{
  if (!text || alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `400 84px ${{SERIF}}`;
  ctx.fillStyle = darkInk ? '#181614' : '#f7f5f0';
  if (!darkInk) {{
    ctx.shadowColor = 'rgba(0,0,0,0.42)';
    ctx.shadowBlur = 14;
  }}
  ctx.fillText(text, W * 0.5, H * 0.39 + yShift);
  if (sub) {{
    ctx.shadowBlur = darkInk ? 0 : 10;
    ctx.font = `400 24px ${{SANS}}`;
    ctx.fillStyle = darkInk ? 'rgba(24,22,20,0.78)' : 'rgba(245,242,236,0.84)';
    ctx.fillText(sub, W * 0.5, H * 0.39 + 62 + yShift);
  }}
  ctx.restore();
}}

// Exact Opus 5.5 accelerating hard match-cut timeline (132 frames = 11.0s @ 12 fps)
function drawShot(fi) {{
  if (fi < 12) {{
    // 0.00 - 1.00s: Real Earth sunset horizon (aligned onto ARC_Y_PEAK)
    drawPhoto('earth', 66, 1.04 + (fi / 12) * 0.03);
  }} else if (fi < 26) {{
    // 1.00 - 2.17s: Translucent amber glass dome w/ rising funnel bubble
    drawGLPlate(0, (fi - 12) / 14);
  }} else if (fi < 32) {{
    // 2.17 - 2.67s: Blue-and-white crackle porcelain glaze
    drawGLPlate(1, (fi - 26) / 6 * 0.3);
  }} else if (fi < 38) {{
    // 2.67 - 3.17s: Swirling monochrome sumi ink (silent tactile cut)
    drawGLPlate(2, (fi - 32) / 6 * 0.5);
  }} else if (fi < 44) {{
    // 3.17 - 3.67s: Cyanotype drafting blueprint -> 'Build'
    drawBlueprintPlate((fi - 38) / 12);
    drawCenteredSerif('Build', false);
  }} else if (fi < 50) {{
    // 3.67 - 4.17s: Real terracotta Greek-key pottery (aligned onto ARC_Y_PEAK) -> 'Break'
    drawPhoto('terracotta', 124, 1.08);
    drawCenteredSerif('Break', false);
  }} else if (fi < 56) {{
    // 4.17 - 4.67s: Real stitched cognac leather (aligned onto ARC_Y_PEAK) -> 'Fix'
    drawPhoto('leather', 86, 1.06);
    drawCenteredSerif('Fix', false);
  }} else if (fi < 63) {{
    // 4.67 - 5.25s: Emerald botanical leaf on cream paper -> dark serif 'Commit'
    drawGLPlate(5, 0.2);
    drawCenteredSerif('Commit', true);
  }} else if (fi < 66) {{
    // Climax rapid-fire 0.25s match-cuts holding '2,674'!
    drawGLPlate(4, 0.1);
    drawCenteredSerif(S.total.toLocaleString('en-US'), false);
  }} else if (fi < 69) {{
    drawGLPlate(3, 0.3);
    drawCenteredSerif(S.total.toLocaleString('en-US'), false);
  }} else if (fi < 72) {{
    drawGLPlate(0, 0.65);
    drawCenteredSerif(S.total.toLocaleString('en-US'), false);
  }} else if (fi < 75) {{
    drawPhoto('terracotta', 124, 1.10);
    drawCenteredSerif(S.total.toLocaleString('en-US'), false);
  }} else if (fi < 78) {{
    drawGLPlate(2, 0.8);
    drawCenteredSerif(S.total.toLocaleString('en-US'), false);
  }} else if (fi < 81) {{
    drawPhoto('leather', 86, 1.08);
    drawCenteredSerif(S.total.toLocaleString('en-US'), false);
  }} else if (fi < 86) {{
    // Exact Opus 5.5 0:15 climax release: ink sketch on beige paper + DARK serif!
    drawInkSketchPlate();
    drawCenteredSerif(S.total.toLocaleString('en-US'), true);
  }} else if (fi < 106) {{
    // Quiet dark slate-blue breathing hold -> 'Semoof'
    const p = (fi - 86) / 46;
    drawGLPlate(6, p * 0.35);
    drawCenteredSerif('Semoof', false);
  }} else {{
    // Clean swap -> 'None116' + stats subline, fading cleanly before the curved sunset rim returns!
    const p = (fi - 86) / 45;
    drawGLPlate(6, p);
    const outP = Math.min(1, Math.max(0, (fi - 120) / 8));
    drawCenteredSerif(
      S.login, false,
      `${{S.total.toLocaleString('en-US')}} contributions  ·  ${{S.active_days}} days  ·  ${{S.max_streak}}d streak  ·  JS / TS`,
      1 - outP,
      -outP * 22
    );
  }}
}}

// In sheet mode, render 1 representative frame of each of the 12 distinct worlds!
const SHEET_FRAMES = [4, 18, 28, 34, 40, 46, 52, 58, 64, 67, 83, 114];

(async () => {{
  await loadPhotos();
  const list = SHEET_MODE ? SHEET_FRAMES : Array.from({{ length: TOTAL }}, (_, i) => i);
  for (const fi of list) {{
    drawShot(fi);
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
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()

    stats = load_stats()
    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    html = build_html(stats, args.sheet)
    (WORK_DIR / "index.html").write_text(html, encoding="utf-8")

    done_evt = threading.Event()
    errors: list[str] = []
    received = 0
    expected = 12 if args.sheet else TOTAL_FRAMES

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
            elif self.path.startswith("/photo/"):
                key = self.path.split("/")[-1]
                p = PHOTO_MAP.get(key)
                if p and p.exists():
                    body = p.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()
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
                if args.sheet or received % 20 == 0 or received == expected:
                    print(f"Captured frame {idx:03d} ({received}/{expected})", flush=True)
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
    ok = done_evt.wait(timeout=300)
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

    if args.sheet:
        kf = [4, 18, 28, 34, 40, 46, 52, 58, 64, 67, 83, 114]
        inputs = []
        for idx in kf:
            inputs.extend(["-i", str(frames_dir / f"frame_{idx:03d}.png")])
        sheet = WORK_DIR / "opus_12_plates.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v][3:v]hstack=4[r1];"
                "[4:v][5:v][6:v][7:v]hstack=4[r2];"
                "[8:v][9:v][10:v][11:v]hstack=4[r3];"
                "[r1][r2][r3]vstack=3,scale=1840:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved {sheet}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "opus.gif"

    # Try highest quality first, step down automatically to guarantee < 5.0 MB for GitHub Camo
    presets = [
        (640, 360, FPS, 128, 4),
        (640, 360, FPS, 96, 4),
        (640, 360, 10, 96, 3),
        (640, 360, 10, 72, 3),
    ]
    for w, h, fps_out, max_colors, bayer in presets:
        vf_scale = f"fps={fps_out},scale={w}:{h}:flags=lanczos"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                "-i", str(frames_dir / "frame_%03d.png"),
                "-vf", f"{vf_scale},palettegen=max_colors={max_colors}:reserve_transparent=0:stats_mode=diff",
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
                "-lavfi", f"{vf_scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale={bayer}:diff_mode=rectangle",
                "-loop", "0",
                str(out_gif),
            ],
            check=True,
        )
        mb = out_gif.stat().st_size / (1024 * 1024)
        print(f"Encoded {w}x{h} @{fps_out}fps {max_colors}c -> {mb:.2f} MB", flush=True)
        if mb < 4.90:
            break


if __name__ == "__main__":
    main()
