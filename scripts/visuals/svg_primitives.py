# SPDX-License-Identifier: Apache-2.0
"""Reusable SVG chart & diagram primitives (civic-executive IEEE HT x UNDP aesthetic, zero external deps)."""
from __future__ import annotations

from html import escape

PALETTE = {
    "navy": "#0B1F4D",
    "navy_mid": "#15326E",
    "blue": "#0284C7",
    "cyan": "#0EA5E9",
    "violet": "#6D28D9",
    "magenta": "#A21CAF",
    "teal": "#0D9488",
    "green": "#059669",
    "amber": "#D97706",
    "amber_bg": "#FEF3C7",
    "amber_ink": "#92400E",
    "red": "#DC2626",
    "red_bg": "#FEE2E2",
    "red_ink": "#991B1B",
    "teal_bg": "#CCFBF1",
    "teal_ink": "#115E59",
    "blue_bg": "#E0F2FE",
    "blue_ink": "#075985",
    "violet_bg": "#EDE9FE",
    "violet_ink": "#5B21B6",
    "bg": "#F8FAFC",
    "surface": "#FFFFFF",
    "surface_alt": "#F1F5F9",
    "border": "#CBD5E1",
    "border_soft": "#E2E8F0",
    "ink": "#0F172A",
    "ink_mid": "#334155",
    "muted": "#64748B",
}

FONT_STACK = "'Roboto', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
MONO_STACK = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace"


def esc(text: object) -> str:
    return escape(str(text), quote=True)


