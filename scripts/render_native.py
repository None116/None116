#!/usr/bin/env python3
"""Render a clean, native GitHub Magic Move animation (dark + light).

No AI-slop costumes: exact GitHub Primer colors, native system sans font,
sentence case, zero corner brackets, zero fake telemetry, zero status dots.

Motion (7.5s seamless loop, 120 frames @ 16 fps):
  0.00-0.34  Real 53x7 GitHub green contribution graph fills in smoothly
  0.34-0.49  Every green square glides & morphs into the real language bar
  0.49-0.84  Hold clean native language breakdown + plain activity summary
  0.84-1.00  Language bar smoothly splits back into the contribution graph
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
WORK_DIR = ROOT.parent / "native_build"

OUT_W = 820
OUT_H = 340
RENDER_W = 1230   # 1.5x supersample for crisp rounded edges & text
RENDER_H = 510
FPS = 16
TOTAL_FRAMES = 120  # 7.50s seamless loop

KEYFRAMES = [6, 32, 50, 76, 106, 114]

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "bg_rgb": (13, 17, 23),
        "empty": "#161b22",
        "empty_stroke": "rgba(240,246,252,0.06)",
        "border": "#30363d",
        "divider": "#21262d",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "subtle": "#6e7681",
        "greens": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
        "langs": {
            "JavaScript": "#f1e05a",
            "TypeScript": "#3178c6",
            "CSS": "#8b6fcf",
            "Shell": "#89e051",
            "HTML": "#e34c26",
            "Python": "#3572a5",
            "PLpgSQL": "#4b83b5",
            "Other": "#8b949e",
        },
    },
    "light": {
        "bg": "#ffffff",
        "bg_rgb": (255, 255, 255),
        "empty": "#ebedf0",
        "empty_stroke": "rgba(27,31,36,0.06)",
        "border": "#d0d7de",
        "divider": "#d8dee4",
        "text": "#1f2328",
        "muted": "#656d76",
        "subtle": "#8c959f",
        "greens": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "langs": {
            "JavaScript": "#f1e05a",
            "TypeScript": "#3178c6",
            "CSS": "#663399",
            "Shell": "#89e051",
            "HTML": "#e34c26",
            "Python": "#3572a5",
            "PLpgSQL": "#336790",
            "Other": "#8c959f",
        },
    },
}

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


def load_payload() -> dict:
    s = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    c = s["contributions"]
    r = s["repos"]
    raw_langs = list(s["languages_bytes"].items())
    tot_b = max(1, sum(v for _, v in raw_langs))
    top = raw_langs[:7]
    rest = sum(v for _, v in raw_langs[7:])
    langs = [
        {
            "name": name,
            "bytes": b,
            "pct": round(b / tot_b * 100.0, 1),
            "frac": b / tot_b,
            "size": f"{b/1_000_000:.1f} MB" if b >= 1_000_000 else f"{b/1_000:.0f} KB",
        }
        for name, b in top
    ]
    if rest > 0:
        langs.append({
            "name": "Other",
            "bytes": rest,
            "pct": round(rest / tot_b * 100.0, 1),
            "frac": rest / tot_b,
            "size": f"{rest/1_000:.0f} KB",
        })
    return {
        "login": s["login"],
        "total": c["total"],
        "private_restricted": c["private_restricted"],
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


def build_html(stats: dict, theme: dict, frame_indices: list[int]) -> str:
    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"><style>body{{margin:0;background:{theme["bg"]};overflow:hidden;}}</style></head>
<body>
<canvas id="c" width="{RENDER_W}" height="{RENDER_H}"></canvas>
<script>
const W = {RENDER_W};
const H = {RENDER_H};
const TOTAL = {TOTAL_FRAMES};
const INDICES = {json.dumps(frame_indices)};
const S = {json.dumps(stats)};
const T = {json.dumps(theme)};

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

const UI = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif";
const MONTHS = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const norm = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const easeInOutCubic = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const easeOutCubic = t => 1 - Math.pow(1 - t, 3);
const easeOutQuart = t => 1 - Math.pow(1 - t, 4);

function hexToRgb(h) {{
  return [parseInt(h.slice(1,3),16), parseInt(h.slice(3,5),16), parseInt(h.slice(5,7),16)];
}}
function mixHex(h1, h2, t) {{
  const a = hexToRgb(h1), b = hexToRgb(h2);
  const r = Math.round(lerp(a[0], b[0], t));
  const g = Math.round(lerp(a[1], b[1], t));
  const bl = Math.round(lerp(a[2], b[2], t));
  return `rgb(${{r}},${{g}},${{bl}})`;
}}

// Layout geometry (generous breathing room, zero heavy card border)
const PAD_X = 64;
const CONTENT_W = W - PAD_X * 2;

// 53x7 native GitHub contribution graph layout
const COLS = 53;
const ROWS = 7;
const LABEL_LEFT = 48;
const CELL_GAP = 4.6;
const CELL_SZ = (CONTENT_W - LABEL_LEFT - (COLS - 1) * CELL_GAP) / COLS;
const CELL_STEP = CELL_SZ + CELL_GAP;
const GRID_X0 = PAD_X + LABEL_LEFT;
const GRID_Y0 = 162;
const GRID_H = ROWS * CELL_STEP - CELL_GAP;

let MAX_CNT = 1;
for (const wk of S.weeks) for (const [, cnt] of wk) if (cnt > MAX_CNT) MAX_CNT = cnt;

function levelFor(cnt) {{
  if (cnt <= 0) return 0;
  const r = Math.sqrt(cnt / MAX_CNT);
  if (r < 0.30) return 1;
  if (r < 0.54) return 2;
  if (r < 0.78) return 3;
  return 4;
}}

// Precompute month labels matching real GitHub layout
const MONTH_LABELS = [];
let prevYm = '';
let lastLabelCol = -10;
for (let c = 0; c < COLS; c++) {{
  const wk = S.weeks[c] || [];
  if (!wk.length) continue;
  const ym = wk[0][0].slice(0, 7);
  if (ym !== prevYm && c - lastLabelCol >= 3) {{
    prevYm = ym;
    lastLabelCol = c;
    const m = parseInt(ym.slice(5, 7), 10);
    if (c < COLS - 2) MONTH_LABELS.push({{ text: MONTHS[m], x: GRID_X0 + c * CELL_STEP }});
  }}
}}

// Precompute language stacked bar segments
const BAR_X0 = PAD_X;
const BAR_Y0 = 168;
const BAR_W = CONTENT_W;
const BAR_H = 18;
const BAR_GAP = 3;

let curBx = BAR_X0;
const SEGMENTS = S.langs.map((lg, i) => {{
  const rawW = lg.frac * (BAR_W - BAR_GAP * (S.langs.length - 1));
  const w = Math.max(6, rawW);
  const seg = {{
    ...lg,
    x: curBx,
    w: (i === S.langs.length - 1) ? Math.max(6, BAR_X0 + BAR_W - curBx) : w,
    color: T.langs[lg.name] || T.langs.Other,
  }};
  curBx += w + BAR_GAP;
  return seg;
}});

// Build all 371 calendar cells and assign each active square a Magic Move destination inside the stacked language bar!
const CELLS = [];
const ACTIVE = [];
for (let c = 0; c < COLS; c++) {{
  for (let r = 0; r < ROWS; r++) {{
    const wk = S.weeks[c] || [];
    const [dt, cnt] = wk[r] || ['', 0];
    const lvl = levelFor(cnt);
    const cell = {{
      c, r, dt, cnt, lvl,
      x: GRID_X0 + c * CELL_STEP,
      y: GRID_Y0 + r * CELL_STEP,
      green: T.greens[lvl],
    }};
    CELLS.push(cell);
    if (cnt > 0) ACTIVE.push(cell);
  }}
}}

// Distribute active squares proportionally along the language bar (left-to-right order -> silky laminar glide!)
ACTIVE.sort((a, b) => (a.x - b.x) || (a.y - b.y));
let cumFrac = 0;
const SEG_BOUNDS = SEGMENTS.map(seg => {{
  const start = cumFrac;
  cumFrac += seg.frac;
  return {{ ...seg, start, end: cumFrac }};
}});

ACTIVE.forEach((cell, i) => {{
  const u = (i + 0.5) / ACTIVE.length;
  let seg = SEG_BOUNDS[SEG_BOUNDS.length - 1];
  for (const b of SEG_BOUNDS) {{
    if (u <= b.end) {{ seg = b; break; }}
  }}
  const localU = clamp((u - seg.start) / Math.max(1e-4, seg.end - seg.start));
  const targetW = Math.max(8, seg.w * 0.22);
  cell.tx = clamp(seg.x + localU * (seg.w - Math.min(seg.w, targetW)), seg.x, seg.x + seg.w - 4);
  cell.ty = BAR_Y0;
  cell.tw = Math.min(seg.w, targetW);
  cell.th = BAR_H;
  cell.tcolor = seg.color;
  cell.stagger = (cell.c / COLS) * 0.08 + (cell.r / ROWS) * 0.025;
}});

function drawRoundRect(x, y, w, h, r) {{
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, rad);
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1)

  ctx.fillStyle = T.bg;
  ctx.fillRect(0, 0, W, H);

  // Morph progress: 0 = contribution graph, 1 = language breakdown
  let morph = 0;
  if (t < 0.34) morph = 0;
  else if (t < 0.49) morph = easeInOutCubic(norm(t, 0.34, 0.49));
  else if (t < 0.84) morph = 1;
  else morph = 1 - easeInOutCubic(norm(t, 0.84, 0.985));

  // Initial gentle wave reveal of contributions during 0.00 -> 0.14 (seamless because end of loop resets to empty? NO: keep graph visible or smooth ripple!)
  // Keep frame 0 identical to frame 119: all cells visible in wave settle!
  const wave = (t < 0.34)
    ? lerp(-0.08, 1.18, easeOutCubic(norm(t, 0.0, 0.18)))
    : 2.0;

  // Subtle brightness ripple across green graph during hold (0.14 -> 0.33)
  const ripplePos = (t >= 0.14 && t <= 0.33) ? lerp(-0.1, 1.15, norm(t, 0.14, 0.33)) : -1;

  // ── HEADER (clean native GitHub typography, no chrome) ──
  ctx.textBaseline = 'alphabetic';
  ctx.textAlign = 'left';
  ctx.font = `600 32px ${{UI}}`;
  ctx.fillStyle = T.text;
  ctx.fillText('Semoof', PAD_X, 78);
  const nameW = ctx.measureText('Semoof').width;
  ctx.font = `400 22px ${{UI}}`;
  ctx.fillStyle = T.muted;
  ctx.fillText(`  @${{S.login}}`, PAD_X + nameW, 78);

  // Right-aligned dynamic title smoothly crossfading between graph & languages
  ctx.textAlign = 'right';
  ctx.font = `400 21px ${{UI}}`;
  ctx.fillStyle = T.text;
  const gTitleA = 1 - clamp(morph * 2);
  const lTitleA = clamp((morph - 0.5) * 2);
  if (gTitleA > 0.01) {{
    ctx.globalAlpha = gTitleA;
    ctx.fillText(
      `${{S.total.toLocaleString('en-US')}} contributions in the last year`,
      W - PAD_X,
      78 - (1 - gTitleA) * 10
    );
  }}
  if (lTitleA > 0.01) {{
    ctx.globalAlpha = lTitleA;
    ctx.fillText(
      `${{S.total_mb.toFixed(1)}} MB across ${{S.repos_total}} repositories`,
      W - PAD_X,
      78 + (1 - lTitleA) * 10
    );
  }}
  ctx.globalAlpha = 1;

  // Quiet GitHub divider line
  ctx.strokeStyle = T.divider;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(PAD_X, 104);
  ctx.lineTo(W - PAD_X, 104);
  ctx.stroke();

  // ── CALENDAR LABELS & EMPTY SOCKETS (fade cleanly during morph) ──
  const graphChromeA = 1 - easeOutCubic(norm(morph, 0.0, 0.55));
  if (graphChromeA > 0.01) {{
    ctx.globalAlpha = graphChromeA;
    ctx.font = `400 14.5px ${{UI}}`;
    ctx.fillStyle = T.muted;
    ctx.textAlign = 'left';
    for (const ml of MONTH_LABELS) {{
      ctx.fillText(ml.text, ml.x, GRID_Y0 - 16);
    }}
    ctx.textAlign = 'right';
    ctx.fillText('Mon', GRID_X0 - 12, GRID_Y0 + 1 * CELL_STEP + CELL_SZ - 1.5);
    ctx.fillText('Wed', GRID_X0 - 12, GRID_Y0 + 3 * CELL_STEP + CELL_SZ - 1.5);
    ctx.fillText('Fri', GRID_X0 - 12, GRID_Y0 + 5 * CELL_STEP + CELL_SZ - 1.5);

    // Draw empty cells
    for (const cell of CELLS) {{
      drawRoundRect(cell.x, cell.y, CELL_SZ, CELL_SZ, 3.2);
      ctx.fillStyle = T.empty;
      ctx.fill();
      ctx.strokeStyle = T.empty_stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }}

    // Bottom graph footer + real GitHub Less/More legend
    const footY = GRID_Y0 + GRID_H + 54;
    ctx.textAlign = 'left';
    ctx.font = `400 15.5px ${{UI}}`;
    ctx.fillStyle = T.muted;
    ctx.fillText(
      `${{S.active_days}} active days  ·  ${{S.max_streak}}-day longest streak  ·  ${{S.repos_priv}} private, ${{S.repos_pub}} public`,
      GRID_X0, footY
    );

    // Legend right
    const legSz = CELL_SZ * 0.92;
    const legGap = 4.5;
    const legRight = W - PAD_X;
    ctx.textAlign = 'right';
    ctx.font = `400 13.5px ${{UI}}`;
    ctx.fillStyle = T.muted;
    ctx.fillText('More', legRight, footY - 1);
    let lx = legRight - 44 - 5 * (legSz + legGap);
    ctx.fillText('Less', lx - 10, footY - 1);
    for (let i = 0; i < 5; i++) {{
      drawRoundRect(lx + i * (legSz + legGap), footY - legSz + 1, legSz, legSz, 3);
      ctx.fillStyle = T.greens[i];
      ctx.fill();
      ctx.strokeStyle = T.empty_stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }}
    ctx.globalAlpha = 1;
  }}

  // ── MAGIC MOVE: Active contribution squares morph into language bar! ──
  const barSolidA = easeOutCubic(norm(morph, 0.92, 1.0));
  for (const cell of ACTIVE) {{
    // Staggered local morph curve for fluid wave motion
    let m;
    if (t >= 0.34 && t < 0.49) {{
      m = easeInOutCubic(norm(t, 0.34 + cell.stagger * 0.55, 0.455 + cell.stagger * 0.30));
    }} else if (t >= 0.84) {{
      m = 1 - easeInOutCubic(norm(t, 0.84 + (0.105 - cell.stagger) * 0.55, 0.955 + (0.105 - cell.stagger) * 0.25));
    }} else {{
      m = morph;
    }}

    // Gentle vertical arc so squares glide like cards in space, not flat sliding
    const arc = Math.sin(m * Math.PI) * ((cell.r - 3) * 8 - 18);
    const x = lerp(cell.x, cell.tx, m);
    const y = lerp(cell.y, cell.ty, m) + arc;
    const w = lerp(CELL_SZ, cell.tw, m);
    const h = lerp(CELL_SZ, cell.th, m);
    const r = lerp(3.2, 2.0, m);

    // Subtle wave scale bump when playhead passes across green graph
    let boost = 0;
    if (ripplePos >= 0) {{
      const dist = Math.abs(cell.c / COLS - ripplePos);
      boost = Math.max(0, 1 - dist / 0.08) * 0.28;
    }}

    ctx.globalAlpha = 1 - barSolidA;
    ctx.fillStyle = m < 0.02
      ? (boost > 0.01 ? mixHex(cell.green, T.greens[4], boost * 1.4) : cell.green)
      : mixHex(cell.green, cell.tcolor, easeInOutCubic(m));
    drawRoundRect(x, y, w, h, r);
    ctx.fill();
  }}
  ctx.globalAlpha = 1;

  // ── CLEAN SOLID STACKED LANGUAGE BAR (exact GitHub style!) ──
  if (barSolidA > 0.01) {{
    ctx.save();
    ctx.globalAlpha = barSolidA;
    // Rounded full-bar clip matching GitHub sidebar language meter
    drawRoundRect(BAR_X0, BAR_Y0, BAR_W, BAR_H, BAR_H / 2);
    ctx.clip();
    for (const seg of SEGMENTS) {{
      ctx.fillStyle = seg.color;
      ctx.fillRect(seg.x, BAR_Y0, seg.w, BAR_H);
    }}
    ctx.restore();
  }}

  // ── LANGUAGE LEGEND (clean native GitHub dot + name + % + size) ──
  const legendA = easeOutQuart(norm(morph, 0.56, 0.92));
  if (legendA > 0.01) {{
    ctx.save();
    ctx.globalAlpha = legendA;
    const lyShift = (1 - legendA) * 16;
    const colW = CONTENT_W / 4;

    for (let i = 0; i < SEGMENTS.length; i++) {{
      const seg = SEGMENTS[i];
      const ci = i % 4;
      const ri = Math.floor(i / 4);
      const lx = PAD_X + ci * colW;
      const ly = BAR_Y0 + 60 + ri * 52 + lyShift;

      ctx.fillStyle = seg.color;
      ctx.beginPath();
      ctx.arc(lx + 7, ly - 5.5, 7, 0, Math.PI * 2);
      ctx.fill();

      ctx.textAlign = 'left';
      ctx.font = `600 18px ${{UI}}`;
      ctx.fillStyle = T.text;
      ctx.fillText(seg.name, lx + 23, ly);

      ctx.font = `400 15.5px ${{UI}}`;
      ctx.fillStyle = T.muted;
      ctx.fillText(`${{seg.pct.toFixed(1)}}%  ·  ${{seg.size}}`, lx + 23, ly + 23);
    }}

    // Bottom quiet stats summary line matching graph footer height
    ctx.strokeStyle = T.divider;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(PAD_X, GRID_Y0 + GRID_H + 18);
    ctx.lineTo(W - PAD_X, GRID_Y0 + GRID_H + 18);
    ctx.stroke();

    const footY = GRID_Y0 + GRID_H + 54;
    ctx.font = `400 15.5px ${{UI}}`;
    ctx.fillStyle = T.muted;
    ctx.textAlign = 'left';
    ctx.fillText(
      `${{S.total.toLocaleString('en-US')}} contributions  ·  ${{S.active_days}} active days  ·  ${{S.max_streak}}-day streak`,
      PAD_X, footY
    );
    ctx.textAlign = 'right';
    ctx.fillText(
      `Peak day: ${{S.best_day.count}} commits (May 9)`,
      W - PAD_X, footY
    );
    ctx.restore();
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


def render_theme(stats: dict, theme_name: str, keyframes_only: bool) -> None:
    theme = THEMES[theme_name]
    tdir = WORK_DIR / theme_name
    frames_dir = tdir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    indices = KEYFRAMES if keyframes_only else list(range(TOTAL_FRAMES))
    html = build_html(stats, theme, indices)
    (tdir / "index.html").write_text(html, encoding="utf-8")

    done_evt = threading.Event()
    errors: list[str] = []
    received = 0

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):
            pass

        def do_GET(self):
            if self.path == "/" or self.path.startswith("/index.html"):
                body = (tdir / "index.html").read_bytes()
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
                if keyframes_only or received % 24 == 0 or received == len(indices):
                    print(f"[{theme_name}] frame {idx:03d} ({received}/{len(indices)})", flush=True)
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
        raise SystemExit(f"[{theme_name}] timed out")
    if errors:
        raise SystemExit(f"[{theme_name}] error: {errors[0]}")
    print(f"[{theme_name}] rendered {received} frame(s) in {time.time() - t0:.1f}s", flush=True)

    if keyframes_only:
        kf_paths = [str(frames_dir / f"frame_{k:03d}.png") for k in KEYFRAMES]
        sheet = WORK_DIR / f"keyframes_{theme_name}.png"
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
        print(f"Saved {sheet}")
        return

    palette = tdir / "palette.png"
    out_gif = ASSETS_DIR / f"profile-{theme_name}.gif"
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
            "-lavfi", f"{vf_scale}[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle",
            "-loop", "0",
            str(out_gif),
        ],
        check=True,
    )

    # Snap outer background slot strictly to exact #0d1117 / #ffffff
    target_rgb = theme["bg_rgb"]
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
            data[i:i + 3] = bytes(target_rgb)
            n += 1
    out_gif.write_bytes(data)
    print(f"[{theme_name}] snapped {n} slot(s) {old} -> {target_rgb} | {out_gif.name}: {len(data)/(1024*1024):.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keyframes", action="store_true")
    parser.add_argument("--theme", choices=["dark", "light", "both"], default="both")
    args = parser.parse_args()

    stats = load_payload()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    themes = ["dark", "light"] if args.theme == "both" else [args.theme]
    for name in themes:
        render_theme(stats, name, args.keyframes)


if __name__ == "__main__":
    main()
