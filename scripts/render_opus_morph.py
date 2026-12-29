#!/usr/bin/env python3
"""Render a transformative cinema launch loop (assets/opus.gif) for None116:

Inspired by the accelerating horizon match-cuts of 'Introducing Claude Opus 5.5',
upgraded with continuous physical motion, raymarched optical materials, real
macro photography, and a dramatic transformation finale where the smooth
horizon arc PHYSICALLY SCULPTS ITSELF into None116's real 53-week GitHub
contribution mountain range lit by volumetric dawn light before melting back
into Earth's sunset curve for a seamless loop.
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
WORK_DIR = ROOT.parent / "opus_morph_build"

PHOTO_MAP = {
    "earth": ARTIFACT_DIR / "earth_horizon_sunset_1798554917903.jpg",
    "terracotta": ARTIFACT_DIR / "terracotta_pottery_rim_macro_1798554920452.jpg",
    "leather": ARTIFACT_DIR / "cognac_saddle_leather_horizon_1798554934428.jpg",
}

RENDER_W = 1050
RENDER_H = 591
FPS = 12
TOTAL_FRAMES = 156  # 13.00s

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
    weeks = c.get("weeks", [])
    # Weekly contribution sums smoothed gently for an alpine horizon profile (53 -> 64 samples)
    weekly = [sum(day[1] for day in w) for w in weeks]
    max_w = max(1, max(weekly))
    norm_w = [round(v / max_w, 4) for v in weekly]
    # Pad/resample to exactly 64 floats for crisp GLSL array upload
    profile: list[float] = []
    n = len(norm_w)
    for i in range(64):
        pos = i / 63.0 * (n - 1)
        lo = int(pos)
        hi = min(n - 1, lo + 1)
        f = pos - lo
        val = norm_w[lo] * (1.0 - f) + norm_w[hi] * f
        profile.append(round(val, 4))
    # One gentle smoothing pass to keep peaks sculptural and organic
    smooth: list[float] = []
    for i in range(64):
        a = profile[max(0, i - 1)]
        b = profile[i]
        d = profile[min(63, i + 1)]
        smooth.append(round(a * 0.22 + b * 0.56 + d * 0.22, 4))

    return {
        "login": s["login"],
        "total": c["total"],
        "active_days": c["active_days"],
        "max_streak": c["max_streak"],
        "profile": smooth,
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

const ARC_R = W * 1.18;
const ARC_CX = W * 0.50;
const ARC_Y_PEAK = H * 0.625;
const ARC_CY = ARC_Y_PEAK + ARC_R;

const SERIF = "'Palatino Linotype', 'Book Antiqua', Georgia, 'Times New Roman', serif";
const SANS = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

const VS = `attribute vec2 aPos; void main() {{ gl_Position = vec4(aPos, 0.0, 1.0); }}`;
const FS = `
precision highp float;
uniform vec2 uRes;
uniform float uTime;
uniform float uMorph;   // 0=smooth curve, 1=real 53-week mountain silhouette
uniform float uDusk;    // finale loop-return sunset warmth
uniform int uMode;
uniform float uProfile[64];

// Modes:
//  0 = Solar Eclipse Corona (blazing plasma flares & diamond-ring sweep)
//  1 = Molten Amber Liquid Dome (rising droplets + hero funnel bubble)
//  2 = Liquid Mercury Chrome Horizon (raymarched undulating mirror metal)
//  3 = Iridescent Thin-Film Soap Wave (realistic pearlescent interference)
//  4 = Obsidian Volcanic Magma (glowing molten fissure network)
//  5 = Turquoise Ocean Caustics (sunlit dancing underwater caustic webs)
//  6 = Swirling Sumi Ink in Milk (domain-warped fluid turbulence billowing past rim)
//  7 = Crimson Ruby Dewdrop Rim (dark velvet + glossy glowing beads)
//  8 = Golden Sahara Dunes (3D sunlit desert ridges w/ blue shadows)
//  9 = Rose-Quartz Geode Facets vs Dusty Mauve Sky
// 10 = Backlit Emerald Botanical Leaf on Warm Cream Paper
// 11 = Finale: Smooth Horizon MORPHS into Real 53-Week Alpine Year + Volumetric Dawn!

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
    mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
    mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}}
float fbm(vec2 p) {{
  float v = 0.0, a = 0.5;
  mat2 m = mat2(0.80, -0.60, 0.60, 0.80);
  for (int i = 0; i < 5; i++) {{
    v += a * vnoise(p);
    p = m * p * 2.03 + vec2(11.3, 7.1);
    a *= 0.5;
  }}
  return v;
}}
float voronoi(vec2 p) {{
  vec2 n = floor(p);
  vec2 f = fract(p);
  float md = 8.0;
  for (int j = -1; j <= 1; j++) {{
    for (int i = -1; i <= 1; i++) {{
      vec2 g = vec2(float(i), float(j));
      vec2 o = hash22(n + g);
      vec2 r = g + o - f;
      md = min(md, dot(r, r));
    }}
  }}
  return sqrt(md);
}}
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

// Lookup smoothed 53-week GitHub contribution mountain height in WebGL1-safe loop
float sampleProfile(float x) {{
  float u = clamp((x - 0.03) / 0.94, 0.0, 1.0) * 63.0;
  float idx = floor(u);
  float frac = u - idx;
  float a = 0.0, b = 0.0;
  for (int i = 0; i < 64; i++) {{
    float fi = float(i);
    if (abs(fi - idx) < 0.5) a = uProfile[i];
    if (abs(fi - min(63.0, idx + 1.0)) < 0.5) b = uProfile[i];
  }}
  return mix(a, b, frac);
}}

// Physical thin-film interference rainbow (authentic oil/soap-bubble physics)
vec3 thinFilm(float t) {{
  return vec3(
    0.52 + 0.44 * cos(6.28318 * (t + 0.00)),
    0.52 + 0.44 * cos(6.28318 * (t + 0.33)),
    0.54 + 0.42 * cos(6.28318 * (t + 0.67))
  );
}}

void main() {{
  vec2 uv = gl_FragCoord.xy / uRes;
  vec2 px = gl_FragCoord.xy;
  float aspect = uRes.x / uRes.y;

  float R = uRes.x * 1.18;
  vec2 c = vec2(uRes.x * 0.50, uRes.y * (1.0 - 0.625) - R);
  float dist = length(px - c);
  float rim = dist - R;
  float aa = smoothstep(1.8, -1.8, rim);
  float edgeAO = smoothstep(0.0, 48.0, -rim);

  vec3 col = vec3(0.01, 0.01, 0.014);

  if (uMode == 0) {{
    // 0: Total Solar Eclipse Corona blazing along exact curved horizon!
    vec3 sky = vec3(0.006, 0.007, 0.010);
    float ang = atan(px.y - c.y, px.x - c.x);
    float flareX = mix(0.42, 0.58, uTime);
    float distSpot = abs(uv.x - flareX);
    float rays = fbm(vec2(ang * 14.0 + uTime * 0.9, max(0.0, rim) * 0.012 - uTime * 0.5));
    float rays2 = fbm(vec2(ang * 28.0 - uTime * 0.6, max(0.0, rim) * 0.022));
    float corona = exp(-max(0.0, rim) / mix(28.0, 108.0, rays)) * (0.48 + 0.68 * rays2);
    float hotRim = exp(-pow(max(0.0, rim) / 3.8, 2.0));
    float diamond = exp(-pow(distSpot / 0.14, 2.0)) * exp(-max(0.0, rim) / 52.0);
    float burst = exp(-pow(distSpot / 0.026, 2.0)) * exp(-pow(max(0.0, rim) / 14.0, 2.0));
    vec3 cCol = vec3(0.95, 0.42, 0.08) * corona * 0.68
              + vec3(1.0, 0.78, 0.36) * hotRim * 1.30
              + vec3(1.0, 0.84, 0.52) * diamond * 0.72
              + vec3(1.0, 0.98, 0.92) * burst * 1.45;
    vec3 moon = vec3(0.008, 0.007, 0.010) + vec3(0.55, 0.18, 0.03) * exp(-max(0.0, -rim) / 9.0) * 0.65;
    col = mix(sky + cCol, moon, aa);
  }} else if (uMode == 1) {{
    // 1: Molten Amber Liquid Dome w/ rising droplets & prominent funnel bubble!
    vec3 sky = vec3(0.008, 0.008, 0.010);
    float halo = exp(-max(0.0, rim) / 30.0) * step(-2.0, rim);
    float f = fbm(uv * vec2(7.0, 4.0) + vec2(uTime * 0.35, -uTime * 0.18));
    vec3 dome = mix(vec3(0.64, 0.34, 0.03), vec3(0.96, 0.68, 0.16), smoothstep(0.0, 0.85, uv.y * 1.55));
    dome *= (0.85 + 0.28 * f);
    // Internal golden subsurface shimmer moving gently
    dome += vec3(1.0, 0.80, 0.30) * pow(max(0.0, sin(uv.x * 5.0 - uTime * 2.2) * 0.5 + 0.5), 3.0) * 0.12 * smoothstep(80.0, 10.0, -rim);
    float drops = 0.0;
    for (int k = 0; k < 30; k++) {{
      float fk = float(k);
      vec2 seed = hash22(vec2(fk * 3.17, fk * 7.41));
      float rx = 0.05 + seed.x * 0.90;
      float ry = fract(seed.y * 0.44 + uTime * (0.09 + seed.x * 0.08)) * 0.44 - 0.02;
      float rad = mix(0.003, 0.0095, pow(seed.x, 2.1));
      float d = length((uv - vec2(rx, ry)) * vec2(aspect, 1.0));
      float rimD = smoothstep(rad * 1.18, rad * 0.72, d) - smoothstep(rad * 0.64, rad * 0.22, d);
      float darkD = smoothstep(rad * 0.62, 0.0, d);
      drops = max(drops, rimD * 0.65 + darkD * 0.92);
    }}
    vec2 fb = vec2(0.58, 0.14 + uTime * 0.13);
    vec2 dfb = (uv - fb) * vec2(aspect, 1.0);
    float head = smoothstep(0.028, 0.004, length(dfb * vec2(1.0, 1.50)));
    float stem = smoothstep(0.011, 0.001, abs(dfb.x)) * smoothstep(-0.22, -0.01, dfb.y) * smoothstep(0.01, -0.03, dfb.y) * (0.38 + 0.62 * smoothstep(-0.22, 0.0, dfb.y));
    float fRing = smoothstep(0.030, 0.022, length(dfb * vec2(1.0, 1.50))) - smoothstep(0.022, 0.015, length(dfb * vec2(1.0, 1.50)));
    dome = mix(dome, vec3(0.08, 0.025, 0.005), clamp(drops * 0.85 + head * 0.90 + stem * 0.76, 0.0, 0.94));
    dome += vec3(1.0, 0.88, 0.56) * fRing * 0.85;
    dome = mix(vec3(0.28, 0.055, 0.01), dome, smoothstep(0.0, 42.0, -rim));
    col = mix(sky + vec3(0.82, 0.30, 0.04) * halo * 0.62, dome, aa);
  }} else if (uMode == 2) {{
    // 2: Liquid Mercury / Chrome Horizon — smooth undulating mirror waves catching sharp horizon light!
    vec3 sky = mix(vec3(0.02, 0.026, 0.034), vec3(0.16, 0.21, 0.27), pow(1.0 - uv.y, 1.8));
    vec2 p = uv * vec2(6.5, 4.5);
    float h0 = fbm(p + vec2(uTime * 1.1, -uTime * 0.45));
    float h1 = fbm(p + vec2(0.05 + uTime * 1.1, -uTime * 0.45));
    float h2 = fbm(p + vec2(uTime * 1.1, 0.05 - uTime * 0.45));
    vec3 n = normalize(vec3((h0 - h1) * 5.2, (h0 - h2) * 5.2, 1.0));
    vec3 lightDir = normalize(vec3(-0.35 + uTime * 0.7, 0.68, 0.58));
    float diff = max(0.0, dot(n, lightDir));
    float spec = pow(max(0.0, dot(reflect(-lightDir, n), vec3(0.0, 0.0, 1.0))), 26.0);
    float fres = pow(1.0 - max(0.0, n.z), 2.5);
    vec3 env = mix(vec3(0.08, 0.10, 0.13), vec3(0.84, 0.90, 0.96), smoothstep(0.28, 0.80, n.y * 0.5 + 0.5 + h0 * 0.22));
    vec3 metal = env * (0.45 + 0.75 * diff) + vec3(1.0) * spec * 1.45 + vec3(0.55, 0.68, 0.82) * fres * 0.55;
    metal *= (0.42 + 0.58 * edgeAO);
    metal += vec3(0.95, 0.98, 1.0) * exp(-max(0.0, -rim) / 8.0) * 0.55;
    col = mix(sky, metal, aa);
  }} else if (uMode == 3) {{
    // 3: Muted Pearlescent Oil-on-Obsidian Silk Wave (subtle museum-grade iridescence, NOT neon!)
    vec3 sky = vec3(0.012, 0.012, 0.016);
    vec2 q = uv * vec2(3.8, 2.8);
    vec2 w = vec2(fbm(q + vec2(uTime * 0.7, 0.0)), fbm(q + vec2(4.1, -uTime * 0.6)));
    float thick = fbm(q + w * 2.2 + vec2(uTime * 0.35, 0.0));
    float flow = sin(thick * 14.0 + uv.x * 5.0 - uTime * 2.0) * 0.5 + 0.5;
    vec3 sheen = mix(vec3(0.14, 0.16, 0.22), thinFilm(thick * 0.95 + uv.x * 0.32 + uTime * 0.18), 0.36);
    vec3 silk = mix(vec3(0.04, 0.045, 0.06), sheen * 1.18, smoothstep(0.18, 0.88, flow));
    silk += vec3(0.95, 0.88, 0.82) * pow(flow, 7.0) * 0.38;
    silk *= (0.40 + 0.60 * edgeAO);
    col = mix(sky + vec3(0.32, 0.30, 0.38) * exp(-max(0.0, rim) / 16.0) * 0.25, silk, aa);
  }} else if (uMode == 4) {{
    // 4: Cracked Obsidian Volcanic Magma (organic uneven fissures + warm thermal glow)
    vec3 sky = vec3(0.014, 0.008, 0.006);
    vec2 mp = uv * vec2(7.5, 5.0) + vec2(fbm(uv * 4.5 + uTime * 0.2) * 0.85);
    float crack = voronoiEdge(mp);
    float heatMask = smoothstep(0.38, 0.68, fbm(uv * 3.8 + 2.1));
    float lavaMask = smoothstep(0.072, 0.005, crack) * (0.30 + 0.70 * heatMask);
    float emberBloom = smoothstep(0.18, 0.0, crack) * heatMask;
    float pulse = 0.82 + 0.18 * sin(uTime * 5.5 + uv.x * 7.0);
    vec3 rock = mix(vec3(0.025, 0.022, 0.024), vec3(0.11, 0.08, 0.075), fbm(uv * 16.0));
    vec3 lava = mix(vec3(0.88, 0.18, 0.02), vec3(1.0, 0.82, 0.28), smoothstep(0.04, 0.0, crack));
    vec3 body = rock + vec3(0.55, 0.12, 0.02) * emberBloom * 0.55;
    body = mix(body, lava * pulse * 1.15, lavaMask);
    body *= (0.55 + 0.45 * edgeAO);
    float glowRim = exp(-max(0.0, rim) / 24.0);
    col = mix(sky + vec3(0.88, 0.26, 0.04) * glowRim * 0.36, body, aa);
  }} else if (uMode == 5) {{
    // 5: Razor-Sharp Sunlit Turquoise Ocean Caustics dancing beneath curved meniscus!
    vec3 sky = mix(vec3(0.014, 0.040, 0.060), vec3(0.06, 0.20, 0.26), pow(1.0 - uv.y, 2.0));
    vec2 wp = uv * vec2(10.0, 6.5) + vec2(fbm(uv * 4.0 + uTime * 0.3) * 0.55);
    float e1 = voronoiEdge(wp + vec2(uTime * 0.65, -uTime * 0.35));
    float e2 = voronoiEdge(wp * 1.55 - vec2(uTime * 0.45, 0.9));
    float web = exp(-e1 * 18.0) * 0.72 + exp(-e2 * 22.0) * 0.48;
    vec3 water = mix(vec3(0.018, 0.19, 0.28), vec3(0.05, 0.46, 0.56), smoothstep(0.0, 0.48, uv.y * 1.25));
    water += vec3(0.56, 0.96, 0.95) * clamp(web, 0.0, 1.4) * 0.85;
    water += vec3(0.86, 0.98, 1.0) * exp(-max(0.0, -rim) / 9.0) * 0.58;
    water *= (0.58 + 0.42 * edgeAO);
    col = mix(sky, water, aa);
  }} else if (uMode == 6) {{
    // 6: Swirling Sumi Ink in Milk (crisp billowing marbling curl turbulence)
    vec3 sky = vec3(0.010, 0.010, 0.012);
    vec2 q = uv * vec2(5.2, 3.6);
    vec2 warp = vec2(fbm(q + vec2(uTime * 0.9, 0.2)), fbm(q + vec2(5.2, 1.3 - uTime * 0.7)));
    float ink = fbm(q + warp * 2.8);
    float val = smoothstep(0.26, 0.76, mix(ink, 0.5 + 0.5 * sin(ink * 19.0 + q.x * 2.2), 0.58));
    vec3 mono = vec3(mix(0.03, 0.95, val)) * (0.55 + 0.45 * edgeAO);
    col = mix(sky, mono, aa);
  }} else if (uMode == 7) {{
    // 7: Crimson Ruby Velvet Rim dotted with glossy red-orange beads (Opus 5.5 0:06.5!)
    vec3 sky = vec3(0.012, 0.004, 0.008);
    vec3 velvet = mix(vec3(0.32, 0.03, 0.14), vec3(0.68, 0.09, 0.28), smoothstep(0.0, 0.48, uv.y * 1.3));
    float drops = 0.0, hi = 0.0;
    for (int k = 0; k < 22; k++) {{
      float fk = float(k);
      vec2 seed = hash22(vec2(fk * 5.1, fk * 9.3));
      float rx = 0.06 + fk / 22.0 * 0.88 + (seed.x - 0.5) * 0.03;
      float rArc = sqrt(max(0.0, R * R - pow((rx - 0.5) * uRes.x, 2.0)));
      float ry = (c.y + rArc - (10.0 + seed.y * 38.0)) / uRes.y;
      float rad = mix(0.011, 0.025, seed.x);
      vec2 dv = (uv - vec2(rx, ry)) * vec2(aspect, 1.0);
      float d = length(dv);
      float bead = smoothstep(rad, rad * 0.72, d);
      float spec = smoothstep(rad * 0.34, rad * 0.04, length(dv - vec2(-rad * 0.30, rad * 0.30)));
      drops = max(drops, bead);
      hi = max(hi, spec);
    }}
    velvet = mix(velvet, vec3(0.96, 0.24, 0.12), drops * 0.82);
    velvet += vec3(1.0, 0.90, 0.82) * hi * 1.1;
    velvet *= (0.45 + 0.55 * edgeAO);
    col = mix(sky + vec3(0.65, 0.12, 0.28) * exp(-max(0.0, rim) / 18.0) * 0.35, velvet, aa);
  }} else if (uMode == 8) {{
    // 8: Golden Sahara Wind-Carved Sand Dunes w/ sunlit crests & cool blue shadows!
    vec3 sky = vec3(0.012, 0.010, 0.008);
    float macroN = fbm(uv * vec2(3.6, 2.8) + vec2(uTime * 0.5, 0.7));
    float slope = uv.y * 155.0 + uv.x * 20.0 + macroN * 14.0 + uTime * 2.2;
    float wave = sin(slope) * 0.65 + sin(slope * 2.0 + 0.9) * 0.22;
    float light = smoothstep(-0.82, 0.92, wave);
    vec3 shadow = vec3(0.26, 0.16, 0.12);
    vec3 mid = vec3(0.72, 0.48, 0.20);
    vec3 lit = vec3(0.96, 0.76, 0.40);
    vec3 sand = mix(shadow, mid, smoothstep(0.0, 0.58, light));
    sand = mix(sand, lit, smoothstep(0.54, 1.0, light));
    sand *= (0.48 + 0.52 * edgeAO);
    col = mix(sky, sand, aa);
  }} else if (uMode == 9) {{
    // 9: Rose-Quartz / Obsidian Geode Facets vs Dusty Mauve Sky!
    vec3 sky = mix(vec3(0.30, 0.16, 0.26), vec3(0.58, 0.34, 0.46), 1.0 - uv.y * 1.15);
    vec2 fp1 = uv * vec2(32.0, 20.0) + vec2(uTime * 0.6, 1.7);
    vec2 fp2 = uv * vec2(58.0, 36.0) + vec2(-uTime * 0.4, 5.2);
    float s1 = smoothstep(0.065, 0.004, voronoiEdge(fp1)) * step(0.30, hash21(floor(fp1)));
    float s2 = smoothstep(0.055, 0.004, voronoiEdge(fp2)) * step(0.56, hash21(floor(fp2)));
    vec3 rock = mix(vec3(0.04, 0.03, 0.06), vec3(0.21, 0.13, 0.26), fbm(uv * 15.0));
    rock += vec3(0.88, 0.74, 0.92) * s1 * 0.8 + vec3(1.0, 0.94, 1.0) * s2 * 1.25;
    rock *= (0.48 + 0.52 * edgeAO);
    col = mix(sky, rock, aa);
  }} else if (uMode == 10) {{
    // 10: Backlit Emerald Leaf Macro w/ moving warm sunlight glow against Cream Paper!
    vec3 sky = vec3(0.957, 0.949, 0.925);
    vec2 lp = uv - vec2(0.50, -0.08);
    float curve = lp.y * 1.45 - lp.x * lp.x * 0.55;
    float warp = fbm(uv * vec2(7.0, 5.0)) * 0.055;
    float vein = smoothstep(0.14, 0.015, abs(fract((lp.x * 9.5 - curve * 8.5 + warp * 8.0)) - 0.5) * 2.0);
    float fine = smoothstep(0.20, 0.03, abs(fract((lp.y * 44.0 + lp.x * 8.0 + warp * 12.0)) - 0.5) * 2.0) * 0.26;
    float sunX = mix(0.22, 0.78, uTime);
    float sss = exp(-pow((uv.x - sunX) / 0.32, 2.0)) * smoothstep(0.0, 0.45, uv.y);
    float ln = fbm(uv * vec2(12.0, 8.0));
    vec3 g = mix(vec3(0.06, 0.26, 0.10), vec3(0.20, 0.52, 0.19), 0.35 + 0.65 * ln);
    g = mix(g, vec3(0.62, 0.86, 0.30), sss * 0.62);
    g = mix(g, vec3(0.72, 0.92, 0.46), clamp(vein * 0.46 + fine, 0.0, 0.62));
    g *= (0.58 + 0.42 * smoothstep(0.0, 38.0, -rim));
    col = mix(sky, g, aa);
  }} else if (uMode == 11) {{
    // 11: THE WOW FINALE — Smooth curved horizon PHYSICALLY MORPHS into None116's real
    //     53-week GitHub contribution alpine mountain range, backlit by volumetric dawn rays!
    float baseCurveY = (c.y + sqrt(max(0.0, R * R - pow(px.x - c.x, 2.0)))) / uRes.y;
    float prof = sampleProfile(uv.x);
    float crag = (fbm(vec2(uv.x * 26.0, 3.1)) - 0.5) * 0.032 * smoothstep(0.06, 0.30, prof);
    float mtnH = (prof * 0.21 + crag) * uMorph;
    float bgProf = sampleProfile(uv.x * 0.94 + 0.03);
    float bgMtnY = baseCurveY + (bgProf * 0.16 + (fbm(vec2(uv.x * 16.0 + 4.2, 1.5)) - 0.5) * 0.022) * uMorph * 0.88;
    float fgMtnY = baseCurveY + mtnH;

    // Atmospheric slate-blue twilight sky
    float skyMist = fbm(vec2(uv.x * 2.5 + uTime * 0.22, uv.y * 2.2));
    float dawnGlow = exp(-max(0.0, uv.y - fgMtnY) * mix(5.0, 3.1, uMorph));
    vec3 skyCol = mix(vec3(0.022, 0.034, 0.048), vec3(0.24, 0.38, 0.46), dawnGlow * (0.68 + 0.32 * skyMist));
    // Soft misty crepuscular dawn shafts rising cleanly behind the May peak (approx x=0.35)!
    float sunX = 0.36;
    float dx = uv.x - sunX;
    float dy = uv.y - (fgMtnY + 0.01);
    float rayAng = atan(dy, dx);
    float rays = pow(max(0.0, sin(rayAng * 7.0 + uTime * 0.8) * 0.5 + 0.5), 2.2) * 0.38 + 0.62;
    float sunDist = length(vec2(dx * aspect, dy));
    float sunLight = exp(-sunDist * 3.8) * rays * uMorph;
    skyCol += vec3(0.95, 0.56, 0.22) * sunLight * 0.44;
    skyCol += vec3(0.50, 0.72, 0.84) * exp(-sunDist * 2.2) * uMorph * 0.20;

    // Dark atmospheric dusk transition right before looping back into Earth sunset
    skyCol = mix(skyCol, vec3(0.008, 0.010, 0.016), uDusk * smoothstep(-0.02, 0.42, uv.y - baseCurveY + 0.04));

    // Distant silhouette mountain ridge
    float inBg = smoothstep(bgMtnY + 0.004, bgMtnY - 0.004, uv.y);
    vec3 bgCol = vec3(0.042, 0.068, 0.090) + vec3(0.18, 0.28, 0.34) * exp(-abs(uv.y - bgMtnY) * 28.0) * uMorph;

    // Foreground sharp real-year alpine range + razor-thin glowing dawn rim!
    float inFg = smoothstep(fgMtnY + 0.003, fgMtnY - 0.003, uv.y);
    float rimGlow = exp(-pow(abs(uv.y - fgMtnY) / mix(0.016, 0.0075, max(uMorph, uDusk)), 2.0));
    float rimSpread = exp(-abs(uv.y - fgMtnY) / 0.042);
    float xFade = smoothstep(0.98, 0.14, abs(uv.x - 0.5) * 2.0);
    vec3 fgCol = mix(vec3(0.012, 0.018, 0.024), vec3(0.050, 0.076, 0.098), smoothstep(0.0, 0.36, uv.y));
    fgCol += vec3(0.96, 0.56, 0.22) * rimGlow * (0.42 * uMorph + 0.95 * uDusk) * xFade;

    col = mix(skyCol, bgCol, inBg * 0.82 * uMorph);
    col = mix(col, fgCol, inFg);
    col += mix(vec3(0.55, 0.78, 0.92), vec3(1.0, 0.66, 0.28), max(uDusk, 0.45 * exp(-abs(uv.x - sunX) * 4.2)))
           * (rimGlow * (0.50 * uMorph + 0.95 * uDusk) + rimSpread * 0.18 * uDusk) * xFade;
  }}

  // Static ultra-fine subtle grain (does NOT shimmer frame-to-frame, keeping GIF clean & < 5 MiB!)
  float g = (hash21(px * 0.7) - 0.5) * 0.008;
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
const uMorph = gl.getUniformLocation(prog, 'uMorph');
const uDusk = gl.getUniformLocation(prog, 'uDusk');
const uMode = gl.getUniformLocation(prog, 'uMode');
const uProfile = gl.getUniformLocation(prog, 'uProfile[0]');
gl.viewport(0, 0, W, H);
gl.uniform2f(uRes, W, H);
gl.uniform1fv(uProfile, new Float32Array(S.profile));

function clipHorizon() {{
  ctx.beginPath();
  ctx.arc(ARC_CX, ARC_CY, ARC_R, 0, Math.PI * 2);
  ctx.clip();
}}

const PHOTOS = {{}};
async function loadPhotos() {{
  await Promise.all(['earth', 'terracotta', 'leather'].map(k => new Promise((res, rej) => {{
    const img = new Image();
    img.onload = () => {{ PHOTOS[k] = img; res(); }};
    img.onerror = rej;
    img.src = '/photo/' + k;
  }})));
}}

function drawPhoto(key, yOffset=0, zoom=1.0, panX=0, keyLightP=-1) {{
  ctx.fillStyle = '#030305';
  ctx.fillRect(0, 0, W, H);
  const img = PHOTOS[key];
  const dw = W * zoom;
  const dh = (dw * img.height) / img.width;
  const dy = (H - dh) / 2 + yOffset;
  ctx.drawImage(img, (W - dw) / 2 + panX, dy, dw, dh);
  if (dy > 0) {{
    const g = ctx.createLinearGradient(0, dy, 0, dy + 42);
    g.addColorStop(0, '#030305');
    g.addColorStop(1, 'rgba(3,3,5,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, dy, W, 42);
  }}
  // Grazing directional key-light sweep clipped strictly to the convex horizon dome!
  if (keyLightP >= 0) {{
    ctx.save();
    clipHorizon();
    const lx = W * (0.1 + 0.8 * keyLightP);
    const rg = ctx.createRadialGradient(lx, ARC_Y_PEAK + 56, 12, lx, ARC_Y_PEAK + 56, W * 0.38);
    rg.addColorStop(0, 'rgba(255,220,165,0.22)');
    rg.addColorStop(1, 'rgba(255,200,120,0)');
    ctx.globalCompositeOperation = 'screen';
    ctx.fillStyle = rg;
    ctx.fillRect(0, 0, W, H);
    ctx.restore();
  }}
}}

function drawBlueprintPlate(p) {{
  ctx.fillStyle = '#080b12';
  ctx.fillRect(0, 0, W, H);
  ctx.save();
  clipHorizon();
  const bg = ctx.createLinearGradient(0, ARC_Y_PEAK, 0, H);
  bg.addColorStop(0, '#123a68');
  bg.addColorStop(1, '#0b223d');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = 'rgba(232,244,255,0.52)';
  ctx.lineWidth = 1.4;
  for (let i = 0; i < 6; i++) {{
    const sweep = Math.min(1, Math.max(0, p * 1.4 - i * 0.08));
    if (sweep <= 0) continue;
    ctx.beginPath();
    ctx.arc(ARC_CX, ARC_CY, ARC_R - 14 - i * 36, Math.PI * (1.5 - 0.32 * sweep), Math.PI * (1.5 + 0.32 * sweep));
    ctx.stroke();
  }}
  ctx.strokeStyle = 'rgba(232,244,255,0.34)';
  for (let a = -0.34; a <= 0.34; a += 0.028) {{
    const ang = -Math.PI * 0.5 + a + (p - 0.5) * 0.05;
    const len = (Math.abs(a * 100) % 5 < 1 ? 66 : 30) * (0.65 + 0.35 * Math.sin(p * Math.PI));
    ctx.beginPath();
    ctx.moveTo(ARC_CX + Math.cos(ang) * (ARC_R - 6), ARC_CY + Math.sin(ang) * (ARC_R - 6));
    ctx.lineTo(ARC_CX + Math.cos(ang) * (ARC_R - 6 - len), ARC_CY + Math.sin(ang) * (ARC_R - 6 - len));
    ctx.stroke();
  }}
  ctx.strokeStyle = 'rgba(255,255,255,0.85)';
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  ctx.arc(ARC_CX, ARC_CY, ARC_R - 2, Math.PI * 1.18, Math.PI * 1.82);
  ctx.stroke();
  ctx.restore();
}}

function drawInkSketchPlate(p) {{
  ctx.fillStyle = '#efe9dc';
  ctx.fillRect(0, 0, W, H);
  ctx.save();
  clipHorizon();
  ctx.fillStyle = '#e7dfd0';
  ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = '#181614';
  for (let row = 0; row < 28; row++) {{
    const dr = row * 9.5 + 1.5;
    ctx.lineWidth = row === 0 ? 2.6 : (row < 4 ? 1.5 : 0.95);
    ctx.globalAlpha = row === 0 ? 0.94 : Math.max(0.20, 0.78 - row * 0.022);
    ctx.beginPath();
    for (let deg = -0.45; deg <= 0.45; deg += 0.009) {{
      const jitter = Math.sin(deg * 42 + row * 1.7 + p * 3.8) * 2.6 + Math.cos(deg * 85 - row * 0.9 - p * 2.2) * 1.3;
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

function drawGLPlate(mode, tVal, morph=0.0, dusk=0.0) {{
  gl.uniform1i(uMode, mode);
  gl.uniform1f(uTime, tVal);
  gl.uniform1f(uMorph, morph);
  gl.uniform1f(uDusk, dusk);
  gl.drawArrays(gl.TRIANGLES, 0, 6);
  gl.finish();
  ctx.drawImage(glCanvas, 0, 0);
}}

function drawCenteredSerif(text, darkInk=false, sub=null, alpha=1.0, yShift=0, size=86) {{
  if (!text || alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `400 ${{size}}px ${{SERIF}}`;
  ctx.fillStyle = darkInk ? '#181614' : '#f7f5f0';
  if (!darkInk) {{
    ctx.shadowColor = 'rgba(0,0,0,0.48)';
    ctx.shadowBlur = 16;
  }}
  ctx.fillText(text, W * 0.5, H * 0.37 + yShift);
  if (sub) {{
    ctx.shadowBlur = darkInk ? 0 : 12;
    ctx.font = `400 24px ${{SANS}}`;
    ctx.fillStyle = darkInk ? 'rgba(24,22,20,0.80)' : 'rgba(245,242,236,0.88)';
    ctx.fillText(sub, W * 0.5, H * 0.37 + 62 + yShift);
  }}
  ctx.restore();
}}

function easeOutCubic(x) {{ return 1 - Math.pow(1 - x, 3); }}
function easeInOut(x) {{ return x < 0.5 ? 2*x*x : 1 - Math.pow(-2*x + 2, 2)/2; }}

function drawShot(fi) {{
  if (fi < 14) {{
    // 0.00-1.17s: Earth sunset horizon pushing gently forward (natural orbital glow, no extra arc light)
    const p = fi / 14;
    drawPhoto('earth', 66, 1.04 + p * 0.05, -p * 14, -1);
  }} else if (fi < 28) {{
    // 1.17-2.33s: Solar Eclipse Corona sweeping across the curve!
    drawGLPlate(0, (fi - 14) / 14);
  }} else if (fi < 42) {{
    // 2.33-3.50s: Molten Amber Dome w/ actively rising bubbles & funnel drop!
    drawGLPlate(1, (fi - 28) / 14);
  }} else if (fi < 50) {{
    // 3.50-4.17s: Undulating Liquid Mercury Chrome Horizon
    drawGLPlate(2, (fi - 42) / 8);
  }} else if (fi < 57) {{
    // 4.17-4.75s: Iridescent Thin-Film Soap Wave
    drawGLPlate(3, (fi - 50) / 7);
  }} else if (fi < 63) {{
    // 4.75-5.25s: Self-drawing Cyanotype Blueprint -> 'Build'
    drawBlueprintPlate((fi - 57) / 6);
    drawCenteredSerif('Build', false);
  }} else if (fi < 69) {{
    // 5.25-5.75s: Real Terracotta Pottery w/ grazing key-light -> 'Break'
    const p = (fi - 63) / 6;
    drawPhoto('terracotta', 124, 1.08 + p * 0.03, (p - 0.5) * 18, p);
    drawCenteredSerif('Break', false);
  }} else if (fi < 75) {{
    // 5.75-6.25s: Real Stitched Cognac Leather w/ grazing sheen -> 'Fix'
    const p = (fi - 69) / 6;
    drawPhoto('leather', 86, 1.06 + p * 0.03, (0.5 - p) * 18, p);
    drawCenteredSerif('Fix', false);
  }} else if (fi < 81) {{
    // 6.25-6.75s: Backlit Emerald Leaf on Warm Cream -> dark serif 'Commit'
    drawGLPlate(10, (fi - 75) / 6);
    drawCenteredSerif('Commit', true);
  }} else if (fi < 101) {{
    // 6.75-8.42s: Accelerating rapid-fire climax (3f -> 2f!) holding '2,674'
    const num = S.total.toLocaleString('en-US');
    if (fi < 84)      drawGLPlate(4, (fi - 81) / 3);
    else if (fi < 87) drawGLPlate(5, (fi - 84) / 3);
    else if (fi < 89) drawGLPlate(6, (fi - 87) / 2);
    else if (fi < 91) drawGLPlate(7, (fi - 89) / 2);
    else if (fi < 93) drawGLPlate(8, (fi - 91) / 2);
    else if (fi < 95) drawGLPlate(9, (fi - 93) / 2);
    else if (fi < 97) drawPhoto('terracotta', 124, 1.15, 0, 0.5);
    else if (fi < 99) drawGLPlate(2, 0.85);
    else              drawGLPlate(0, 0.92);
    drawCenteredSerif(num, false, null, 1.0, 0, 92);
  }} else if (fi < 106) {{
    // 8.42-8.83s: Archival Ink Sketch on Beige Paper -> sudden calm dark serif '2,674'
    drawInkSketchPlate((fi - 101) / 5);
    drawCenteredSerif(S.total.toLocaleString('en-US'), true, null, 1.0, 0, 92);
  }} else {{
    // 8.83-13.00s: THE WOW FINALE — Horizon physically MORPHS into None116's real
    // 53-week GitHub year alpine range, holds Semoof -> None116, melts back to sunset!
    const tFin = (fi - 106) / (TOTAL - 106); // 0..1
    let morph = 0.0;
    if (tFin < 0.32) morph = easeOutCubic(tFin / 0.32);
    else if (tFin < 0.74) morph = 1.0;
    else if (tFin < 0.93) morph = 1.0 - easeInOut((tFin - 0.74) / 0.19);
    else morph = 0.0;

    const dusk = Math.max(0.0, (tFin - 0.76) / 0.24);
    drawGLPlate(11, tFin, morph, easeInOut(dusk));

    if (fi < 126) {{
      const aIn = Math.min(1, (fi - 106) / 5);
      drawCenteredSerif('Semoof', false, null, aIn, -72, 86);
    }} else {{
      const aOut = Math.min(1, Math.max(0, (fi - 144) / 7));
      drawCenteredSerif(
        S.login, false,
        `${{S.total.toLocaleString('en-US')}} contributions  ·  ${{S.active_days}} days  ·  ${{S.max_streak}}d streak  ·  JS / TS`,
        1 - aOut, -76 - aOut * 18, 86
      );
    }}
  }}
}}

// 16-panel showcase covering every major world + morph stages!
const SHEET_FRAMES = [4, 21, 35, 46, 53, 60, 66, 72, 78, 82, 85, 90, 92, 103, 128, 154];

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
    expected = 16 if args.sheet else TOTAL_FRAMES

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
                if args.sheet or received % 25 == 0 or received == expected:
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
        kf = [4, 21, 35, 46, 53, 60, 66, 72, 78, 82, 85, 90, 92, 103, 128, 154]
        inputs = []
        for idx in kf:
            inputs.extend(["-i", str(frames_dir / f"frame_{idx:03d}.png")])
        sheet = WORK_DIR / "morph_16_plates.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v][3:v]hstack=4[r1];"
                "[4:v][5:v][6:v][7:v]hstack=4[r2];"
                "[8:v][9:v][10:v][11:v]hstack=4[r3];"
                "[12:v][13:v][14:v][15:v]hstack=4[r4];"
                "[r1][r2][r3][r4]vstack=4,scale=1920:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved {sheet}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "opus.gif"
    presets = [
        (640, 360, FPS, 192, 2),
        (640, 360, FPS, 160, 2),
        (640, 360, FPS, 128, 3),
        (640, 360, 10, 96, 3),
        (600, 338, 10, 96, 3),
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
        print(f"Encoded {w}x{h} @{fps_out}fps {max_colors}c -> {mb:.2f} MiB", flush=True)
        if mb < 4.92:
            break


if __name__ == "__main__":
    main()
