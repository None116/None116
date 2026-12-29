#!/usr/bin/env python3
"""Render a single seamless looping 8.0s motion-design film (assets/semoof.gif)
that morphs:
  Act I   (0.00-0.22): Real raymarched Gargantua black hole + shockwave shatter
  Act II  (0.21-0.42): 1,600 particles magnetize into SEMOOF + gold light sweep
  Act III (0.42-0.67): Odometer count-up (2,674) + cascading real 53x7 heatmap
  Act IV  (0.67-0.88): Morph into real language laser bars (26.9 MB / 15 repos)
  Act V   (0.87-1.00): Gravitational spiral vortex collapses back to frame 0

Usage:
  python scripts/render_reel.py --keyframes   # fast 6-frame contact sheet check
  python scripts/render_reel.py               # full 128-frame seamless GIF
"""

from __future__ import annotations

import argparse
import base64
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
BH_FRAMES_DIR = ROOT.parent / "singularity_build" / "frames"
WORK_DIR = ROOT.parent / "reel_build"

OUT_W = 688
OUT_H = 387
RENDER_W = 960
RENDER_H = 540
FPS = 16
TOTAL_FRAMES = 128  # 8.00s crisp seamless loop

KEYFRAMES = [8, 26, 42, 72, 102, 120]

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


def load_stats_payload() -> dict:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    c = s["contributions"]
    r = s["repos"]
    raw_langs = list(s["languages_bytes"].items())
    tot_bytes = max(1, sum(v for _, v in raw_langs))
    top_langs = []
    for name, b in raw_langs[:7]:
        top_langs.append({
            "name": name,
            "bytes": b,
            "pct": round(b / tot_bytes * 100.0, 1),
            "label": f"{b/1_000_000:.1f} MB" if b >= 1_000_000 else f"{b/1_000:.0f} KB",
        })
    return {
        "total": c["total"],
        "private_restricted": c["private_restricted"],
        "active_days": c["active_days"],
        "max_streak": c["max_streak"],
        "best_day": c["best_day"],
        "repos_total": r["total"],
        "repos_private": r["private"],
        "repos_public": r["public"],
        "weeks": c["weeks"][-53:],
        "langs": top_langs,
        "total_mb": round(tot_bytes / 1_000_000.0, 1),
    }


def build_html(stats: dict, bh_count: int, frame_indices: list[int]) -> str:
    stats_js = json.dumps(stats)
    indices_js = json.dumps(frame_indices)

    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:#0d1117;overflow:hidden;}}</style></head>
<body>
<canvas id="c" width="{RENDER_W}" height="{RENDER_H}"></canvas>
<script>
const W = {RENDER_W};
const H = {RENDER_H};
const CX = W * 0.5;
const CY = H * 0.5;
const TOTAL = {TOTAL_FRAMES};
const INDICES = {indices_js};
const BH_COUNT = {bh_count};
const STATS = {stats_js};

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

// Deterministic PRNG (Mulberry32)
function mulberry32(seed) {{
  let a = seed >>> 0;
  return function() {{
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  }};
}}
const rng = mulberry32(1162026);

// Easing helpers
const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const norm = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const easeOutExpo = t => t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
const easeInExpo = t => t === 0 ? 0 : Math.pow(2, 10 * t - 10);
const easeInOutCubic = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const easeOutCubic = t => 1 - Math.pow(1 - t, 3);
const easeInCubic = t => t * t * t;
const easeOutBack = t => {{
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}};

// Fonts & Colors (refined Interstellar obsidian-gold-ice palette)
const BG = '#0d1117';
const SANS = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";
const SERIF = "Georgia, 'Times New Roman', serif";
const MONO = "'Cascadia Mono', 'Consolas', 'Courier New', monospace";

const LANG_COLS = [
  '#f5f2eb', // JavaScript — incandescent ivory
  '#8fb8ff', // TypeScript — electric sky-ice
  '#bfa6e8', // CSS — pale lavender
  '#7ad6b5', // Shell — mineral mint
  '#ffb074', // HTML — warm copper
  '#78a6cc', // Python — slate blue
  '#7c8594', // PLpgSQL — ash
];

