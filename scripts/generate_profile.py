#!/usr/bin/env python3
"""Generate cohesive Obsidian Telemetry SVGs for None116's GitHub profile.

Reads anonymous aggregate stats from data/stats.json (never leaks private repo
names or credentials) and writes self-contained, GitHub-safe animated SVGs
into assets/.
"""

from __future__ import annotations

import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "stats.json"
ASSETS_DIR = ROOT / "assets"

W = 1200
FONT_SANS = (
    "'SF Pro Display', -apple-system, BlinkMacSystemFont, 'Inter', "
    "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
)
FONT_MONO = (
    "'JetBrains Mono', 'SF Mono', 'Fira Code', 'Cascadia Code', "
    "ui-monospace, Consolas, Menlo, monospace"
)

# Unified Obsidian Telemetry Palette
BG_CARD = "#0B0B0F"
BG_ELEV = "#111117"
BG_INNER = "#0E0E14"
BORDER = "#1F1F2B"
BORDER_HI = "#313143"
TEXT_PRI = "#F6F6FA"
TEXT_SEC = "#A1A1B4"
TEXT_MUT = "#6B6B7F"
TEXT_DIM = "#4A4A5C"

GREEN = "#34D399"
VIOLET = "#A78BFA"
SKY = "#7DD3FC"

HEAT = ["#14141C", "#2E2E3F", "#585872", "#9D9DB8", "#F4F4FA"]

# Refined muted-editorial palette for language distribution (no harsh rainbow)
LANG_COLORS = {
    "JavaScript": "#F2F2F7",
    "TypeScript": "#8FB2E6",
    "CSS": "#B09EE0",
    "Shell": "#7AC4A8",
    "HTML": "#D19E86",
    "Python": "#79A3C7",
    "PLpgSQL": "#6F788C",
    "Rust": "#C98D74",
    "Java": "#B89A72",
    "Dockerfile": "#6E8EA1",
    "Go Template": "#6CB4C4",
    "PowerShell": "#6A7BA3",
    "Other": "#525264",
}

MONTH_NAMES = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def fmt_num(n: int) -> str:
    return f"{n:,}"


def fmt_bytes(b: int) -> str:
    if b >= 1_000_000:
        return f"{b / 1_000_000:.1f} MB"
    if b >= 1_000:
        return f"{b / 1_000:.0f} KB"
    return f"{b} B"


def fmt_month_short(ym: str) -> str:
    try:
        return MONTH_NAMES[int(ym.split("-")[1])]
    except Exception:
        return ym


def fmt_date_short(iso_date: str) -> str:
    try:
        _, m, d = iso_date.split("-")
        return f"{MONTH_NAMES[int(m)]} {int(d)}"
    except Exception:
        return iso_date


def heat_level(count: int, max_count: int) -> int:
    if count <= 0:
        return 0
    if max_count <= 4:
        return min(4, count)
    # Perceptually balanced quartiles using sqrt scaling so medium days pop
    ratio = math.sqrt(count / max_count)
    if ratio < 0.30:
        return 1
    if ratio < 0.52:
        return 2
    if ratio < 0.74:
        return 3
    return 4


def catmull_rom_path(
    points: list[tuple[float, float]],
    min_y: float | None = None,
    max_y: float | None = None,
) -> str:
    """Convert polyline points into a smooth SVG cubic bezier path with optional Y clamp."""
    if not points:
        return ""
    if len(points) == 1:
        x, y = points[0]
        return f"M {x:.1f} {y:.1f}"

    def clamp_y(y: float) -> float:
        if min_y is not None:
            y = max(min_y, y)
        if max_y is not None:
            y = min(max_y, y)
        return y

    d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        p0 = points[max(0, i - 1)]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[min(len(points) - 1, i + 2)]
        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = clamp_y(p1[1] + (p2[1] - p0[1]) / 6.0)
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = clamp_y(p2[1] - (p3[1] - p1[1]) / 6.0)
        d.append(
            f"C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}"
        )
    return " ".join(d)


def icon_svg(kind: str, x: float, y: float, size: float = 16, color: str = TEXT_PRI) -> str:
    attrs = (
        f'x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round"'
    )
    paths = {
        "monitor": (
            '<rect x="3" y="4" width="18" height="12" rx="2"/>'
            '<path d="M8 20h8"/><path d="M12 16v4"/>'
        ),
        "shield": (
            '<path d="M12 3l7 3v5c0 5-3.5 8-7 10-3.5-2-7-5-7-10V6l7-3z"/>'
            '<path d="M9 12l2 2 4-5"/>'
        ),
        "translate": (
            '<path d="M4 5h8"/><path d="M8 5v12"/>'
            '<path d="M12 5c-.8 4.5-3 8-7 11"/>'
            '<path d="M14 19l3-8 3 8"/><path d="M15.2 16h3.6"/>'
        ),
        "layers": (
            '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
            '<polyline points="2 17 12 22 22 17"/>'
            '<polyline points="2 12 12 17 22 12"/>'
        ),
        "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
        "grid": (
            '<rect x="3" y="3" width="7" height="7" rx="1.5"/>'
            '<rect x="14" y="3" width="7" height="7" rx="1.5"/>'
            '<rect x="14" y="14" width="7" height="7" rx="1.5"/>'
            '<rect x="3" y="14" width="7" height="7" rx="1.5"/>'
        ),
        "code": (
            '<polyline points="16 18 22 12 16 6"/>'
            '<polyline points="8 6 2 12 8 18"/>'
        ),
        "compass": (
            '<circle cx="12" cy="12" r="9"/>'
            '<polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>'
        ),
    }
    return f'<svg {attrs}>{paths.get(kind, paths["layers"])}</svg>'


def card_frame_defs(prefix: str) -> str:
    return f"""
    <linearGradient id="{prefix}-bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#12121A"/>
      <stop offset="45%" stop-color="{BG_CARD}"/>
      <stop offset="100%" stop-color="#08080C"/>
    </linearGradient>
    <linearGradient id="{prefix}-rim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.24"/>
      <stop offset="30%" stop-color="#3B3B4F" stop-opacity="0.55"/>
      <stop offset="70%" stop-color="{BORDER}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.10"/>
    </linearGradient>
    """


