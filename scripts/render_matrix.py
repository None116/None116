#!/usr/bin/env python3
"""Render a crisp, flat, zero-slop hardware motion-design reel (assets/none116.gif).

Aesthetic: Teenage Engineering / Nothing OS / Braun dot-matrix telemetry.
Zero glows, zero particles, zero cosmic clichés, zero dithering noise.
Pure exact geometry on #0d1117, crisp bone-white ink, single #FF4D00 signal LED.

Choreography (7.0s seamless loop, 112 frames @ 16 fps):
  0.00-0.27  Real 53x7 commit LED matrix sweeps in with a mechanical playhead
  0.27-0.46  LED dots physically slide & snap into brutalist dot-matrix SEMOOF
  0.46-0.78  Shutter wipe flips SEMOOF into rolling split-flap stats + flat faders
  0.78-0.91  Hold crisp full telemetry readout with blinking orange cursor
  0.91-1.00  Mechanical shutter collapses back to exact frame-0 dot-matrix grid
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
WORK_DIR = ROOT.parent / "matrix_build"

OUT_W = 800
OUT_H = 400
RENDER_W = 1200   # 1.5x crisp supersampling for razor vector-grade edges
RENDER_H = 600
FPS = 16
TOTAL_FRAMES = 112  # 7.00s seamless loop

KEYFRAMES = [16, 36, 48, 72, 92, 106]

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
    langs = [
        {
            "name": name,
            "code": {"JavaScript": "JS", "TypeScript": "TS", "CSS": "CSS", "Shell": "SH",
                     "HTML": "HTML", "Python": "PY", "PLpgSQL": "SQL"}.get(name, name[:4].upper()),
            "pct": round(b / tot_b * 100.0, 1),
            "bytes": b,
        }
        for name, b in raw_langs[:6]
    ]
    return {
        "total": c["total"],
        "private": c["private_restricted"],
        "public_commits": c["public_commits"],
        "active_days": c["active_days"],
        "max_streak": c["max_streak"],
        "best_day": c["best_day"],
        "repos_total": r["total"],
        "repos_priv": r["private"],
        "repos_pub": r["public"],
        "total_mb": round(tot_b / 1_000_000.0, 1),
        "weeks": c["weeks"][-53:],
        "langs": langs,
    }


def build_html(stats: dict, frame_indices: list[int]) -> str:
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
const PAD = 68;
const TOTAL = {TOTAL_FRAMES};
const INDICES = {indices_js};
const S = {stats_js};

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

// Strict matte hardware palette — zero glows, zero neon, zero gradients!
const BG = '#0d1117';
const SURFACE = '#141921';
const LINE = '#252c38';
const LED_OFF = '#1d2430';
const LED_1 = '#475061';
const LED_2 = '#8690a3';
const LED_3 = '#c8cdd6';
const LED_4 = '#f4f4f2';
const SIGNAL = '#ff4d00'; // single Teenage Engineering signal orange
const INK = '#f4f4f2';
const SUB = '#7d8696';
const DIM = '#4a5261';

const MONO = "'Cascadia Mono', 'Consolas', 'Courier New', monospace";
const SANS = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const norm = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const easeOutQuint = t => 1 - Math.pow(1 - t, 5);
const easeInOutQuart = t => t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2;
const easeOutExpo = t => t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
const easeInQuart = t => t * t * t * t;

// Clean 5x7 crisp bitmap font for SEMOOF (zero blurry rasterizing!)
const GLYPHS = {{
  S: [
    '01111',
    '10000',
    '10000',
    '01110',
    '00001',
    '00001',
    '11110',
  ],
  E: [
    '11111',
    '10000',
    '10000',
    '11110',
    '10000',
    '10000',
    '11111',
  ],
  M: [
    '10001',
    '11011',
    '10101',
    '10101',
    '10001',
    '10001',
    '10001',
  ],
  O: [
    '01110',
    '10001',
    '10001',
    '10001',
    '10001',
    '10001',
    '01110',
  ],
  F: [
    '11111',
    '10000',
    '10000',
    '11110',
    '10000',
    '10000',
    '10000',
  ],
}};

// Precompute 53x7 matrix layout filling clean center canvas
const COLS = 53;
const ROWS = 7;
const STEP = (W - PAD * 2) / COLS;
const DOT_R = STEP * 0.34;
const GRID_X0 = PAD + STEP / 2;
const GRID_Y0 = (H - ROWS * STEP) / 2 + STEP / 2 + 8;

let MAX_CNT = 1;
for (const wk of S.weeks) for (const [, cnt] of wk) if (cnt > MAX_CNT) MAX_CNT = cnt;

// Build true matrix dots (53 * 7 = 371 physical dots!)
const MATRIX = [];
let PEAK_IDX = 0;
let peakFoundVal = -1;
for (let c = 0; c < COLS; c++) {{
  for (let r = 0; r < ROWS; r++) {{
    const wk = S.weeks[c] || [];
    const [dt, cnt] = wk[r] || ['', 0];
    const lvl = cnt <= 0 ? 0 : Math.sqrt(cnt / MAX_CNT);
    const idx = MATRIX.length;
    if (cnt > peakFoundVal) {{ peakFoundVal = cnt; PEAK_IDX = idx; }}
    MATRIX.push({{
      c, r, dt, cnt, lvl,
      mx: GRID_X0 + c * STEP,
      my: GRID_Y0 + r * STEP,
    }});
  }}
}}

function dotColor(lvl, isPeak) {{
  if (isPeak) return SIGNAL;
  if (lvl <= 0) return LED_OFF;
  if (lvl < 0.30) return LED_1;
  if (lvl < 0.54) return LED_2;
  if (lvl < 0.78) return LED_3;
  return LED_4;
}}

// Build exact SEMOOF bitmap coordinates snapped symmetrically onto the 53x7 LED grid!
// 6 letters x 5 cols + 5 gaps x 2 cols = 40 cols (0..39) -> centered with +0.5 col offset!
const WORD = 'SEMOOF';
const WORD_CELLS = [];
let wc = 6;
for (const ch of WORD) {{
  const g = GLYPHS[ch];
  for (let r = 0; r < 7; r++) {{
    for (let dx = 0; dx < 5; dx++) {{
      if (g[r][dx] === '1') {{
        WORD_CELLS.push({{ c: wc + dx, r, isAccent: (ch === 'F' && r === 0 && dx === 4) }});
      }}
    }}
  }}
  wc += 7;
}}

const litPool = MATRIX.filter(m => m.cnt > 0);
const assigned = WORD_CELLS.map((wcItem, i) => {{
  const tx = GRID_X0 + (wcItem.c + 0.5) * STEP;
  const ty = GRID_Y0 + wcItem.r * STEP;
  const src = litPool[Math.floor((i / WORD_CELLS.length) * litPool.length)];
  return {{
    sx: src.mx, sy: src.my,
    tx, ty,
    c: wcItem.c, r: wcItem.r,
    isAccent: wcItem.isAccent,
    delay: (wcItem.c - 6) / 40 * 0.09,
  }};
}});

// Crisp flat corner registration marks & persistent hairline chrome (Braun / Nothing OS)
function drawFrameChrome(t, stageLabel) {{
  ctx.strokeStyle = LINE;
  ctx.lineWidth = 1.5;

  // Minimal corner brackets (no full heavy box!)
  const b = 18;
  const m = 28;
  ctx.beginPath();
  ctx.moveTo(m, m + b); ctx.lineTo(m, m); ctx.lineTo(m + b, m);
  ctx.moveTo(W - m - b, m); ctx.lineTo(W - m, m); ctx.lineTo(W - m, m + b);
  ctx.moveTo(m, H - m - b); ctx.lineTo(m, H - m); ctx.lineTo(m + b, H - m);
  ctx.moveTo(W - m - b, H - m); ctx.lineTo(W - m, H - m); ctx.lineTo(W - m, H - m - b);
  ctx.stroke();

  // Top hairline metadata
  ctx.font = `600 13px ${{MONO}}`;
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'left';
  ctx.fillStyle = INK;
  ctx.fillText('NONE116', PAD, 64);
  ctx.fillStyle = DIM;
  ctx.fillText('  /  SEMOOF', PAD + ctx.measureText('NONE116').width, 64);

  // Tiny orange square indicator + live stage code right-aligned
  ctx.textAlign = 'right';
  ctx.fillStyle = SUB;
  ctx.fillText(stageLabel, W - PAD - 18, 64);
  const blink = (Math.floor(t * 16) % 8 < 5) ? 1 : 0.25;
  ctx.fillStyle = SIGNAL;
  ctx.globalAlpha = blink;
  ctx.fillRect(W - PAD - 8, 59, 8, 10);
  ctx.globalAlpha = 1;

  // Subtle horizontal divider rules
  ctx.strokeStyle = LINE;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(PAD, 90); ctx.lineTo(W - PAD, 90);
  ctx.moveTo(PAD, H - 82); ctx.lineTo(W - PAD, H - 82);
  ctx.stroke();

  // Bottom progress rail tracking the seamless loop phase
  const barW = W - PAD * 2;
  ctx.fillStyle = '#1b222c';
  ctx.fillRect(PAD, H - 52, barW, 2);
  ctx.fillStyle = SIGNAL;
  ctx.fillRect(PAD, H - 52, barW * t, 2);

  ctx.font = `500 11.5px ${{MONO}}`;
  ctx.textAlign = 'left';
  ctx.fillStyle = SUB;
  ctx.fillText('DEC 2025 — DEC 2026', PAD, H - 30);

  ctx.textAlign = 'right';
  ctx.fillStyle = SUB;
  const pct = String(Math.round(t * 100)).padStart(3, '0');
  ctx.fillText(`FRAME ${{String(Math.round(t * TOTAL)).padStart(3, '0')}}/${{TOTAL}}  ·  ${{pct}}%`, W - PAD, H - 30);
}}

// Split-flap style crisp integer formatter
function rollNum(target, p) {{
  return Math.round(target * easeOutQuint(clamp(p))).toLocaleString('en-US');
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1)

  ctx.fillStyle = BG;
  ctx.fillRect(0, 0, W, H);

  let stageLabel = 'MATRIX 53×7';
  if (t >= 0.27 && t < 0.48) stageLabel = 'ID // SEMOOF';
  else if (t >= 0.48 && t < 0.90) stageLabel = 'TELEMETRY';
  else if (t >= 0.90) stageLabel = 'RESET';

  drawFrameChrome(t, stageLabel);

  // --------------------------------------------------------------
  // PHASE A (0.00 - 0.28): Mechanical LED playhead scans 53x7 matrix
  // --------------------------------------------------------------
  if (t < 0.47) {{
    const scanCol = lerp(-2, COLS + 4, norm(t, 0.0, 0.22));
    const dimGrid = (t < 0.27) ? 1.0 : lerp(1.0, 0.16, easeOutQuint(norm(t, 0.27, 0.34)));

    // Always draw base tactile unlit 53x7 LED sockets
    for (let i = 0; i < MATRIX.length; i++) {{
      const d = MATRIX[i];
      const reveal = (t < 0.27) ? clamp((scanCol - d.c) / 2.2, 0, 1) : 1;
      const isPeak = (i === PEAK_IDX);
      ctx.fillStyle = (reveal > 0 && t < 0.29)
        ? dotColor(d.lvl, isPeak)
        : LED_OFF;
      ctx.globalAlpha = (t < 0.27)
        ? (d.cnt > 0 ? lerp(0.32, 1.0, reveal) : 0.72)
        : lerp(d.cnt > 0 ? 1.0 : 0.72, 0.28, norm(t, 0.27, 0.33));
      // When past t=0.29 fade matrix dots cleanly into empty grid sockets behind SEMOOF
      if (t >= 0.29) ctx.fillStyle = LED_OFF;
      ctx.beginPath();
      ctx.arc(d.mx, d.my, DOT_R * (reveal > 0 && d.cnt > 0 && t < 0.27 ? 1.05 : 0.92), 0, Math.PI * 2);
      ctx.fill();
    }}
    ctx.globalAlpha = 1;

    // Crisp vertical mechanical playhead cursor sweeping across matrix
    if (t < 0.225) {{
      const px = GRID_X0 + clamp(scanCol, 0, COLS - 1) * STEP;
      ctx.fillStyle = SIGNAL;
      ctx.fillRect(px - 1.5, GRID_Y0 - 24, 3, ROWS * STEP + 26);
      // Small numeric week index riding top of playhead
      const wkNum = Math.min(53, Math.max(1, Math.round(scanCol) + 1));
      ctx.font = `600 11px ${{MONO}}`;
      ctx.fillStyle = SIGNAL;
      ctx.textAlign = 'center';
      ctx.fillText(`W${{String(wkNum).padStart(2, '0')}}`, px, GRID_Y0 - 38);
    }}

    // Clean peak label dropped BELOW Saturday row r=6 — zero intersection with dots above!
    if (t > 0.10 && t < 0.285) {{
      const pk = MATRIX[PEAK_IDX];
      const pa = norm(t, 0.10, 0.14) * (1 - norm(t, 0.245, 0.285));
      ctx.globalAlpha = pa;
      ctx.strokeStyle = SIGNAL;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(pk.mx, pk.my + DOT_R + 4);
      ctx.lineTo(pk.mx, GRID_Y0 + ROWS * STEP + 10);
      ctx.lineTo(pk.mx + 14, GRID_Y0 + ROWS * STEP + 10);
      ctx.stroke();
      ctx.font = `600 12px ${{MONO}}`;
      ctx.fillStyle = SIGNAL;
      ctx.textAlign = 'left';
      ctx.fillText(`PEAK · MAY 9 · ${{S.best_day.count}}`, pk.mx + 22, GRID_Y0 + ROWS * STEP + 10);
      ctx.globalAlpha = 1;
    }}

    // Crisp bottom micro-line inside Phase A
    if (t < 0.27) {{
      ctx.font = `500 13px ${{MONO}}`;
      ctx.fillStyle = SUB;
      ctx.textAlign = 'left';
      const curTot = Math.round(S.total * easeOutCubicVal(norm(t, 0.0, 0.22)));
      ctx.fillText(`${{curTot.toLocaleString('en-US')}} COMMITS LOGGED`, PAD, GRID_Y0 + ROWS * STEP + 44);
      ctx.textAlign = 'right';
      ctx.fillStyle = SUB;
      ctx.fillText(`${{S.repos_priv}} PRIV · ${{S.repos_pub}} PUB`, W - PAD, GRID_Y0 + ROWS * STEP + 44);
    }}
  }}

  // --------------------------------------------------------------
  // PHASE B (0.27 - 0.48): Dots slide cleanly into crisp dot-matrix SEMOOF!
  // --------------------------------------------------------------
  if (t >= 0.27 && t < 0.495) {{
    const wipeOut = easeInQuart(norm(t, 0.445, 0.495));

    // Tiny subtle tag above dot-matrix wordmark
    const metaA = norm(t, 0.34, 0.38) * (1 - norm(t, 0.44, 0.475));
    if (metaA > 0.01) {{
      ctx.globalAlpha = metaA;
      ctx.font = `500 13px ${{MONO}}`;
      ctx.fillStyle = SUB;
      ctx.textAlign = 'center';
      ctx.fillText('I break things, fix them, then commit.', W / 2, GRID_Y0 + ROWS * STEP + 46);
      ctx.globalAlpha = 1;
    }}

    for (const a of assigned) {{
      const p = easeInOutQuart(norm(t, 0.27 + a.delay, 0.37 + a.delay));
      let x = lerp(a.sx, a.tx, p);
      let y = lerp(a.sy, a.ty, p);
      // Mechanical vertical slot wipe exiting Phase B
      y -= wipeOut * (160 + a.r * 22);
      const alpha = (1 - wipeOut * 0.95);
      if (alpha <= 0.02) continue;

      ctx.globalAlpha = alpha;
      // Sharp crisp hardware square-circle LED pixel!
      const isHot = (p < 0.92 && t < 0.39) && ((a.c + a.r) % 13 === 0);
      ctx.fillStyle = (a.isAccent || isHot) ? SIGNAL : INK;
      ctx.beginPath();
      ctx.arc(x, y, DOT_R * 1.12, 0, Math.PI * 2);
      ctx.fill();
    }}
    ctx.globalAlpha = 1;
  }}

  // --------------------------------------------------------------
  // PHASE C (0.48 - 0.92): Crisp Split-Flap Stats + Flat Ruler Faders
  // --------------------------------------------------------------
  if (t >= 0.48 && t < 0.925) {{
    const enterP = easeOutExpo(norm(t, 0.48, 0.56));
    const exitP = easeInQuart(norm(t, 0.88, 0.925));
    const vis = enterP * (1 - exitP);
    const shiftY = (1 - enterP) * 32 - exitP * 28;

    ctx.save();
    ctx.translate(0, shiftY);
    ctx.globalAlpha = vis;

    // ── LEFT COLUMN: Hero Contribution Number + 3 hairline metrics ──
    const rollP = norm(t, 0.49, 0.65);

    ctx.font = `600 11.5px ${{MONO}}`;
    ctx.fillStyle = SIGNAL;
    ctx.textAlign = 'left';
    ctx.fillText('01 / ACTIVITY · 12M', PAD, 148);

    ctx.font = `700 116px ${{SANS}}`;
    ctx.fillStyle = INK;
    ctx.fillText(rollNum(S.total, rollP), PAD - 4, 232);

    ctx.font = `500 13px ${{MONO}}`;
    ctx.fillStyle = SUB;
    ctx.fillText('TOTAL CONTRIBUTIONS  ·  98.5% PRIVATE', PAD, 294);

    // Crisp horizontal hairline under hero number
    ctx.strokeStyle = LINE;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(PAD, 330);
    ctx.lineTo(PAD + 490 * enterP, 330);
    ctx.stroke();

    // 3 tactile hairline metrics beneath
    const subStats = [
      [rollNum(S.active_days, rollP), 'ACTIVE DAYS', PAD],
      [`${{Math.round(S.max_streak * easeOutQuint(rollP))}}d`, 'MAX STREAK', PAD + 178],
      [`${{Math.round(S.repos_total * easeOutQuint(rollP))}}`, `REPOS (${{S.repos_priv}} PRIV)`, PAD + 340],
    ];
    for (const [val, lbl, sx] of subStats) {{
      ctx.font = `700 44px ${{SANS}}`;
      ctx.fillStyle = INK;
      ctx.fillText(val, sx, 392);
      ctx.font = `500 11px ${{MONO}}`;
      ctx.fillStyle = DIM;
      ctx.fillText(lbl, sx, 434);
    }}

    // Crisp vertical column divider
    ctx.strokeStyle = LINE;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(626, 134);
    ctx.lineTo(626, 456);
    ctx.stroke();

    // ── RIGHT COLUMN: Flat Teenage-Engineering Language Faders ──
    const rx = 674;
    const faderW = W - PAD - rx;
    ctx.font = `600 11.5px ${{MONO}}`;
    ctx.fillStyle = SUB;
    ctx.textAlign = 'left';
    ctx.fillText('02 / LANGUAGES', rx, 148);
    ctx.textAlign = 'right';
    ctx.fillStyle = DIM;
    ctx.fillText(`${{S.total_mb.toFixed(1)}} MB`, W - PAD, 148);

    const maxPct = S.langs[0].pct;
    const faderColors = [INK, '#aeb8ca', '#7e8899', '#616b7c', '#4b5463', '#3c4452'];

    for (let i = 0; i < S.langs.length; i++) {{
      const lg = S.langs[i];
      const stagger = i * 0.025;
      const fp = easeOutExpo(norm(t, 0.51 + stagger, 0.67 + stagger));
      const ry = 198 + i * 44;

      // Label row
      ctx.font = `600 13px ${{MONO}}`;
      ctx.fillStyle = i === 0 ? INK : SUB;
      ctx.textAlign = 'left';
      ctx.fillText(lg.name, rx, ry - 12);

      ctx.textAlign = 'right';
      ctx.fillStyle = i === 1 ? SIGNAL : INK;
      ctx.fillText(`${{(lg.pct * fp).toFixed(1)}}%`, W - PAD, ry - 12);

      // Flat notched rail track (sharp edges, zero border-radius slop!)
      ctx.fillStyle = SURFACE;
      ctx.fillRect(rx, ry, faderW, 10);

      // Solid crisp fill bar
      const fillW = Math.max(0, (lg.pct / maxPct) * faderW * fp);
      ctx.fillStyle = (i === 0) ? INK : (i === 1 ? SIGNAL : faderColors[i]);
      ctx.fillRect(rx, ry, fillW, 10);

      // Crisp 25%/50%/75% ruler tick notches along bottom of rail
      ctx.fillStyle = BG;
      for (const frac of [0.25, 0.5, 0.75]) {{
        ctx.fillRect(rx + faderW * frac - 1, ry, 2, 10);
      }}
    }}

    ctx.restore();
  }}

  // --------------------------------------------------------------
  // PHASE D (0.91 - 1.00): Mechanical horizontal shutter wipe -> Matrix 0
  // --------------------------------------------------------------
  if (t >= 0.91) {{
    const rp = easeInOutQuart(norm(t, 0.91, 1.0));
    const shutterX = PAD + (W - PAD * 2) * rp;

    // Reveal the clean unlit 53x7 frame-0 LED grid behind the closing shutter bar
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 92, shutterX, H - 176);
    ctx.clip();
    ctx.fillStyle = BG;
    ctx.fillRect(0, 92, shutterX, H - 176);
    for (const d of MATRIX) {{
      ctx.fillStyle = LED_OFF;
      ctx.globalAlpha = d.cnt > 0 ? 0.32 : 0.72;
      ctx.beginPath();
      ctx.arc(d.mx, d.my, DOT_R * 0.92, 0, Math.PI * 2);
      ctx.fill();
    }}
    ctx.restore();

    // Signal orange vertical wiper bar sweeping cleanly back to start
    ctx.fillStyle = SIGNAL;
    ctx.fillRect(shutterX - 2, GRID_Y0 - 24, 4, ROWS * STEP + 26);
  }}
}}

function easeOutCubicVal(x) {{
  return 1 - Math.pow(1 - x, 3);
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

    stats = load_stats()
    frames_dir = WORK_DIR / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    indices = KEYFRAMES if args.keyframes else list(range(TOTAL_FRAMES))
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
    finished = done_evt.wait(timeout=180)
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    httpd.shutdown()

    if not finished:
        raise SystemExit("Timed out waiting for Chrome render")
    if errors:
        raise SystemExit(f"Render failed: {errors[0]}")
    print(f"Rendered {received} frame(s) in {time.time() - t0:.1f}s", flush=True)

    if args.keyframes:
        kf_paths = [str(frames_dir / f"frame_{k:03d}.png") for k in KEYFRAMES]
        sheet = WORK_DIR / "matrix_keyframes.png"
        inputs = []
        for p in kf_paths:
            inputs.extend(["-i", p])
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v]hstack=3[r1];[3:v][4:v][5:v]hstack=3[r2];[r1][r2]vstack=2,scale=1680:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved keyframes sheet: {sheet}")
        return

    # Flat palette compresses razor-sharp with ZERO dithering noise!
    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "none116.gif"
    vf_scale = f"fps={FPS},scale={OUT_W}:{OUT_H}:flags=lanczos"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-vf", f"{vf_scale},palettegen=max_colors=64:reserve_transparent=0:stats_mode=diff",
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

    # Exact GCT snap to #0d1117 so background melts invisibly into GitHub Dark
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
    mb = len(data) / (1024 * 1024)
    print(f"Snapped {n} slot(s) {old} -> (13, 17, 23) | Encoded {out_gif} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