// Pre-build background ambient dust stars
const STARS = Array.from({{ length: 120 }}, () => ({{
  x: rng() * W,
  y: rng() * H,
  r: 0.5 + rng() * 1.35,
  a: 0.14 + rng() * 0.45,
  sp: 1 + Math.floor(rng() * 3),
  ph: rng() * Math.PI * 2,
  col: rng() > 0.45 ? '210,226,255' : '255,220,175',
}}));

// Sample crisp SEMOOF glyph pixels for particle morphing!
function sampleTextPoints(text, fontSize, count) {{
  const off = document.createElement('canvas');
  off.width = W; off.height = H;
  const octx = off.getContext('2d');
  octx.fillStyle = '#000'; octx.fillRect(0, 0, W, H);
  octx.fillStyle = '#fff';
  octx.font = `300 ${{fontSize}}px ${{SANS}}`;
  octx.textAlign = 'center';
  octx.textBaseline = 'middle';
  // Draw with generous tracking manually for flawless centering
  const tracking = 28;
  const chars = text.split('');
  const widths = chars.map(ch => octx.measureText(ch).width);
  const totalW = widths.reduce((a, b) => a + b, 0) + tracking * (chars.length - 1);
  let x = CX - totalW / 2;
  for (let i = 0; i < chars.length; i++) {{
    octx.fillText(chars[i], x + widths[i] / 2, CY - 14);
    x += widths[i] + tracking;
  }}
  const data = octx.getImageData(0, 0, W, H).data;
  const hits = [];
  const step = 3;
  for (let y = 0; y < H; y += step) {{
    for (let x2 = 0; x2 < W; x2 += step) {{
      if (data[(y * W + x2) * 4] > 140) hits.push([x2, y]);
    }}
  }}
  // Shuffle & pick count
  for (let i = hits.length - 1; i > 0; i--) {{
    const j = Math.floor(rng() * (i + 1));
    [hits[i], hits[j]] = [hits[j], hits[i]];
  }}
  const out = [];
  for (let i = 0; i < count; i++) {{
    const p = hits[i % hits.length];
    out.push([p[0] + (rng() - 0.5) * 1.6, p[1] + (rng() - 0.5) * 1.6]);
  }}
  return out;
}}

// Build heatmap cell positions (53 x 7 real commit matrix)
const N_WEEKS = STATS.weeks.length;
let MAX_DAY = 1;
for (const wk of STATS.weeks) for (const [, cnt] of wk) if (cnt > MAX_DAY) MAX_DAY = cnt;

const HM_CELL = 11.4;
const HM_GAP = 3.2;
const HM_STEP = HM_CELL + HM_GAP;
const HM_W = N_WEEKS * HM_STEP - HM_GAP;
const HM_X0 = CX - HM_W / 2;
const HM_Y0 = 262;

const ACTIVE_CELLS = [];
for (let wi = 0; wi < N_WEEKS; wi++) {{
  for (let di = 0; di < STATS.weeks[wi].length; di++) {{
    const [dt, cnt] = STATS.weeks[wi][di];
    if (cnt > 0) {{
      ACTIVE_CELLS.push({{
        wi, di, dt, cnt,
        x: HM_X0 + wi * HM_STEP + HM_CELL / 2,
        y: HM_Y0 + di * HM_STEP + HM_CELL / 2,
        lvl: Math.pow(cnt / MAX_DAY, 0.55),
      }});
    }}
  }}
}}

function heatColor(lvl) {{
  if (lvl <= 0.001) return '#151b24';
  if (lvl < 0.25) return '#3b2b1d';
  if (lvl < 0.48) return '#8f5222';
  if (lvl < 0.72) return '#f0a64b';
  return '#fff5e0';
}}

// Build language bar anchor positions (optically centered across W=960)
const BAR_X0 = 232;
const BAR_W = 496;
const BAR_Y0 = 152;
const BAR_STEP = 44;

// Build master particle cloud (1,500 particles morphing across every act!)
const N_PART = 1500;
const TEXT_PTS = sampleTextPoints('SEMOOF', 102, N_PART);

