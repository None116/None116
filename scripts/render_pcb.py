#!/usr/bin/env python3
"""Render a crisp, hypnotic animated PCB hardware schematic/board (assets/board.gif).

Real engineering craft: 45-degree chamfered copper traces, QFN IC package with
gold pins, drilled plated vias, decoupling capacitors, SMD emerald LED matrix
driven by None116's real 53x7 commits, and traveling signal pulses looping
continuously from chip -> stats -> return clock bus -> chip.

Zero AI-slop tells: no neon cyberpunk, no orange dots, no corner brackets,
no fake terminal labels, no blur/fog clouds. Exact GitHub Dark (#0d1117) canvas.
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
WORK_DIR = ROOT.parent / "pcb_build"

OUT_W = 860
OUT_H = 390
RENDER_W = 1290   # 1.5x crisp supersample for razor 45-deg traces & pins
RENDER_H = 585
FPS = 16
TOTAL_FRAMES = 96  # 6.00s silky seamless loop

KEYFRAMES = [8, 28, 50, 74, 88, 95]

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
    code_map = {
        "JavaScript": "JS", "TypeScript": "TS", "CSS": "CSS",
        "Shell": "SH", "HTML": "HTML", "Python": "PY", "PLpgSQL": "SQL",
    }
    langs = [
        {
            "name": name,
            "code": code_map.get(name, name[:3].upper()),
            "pct": round(b / tot_b * 100.0, 1),
            "frac": b / tot_b,
        }
        for name, b in raw_langs[:6]
    ]
    return {
        "login": s["login"],
        "total": c["total"],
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
const S = {json.dumps(stats)};

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

// Authentic matte dark ENIG PCB palette (harmonized seamlessly with GitHub #0d1117)
const GH_BG = '#0d1117';
const PCB_BG = '#101614';       // ultra-subtle deep matte forest-obsidian solder mask
const PCB_EDGE = '#24302a';
const COPPER_DARK = '#1f2e27';  // buried ground/signal trace under solder mask
const COPPER_MID = '#2c4237';   // top-layer copper trace
const GOLD = '#c9a65b';         // ENIG immersion gold pads & vias
const GOLD_DIM = '#7c6535';
const GOLD_HI = '#eed28e';
const SILK = '#8b9990';         // crisp matte silkscreen markings
const SILK_DIM = '#4f5d55';
const CHIP_BODY = '#171c1b';
const CHIP_BEVEL = '#2a3330';
const LED_OFF = '#18211d';
const LED_G = ['#18211d', '#144d2e', '#1a7d43', '#2ab85c', '#5ce67e'];
const PULSE_HEAD = '#d6ffe0';
const PULSE_TAIL = '#39d353';
const PULSE_GOLD = '#f6d88c';

const UI = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif";
const MONO = "'Cascadia Mono', 'Consolas', 'Courier New', monospace";

const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const norm = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const easeInOutCubic = t => t < 0.5 ? 4*t*t*t : 1 - Math.pow(-2*t+2, 3)/2;
const easeOutCubic = t => 1 - Math.pow(1 - t, 3);

// Measure polyline lengths for exact constant-speed signal pulses!
function prepTrace(pts, width=2.4, color=COPPER_MID) {{
  const segs = [];
  let total = 0;
  for (let i = 0; i < pts.length - 1; i++) {{
    const dx = pts[i+1][0] - pts[i][0];
    const dy = pts[i+1][1] - pts[i][1];
    const len = Math.hypot(dx, dy);
    segs.push({{ x1: pts[i][0], y1: pts[i][1], x2: pts[i+1][0], y2: pts[i+1][1], len, start: total }});
    total += len;
  }}
  return {{ pts, segs, total, width, color }};
}}

function pointOnTrace(tr, dist) {{
  const d = clamp(dist, 0, tr.total);
  for (const s of tr.segs) {{
    if (d <= s.start + s.len) {{
      const u = s.len > 0 ? (d - s.start) / s.len : 0;
      return [lerp(s.x1, s.x2, u), lerp(s.y1, s.y2, u)];
    }}
  }}
  return tr.pts[tr.pts.length - 1];
}}

function drawTrace(tr, col=null, w=null) {{
  ctx.strokeStyle = col || tr.color;
  ctx.lineWidth = w || tr.width;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(tr.pts[0][0], tr.pts[0][1]);
  for (let i = 1; i < tr.pts.length; i++) ctx.lineTo(tr.pts[i][0], tr.pts[i][1]);
  ctx.stroke();
}}

// Draw a crisp electric pulse segment gliding along a 45-deg PCB trace!
function drawPulse(tr, headFrac, tailLen=92, headCol=PULSE_HEAD, tailCol=PULSE_TAIL, width=3.4) {{
  if (headFrac <= 0 || headFrac > 1 + tailLen / tr.total) return;
  const hd = headFrac * tr.total;
  const td = Math.max(0, hd - tailLen);
  if (hd <= 0 || td >= tr.total) return;
  const steps = 16;
  for (let i = 0; i < steps; i++) {{
    const u0 = i / steps;
    const u1 = (i + 1) / steps;
    const d0 = lerp(td, Math.min(tr.total, hd), u0);
    const d1 = lerp(td, Math.min(tr.total, hd), u1);
    if (d1 <= d0) continue;
    const p0 = pointOnTrace(tr, d0);
    const p1 = pointOnTrace(tr, d1);
    ctx.strokeStyle = u1 > 0.85 ? headCol : tailCol;
    ctx.globalAlpha = Math.pow(u1, 1.55) * 0.95;
    ctx.lineWidth = width * (0.55 + 0.55 * u1);
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(p0[0], p0[1]);
    ctx.lineTo(p1[0], p1[1]);
    ctx.stroke();
  }}
  if (headFrac >= 0 && headFrac <= 1.0) {{
    const hp = pointOnTrace(tr, hd);
    ctx.globalAlpha = 1;
    ctx.fillStyle = headCol;
    ctx.beginPath();
    ctx.arc(hp[0], hp[1], width * 0.72, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.globalAlpha = 1;
}}

function drawVia(x, y, lit=0) {{
  ctx.fillStyle = lit > 0.2 ? GOLD_HI : GOLD;
  ctx.beginPath(); ctx.arc(x, y, 5.2, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#080b0a';
  ctx.beginPath(); ctx.arc(x, y, 2.2, 0, Math.PI * 2); ctx.fill();
}}

function drawCap(x, y, horiz=true, label='') {{
  const w = horiz ? 26 : 12;
  const h = horiz ? 12 : 26;
  // Gold solder pads
  ctx.fillStyle = GOLD;
  if (horiz) {{
    ctx.fillRect(x - w/2 - 2, y - h/2, 8, h);
    ctx.fillRect(x + w/2 - 6, y - h/2, 8, h);
    ctx.fillStyle = '#5c4931'; // ceramic capacitor body
    ctx.fillRect(x - w/2 + 6, y - h/2 + 1, w - 12, h - 2);
  }} else {{
    ctx.fillRect(x - w/2, y - h/2 - 2, w, 8);
    ctx.fillRect(x - w/2, y + h/2 - 6, w, 8);
    ctx.fillStyle = '#5c4931';
    ctx.fillRect(x - w/2 + 1, y - h/2 + 6, w - 2, h - 12);
  }}
  if (label) {{
    ctx.font = `500 10px ${{MONO}}`;
    ctx.fillStyle = SILK_DIM;
    ctx.textAlign = 'center';
    ctx.fillText(label, x, y + (horiz ? -11 : h/2 + 14));
  }}
}}

function drawMountingHole(x, y) {{
  ctx.fillStyle = GOLD_DIM;
  ctx.beginPath(); ctx.arc(x, y, 16, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = GOLD;
  ctx.beginPath(); ctx.arc(x, y, 13.5, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = GH_BG;
  ctx.beginPath(); ctx.arc(x, y, 8.2, 0, Math.PI * 2); ctx.fill();
}}

// ── BOARD LAYOUT ──
const BX = 36, BY = 30, BW = W - 72, BH = H - 60;

// Central-left QFN-48 IC chip (U1: SEMOOF)
const IC_X = 112, IC_Y = 128, IC_S = 196;
const IC_CX = IC_X + IC_S / 2;
const IC_CY = IC_Y + IC_S / 2;

// Real 53x7 SMD LED matrix block (top right)
const COLS = 53, ROWS = 7;
const LED_SZ = 11.4, LED_GAP = 3.2, LED_STEP = LED_SZ + LED_GAP;
const M_W = COLS * LED_STEP - LED_GAP;
const M_H = ROWS * LED_STEP - LED_GAP;
const M_X0 = 424;
const M_Y0 = 104;

let MAX_CNT = 1;
for (const wk of S.weeks) for (const [, cnt] of wk) if (cnt > MAX_CNT) MAX_CNT = cnt;
function ledLvl(cnt) {{
  if (cnt <= 0) return 0;
  const r = Math.sqrt(cnt / MAX_CNT);
  if (r < 0.30) return 1;
  if (r < 0.54) return 2;
  if (r < 0.78) return 3;
  return 4;
}}

// Bottom-right language level-meter bars (6 crisp lanes)
const L_X0 = 424, L_Y0 = 330, L_STEP = 31, L_BAR_X = 486, L_BAR_W = 544;

// Bottom-left readout cluster beneath chip (4 recessed hardware numeric displays)
const READOUTS = [
  {{ val: S.total.toLocaleString('en-US'), lbl: 'COMMITS', x: 112, y: 406, w: 118 }},
  {{ val: String(S.active_days), lbl: 'DAYS', x: 242, y: 406, w: 66 }},
  {{ val: `${{S.max_streak}}d`, lbl: 'STREAK', x: 112, y: 468, w: 94 }},
  {{ val: `${{S.repos_total}}`, lbl: 'REPOS', x: 218, y: 468, w: 90 }},
];

// ── REAL 45-DEGREE ROUTED PCB TRACES ──
// 1. 7-lane parallel bus: Right side of U1 -> left edge of 53x7 SMD LED matrix
const MATRIX_BUS = [];
for (let i = 0; i < 7; i++) {{
  const pinY = IC_Y + 26 + i * 16;
  const ledY = M_Y0 + i * LED_STEP + LED_SZ / 2;
  const bendX = 352 + (i % 3) * 10;
  const dy = ledY - pinY;
  const diag = Math.abs(dy);
  const sgn = dy >= 0 ? 1 : -1;
  const midX = Math.min(M_X0 - 16, bendX + diag * 0.55);
  MATRIX_BUS.push(prepTrace([
    [IC_X + IC_S + 14, pinY],
    [bendX - 18, pinY],
    [bendX - 18 + Math.abs(ledY - pinY), ledY],
    [M_X0 - 10, ledY],
  ], 2.2, COPPER_MID));
}}

// 2. 6-lane language bus: Lower-right pins of U1 -> Language bar origins
const LANG_BUS = [];
for (let i = 0; i < 6; i++) {{
  const pinY = IC_Y + 132 + i * 10.5;
  const targetY = L_Y0 + i * L_STEP + 6;
  const cornerX = 316 + (5 - i) * 11;
  const dy = targetY - pinY;
  LANG_BUS.push(prepTrace([
    [IC_X + IC_S + 14, pinY],
    [cornerX, pinY],
    [cornerX + Math.abs(dy) * 0.65, targetY],
    [L_X0 - 10, targetY],
  ], 2.0, COPPER_MID));
}}

// 3. Return clock/sync bus: Bottom edge of LED matrix -> wraps clean around right edge -> back into bottom of U1
const CLOCK_RETURN = prepTrace([
  [M_X0 + M_W + 10, M_Y0 + M_H / 2],
  [M_X0 + M_W + 30, M_Y0 + M_H / 2],
  [M_X0 + M_W + 30, 272],
  [376, 272],
  [340, 308],
  [210, 308],
  [210, IC_Y + IC_S + 14],
], 2.2, '#3a4a36');

// 4. Lower display power/data lines from bottom of U1 -> 4 numeric displays
const DISP_BUS = [
  prepTrace([[IC_X + 36, IC_Y + IC_S + 14], [IC_X + 36, 404]], 2.0, COPPER_MID),
  prepTrace([[IC_X + 76, IC_Y + IC_S + 14], [IC_X + 76, 366], [112 + 162, 366], [112 + 162, 404]], 2.0, COPPER_MID),
  prepTrace([[IC_X + 18, IC_Y + IC_S + 14], [IC_X + 18, 376], [92, 376], [92, 492], [110, 492]], 1.9, COPPER_DARK),
];

// Decorative authentic PCB copper fan-out traces (clean keep-out, zero crossings!)
const DECO_TRACES = [
  prepTrace([[IC_X - 14, IC_Y + 32], [72, IC_Y + 32], [58, IC_Y + 18]], 1.8, COPPER_DARK),
  prepTrace([[IC_X - 14, IC_Y + 52], [68, IC_Y + 52], [68, 92], [96, 64], [190, 64]], 1.8, COPPER_DARK),
  prepTrace([[IC_X - 14, IC_Y + 72], [58, IC_Y + 72]], 1.8, COPPER_DARK),
  prepTrace([[IC_X - 14, IC_Y + 122], [74, IC_Y + 122], [62, 134], [62, 386]], 1.8, COPPER_DARK),
  prepTrace([[IC_X - 14, IC_Y + 144], [82, IC_Y + 144]], 1.8, COPPER_DARK),
  prepTrace([[IC_X + 44, IC_Y - 14], [IC_X + 44, 78], [320, 78]], 1.8, COPPER_DARK),
  prepTrace([[IC_X + 76, IC_Y - 14], [IC_X + 76, 64], [386, 64]], 1.8, COPPER_DARK),
  prepTrace([[IC_X + 108, IC_Y - 14], [IC_X + 108, 78], [412, 78]], 1.8, COPPER_DARK),
  prepTrace([[IC_X + 140, IC_Y - 14], [IC_X + 140, 64], [1040, 64]], 1.8, COPPER_DARK),
];

// Clean right-side SWD/debug gold header J1 + short pull-down bus resistors
const J1_X = 1168;
const J1_Y0 = 338;
const J1_TRACES = [];
for (let i = 0; i < 6; i++) {{
  const ry = L_Y0 + i * L_STEP + 6;
  J1_TRACES.push(prepTrace([[L_BAR_X + L_BAR_W + 66, ry], [J1_X - 28, ry]], 1.6, COPPER_DARK));
}}

// Gold edge connector fingers (subtle top-right PCIe/programming header feel)
const VIAS = [
  [352, 64], [386, 64], [412, 78], [62, 386], [92, 376],
  [M_X0 - 10, M_Y0 + 5], [M_X0 - 10, M_Y0 + 6 * LED_STEP + 5],
  [M_X0 + M_W + 30, 272], [376, 272], [340, 308],
  [L_X0 - 10, L_Y0 + 6], [L_X0 - 10, L_Y0 + 5 * L_STEP + 6],
];

// Build subtle ground plane micro-dots inside PCB margin
function drawBoardBase() {{
  ctx.fillStyle = GH_BG;
  ctx.fillRect(0, 0, W, H);

  // Main matte board outline with clean chamfered bevel
  ctx.beginPath();
  ctx.roundRect(BX, BY, BW, BH, 18);
  ctx.fillStyle = PCB_BG;
  ctx.fill();
  ctx.strokeStyle = PCB_EDGE;
  ctx.lineWidth = 2;
  ctx.stroke();

  // Inner copper keep-out hairline
  ctx.beginPath();
  ctx.roundRect(BX + 10, BY + 10, BW - 20, BH - 20, 12);
  ctx.strokeStyle = '#1b2621';
  ctx.lineWidth = 1;
  ctx.stroke();

  // 4 real gold corner mounting holes
  drawMountingHole(BX + 26, BY + 26);
  drawMountingHole(BX + BW - 26, BY + 26);
  drawMountingHole(BX + 26, BY + BH - 26);
  drawMountingHole(BX + BW - 26, BY + BH - 26);

  // Subtle gold test pads along top-left
  ctx.font = `500 10px ${{MONO}}`;
  ctx.fillStyle = SILK_DIM;
  ctx.textAlign = 'left';
  ctx.fillText('REV 2.6  ·  NONE116', BX + 56, BY + 24);
  ctx.textAlign = 'right';
  ctx.fillText('53W × 7D  ·  26.9 MB', BX + BW - 56, BY + 24);
}}

function drawIC(pulseGlow=0) {{
  // 48 real ENIG immersion-gold QFN perimeter pins (12 per side)
  const nPins = 12;
  const pinSpan = IC_S - 30;
  const pinStep = pinSpan / (nPins - 1);
  for (let i = 0; i < nPins; i++) {{
    const off = 15 + i * pinStep;
    ctx.fillStyle = (pulseGlow > 0.3 && i % 3 === 0) ? GOLD_HI : GOLD;
    // Left / Right pins
    ctx.fillRect(IC_X - 15, IC_Y + off - 3, 15, 6);
    ctx.fillRect(IC_X + IC_S, IC_Y + off - 3, 15, 6);
    // Top / Bottom pins
    ctx.fillRect(IC_X + off - 3, IC_Y - 15, 6, 15);
    ctx.fillRect(IC_X + off - 3, IC_Y + IC_S, 6, 15);
  }}

  // IC epoxy matte body + subtle bevel
  ctx.beginPath();
  ctx.roundRect(IC_X, IC_Y, IC_S, IC_S, 10);
  ctx.fillStyle = CHIP_BODY;
  ctx.fill();
  ctx.strokeStyle = pulseGlow > 0.15 ? '#486957' : CHIP_BEVEL;
  ctx.lineWidth = 2;
  ctx.stroke();

  // Inner recessed laser-marked silicon window
  ctx.beginPath();
  ctx.roundRect(IC_X + 18, IC_Y + 18, IC_S - 36, IC_S - 36, 5);
  ctx.strokeStyle = '#252f2c';
  ctx.lineWidth = 1;
  ctx.stroke();

  // Pin 1 orientation dimple (real IC detail!)
  ctx.fillStyle = SILK_DIM;
  ctx.beginPath();
  ctx.arc(IC_X + 30, IC_Y + 30, 4, 0, Math.PI * 2);
  ctx.fill();

  // Subtle emerald core heartbeat bar inside laser window
  ctx.fillStyle = '#182b20';
  ctx.fillRect(IC_CX - 34, IC_CY + 34, 68, 4);
  const coreW = 14 + 54 * clamp(pulseGlow);
  ctx.fillStyle = pulseGlow > 0.5 ? '#5ce67e' : '#26a641';
  ctx.fillRect(IC_CX - coreW / 2, IC_CY + 34, coreW, 4);

  // Clean laser-engraved chip markings
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `700 30px ${{UI}}`;
  ctx.fillStyle = '#dde6e0';
  ctx.fillText('SEMOOF', IC_CX, IC_CY - 12);

  ctx.font = `500 12.5px ${{MONO}}`;
  ctx.fillStyle = SILK;
  ctx.fillText('NONE116-26', IC_CX, IC_CY + 14);

  ctx.font = `500 10px ${{MONO}}`;
  ctx.fillStyle = SILK_DIM;
  ctx.fillText('U1 · TS/JS/K3S', IC_CX, IC_Y + IC_S - 29);

  // Silkscreen reference next to IC
  ctx.textAlign = 'left';
  ctx.font = `500 10px ${{MONO}}`;
  ctx.fillStyle = SILK_DIM;
  ctx.fillText('U1', IC_X - 4, IC_Y - 24);
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1)

  drawBoardBase();

  // 1. All static PCB traces first
  for (const tr of DECO_TRACES) drawTrace(tr);
  for (const tr of DISP_BUS) drawTrace(tr);
  for (const tr of MATRIX_BUS) drawTrace(tr);
  for (const tr of LANG_BUS) drawTrace(tr);
  drawTrace(CLOCK_RETURN);

  for (const tr of J1_TRACES) drawTrace(tr);

  // Passive SMD decoupling capacitors placed in clean keep-out zones (zero trace collision!)
  drawCap(92, 198, false, 'C1');
  drawCap(92, 260, false, 'C2');
  drawCap(168, 92, true, 'C3');
  drawCap(260, 92, true, 'C4');
  // Right-side pull-down resistor pack + gold J1 6-pin debug header
  for (let i = 0; i < 6; i++) {{
    const ry = L_Y0 + i * L_STEP + 6;
    drawCap(1126, ry, true, i === 0 ? 'R1' : '');
    ctx.fillStyle = GOLD;
    ctx.beginPath(); ctx.arc(J1_X, ry, 7.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#080b0a';
    ctx.beginPath(); ctx.arc(J1_X, ry, 3.6, 0, Math.PI * 2); ctx.fill();
  }}
  ctx.font = `500 10px ${{MONO}}`;
  ctx.fillStyle = SILK_DIM;
  ctx.textAlign = 'center';
  ctx.fillText('J1', J1_X, L_Y0 - 16);
  ctx.fillText('R1–6', 1126, L_Y0 - 16);

  // 2. Traveling electric pulses along 45-deg traces (exact loop timing!)
  // Outgoing bus pulses launch cleanly at t=0.00 -> hit matrix at t=0.14
  for (let i = 0; i < MATRIX_BUS.length; i++) {{
    const p = norm(t, i * 0.014, 0.22 + i * 0.014);
    drawPulse(MATRIX_BUS[i], p, 86, PULSE_HEAD, PULSE_TAIL, 3.2);
    // Secondary ripple wave mid-loop
    const p2 = norm(t, 0.44 + i * 0.01, 0.64 + i * 0.01);
    drawPulse(MATRIX_BUS[i], p2, 64, '#a6ffd0', '#26a641', 2.4);
  }}
  // Language bus fires sequentially at t=0.22 -> charges language meters
  for (let i = 0; i < LANG_BUS.length; i++) {{
    const p = norm(t, 0.20 + i * 0.032, 0.40 + i * 0.032);
    drawPulse(LANG_BUS[i], p, 78, '#fff2c2', PULSE_GOLD, 2.8);
  }}
  // Display bus fires cleanly at t=0.06 -> illuminates 4 numeric displays
  for (let i = 0; i < DISP_BUS.length; i++) {{
    const p = norm(t, 0.06 + i * 0.03, 0.24 + i * 0.03);
    drawPulse(DISP_BUS[i], p, 60, PULSE_HEAD, PULSE_TAIL, 2.6);
  }}
  // Return clock acknowledge pulse travels back into bottom of U1 at t=0.68 -> 0.96
  const retP = norm(t, 0.66, 0.95);
  drawPulse(CLOCK_RETURN, retP, 110, '#fff2c2', PULSE_GOLD, 3.0);

  // Vias flash subtly when return pulse passes
  for (const [vx, vy] of VIAS) {{
    drawVia(vx, vy, retP > 0.1 && retP < 0.95 ? 0.5 : 0);
  }}

  // 3. IC heartbeat intensifies when pulses fire & when return clock arrives
  const icPulse = Math.max(
    Math.exp(-Math.pow((t - 0.06) / 0.09, 2)),
    Math.exp(-Math.pow((t - 0.95) / 0.07, 2))
  );
  drawIC(icPulse);

  // 4. SMD 53x7 Contribution LED Matrix (top right)
  // Silkscreen framing box around LED array
  ctx.beginPath();
  ctx.roundRect(M_X0 - 10, M_Y0 - 14, M_W + 20, M_H + 34, 8);
  ctx.fillStyle = '#0c110f';
  ctx.fill();
  ctx.strokeStyle = '#202d26';
  ctx.lineWidth = 1.2;
  ctx.stroke();

  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.font = `500 10.5px ${{MONO}}`;
  ctx.fillStyle = SILK;
  ctx.fillText('CONTRIBUTION ARRAY  ·  53×7', M_X0, M_Y0 - 22);
  ctx.textAlign = 'right';
  ctx.fillStyle = SILK_DIM;
  ctx.fillText(`PEAK MAY 9: ${{S.best_day.count}}`, M_X0 + M_W, M_Y0 - 22);

  // Continuous smooth LED scan wave across the year
  const waveX = lerp(-0.12, 1.35, norm(t, 0.12, 0.62));
  const waveReset = norm(t, 0.80, 0.98);
  for (let c = 0; c < COLS; c++) {{
    const cu = c / Math.max(1, COLS - 1);
    const waveBoost = Math.exp(-Math.pow((cu - waveX) / 0.055, 2));
    const litBase = (cu < waveX) ? (1 - waveReset * 0.62) : 0.38;
    for (let r = 0; r < ROWS; r++) {{
      const [, cnt] = (S.weeks[c] && S.weeks[c][r]) ? S.weeks[c][r] : ['', 0];
      const lvl = ledLvl(cnt);
      const lx = M_X0 + c * LED_STEP;
      const ly = M_Y0 + r * LED_STEP;

      // Tiny real gold solder pads flanking each LED horizontally
      ctx.fillStyle = cnt > 0 && lvl >= 3 ? GOLD_DIM : '#29271e';
      ctx.fillRect(lx - 1.2, ly + 3, LED_SZ + 2.4, LED_SZ - 6);

      // LED epoxy die
      if (lvl === 0) {{
        ctx.fillStyle = LED_OFF;
      }} else {{
        const alpha = clamp(litBase + waveBoost * 0.85, 0.32, 1.0);
        ctx.fillStyle = waveBoost > 0.55 && lvl >= 3 ? '#c8ffd4' : LED_G[lvl];
        ctx.globalAlpha = alpha;
      }}
      ctx.beginPath();
      ctx.roundRect(lx, ly, LED_SZ, LED_SZ, 2);
      ctx.fill();
      ctx.globalAlpha = 1;
    }}
  }}

  ctx.textAlign = 'left';
  ctx.font = `500 10px ${{MONO}}`;
  ctx.fillStyle = SILK_DIM;
  ctx.fillText('DEC 2025', M_X0, M_Y0 + M_H + 14);
  ctx.textAlign = 'right';
  ctx.fillText('DEC 2026', M_X0 + M_W, M_Y0 + M_H + 14);

  // 5. Recessed hardware numeric readouts below U1
  for (let i = 0; i < READOUTS.length; i++) {{
    const rd = READOUTS[i];
    const dp = easeOutCubic(norm(t, 0.08 + i * 0.03, 0.30 + i * 0.03));
    ctx.beginPath();
    ctx.roundRect(rd.x, rd.y, rd.w, 50, 6);
    ctx.fillStyle = '#090d0c';
    ctx.fill();
    ctx.strokeStyle = '#222f28';
    ctx.lineWidth = 1.2;
    ctx.stroke();

    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.font = `700 22px ${{MONO}}`;
    ctx.fillStyle = dp > 0.2 ? '#e4f5ea' : '#4a5c52';
    ctx.fillText(rd.val, rd.x + 11, rd.y + 20);

    ctx.font = `500 9px ${{MONO}}`;
    ctx.fillStyle = SILK_DIM;
    ctx.fillText(rd.lbl, rd.x + 11, rd.y + 39);
  }}

  // 6. Language Segmented LED Bar Meters (bottom right)
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.font = `500 10.5px ${{MONO}}`;
  ctx.fillStyle = SILK;
  ctx.fillText('LANGUAGE BUS  ·  26.9 MB', L_X0, L_Y0 - 16);
  ctx.textAlign = 'right';
  ctx.fillStyle = SILK_DIM;
  ctx.fillText(`${{S.repos_priv}} PRIV · ${{S.repos_pub}} PUB`, L_BAR_X + L_BAR_W + 58, L_Y0 - 16);

  const maxPct = S.langs[0].pct;
  const segCount = 34;
  const segGap = 3.2;
  const segW = (L_BAR_W - (segCount - 1) * segGap) / segCount;

  for (let i = 0; i < S.langs.length; i++) {{
    const lg = S.langs[i];
    const ry = L_Y0 + i * L_STEP;
    const charge = easeOutCubic(norm(t, 0.34 + i * 0.032, 0.56 + i * 0.032));
    const decay = 1 - easeInOutCubic(norm(t, 0.80, 0.98)) * 0.22;
    const targetSegs = Math.max(1, Math.round((lg.pct / maxPct) * segCount));
    const litSegs = Math.round(targetSegs * charge * decay);

    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.font = `600 12px ${{MONO}}`;
    ctx.fillStyle = SILK;
    ctx.fillText(lg.code, L_X0, ry + 7);

    // Individual physical SMD LED bargraph segments!
    for (let s = 0; s < segCount; s++) {{
      const sx = L_BAR_X + s * (segW + segGap);
      if (s < litSegs) {{
        ctx.fillStyle = (i === 0) ? '#d6ffe0' : (i === 1 ? '#5ce67e' : (i < 4 ? '#2ab85c' : '#1a7d43'));
        if (s === litSegs - 1 && charge < 0.99) ctx.fillStyle = PULSE_GOLD;
      }} else {{
        ctx.fillStyle = '#141d19';
      }}
      ctx.fillRect(sx, ry, segW, 13);
    }}

    ctx.textAlign = 'right';
    ctx.font = `500 11.5px ${{MONO}}`;
    ctx.fillStyle = charge > 0.2 ? '#c5d8cc' : SILK_DIM;
    ctx.fillText(`${{lg.pct.toFixed(1)}}%`, L_BAR_X + L_BAR_W + 58, ry + 7);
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
        sheet = WORK_DIR / "pcb_keyframes.png"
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
    out_gif = ASSETS_DIR / "board.gif"
    vf_scale = f"fps={FPS},scale={OUT_W}:{OUT_H}:flags=lanczos"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%03d.png"),
            "-vf", f"{vf_scale},palettegen=max_colors=80:reserve_transparent=0:stats_mode=diff",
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
    print(f"Snapped {n} slot(s) {old} -> (13, 17, 23) | board.gif: {len(data)/(1024*1024):.2f} MB")


if __name__ == "__main__":
    main()
