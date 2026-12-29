#!/usr/bin/env python3
"""Render a Studio Dumbar / OpenAI GPT-5 / Anthropic Opus inspired launch film
for None116 (assets/launch.gif).

Zero AI slop: no glows, no gradients, no particles, no sparkle stars, no '//',
no corner brackets, no blinking status dots, no fake HUD, no card-box soup.

Pure flat solid architectural typography, sharp masked reveals, hard editorial
cuts, dark/warm-paper polarity inversion (#0d1117 <-> #f4f2ec), and one muted
terracotta accent (#d46a46). The entire viewport IS the chart.

8.0s seamless loop, 160 frames @ 20 fps.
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
WORK_DIR = ROOT.parent / "launch_build"

OUT_W = 820
OUT_H = 420
RENDER_W = 1230   # 1.5x crisp supersampling
RENDER_H = 630
FPS = 20
TOTAL_FRAMES = 160  # 8.00s crisp kinetic rhythm

KEYFRAMES = [10, 32, 58, 86, 118, 146]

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
    top4 = raw_langs[:4]
    rest = sum(v for _, v in raw_langs[4:])
    langs = [
        {"name": name, "pct": round(b / tot_b * 100.0, 1), "frac": b / tot_b}
        for name, b in top4
    ]
    if rest > 0:
        langs.append({"name": "Other", "pct": round(rest / tot_b * 100.0, 1), "frac": rest / tot_b})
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
const CX = W * 0.5;
const CY = H * 0.5;
const TOTAL = {TOTAL_FRAMES};
const INDICES = {json.dumps(frame_indices)};
const S = {json.dumps(stats)};

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d', {{ alpha: false }});

// Disciplined Anthropic / Studio Dumbar palette — 100% flat solid matte inks
const DARK = '#0d1117';
const SLATE = '#1c2430';
const PAPER = '#f4f2ec';      // warm archival cream (polarity inversion beat!)
const INK = '#141413';        // deep warm charcoal
const CLAY = '#d46a46';       // single muted terracotta accent
const STONE = '#b7b1a6';
const MUTED = '#7d8594';
const GRID_OFF = '#181e27';
const GRID_RAMP = ['#181e27', '#394252', '#6e788a', '#b6bdc9', '#f4f2ec'];

const SANS = "'Helvetica Neue', 'Arial Nova', 'Segoe UI', Arial, sans-serif";

const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const norm = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const easeOutExpo = t => t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
const easeInExpo = t => t === 0 ? 0 : Math.pow(2, 10 * t - 10);
const easeInOutQuart = t => t < 0.5 ? 8*t*t*t*t : 1 - Math.pow(-2*t+2, 4)/2;
const easeOutQuart = t => 1 - Math.pow(1 - t, 4);

let MAX_CNT = 1;
let PEAK_C = 0, PEAK_R = 0;
for (let c = 0; c < S.weeks.length; c++) {{
  for (let r = 0; r < S.weeks[c].length; r++) {{
    const cnt = S.weeks[c][r][1];
    if (cnt > MAX_CNT) {{ MAX_CNT = cnt; PEAK_C = c; PEAK_R = r; }}
  }}
}}

function gridColor(cnt, isPeak) {{
  if (isPeak) return CLAY;
  if (cnt <= 0) return GRID_OFF;
  const q = Math.sqrt(cnt / MAX_CNT);
  if (q < 0.30) return GRID_RAMP[1];
  if (q < 0.54) return GRID_RAMP[2];
  if (q < 0.78) return GRID_RAMP[3];
  return GRID_RAMP[4];
}}

// Crisp baseline-masked reveal (classic Swiss / Studio Dumbar keynote typography!)
function maskedLine(text, x, y, font, fill, p, align='left', lineH=220, strokeOnly=false) {{
  if (p <= 0.001) return;
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, y - lineH * 0.62, W, lineH * 1.15);
  ctx.clip();
  ctx.font = font;
  ctx.textAlign = align;
  ctx.textBaseline = 'middle';
  const offY = (1 - easeOutExpo(clamp(p))) * lineH * 0.92;
  if (strokeOnly) {{
    ctx.strokeStyle = fill;
    ctx.lineWidth = 2.4;
    ctx.strokeText(text, x, y + offY);
  }} else {{
    ctx.fillStyle = fill;
    ctx.fillText(text, x, y + offY);
  }}
  ctx.restore();
}}

// Stage clip keeps rounded film card frame on Beat 3 warm-paper polarity flip
function clipStage(r=18) {{
  ctx.beginPath();
  ctx.roundRect(14, 14, W - 28, H - 28, r);
  ctx.clip();
}}

function renderFrame(fi) {{
  const t = fi / TOTAL; // [0, 1)

  // Always fill outer bleed with exact GitHub Dark #0d1117
  ctx.fillStyle = DARK;
  ctx.fillRect(0, 0, W, H);

  ctx.save();
  clipStage(16);

  // ==================================================================
  // BEAT 1 (0.00 - 0.145): STARK KEYNOTE WORDMARK SNAP
  // ==================================================================
  if (t < 0.145) {{
    ctx.fillStyle = DARK;
    ctx.fillRect(0, 0, W, H);

    const pMain = norm(t, 0.0, 0.075);
    const pSub = norm(t, 0.045, 0.10);
    const pLine = easeOutExpo(norm(t, 0.01, 0.08));

    // Tight crisp hairline accent anchor
    ctx.fillStyle = CLAY;
    ctx.fillRect(92, CY + 82, 56 * pLine, 4);

    // Monumental tight-tracked Semoof rising from baseline mask
    maskedLine('Semoof', 88, CY - 16, `700 206px ${{SANS}}`, PAPER, pMain, 'left', 260);
    maskedLine('None116', 168, CY + 82, `500 32px ${{SANS}}`, MUTED, pSub, 'left', 56);
  }}

  // ==================================================================
  // BEAT 2 (0.145 - 0.275): STUDIO DUMBAR VERTICAL DUPLICATOR WALL
  // ==================================================================
  else if (t < 0.275) {{
    const p = norm(t, 0.145, 0.275);
    const isFlash = t > 0.242; // short crisp polarity inversion cut right before Beat 3!
    ctx.fillStyle = isFlash ? CLAY : DARK;
    ctx.fillRect(0, 0, W, H);

    const rows = 7;
    const rowH = (H + 60) / rows;
    const scroll = easeInOutQuart(p) * 140;

    for (let i = 0; i < rows; i++) {{
      const dir = i % 2 === 0 ? 1 : -1;
      const y = i * rowH - 22 + rowH * 0.5;
      const isCenter = i === 3;
      const x = CX + dir * (1 - easeOutExpo(clamp(p * 2.2))) * 220 + dir * scroll * 0.25;

      ctx.save();
      ctx.font = `700 108px ${{SANS}}`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      if (isFlash) {{
        ctx.fillStyle = isCenter ? DARK : 'rgba(13,17,23,0.28)';
        ctx.fillText('Semoof  Semoof  Semoof', x, y);
      }} else if (isCenter) {{
        ctx.fillStyle = PAPER;
        ctx.fillText('Semoof  Semoof  Semoof', x, y);
      }} else {{
        ctx.strokeStyle = i % 2 === 0 ? '#2f3744' : '#232a35';
        ctx.lineWidth = 2.2;
        ctx.strokeText('Semoof  Semoof  Semoof', x, y);
      }}
      ctx.restore();
    }}
  }}

  // ==================================================================
  // BEAT 3 (0.275 - 0.455): WARM PAPER POLARITY FLIP — '2,674'
  // ==================================================================
  else if (t < 0.455) {{
    ctx.fillStyle = PAPER;
    ctx.fillRect(0, 0, W, H);

    const pNum = norm(t, 0.275, 0.365);
    const numVal = Math.round(S.total * easeOutExpo(norm(t, 0.275, 0.355)));
    const pSub = norm(t, 0.31, 0.38);

    // Oversized editorial charcoal figure on warm archival cream
    ctx.font = `700 264px ${{SANS}}`;
    ctx.fillStyle = INK;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const rise = (1 - easeOutExpo(clamp(pNum * 1.4))) * 48;
    ctx.fillText(numVal.toLocaleString('en-US'), CX, CY - 28 + rise);

    // Clean subtitle (normal lowercase, zero buzzwords)
    maskedLine(
      'contributions in the last year',
      CX, CY + 132, `500 32px ${{SANS}}`, '#5d5a53', pSub, 'center', 56
    );

    // Terracotta shutter bar wipes cleanly left->right into Beat 4 (#0d1117)!
    if (t > 0.415) {{
      const wp = easeInOutQuart(norm(t, 0.415, 0.455));
      ctx.fillStyle = CLAY;
      ctx.fillRect(0, 0, W * wp + 26, H);
      ctx.fillStyle = DARK;
      ctx.fillRect(0, 0, Math.max(0, W * wp - 10), H);
    }}
  }}

  // ==================================================================
  // BEAT 4 (0.455 - 0.63): FULL-FRAME 53x7 DENSITY WALL (REAL DATA!)
  // ==================================================================
  else if (t < 0.63) {{
    ctx.fillStyle = DARK;
    ctx.fillRect(0, 0, W, H);

    const cols = S.weeks.length;
    const rows = 7;
    const padX = 56;
    const padTop = 76;
    const padBot = 94;
    const gap = 5.5;
    const cellW = (W - padX * 2 - (cols - 1) * gap) / cols;
    const cellH = (H - padTop - padBot - (rows - 1) * gap) / rows;
    const reveal = easeOutExpo(norm(t, 0.455, 0.545));

    for (let c = 0; c < cols; c++) {{
      const distCenter = Math.abs(c / (cols - 1) - 0.5) * 2.0;
      const colP = clamp((reveal * 1.25 - distCenter * 0.65) / 0.45, 0, 1);
      if (colP <= 0.01) continue;
      for (let r = 0; r < rows; r++) {{
        const [, cnt] = S.weeks[c][r] || ['', 0];
        const isPeak = (c === PEAK_C && r === PEAK_R);
        const hCur = cellH * easeOutQuart(colP);
        const y0 = padTop + r * (cellH + gap) + (cellH - hCur) / 2;
        const x0 = padX + c * (cellW + gap);
        ctx.fillStyle = gridColor(cnt, isPeak);
        ctx.fillRect(x0, y0, cellW, hCur);
      }}
    }}

    const la = norm(t, 0.505, 0.56);
    maskedLine(
      `May 9 peak: ${{S.best_day.count}} commits`,
      padX, H - 52, `500 22px ${{SANS}}`, CLAY, la, 'left', 40
    );
    maskedLine(
      `${{S.active_days}} active days  ·  ${{S.max_streak}}-day streak`,
      W - padX, H - 52, `500 22px ${{SANS}}`, MUTED, la, 'right', 40
    );
  }}

  // ==================================================================
  // BEAT 5 (0.63 - 0.855): THE ENTIRE FRAME IS THE LANGUAGE CHART!
  // ==================================================================
  else if (t < 0.855) {{
    ctx.fillStyle = DARK;
    ctx.fillRect(0, 0, W, H);

    const pIn = easeOutExpo(norm(t, 0.63, 0.72));
    const pTxt = norm(t, 0.675, 0.745);
    const pOut = easeInExpo(norm(t, 0.815, 0.855));

    const cols = [
      {{ ...S.langs[0], bg: PAPER, fg: INK, sub: '#5c5850' }},     // JS 43.7% — warm cream monolith
      {{ ...S.langs[1], bg: SLATE, fg: PAPER, sub: '#929eb0' }},   // TS 39.3% — deep slate
      {{ ...S.langs[2], bg: CLAY, fg: PAPER, sub: '#f5d2c5' }},    // CSS 7.1% — terracotta slice
      {{ ...S.langs[3], bg: STONE, fg: INK, sub: '#4d4841' }},     // Shell 4.9% — warm stone
      {{ ...S.langs[4], bg: '#151b24', fg: PAPER, sub: MUTED }},   // Other 5.0%
    ];

    let curX = 0;
    for (let i = 0; i < cols.length; i++) {{
      const col = cols[i];
      const fullW = (i === cols.length - 1) ? (W - curX) : (W * col.frac);
      const animH = H * pIn * (1 - pOut * 0.99);
      const yTop = i % 2 === 0 ? 0 : H - animH;

      ctx.fillStyle = col.bg;
      ctx.fillRect(curX, yTop, fullW + 0.8, animH);

      // Bold poster typography right inside JS & TS architectural columns!
      if (i <= 1 && pOut < 0.35) {{
        const tx = curX + 44;
        maskedLine(
          `${{col.pct.toFixed(1)}}%`,
          tx, CY - 24, `700 108px ${{SANS}}`, col.fg, pTxt, 'left', 140
        );
        maskedLine(
          col.name,
          tx + 4, CY + 62, `600 32px ${{SANS}}`, col.sub, pTxt, 'left', 52
        );
      }}
      // Vertical clean label inside narrow CSS & Shell slices
      if ((i === 2 || i === 3) && pTxt > 0.25 && pOut < 0.2) {{
        ctx.save();
        ctx.globalAlpha = easeOutQuart(pTxt);
        ctx.translate(curX + fullW / 2, CY);
        ctx.rotate(-Math.PI / 2);
        ctx.font = `600 17px ${{SANS}}`;
        ctx.fillStyle = i === 2 ? PAPER : INK;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(`${{col.name}}  ${{col.pct.toFixed(1)}}%`, 0, 0);
        ctx.restore();
      }}
      curX += fullW;
    }}

    // Clean top whisper tying the whole poster together
    if (pTxt > 0.05 && pOut < 0.3) {{
      ctx.save();
      ctx.globalAlpha = easeOutQuart(pTxt) * (1 - pOut * 3);
      ctx.font = `600 20px ${{SANS}}`;
      ctx.fillStyle = '#5c5850';
      ctx.textAlign = 'left';
      ctx.fillText(`${{S.total_mb.toFixed(1)}} MB  ·  ${{S.repos_total}} repos`, 46, 56);
      ctx.restore();
    }}
  }}

  // ==================================================================
  // BEAT 6 (0.855 - 1.00): CALM KEYNOTE RESOLUTION -> HARD CUT TO BEAT 1
  // ==================================================================
  else {{
    ctx.fillStyle = DARK;
    ctx.fillRect(0, 0, W, H);

    const p1 = norm(t, 0.86, 0.925);
    const p2 = norm(t, 0.875, 0.94);
    const p3 = norm(t, 0.89, 0.955);
    const outWipe = t > 0.968 ? easeInOutQuart(norm(t, 0.968, 1.0)) : 0;

    // 3 quiet bold numbers balanced across the whole dark stage
    const xs = [W * 0.22, W * 0.50, W * 0.78];
    const items = [
      [`${{S.active_days}}`, 'active days', p1],
      [`${{S.max_streak}}d`, 'longest streak', p2],
      [`${{S.repos_total}}`, `${{S.repos_priv}} private`, p3],
    ];
    for (let i = 0; i < 3; i++) {{
      const [num, lbl, p] = items[i];
      maskedLine(num, xs[i], CY - 18, `700 104px ${{SANS}}`, i === 1 ? CLAY : PAPER, p, 'center', 140);
      maskedLine(lbl, xs[i], CY + 60, `500 26px ${{SANS}}`, MUTED, p, 'center', 48);
    }}

    if (outWipe > 0) {{
      ctx.fillStyle = DARK;
      ctx.fillRect(0, 0, W, H * outWipe);
    }}
  }}

  ctx.restore();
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
                if args.keyframes or received % 24 == 0 or received == len(indices):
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
        sheet = WORK_DIR / "launch_keyframes.png"
        inputs = []
        for p in kf_paths:
            inputs.extend(["-i", p])
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", *inputs,
                "-filter_complex",
                "[0:v][1:v][2:v]hstack=3[r1];[3:v][4:v][5:v]hstack=3[r2];[r1][r2]vstack=2,scale=1740:-1",
                str(sheet),
            ],
            check=True,
        )
        print(f"Saved {sheet}")
        return

    palette = WORK_DIR / "palette.png"
    out_gif = ASSETS_DIR / "launch.gif"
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
    print(f"Snapped {n} slot(s) {old} -> (13, 17, 23) | launch.gif: {len(data)/(1024*1024):.2f} MB")


if __name__ == "__main__":
    main()