const PARTICLES = Array.from({{ length: N_PART }}, (_, i) => {{
  const ang = rng() * Math.PI * 2;
  const rad = 60 + Math.pow(rng(), 0.7) * 260;
  // Explosion ring scatter
  const exAng = ang + (rng() - 0.5) * 0.4;
  const exRad = 150 + rng() * 380;
  // Map to a real active heatmap cell or subtle grid scatter
  const cell = ACTIVE_CELLS[i % ACTIVE_CELLS.length];
  // Map to a real language bar
  const li = i % STATS.langs.length;
  const lpct = STATS.langs[li].pct / 43.7;
  const barX = BAR_X0 + rng() * Math.max(18, lpct * BAR_W);
  const barY = BAR_Y0 + li * BAR_STEP + (rng() - 0.5) * 9;
  const warm = rng();
  return {{
    // Act I shatter origin (ring around black hole)
    ox: CX + Math.cos(ang) * rad * 1.35,
    oy: CY + Math.sin(ang) * rad * 0.55,
    ex: CX + Math.cos(exAng) * exRad * 1.15,
    ey: CY + Math.sin(exAng) * exRad * 0.72,
    // Act II SEMOOF glyph target
    tx: TEXT_PTS[i][0],
    ty: TEXT_PTS[i][1],
    // Act III-A heatmap target
    hx: cell.x,
    hy: cell.y,
    hlvl: cell.lvl,
    // Act III-B language bar target
    bx: barX,
    by: barY,
    bcol: LANG_COLS[li],
    // Visual traits
    r: 1.0 + rng() * 1.9,
    gold: warm > 0.32,
    delay: rng() * 0.08,
    ang0: ang,
    spinDir: rng() > 0.5 ? 1 : -1,
    swirlR: 50 + rng() * 260,
  }};
}});

// Preload all cached WebGL black hole PNG frames
const BH_IMGS = [];
async function preloadBH() {{
  const needed = new Set();
  for (const fi of INDICES) {{
    const t = fi / TOTAL;
    if (t <= 0.27 || t >= 0.89) {{
      needed.add(fi % BH_COUNT);
    }}
  }}
  // Map smoothly through frame 0..55 across Act I & V
  for (let k = 0; k < BH_COUNT; k++) needed.add(k);
  const jobs = [...needed].map(k => new Promise((res, rej) => {{
    const img = new Image();
    img.onload = () => {{ BH_IMGS[k] = img; res(); }};
    img.onerror = rej;
    img.src = '/bh/' + String(k).padStart(3, '0') + '.png';
  }}));
  await Promise.all(jobs);
}}

function drawTrackedText(text, cx, y, tracking, font, fill, alpha=1) {{
  if (alpha <= 0.005) return;
  ctx.save();
  ctx.globalAlpha = clamp(alpha);
  ctx.font = font;
  ctx.fillStyle = fill;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const chars = text.split('');
  const widths = chars.map(ch => ctx.measureText(ch).width);
  const totalW = widths.reduce((a, b) => a + b, 0) + tracking * (chars.length - 1);
  let x = cx - totalW / 2;
  for (let i = 0; i < chars.length; i++) {{
    ctx.fillText(chars[i], x + widths[i] / 2, y);
    x += widths[i] + tracking;
  }}
  ctx.restore();
}}

function drawAmbientStars(t, brightness=1) {{
  for (const s of STARS) {{
    const tw = 0.65 + 0.35 * Math.sin(t * Math.PI * 2 * s.sp + s.ph);
    ctx.fillStyle = `rgba(${{s.col}},${{(s.a * tw * brightness).toFixed(3)}})`;
    ctx.beginPath();
    ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
    ctx.fill();
  }}
}}