def build_hero(stats: dict) -> str:
    H = 368
    c = stats["contributions"]
    r = stats["repos"]
    created_year = stats["created_at"][:4]

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("hero")}
    <linearGradient id="hero-word" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="58%" stop-color="#E2E2EC"/>
      <stop offset="100%" stop-color="#9A9AB0"/>
    </linearGradient>
    <linearGradient id="hero-accent-line" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="hero-glow-a" cx="0.22" cy="0.32" r="0.55">
      <stop offset="0%" stop-color="#DCE4FF" stop-opacity="0.12"/>
      <stop offset="60%" stop-color="#A5B4FC" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="#0B0B0F" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="hero-glow-b" cx="0.82" cy="0.38" r="0.48">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.11"/>
      <stop offset="55%" stop-color="#C4B5FD" stop-opacity="0.035"/>
      <stop offset="100%" stop-color="#0B0B0F" stop-opacity="0"/>
    </radialGradient>
    <pattern id="hero-dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="1" fill="#FFFFFF" fill-opacity="0.065"/>
    </pattern>
    <radialGradient id="hero-dot-mask-g" cx="0.5" cy="0.38" r="0.58">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="75%" stop-color="#FFFFFF" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </radialGradient>
    <mask id="hero-dot-mask">
      <rect x="0" y="46" width="{W}" height="232" fill="url(#hero-dot-mask-g)"/>
    </mask>
    <clipPath id="hero-clip">
      <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="23.25"/>
    </clipPath>
    <clipPath id="hero-stage-clip">
      <rect x="0" y="46" width="{W}" height="232"/>
    </clipPath>
    <filter id="hero-soft" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="2.5"/>
    </filter>
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      .pulse {{ animation: heroPulse 2.6s ease-in-out infinite; transform-origin: center; }}
      .spin-slow {{ animation: heroSpin 46s linear infinite; transform-origin: 968px 162px; }}
      .spin-rev {{ animation: heroSpinRev 34s linear infinite; transform-origin: 968px 162px; }}
      .drift-a {{ animation: driftA 11s ease-in-out infinite alternate; }}
      .drift-b {{ animation: driftB 13s ease-in-out infinite alternate; }}
      .tag1 {{ opacity: 1; animation: tagCycle 12s ease-in-out 0s infinite; }}
      .tag2 {{ opacity: 0; animation: tagCycle 12s ease-in-out 4s infinite; }}
      .tag3 {{ opacity: 0; animation: tagCycle 12s ease-in-out 8s infinite; }}
      .dot1 {{ opacity: 1; animation: dotCycle 12s ease-in-out 0s infinite; }}
      .dot2 {{ opacity: 0.28; animation: dotCycle 12s ease-in-out 4s infinite; }}
      .dot3 {{ opacity: 0.28; animation: dotCycle 12s ease-in-out 8s infinite; }}
      .blink {{ animation: cursorBlink 1.1s step-end infinite; }}
      @keyframes heroPulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.42; }}
      }}
      @keyframes heroSpin {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
      }}
      @keyframes heroSpinRev {{
        from {{ transform: rotate(360deg); }}
        to {{ transform: rotate(0deg); }}
      }}
      @keyframes driftA {{
        from {{ transform: translate(-12px, -6px); }}
        to {{ transform: translate(16px, 10px); }}
      }}
      @keyframes driftB {{
        from {{ transform: translate(10px, 8px); }}
        to {{ transform: translate(-14px, -8px); }}
      }}
      @keyframes tagCycle {{
        0%, 28% {{ opacity: 1; transform: translateY(0px); }}
        32%, 96% {{ opacity: 0; transform: translateY(-3px); }}
        100% {{ opacity: 1; transform: translateY(0px); }}
      }}
      @keyframes dotCycle {{
        0%, 28% {{ opacity: 1; }}
        32%, 96% {{ opacity: 0.28; }}
        100% {{ opacity: 1; }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .tag1 {{ opacity: 1; animation: none; }}
        .tag2, .tag3 {{ opacity: 0; animation: none; }}
        .dot1, .dot2, .dot3, .pulse, .spin-slow, .spin-rev, .drift-a, .drift-b {{ animation: none; }}
      }}
      @keyframes cursorBlink {{
        0%, 49% {{ opacity: 1; }}
        50%, 100% {{ opacity: 0; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#hero-clip)">
    <!-- Base Obsidian Monolith -->
    <rect width="{W}" height="{H}" fill="url(#hero-bg)"/>

    <!-- Ambient drifting optical light pools -->
    <g clip-path="url(#hero-stage-clip)">
      <ellipse class="drift-a" cx="270" cy="140" rx="430" ry="200" fill="url(#hero-glow-a)"/>
      <ellipse class="drift-b" cx="960" cy="155" rx="370" ry="190" fill="url(#hero-glow-b)"/>
      <rect x="0" y="46" width="{W}" height="232" fill="url(#hero-dots)" mask="url(#hero-dot-mask)"/>

      <!-- Minimalist Architectural Orbital Telemetry (Right Side) -->
      <g opacity="0.96">
        <circle cx="968" cy="162" r="142" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1"/>
        <circle class="spin-slow" cx="968" cy="162" r="118" stroke="#FFFFFF" stroke-opacity="0.15"
                stroke-width="1" stroke-dasharray="3 9"/>
        <circle class="spin-rev" cx="968" cy="162" r="88" stroke="#A5B4FC" stroke-opacity="0.22"
                stroke-width="1" stroke-dasharray="42 18 8 24"/>
        <circle cx="968" cy="162" r="56" stroke="#FFFFFF" stroke-opacity="0.17" stroke-width="1"/>
        <line x1="806" y1="162" x2="1130" y2="162" stroke="#FFFFFF" stroke-opacity="0.045" stroke-width="1"/>
        <line x1="968" y1="54" x2="968" y2="270" stroke="#FFFFFF" stroke-opacity="0.045" stroke-width="1"/>

        <!-- Rotating orbital nodes -->
        <g class="spin-slow">
          <circle cx="968" cy="44" r="3.2" fill="#FFFFFF"/>
          <circle cx="968" cy="44" r="7" fill="#FFFFFF" opacity="0.22" filter="url(#hero-soft)"/>
          <circle cx="1086" cy="162" r="2.2" fill="#A5B4FC" opacity="0.9"/>
        </g>
        <g class="spin-rev">
          <circle cx="880" cy="162" r="2.4" fill="#E4E4F0" opacity="0.85"/>
          <circle cx="968" cy="250" r="2" fill="#34D399" opacity="0.85"/>
        </g>

        <!-- Center crisp emblem -->
        <rect x="940" y="134" width="56" height="56" rx="16" fill="#0E0E15" stroke="#303042" stroke-width="1.2"/>
        <path d="M959 152L952 162L959 172" stroke="#F6F6FA" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M977 152L984 162L977 172" stroke="#F6F6FA" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M971 149L965 175" stroke="#A5B4FC" stroke-width="1.8" stroke-linecap="round"/>

        <!-- Subtle telemetry tags -->
        <rect x="1044" y="88" width="96" height="22" rx="11" fill="#0F0F16" stroke="#262634" stroke-width="1"/>
        <text x="1092" y="103" text-anchor="middle" class="mono" font-size="9.5" fill="{TEXT_SEC}" letter-spacing="0.8">EST. {esc(created_year)}</text>

        <rect x="786" y="216" width="110" height="22" rx="11" fill="#0F0F16" stroke="#262634" stroke-width="1"/>
        <text x="841" y="231" text-anchor="middle" class="mono" font-size="9.5" fill="{TEXT_SEC}" letter-spacing="0.8">TS · JS · K3S</text>
      </g>
    </g>

    <!-- Top Specular Accent Sheen -->
    <line x1="120" y1="1.2" x2="1080" y2="1.2" stroke="url(#hero-accent-line)" stroke-width="1.5"/>

    <!-- Top Window Bar -->
    <rect x="0" y="0" width="{W}" height="46" fill="#0D0D13" fill-opacity="0.72"/>
    <line x1="0" y1="46" x2="{W}" y2="46" stroke="{BORDER}" stroke-width="1"/>

    <circle cx="32" cy="23" r="5" fill="#2E2E3A" stroke="#454557" stroke-width="0.8"/>
    <circle cx="50" cy="23" r="5" fill="#3E3E4E" stroke="#56566C" stroke-width="0.8"/>
    <circle cx="68" cy="23" r="5" fill="#525266" stroke="#6B6B82" stroke-width="0.8"/>
    <text x="90" y="27.5" class="mono" font-size="12" fill="{TEXT_MUT}" letter-spacing="0.3">~/None116/profile</text>

    <!-- Right status pill -->
    <rect x="976" y="11" width="188" height="24" rx="12" fill="#12121A" stroke="#282836" stroke-width="1"/>
    <circle class="pulse" cx="994" cy="23" r="3.6" fill="{GREEN}"/>
    <text x="1006" y="26.8" class="mono" font-size="10.2" font-weight="600" fill="#D8D8E6" letter-spacing="1.0">BUILDING QUIETLY</text>

    <!-- Left Hero Identity -->
    <!-- Geometric S Monogram -->
    <g transform="translate(52, 86)">
      <rect x="0" y="0" width="60" height="60" rx="17" fill="#12121A" stroke="#303042" stroke-width="1.2"/>
      <rect x="4" y="4" width="52" height="52" rx="13" fill="none" stroke="#FFFFFF" stroke-opacity="0.06" stroke-width="1"/>
      <path d="M40 20H25.5C21.9 20 19 22.7 19 26C19 29.3 21.9 31.4 25.5 31.4H34.5C38.1 31.4 41 33.7 41 37C41 40.3 38.1 43 34.5 43H20"
            stroke="#FFFFFF" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="43" cy="18" r="2.2" fill="#A5B4FC"/>
    </g>

    <text x="132" y="139" class="sans" font-size="68" font-weight="800" fill="url(#hero-word)" letter-spacing="-2.5">SEMOOF</text>

    <text x="54" y="179" class="sans" font-size="16" font-weight="500" fill="{TEXT_SEC}" letter-spacing="0.2">
      Full-Stack Engineer<tspan fill="{TEXT_MUT}">   ·   </tspan>Kubernetes &amp; Serverless<tspan fill="{TEXT_MUT}">   ·   </tspan>AI Tooling
    </text>

    <!-- Animated Inline Terminal Tagline Strip -->
    <clipPath id="hero-tag-clip">
      <rect x="54" y="203" width="490" height="42" rx="11"/>
    </clipPath>
    <rect x="54" y="203" width="490" height="42" rx="11" fill="#0F0F16" stroke="#252533" stroke-width="1"/>
    <text x="73" y="229" class="mono" font-size="13.5" font-weight="700" fill="{GREEN}">&gt;</text>
    <g class="mono" font-size="13.5" fill="#E6E6F0">
      <text class="tag1" x="92" y="229">I break things, fix them, then commit.</text>
      <text class="tag2" x="92" y="229">Private repos. Visible momentum.</text>
      <text class="tag3" x="92" y="229">Clean architecture. Zero noise.</text>
    </g>
    <!-- Subtle cycle indicator dots inside right edge of pill -->
    <circle class="dot1" cx="508" cy="224" r="2.7" fill="{GREEN}"/>
    <circle class="dot2" cx="519" cy="224" r="2.7" fill="#A5B4FC"/>
    <circle class="dot3" cx="530" cy="224" r="2.7" fill="#E6E6F0"/>

    <!-- Bottom Unified 4-Column KPI Telemetry Bar -->
    <rect x="0" y="278" width="{W}" height="90" fill="#08080C" fill-opacity="0.85"/>
    <line x1="0" y1="278" x2="{W}" y2="278" stroke="{BORDER}" stroke-width="1"/>
    <line x1="300" y1="296" x2="300" y2="350" stroke="{BORDER}" stroke-width="1"/>
    <line x1="600" y1="296" x2="600" y2="350" stroke="{BORDER}" stroke-width="1"/>
    <line x1="900" y1="296" x2="900" y2="350" stroke="{BORDER}" stroke-width="1"/>

    <!-- KPI 1 -->
    <text x="54" y="324" class="sans" font-size="31" font-weight="700" fill="{TEXT_PRI}" letter-spacing="-0.8">{fmt_num(c["total"])}</text>
    <text x="54" y="345" class="mono" font-size="10.2" fill="{TEXT_MUT}" letter-spacing="1.2">CONTRIBUTIONS · 12M</text>

    <!-- KPI 2 -->
    <text x="336" y="324" class="sans" font-size="31" font-weight="700" fill="{TEXT_PRI}" letter-spacing="-0.8">{fmt_num(c["active_days"])}</text>
    <text x="336" y="345" class="mono" font-size="10.2" fill="{TEXT_MUT}" letter-spacing="1.2">ACTIVE DAYS</text>

    <!-- KPI 3 -->
    <text x="636" y="324" class="sans" font-size="31" font-weight="700" fill="{TEXT_PRI}" letter-spacing="-0.8">{c["max_streak"]}<tspan font-size="20" fill="{TEXT_SEC}">d</tspan></text>
    <text x="636" y="345" class="mono" font-size="10.2" fill="{TEXT_MUT}" letter-spacing="1.2">LONGEST STREAK</text>

    <!-- KPI 4 -->
    <text x="936" y="324" class="sans" font-size="31" font-weight="700" fill="{TEXT_PRI}" letter-spacing="-0.8">{r["total"]}<tspan font-size="15" font-weight="500" fill="{TEXT_MUT}">  ({r["private"]} priv)</tspan></text>
    <text x="936" y="345" class="mono" font-size="10.2" fill="{TEXT_MUT}" letter-spacing="1.2">REPOSITORIES</text>
  </g>

  <!-- Crisp Outer Border -->
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="23.25" stroke="url(#hero-rim)" stroke-width="1.2"/>
</svg>
"""


def build_stats_grid(stats: dict) -> str:
    H = 304
    LW = 426
    GAP = 20
    RX = LW + GAP
    RW = W - RX

    c = stats["contributions"]
    total = c["total"]
    priv_pct = (c["private_restricted"] / total * 100.0) if total else 0.0
    avg_active = (total / c["active_days"]) if c["active_days"] else 0.0

    # Monthly sparkline (take last 12 months)
    monthly_items = sorted(c["monthly"].items())[-12:]
    m_vals = [v for _, v in monthly_items]
    m_max = max(m_vals) if m_vals else 1
    plot_x0, plot_y0, plot_w, plot_h = 34.0, 140.0, 358.0, 82.0
    step_x = plot_w / max(1, len(monthly_items) - 1)
    pts = [
        (plot_x0 + i * step_x, plot_y0 + plot_h - (val / max(1, m_max)) * (plot_h - 14))
        for i, (_, val) in enumerate(monthly_items)
    ]
    line_path = catmull_rom_path(pts, min_y=plot_y0 + 4, max_y=plot_y0 + plot_h)
    area_path = (
        f"{line_path} L {pts[-1][0]:.1f} {plot_y0 + plot_h:.1f} "
        f"L {pts[0][0]:.1f} {plot_y0 + plot_h:.1f} Z"
    )
    peak_idx = max(range(len(m_vals)), key=lambda i: m_vals[i])
    peak_x, peak_y = pts[peak_idx]
    peak_label = f"{m_vals[peak_idx]} · {fmt_month_short(monthly_items[peak_idx][0])}"
    # Keep label safely inside left card
    lbl_x = max(72.0, min(352.0, peak_x))

    tick_indices = [0, 3, 6, 9, len(monthly_items) - 1]
    seen_t = set()
    x_ticks = []
    for idx in tick_indices:
        if 0 <= idx < len(monthly_items) and idx not in seen_t:
            seen_t.add(idx)
            tx = pts[idx][0]
            anchor = "start" if idx == 0 else ("end" if idx == len(monthly_items) - 1 else "middle")
            x_ticks.append(
                f'<text x="{tx:.1f}" y="241" text-anchor="{anchor}" class="mono" '
                f'font-size="9.5" fill="{TEXT_MUT}">{fmt_month_short(monthly_items[idx][0])}</text>'
            )

    # Contribution Matrix (right card)
    weeks = c["weeks"][-53:]
    all_counts = [cnt for wk in weeks for _, cnt in wk]
    max_day = max(all_counts) if all_counts else 1

    cell = 10.2
    gap = 2.3
    step = cell + gap
    grid_x0 = RX + 56.0
    grid_y0 = 86.0

    # Month labels (place when month changes and at least 3 cols from previous label)
    month_labels = []
    last_label_col = -10
    last_month = ""
    for wi, wk in enumerate(weeks):
        if not wk:
            continue
        m = wk[0][0][:7]
        if m != last_month and wi - last_label_col >= 3:
            last_month = m
            last_label_col = wi
            lx = grid_x0 + wi * step
            if lx < RX + RW - 46:
                month_labels.append(
                    f'<text x="{lx:.1f}" y="{grid_y0 - 11:.1f}" class="mono" '
                    f'font-size="9.5" fill="{TEXT_MUT}">{fmt_month_short(m)}</text>'
                )

    rects = []
    for wi, wk in enumerate(weeks):
        for di, (dt, cnt) in enumerate(wk):
            lvl = heat_level(cnt, max_day)
            cx = grid_x0 + wi * step
            cy = grid_y0 + di * step
            rects.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" '
                f'rx="2.3" fill="{HEAT[lvl]}"><title>{dt}: {cnt}</title></rect>'
            )

    grid_w = len(weeks) * step - gap
    grid_h = 7 * step - gap

    # Legend squares
    leg_squares = []
    leg_x0 = RX + RW - 144.0
    for i, col in enumerate(HEAT):
        leg_squares.append(
            f'<rect x="{leg_x0 + i * 13.5:.1f}" y="27" width="10" height="10" rx="2" fill="{col}"/>'
        )

    # Bottom 4 mini telemetry tiles inside Right Card
    mini_tiles = [
        ("PRIVATE GRIND", fmt_num(c["private_restricted"]), f"{priv_pct:.1f}% of year"),
        ("PUBLIC COMMITS", fmt_num(c["public_commits"]), "visible history"),
        ("ISSUES OPENED", fmt_num(c["issues"]), "collaboration"),
        ("PEAK DAY", str(c["best_day"]["count"]), fmt_date_short(c["best_day"]["date"])),
    ]
    tile_w = (RW - 64 - 3 * 12) / 4.0
    tiles_svg = []
    for i, (label, val, sub) in enumerate(mini_tiles):
        tx = RX + 32 + i * (tile_w + 12)
        tiles_svg.append(f"""
        <rect x="{tx:.1f}" y="204" width="{tile_w:.1f}" height="70" rx="12" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1"/>
        <text x="{tx + 14:.1f}" y="224" class="mono" font-size="9" fill="{TEXT_MUT}" letter-spacing="0.9">{esc(label)}</text>
        <text x="{tx + 14:.1f}" y="248" class="sans" font-size="22" font-weight="700" fill="{TEXT_PRI}" letter-spacing="-0.4">{esc(val)}</text>
        <text x="{tx + 14:.1f}" y="264" class="mono" font-size="9.2" fill="{TEXT_MUT}">{esc(sub)}</text>
        """)

    # Horizontal baseline grid lines for sparkline
    guide_ys = [plot_y0 + 14, plot_y0 + plot_h / 2 + 4, plot_y0 + plot_h]
    guides = "".join(
        f'<line x1="{plot_x0:.1f}" y1="{gy:.1f}" x2="{plot_x0 + plot_w:.1f}" y2="{gy:.1f}" '
        f'stroke="{BORDER}" stroke-width="1" stroke-dasharray="2 4"/>'
        for gy in guide_ys[:-1]
    )

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("st")}
    <linearGradient id="spark-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="spark-stroke" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#6B6B82"/>
      <stop offset="45%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="#A5B4FC"/>
    </linearGradient>
    <linearGradient id="hm-shimmer" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="hm-clip">
      <rect x="{grid_x0:.1f}" y="{grid_y0:.1f}" width="{grid_w:.1f}" height="{grid_h:.1f}" rx="3"/>
    </clipPath>
    <filter id="peak-glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="3"/>
    </filter>
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      .sweep {{ animation: sweepX 7.5s ease-in-out infinite; }}
      @keyframes sweepX {{
        0% {{ transform: translateX(-220px); opacity: 0; }}
        15% {{ opacity: 1; }}
        85% {{ opacity: 1; }}
        100% {{ transform: translateX({grid_w + 180:.0f}px); opacity: 0; }}
      }}
    </style>
  </defs>

  <!-- LEFT CARD: Contribution Pulse -->
  <rect x="0.75" y="0.75" width="{LW - 1.5}" height="{H - 1.5}" rx="22" fill="url(#st-bg)" stroke="url(#st-rim)" stroke-width="1.2"/>
  {icon_svg("activity", 30, 24, 15, TEXT_SEC)}
  <text x="53" y="36" class="mono" font-size="11.2" font-weight="600" fill="#D8D8E6" letter-spacing="1.2">CONTRIBUTION PULSE</text>
  <rect x="336" y="21" width="58" height="22" rx="11" fill="{BG_ELEV}" stroke="{BORDER_HI}" stroke-width="1"/>
  <text x="365" y="35.5" text-anchor="middle" class="mono" font-size="9.5" fill="{TEXT_SEC}" letter-spacing="0.8">12 MO</text>

  <text x="32" y="96" class="sans" font-size="46" font-weight="800" fill="{TEXT_PRI}" letter-spacing="-1.6">{fmt_num(total)}</text>
  <rect x="176" y="68" width="112" height="23" rx="11.5" fill="#10221B" stroke="#1E4A3A" stroke-width="1"/>
  <circle cx="190" cy="79.5" r="3" fill="{GREEN}"/>
  <text x="200" y="83" class="mono" font-size="10" font-weight="600" fill="#A7F3D0">{priv_pct:.1f}% private</text>
  <text x="34" y="116" class="sans" font-size="12.5" fill="{TEXT_MUT}">total commits, issues &amp; contributions logged</text>

  <!-- Sparkline Plot -->
  {guides}
  <line x1="{plot_x0:.1f}" y1="{plot_y0 + plot_h:.1f}" x2="{plot_x0 + plot_w:.1f}" y2="{plot_y0 + plot_h:.1f}" stroke="{BORDER_HI}" stroke-width="1"/>
  <path d="{area_path}" fill="url(#spark-fill)"/>
  <path d="{line_path}" fill="none" stroke="url(#spark-stroke)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="6" fill="#FFFFFF" opacity="0.35" filter="url(#peak-glow)"/>
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="3.6" fill="#FFFFFF" stroke="#0B0B0F" stroke-width="1.5"/>

  <rect x="{lbl_x - 42:.1f}" y="{max(118.0, peak_y - 34):.1f}" width="84" height="20" rx="10" fill="#14141D" stroke="{BORDER_HI}" stroke-width="1"/>
  <text x="{lbl_x:.1f}" y="{max(131.5, peak_y - 20.5):.1f}" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="{TEXT_PRI}">{esc(peak_label)}</text>
  {''.join(x_ticks)}

  <line x1="32" y1="258" x2="{LW - 32}" y2="258" stroke="{BORDER}" stroke-width="1"/>
  <text x="32" y="280" class="mono" font-size="10" fill="{TEXT_MUT}">peak <tspan fill="{TEXT_PRI}" font-weight="600">{c["best_day"]["count"]}</tspan> on {esc(fmt_date_short(c["best_day"]["date"]))}</text>
  <text x="{LW - 32}" y="280" text-anchor="end" class="mono" font-size="10" fill="{TEXT_MUT}">avg <tspan fill="{TEXT_PRI}" font-weight="600">{avg_active:.1f}</tspan> / active day</text>

  <!-- RIGHT CARD: Contribution Matrix -->
  <rect x="{RX + 0.75}" y="0.75" width="{RW - 1.5}" height="{H - 1.5}" rx="22" fill="url(#st-bg)" stroke="url(#st-rim)" stroke-width="1.2"/>
  {icon_svg("grid", RX + 32, 24, 15, TEXT_SEC)}
  <text x="{RX + 55}" y="36" class="mono" font-size="11.2" font-weight="600" fill="#D8D8E6" letter-spacing="1.2">CONTRIBUTION MATRIX</text>

  <text x="{leg_x0 - 10:.1f}" y="35.5" text-anchor="end" class="mono" font-size="9.5" fill="{TEXT_MUT}">Less</text>
  {''.join(leg_squares)}
  <text x="{RX + RW - 68:.1f}" y="35.5" class="mono" font-size="9.5" fill="{TEXT_MUT}">More</text>

  <!-- Weekday labels -->
  <text x="{RX + 34}" y="{grid_y0 + 1 * step + 8.5:.1f}" class="mono" font-size="9" fill="{TEXT_DIM}">M</text>
  <text x="{RX + 34}" y="{grid_y0 + 3 * step + 8.5:.1f}" class="mono" font-size="9" fill="{TEXT_DIM}">W</text>
  <text x="{RX + 34}" y="{grid_y0 + 5 * step + 8.5:.1f}" class="mono" font-size="9" fill="{TEXT_DIM}">F</text>

  {''.join(month_labels)}
  <g clip-path="url(#hm-clip)">
    {''.join(rects)}
    <rect class="sweep" x="{grid_x0:.1f}" y="{grid_y0 - 4:.1f}" width="150" height="{grid_h + 8:.1f}" fill="url(#hm-shimmer)"/>
  </g>

  {''.join(tiles_svg)}
</svg>
"""


def build_languages(stats: dict) -> str:
    H = 248
    LW = 700
    GAP = 20
    RX = LW + GAP
    RW = W - RX

    raw_langs: dict[str, int] = stats["languages_bytes"]
    total_bytes = max(1, sum(raw_langs.values()))
    items = list(raw_langs.items())
    top = items[:7]
    rest = sum(v for _, v in items[7:])
    if rest > 0:
        top.append(("Other", rest))

    # Segmented horizontal bar
    bar_x, bar_y, bar_w, bar_h = 32.0, 66.0, 636.0, 14.0
    seg_gap = 2.0
    usable_w = bar_w - seg_gap * max(0, len(top) - 1)
    segs = []
    cur_x = bar_x
    for idx, (name, b) in enumerate(top):
        sw = max(4.0, (b / total_bytes) * usable_w)
        if idx == len(top) - 1:
            sw = max(3.0, (bar_x + bar_w) - cur_x)
        col = LANG_COLORS.get(name, "#6B7280")
        segs.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y:.1f}" width="{sw:.1f}" height="{bar_h:.1f}" fill="{col}"/>'
        )
        cur_x += sw + seg_gap

    # 2-column legend (4 rows × 2 cols)
    legend = []
    for idx, (name, b) in enumerate(top):
        col_i = idx % 2
        row_i = idx // 2
        lx = 32.0 if col_i == 0 else 372.0
        col_right = 326.0 if col_i == 0 else 668.0
        ly = 112.0 + row_i * 33.0
        pct = b / total_bytes * 100.0
        col = LANG_COLORS.get(name, "#6B7280")
        legend.append(f"""
        <rect x="{lx:.1f}" y="{ly - 9:.1f}" width="10" height="10" rx="3" fill="{col}"/>
        <text x="{lx + 18:.1f}" y="{ly:.1f}" class="sans" font-size="13.5" font-weight="600" fill="#E8E8F2">{esc(name)}</text>
        <text x="{col_right - 66:.1f}" y="{ly:.1f}" text-anchor="end" class="mono" font-size="12" fill="{TEXT_PRI}" font-weight="600">{pct:.1f}%</text>
        <text x="{col_right:.1f}" y="{ly:.1f}" text-anchor="end" class="mono" font-size="11.5" fill="{TEXT_MUT}">{esc(fmt_bytes(b))}</text>
        """)
        if row_i < 3:
            legend.append(
                f'<line x1="{lx:.1f}" y1="{ly + 11:.1f}" x2="{col_right:.1f}" y2="{ly + 11:.1f}" stroke="{BORDER}" stroke-width="0.7" opacity="0.65"/>'
            )

    # Right Card: Engineering Mix (grouped accurately from real byte totals)
    def sum_langs(names: list[str]) -> int:
        return sum(raw_langs.get(n, 0) for n in names)

    groups = [
        ("Web & Full-Stack", "TS · JS · CSS · HTML", sum_langs(["JavaScript", "TypeScript", "CSS", "HTML"]), "#E6E6F2"),
        ("Cloud & Automation", "Shell · Dockerfile · Helm", sum_langs(["Shell", "Dockerfile", "Go Template"]), "#7AC4A8"),
        ("Data & Scripting", "Python · PLpgSQL", sum_langs(["Python", "PLpgSQL"]), "#8FB2E6"),
        ("Systems & Native", "Rust · Java · PowerShell", sum_langs(["Rust", "Java", "PowerShell"]), "#C98D74"),
    ]
    meters = []
    for i, (title, sub, gb, col) in enumerate(groups):
        pct = gb / total_bytes * 100.0
        my = 84.0 + i * 38.0
        mw = 416.0
        fill_w = max(4.0, (pct / 100.0) * mw)
        meters.append(f"""
        <text x="{RX + 32}" y="{my:.1f}" class="sans" font-size="12.8" font-weight="600" fill="#E8E8F2">{esc(title)}</text>
        <text x="{RX + 186}" y="{my:.1f}" class="mono" font-size="10" fill="{TEXT_MUT}">{esc(sub)}</text>
        <text x="{RX + RW - 32}" y="{my:.1f}" text-anchor="end" class="mono" font-size="11.5" font-weight="600" fill="{TEXT_PRI}">{pct:.1f}%</text>
        <rect x="{RX + 32}" y="{my + 8:.1f}" width="{mw}" height="7" rx="3.5" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="0.6"/>
        <rect x="{RX + 32}" y="{my + 8:.1f}" width="{fill_w:.1f}" height="7" rx="3.5" fill="{col}" opacity="0.92"/>
        """)

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("lang")}
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="7"/>
    </clipPath>
    <linearGradient id="bar-sheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      .bar-sheen {{ animation: barMove 6.5s ease-in-out infinite; }}
      @keyframes barMove {{
        0% {{ transform: translateX(-180px); opacity: 0; }}
        18% {{ opacity: 1; }}
        82% {{ opacity: 1; }}
        100% {{ transform: translateX(760px); opacity: 0; }}
      }}
    </style>
  </defs>

  <!-- LEFT: Codebase Footprint -->
  <rect x="0.75" y="0.75" width="{LW - 1.5}" height="{H - 1.5}" rx="22" fill="url(#lang-bg)" stroke="url(#lang-rim)" stroke-width="1.2"/>
  {icon_svg("code", 30, 24, 15, TEXT_SEC)}
  <text x="53" y="36" class="mono" font-size="11.2" font-weight="600" fill="#D8D8E6" letter-spacing="1.2">CODEBASE FOOTPRINT</text>
  <rect x="526" y="21" width="142" height="22" rx="11" fill="{BG_ELEV}" stroke="{BORDER_HI}" stroke-width="1"/>
  <text x="597" y="35.5" text-anchor="middle" class="mono" font-size="9.5" fill="{TEXT_SEC}" letter-spacing="0.6">{esc(fmt_bytes(total_bytes))} · {stats["repos"]["total"]} REPOS</text>

  <g clip-path="url(#lang-bar-clip)">
    <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{BG_ELEV}"/>
    {''.join(segs)}
    <rect class="bar-sheen" x="{bar_x:.1f}" y="{bar_y:.1f}" width="120" height="{bar_h:.1f}" fill="url(#bar-sheen)"/>
  </g>

  {''.join(legend)}

  <!-- RIGHT: Engineering Mix -->
  <rect x="{RX + 0.75}" y="0.75" width="{RW - 1.5}" height="{H - 1.5}" rx="22" fill="url(#lang-bg)" stroke="url(#lang-rim)" stroke-width="1.2"/>
  {icon_svg("compass", RX + 32, 24, 15, TEXT_SEC)}
  <text x="{RX + 55}" y="36" class="mono" font-size="11.2" font-weight="600" fill="#D8D8E6" letter-spacing="1.2">ENGINEERING MIX</text>
  <text x="{RX + RW - 32}" y="36" text-anchor="end" class="mono" font-size="9.5" fill="{TEXT_DIM}" letter-spacing="0.8">AGGREGATE</text>

  {''.join(meters)}
  <line x1="{RX + 32}" y1="216" x2="{RX + RW - 32}" y2="216" stroke="{BORDER}" stroke-width="0.7" opacity="0.7"/>
  <text x="{RX + 32}" y="233" class="mono" font-size="9.6" fill="{TEXT_MUT}">byte-weighted across {stats["repos"]["total"]} repositories</text>
  <text x="{RX + RW - 32}" y="233" text-anchor="end" class="mono" font-size="9.6" fill="{TEXT_MUT}">{stats["repos"]["private"]} priv · {stats["repos"]["public"]} pub</text>
</svg>
"""


def build_showcase(stats: dict) -> str:
    H = 532
    updated = stats["updated_at"][:10]
    try:
        dt = datetime.strptime(updated, "%Y-%m-%d")
        updated_str = dt.strftime("%d.%m.%Y")
    except Exception:
        updated_str = updated

    projects = [
        {
            "idx": "01",
            "title": "MRPSite",
            "visibility": "PRIVATE",
            "status": "ACTIVE",
            "status_color": GREEN,
            "icon": "monitor",
            "desc": [
                "Modular web platform with polished React & TypeScript",
                "interfaces, structured layouts and clean UI state logic.",
            ],
            "tags": ["TypeScript", "React", "CSS", "Node.js"],
        },
        {
            "idx": "02",
            "title": "AI Moderation Worker",
            "visibility": "PRIVATE",
            "status": "ACTIVE",
            "status_color": GREEN,
            "icon": "shield",
            "desc": [
                "Serverless moderation pipeline combining fast local",
                "filters, Workers AI and resilient API fallback routing.",
            ],
            "tags": ["Workers", "AI", "REST API"],
        },
        {
            "idx": "03",
            "title": "Window Translator",
            "visibility": "PRIVATE",
            "status": "EXPERIMENT",
            "status_color": VIOLET,
            "icon": "translate",
            "desc": [
                "Lightweight desktop translation utility designed around",
                "instant feedback and frictionless everyday UX.",
            ],
            "tags": ["TypeScript", "UX", "Tools"],
        },
        {
            "idx": "04",
            "title": "Serverless & Edge Tools",
            "visibility": "PRIVATE",
            "status": "BUILDING",
            "status_color": SKY,
            "icon": "layers",
            "desc": [
                "Compact automations, API gateways and containerized",
                "cloud-native infrastructure orchestrated with Helm & k3s.",
            ],
            "tags": ["Docker", "k3s", "Helm", "APIs"],
        },
    ]

    def pill(px: float, py: float, text: str, dot_color: str | None = None) -> tuple[str, float]:
        extra = 14 if dot_color else 0
        pw = max(62.0, 24.0 + extra + len(text) * 6.9)
        dot_svg = (
            f'<circle cx="{px + 12:.1f}" cy="{py + 12:.1f}" r="3" fill="{dot_color}"/>'
            if dot_color else ""
        )
        tx = px + (21 if dot_color else pw / 2.0)
        anchor = "start" if dot_color else "middle"
        svg = (
            f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="24" rx="12" '
            f'fill="#14141D" stroke="#282838" stroke-width="1"/>'
            f'{dot_svg}'
            f'<text x="{tx:.1f}" y="{py + 15.6:.1f}" text-anchor="{anchor}" class="mono" '
            f'font-size="10.2" font-weight="600" fill="#DCDCE8" letter-spacing="0.3">{esc(text)}</text>'
        )
        return svg, pw

    cards_svg = []
    positions = [(36, 108), (610, 108), (36, 316), (610, 316)]
    cw, ch = 554, 188

    for p, (cx, cy) in zip(projects, positions):
        st_svg, st_w = pill(cx + 26, cy + 70, p["status"], p["status_color"])
        vis_svg, vis_w = pill(cx + 26 + st_w + 8, cy + 70, p["visibility"], None)
        tags_svg = []
        tx = cx + 26
        for t in p["tags"]:
            t_svg, tw = pill(tx, cy + ch - 46, t, None)
            tags_svg.append(t_svg)
            tx += tw + 8

        cards_svg.append(f"""
        <g>
          <rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="18" fill="url(#sc-card)" stroke="{BORDER}" stroke-width="1.1"/>
          <rect x="{cx + 1}" y="{cy + 1}" width="{cw - 2}" height="52" rx="17" fill="url(#sc-sheen)"/>
          <!-- Editorial faint index -->
          <text x="{cx + cw - 24}" y="{cy + 62}" text-anchor="end" class="sans" font-size="52" font-weight="900" fill="#FFFFFF" fill-opacity="0.045" letter-spacing="-2">{esc(p["idx"])}</text>

          <!-- Icon Squircle -->
          <rect x="{cx + 26}" y="{cy + 22}" width="38" height="38" rx="11" fill="#14141E" stroke="{BORDER_HI}" stroke-width="1"/>
          {icon_svg(p["icon"], cx + 36.5, cy + 32.5, 17, "#F4F4FA")}

          <text x="{cx + 76}" y="{cy + 47}" class="sans" font-size="19.5" font-weight="700" fill="{TEXT_PRI}" letter-spacing="-0.3">{esc(p["title"])}</text>

          {st_svg}
          {vis_svg}

          <text x="{cx + 26}" y="{cy + 112}" class="sans" font-size="13.5" fill="{TEXT_SEC}">
            <tspan x="{cx + 26}" dy="0">{esc(p["desc"][0])}</tspan>
            <tspan x="{cx + 26}" dy="18.5">{esc(p["desc"][1])}</tspan>
          </text>

          {''.join(tags_svg)}
        </g>
        """)

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("sc")}
    <linearGradient id="sc-card" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#13131C"/>
      <stop offset="100%" stop-color="#0D0D13"/>
    </linearGradient>
    <linearGradient id="sc-sheen" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.045"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="24" fill="url(#sc-bg)" stroke="url(#sc-rim)" stroke-width="1.2"/>

  <!-- Header -->
  <rect x="36" y="28" width="5" height="40" rx="2.5" fill="#F6F6FA"/>
  <text x="54" y="45" class="sans" font-size="22" font-weight="800" fill="{TEXT_PRI}" letter-spacing="-0.4">Selected Builds</text>
  <text x="54" y="64" class="sans" font-size="13" fill="{TEXT_MUT}">Web platforms, serverless pipelines &amp; developer tooling</text>

  <rect x="920" y="34" width="102" height="26" rx="13" fill="{BG_ELEV}" stroke="{BORDER_HI}" stroke-width="1"/>
  <text x="971" y="50.5" text-anchor="middle" class="mono" font-size="10" font-weight="600" fill="#DCDCE8" letter-spacing="0.8">04 FEATURED</text>

  <rect x="1032" y="34" width="132" height="26" rx="13" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="1"/>
  <text x="1098" y="50.5" text-anchor="middle" class="mono" font-size="10" fill="{TEXT_MUT}" letter-spacing="0.5">SYNC {esc(updated_str)}</text>

  <line x1="36" y1="86" x2="{W - 36}" y2="86" stroke="{BORDER}" stroke-width="1"/>

  {''.join(cards_svg)}
</svg>
"""


def build_stack() -> str:
    H = 266
    cols = [
        ("01 / FRONTEND", "#8FB2E6", [
            ("TypeScript", "core"),
            ("JavaScript", "core"),
            ("React", "ui"),
            ("HTML5 · CSS3", "ui"),
            ("Vite", "build"),
        ]),
        ("02 / BACKEND & DATA", "#B09EE0", [
            ("Node.js", "runtime"),
            ("Python", "scripts"),
            ("PostgreSQL", "db"),
            ("Redis", "cache"),
            ("Rust", "systems"),
        ]),
        ("03 / CLOUD & INFRA", "#7AC4A8", [
            ("Cloudflare Workers", "edge"),
            ("Docker", "ctr"),
            ("Kubernetes (k3s)", "orch"),
            ("Helm Charts", "pkg"),
            ("Serverless", "api"),
        ]),
        ("04 / WORKFLOW", "#D4D4E4", [
            ("Git & GitHub", "vcs"),
            ("GitHub Actions", "ci/cd"),
            ("Linux · Shell", "os"),
            ("REST APIs", "net"),
            ("VS Code", "ide"),
        ]),
    ]

    col_svgs = []
    col_w = 300.0
    for ci, (heading, dot_col, items) in enumerate(cols):
        x0 = ci * col_w
        if ci > 0:
            col_svgs.append(
                f'<line x1="{x0:.1f}" y1="68" x2="{x0:.1f}" y2="{H - 22}" stroke="{BORDER}" stroke-width="1"/>'
            )
        col_svgs.append(
            f'<text x="{x0 + 30:.1f}" y="86" class="mono" font-size="10.2" font-weight="700" '
            f'fill="{dot_col}" letter-spacing="1.2">{esc(heading)}</text>'
        )
        for ri, (name, tag) in enumerate(items):
            ry = 114.0 + ri * 31.0
            col_svgs.append(f"""
            <rect x="{x0 + 28:.1f}" y="{ry - 17:.1f}" width="{col_w - 56:.1f}" height="25" rx="7" fill="{BG_ELEV}" stroke="{BORDER}" stroke-width="0.7" fill-opacity="0.65"/>
            <circle cx="{x0 + 42:.1f}" cy="{ry - 4.5:.1f}" r="2.6" fill="{dot_col}" opacity="0.9"/>
            <text x="{x0 + 53:.1f}" y="{ry - 0.5:.1f}" class="sans" font-size="12.6" font-weight="500" fill="#E8E8F2">{esc(name)}</text>
            <text x="{x0 + col_w - 38:.1f}" y="{ry - 0.5:.1f}" text-anchor="end" class="mono" font-size="9.4" fill="#6D6D84">{esc(tag)}</text>
            """)

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("stk")}
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22" fill="url(#stk-bg)" stroke="url(#stk-rim)" stroke-width="1.2"/>
  <rect x="30" y="21" width="12" height="12" rx="3" fill="none" stroke="{TEXT_SEC}" stroke-width="1.6"/>
  <rect x="34" y="25" width="4" height="4" rx="1" fill="{TEXT_PRI}"/>
  <text x="53" y="31.5" class="mono" font-size="11.2" font-weight="600" fill="#D8D8E6" letter-spacing="1.2">TECH STACK</text>
  <text x="{W - 30}" y="31.5" text-anchor="end" class="mono" font-size="9.8" fill="{TEXT_MUT}" letter-spacing="1.0">PRODUCTION &amp; DAILY TOOLING</text>
  <line x1="28" y1="50" x2="{W - 28}" y2="50" stroke="{BORDER}" stroke-width="1"/>

  {''.join(col_svgs)}
</svg>
"""


def build_terminal(stats: dict) -> str:
    H = 358
    c = stats["contributions"]
    r = stats["repos"]

    specs = [
        ("user", "semoof@none116"),
        ("role", "Full-Stack / Infra"),
        ("stack", "TS · JS · K3s · Workers"),
        ("commits", f'{fmt_num(c["total"])}  (past 12m)'),
        ("repos", f'{r["private"]} private · {r["public"]} public'),
        ("streak", f'{c["max_streak"]} days max'),
        ("policy", "secrets never pushed"),
    ]
    spec_svg = []
    for i, (k, v) in enumerate(specs):
        sy = 104 + i * 26
        spec_svg.append(
            f'<text x="172" y="{sy}" class="mono" font-size="12" font-weight="600" fill="#9A9AB2">{esc(k)}</text>'
            f'<text x="236" y="{sy}" class="mono" font-size="12" fill="{TEXT_DIM}">:</text>'
            f'<text x="250" y="{sy}" class="mono" font-size="12" fill="#ECECF4">{esc(v)}</text>'
        )

    swatches = ["#181822", "#2D2D3E", "#45455C", "#64647E", "#8888A4", "#B0B0C6", "#D8D8E6", "#FFFFFF"]
    swatch_svg = "".join(
        f'<rect x="{172 + i * 26}" y="294" width="20" height="10" rx="3" fill="{col}"/>'
        for i, col in enumerate(swatches)
    )

    log_lines = [
        ("cmd", "$ git status"),
        ("ok", "  On branch main · working tree clean"),
        ("out", ""),
        ("cmd", "$ npm run build && wrangler deploy"),
        ("ok", "  ✓ bundle ready · gzip 142 KB"),
        ("ok", "  ✓ edge worker deployed · cache warm"),
        ("out", ""),
        ("cmd", "$ helm status edge-stack"),
        ("ok", "  ✓ pods healthy · postgres + redis tls active"),
        ("out", ""),
        ("cmd", '$ echo "commit small. improve daily. ship clean."'),
        ("hi", "  commit small. improve daily. ship clean."),
    ]

    # Use separate <text> elements (not animated <tspan>, which browsers inconsistently animate)
    # with readable default opacity so static thumbnails / reduced-motion stay crystal clear.
    line_elems = []
    delay = 0.0
    y_cur = 110.0
    for kind, text in log_lines:
        if text != "":
            line_elems.append(
                f'<text x="526" y="{y_cur:.1f}" class="mono ln {kind}" '
                f'style="animation-delay:{delay:.2f}s">{esc(text)}</text>'
            )
            delay += 0.14
        y_cur += 19.5 if text != "" else 11.5

    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("trm")}
    <linearGradient id="prism-a" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="#6B6B82" stop-opacity="0.5"/>
    </linearGradient>
    <linearGradient id="prism-b" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#A5B4FC" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#1E1E2C" stop-opacity="0.8"/>
    </linearGradient>
    <style>
      .mono {{ font-family: {FONT_MONO}; }}
      .ln {{ font-size: 12.6px; opacity: 1; animation: lineBreath 6s ease-in-out infinite; }}
      .cmd {{ fill: #FFFFFF; font-weight: 700; }}
      .ok {{ fill: #8CE8C2; }}
      .out {{ fill: #A1A1B4; }}
      .hi {{ fill: #D8D8EC; font-style: italic; }}
      .blink {{ animation: termBlink 1.05s step-end infinite; }}
      @keyframes lineBreath {{
        0%, 100% {{ opacity: 0.96; }}
        50% {{ opacity: 1; }}
      }}
      @keyframes termBlink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
      @media (prefers-reduced-motion: reduce) {{
        .ln, .blink {{ animation: none; }}
      }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22" fill="url(#trm-bg)" stroke="url(#trm-rim)" stroke-width="1.2"/>

  <!-- Window bar -->
  <path d="M1 22 C1 10.4 10.4 1 22 1 L1178 1 C1189.6 1 1199 10.4 1199 22 L1199 42 L1 42 Z" fill="#101018"/>
  <line x1="1" y1="42" x2="1199" y2="42" stroke="{BORDER}" stroke-width="1"/>
  <circle cx="28" cy="21" r="5" fill="#2E2E3A" stroke="#454557" stroke-width="0.8"/>
  <circle cx="46" cy="21" r="5" fill="#3E3E4E" stroke="#56566C" stroke-width="0.8"/>
  <circle cx="64" cy="21" r="5" fill="#525266" stroke="#6B6B82" stroke-width="0.8"/>
  <text x="86" y="25.5" class="mono" font-size="11.5" fill="{TEXT_SEC}">semoof@arch: ~/workspace</text>
  <text x="{W - 28}" y="25.5" text-anchor="end" class="mono" font-size="10.2" fill="{TEXT_MUT}">zsh · fastfetch · live</text>

  <!-- Vertical split -->
  <line x1="488" y1="42" x2="488" y2="{H - 1}" stroke="{BORDER}" stroke-width="1"/>

  <!-- Left Pane: Crisp Isometric Prism Emblem + Fastfetch Specs -->
  <text x="34" y="76" class="mono" font-size="11.5" font-weight="700" fill="{TEXT_PRI}">semoof<tspan fill="{TEXT_MUT}">@</tspan><tspan fill="#A5B4FC">none116</tspan></text>
  <line x1="172" y1="84" x2="448" y2="84" stroke="{BORDER}" stroke-width="1"/>

  <g transform="translate(36, 108)">
    <!-- Minimalist isometric cube emblem -->
    <polygon points="52,4 100,32 52,60 4,32" fill="url(#prism-a)" fill-opacity="0.18" stroke="#E4E4F2" stroke-width="1.4" stroke-linejoin="round"/>
    <polygon points="4,32 52,60 52,116 4,88" fill="#181824" stroke="#6E6E86" stroke-width="1.3" stroke-linejoin="round"/>
    <polygon points="100,32 52,60 52,116 100,88" fill="url(#prism-b)" fill-opacity="0.45" stroke="#A5B4FC" stroke-width="1.3" stroke-linejoin="round"/>
    <polygon points="52,22 80,38 52,54 24,38" fill="none" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="1"/>
    <circle cx="52" cy="60" r="3" fill="#FFFFFF"/>
    <text x="52" y="144" text-anchor="middle" class="mono" font-size="10" fill="{TEXT_MUT}" letter-spacing="1.6">INDEPENDENT</text>
  </g>

  {''.join(spec_svg)}
  {swatch_svg}

  <!-- Right Pane: Compact Animated Build Telemetry -->
  <text x="526" y="76" class="mono" font-size="10.2" font-weight="600" fill="{TEXT_MUT}" letter-spacing="1.2">SESSION TELEMETRY</text>
  <line x1="526" y1="84" x2="{W - 34}" y2="84" stroke="{BORDER}" stroke-width="1"/>

  {''.join(line_elems)}
  <text x="526" y="{y_cur + 12:.1f}" class="mono" font-size="12.6" font-weight="700" fill="#FFFFFF">$ <tspan class="blink" fill="{GREEN}">█</tspan></text>
</svg>
"""


def build_footer() -> str:
    H = 118
    return f"""<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    {card_frame_defs("ft")}
    <linearGradient id="ft-wave" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="28%" stop-color="#FFFFFF" stop-opacity="0.22"/>
      <stop offset="50%" stop-color="#A5B4FC" stop-opacity="0.5"/>
      <stop offset="72%" stop-color="#FFFFFF" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="ft-glow" cx="0.5" cy="1.0" r="0.6">
      <stop offset="0%" stop-color="#C7D2FE" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#08080C" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="ft-clip">
      <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22"/>
    </clipPath>
    <style>
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <g clip-path="url(#ft-clip)">
    <rect width="{W}" height="{H}" fill="url(#ft-bg)"/>
    <rect width="{W}" height="{H}" fill="url(#ft-glow)"/>

    <!-- Dual minimal horizon wave lines -->
    <path d="M0 90 C 260 62, 420 106, 600 84 C 780 62, 940 102, 1200 80" stroke="url(#ft-wave)" stroke-width="1.3" fill="none"/>
    <path d="M0 98 C 300 108, 480 76, 640 94 C 820 112, 980 82, 1200 94" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1" fill="none"/>

    <text x="{W / 2:.0f}" y="47" text-anchor="middle" class="mono" font-size="13.5" font-weight="600" fill="#E4E4F0" letter-spacing="1.6">
      commit small   ·   improve daily   ·   keep shipping
    </text>
    <text x="{W / 2:.0f}" y="70" text-anchor="middle" class="mono" font-size="10.8" fill="{TEXT_MUT}" letter-spacing="1.2">
      SEMOOF  ·  @NONE116  ·  INDEPENDENT
    </text>
  </g>
  <rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22" stroke="url(#ft-rim)" stroke-width="1.2"/>
</svg>
"""


def main() -> None:
    stats = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "hero.svg": build_hero(stats),
        "stats-grid.svg": build_stats_grid(stats),
        "languages.svg": build_languages(stats),
        "showcase.svg": build_showcase(stats),
        "stack.svg": build_stack(),
        "terminal.svg": build_terminal(stats),
        "footer.svg": build_footer(),
    }

    for filename, svg in outputs.items():
        target = ASSETS_DIR / filename
        target.write_text(svg.strip() + "\n", encoding="utf-8")
        print(f"Generated {target.relative_to(ROOT)} ({len(svg.encode('utf-8')):,} bytes)")


if __name__ == "__main__":
    main()
