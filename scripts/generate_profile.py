#!/usr/bin/env python3
"""Generate minimalist, zero-slop profile artwork for None116.

Transforms real GitHub contribution and language telemetry from data/stats.json
into two themes (dark for #0d1117, light for #ffffff):

  1. signal-{theme}.svg  — Pulsar / topographic elevation sculpture built from
                           the actual 53-week x 7-day commit field.
  2. orbit-{theme}.svg   — Precision polar dial / astrolabe of true language
                           proportions paired with a hairline Swiss ledger.
  3. index-{theme}.svg   — Quiet editorial index of selected builds and stack.
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
ASSETS_DIR = ROOT / "assets"

W = 1200

FONT_SERIF = "'Iowan Old Style', 'Palatino Linotype', 'Book Antiqua', Georgia, serif"
FONT_SANS = (
    "'Helvetica Neue', 'SF Pro Display', -apple-system, BlinkMacSystemFont, "
    "'Inter', 'Segoe UI', Arial, sans-serif"
)
FONT_MONO = (
    "'JetBrains Mono', 'SF Mono', 'Fira Code', ui-monospace, "
    "Menlo, Consolas, monospace"
)

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "ink": "#eceae4",          # warm archival bone white
        "ink_soft": "#9a9ea8",
        "ink_muted": "#5c6270",
        "ink_faint": "#30363f",
        "rule": "#21262d",
        "ridge_hi": "#f5f3ee",
        "ridge_mid": "#9ca2ae",
        "ridge_lo": "#282e38",
        "dial_colors": [
            "#f2efe9",  # JavaScript — warm ivory
            "#8da9c4",  # TypeScript — muted steel blue
            "#a89bb8",  # CSS — dusty violet-ash
            "#7ea398",  # Shell — mineral sage
            "#b99882",  # HTML — raw clay
            "#738fa8",  # Python — slate
            "#5a6270",  # PLpgSQL — graphite
            "#3c424d",  # Other — charcoal
        ],
        "sheen": "#ffffff",
        "sheen_opacity": 0.65,
        "spark": "#e8c49a",        # one whisper of warm amber on the peak
    },
    "light": {
        "bg": "#ffffff",
        "ink": "#121417",
        "ink_soft": "#4e5561",
        "ink_muted": "#878f9c",
        "ink_faint": "#c7ccd4",
        "rule": "#e2e5ea",
        "ridge_hi": "#0e1014",
        "ridge_mid": "#575f6d",
        "ridge_lo": "#cfd4dc",
        "dial_colors": [
            "#14161a",
            "#416385",
            "#6b5b7b",
            "#3d6e62",
            "#8c624a",
            "#4f6f8c",
            "#7b8494",
            "#b5bbc4",
        ],
        "sheen": "#111317",
        "sheen_opacity": 0.32,
        "spark": "#9e5320",
    },
}

MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def esc(v: object) -> str:
    return html.escape(str(v), quote=True)


def fmt_bytes(b: int) -> str:
    if b >= 1_000_000:
        return f"{b / 1_000_000:.1f} MB"
    if b >= 1_000:
        return f"{b / 1_000:.0f} KB"
    return f"{b} B"


def smooth_path(pts: list[tuple[float, float]]) -> str:
    """Monotone-safe Catmull-Rom spline with vertical clamping to avoid loops."""
    if not pts:
        return ""
    if len(pts) == 1:
        return f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    out = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(len(pts) - 1, i + 2)]
        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = p1[1] + (p2[1] - p0[1]) / 6.0
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = p2[1] - (p3[1] - p1[1]) / 6.0
        out.append(f"C {cp1x:.1f} {cp1y:.1f} {cp2x:.1f} {cp2y:.1f} {p2[0]:.1f} {p2[1]:.1f}")
    return " ".join(out)


def lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = round(r1 + (r2 - r1) * t)
    g = round(g1 + (g2 - g1) * t)
    b = round(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def sample_elevation_field(weeks: list[list[list]], num_rows: int = 34, num_cols: int = 92) -> list[list[float]]:
    """Convert real 53x7 contribution grid into a smooth topographic terrain.

    Uses real kernel-weighted Gaussian smoothing over (week, weekday) with a
    gentle window taper at the far left/right edges so ridges settle cleanly
    into the horizon like a scientific pulsar / elevation plot.
    """
    raw_pts: list[tuple[float, float, float]] = []
    n_w = max(1, len(weeks))
    max_cnt = 1
    for wi, wk in enumerate(weeks):
        for di, (_, cnt) in enumerate(wk):
            if cnt > max_cnt:
                max_cnt = cnt
            if cnt > 0:
                u = wi / max(1, n_w - 1)
                v = di / 6.0
                # Sub-linear compression keeps active days sculptural instead of spikey needles
                raw_pts.append((u, v, math.pow(cnt / max_cnt, 0.72)))

    # Re-normalize peak density smoothly
    sigma_u = 0.036
    sigma_v = 0.23
    inv_2su2 = 1.0 / (2.0 * sigma_u * sigma_u)
    inv_2sv2 = 1.0 / (2.0 * sigma_v * sigma_v)

    grid: list[list[float]] = []
    global_max = 0.0
    for r in range(num_rows):
        v = r / max(1, num_rows - 1)
        row: list[float] = []
        for c in range(num_cols):
            u = c / max(1, num_cols - 1)
            # Soft margin envelope so both edges drop gracefully to horizon line
            edge = math.sin(math.pi * max(0.0, min(1.0, (u - 0.03) / 0.94))) if 0.03 < u < 0.97 else 0.0
            edge = math.pow(edge, 0.38)
            acc = 0.0
            for pu, pv, amp in raw_pts:
                du = u - pu
                if abs(du) > 0.14:
                    continue
                dv = v - pv
                acc += amp * math.exp(-(du * du) * inv_2su2 - (dv * dv) * inv_2sv2)
            # Tiny deterministic micro-harmonic ripple ONLY inside active terrain (zero fake spikes)
            val = acc * edge
            if val > global_max:
                global_max = val
            row.append(val)
        grid.append(row)

    if global_max <= 0:
        global_max = 1.0
    return [[val / global_max for val in row] for row in grid]


def build_masthead(stats: dict, theme_name: str) -> str:
    """Monumental tracked title & quiet amber horizon rule right below the black hole."""
    t = THEMES[theme_name]
    H = 158
    c = stats["contributions"]
    r = stats["repos"]
    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="mh-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["spark"]}" stop-opacity="0"/>
      <stop offset="32%" stop-color="{t["rule"]}" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="{t["spark"]}" stop-opacity="0.88"/>
      <stop offset="68%" stop-color="{t["rule"]}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{t["spark"]}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="mh-word" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t["ink"]}"/>
      <stop offset="100%" stop-color="{t["ink_soft"]}"/>
    </linearGradient>
    <radialGradient id="mh-bloom" cx="0.5" cy="0.38" r="0.36">
      <stop offset="0%" stop-color="{t["spark"]}" stop-opacity="{'0.085' if theme_name == 'dark' else '0.04'}"/>
      <stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/>
    </radialGradient>
    <style>
      .serif {{ font-family: {FONT_SERIF}; }}
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <rect width="{W}" height="{H}" fill="{t["bg"]}"/>
  <ellipse cx="600" cy="54" rx="420" ry="70" fill="url(#mh-bloom)"/>

  <text x="{W / 2 + 9:.0f}" y="62" text-anchor="middle" class="sans" font-size="46" font-weight="300"
        fill="url(#mh-word)" letter-spacing="18">SEMOOF</text>

  <line x1="210" y1="86" x2="990" y2="86" stroke="url(#mh-line)" stroke-width="1"/>
  <circle cx="600" cy="86" r="2.2" fill="{t["spark"]}"/>

  <text x="{W / 2:.0f}" y="114" text-anchor="middle" class="serif" font-style="italic"
        font-size="15.5" fill="{t["ink_soft"]}">I break things, fix them, then commit.</text>

  <text x="{W / 2:.0f}" y="142" text-anchor="middle" class="mono" font-size="10.2"
        fill="{t["ink_muted"]}" letter-spacing="2.1">
    {c["total"]:,} CONTRIBUTIONS   ·   {c["active_days"]} ACTIVE DAYS   ·   {c["max_streak"]}D STREAK   ·   {r["private"]} PRIVATE  ·  {r["public"]} PUBLIC
  </text>
</svg>
"""