def wrap_lines(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= max_chars:
            cur = f"{cur} {w}"
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def svg_doc(
    width: int,
    height: int,
    *,
    title: str,
    subtitle: str,
    tag_label: str,
    tag_tone: str = "teal",
    footer_left: str,
    footer_right: str = "Apache-2.0 · GENIE.AI + OPEA",
    body: str,
    extra_defs: str = "",
) -> str:
    """Wrap body elements in a polished, accessible, responsive SVG canvas with top gradient bar & footer."""
    tone_map = {
        "teal": (PALETTE["teal_bg"], PALETTE["teal_ink"], PALETTE["teal"]),
        "amber": (PALETTE["amber_bg"], PALETTE["amber_ink"], PALETTE["amber"]),
        "blue": (PALETTE["blue_bg"], PALETTE["blue_ink"], PALETTE["blue"]),
        "violet": (PALETTE["violet_bg"], PALETTE["violet_ink"], PALETTE["violet"]),
        "red": (PALETTE["red_bg"], PALETTE["red_ink"], PALETTE["red"]),
    }
    pill_bg, pill_ink, pill_border = tone_map.get(tag_tone, tone_map["teal"])
    pill_w = max(120, int(len(tag_label) * 7.4) + 28)
    pill_x = width - 32 - pill_w
    title_size = 19.5 if len(title) > 62 else 21.5

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- SPDX-License-Identifier: Apache-2.0 -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{esc(title)}">
  <title>{esc(title)}</title>
  <desc>{esc(subtitle)}</desc>
  <defs>
    <linearGradient id="accentBar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PALETTE['violet']}"/>
      <stop offset="52%" stop-color="{PALETTE['blue']}"/>
      <stop offset="100%" stop-color="{PALETTE['teal']}"/>
    </linearGradient>
    <linearGradient id="navyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{PALETTE['navy']}"/>
      <stop offset="100%" stop-color="{PALETTE['navy_mid']}"/>
    </linearGradient>
    <filter id="cardShadow" x="-4%" y="-4%" width="108%" height="114%">
      <feDropShadow dx="0" dy="2" stdDeviation="4" flood-color="#0F172A" flood-opacity="0.06"/>
    </filter>
    <marker id="arrowNavy" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{PALETTE['navy']}"/>
    </marker>
    <marker id="arrowBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{PALETTE['blue']}"/>
    </marker>
    <marker id="arrowTeal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{PALETTE['teal']}"/>
    </marker>
    <marker id="arrowRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="{PALETTE['red']}"/>
    </marker>
    {extra_defs}
  </defs>
  <style>
    text {{ font-family: {FONT_STACK}; }}
    .mono {{ font-family: {MONO_STACK}; }}
  </style>

  <!-- Canvas background -->
  <rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="{PALETTE['bg']}" stroke="{PALETTE['border']}" stroke-width="1"/>
  <rect x="0" y="0" width="{width}" height="6" rx="3" fill="url(#accentBar)"/>

  <!-- Header -->
  <text x="32" y="42" font-size="{title_size}" font-weight="700" fill="{PALETTE['navy']}">{esc(title)}</text>
  <text x="32" y="64" font-size="13" fill="{PALETTE['muted']}">{esc(subtitle)}</text>
  <rect x="{pill_x}" y="22" width="{pill_w}" height="28" rx="14" fill="{pill_bg}" stroke="{pill_border}" stroke-width="1"/>
  <text x="{pill_x + pill_w / 2:.1f}" y="40" text-anchor="middle" font-size="11.5" font-weight="700" fill="{pill_ink}">{esc(tag_label)}</text>
  <line x1="32" y1="78" x2="{width - 32}" y2="78" stroke="{PALETTE['border_soft']}" stroke-width="1.5"/>

  <!-- Body -->
  {body}

  <!-- Footer -->
  <line x1="32" y1="{height - 40}" x2="{width - 32}" y2="{height - 40}" stroke="{PALETTE['border_soft']}" stroke-width="1"/>
  <text x="32" y="{height - 18}" font-size="10.5" fill="{PALETTE['muted']}">{esc(footer_left)}</text>
  <text x="{width - 32}" y="{height - 18}" text-anchor="end" font-size="10.5" font-weight="600" fill="{PALETTE['ink_mid']}">{esc(footer_right)}</text>
</svg>
'''


def card(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str = PALETTE["surface"],
    stroke: str = PALETTE["border_soft"],
    top_accent: str | None = None,
    rx: int = 10,
) -> str:
    parts = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1.2" filter="url(#cardShadow)"/>'
    ]
    if top_accent:
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="5" rx="3" fill="{top_accent}"/>'
        )
    return "\n".join(parts)


def pill(
    x: float,
    y: float,
    text: str,
    *,
    bg: str,
    fg: str,
    stroke: str | None = None,
    font_size: float = 10.5,
    h: float = 22,
    pad_x: float = 10,
) -> tuple[str, float]:
    w = max(56.0, len(text) * (font_size * 0.60) + pad_x * 2)
    st = f' stroke="{stroke}" stroke-width="1"' if stroke else ""
    svg = (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h / 2:.1f}" fill="{bg}"{st}/>'
        f'<text x="{x + w / 2:.1f}" y="{y + h * 0.68:.1f}" text-anchor="middle" '
        f'font-size="{font_size}" font-weight="700" fill="{fg}">{esc(text)}</text>'
    )
    return svg, w


def multiline_text(
    x: float,
    y: float,
    text: str,
    *,
    max_chars: int,
    font_size: float = 12,
    line_height: float = 16.5,
    fill: str = PALETTE["ink_mid"],
    font_weight: str = "400",
    anchor: str = "start",
    cls: str = "",
) -> str:
    lines = wrap_lines(text, max_chars)
    cls_attr = f' class="{cls}"' if cls else ""
    out: list[str] = []
    for i, ln in enumerate(lines):
        out.append(
            f'<text x="{x:.1f}" y="{y + i * line_height:.1f}" text-anchor="{anchor}" '
            f'font-size="{font_size}" font-weight="{font_weight}" fill="{fill}"{cls_attr}>{esc(ln)}</text>'
        )
    return "\n".join(out)


def chevron_timeline(
    x: float,
    y: float,
    w: float,
    h: float,
    phases: list[tuple[str, str, str, str]],
) -> str:
    """Render an IEEE HT x UNDP official 4-phase chevron progression bar."""
    n = len(phases)
    gap = 6
    tip = 16
    seg_w = (w - gap * (n - 1)) / n
    out: list[str] = []
    for i, (phase_lbl, title, dates, color) in enumerate(phases):
        sx = x + i * (seg_w + gap)
        if i == 0:
            pts = f"{sx:.1f},{y:.1f} {sx + seg_w - tip:.1f},{y:.1f} {sx + seg_w:.1f},{y + h / 2:.1f} {sx + seg_w - tip:.1f},{y + h:.1f} {sx:.1f},{y + h:.1f}"
        elif i == n - 1:
            pts = f"{sx:.1f},{y:.1f} {sx + seg_w:.1f},{y:.1f} {sx + seg_w:.1f},{y + h:.1f} {sx:.1f},{y + h:.1f} {sx + tip:.1f},{y + h / 2:.1f}"
        else:
            pts = f"{sx:.1f},{y:.1f} {sx + seg_w - tip:.1f},{y:.1f} {sx + seg_w:.1f},{y + h / 2:.1f} {sx + seg_w - tip:.1f},{y + h:.1f} {sx:.1f},{y + h:.1f} {sx + tip:.1f},{y + h / 2:.1f}"
        cx = sx + seg_w / 2 + (3 if i > 0 else -4)
        out.append(f'<polygon points="{pts}" fill="{color}"/>')
        out.append(
            f'<text x="{cx:.1f}" y="{y + 20:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#E0F2FE">{esc(phase_lbl)}</text>'
        )
        out.append(
            f'<text x="{cx:.1f}" y="{y + 39:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#FFFFFF">{esc(title)}</text>'
        )
        out.append(
            f'<text x="{cx:.1f}" y="{y + 56:.1f}" text-anchor="middle" font-size="11" fill="#F1F5F9">{esc(dates)}</text>'
        )
    return "\n".join(out)