function drawSoftGlow(x, y, r, colorRgba, alpha=1) {{
  if (alpha <= 0.005) return;
  ctx.save();
  ctx.globalAlpha = clamp(alpha);
  const g = ctx.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, colorRgba);
  g.addColorStop(1, 'rgba(13,17,23,0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1)

  // Clear seamless GitHub Dark
  ctx.globalCompositeOperation = 'source-over';
  ctx.globalAlpha = 1;
  ctx.fillStyle = BG;
  ctx.fillRect(0, 0, W, H);

  // Subtle ambient starfield visible behind acts II-IV
  const starVis = (t > 0.17 && t < 0.94)
    ? Math.sin(norm(t, 0.17, 0.94) * Math.PI) * 0.9 + 0.15
    : 0.18;
  drawAmbientStars(t, starVis);

  // ------------------------------------------------------------------
  // ACT I (0.00 - 0.24) & ACT V (0.91 - 1.00): REAL WEBGL BLACK HOLE
  // ------------------------------------------------------------------
  if (t < 0.25) {{
    const bhIdx = Math.floor((t / 0.25) * 44) % BH_COUNT;
    const img = BH_IMGS[bhIdx] || BH_IMGS[0];
    const p = norm(t, 0.0, 0.24);
    const zoom = 1.0 + easeInCubic(p) * 0.18;
    const fade = 1.0 - easeInCubic(norm(t, 0.18, 0.245));
    if (fade > 0.01) {{
      ctx.save();
      ctx.globalAlpha = fade;
      const dw = W * 1.04 * zoom;
      const dh = (dw * img.height) / img.width;
      ctx.drawImage(img, CX - dw / 2, CY - dh / 2, dw, dh);
      ctx.restore();
    }}

    // Subtle whisper floating over the quiet bottom edge of the black hole
    const capA = (1 - norm(t, 0.14, 0.19)) * norm(t, 0.01, 0.06);
    if (capA > 0.01) {{
      drawTrackedText('NONE116', CX, H - 38, 12, `400 13px ${{MONO}}`, 'rgba(240,235,224,0.72)', capA);
    }}

    // Shockwave ignition ring shattering the black hole at t = 0.16..0.24
    if (t > 0.155) {{
      const sp = norm(t, 0.155, 0.245);
      const sr = easeOutExpo(sp) * 520;
      const sa = (1 - sp) * 0.95;
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.strokeStyle = `rgba(255,216,154,${{sa.toFixed(3)}})`;
      ctx.lineWidth = Math.max(0.8, (1 - sp) * 14);
      ctx.beginPath();
      ctx.ellipse(CX, CY, sr, sr * 0.62, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();

      // Core supernova white-gold flash peaking right at t=0.205
      const flash = Math.exp(-Math.pow((t - 0.205) / 0.022, 2));
      drawSoftGlow(CX, CY, 340, 'rgba(255,232,190,0.85)', flash * 0.85);
    }}
  }}

  if (t >= 0.90) {{
    // Seamless wrap back into spinning WebGL black hole frames 44..55 -> 0
    const p = norm(t, 0.915, 1.0);
    const bhIdx = (44 + Math.floor(p * 12)) % BH_COUNT;
    const img = BH_IMGS[bhIdx] || BH_IMGS[0];
    const fade = easeOutCubic(norm(t, 0.92, 0.99));
    const zoom = lerp(1.18, 1.0, easeOutExpo(p));
    if (fade > 0.01) {{
      ctx.save();
      ctx.globalAlpha = fade;
      const dw = W * 1.04 * zoom;
      const dh = (dw * img.height) / img.width;
      ctx.drawImage(img, CX - dw / 2, CY - dh / 2, dw, dh);
      ctx.restore();
    }}
    const flash = Math.exp(-Math.pow((t - 0.93) / 0.022, 2));
    drawSoftGlow(CX, CY, 320, 'rgba(255,224,175,0.85)', flash * 0.78);
  }}

  // ------------------------------------------------------------------
  // MASTER MORPHING PARTICLE CLOUD (connects ALL 4 ACTS seamlessly!)
  // ------------------------------------------------------------------
  if (t >= 0.175 && t <= 0.955) {{
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';

    for (let i = 0; i < N_PART; i++) {{
      const p = PARTICLES[i];
      let x, y, col, a = 1, rad = p.r;

      if (t < 0.255) {{
        // Burst outward from black hole shadow
        const q = easeOutExpo(norm(t, 0.18 + p.delay * 0.25, 0.255));
        x = lerp(p.ox, p.ex, q);
        y = lerp(p.oy, p.ey, q);
        a = norm(t, 0.175, 0.21) * 0.92;
        col = p.gold ? '255,214,150' : '180,210,255';
        rad = p.r * (1.25 - q * 0.25);
      }} else if (t < 0.415) {{
        // Magnetize & settle into SEMOOF glyphs — crisp vector text takes the stage!
        const q = easeInOutCubic(norm(t, 0.235 + p.delay * 0.45, 0.33));
        const holdWave = Math.sin(t * 28 + i * 0.3) * 0.5 * (1 - q);
        x = lerp(p.ex, p.tx, q) + holdWave;
        y = lerp(p.ey, p.ty, q);
        a = lerp(0.82, 0.14, norm(t, 0.30, 0.345));
        col = p.gold ? '255,222,168' : '212,226,255';
      }} else if (t < 0.475) {{
        // Explode SEMOOF into horizontal light stream -> land on real 53x7 heatmap!
        const q = easeInOutCubic(norm(t, 0.405 + p.delay * 0.3, 0.475));
        const arc = Math.sin(q * Math.PI) * 52 * p.spinDir;
        x = lerp(p.tx, p.hx, q);
        y = lerp(p.ty, p.hy, q) + arc * 0.35;
        a = lerp(0.75, 0.85, q);
        col = p.hlvl > 0.7 ? '255,245,220' : '255,190,108';
      }} else if (t < 0.655) {{
        // Settle cleanly into glowing heatmap embers (fade underneath crisp cells)
        x = p.hx;
        y = p.hy;
        a = (1 - norm(t, 0.475, 0.515)) * 0.65;
        col = '255,212,148';
      }} else if (t < 0.725) {{
        // Morph heatmap squares -> sweep across into horizontal language laser bars!
        const q = easeInOutCubic(norm(t, 0.655 + p.delay * 0.25, 0.725));
        const swirl = Math.sin(q * Math.PI) * 34 * p.spinDir;
        x = lerp(p.hx, p.bx, q);
        y = lerp(p.hy, p.by, q) + swirl;
        a = Math.sin(q * Math.PI) * 0.85 + 0.12;
        col = p.gold ? '255,215,150' : '155,196,255';
      }} else if (t < 0.86) {{
        // Subtle ambient shimmer dust orbiting language bars
        x = p.bx + Math.sin(t * 20 + i) * 3;
        y = p.by + Math.cos(t * 16 + i) * 1.5;
        a = 0.08;
        col = '255,222,175';
      }} else {{
        // ACT V: True circular galactic vortex spiral centered on (CX, CY)
        const q = easeInCubic(norm(t, 0.855 + p.delay * 0.24, 0.945));
        const baseA = Math.atan2(p.by - CY, p.bx - CX);
        const spiralA = baseA + q * Math.PI * 2.2 * p.spinDir;
        const startR = Math.hypot(p.bx - CX, p.by - CY);
        const dist = startR * Math.pow(Math.max(0.0, 1 - q), 0.72);
        x = CX + Math.cos(spiralA) * dist;
        y = CY + Math.sin(spiralA) * dist;
        const centerFade = clamp((dist - 18) / 88, 0, 1);
        a = (1 - norm(t, 0.93, 0.955)) * (0.24 + 0.42 * Math.sin(q * Math.PI)) * centerFade;
        col = p.gold ? '255,200,124' : '155,198,255';
        rad = p.r * (0.85 + 0.35 * (1 - q));
      }}

      if (a > 0.015) {{
        ctx.fillStyle = `rgba(${{col}},${{a.toFixed(3)}})`;
        ctx.beginPath();
        ctx.arc(x, y, rad, 0, Math.PI * 2);
        ctx.fill();
      }}
    }}
    ctx.restore();
  }}

  // ------------------------------------------------------------------
  // ACT II (0.28 - 0.425): CRISP SEMOOF TITLE + GOLDEN LIGHT SWEEP
  // ------------------------------------------------------------------
  if (t >= 0.285 && t <= 0.43) {{
    const inA = easeOutExpo(norm(t, 0.285, 0.345));
    const outA = 1 - easeInCubic(norm(t, 0.388, 0.425));
    const a = inA * outA;

    drawSoftGlow(CX, CY - 14, 300, 'rgba(255,212,148,0.16)', a);

    // Metallic gradient sweep across crisp vector SEMOOF
    const sweepPos = lerp(-0.5, 1.5, norm(t, 0.295, 0.395));
    const grad = ctx.createLinearGradient(CX - 340, 0, CX + 340, 0);
    grad.addColorStop(0, '#c8ccd6');
    grad.addColorStop(clamp(sweepPos - 0.14), '#f5f2eb');
    grad.addColorStop(clamp(sweepPos), '#ffd28c');
    grad.addColorStop(clamp(sweepPos + 0.14), '#f5f2eb');
    grad.addColorStop(1, '#b8c0ce');

    drawTrackedText('SEMOOF', CX, CY - 14, 28, `300 102px ${{SANS}}`, grad, a);

    // Horizon line expanding cleanly from center amber dot
    const lineW = easeOutExpo(norm(t, 0.305, 0.365)) * 270;
    ctx.save();
    ctx.globalAlpha = a;
    const lg = ctx.createLinearGradient(CX - lineW, 0, CX + lineW, 0);
    lg.addColorStop(0, 'rgba(255,213,153,0)');
    lg.addColorStop(0.5, 'rgba(255,213,153,0.95)');
    lg.addColorStop(1, 'rgba(255,213,153,0)');
    ctx.strokeStyle = lg;
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.moveTo(CX - lineW, CY + 48);
    ctx.lineTo(CX + lineW, CY + 48);
    ctx.stroke();

    ctx.fillStyle = '#ffe6bd';
    ctx.beginPath();
    ctx.arc(CX, CY + 48, 2.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    const subA = easeOutCubic(norm(t, 0.32, 0.365)) * outA;
    ctx.save();
    ctx.globalAlpha = subA;
    ctx.font = `italic 18px ${{SERIF}}`;
    ctx.fillStyle = '#a8b0be';
    ctx.textAlign = 'center';
    ctx.fillText('I break things, fix them, then commit.', CX, CY + 82);
    ctx.restore();
  }}

  // ------------------------------------------------------------------
  // ACT III-A (0.455 - 0.675): ODOMETER STATS + CASCADING REAL HEATMAP
  // ------------------------------------------------------------------
  if (t >= 0.455 && t <= 0.68) {{
    const inA = easeOutExpo(norm(t, 0.455, 0.505));
    const outA = 1 - easeInCubic(norm(t, 0.642, 0.68));
    const a = inA * outA;

    drawSoftGlow(CX, 165, 360, 'rgba(255,198,120,0.10)', a);

    // Label top left
    ctx.save();
    ctx.globalAlpha = a;
    drawTrackedText('NONE116  /  ACTIVITY', CX, 76, 3.2, `500 11.5px ${{MONO}}`, '#7d8594', a);

    // Big rolling odometer counter: 0 -> 2,674 (holds crisp final value for ~1.2s!)
    const cntP = easeOutExpo(norm(t, 0.465, 0.545));
    const curVal = Math.round(STATS.total * cntP);
    ctx.font = `300 76px ${{SANS}}`;
    ctx.fillStyle = '#f5f2eb';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(curVal.toLocaleString('en-US'), CX - 135, 146);

    ctx.font = `500 12px ${{MONO}}`;
    ctx.fillStyle = '#ffb866';
    ctx.fillText('CONTRIBUTIONS · 12M', CX - 135, 196);

    // Vertical hairline divider
    ctx.strokeStyle = 'rgba(255,255,255,0.12)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(CX + 26, 114);
    ctx.lineTo(CX + 26, 196);
    ctx.stroke();

    // 3 quiet rolling sub-metrics (zero boxes, zero clutter!)
    const metrics = [
      [Math.round(STATS.active_days * cntP), 'ACTIVE DAYS', CX + 110],
      [Math.round(STATS.max_streak * cntP) + 'd', 'MAX STREAK', CX + 228],
      [Math.round(STATS.repos_total * cntP), `${{STATS.repos_private}} PRIVATE`, CX + 340],
    ];
    for (const [val, lbl, mx] of metrics) {{
      ctx.font = `300 34px ${{SANS}}`;
      ctx.fillStyle = '#eef0f4';
      ctx.fillText(String(val), mx, 144);
      ctx.font = `500 10.2px ${{MONO}}`;
      ctx.fillStyle = '#828a99';
      ctx.fillText(lbl, mx, 174);
    }}

    // Real 53x7 cascading glowing contribution heatmap
    const waveX = lerp(-0.18, 1.25, norm(t, 0.468, 0.605));
    for (let wi = 0; wi < N_WEEKS; wi++) {{
      const wu = wi / Math.max(1, N_WEEKS - 1);
      const colReveal = clamp((waveX - wu) / 0.14, 0, 1);
      if (colReveal <= 0.01) continue;
      for (let di = 0; di < STATS.weeks[wi].length; di++) {{
        const [, cnt] = STATS.weeks[wi][di];
        const lvl = cnt > 0 ? Math.pow(cnt / MAX_DAY, 0.55) : 0;
        const cxCell = HM_X0 + wi * HM_STEP;
        const cyCell = HM_Y0 + di * HM_STEP;
        const sc = easeOutBack(clamp(colReveal * 1.15, 0, 1));
        const sz = HM_CELL * (0.45 + 0.55 * sc);
        const ox = (HM_CELL - sz) / 2;

        ctx.globalAlpha = a * colReveal * (cnt > 0 ? 1 : 0.72);
        ctx.fillStyle = heatColor(lvl);
        ctx.beginPath();
        ctx.roundRect(cxCell + ox, cyCell + ox, sz, sz, 2.5);
        ctx.fill();

        // Bright golden crest glow on the hottest days (May peak!)
        if (lvl > 0.65 && colReveal > 0.6) {{
          ctx.save();
          ctx.globalCompositeOperation = 'lighter';
          ctx.globalAlpha = a * 0.28;
          ctx.fillStyle = '#ffd599';
          ctx.beginPath();
          ctx.roundRect(cxCell - 2, cyCell - 2, HM_CELL + 4, HM_CELL + 4, 4);
          ctx.fill();
          ctx.restore();
        }}
      }}
    }}

    // Subtle vertical light scan gliding across the revealed wave front
    if (waveX > 0 && waveX < 1.05) {{
      const sx = HM_X0 + waveX * HM_W;
      const sg = ctx.createLinearGradient(sx - 36, 0, sx + 12, 0);
      sg.addColorStop(0, 'rgba(255,213,153,0)');
      sg.addColorStop(0.75, 'rgba(255,222,168,0.22)');
      sg.addColorStop(1, 'rgba(255,222,168,0)');
      ctx.globalAlpha = a;
      ctx.fillStyle = sg;
      ctx.fillRect(sx - 36, HM_Y0 - 8, 48, 7 * HM_STEP + 10);
    }}

    // Bottom calm timeline caption
    ctx.globalAlpha = a * easeOutCubic(norm(t, 0.52, 0.58));
    ctx.font = `400 11px ${{MONO}}`;
    ctx.fillStyle = '#6c7484';
    ctx.textAlign = 'left';
    ctx.fillText('DEC 2025', HM_X0, HM_Y0 + 7 * HM_STEP + 24);
    ctx.textAlign = 'center';
    ctx.fillStyle = '#e8c49a';
    ctx.fillText(`PEAK · MAY 9 (${{STATS.best_day.count}})`, CX - 56, HM_Y0 + 7 * HM_STEP + 24);
    ctx.textAlign = 'right';
    ctx.fillStyle = '#6c7484';
    ctx.fillText('DEC 2026', HM_X0 + HM_W, HM_Y0 + 7 * HM_STEP + 24);

    ctx.restore();
  }}

  // ------------------------------------------------------------------
  // ACT III-B (0.68 - 0.885): LASER-SWEEPING REAL LANGUAGE SPECTRUM
  // ------------------------------------------------------------------
  if (t >= 0.68 && t <= 0.895) {{
    const inA = easeOutExpo(norm(t, 0.68, 0.725));
    const outA = 1 - easeInCubic(norm(t, 0.848, 0.89));
    const a = inA * outA;

    drawSoftGlow(CX + 80, CY, 340, 'rgba(143,184,255,0.085)', a);

    ctx.save();
    drawTrackedText(
      `CODEBASE  ·  ${{STATS.total_mb.toFixed(1)}} MB  ·  ${{STATS.repos_total}} REPOS`,
      CX, 88, 3.0, `500 11.5px ${{MONO}}`, '#8a94a6', a
    );

    const maxPct = STATS.langs[0].pct;
    for (let i = 0; i < STATS.langs.length; i++) {{
      const lg = STATS.langs[i];
      const stagger = i * 0.014;
      const bp = easeOutExpo(norm(t, 0.695 + stagger, 0.79 + stagger));
      const rowA = a * clamp(norm(t, 0.685 + stagger, 0.72 + stagger));
      if (rowA <= 0.01) continue;

      const y = BAR_Y0 + i * BAR_STEP;
      const col = LANG_COLS[i];
      const fullW = (lg.pct / maxPct) * BAR_W;
      const curW = Math.max(2, fullW * bp);

      ctx.globalAlpha = rowA;
      // Language name left
      ctx.font = `500 15.5px ${{SANS}}`;
      ctx.fillStyle = '#edf0f5';
      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      ctx.fillText(lg.name, BAR_X0 - 22, y);

      // Subtle dark rail track
      ctx.fillStyle = 'rgba(255,255,255,0.055)';
      ctx.beginPath();
      ctx.roundRect(BAR_X0, y - 5, BAR_W, 10, 5);
      ctx.fill();

      // Luminous laser progress bar
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.roundRect(BAR_X0, y - 5, curW, 10, 5);
      ctx.fill();

      // Hot glowing tip at bar leading edge while growing
      if (bp > 0.03 && bp < 0.99) {{
        drawSoftGlow(BAR_X0 + curW, y, 22, 'rgba(255,245,220,0.85)', rowA * 0.85);
      }}

      // Animated percentage & MB right-aligned
      ctx.textAlign = 'left';
      ctx.font = `600 13.5px ${{MONO}}`;
      ctx.fillStyle = '#f5f2eb';
      ctx.fillText(`${{(lg.pct * bp).toFixed(1)}}%`, BAR_X0 + BAR_W + 22, y);

      ctx.font = `400 11.5px ${{MONO}}`;
      ctx.fillStyle = '#6f7787';
      ctx.fillText(lg.label, BAR_X0 + BAR_W + 86, y);
    }}

    // Subtle bottom summary
    ctx.globalAlpha = a * easeOutCubic(norm(t, 0.74, 0.80));
    ctx.textAlign = 'center';
    ctx.font = `italic 15px ${{SERIF}}`;
    ctx.fillStyle = '#8b94a4';
    ctx.fillText('JS + TS account for 83.0% of all code written', CX, H - 52);

    ctx.restore();
  }}
}}

(async () => {{
  await preloadBH();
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


def snap_gif_border(gif_path: Path, target_rgb: tuple[int, int, int] = (13, 17, 23)) -> None:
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
    gct_size = 3 * (1 << ((data[10] & 0x07) + 1))
    replaced = 0
    for i in range(13, 13 + gct_size, 3):
        if tuple(data[i:i + 3]) == old:
            data[i:i + 3] = bytes(target_rgb)
            replaced += 1
    gif_path.write_bytes(data)
    print(f"Snapped {replaced} GCT slot(s): {old} -> {target_rgb}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keyframes", action="store_true")
    args = parser.parse_args()

    bh_files = sorted(BH_FRAMES_DIR.glob("frame_*.png"))
    if not bh_files:
        raise SystemExit(f"No black hole frames found in {BH_FRAMES_DIR}")

    stats = load_stats_payload()
    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    indices = KEYFRAMES if args.keyframes else list(range(TOTAL_FRAMES))
    html = build_html(stats, len(bh_files), indices)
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
            elif self.path.startswith("/bh/"):
                name = os.path.basename(self.path)
                fpath = BH_FRAMES_DIR / f"frame_{name}"
                if fpath.exists():
                    body = fpath.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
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
                if args.keyframes or received % 16 == 0 or received == len(indices):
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
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--user-data-dir={profile_dir}",
            f"--window-size={RENDER_W},{RENDER_H}",
            f"http://127.0.0.1:{port}/index.html",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    t0 = time.time()
    finished = done_evt.wait(timeout=300)
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    httpd.shutdown()

    if not finished:
        raise SystemExit("Timed out waiting for Chrome reel render")
    if errors:
        raise SystemExit(f"Render failed: {errors[0]}")
    print(f"Rendered {received} frame(s) in {time.time() - t0:.1f}s", flush=True)

    if args.keyframes:
        # Build crisp 3x2 contact sheet to inspect every act visually!
        kf_paths = [str(frames_dir / f"frame_{k:03d}.png") for k in KEYFRAMES]
        sheet = WORK_DIR / "keyframes_sheet.png"
        inputs = []
        for p in kf_paths:
            inputs.extend(["-i", p])
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v]hstack=3[r1];[3:v][4:v][5:v]hstack=3[r2];[r1][r2]vstack=2,scale=1620:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved keyframes sheet: {sheet}")
        return

    # Encode full 128-frame seamless looping GIF
    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "semoof.gif"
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
            "-lavfi", f"{vf_scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
            "-loop", "0",
            str(out_gif),
        ],
        check=True,
    )
    snap_gif_border(out_gif, (13, 17, 23))
    mb = out_gif.stat().st_size / (1024 * 1024)
    print(f"Encoded {out_gif} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