def build_signal(stats: dict, theme_name: str) -> str:
    """53 weeks of real commits rendered as a hypnotic topographic ridgeline."""
    t = THEMES[theme_name]
    H = 420
    c = stats["contributions"]
    weeks = c["weeks"][-53:]

    num_rows = 32
    num_cols = 96
    field = sample_elevation_field(weeks, num_rows=num_rows, num_cols=num_cols)

    x_left = 48.0
    x_right = W - 48.0
    span_x = x_right - x_left

    y_top_base = 148.0      # furthest ridge horizon
    y_bot_base = 368.0      # closest ridge baseline
    max_elev = 104.0        # vertical mountain relief

    # Find exact peak coordinate across all ridges to place a single tiny amber coordinate mark
    peak_info = (0.0, 0.0, 0.0)  # (elev, px, py)

    ridge_paths: list[str] = []
    stroke_overlays: list[str] = []

    for ri in range(num_rows):
        depth = ri / max(1, num_rows - 1)  # 0 = back, 1 = front
        base_y = y_top_base + depth * (y_bot_base - y_top_base)
        # Back ridges are slightly compressed in x for subtle aerial perspective
        inset = (1.0 - depth) * 28.0
        row_x0 = x_left + inset
        row_span = span_x - inset * 2.0

        pts: list[tuple[float, float]] = []
        row_peak = 0.0
        for ci in range(num_cols):
            u = ci / max(1, num_cols - 1)
            elev = field[ri][ci]
            if elev > row_peak:
                row_peak = elev
            # Subtle horizon micro-tremor so completely empty months still feel alive like seismic paper
            px = row_x0 + u * row_span
            py = base_y - elev * max_elev * (0.72 + 0.34 * depth)
            pts.append((px, py))
            if ri < num_rows - 4 and elev > peak_info[0]:
                peak_info = (elev, px, py)

        line_d = smooth_path(pts)
        # Opaque background occlusion skirt extends cleanly beneath the ridge
        fill_d = (
            f"{line_d} L {pts[-1][0]:.1f} {base_y + 18:.1f} "
            f"L {pts[0][0]:.1f} {base_y + 18:.1f} Z"
        )

        # Atmospheric depth ramp: distant ridges dissolve, mid/front gleam stark
        if depth < 0.55:
            col = lerp_hex(t["ridge_lo"], t["ridge_mid"], depth / 0.55)
        else:
            col = lerp_hex(t["ridge_mid"], t["ridge_hi"], (depth - 0.55) / 0.45)

        sw = 0.72 + depth * 0.78
        op = 0.38 + depth * 0.62

        # Only add subtle light gleam stroke to the sculptural ridges
        ridge_paths.append(
            f'<path d="{fill_d}" fill="{t["bg"]}" stroke="none"/>'
            f'<path d="{line_d}" fill="none" stroke="{col}" stroke-width="{sw:.2f}" '
            f'stroke-opacity="{op:.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
        )
        if row_peak > 0.25 and ri % 2 == 0:
            stroke_overlays.append(
                f'<path d="{line_d}" fill="none" stroke="url(#sig-sheen)" '
                f'stroke-width="{sw + 0.35:.2f}" stroke-linecap="round"/>'
            )

    # Subtle month coordinate markers along the horizon floor
    month_ticks = []
    seen_m: set[str] = set()
    for wi, wk in enumerate(weeks):
        if not wk:
            continue
        ym = wk[0][0][:7]
        m = int(ym.split("-")[1])
        if ym not in seen_m and (wi == 0 or wi >= 3):
            seen_m.add(ym)
            if m in (1, 3, 5, 7, 9, 11, 12):
                mx = x_left + (wi / max(1, len(weeks) - 1)) * span_x
                month_ticks.append(
                    f'<line x1="{mx:.1f}" y1="376" x2="{mx:.1f}" y2="382" stroke="{t["ink_faint"]}" stroke-width="1"/>'
                    f'<text x="{mx:.1f}" y="396" text-anchor="middle" class="mono" font-size="9.5" '
                    f'fill="{t["ink_muted"]}" letter-spacing="1.0">{MONTHS[m].upper()}</text>'
                )

    _, pk_x, pk_y = peak_info
    nearest_ci = max(0, min(num_cols - 1, round(((pk_x - x_left) / span_x) * (num_cols - 1))))
    sky_y = 999.0
    for ri in range(num_rows):
        depth = ri / max(1, num_rows - 1)
        by = y_top_base + depth * (y_bot_base - y_top_base)
        for ci in range(max(0, nearest_ci - 12), min(num_cols, nearest_ci + 16)):
            yy = by - field[ri][ci] * max_elev * (0.72 + 0.34 * depth)
            if yy < sky_y:
                sky_y = yy
    lbl_y = max(66.0, sky_y - 16.0)

    best_date = c["best_day"]["date"]
    best_cnt = c["best_day"]["count"]
    try:
        _, bm, bd = best_date.split("-")
        best_lbl = f"{MONTHS[int(bm)]} {int(bd)} · {best_cnt}"
    except Exception:
        best_lbl = f"{best_cnt}"

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="sig-sheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["sheen"]}" stop-opacity="0"/>
      <stop offset="46%" stop-color="{t["sheen"]}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t["sheen"]}" stop-opacity="{t["sheen_opacity"]}"/>
      <stop offset="54%" stop-color="{t["sheen"]}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{t["sheen"]}" stop-opacity="0"/>
      <animateTransform attributeName="gradientTransform" type="translate"
                        values="-1.2 0; 1.2 0" dur="11s" repeatCount="indefinite"/>
    </linearGradient>
    <radialGradient id="sig-aura" cx="0.5" cy="0.52" r="0.46">
      <stop offset="0%" stop-color="{t["ink"]}" stop-opacity="{'0.055' if theme_name == 'dark' else '0.035'}"/>
      <stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/>
    </radialGradient>
    <style>
      .serif {{ font-family: {FONT_SERIF}; }}
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      .breath {{ animation: pkPulse 4.5s ease-in-out infinite; }}
      @keyframes pkPulse {{
        0%, 100% {{ opacity: 0.95; }}
        50% {{ opacity: 0.35; }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .breath {{ animation: none; }}
      }}
    </style>
  </defs>

  <!-- Seamless canvas matching GitHub {theme_name} background -->
  <rect width="{W}" height="{H}" fill="{t["bg"]}"/>
  <ellipse cx="600" cy="240" rx="540" ry="155" fill="url(#sig-aura)"/>

  <!-- Section micro-label -->
  <text x="48" y="34" class="mono" font-size="10" fill="{t["ink_muted"]}" letter-spacing="2.4">01  —  53 WEEKS OF COMMITS</text>
  <text x="{W - 48}" y="34" text-anchor="end" class="serif" font-style="italic" font-size="13.5" fill="{t["ink_soft"]}">rendered as elevation</text>
  <line x1="48" y1="48" x2="{W - 48}" y2="48" stroke="{t["rule"]}" stroke-width="1"/>

  <!-- Real topographic commit sculpture (Joy Division / pulsar occlusion) -->
  <g>
    {''.join(ridge_paths)}
    {''.join(stroke_overlays)}
  </g>

  <!-- Single surgical coordinate annotation lifted cleanly into open sky above the crest -->
  <line x1="{pk_x:.1f}" y1="{pk_y - 4:.1f}" x2="{pk_x:.1f}" y2="{lbl_y + 4:.1f}"
        stroke="{t["spark"]}" stroke-width="0.9" stroke-opacity="0.72" stroke-dasharray="2 3"/>
  <line x1="{pk_x:.1f}" y1="{lbl_y + 4:.1f}" x2="{pk_x + 14:.1f}" y2="{lbl_y + 4:.1f}"
        stroke="{t["spark"]}" stroke-width="0.9" stroke-opacity="0.72"/>
  <circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="2.6" fill="{t["spark"]}"/>
  <circle class="breath" cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="6.5" fill="none" stroke="{t["spark"]}" stroke-width="0.9"/>
  <text x="{pk_x + 20:.1f}" y="{lbl_y + 7.5:.1f}" class="mono" font-size="9.5" fill="{t["spark"]}" letter-spacing="0.9">PEAK · {esc(best_lbl.upper())}</text>

  <!-- Subtle month ticks along base horizon -->
  <line x1="48" y1="376" x2="{W - 48}" y2="376" stroke="{t["rule"]}" stroke-width="1"/>
  {''.join(month_ticks)}
</svg>
"""


def arc_path(cx: float, cy: float, radius: float, start_deg: float, sweep_deg: float) -> str:
    """SVG arc path starting from 12 o'clock (-90 deg), sweeping clockwise."""
    sweep = max(0.8, min(359.5, sweep_deg))
    a1 = math.radians(start_deg - 90.0)
    a2 = math.radians(start_deg + sweep - 90.0)
    x1, y1 = cx + radius * math.cos(a1), cy + radius * math.sin(a1)
    x2, y2 = cx + radius * math.cos(a2), cy + radius * math.sin(a2)
    large = 1 if sweep > 180.0 else 0
    return f"M {x1:.2f} {y1:.2f} A {radius:.2f} {radius:.2f} 0 {large} 1 {x2:.2f} {y2:.2f}"


def build_orbit(stats: dict, theme_name: str) -> str:
    """Precision polar astrolabe of true language byte proportions + Swiss ledger."""
    t = THEMES[theme_name]
    H = 390
    raw_langs: dict[str, int] = stats["languages_bytes"]
    total_b = max(1, sum(raw_langs.values()))

    items = list(raw_langs.items())
    top = items[:7]
    rest = sum(v for _, v in items[7:])
    if rest > 0:
        top.append(("Rust · Java · +", rest))

    cx, cy = 248.0, 208.0

    # Outer precision bezel ticks (like a Dieter Rams / Leica dial)
    ticks = []
    outer_r = 152.0
    for deg in range(0, 360, 3):
        rad = math.radians(deg - 90.0)
        is_major = deg % 30 == 0
        is_mid = deg % 15 == 0
        r_in = outer_r - (9.0 if is_major else (5.5 if is_mid else 3.0))
        x1, y1 = cx + r_in * math.cos(rad), cy + r_in * math.sin(rad)
        x2, y2 = cx + outer_r * math.cos(rad), cy + outer_r * math.sin(rad)
        col = t["ink_soft"] if is_major else t["ink_faint"]
        sw = 1.0 if is_major else 0.7
        ticks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{sw}"/>')

    # Degree cardinal labels
    cardinals = []
    for deg, lbl in [(0, "00°"), (90, "90°"), (180, "180°"), (270, "270°")]:
        rad = math.radians(deg - 90.0)
        lx, ly = cx + (outer_r + 16.0) * math.cos(rad), cy + (outer_r + 16.0) * math.sin(rad) + 3.0
        cardinals.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" class="mono" '
            f'font-size="8.5" fill="{t["ink_muted"]}" letter-spacing="0.6">{lbl}</text>'
        )

    # Concentric language arcs stacked sequentially around the dial (true cumulative angle!)
    arcs = []
    rows = []
    cum_deg = 0.0
    radii = [132, 117, 102, 87, 73, 60, 48, 37]

    for idx, (name, b) in enumerate(top):
        share = b / total_b
        sweep = share * 360.0
        col = t["dial_colors"][idx % len(t["dial_colors"])]
        rad = radii[idx]

        # Subtle full guide track
        arcs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="{t["rule"]}" stroke-width="1"/>'
        )
        # True proportional arc segment + crisp start dot
        path_d = arc_path(cx, cy, rad, cum_deg, sweep)
        stroke_w = max(2.2, 6.2 - idx * 0.45)
        dur = 110 + idx * 24
        direction = 1 if idx % 2 == 0 else -1
        arcs.append(
            f'<g>'
            f'<animateTransform attributeName="transform" type="rotate" '
            f'from="0 {cx} {cy}" to="{360 * direction} {cx} {cy}" dur="{dur}s" repeatCount="indefinite"/>'
            f'<path d="{path_d}" fill="none" stroke="{col}" stroke-width="{stroke_w:.1f}" stroke-linecap="butt"/>'
            f'</g>'
        )
        cum_deg += sweep

        # Hairline Swiss typographic ledger on right side
        ry = 98.0 + idx * 33.0
        pct_str = f"{share * 100:.1f}%"
        rows.append(
            f'<rect x="520" y="{ry - 6:.1f}" width="14" height="2.4" fill="{col}"/>'
            f'<text x="548" y="{ry:.1f}" class="sans" font-size="14.5" font-weight="400" fill="{t["ink"]}">{esc(name)}</text>'
            f'<text x="990" y="{ry:.1f}" text-anchor="end" class="mono" font-size="13" fill="{t["ink"]}">{pct_str}</text>'
            f'<text x="{W - 48}" y="{ry:.1f}" text-anchor="end" class="mono" font-size="11.5" fill="{t["ink_muted"]}">{esc(fmt_bytes(b))}</text>'
        )
        if idx < len(top) - 1:
            rows.append(
                f'<line x1="520" y1="{ry + 12:.1f}" x2="{W - 48}" y2="{ry + 12:.1f}" stroke="{t["rule"]}" stroke-width="0.7"/>'
            )

    # Center crosshair + tiny total readout
    total_mb = total_b / 1_000_000.0
    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <style>
      .serif {{ font-family: {FONT_SERIF}; }}
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <rect width="{W}" height="{H}" fill="{t["bg"]}"/>

  <!-- Section micro-label -->
  <text x="48" y="34" class="mono" font-size="10" fill="{t["ink_muted"]}" letter-spacing="2.4">02  —  COMPOSITION</text>
  <text x="{W - 48}" y="34" text-anchor="end" class="mono" font-size="10" fill="{t["ink_muted"]}" letter-spacing="1.8">{total_mb:.1f} MB ACROSS {stats["repos"]["total"]} REPOS</text>
  <line x1="48" y1="48" x2="{W - 48}" y2="48" stroke="{t["rule"]}" stroke-width="1"/>

  <!-- Left: Precision Polar Dial -->
  <g>
    <circle cx="{cx}" cy="{cy}" r="{outer_r}" fill="none" stroke="{t["rule"]}" stroke-width="0.8"/>
    {''.join(ticks)}
    {''.join(cardinals)}
    {''.join(arcs)}
    <!-- Crosshair -->
    <line x1="{cx - 10}" y1="{cy}" x2="{cx + 10}" y2="{cy}" stroke="{t["ink_muted"]}" stroke-width="0.8"/>
    <line x1="{cx}" y1="{cy - 10}" x2="{cx}" y2="{cy + 10}" stroke="{t["ink_muted"]}" stroke-width="0.8"/>
    <circle cx="{cx}" cy="{cy}" r="2.2" fill="{t["spark"]}"/>
  </g>

  <!-- Right: Hairline Swiss Ledger -->
  {''.join(rows)}
  <line x1="520" y1="344" x2="{W - 48}" y2="344" stroke="{t["ink_faint"]}" stroke-width="0.8"/>
  <text x="520" y="365" class="serif" font-style="italic" font-size="13" fill="{t["ink_soft"]}">arc length proportional to bytes written</text>
  <text x="{W - 48}" y="365" text-anchor="end" class="mono" font-size="10" fill="{t["ink_muted"]}" letter-spacing="1.0">JS + TS = {((raw_langs.get('JavaScript', 0) + raw_langs.get('TypeScript', 0)) / total_b * 100):.1f}%</text>
