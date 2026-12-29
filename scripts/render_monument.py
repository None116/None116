#!/usr/bin/env python3
"""Render a true 3D WebGL2 PBR architectural film (assets/opus.gif) for None116:

Built with zero external dependencies (raw WebGL2 instanced meshes + 1024x1024
PCF shadow map + real planar mirror water reflection + ACES Filmic tonemapping)
from None116's real 53x7 GitHub contribution dataset (data/stats.json).

Four radically distinct 3D camera angles, scales, and lighting worlds:
  1. 0.0-2.4s  Low Macro Mirror-Water Horizon (obsidian basalt + amber dusk sun)
  2. 2.4-4.8s  Bright Museum Daylight Scale-Model (ivory travertine aerial orbit)
  3. 4.8-7.1s  Towering Canyon Fly-Through (dark bronze & smoked glass worm's-eye)
  4. 7.1-11.0s Serene Wide Twilight Reflection (Semoof -> None116, seamless loop)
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
WORK_DIR = ROOT.parent / "monument_build"

RENDER_W = 1080
RENDER_H = 608
FPS = 12
TOTAL_FRAMES = 120  # 10.00s tight launch-film pacing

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
    # Flatten to real (weekIdx, dayIdx, count) instances
    cells = []
    max_c = 1
    for wi, w in enumerate(weeks):
        for di, (_dt, cnt) in enumerate(w):
            max_c = max(max_c, cnt)
            cells.append([wi, di, cnt])
    return {
        "login": s["login"],
        "total": c["total"],
        "active_days": c["active_days"],
        "max_streak": c["max_streak"],
        "weeks_len": len(weeks),
        "max_c": max_c,
        "cells": cells,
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
const gl = glCanvas.getContext('webgl2', {{ antialias: true, preserveDrawingBuffer: true, alpha: false }});
if (!gl) {{
  fetch('/error', {{ method: 'POST', body: 'WebGL2 required' }});
  throw new Error('WebGL2 required');
}}

const SERIF = "'Palatino Linotype', 'Book Antiqua', Georgia, 'Times New Roman', serif";
const SANS = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

// --- Tiny fast 3D mat4/vec3 math ---
function sub(a,b){{ return [a[0]-b[0], a[1]-b[1], a[2]-b[2]]; }}
function cross(a,b){{ return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]; }}
function dot(a,b){{ return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]; }}
function norm(a){{ const l=Math.hypot(a[0],a[1],a[2])||1; return [a[0]/l,a[1]/l,a[2]/l]; }}
function lerp(a,b,t){{ return a+(b-a)*t; }}
function lerp3(a,b,t){{ return [lerp(a[0],b[0],t), lerp(a[1],b[1],t), lerp(a[2],b[2],t)]; }}
function clamp(x,a,b){{ return Math.max(a, Math.min(b, x)); }}
function easeInOut(t){{ return t<0.5 ? 2*t*t : 1 - Math.pow(-2*t+2,2)/2; }}
function easeOutCubic(t){{ return 1 - Math.pow(1-t,3); }}
function easeOutExpo(t){{ return t>=1 ? 1 : 1 - Math.pow(2, -10*t); }}
function easeInOutExpo(t){{ return t===0 ? 0 : t===1 ? 1 : t<0.5 ? Math.pow(2, 20*t-10)/2 : (2-Math.pow(2, -20*t+10))/2; }}
function easeInCubic(t){{ return t*t*t; }}

function mat4Mul(a, b) {{
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) {{
    for (let r = 0; r < 4; r++) {{
      o[c*4+r] = a[r]*b[c*4] + a[4+r]*b[c*4+1] + a[8+r]*b[c*4+2] + a[12+r]*b[c*4+3];
    }}
  }}
  return o;
}}
function perspective(fovRad, aspect, near, far) {{
  const f = 1 / Math.tan(fovRad / 2);
  const nf = 1 / (near - far);
  return new Float32Array([
    f/aspect, 0, 0, 0,
    0, f, 0, 0,
    0, 0, (far+near)*nf, -1,
    0, 0, 2*far*near*nf, 0
  ]);
}}
function ortho(l, r, b, t, n, f) {{
  return new Float32Array([
    2/(r-l), 0, 0, 0,
    0, 2/(t-b), 0, 0,
    0, 0, -2/(f-n), 0,
    -(r+l)/(r-l), -(t+b)/(t-b), -(f+n)/(f-n), 1
  ]);
}}
function lookAt(eye, target, up=[0,1,0]) {{
  const z = norm(sub(eye, target));
  const x = norm(cross(up, z));
  const y = cross(z, x);
  return new Float32Array([
    x[0], y[0], z[0], 0,
    x[1], y[1], z[1], 0,
    x[2], y[2], z[2], 0,
    -dot(x,eye), -dot(y,eye), -dot(z,eye), 1
  ]);
}}

// --- Build crisp beveled 3D monolith unit geometry (y in [0,1], xz in [-0.5, 0.5]) ---
function makeChamferBox(b=0.055) {{
  // Clean 100% hard-faceted chamfered prism (top cap, 4 upper bevels, 4 vertical sides, bottom)
  const pos = [];
  const nrm = [];
  const uv = [];
  const h = 0.5 - b;
  const pushTri = (p0,p1,p2, customN=null) => {{
    const n = customN || norm(cross(sub(p1,p0), sub(p2,p0)));
    pos.push(...p0,...p1,...p2);
    nrm.push(...n,...n,...n);
    uv.push(0,0, 1,0, 1,1);
  }};
  const pushQuad = (a,b0,c,d) => {{
    pushTri(a,b0,c); pushTri(a,c,d);
  }};
  // Vertical main body walls (0 .. 1-b)
  const y0 = 0.0, y1 = 1.0 - b, y2 = 1.0;
  // +Z
  pushQuad([-0.5,y0,0.5], [0.5,y0,0.5], [0.5,y1,0.5], [-0.5,y1,0.5]);
  // -Z
  pushQuad([0.5,y0,-0.5], [-0.5,y0,-0.5], [-0.5,y1,-0.5], [0.5,y1,-0.5]);
  // +X
  pushQuad([0.5,y0,0.5], [0.5,y0,-0.5], [0.5,y1,-0.5], [0.5,y1,0.5]);
  // -X
  pushQuad([-0.5,y0,-0.5], [-0.5,y0,0.5], [-0.5,y1,0.5], [-0.5,y1,-0.5]);
  // Top chamfered bevels (catch blazing crisp grazing rim light!)
  pushQuad([-0.5,y1,0.5], [0.5,y1,0.5], [h,y2,h], [-h,y2,h]);
  pushQuad([0.5,y1,-0.5], [-0.5,y1,-0.5], [-h,y2,-h], [h,y2,-h]);
  pushQuad([0.5,y1,0.5], [0.5,y1,-0.5], [h,y2,-h], [h,y2,h]);
  pushQuad([-0.5,y1,-0.5], [-0.5,y1,0.5], [-h,y2,h], [-h,y2,-h]);
  // Top flat cap
  pushQuad([-h,y2,h], [h,y2,h], [h,y2,-h], [-h,y2,-h]);
  return {{
    pos: new Float32Array(pos),
    nrm: new Float32Array(nrm),
    count: pos.length / 3
  }};
}}

// --- Compile helper ---
function mkProg(vs, fs) {{
  const p = gl.createProgram();
  for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {{
    const sh = gl.createShader(t);
    gl.shaderSource(sh, s);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {{
      const err = gl.getShaderInfoLog(sh);
      fetch('/error', {{ method: 'POST', body: err }});
      throw new Error(err);
    }}
    gl.attachShader(p, sh);
  }}
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {{
    const err = gl.getProgramInfoLog(p);
    fetch('/error', {{ method: 'POST', body: err }});
    throw new Error(err);
  }}
  return p;
}}

// --- Shaders ---
const SHADOW_VS = `#version 300 es
layout(location=0) in vec3 aPos;
layout(location=2) in vec4 aInst; // x, z, h, valNorm
uniform mat4 uLightVP;
uniform float uScaleY;
uniform float uWavePhase;
float instRise(float x) {{
  if (uWavePhase < -0.5) return 1.0;
  float delay = clamp((x + 18.0) / 38.0, 0.0, 1.0) * 0.45;
  float p = clamp((uWavePhase - delay) / 0.55, 0.0, 1.0);
  float e = p >= 1.0 ? 1.0 : 1.0 - pow(2.0, -8.5 * p);
  return mix(0.06, 1.0, e);
}}
void main() {{
  float h = aInst.z * uScaleY * instRise(aInst.x);
  float bev = min(0.09, h * 0.28);
  float py = aPos.y < 0.1 ? 0.0 : (aPos.y < 0.99 ? max(0.0, h - bev) : h);
  vec3 wp = vec3(aInst.x + aPos.x * 0.84, py, aInst.y + aPos.z * 0.84);
  gl_Position = uLightVP * vec4(wp, 1.0);
}}`;
const SHADOW_FS = `#version 300 es
precision highp float;
void main() {{}}`;

const MONOLITH_VS = `#version 300 es
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNrm;
layout(location=2) in vec4 aInst; // x, z, height, normVal
uniform mat4 uVP;
uniform mat4 uLightVP;
uniform float uScaleY;
uniform float uFlipY; // 1.0 normal, -1.0 mirror reflection pass
uniform float uRise;
uniform float uWavePhase; // -1 = disabled (uniform uRise), >=0 = staggered X wave-rise out of water!
out vec3 vWPos;
out vec3 vNrm;
out vec4 vLPos;
out float vH;
out float vVal;
out float vLocalY;
out float vBev;
float instRise(float x) {{
  if (uWavePhase < -0.5) return uRise;
  float delay = clamp((x + 18.0) / 38.0, 0.0, 1.0) * 0.45;
  float p = clamp((uWavePhase - delay) / 0.55, 0.0, 1.0);
  float e = p >= 1.0 ? 1.0 : 1.0 - pow(2.0, -8.5 * p);
  return mix(0.06, 1.0, e) * uRise;
}}
void main() {{
  float h = aInst.z * uScaleY * instRise(aInst.x);
  float bev = min(0.09, h * 0.28);
  // Keep architectural chamfer physically crisp (0.09u) on tall AND short towers!
  float py = aPos.y < 0.1 ? 0.0 : (aPos.y < 0.99 ? max(0.0, h - bev) : h);
  vec3 wp = vec3(aInst.x + aPos.x * 0.84, py * uFlipY, aInst.y + aPos.z * 0.84);
  vWPos = wp;
  vNrm = vec3(aNrm.x, aNrm.y * uFlipY, aNrm.z);
  vLPos = uLightVP * vec4(aInst.x + aPos.x * 0.84, py, aInst.y + aPos.z * 0.84, 1.0);
  vH = h;
  vVal = aInst.w;
  vLocalY = py / max(0.01, h);
  vBev = step(0.85, aPos.y) * step(aPos.y, 0.995);
  gl_Position = uVP * vec4(wp, 1.0);
}}`;

const MONOLITH_FS = `#version 300 es
precision highp float;
in vec3 vWPos;
in vec3 vNrm;
in vec4 vLPos;
in float vH;
in float vVal;
in float vLocalY;
in float vBev;

uniform sampler2D uShadowMap;
uniform vec3 uCamPos;
uniform vec3 uSunDir;
uniform vec3 uSunCol;
uniform vec3 uSkyTop;
uniform vec3 uSkyHor;
uniform vec3 uBaseCol;
uniform vec3 uPeakCol;
uniform vec3 uFogCol;
uniform float uFogDens;
uniform float uRough;
uniform float uMetal;
uniform float uGlowEmissive;
uniform float uIsRefl;
uniform float uTime;

out vec4 oCol;

float hash2(vec2 p) {{
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}}
float shadowPCF(vec4 lp) {{
  vec3 proj = lp.xyz / lp.w * 0.5 + 0.5;
  if (proj.z > 1.0 || proj.x < 0.0 || proj.x > 1.0 || proj.y < 0.0 || proj.y > 1.0) return 1.0;
  float bias = max(0.0022, 0.005 * (1.0 - max(0.0, dot(normalize(vNrm), normalize(uSunDir)))));
  float s = 0.0;
  float texel = 1.0 / 1024.0;
  for (int x = -1; x <= 1; x++) {{
    for (int y = -1; y <= 1; y++) {{
      float d = texture(uShadowMap, proj.xy + vec2(x, y) * texel * 1.4).r;
      s += (proj.z - bias <= d) ? 1.0 : 0.0;
    }}
  }}
  return s / 9.0;
}}
vec3 aces(vec3 x) {{
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}}

void main() {{
  vec3 N = normalize(vNrm);
  vec3 V = normalize(uCamPos - vWPos);
  vec3 L = normalize(uSunDir);
  vec3 H = normalize(V + L);

  // Silky matte architectural stone / brushed bronze (zero noisy hash grain -> clean GIF compression!)
  float slab = smoothstep(0.055, 0.0, abs(fract(abs(vWPos.y) * 2.2) - 0.5)) * (1.0 - step(0.8, abs(N.y)));
  vec3 albedo = mix(uBaseCol, uPeakCol, clamp(vVal * 1.15, 0.0, 1.0)) * (1.0 - slab * 0.065);

  // Real physical GGX-ish specular + Schlick Fresnel
  float NdotL = max(0.0, dot(N, L));
  float NdotV = max(0.001, dot(N, V));
  float NdotH = max(0.0, dot(N, H));
  float sh = shadowPCF(vLPos);
  float rough = clamp(uRough, 0.08, 0.96);
  float specPow = mix(128.0, 10.0, rough);
  float F0 = mix(0.04, 0.88, uMetal);
  float fres = F0 + (1.0 - F0) * pow(1.0 - NdotV, 4.0);
  float spec = pow(NdotH, specPow) * mix(0.45, 2.2, uMetal) * (1.0 - rough * 0.65);

  // Ground contact ambient occlusion (darkens narrow valleys between tall towers!)
  float ao = smoothstep(-0.35, 1.8, abs(vWPos.y)) * (0.42 + 0.58 * vLocalY);
  vec3 skyAmb = mix(uSkyHor, uSkyTop, max(0.0, N.y) * 0.5 + 0.5);
  vec3 diff = albedo * (1.0 - uMetal * 0.58) * (uSunCol * NdotL * (0.12 + 0.88 * sh) + skyAmb * 0.48 * ao);
  vec3 reflDir = reflect(-V, N);
  vec3 envCol = mix(uSkyHor, uSkyTop, smoothstep(-0.15, 0.65, reflDir.y));
  float sunGlint = pow(max(0.0, dot(reflDir, L)), 18.0);
  envCol += uSunCol * sunGlint * 0.85;

  vec3 col = diff + envCol * fres * (0.45 + 0.55 * uMetal) + uSunCol * spec * sh;

  // Warm edge-lit glow inside smoked amber glass towers (Shot 3 canyon!)
  if (uGlowEmissive > 0.01) {{
    float topBand = smoothstep(0.75, 1.0, vLocalY) * (0.35 + 0.65 * vVal);
    float innerRim = pow(1.0 - NdotV, 2.8) * smoothstep(0.1, 0.9, vVal);
    col += vec3(0.98, 0.54, 0.16) * (topBand * 0.34 + innerRim * 0.64) * uGlowEmissive;
  }}

  // Razor-crisp sunlit top architectural bevel highlight
  if (N.y > 0.25 && N.y < 0.95 && vLocalY > 0.90) {{
    col += uSunCol * (0.32 + 0.68 * sh) * 0.62;
  }}

  // Distance fog blending seamlessly into sky horizon
  float dist = length(uCamPos - vWPos);
  float fog = 1.0 - exp(-pow(dist * uFogDens, 1.55));
  col = mix(col, uFogCol, clamp(fog, 0.0, 1.0));

  // If rendering reflection beneath water, dim & tint cool slightly
  if (uIsRefl > 0.5) {{
    col *= mix(0.68, 0.22, clamp(abs(vWPos.y) / 9.0, 0.0, 1.0));
  }}
  oCol = vec4(aces(col), 1.0);
}}`;

// Sky + Mirror Water Plaza full-screen shader (combines horizon sun, Mie glow, volumetric shafts, and wet ground ripples!)
const SKY_VS = `#version 300 es
layout(location=0) in vec2 aPos;
out vec2 vUV;
void main() {{ vUV = aPos * 0.5 + 0.5; gl_Position = vec4(aPos, 0.0, 1.0); }}`;

const SKY_FS = `#version 300 es
precision highp float;
in vec2 vUV;
uniform mat4 uInvVP;
uniform vec3 uCamPos;
uniform vec3 uSunDir;
uniform vec3 uSunCol;
uniform vec3 uSkyTop;
uniform vec3 uSkyHor;
uniform float uTime;
uniform float uShafts;
out vec4 oCol;

vec3 aces(vec3 x) {{
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}}

void main() {{
  vec4 ndc = vec4(vUV * 2.0 - 1.0, 1.0, 1.0);
  vec4 wp = uInvVP * ndc;
  vec3 dir = normalize(wp.xyz / wp.w - uCamPos);
  vec3 L = normalize(uSunDir);

  float h = clamp(dir.y * 1.45, -0.2, 1.0);
  vec3 sky = mix(uSkyHor, uSkyTop, pow(clamp(h, 0.0, 1.0), 0.62));
  // Soft atmospheric Mie halo around real 3D sun position
  float sd = max(0.0, dot(dir, L));
  sky += uSunCol * (pow(sd, 6.0) * 0.36 + pow(sd, 64.0) * 0.85 + pow(sd, 520.0) * 3.2);
  // Subtle sweeping horizon volumetric sun glow
  sky += uSunCol * exp(-abs(dir.y - L.y * 0.5) * 9.0) * (0.14 + 0.25 * pow(sd, 3.0)) * uShafts;
  oCol = vec4(aces(sky), 1.0);
}}`;

// Translucent mirror water plane shader (receives shadow map too so towers cast crisp shadows ON the wet floor!)
const WATER_VS = `#version 300 es
layout(location=0) in vec3 aPos;
uniform mat4 uVP;
uniform mat4 uLightVP;
out vec3 vWPos;
out vec4 vLPos;
void main() {{
  vWPos = aPos;
  vLPos = uLightVP * vec4(aPos, 1.0);
  gl_Position = uVP * vec4(aPos, 1.0);
}}`;

const WATER_FS = `#version 300 es
precision highp float;
in vec3 vWPos;
in vec4 vLPos;
uniform sampler2D uShadowMap;
uniform vec3 uCamPos;
uniform vec3 uSunDir;
uniform vec3 uSunCol;
uniform vec3 uSkyTop;
uniform vec3 uSkyHor;
uniform vec3 uFogCol;
uniform float uFogDens;
uniform vec3 uFloorCol;
uniform float uAlpha;
out vec4 oCol;

float shadowPCF(vec4 lp) {{
  vec3 proj = lp.xyz / lp.w * 0.5 + 0.5;
  if (proj.z > 1.0 || proj.x < 0.0 || proj.x > 1.0 || proj.y < 0.0 || proj.y > 1.0) return 1.0;
  float s = 0.0;
  float texel = 1.0 / 1024.0;
  for (int x = -1; x <= 1; x++) {{
    for (int y = -1; y <= 1; y++) {{
      float d = texture(uShadowMap, proj.xy + vec2(x, y) * texel * 1.5).r;
      s += (proj.z - 0.002 <= d) ? 1.0 : 0.0;
    }}
  }}
  return s / 9.0;
}}
vec3 aces(vec3 x) {{
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}}

void main() {{
  vec3 V = normalize(uCamPos - vWPos);
  vec3 L = normalize(uSunDir);
  float sh = shadowPCF(vLPos);
  float fres = pow(1.0 - max(0.0, V.y), 3.6);
  vec3 R = reflect(-V, vec3(0.0, 1.0, 0.0));
  vec3 env = mix(uSkyHor, uSkyTop, clamp(R.y * 1.5, 0.0, 1.0));
  float sunGl = pow(max(0.0, dot(R, L)), 38.0);
  vec3 col = uFloorCol * (0.28 + 0.72 * sh) + env * fres * 0.55 + uSunCol * sunGl * sh * 1.4;
  // Subtle architectural tile seams in plaza floor
  float gx = smoothstep(0.04, 0.0, abs(fract(vWPos.x) - 0.5));
  float gz = smoothstep(0.04, 0.0, abs(fract(vWPos.z) - 0.5));
  col *= (1.0 - max(gx, gz) * 0.08);
  float dist = length(uCamPos - vWPos);
  float fog = 1.0 - exp(-pow(dist * uFogDens, 1.55));
  col = mix(col, uFogCol, clamp(fog, 0.0, 1.0));
  oCol = vec4(aces(col), uAlpha);
}}`;

const shadowProg = mkProg(SHADOW_VS, SHADOW_FS);
const monoProg = mkProg(MONOLITH_VS, MONOLITH_FS);
const skyProg = mkProg(SKY_VS, SKY_FS);
const waterProg = mkProg(WATER_VS, WATER_FS);

// --- Geometry VAOs ---
const geo = makeChamferBox(0.075);
const instData = [];
// Center the active April..December monument nicely around world origin (x=0, z=0)
const startWeek = 12;
const endWeek = S.weeks_len;
const centerW = (startWeek + endWeek - 1) * 0.5;
for (const [wi, di, cnt] of S.cells) {{
  const x = (wi - centerW) * 1.0;
  const z = (di - 3.0) * 1.0;
  const normVal = Math.pow(cnt / S.max_c, 0.72); // sculptural dynamic range
  const h = cnt === 0 ? 0.14 : (0.35 + normVal * 7.8);
  instData.push(x, z, h, normVal);
}}
const INST_COUNT = S.cells.length;

function makeMonoVAO() {{
  const vao = gl.createVertexArray();
  gl.bindVertexArray(vao);
  const pb = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, pb);
  gl.bufferData(gl.ARRAY_BUFFER, geo.pos, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);

  const nb = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, nb);
  gl.bufferData(gl.ARRAY_BUFFER, geo.nrm, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(1);
  gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);

  const ib = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, ib);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(instData), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(2);
  gl.vertexAttribPointer(2, 4, gl.FLOAT, false, 0, 0);
  gl.vertexAttribDivisor(2, 1);
  gl.bindVertexArray(null);
  return vao;
}}
const monoVAO = makeMonoVAO();

const skyVAO = gl.createVertexArray();
gl.bindVertexArray(skyVAO);
const sb = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, sb);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
gl.enableVertexAttribArray(0);
gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);

const waterVAO = gl.createVertexArray();
gl.bindVertexArray(waterVAO);
const wb = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, wb);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([
  -160,0,160, 160,0,160, 160,0,-160,
  -160,0,160, 160,0,-160, -160,0,-160
]), gl.STATIC_DRAW);
gl.enableVertexAttribArray(0);
gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);

// --- 1024x1024 Shadow Map FBO ---
const SHADOW_SZ = 1024;
const shadowTex = gl.createTexture();
gl.bindTexture(gl.TEXTURE_2D, shadowTex);
gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, SHADOW_SZ, SHADOW_SZ, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
const shadowFBO = gl.createFramebuffer();
gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFBO);
gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadowTex, 0);
gl.drawBuffers([gl.NONE]);
gl.readBuffer(gl.NONE);
gl.bindFramebuffer(gl.FRAMEBUFFER, null);

function invertMat4(m) {{
  const inv = new Float32Array(16);
  inv[0] = m[5]*m[10]*m[15]-m[5]*m[11]*m[14]-m[9]*m[6]*m[15]+m[9]*m[7]*m[14]+m[13]*m[6]*m[11]-m[13]*m[7]*m[10];
  inv[4] = -m[4]*m[10]*m[15]+m[4]*m[11]*m[14]+m[8]*m[6]*m[15]-m[8]*m[7]*m[14]-m[12]*m[6]*m[11]+m[12]*m[7]*m[10];
  inv[8] = m[4]*m[9]*m[15]-m[4]*m[11]*m[13]-m[8]*m[5]*m[15]+m[8]*m[7]*m[13]+m[12]*m[5]*m[11]-m[12]*m[7]*m[9];
  inv[12] = -m[4]*m[9]*m[14]+m[4]*m[10]*m[13]+m[8]*m[5]*m[14]-m[8]*m[6]*m[13]-m[12]*m[5]*m[10]+m[12]*m[6]*m[9];
  inv[1] = -m[1]*m[10]*m[15]+m[1]*m[11]*m[14]+m[9]*m[2]*m[15]-m[9]*m[3]*m[14]-m[13]*m[2]*m[11]+m[13]*m[3]*m[10];
  inv[5] = m[0]*m[10]*m[15]-m[0]*m[11]*m[14]-m[8]*m[2]*m[15]+m[8]*m[3]*m[14]+m[12]*m[2]*m[11]-m[12]*m[3]*m[10];
  inv[9] = -m[0]*m[9]*m[15]+m[0]*m[11]*m[13]+m[8]*m[1]*m[15]-m[8]*m[3]*m[13]-m[12]*m[1]*m[11]+m[12]*m[3]*m[9];
  inv[13] = m[0]*m[9]*m[14]-m[0]*m[10]*m[13]-m[8]*m[1]*m[14]+m[8]*m[2]*m[13]+m[12]*m[1]*m[10]-m[12]*m[2]*m[9];
  inv[2] = m[1]*m[6]*m[15]-m[1]*m[7]*m[14]-m[5]*m[2]*m[15]+m[5]*m[3]*m[14]+m[13]*m[2]*m[7]-m[13]*m[3]*m[6];
  inv[6] = -m[0]*m[6]*m[15]+m[0]*m[7]*m[14]+m[4]*m[2]*m[15]-m[4]*m[3]*m[14]-m[12]*m[2]*m[7]+m[12]*m[3]*m[6];
  inv[10] = m[0]*m[5]*m[15]-m[0]*m[7]*m[13]-m[4]*m[1]*m[15]+m[4]*m[3]*m[13]+m[12]*m[1]*m[7]-m[12]*m[3]*m[5];
  inv[14] = -m[0]*m[5]*m[14]+m[0]*m[6]*m[13]+m[4]*m[1]*m[14]-m[4]*m[2]*m[13]-m[12]*m[1]*m[6]+m[12]*m[2]*m[5];
  inv[3] = -m[1]*m[6]*m[11]+m[1]*m[7]*m[10]+m[5]*m[2]*m[11]-m[5]*m[3]*m[10]-m[9]*m[2]*m[7]+m[9]*m[3]*m[6];
  inv[7] = m[0]*m[6]*m[11]-m[0]*m[7]*m[10]-m[4]*m[2]*m[11]+m[4]*m[3]*m[10]+m[8]*m[2]*m[7]-m[8]*m[3]*m[6];
  inv[11] = -m[0]*m[5]*m[11]+m[0]*m[7]*m[9]+m[4]*m[1]*m[11]-m[4]*m[3]*m[9]-m[8]*m[1]*m[7]+m[8]*m[3]*m[5];
  inv[15] = m[0]*m[5]*m[10]-m[0]*m[6]*m[9]-m[4]*m[1]*m[10]+m[4]*m[2]*m[9]+m[8]*m[1]*m[6]-m[8]*m[2]*m[5];
  let det = m[0]*inv[0] + m[1]*inv[4] + m[2]*inv[8] + m[3]*inv[12];
  if (!det) return inv;
  det = 1 / det;
  for (let i = 0; i < 16; i++) inv[i] *= det;
  return inv;
}}

function renderScene(cfg) {{
  const lightEye = [cfg.sunDir[0]*45, cfg.sunDir[1]*45, cfg.sunDir[2]*45];
  const lightVP = mat4Mul(ortho(-26, 26, -18, 22, 5, 110), lookAt(lightEye, [0, 2, 0]));

  // Pass 1: Shadow map
  gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFBO);
  gl.viewport(0, 0, SHADOW_SZ, SHADOW_SZ);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  gl.disable(gl.BLEND);
  gl.useProgram(shadowProg);
  gl.uniformMatrix4fv(gl.getUniformLocation(shadowProg, 'uLightVP'), false, lightVP);
  gl.uniform1f(gl.getUniformLocation(shadowProg, 'uScaleY'), cfg.scaleY * (cfg.rise ?? 1.0));
  gl.uniform1f(gl.getUniformLocation(shadowProg, 'uWavePhase'), cfg.wavePhase ?? -1.0);
  gl.bindVertexArray(monoVAO);
  gl.drawArraysInstanced(gl.TRIANGLES, 0, geo.count, INST_COUNT);

  // Pass 2: Main 3D render
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(0, 0, W, H);
  gl.clearColor(0,0,0,1);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

  const proj = perspective(cfg.fov * Math.PI / 180, W / H, 0.25, 220);
  const view = lookAt(cfg.eye, cfg.target);
  const vp = mat4Mul(proj, view);
  const invVP = invertMat4(vp);

  // 2a: Sky dome
  gl.disable(gl.DEPTH_TEST);
  gl.depthMask(false);
  gl.useProgram(skyProg);
  gl.uniformMatrix4fv(gl.getUniformLocation(skyProg, 'uInvVP'), false, invVP);
  gl.uniform3fv(gl.getUniformLocation(skyProg, 'uCamPos'), cfg.eye);
  gl.uniform3fv(gl.getUniformLocation(skyProg, 'uSunDir'), cfg.sunDir);
  gl.uniform3fv(gl.getUniformLocation(skyProg, 'uSunCol'), cfg.sunCol);
  gl.uniform3fv(gl.getUniformLocation(skyProg, 'uSkyTop'), cfg.skyTop);
  gl.uniform3fv(gl.getUniformLocation(skyProg, 'uSkyHor'), cfg.skyHor);
  gl.uniform1f(gl.getUniformLocation(skyProg, 'uShafts'), cfg.shafts ?? 1.0);
  gl.bindVertexArray(skyVAO);
  gl.drawArrays(gl.TRIANGLES, 0, 6);

  // Helper to set monolith uniforms
  const bindMono = (isRefl) => {{
    gl.useProgram(monoProg);
    gl.uniformMatrix4fv(gl.getUniformLocation(monoProg, 'uVP'), false, vp);
    gl.uniformMatrix4fv(gl.getUniformLocation(monoProg, 'uLightVP'), false, lightVP);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uScaleY'), cfg.scaleY);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uFlipY'), isRefl ? -1.0 : 1.0);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uRise'), cfg.rise ?? 1.0);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uWavePhase'), cfg.wavePhase ?? -1.0);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uCamPos'), cfg.eye);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uSunDir'), cfg.sunDir);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uSunCol'), cfg.sunCol);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uSkyTop'), cfg.skyTop);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uSkyHor'), cfg.skyHor);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uBaseCol'), cfg.baseCol);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uPeakCol'), cfg.peakCol);
    gl.uniform3fv(gl.getUniformLocation(monoProg, 'uFogCol'), cfg.fogCol);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uFogDens'), cfg.fogDens);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uRough'), cfg.rough);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uMetal'), cfg.metal);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uGlowEmissive'), cfg.glow ?? 0.0);
    gl.uniform1f(gl.getUniformLocation(monoProg, 'uIsRefl'), isRefl ? 1.0 : 0.0);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, shadowTex);
    gl.uniform1i(gl.getUniformLocation(monoProg, 'uShadowMap'), 0);
    gl.bindVertexArray(monoVAO);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, geo.count, INST_COUNT);
  }};

  gl.enable(gl.DEPTH_TEST);
  gl.depthMask(true);
  // 2b: Inverted planar mirror reflection towers beneath y=0
  if (cfg.waterAlpha < 0.99) {{
    bindMono(true);
  }}
  // 2c: Semi-transparent wet plaza water surface receiving crisp real shadows
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.useProgram(waterProg);
  gl.uniformMatrix4fv(gl.getUniformLocation(waterProg, 'uVP'), false, vp);
  gl.uniformMatrix4fv(gl.getUniformLocation(waterProg, 'uLightVP'), false, lightVP);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uCamPos'), cfg.eye);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uSunDir'), cfg.sunDir);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uSunCol'), cfg.sunCol);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uSkyTop'), cfg.skyTop);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uSkyHor'), cfg.skyHor);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uFogCol'), cfg.fogCol);
  gl.uniform1f(gl.getUniformLocation(waterProg, 'uFogDens'), cfg.fogDens);
  gl.uniform3fv(gl.getUniformLocation(waterProg, 'uFloorCol'), cfg.floorCol);
  gl.uniform1f(gl.getUniformLocation(waterProg, 'uAlpha'), cfg.waterAlpha);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, shadowTex);
  gl.uniform1i(gl.getUniformLocation(waterProg, 'uShadowMap'), 0);
  gl.bindVertexArray(waterVAO);
  gl.drawArrays(gl.TRIANGLES, 0, 6);
  gl.disable(gl.BLEND);

  // 2d: Real 3D monoliths above y=0
  bindMono(false);
  gl.finish();
  ctx.drawImage(glCanvas, 0, 0);
}}

// Swiss / Linear hard geometric mask-edge kinetic text reveal (weighty expo snap, zero cheap fade!)
function drawMaskedSerif(text, yFrac, dark, sub, inP, outP, size=82, ruleWidth=0) {{
  if (!text) return;
  const pIn = easeOutExpo(clamp(inP, 0, 1));
  const pOut = easeInCubic(clamp(outP, 0, 1));
  const vis = pIn * (1 - pOut);
  if (vis <= 0.005) return;

  const cy = H * yFrac;
  const ySlide = (1 - pIn) * (size * 0.95) - pOut * (size * 0.72);

  ctx.save();
  // Razor-sharp horizontal clip mask above & below headline baseline
  ctx.beginPath();
  ctx.rect(0, cy - size * 0.72, W, size * 1.48);
  ctx.clip();
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `400 ${{size}}px ${{SERIF}}`;
  ctx.fillStyle = dark ? '#181a1f' : '#f7f5f0';
  if (!dark) {{
    ctx.shadowColor = 'rgba(0,0,0,0.42)';
    ctx.shadowBlur = 16;
  }}
  ctx.fillText(text, W * 0.5, cy + ySlide);
  ctx.restore();

  // Optional razor-thin expanding architectural hairline rule (Swiss motion signature!)
  if (ruleWidth > 0) {{
    const rw = ruleWidth * easeOutExpo(clamp(inP * 1.15 - 0.12, 0, 1)) * (1 - pOut);
    if (rw > 1) {{
      ctx.save();
      ctx.fillStyle = dark ? 'rgba(24,26,31,0.38)' : 'rgba(247,245,240,0.48)';
      ctx.fillRect((W - rw) * 0.5, cy + size * 0.54, rw, 1.2);
      ctx.restore();
    }}
  }}

  if (sub) {{
    const sIn = easeOutExpo(clamp(inP * 1.25 - 0.22, 0, 1));
    const sy = cy + size * 0.78;
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, sy - 20, W, 42);
    ctx.clip();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = `400 22px ${{SANS}}`;
    ctx.fillStyle = dark ? 'rgba(24,26,31,0.74)' : 'rgba(244,242,236,0.88)';
    if (!dark) {{
      ctx.shadowColor = 'rgba(0,0,0,0.38)';
      ctx.shadowBlur = 10;
    }}
    ctx.fillText(sub, W * 0.5, sy + (1 - sIn) * 28 - pOut * 24);
    ctx.restore();
  }}
}}

// 10.00s tight cinema launch film (120 frames @ 12 fps) — 4 dramatic worlds + Swiss kinetic motion!
function drawShot(fi) {{
  if (fi < 28) {{
    // SHOT 1 (0.00-2.33s): Low Mirror-Water Sunset — real-year towers wave-EMERGE out of glassy black water!
    const p = fi / 28;
    const eye = lerp3([-15.0, 1.45, 13.8], [-7.5, 2.35, 11.4], easeInOutExpo(p));
    const target = lerp3([-2.5, 2.9, -1.0], [-4.2, 3.3, -0.8], easeInOut(p));
    renderScene({{
      eye, target, fov: lerp(42, 38, easeInOut(p)), scaleY: 1.0, rise: 1.0,
      wavePhase: clamp(p * 1.12, 0, 1),
      sunDir: norm([-0.44 + p*0.22, 0.14 + p*0.03, -0.90]),
      sunCol: [2.6, 1.45, 0.62],
      skyTop: [0.018, 0.026, 0.044],
      skyHor: [0.28, 0.18, 0.13],
      baseCol: [0.045, 0.048, 0.055],
      peakCol: [0.18, 0.14, 0.12],
      fogCol: [0.12, 0.095, 0.088],
      fogDens: 0.022,
      rough: 0.28, metal: 0.62,
      floorCol: [0.02, 0.024, 0.03],
      waterAlpha: 0.42,
      shafts: 1.35,
    }});
  }} else if (fi < 52) {{
    // SHOT 2 (2.33-4.33s): HARD CUT to Bright Ivory Travertine Museum Model — fast whip-orbit + sweeping daylight shadows!
    const p = (fi - 28) / 24;
    const ang = lerp(-0.68, 0.42, easeInOutExpo(p));
    const eye = [Math.sin(ang)*22, lerp(19.0, 14.5, easeOutCubic(p)), Math.cos(ang)*20.5];
    const target = [-2.0, 0.2, 0.0];
    const sunAz = lerp(0.85, -0.35, easeInOut(p));
    renderScene({{
      eye, target, fov: 37, scaleY: 0.92, rise: 0.65 + 0.35 * easeOutExpo(Math.min(1, p * 2.2)),
      sunDir: norm([sunAz, 0.32, 0.56]),
      sunCol: [2.25, 2.08, 1.84],
      skyTop: [0.74, 0.78, 0.83],
      skyHor: [0.92, 0.90, 0.86],
      baseCol: [0.80, 0.78, 0.73],
      peakCol: [0.95, 0.92, 0.87],
      fogCol: [0.90, 0.89, 0.86],
      fogDens: 0.015,
      rough: 0.76, metal: 0.03,
      floorCol: [0.72, 0.70, 0.66],
      waterAlpha: 0.96,
      shafts: 0.12,
    }});
    drawMaskedSerif(S.total.toLocaleString('en-US'), 0.092, true, 'contributions in 2026', (fi - 28) / 7, (fi - 47) / 5, 68, 210);
  }} else if (fi < 76) {{
    // SHOT 3 (4.33-6.33s): 4 RHYTHMIC KINETIC WHIP-CUTS (0.5s each!) — Build -> Break -> Fix -> Commit!
    const seg = Math.floor((fi - 52) / 6); // 0, 1, 2, 3
    const lp = ((fi - 52) % 6) / 6;
    const baseCfg = {{
      scaleY: 1.24, rise: 1.0,
      sunCol: [2.85, 1.52, 0.58],
      skyTop: [0.014, 0.019, 0.030],
      skyHor: [0.36, 0.17, 0.085],
      baseCol: [0.056, 0.042, 0.036],
      peakCol: [0.44, 0.25, 0.11],
      fogCol: [0.16, 0.088, 0.056],
      fogDens: 0.025,
      rough: 0.20, metal: 0.86,
      glow: 0.92,
      floorCol: [0.018, 0.015, 0.014],
      waterAlpha: 0.34,
      shafts: 1.45,
    }};
    let eye, target, fov, sunDir, word;
    if (seg === 0) {{
      // Build: sweeping low boulevard view
      eye = lerp3([-14.0, 2.2, 8.8], [-9.2, 2.5, 7.6], easeOutCubic(lp));
      target = [-3.0, 4.2, -0.4]; fov = 46; sunDir = norm([0.55, 0.20, -0.82]); word = 'Build';
    }} else if (seg === 1) {{
      // Break: dramatic steep angled side-strike down the monolithic spine
      eye = lerp3([11.5, 9.8, 7.2], [7.0, 8.2, 5.8], easeOutCubic(lp));
      target = [-4.0, 2.6, 0.0]; fov = 42; sunDir = norm([-0.68, 0.32, -0.66]); word = 'Break';
    }} else if (seg === 2) {{
      // Fix: razor-tight backlit grazing edge past tall towers
      eye = lerp3([2.5, 2.0, 8.4], [-1.5, 2.6, 7.8], easeOutCubic(lp));
      target = [-4.8, 4.4, -0.6]; fov = 44; sunDir = norm([0.22, 0.18, -0.96]); word = 'Fix';
    }} else {{
      // Commit: dynamic rising pull-back bursting out toward horizon!
      eye = lerp3([-6.0, 3.6, 9.8], [-4.0, 4.2, 16.5], easeOutCubic(lp));
      target = [-2.8, 4.0, 0.0]; fov = 40; sunDir = norm([0.62, 0.18, -0.76]); word = 'Commit';
    }}
    renderScene({{ ...baseCfg, eye, target, fov, sunDir }});
    drawMaskedSerif(word, 0.175, false, null, lp * 2.2, lp > 0.72 ? (lp - 0.72) / 0.28 : 0, 78, 130);
  }} else {{
    // SHOT 4 (6.33-10.00s): Serene Deep Indigo Twilight Mirror -> Semoof -> None116 -> waves back into Shot 1!
    const p = (fi - 76) / (TOTAL - 76);
    const loopBack = p > 0.76 ? easeInOutExpo((p - 0.76) / 0.24) : 0.0;
    const eyeWide = lerp3([-3.8, 4.2, 24.5], [-2.6, 3.6, 22.0], Math.min(1, p / 0.76));
    const eye = lerp3(eyeWide, [-15.0, 1.45, 13.8], loopBack);
    const targetWide = [-2.5, 4.4, 0.0];
    const target = lerp3(targetWide, [-2.5, 2.9, -1.0], loopBack);
    const sunDir = norm(lerp3([0.88, 0.04, -0.47], [-0.44, 0.14, -0.90], loopBack));
    const skyTop = lerp3([0.006, 0.011, 0.022], [0.018, 0.026, 0.044], loopBack);
    const skyHor = lerp3([0.065, 0.115, 0.180], [0.28, 0.18, 0.13], loopBack);
    const sunCol = lerp3([0.62, 0.88, 1.18], [2.6, 1.45, 0.62], loopBack);
    const fogCol = lerp3([0.048, 0.085, 0.130], [0.12, 0.095, 0.088], loopBack);
    const sinkRise = lerp(1.0, 0.06, loopBack);

    renderScene({{
      eye, target, fov: lerp(38, 42, loopBack), scaleY: 1.0, rise: sinkRise,
      sunDir, sunCol, skyTop, skyHor, fogCol,
      baseCol: lerp3([0.032, 0.048, 0.066], [0.045, 0.048, 0.055], loopBack),
      peakCol: lerp3([0.16, 0.23, 0.31], [0.18, 0.14, 0.12], loopBack),
      fogDens: lerp(0.020, 0.022, loopBack),
      rough: lerp(0.28, 0.28, loopBack),
      metal: lerp(0.62, 0.62, loopBack),
      floorCol: [0.012, 0.018, 0.026],
      waterAlpha: 0.36,
      shafts: lerp(0.35, 1.35, loopBack),
    }});

    if (fi < 93) {{
      drawMaskedSerif('Semoof', 0.155, false, null, (fi - 76) / 6, (fi - 89) / 4, 82, 140);
    }} else {{
      drawMaskedSerif(
        S.login, 0.14, false,
        `${{S.total.toLocaleString('en-US')}} contributions  ·  ${{S.active_days}} days  ·  ${{S.max_streak}}d streak  ·  JS / TS`,
        (fi - 93) / 6, (fi - 108) / 5, 82, 260
      );
    }}
  }}
}}

// 12-panel showcase spanning ALL 4 distinct worlds + 4 canyon whip-cuts + kinetic masks + loop return!
const SHEET_FRAMES = [6, 18, 34, 46, 54, 60, 66, 72, 82, 99, 112, 119];

(async () => {{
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
        kf = [6, 18, 34, 46, 54, 60, 66, 72, 82, 99, 112, 119]
        inputs = []
        for idx in kf:
            inputs.extend(["-i", str(frames_dir / f"frame_{idx:03d}.png")])
        sheet = WORK_DIR / "monument_12.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v][3:v]hstack=4[r1];"
                "[4:v][5:v][6:v][7:v]hstack=4[r2];"
                "[8:v][9:v][10:v][11:v]hstack=4[r3];"
                "[r1][r2][r3]vstack=3,scale=1920:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved {sheet}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "opus.gif"
    presets = [
        (640, 360, 10, 128, 4),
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
        print(f"Encoded {w}x{h} @{fps_out}fps {max_colors}c bayer={bayer} -> {mb:.2f} MiB", flush=True)
        if mb < 4.92:
            break


if __name__ == "__main__":
    main()