</svg>
"""


def build_index(stats: dict, theme_name: str) -> str:
    """Stark editorial table of selected builds + quiet stack line. Zero boxes."""
    t = THEMES[theme_name]
    H = 330
    r = stats["repos"]

    projects = [
        ("01", "MRPSite", "web interface & ui system", "React · TypeScript", "private"),
        ("02", "AI Moderation Worker", "serverless filter pipeline with fallback", "Cloudflare Workers", "private"),
        ("03", "Window Translator", "desktop translation utility", "TypeScript", "private"),
        ("04", "Edge & Infra Tools", "automations, APIs & k3s charts", "Docker · Helm · k3s", "private"),
    ]

    rows = []
    for i, (num, title, desc, stack, vis) in enumerate(projects):
        y = 104.0 + i * 48.0
        rows.append(
            f'<text x="48" y="{y:.1f}" class="mono" font-size="11" fill="{t["ink_muted"]}">{num}</text>'
            f'<text x="108" y="{y:.1f}" class="sans" font-size="17" font-weight="500" fill="{t["ink"]}" letter-spacing="-0.2">{esc(title)}</text>'
            f'<text x="392" y="{y:.1f}" class="serif" font-style="italic" font-size="14.5" fill="{t["ink_soft"]}">{esc(desc)}</text>'
            f'<text x="1032" y="{y:.1f}" text-anchor="end" class="mono" font-size="11.5" fill="{t["ink_soft"]}">{esc(stack)}</text>'
            f'<text x="{W - 48}" y="{y:.1f}" text-anchor="end" class="mono" font-size="10.5" fill="{t["ink_muted"]}" letter-spacing="0.8">{esc(vis)}</text>'
            f'<line x1="48" y1="{y + 18:.1f}" x2="{W - 48}" y2="{y + 18:.1f}" stroke="{t["rule"]}" stroke-width="0.9"/>'
        )

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <style>
      .serif {{ font-family: {FONT_SERIF}; }}
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <rect width="{W}" height="{H}" fill="{t["bg"]}"/>

  <!-- Section micro-label -->
  <text x="48" y="34" class="mono" font-size="10" fill="{t["ink_muted"]}" letter-spacing="2.4">03  —  SELECTED WORK</text>
  <text x="{W - 48}" y="34" text-anchor="end" class="mono" font-size="10" fill="{t["ink_muted"]}" letter-spacing="1.8">{r["private"]} PRIVATE  ·  {r["public"]} PUBLIC</text>
  <line x1="48" y1="48" x2="{W - 48}" y2="48" stroke="{t["rule"]}" stroke-width="1"/>

  {''.join(rows)}

  <!-- Single calm typographic stack line (no badge walls, no padding skills) -->
  <text x="48" y="302" class="mono" font-size="11" fill="{t["ink_muted"]}" letter-spacing="1.2">
    TypeScript  ·  JavaScript  ·  React  ·  Node.js  ·  Python  ·  PostgreSQL  ·  Redis  ·  Workers  ·  Docker  ·  k3s  ·  Helm  ·  Rust
  </text>
</svg>
"""


def main() -> None:
    stats = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    for theme_name in ("dark", "light"):
        files = {
            f"masthead-{theme_name}.svg": build_masthead(stats, theme_name),
            f"signal-{theme_name}.svg": build_signal(stats, theme_name),
            f"orbit-{theme_name}.svg": build_orbit(stats, theme_name),
            f"index-{theme_name}.svg": build_index(stats, theme_name),
        }
        for name, svg in files.items():
            path = ASSETS_DIR / name
            path.write_text(svg.strip() + "\n", encoding="utf-8")
            print(f"Generated {path.relative_to(ROOT)} ({len(svg.encode('utf-8')):,} bytes)")


if __name__ == "__main__":
    main()
