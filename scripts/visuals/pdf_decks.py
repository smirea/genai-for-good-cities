# SPDX-License-Identifier: Apache-2.0
"""Pure-vector 12-slide 16:9 widescreen PDF pitch deck generator (ReportLab + Apache-2.0 Roboto)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from scripts.visuals.city_charts import OFFICIAL_PHASES, UNSCR_1244, LiveCityMetrics

PAGE_W = 960.0
PAGE_H = 540.0

COL_NAVY = HexColor("#0B1F4D")
COL_NAVY_MID = HexColor("#173B82")
COL_RIVNE_HERO = HexColor("#0F2942")
COL_SKOPJE_HERO = HexColor("#063B2C")
COL_BLUE = HexColor("#0284C7")
COL_CYAN = HexColor("#0EA5E9")
COL_VIOLET = HexColor("#6D28D9")
COL_MAGENTA = HexColor("#A21CAF")
COL_TEAL = HexColor("#0D9488")
COL_GREEN = HexColor("#059669")
COL_AMBER = HexColor("#D97706")
COL_RED = HexColor("#DC2626")
COL_BG = HexColor("#F8FAFC")
COL_WHITE = HexColor("#FFFFFF")
COL_ALT = HexColor("#F1F5F9")
COL_BORDER = HexColor("#CBD5E1")
COL_BORDER_SOFT = HexColor("#E2E8F0")
COL_INK = HexColor("#0F172A")
COL_INK_MID = HexColor("#334155")
COL_MUTED = HexColor("#64748B")
COL_LIGHT = HexColor("#CBD5E1")

_FONTS_REGISTERED = False


def _ensure_fonts(repo_root: Path) -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    fonts_dir = repo_root / "packages" / "genie-overlay" / "genie_overlay" / "data" / "fonts"
    pdfmetrics.registerFont(TTFont("Roboto", str(fonts_dir / "Roboto-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Roboto-Bold", str(fonts_dir / "Roboto-Bold.ttf")))
    _FONTS_REGISTERED = True


def _safe(text: str) -> str:
    """Ensure every symbol exists in bundled Apache-2.0 Roboto TTF (no blank glyph gaps)."""
    return text.replace("→", "->").replace("✓", "+")


def _wrap(c: Canvas, text: str, font: str, size: float, max_w: float) -> list[str]:
    words = _safe(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        trial = f"{cur} {w}"
        if c.stringWidth(trial, font, size) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def _draw_wrapped(
    c: Canvas,
    x: float,
    y_top: float,
    text: str,
    *,
    font: str = "Roboto",
    size: float = 10.5,
    leading: float = 14.5,
    max_w: float = 380.0,
    color: HexColor = COL_INK_MID,
    max_lines: int | None = None,
) -> float:
    """Draw wrapped text downward starting at y_top (PDF coordinates, y=0 at bottom)."""
    c.setFont(font, size)
    c.setFillColor(color)
    lines = _wrap(c, text, font, size, max_w)
    if max_lines is not None:
        lines = lines[:max_lines]
    y = y_top
    for ln in lines:
        c.drawString(x, y, ln)
        y -= leading
    return y


def _slide_frame(
    c: Canvas,
    *,
    slide_num: int,
    total: int,
    kicker: str,
    title: str,
    subtitle: str,
    footer_left: str,
    accent: HexColor,
    hero_bg: HexColor,
    dark: bool = False,
) -> None:
    # Background
    c.setFillColor(hero_bg if dark else COL_BG)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)

    # Top 5pt 3-segment accent bar
    c.setFillColor(COL_VIOLET)
    c.rect(0, PAGE_H - 5, PAGE_W * 0.34, 5, stroke=0, fill=1)
    c.setFillColor(accent)
    c.rect(PAGE_W * 0.34, PAGE_H - 5, PAGE_W * 0.33, 5, stroke=0, fill=1)
    c.setFillColor(COL_TEAL)
    c.rect(PAGE_W * 0.67, PAGE_H - 5, PAGE_W * 0.33, 5, stroke=0, fill=1)

    # Header text
    c.setFont("Roboto-Bold", 9.0)
    c.setFillColor(HexColor("#7DD3FC") if dark else accent)
    c.drawString(36, PAGE_H - 30, _safe(kicker))

    c.setFont("Roboto-Bold", 24.0 if dark else 20.5)
    c.setFillColor(COL_WHITE if dark else COL_NAVY)
    c.drawString(36, PAGE_H - 56 if dark else PAGE_H - 53, _safe(title))

    _draw_wrapped(
        c,
        36,
        PAGE_H - 76 if dark else PAGE_H - 72,
        subtitle,
        font="Roboto",
        size=11.0,
        leading=14.0,
        max_w=PAGE_W - 72,
        color=COL_LIGHT if dark else COL_MUTED,
        max_lines=2,
    )

    if not dark:
        c.setStrokeColor(COL_BORDER_SOFT)
        c.setLineWidth(1.0)
        c.line(36, PAGE_H - 94, PAGE_W - 36, PAGE_H - 94)

    # Footer
    c.setStrokeColor(HexColor("#334155") if dark else COL_BORDER_SOFT)
    c.setLineWidth(0.8)
    c.line(36, 30, PAGE_W - 36, 30)
    c.setFont("Roboto", 8.3)
    c.setFillColor(COL_LIGHT if dark else COL_MUTED)
    c.drawString(36, 15, footer_left[:125])
    c.setFont("Roboto-Bold", 8.8)
    c.drawRightString(PAGE_W - 36, 15, f"{slide_num:02d} / {total:02d}")


def _card(
    c: Canvas,
    x: float,
    y_bot: float,
    w: float,
    h: float,
    *,
    accent: HexColor | None = None,
    fill: HexColor = COL_WHITE,
    stroke: HexColor = COL_BORDER_SOFT,
) -> None:
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(0.9)
    c.roundRect(x, y_bot, w, h, 8, stroke=1, fill=1)
    if accent:
        c.setFillColor(accent)
        c.roundRect(x, y_bot + h - 4, w, 4, 2, stroke=0, fill=1)


def _draw_hero_pills(c: Canvas, y_bot: float, labels: list[str]) -> None:
    px = 36.0
    c.setFont("Roboto-Bold", 9.4)
    for lbl in labels:
        safe_lbl = _safe(lbl)
        pw = c.stringWidth(safe_lbl, "Roboto-Bold", 9.4) + 24.0
        c.setFillColor(HexColor("#1E3A6E"))
        c.setStrokeColor(HexColor("#38BDF8"))
        c.setLineWidth(0.8)
        c.roundRect(px, y_bot, pw, 24, 12, stroke=1, fill=1)
        c.setFillColor(COL_WHITE)
        c.drawCentredString(px + pw / 2, y_bot + 8.5, safe_lbl)
        px += pw + 10.0


def _draw_metric_row(
    c: Canvas,
    y_bot: float,
    h: float,
    items: list[tuple[HexColor, str, str, str]],
    *,
    dark: bool = False,
) -> None:
    gap = 12.0
    cw = (PAGE_W - 72 - gap * (len(items) - 1)) / len(items)
    for i, (acc, lbl, val, sub) in enumerate(items):
        x = 36 + i * (cw + gap)
        fill = HexColor("#162B5A") if dark else COL_WHITE
        stroke = HexColor("#334155") if dark else COL_BORDER_SOFT
        _card(c, x, y_bot, cw, h, accent=acc, fill=fill, stroke=stroke)
        c.setFont("Roboto-Bold", 8.5)
        c.setFillColor(HexColor("#BAE6FD") if dark else COL_MUTED)
        c.drawString(x + 12, y_bot + h - 22, lbl.upper())
        c.setFont("Roboto-Bold", 16.5)
        c.setFillColor(COL_WHITE if dark else COL_NAVY)
        c.drawString(x + 12, y_bot + h - 46, val)
        _draw_wrapped(
            c,
            x + 12,
            y_bot + h - 66,
            sub,
            font="Roboto",
            size=9.5,
            leading=13.0,
            max_w=cw - 24,
            color=COL_LIGHT if dark else COL_INK_MID,
            max_lines=4,
        )


def _draw_two_columns(
    c: Canvas,
    left_title: str,
    left_bullets: list[str],
    right_title: str,
    right_bullets: list[str],
    acc_l: HexColor,
    acc_r: HexColor,
) -> None:
    cw = (PAGE_W - 72 - 16) / 2
    y_bot, h = 50.0, 382.0
    for idx, (title, bullets, acc) in enumerate([(left_title, left_bullets, acc_l), (right_title, right_bullets, acc_r)]):
        x = 36 + idx * (cw + 16)
        _card(c, x, y_bot, cw, h, accent=acc)
        c.setFont("Roboto-Bold", 13.0)
        c.setFillColor(COL_NAVY)
        c.drawString(x + 16, y_bot + h - 28, title)
        c.setStrokeColor(COL_BORDER_SOFT)
        c.line(x + 16, y_bot + h - 38, x + cw - 16, y_bot + h - 38)
        yy = y_bot + h - 58
        for b in bullets:
            c.setFillColor(acc)
            c.circle(x + 21, yy + 3.5, 2.6, stroke=0, fill=1)
            yy = _draw_wrapped(c, x + 31, yy, b, font="Roboto", size=10.3, leading=14.2, max_w=cw - 47, color=COL_INK_MID)
            yy -= 10


def _draw_architecture_slide(
    c: Canvas,
    *,
    accent: HexColor,
    l1: tuple[str, list[str]],
    l2: tuple[str, list[str]],
    l3a: tuple[str, list[str]],
    l3b: tuple[str, list[str]],
    l4: list[tuple[str, str, HexColor]],
) -> None:
    cw = (PAGE_W - 72 - 16) / 2
    # Row 1: Layers 1 & 2
    for idx, (title, items, acc) in enumerate([(l1[0], l1[1], COL_NAVY), (l2[0], l2[1], COL_BLUE)]):
        x = 36 + idx * (cw + 16)
        _card(c, x, 316, cw, 114, accent=acc)
        c.setFont("Roboto-Bold", 11.2)
        c.setFillColor(COL_NAVY)
        c.drawString(x + 14, 408, title)
        yy = 390
        for it in items:
            yy = _draw_wrapped(c, x + 14, yy, f"• {it}", size=9.2, leading=12.5, max_w=cw - 28, max_lines=2)
            yy -= 2

    # Row 2: Layers 3A & 3B
    for idx, (title, items, acc) in enumerate([(l3a[0], l3a[1], COL_VIOLET), (l3b[0], l3b[1], accent)]):
        x = 36 + idx * (cw + 16)
        _card(c, x, 168, cw, 130, accent=acc)
        c.setFont("Roboto-Bold", 11.2)
        c.setFillColor(COL_NAVY)
        c.drawString(x + 14, 276, title)
        yy = 258
        for it in items:
            yy = _draw_wrapped(c, x + 14, yy, f"• {it}", size=9.2, leading=12.5, max_w=cw - 28, max_lines=2)
            yy -= 3

    # Connecting arrows
    c.setStrokeColor(COL_BLUE)
    c.setLineWidth(1.8)
    c.line(36 + cw, 372, 36 + cw + 16, 372)
    c.line(36 + cw + 16 + cw / 2, 316, 36 + cw + 16 + cw / 2, 298)
    c.line(36 + cw / 2, 316, 36 + cw / 2, 298)

    # Row 3: 3 Sovereign Infra cards
    w3 = (PAGE_W - 72 - 20) / 3
    for i, (t4, desc, col4) in enumerate(l4):
        x = 36 + i * (w3 + 10)
        _card(c, x, 54, w3, 94, accent=col4)
        c.setFont("Roboto-Bold", 10.5)
        c.setFillColor(COL_NAVY)
        c.drawString(x + 12, 126, t4)
        _draw_wrapped(c, x + 12, 108, desc, size=9.1, leading=12.5, max_w=w3 - 24, color=COL_MUTED, max_lines=3)


def _draw_demo_beats_slide(c: Canvas, cmd: str, beats: list[tuple[str, str, str]], accent: HexColor) -> None:
    # Command banner
    c.setFillColor(COL_INK)
    c.roundRect(36, 392, PAGE_W - 72, 36, 8, stroke=0, fill=1)
    c.setFont("Roboto-Bold", 11.5)
    c.setFillColor(HexColor("#38BDF8"))
    c.drawString(52, 406, cmd)

    # 2x2 grid of timed demo beats
    cw = (PAGE_W - 72 - 16) / 2
    ch = 154.0
    positions = [(36, 224), (36 + cw + 16, 224), (36, 56), (36 + cw + 16, 56)]
    for (x, y_bot), (timing, head, detail) in zip(positions, beats, strict=True):
        _card(c, x, y_bot, cw, ch, accent=accent)
        c.setFillColor(HexColor("#E0F2FE"))
        c.roundRect(x + 14, y_bot + ch - 30, 92, 18, 9, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 9.0)
        c.setFillColor(HexColor("#075985"))
        c.drawCentredString(x + 60, y_bot + ch - 24, timing)
        c.setFont("Roboto-Bold", 12.2)
        c.setFillColor(COL_NAVY)
        c.drawString(x + 14, y_bot + ch - 52, head)
        _draw_wrapped(c, x + 14, y_bot + ch - 72, detail, size=9.8, leading=13.8, max_w=cw - 28, color=COL_INK_MID)


def _draw_roadmap_budget_slide(
    c: Canvas,
    p3_items: list[tuple[str, int, HexColor]],
    p4_items: list[tuple[str, int, HexColor]],
    transfer_note: str,
) -> None:
    # 4-phase chevron progression bar (Slide 15)
    gap = 6.0
    n = len(OFFICIAL_PHASES)
    seg_w = (PAGE_W - 72 - gap * (n - 1)) / n
    y_bot, bh = 368.0, 56.0
    phase_cols = [COL_NAVY, COL_BLUE, COL_VIOLET, COL_MAGENTA]
    for i, ((plbl, ptitle, pdates, _), pcol) in enumerate(zip(OFFICIAL_PHASES, phase_cols, strict=True)):
        sx = 36 + i * (seg_w + gap)
        c.setFillColor(pcol)
        c.roundRect(sx, y_bot, seg_w, bh, 7, stroke=0, fill=1)
        cx = sx + seg_w / 2
        c.setFont("Roboto-Bold", 8.0)
        c.setFillColor(HexColor("#E0F2FE"))
        c.drawCentredString(cx, y_bot + bh - 15, plbl)
        c.setFont("Roboto-Bold", 10.5)
        c.setFillColor(COL_WHITE)
        c.drawCentredString(cx, y_bot + bh - 31, ptitle)
        c.setFont("Roboto", 8.8)
        c.setFillColor(HexColor("#F1F5F9"))
        c.drawCentredString(cx, y_bot + 10, pdates)

    # Two zero-profit budget cards
    cw = (PAGE_W - 72 - 16) / 2
    for idx, (title, sub, total_usd, items, acc) in enumerate([
        ("Phase 3 Prototyping — $10,000 USD", "April – July 2027 (4 months) · Zero-profit direct costs", 10000, p3_items, COL_VIOLET),
        ("Phase 4 Pilot & Transfer — $30,000 USD", "July – December 2027 (6 months) · Solution Transfer to City", 30000, p4_items, COL_MAGENTA),
    ]):
        x = 36 + idx * (cw + 16)
        _card(c, x, 102, cw, 250, accent=acc)
        c.setFont("Roboto-Bold", 12.2)
        c.setFillColor(COL_NAVY)
        c.drawString(x + 14, 328, title)
        c.setFont("Roboto", 9.2)
        c.setFillColor(COL_MUTED)
        c.drawString(x + 14, 313, sub)

        # Stacked bar
        bx = x + 14
        bar_w = cw - 28
        for _lbl, amt, col in items:
            sw = bar_w * (amt / total_usd)
            c.setFillColor(col)
            c.roundRect(bx, 282, max(4, sw - 2), 20, 3, stroke=0, fill=1)
            if sw >= 42:
                c.setFont("Roboto-Bold", 8.2)
                c.setFillColor(COL_WHITE)
                c.drawCentredString(bx + sw / 2, 289, f"${amt:,}")
            bx += sw

        for r_i, (lbl, amt, col) in enumerate(items):
            ry = 256 - r_i * 28
            c.setFillColor(col)
            c.roundRect(x + 14, ry - 2, 10, 10, 2, stroke=0, fill=1)
            c.setFont("Roboto", 9.6)
            c.setFillColor(COL_INK)
            c.drawString(x + 30, ry, lbl)
            c.setFont("Roboto-Bold", 9.6)
            c.setFillColor(COL_NAVY)
            c.drawRightString(x + cw - 14, ry, f"${amt:,} ({amt * 100 // total_usd}%)")

    # Transfer guarantee strip
    _card(c, 36, 50, PAGE_W - 72, 38, fill=HexColor("#CCFBF1"), stroke=COL_TEAL)
    c.setFont("Roboto-Bold", 9.8)
    c.setFillColor(HexColor("#115E59"))
    c.drawString(50, 65, f"Solution Transfer Guarantee: {transfer_note}")


# ---------------------------------------------------------------------------
# City-specific pure-vector data chart slides (Slides 5, 6, 7)
# ---------------------------------------------------------------------------
def _draw_pristina_routes_chart(c: Canvas, routes: list[dict[str, Any]]) -> None:
    _card(c, 36, 56, PAGE_W - 72, 376, accent=COL_BLUE)
    c.setFont("Roboto-Bold", 11.5)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 408, "Live Corridor Metrics vs. Placeholder Thresholds (Snapshot 2026-11-w4)")

    c.setFont("Roboto-Bold", 8.8)
    c.setFillColor(COL_MUTED)
    c.drawString(52, 384, "CORRIDOR")
    c.setFillColor(COL_VIOLET)
    c.drawString(216, 384, "HEADWAY VARIANCE (% · 25% limit)")
    c.setFillColor(COL_BLUE)
    c.drawString(500, 384, "PEAK DELAY (min · 8m limit)")
    c.setFillColor(COL_NAVY)
    c.drawString(735, 384, "30D COMPL.")
    c.drawString(835, 384, "STATUS")

    vx0, vscale = 216.0, 5.0
    dx0, dscale = 500.0, 15.0
    c.setStrokeColor(COL_RED)
    c.setDash(3, 2)
    c.line(vx0 + 25 * vscale, 84, vx0 + 25 * vscale, 376)
    c.setStrokeColor(COL_AMBER)
    c.line(dx0 + 8 * dscale, 84, dx0 + 8 * dscale, 376)
    c.setDash()

    short_corridor = {
        "1": "Bregu i Diellit",
        "1A": "Qendra -> Airport",
        "3": "Mati -> Veternik",
        "3B": "Kodra e Trimave",
        "3C": "Bregu -> Kalabria",
        "4": "Matiqan / Gërmia",
        "7C": "Emshir -> Qendra",
    }
    for idx, r in enumerate(routes):
        ry = 346 - idx * 38
        if idx % 2 == 0:
            c.setFillColor(COL_ALT)
            c.roundRect(46, ry - 8, PAGE_W - 92, 32, 4, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 10.2)
        c.setFillColor(COL_NAVY)
        c.drawString(54, ry + 4, f"Line {r['route_id']}")
        c.setFont("Roboto", 8.8)
        c.setFillColor(COL_MUTED)
        c.drawString(100, ry + 4, short_corridor.get(r["route_id"], r["route_name_en"].split(" — ")[0][:18]))

        if r["data_status"] == "insufficient_evidence":
            c.setFillColor(HexColor("#FEE2E2"))
            c.setStrokeColor(COL_RED)
            c.roundRect(216, ry - 2, 488, 20, 4, stroke=1, fill=1)
            c.setFont("Roboto-Bold", 8.8)
            c.setFillColor(HexColor("#991B1B"))
            c.drawCentredString(460, ry + 5, f"INSUFFICIENT EVIDENCE — Stale GPS ({r['gps_age_hours']}h age, {r['gps_coverage_pct']}% cov) — KPIs suppressed")
            s_bg, s_fg, s_txt = HexColor("#FEE2E2"), HexColor("#991B1B"), "ABSTAINED"
        else:
            hv = float(r["headway_variance_pct"] or 0.0)
            pd = float(r["mean_peak_delay_min"] or 0.0)
            c.setFillColor(COL_RED if hv >= 25.0 else COL_VIOLET)
            c.roundRect(vx0, ry, max(8.0, hv * vscale), 16, 3, stroke=0, fill=1)
            c.setFont("Roboto-Bold", 9.0)
            c.setFillColor(COL_INK)
            c.drawString(vx0 + hv * vscale + 6, ry + 4, f"{hv:.1f}%")

            c.setFillColor(COL_AMBER if pd >= 8.0 else COL_BLUE)
            c.roundRect(dx0, ry, max(8.0, pd * dscale), 16, 3, stroke=0, fill=1)
            c.setFillColor(COL_INK)
            c.drawString(dx0 + pd * dscale + 6, ry + 4, f"{pd:.1f}m")
            flagged = hv >= 25.0 or pd >= 8.0 or int(r["complaints_30d_total"]) >= 15
            s_bg, s_fg, s_txt = (
                (HexColor("#FEF3C7"), HexColor("#92400E"), "FLAGGED")
                if flagged
                else (HexColor("#CCFBF1"), HexColor("#115E59"), "NOMINAL")
            )

        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(COL_INK)
        c.drawCentredString(768, ry + 4, str(r["complaints_30d_total"]))
        c.setFillColor(s_bg)
        c.roundRect(826, ry - 2, 76, 20, 10, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 8.2)
        c.setFillColor(s_fg)
        c.drawCentredString(864, ry + 5, s_txt)


def _draw_pristina_catchment_chart(c: Canvas, spatial: dict[str, Any], line3: dict[str, Any]) -> None:
    _card(c, 36, 56, 530, 376, accent=COL_AMBER)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 408, "Walking Distance to Nearest In-Jurisdiction Stop (m)")
    nbhs = sorted(spatial["neighborhoods"], key=lambda n: -n["nearest_stop_distance_m"])
    bx0, bscale = 198.0, 0.30
    c.setStrokeColor(COL_RED)
    c.setDash(4, 2)
    c.line(bx0 + 500 * bscale, 84, bx0 + 500 * bscale, 386)
    c.setDash()
    c.setFont("Roboto-Bold", 8.5)
    c.setFillColor(COL_RED)
    c.drawString(bx0 + 500 * bscale + 4, 72, "500m placeholder threshold")

    for idx, n in enumerate(nbhs[:7]):
        ry = 358 - idx * 40
        dist = float(n["nearest_stop_distance_m"])
        out = bool(n["outside_catchment"])
        lbl = n["name_sq"].split(" — ")[0][:21]
        c.setFont("Roboto-Bold", 9.6)
        c.setFillColor(COL_INK)
        c.drawString(52, ry + 5, lbl)
        c.setFillColor(COL_AMBER if out else COL_TEAL)
        c.roundRect(bx0, ry, max(10.0, dist * bscale), 18, 4, stroke=0, fill=1)
        c.setFillColor(COL_NAVY)
        c.drawString(bx0 + dist * bscale + 7, ry + 5, f"{dist:.0f}m")

    # Right card: k >= 5 Complementary Suppression
    _card(c, 582, 56, 342, 376, accent=COL_VIOLET)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(598, 408, "Unified k ≥ 5 Privacy Suppression")
    c.setFillColor(COL_NAVY)
    c.roundRect(598, 354, 310, 36, 6, stroke=0, fill=1)
    c.setFont("Roboto-Bold", 10.5)
    c.setFillColor(COL_WHITE)
    c.drawString(610, 368, f"Line 3 Total Complaints (30d): {line3['complaints_30d_total']}")

    ry = 304
    for nbh_name, disp in line3["complaints_by_neighborhood"].items():
        is_s = isinstance(disp, str)
        c.setFillColor(HexColor("#FEF3C7") if is_s else HexColor("#CCFBF1"))
        c.roundRect(598, ry, 310, 40, 6, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(COL_INK)
        c.drawString(610, ry + 24, nbh_name)
        c.setFont("Roboto", 9.0)
        c.setFillColor(HexColor("#92400E") if is_s else HexColor("#115E59"))
        c.drawString(610, ry + 9, f"Displayed: {disp}")
        ry -= 48

    _draw_wrapped(
        c,
        598,
        136,
        "Complementary suppression blocks subtraction attacks: suppressing only one <5 cell would expose it via (Total - Known). Our engine suppresses the second-smallest cell identically across UI, API, and PDFs.",
        size=9.1,
        leading=13.0,
        max_w=310,
        color=COL_MUTED,
    )


def _draw_rivne_dual_payback_chart(c: Canvas, runs: dict[str, dict[str, Any]]) -> None:
    _card(c, 36, 56, PAGE_W - 72, 376, accent=COL_TEAL)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 408, "Dual Owner vs. Municipal Fiscal Payback — Andriy 1978 OSBB (4,200 m², 540 Gcal/yr)")

    legend = [
        ("Owner 0%", COL_RED),
        ("Owner 40%", COL_AMBER),
        ("Owner 50%", COL_BLUE),
        ("Owner 70%", COL_VIOLET),
        ("Municipal Fiscal (Real Cost, 0% Grant)", COL_GREEN),
    ]
    lx = 52.0
    for lbl, col in legend:
        c.setFillColor(col)
        c.roundRect(lx, 386, 10, 10, 2, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 8.6)
        c.setFillColor(COL_INK)
        c.drawString(lx + 14, 388, lbl)
        lx += c.stringWidth(lbl, "Roboto-Bold", 8.6) + 28

    y0 = 114.0
    yscale = 235.0 / 28.0
    for yr in [0, 5, 10, 15, 20, 25]:
        gy = y0 + yr * yscale
        c.setStrokeColor(COL_BORDER_SOFT)
        c.line(82, gy, 906, gy)
        c.setFont("Roboto", 8.5)
        c.setFillColor(COL_MUTED)
        c.drawRightString(76, gy - 3, f"{yr}y")

    r0, r40, r50, r70 = runs["0%"]["scenarios"], runs["40%"]["scenarios"], runs["50%"]["scenarios"], runs["70%"]["scenarios"]
    centers = [214.0, 496.0, 778.0]
    bw, gap = 36.0, 6.0
    for idx in range(3):
        s0, s40, s50, s70 = r0[idx], r40[idx], r50[idx], r70[idx]
        vals = [
            (s0["owner_payback_years"]["mid_years"] or 25.0, COL_RED),
            (s40["owner_payback_after_grant_years"]["mid_years"] or 0.0, COL_AMBER),
            (s50["owner_payback_after_grant_years"]["mid_years"] or 0.0, COL_BLUE),
            (s70["owner_payback_after_grant_years"]["mid_years"] or 0.0, COL_VIOLET),
            (s0["municipal_fiscal_payback_years"]["mid_years"] or 0.0, COL_GREEN),
        ]
        gx0 = centers[idx] - (5 * bw + 4 * gap) / 2.0
        for b_i, (yv, col) in enumerate(vals):
            bx = gx0 + b_i * (bw + gap)
            bh = yv * yscale
            c.setFillColor(col)
            c.roundRect(bx, y0, bw, bh, 3, stroke=0, fill=1)
            c.setFont("Roboto-Bold", 8.6)
            c.setFillColor(COL_NAVY)
            c.drawCentredString(bx + bw / 2, y0 + bh + 5, f"{yv:.1f}y")
        short = s0["title_en"].split("(")[0].strip()
        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(COL_NAVY)
        c.drawCentredString(centers[idx], 92, short)
        c.setFont("Roboto", 8.6)
        c.setFillColor(COL_MUTED)
        c.drawCentredString(centers[idx], 77, f"CapEx {s0['capex_uah']['mid']/1e6:.2f}M UAH · Life {s0['measure_lifetime_years']}y")


def _draw_rivne_waterfall_chart(c: Canvas, runs: dict[str, dict[str, Any]]) -> None:
    pkg_b = next(s for s in runs["50%"]["scenarios"] if "deep" in s["scenario_id"] or "package_b" in s["scenario_id"])
    hb = pkg_b["heat_balance_breakdown"]
    area = 4200.0
    before = float(hb["specific_heat_before_kwh_m2"])
    after = float(hb["specific_heat_after_kwh_m2"])
    dw = float(hb["wall_delta_kwh"]) / area
    dr = float(hb["roof_delta_kwh"]) / area
    dwin = float(hb["windows_delta_kwh"]) / area
    ditp = float(hb["itp_delta_kwh"]) / area

    co2_mid = float(pkg_b["annual_co2_reduction_tonnes"]["mid"])
    _card(c, 36, 56, PAGE_W - 72, 376, accent=COL_BLUE)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 408, f"DBN V.2.6-31:2021 Zone I Heat-Balance Waterfall (HDD={hb['hdd_k_days']} · -40.3% / -{co2_mid:.1f} t CO₂/yr)")

    y0 = 122.0
    scale = 232.0 / 165.0
    for tick in [0, 40, 80, 120, 160]:
        gy = y0 + tick * scale
        c.setStrokeColor(COL_BORDER_SOFT)
        c.line(82, gy, 906, gy)
        c.setFont("Roboto", 8.5)
        c.setFillColor(COL_MUTED)
        c.drawRightString(76, gy - 3, str(tick))

    cur = before
    steps = [
        ("Baseline Panel", "540 Gcal/yr", 0.0, before, COL_NAVY, f"{before:.1f}"),
        ("Wall R 0.9 -> 4.0", f"-{hb['wall_delta_kwh']/1000:.1f} MWh", cur - dw, cur, COL_BLUE, f"-{dw:.1f}"),
        ("Roof R 1.3 -> 6.0", f"-{hb['roof_delta_kwh']/1000:.1f} MWh", cur - dw - dr, cur - dw, COL_CYAN, f"-{dr:.1f}"),
        ("Windows", f"-{hb['windows_delta_kwh']/1000:.1f} MWh", cur - dw - dr - dwin, cur - dw - dr, COL_VIOLET, f"-{dwin:.1f}"),
        ("Building ІТП", f"-{hb['itp_delta_kwh']/1000:.1f} MWh", after, cur - dw - dr - dwin, COL_AMBER, f"-{ditp:.1f}"),
        ("Post-Retrofit", "-40.3% cut", 0.0, after, COL_GREEN, f"{after:.1f}"),
    ]
    col_w = 96.0
    dx = 136.0
    for i, (lbl, sub, lo, hi, col, val_txt) in enumerate(steps):
        sx = 102 + i * dx
        yb = y0 + lo * scale
        yt = y0 + hi * scale
        c.setFillColor(col)
        c.roundRect(sx, yb, col_w, max(6.0, yt - yb), 4, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 10.2)
        c.setFillColor(COL_NAVY)
        c.drawCentredString(sx + col_w / 2, yt + 6, val_txt)
        c.setFont("Roboto-Bold", 9.2)
        c.setFillColor(COL_INK)
        c.drawCentredString(sx + col_w / 2, 100, lbl)
        c.setFont("Roboto", 8.4)
        c.setFillColor(col)
        c.drawCentredString(sx + col_w / 2, 84, sub)


def _draw_rivne_sme_chart(c: Canvas, iryna_run: dict[str, Any]) -> None:
    _card(c, 36, 56, 540, 376, accent=COL_AMBER)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 408, "SME Bakery Outage Resilience (180 m² · 12 kW · 6 h/day Outages)")
    for i, sc in enumerate(iryna_run["scenarios"]):
        yb = 296 - i * 112
        _card(c, 52, yb, 508, 96, fill=COL_ALT, stroke=COL_BORDER_SOFT)
        c.setFont("Roboto-Bold", 10.8)
        c.setFillColor(COL_NAVY)
        c.drawString(66, yb + 74, sc["title_en"])
        cap = sc["capex_uah"]
        pb = sc["owner_payback_after_grant_years"]["display_mid"]
        co2 = sc["annual_co2_reduction_tonnes"]["mid"]
        c.setFont("Roboto", 9.5)
        c.setFillColor(COL_INK_MID)
        c.drawString(66, yb + 54, f"CapEx: {cap['mid']/1e6:.2f}M UAH ({cap['low']/1e6:.2f}–{cap['high']/1e6:.2f}M) · Payback: {pb} · CO₂: -{co2:.1f} t/yr")
        auto = sc["outage_autonomy_hours"]
        if auto:
            pct = min(1.0, auto["mid"] / 8.0)
            c.setFillColor(COL_BORDER_SOFT)
            c.roundRect(66, yb + 22, 260, 14, 7, stroke=0, fill=1)
            c.setFillColor(COL_AMBER)
            c.roundRect(66, yb + 22, 260 * pct, 14, 7, stroke=0, fill=1)
            c.setFont("Roboto-Bold", 9.4)
            c.setFillColor(HexColor("#92400E"))
            c.drawString(336, yb + 25, f"Autonomy: {auto['mid']:.2f} h [{auto['low']:.1f}–{auto['high']:.2f} h]")
        else:
            c.setFont("Roboto-Bold", 9.4)
            c.setFillColor(HexColor("#115E59"))
            c.drawString(66, yb + 25, f"Thermal envelope savings: {sc['annual_energy_savings_kwh']['mid']/1000:.1f} MWh/yr")

    _card(c, 592, 56, 332, 376, accent=COL_RED)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(608, 408, "Wartime OPSEC & Scope Guardrails")
    rules = [
        ("Zero Coordinates Stored", "District-only location; street address strictly optional and never geocoded.", COL_RED),
        ("Municipal ЦТП Out of Scope", "Models building-side ІТП only; never exposes shared heating substations.", COL_AMBER),
        ("HTTP 422 Industrial Guard", "Rejects industrial machinery/kiln process audits; building premises only.", COL_VIOLET),
        ("Ukrainian & English Only", "Strict uk/en interface and corpus; zero ru locale anywhere.", COL_BLUE),
    ]
    for i, (rt, rd, col) in enumerate(rules):
        yb = 314 - i * 80
        _card(c, 608, yb, 300, 68, fill=COL_ALT, stroke=COL_BORDER_SOFT)
        c.setFillColor(col)
        c.rect(608, yb, 4, 68, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(COL_NAVY)
        c.drawString(620, yb + 48, rt)
        _draw_wrapped(c, 620, yb + 33, rd, size=8.8, leading=12.0, max_w=278, color=COL_INK_MID)


def _draw_skopje_uhi_chart(c: Canvas, impact: list[dict[str, Any]]) -> None:
    _card(c, 36, 56, PAGE_W - 72, 376, accent=COL_RED)
    c.setFont("Roboto-Bold", 11.5)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 408, "10-Municipality Urban Heat Island (+°C), Biotope Canopy (%) & Priority Score")
    c.setFont("Roboto-Bold", 8.5)
    c.setFillColor(COL_MUTED)
    c.drawString(52, 386, "MUNICIPALITY (MK / SQ)")
    c.setFillColor(COL_RED)
    c.drawString(268, 386, "UHI DELTA (+°C)")
    c.setFillColor(COL_GREEN)
    c.drawString(494, 386, "BIOTOPE CANOPY (%)")
    c.setFillColor(COL_AMBER)
    c.drawString(734, 386, "OVERDUE")
    c.setFillColor(COL_NAVY)
    c.drawString(808, 386, "PRIORITY TIER")

    for idx, row in enumerate(impact):
        ry = 356 - idx * 30
        if idx % 2 == 0:
            c.setFillColor(COL_ALT)
            c.roundRect(46, ry - 5, PAGE_W - 92, 26, 4, stroke=0, fill=1)
        lbl = f"{row['name_mk']} / {row['name_sq']}"[:31]
        uhi = float(row["uhi_delta_c"])
        can = float(row["biotope_canopy_pct"])
        ov = int(row["overdue_obligation_trees"])
        tier = str(row["priority_tier"])
        score = float(row["priority_score"])
        c.setFont("Roboto-Bold", 9.1)
        c.setFillColor(COL_INK)
        c.drawString(52, ry + 4, lbl)
        c.setFillColor(COL_RED)
        c.roundRect(268, ry + 1, uhi * 37.0, 14, 3, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 8.6)
        c.setFillColor(HexColor("#991B1B"))
        c.drawString(274 + uhi * 37.0, ry + 4, f"+{uhi:.1f}°C")
        c.setFillColor(COL_GREEN)
        c.roundRect(494, ry + 1, can * 4.3, 14, 3, stroke=0, fill=1)
        c.setFillColor(HexColor("#065F46"))
        c.drawString(500 + can * 4.3, ry + 4, f"{can:.1f}%")
        c.setFillColor(COL_RED if ov > 0 else COL_MUTED)
        c.drawCentredString(754, ry + 4, str(ov))
        bg = HexColor("#FEE2E2") if tier == "critical" else HexColor("#FEF3C7") if tier == "high" else HexColor("#CCFBF1")
        fg = HexColor("#991B1B") if tier == "critical" else HexColor("#92400E") if tier == "high" else HexColor("#115E59")
        c.setFillColor(bg)
        c.roundRect(800, ry - 1, 108, 18, 9, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 8.0)
        c.setFillColor(fg)
        c.drawCentredString(854, ry + 4, f"{tier.upper()} ({score:.1f})")


def _draw_skopje_anti_greenwash_slide(c: Canvas) -> None:
    stages = [
        ("1. Permit / DXF Intake", COL_NAVY, "mk/sq/en PDF, text, or experimental ASCII DXF (DWG → HTTP 422). Fail-closed investor PII & EMBG redaction BEFORE SQLite save."),
        ("2. Parcel Match & Flags", COL_BLUE, "Detects (КО, КП) ambiguity, OCR <0.75, & permit duplicates. Official Green Cadastre stays byte-identical (vN unchanged)."),
        ("3. 3-Role Approval Gate", COL_VIOLET, "Only cadastre_approver commits (403 others, 409 stale, 422 unresolved flags). Mandatory human review of ambiguity/OCR/PII."),
    ]
    sw = (PAGE_W - 72 - 32) / 3
    for i, (st, col, desc) in enumerate(stages):
        sx = 36 + i * (sw + 16)
        _card(c, sx, 286, sw, 144, accent=col)
        c.setFont("Roboto-Bold", 11.2)
        c.setFillColor(COL_NAVY)
        c.drawString(sx + 14, 406, st)
        _draw_wrapped(c, sx + 14, 384, desc, size=9.5, leading=13.5, max_w=sw - 28, color=COL_INK_MID)

    # Split banner
    c.setFillColor(COL_NAVY)
    c.roundRect(365, 250, 230, 22, 11, stroke=0, fill=1)
    c.setFont("Roboto-Bold", 9.0)
    c.setFillColor(COL_WHITE)
    c.drawCentredString(480, 257, "ANTI-GREENWASHING SPLIT COMMIT")

    cw = (PAGE_W - 72 - 16) / 2
    _card(c, 36, 56, cw, 180, accent=COL_GREEN)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(HexColor("#115E59"))
    c.drawString(52, 212, "A. Official Green Cadastre (vN -> vN+1)")
    yy = 190
    for b in [
        "Records verified physical tree removals immediately on approval",
        "NEVER adds planned compensatory plantings before field verification",
        "Transactional outbox indexes approved record into OKF_skopje_v1",
        "Exported as Layer 1 RFC 7946 GeoJSON for City of Skopje QGIS",
    ]:
        yy = _draw_wrapped(c, 52, yy, f"+ {b}", size=9.4, leading=13.0, max_w=cw - 28)
        yy -= 6

    _card(c, 36 + cw + 16, 56, cw, 180, accent=COL_AMBER)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(HexColor("#92400E"))
    c.drawString(52 + cw + 16, 212, "B. Separate Obligations Register (Excluded)")
    yy = 190
    for b in [
        "Lifecycle: planned -> executed -> verified (auto-flags overdue)",
        "Supports partial verification (e.g., 3 of 6 verified -> 3 overdue)",
        "Promotes new trees into Official Cadastre ONLY after field check",
        "counted_in_official_cadastre = false until field inspection",
    ]:
        yy = _draw_wrapped(c, 52 + cw + 16, yy, f"! {b}", size=9.4, leading=13.0, max_w=cw - 28)
        yy -= 6


def _draw_skopje_crs_botany_slide(c: Canvas) -> None:
    # Top CRS chain
    _card(c, 36, 286, PAGE_W - 72, 144, accent=COL_TEAL)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 406, "Deterministic Geodesic Pipeline (pyproj — Zero Coordinate Guesswork)")
    steps = [
        ("EPSG:6316", "Macedonian State Grid", "Legacy cadastral & DXF inputs", COL_NAVY),
        ("EPSG:32634", "UTM Zone 34N (Metric)", "Exact polygon-edge /spatial/near", COL_TEAL),
        ("EPSG:4326", "RFC 7946 GeoJSON", "3 separate QGIS export layers", COL_GREEN),
    ]
    bw = 264.0
    for i, (code, name, note, col) in enumerate(steps):
        sx = 52 + i * 296
        _card(c, sx, 304, bw, 86, fill=COL_ALT, stroke=col)
        c.setFont("Roboto-Bold", 12.0)
        c.setFillColor(col)
        c.drawString(sx + 14, 368, code)
        c.setFont("Roboto-Bold", 10.2)
        c.setFillColor(COL_NAVY)
        c.drawString(sx + 14, 349, name)
        c.setFont("Roboto", 9.0)
        c.setFillColor(COL_MUTED)
        c.drawString(sx + 14, 329, note)

    cw = (PAGE_W - 72 - 16) / 2
    _card(c, 36, 56, cw, 212, accent=COL_GREEN)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52, 244, "Trilingual Botanical & Dendrometry Normalization")
    for i, (a, b, tag) in enumerate([
        ("липа (mk) / bli (sq)", "-> Tilia spp.", "Canonical genus"),
        ("јавор (mk) / panjë (sq)", "-> Acer spp.", "Canonical genus"),
        ("чинар (mk) / rrapi (sq)", "-> Platanus orientalis", "Canonical species"),
        ("Circumference 94.25 cm", "-> DBH 30.0 cm (÷ π)", "Prevents 3.14× error"),
    ]):
        ry = 212 - i * 36
        c.setFont("Roboto", 9.6)
        c.setFillColor(COL_INK)
        c.drawString(52, ry, a)
        c.setFont("Roboto-Bold", 9.6)
        c.setFillColor(HexColor("#115E59"))
        c.drawString(206, ry, b)
        c.setFont("Roboto", 8.6)
        c.setFillColor(COL_MUTED)
        c.drawRightString(36 + cw - 14, ry, tag)

    _card(c, 36 + cw + 16, 56, cw, 212, accent=COL_BLUE)
    c.setFont("Roboto-Bold", 11.8)
    c.setFillColor(COL_NAVY)
    c.drawString(52 + cw + 16, 244, "CAD Format Guardrails & 3-Layer QGIS Export")
    for i, (lbl, badge, bg, fg) in enumerate([
        ("Proprietary .DWG Upload", "HTTP 422 Rejected", HexColor("#FEE2E2"), HexColor("#991B1B")),
        ("Open ASCII .DXF Upload", "Experimental + CRS Flag", HexColor("#FEF3C7"), HexColor("#92400E")),
        ("Layer 1: Official Cadastre", "/cadastre/export.geojson", HexColor("#CCFBF1"), HexColor("#115E59")),
        ("Layers 2 & 3: Obligations + UHI", "/obligations & /priority-greening", HexColor("#E0F2FE"), HexColor("#075985")),
    ]):
        ry = 208 - i * 38
        c.setFont("Roboto-Bold", 9.5)
        c.setFillColor(COL_INK)
        c.drawString(52 + cw + 16, ry + 4, lbl)
        c.setFillColor(bg)
        c.roundRect(692, ry - 3, 216, 20, 10, stroke=0, fill=1)
        c.setFont("Roboto-Bold", 8.4)
        c.setFillColor(fg)
        c.drawCentredString(800, ry + 3, badge)


# ---------------------------------------------------------------------------
# Public generator for each city's 12-slide pure-vector PDF deck
# ---------------------------------------------------------------------------
def generate_city_pdf_deck(city: str, out_path: Path, metrics: LiveCityMetrics, repo_root: Path) -> None:
    _ensure_fonts(repo_root)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(out_path), pagesize=(PAGE_W, PAGE_H))
    c.setAuthor("GenAI for Good Challenge Team (Apache-2.0)")

    total = 12

    if city == "pristina":
        hero, acc = COL_NAVY, COL_BLUE
        foot = UNSCR_1244
        c.setTitle("Pristina Transit Route Planning AI Assistant — Pitch Deck")

        # 1. Cover
        _slide_frame(c, slide_num=1, total=total, kicker="IEEE HUMANITARIAN TECHNOLOGIES × UNDP · GENAI FOR GOOD: CITIES EDITION", title="Pristina¹ Transit Route Planning AI Assistant", subtitle="Preparatory, Evidence-Grounded Municipal Decision Support for the Pristina Mobility Department & Trafiku Urban", footer_left=foot, accent=acc, hero_bg=hero, dark=True)
        _draw_hero_pills(c, 366, ["SDG 11.2 · Sustainable Transport", "SDG 16 · Effective Governance", "Trilingual: en · sq · sr (Latn+Cyrl)", "100% Apache-2.0 · GENIE.AI + OPEA"])
        _draw_metric_row(c, 118, 198, [
            (HexColor("#38BDF8"), "Core Architecture", "GENIE.AI + OPEA", "Upstream language_registry.json patch adding Albanian (sq) & Serbian (sr)."),
            (HexColor("#A78BFA"), "Flagging Engine", "6 Rule Families", "Deterministic headway variance, peak delay, complaint surge, stale GPS, walk catchment."),
            (HexColor("#34D399"), "Privacy & Safety", "k ≥ 5 + CAS 409", "Complementary suppression + dual-pass directive guard across en, sq, sr."),
            (HexColor("#FBBF24"), "Phase 3–4 Funding", "Up to $40,000", "Zero-profit budget through Dec 2027 Solution Transfer to City."),
        ], dark=True)
        c.showPage()

        # 2. Challenge & UNDP alignment
        _slide_frame(c, slide_num=2, total=total, kicker="USE CASE ALIGNMENT (20%) · MUNICIPAL NEED & UNDP OBJECTIVES", title="Rapid Urban Growth Outpaces Static Transit Review Workflows", subtitle="Connecting UNDP Strategic Objectives (Effective Governance, Healthy Planet, Prosperity) to real Pristina¹ corridor bottlenecks", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Current Planner Friction", [
            "Growth areas (Veternik South 979m, Mati 2 East 970m, Kalabria SW 748m) exceed 500m walk catchments.",
            "Corridor KPIs, stale GPS telemetry (Line 4: 100h age), and trilingual resident reports live in disconnected spreadsheets.",
            "Upstream ITU GENIE.AI (41 languages) omits both Albanian (sq) and Serbian (sr).",
            "Planners require auditable evidence briefs — never unauthorized AI directives altering bus routes.",
        ], "UNDP Framework & SDG Alignment (Official Slide 7)", [
            "SDG 11.2 (Sustainable Public Transport): surfaces underserved corridors for equitable frequency planning.",
            "SDG 16.6 (Accountable Institutions): immutable revisions, HTTP 409 CAS conflict guards, full disposition audit.",
            "UNDP Digital & AI Transformation Accelerator: self-hosted Apache-2.0 stack ready for City transfer.",
            "Strict Sensitivity Compliance: UNSCR 1244 (1999) footnote everywhere; zero political borders drawn.",
        ], COL_BLUE, COL_VIOLET)
        c.showPage()

        # 3. Working Prototype
        _slide_frame(c, slide_num=3, total=total, kicker="WORKING PROTOTYPE · PROVEN & BUILT_SYNTHETIC", title="One-Command Launch, Trilingual UX & Honest Evidence Tagging", subtitle="Runs 100% locally on open-source software with zero commercial cloud APIs", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_metric_row(c, 226, 178, [
            (COL_BLUE, "One-Command Boot", "bun run pristina", "Starts OPEA :8101, BFF :3101 & Vue 3 UI :5101 (auto-opens browser)."),
            (COL_GREEN, "Default + Local UI", "EN | SQ | SR", "Opens in English (en) with instant Albanian & Serbian switch."),
            (COL_VIOLET, "Automated Proof", "12 Pytest + 3 BFF", "Zero lint errors, standalone export verified, Apache-2.0 clean."),
            (COL_AMBER, "Committee Packet", "Trilingual PDF", "Apache-2.0 Roboto TTF renders Albanian & Serbian Cyrillic cleanly."),
        ])
        _card(c, 36, 152, PAGE_W - 72, 46, fill=HexColor("#DCFCE7"), stroke=COL_GREEN)
        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(HexColor("#166534"))
        c.drawString(50, 171, "PROVEN: Upstream sq/sr patch, Keycloak RBAC, CAS 409, k ≥ 5 complementary suppression, dual-pass directive guard, PDF export.")
        _card(c, 36, 98, PAGE_W - 72, 44, fill=HexColor("#FEF3C7"), stroke=COL_AMBER)
        c.setFillColor(HexColor("#92400E"))
        c.drawString(50, 116, "BUILT_SYNTHETIC: 7 Trafiku Urban corridor fixtures & placeholder thresholds pending Phase 2 live municipal GTFS/AVL calibration.")
        c.showPage()

        # 4. Architecture
        _slide_frame(c, slide_num=4, total=total, kicker="TECHNICAL APPROACH (35%) · SOVEREIGN GENIE.AI + OPEA", title="Wire-Compatible GENIE.AI Overlay with Trilingual Patch", subtitle="Preserves ITU GENIE.AI contracts while adding Albanian (sq), Serbian (sr), and deterministic transit engines", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_architecture_slide(
            c, accent=COL_BLUE,
            l1=("1. Pristina Planner Web UI (Vue 3 · en/sq/sr)", ["Staff-only Mobility Dept. workspace (EN default + sq/sr)", "Zero-border corridor map & interactive catchment slider", "Monday Committee Packet PDF export & source evidence drawer"]),
            l2=("2. Shared Bun BFF + Keycloak OIDC RBAC", ["Manifest-driven reverse proxy & SSE chat orchestrator", "Keycloak RS256 JWKS + city_scope='pristina' enforcement", "2-Role RBAC: mobility_planner vs. read-only mobility_analyst"]),
            l3a=("3A. GENIE.AI OPEA Overlay (FastAPI)", ["Upstream patch adding sq + sr (Latin & Cyrillic)", "Entity-safe English SSOT glossary protecting corridor names", "Dual-pass directive guard blocking prescriptive route orders"]),
            l3b=("3B. Deterministic Transit Engine (SQLite CAS)", ["6 deterministic rule families + stale-GPS abstention", "Immutable flag revisions + HTTP 409 CAS on stale saves", "Unified k ≥ 5 primary + complementary suppression"]),
            l4=[
                ("4A. ArangoDB 3.11.14", "Pinned to last Apache-2.0 release for OKF_pristina_v1 hybrid search.", COL_TEAL),
                ("4B. Granite / Qwen Open Models", "Self-hosted vLLM + TEI on municipal/EU GPU; zero cloud API lock-in.", COL_VIOLET),
                ("4C. VictoriaMetrics & Traces", "Apache-2.0 OTel observability; zero citizen PII in spans or logs.", COL_NAVY),
            ],
        )
        c.showPage()

        # 5. Live Route Diagnostics
        _slide_frame(c, slide_num=5, total=total, kicker="LIVE ENGINE EVIDENCE · CORRIDOR DIAGNOSTICS", title="Deterministic Flagging Across All 7 Corridors (2026-11-w4)", subtitle="Flags Line 3 (42% headway variance, 10.6m delay) and cleanly abstains on Line 4 when GPS is 100h stale", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_pristina_routes_chart(c, metrics.pristina_routes)
        c.showPage()

        # 6. Catchment & k>=5
        _slide_frame(c, slide_num=6, total=total, kicker="SPATIAL EQUITY & PRIVACY · ZERO-BORDER CATCHMENT", title="Identifying Edge-Growth Gaps Without Exposing Citizens", subtitle="Metric walking distances surface underserved neighborhoods while unified k ≥ 5 suppression blocks subtraction attacks", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_pristina_catchment_chart(c, metrics.pristina_spatial, metrics.pristina_line3_profile)
        c.showPage()

        # 7. Five-Pillar Guardrails
        _slide_frame(c, slide_num=7, total=total, kicker="RESPONSIBLE AI & GOVERNANCE · HARD-CODED IN CODE", title="Five Enforced Guardrails — Zero Unchecked AI Directives", subtitle="Verified in automated tests and CI checks before any transit evidence reaches a planner or brief", footer_left=foot, accent=acc, hero_bg=hero)
        pillars = [
            (COL_VIOLET, "1. Directive Guard", "Dual-pass en/sq/sr", "Blocks prescriptive route or stop orders before streaming."),
            (COL_RED, "2. GPS Abstention", "Line 4: 100h Stale", "Suppresses headway & delay KPIs when GPS >72h or <50% cov."),
            (COL_AMBER, "3. Privacy k ≥ 5", "Complementary", "Applies primary + secondary suppression identically everywhere."),
            (COL_BLUE, "4. Audit CAS 409", "Immutable Revs", "Blocks stale disposition overwrites; logs every planner note."),
        ]
        _draw_metric_row(c, 224, 188, pillars)
        _card(c, 36, 98, PAGE_W - 72, 92, accent=COL_TEAL)
        c.setFont("Roboto-Bold", 12.0)
        c.setFillColor(COL_NAVY)
        c.drawString(52, 166, "5. Constitutional & Cartographic Safeguard — UNSCR 1244 (1999) & Zero Political Borders")
        _draw_wrapped(c, 52, 146, "Every dossier document, SVG chart, web UI view, PDF committee packet, and slide includes the UNSCR 1244 (1999) footnote and draws zero political borders. Cross-department permitting scope stays strictly OFF by default.", size=10.2, leading=14.2, max_w=PAGE_W - 104, color=COL_INK_MID)
        c.showPage()

        # 8. 3-Min Demo Script
        _slide_frame(c, slide_num=8, total=total, kicker="LIVE 3-MINUTE DEMO SCRIPT · VERIFIABLE INTERACTIONS", title="Live Walkthrough Choreography for Panel Judges", subtitle="Every beat runs live against local FastAPI + BFF + Vue 3 endpoints with instant PDF output", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_demo_beats_slide(c, "bun run pristina   # Opens http://127.0.0.1:5101 (EN default | SQ | SR)", [
            ("0:00 – 0:40", "1. Guarded Trilingual Chat", "Switch EN/SQ/SR pills in header; ask a prescriptive reroute question to show the dual-pass directive guard abstaining, then open the English SSOT + original source citation drawer."),
            ("0:40 – 1:30", "2. Deterministic Flags & CAS Audit", "Compare Line 3 (42% variance) vs. Line 4 (Stale GPS abstention). Record a Mobility Planner disposition with rationale and inspect immutable audit history."),
            ("1:30 – 2:20", "3. Zero-Border Map & Committee PDF", "Drag the catchment slider (500m → 750m) on the dark corridor schematic to watch Veternik & Mati 2 update live, then export the Monday Committee Packet PDF."),
            ("2:20 – 3:00", "4. k ≥ 5 Privacy Feedback Dashboard", "Show unified k ≥ 5 primary + complementary suppression across neighborhoods and explicit DPIA warning on synthetic social-media sentiment."),
        ], acc)
        c.showPage()

        # 9. Impact KPIs
        _slide_frame(c, slide_num=9, total=total, kicker="IMPACT POTENTIAL (25%) · MEASURABLE PHASE 4 TARGETS", title="From Fragmented Spreadsheets to Weekly Evidence Briefs", subtitle="Concrete pilot KPIs evaluated with Pristina Mobility Department planners during July–December 2027", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Target Municipal Pilot Outcomes (PHASE4_PILOT)", [
            "≥ 60% reduction in planner time spent assembling Monday route-review evidence packets from raw feeds.",
            "100% traceability of flagged corridors to versioned data snapshots, threshold profiles, and planner dispositions.",
            "Zero unauthorized route directives and zero k < 5 re-identification disclosures across all committee exports.",
            "Full trilingual parity across Albanian (sq), Serbian (sr Latin+Cyrillic), and English (en).",
        ], "Regional Open-Source Multiplier", [
            "Upstream ITU GENIE.AI language_registry.json patch immediately unlocks sq and sr for any regional city.",
            "Manifest-driven Shared BFF (`city.manifest.json`) enables zero-fork onboarding for neighboring municipalities.",
            "100% Apache-2.0 stack guarantees long-term municipal IT sovereignty after December 2027.",
        ], COL_TEAL, COL_BLUE)
        c.showPage()

        # 10. Official Slide 15 Roadmap & Budget
        _slide_frame(c, slide_num=10, total=total, kicker="DELIVERY PLAN & ZERO-PROFIT BUDGET · OFFICIAL SLIDE 15", title="Aligned to IEEE HT × UNDP Phases Through Dec 2027 Handover", subtitle="Phase 2 Sprint (Feb–Mar), Phase 3 Prototype ($10K, Apr–Jul), and 6-Month Phase 4 Pilot & Transfer ($30K, Jul–Dec 2027)", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_roadmap_budget_slide(c, [
            ("Core Engineering & Trilingual NLP", 4000, COL_NAVY),
            ("EU/Municipal GPU Prototype Hosting", 2500, COL_BLUE),
            ("Field Validation & Trilingual QA", 1500, COL_VIOLET),
            ("Security / Pen-Test / Accessibility", 1000, COL_TEAL),
            ("Contingency & Open-Source Packaging", 1000, COL_AMBER),
        ], [
            ("6-Mo Sovereign GPU + Staging ($1,200/mo+HA)", 9600, COL_NAVY),
            ("Live Trafiku Urban GTFS/AVL Integration", 9600, COL_BLUE),
            ("Planner Training & Committee Workshops", 4800, COL_VIOLET),
            ("External Security & Privacy DPIA Audit", 3000, COL_TEAL),
            ("Handover Runbooks & Solution Transfer", 3000, COL_MAGENTA),
        ], "Apache-2.0 repo, Docker Compose + Keycloak realm & Mobility Dept. handover by Dec 2027.")
        c.showPage()

        # 11. Team & Verification
        _slide_frame(c, slide_num=11, total=total, kicker="TEAM CAPABILITY (20%) & VERIFICATION PROOF", title="Verified Engineering Discipline & Portal-Ready Team Structure", subtitle="Automated verification proves code quality, OSI licensing, and standalone repository isolation", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Automated Quality & License Gates (PROVEN)", [
            "All backend & overlay tests passing via pytest + Bun BFF tests + oxlint + bun check + Vite build.",
            "Automated license audit proves 100% OSI-permissive dependencies (Apache-2.0, MIT, BSD-3-Clause).",
            "Automated submission audit validates UNSCR 1244 compliance, zero commercial vendor brands, and zero PII.",
            "Standalone single-city export ships fresh uv.lock + bun.lock passing CI frozen installs cleanly.",
        ], "Team Roles (Complete Real Bios in IEEE Portal)", [
            "[FILL_IN: Lead AI & Systems Architect — GENIE.AI/OPEA, FastAPI, sovereign GPU & Keycloak OIDC]",
            "[FILL_IN: Geospatial & Civic Data Lead — GTFS/AVL telemetry, QGIS/pyproj & trilingual NLP]",
            "[FILL_IN: Optional Local Civic/Transit Advisor — Pristina Mobility Department engagement]",
            "Phase 1 Zindi Technical Assessment gate prepared with <=3.0B compliant reproducible pipeline.",
        ], COL_GREEN, COL_VIOLET)
        c.showPage()

        # 12. Closing
        _slide_frame(c, slide_num=12, total=total, kicker="SOLUTION TRANSFER COMMITMENT · DECEMBER 2027", title="Built for Institutional Ownership — Ready for Phase 2 Sprint", subtitle="Open-source, trilingual, evidence-only transit intelligence designed to outlive the pilot", footer_left=foot, accent=acc, hero_bg=hero, dark=True)
        _draw_metric_row(c, 118, 168, [
            (HexColor("#38BDF8"), "Run Live Today", "bun run pristina", "Full stack boots locally in seconds with auto-open Web UI."),
            (HexColor("#34D399"), "License Sovereignty", "100% Apache-2.0", "Zero GPL/AGPL/CC-BY-NC & zero commercial API lock-in."),
            (HexColor("#A78BFA"), "Ethical Proof", "5 Hard Guardrails", "Directive guard, stale-GPS abstention, k ≥ 5, CAS 409, UNSCR 1244."),
            (HexColor("#FBBF24"), "Handover Target", "31 Dec 2027", "Complete runbooks, Keycloak realm & Mobility Dept. transfer."),
        ], dark=True)
        c.showPage()

    elif city == "rivne":
        hero, acc = COL_RIVNE_HERO, COL_TEAL
        foot = "Rivne Energy Efficiency Office & Office for Decarbonisation · Preliminary indicative estimate only · Apache-2.0"
        c.setTitle("Rivne Energy Advisory AI Assistant — Pitch Deck")

        # 1. Cover
        _slide_frame(c, slide_num=1, total=total, kicker="IEEE HUMANITARIAN TECHNOLOGIES × UNDP · GENAI FOR GOOD: CITIES EDITION", title="Rivne Energy Advisory AI Assistant", subtitle="Preliminary Building Modernization, Dual Fiscal Payback & Wartime Outage Resilience for Rivne Residents, SMEs & Advisors", footer_left=foot, accent=acc, hero_bg=hero, dark=True)
        _draw_hero_pills(c, 366, ["SDG 7.3 · Energy Efficiency", "SDG 13 · Climate & Grid Resilience", "Bilingual: en · uk (Zero ru)", "100% Apache-2.0 · GENIE.AI + OPEA"])
        _draw_metric_row(c, 118, 198, [
            (HexColor("#38BDF8"), "Physics Core", "DBN V.2.6-31:2021", "Climate Zone I (HDD=3,650) deterministic heat-balance & R-value engine."),
            (HexColor("#34D399"), "Dual Payback", "Owner + Municipal", "Exposes 12.4 yr municipal payback hidden by regulated heating tariffs."),
            (HexColor("#FBBF24"), "Wartime OPSEC", "Zero Coordinates", "Anonymous capability tokens; municipal ЦТП strictly out of scope."),
            (HexColor("#A78BFA"), "Phase 3–4 Funding", "Up to $40,000", "Zero-profit budget through Dec 2027 Solution Transfer to Rivne offices."),
        ], dark=True)
        c.showPage()

        # 2. Challenge & UNDP Alignment
        _slide_frame(c, slide_num=2, total=total, kicker="USE CASE ALIGNMENT (20%) · MUNICIPAL NEED & UNDP OBJECTIVES", title="Solving Tariff Distortion & Grid Resilience Under Wartime OPSEC", subtitle="Advancing UNDP Strategic Objectives (Crisis Resilience, Healthy Planet, Prosperity) for Rivne's Energy Efficiency Office", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Core Bottlenecks for Rivne Buildings & Advisors", [
            "Regulated district heat tariffs (1,920 UAH/Gcal) mask deep retrofits as 24.9-yr paybacks for OSBBs, hiding 12.4-yr municipal payback at real cost (3,850 UAH/Gcal).",
            "Small businesses (bakeries burning 5,040 L/yr diesel during 6 h/day blackouts) need honest solar+LFP autonomy ranges.",
            "Upstream ITU GENIE.AI omits Ukrainian (uk); wartime OPSEC forbids geocoding addresses or mapping shared ЦТП substations.",
            "Preliminary guidance must never claim legal equivalence to a certified Ukrainian energy audit.",
        ], "UNDP Framework & SDG Alignment (Official Slide 7)", [
            "SDG 7.3 (Energy Efficiency): cuts heating intensity 149.5 → 89.3 kWh/m²·yr (-40.3%, -253 MWh/yr).",
            "SDG 13.1 (Crisis & Climate Resilience): models SME outage backup (4.4–5.5 h) while cutting 10.7 t CO₂/yr diesel.",
            "UNDP Sustainable Finance Accelerator: live 0/40/50/70% Energodim grant sensitivity accelerates applications.",
            "Dual Public + Assisted-Use Access: anonymous resident intake + verified Office advisor 4-tier provenance.",
        ], COL_AMBER, COL_GREEN)
        c.showPage()

        # 3. Working Prototype
        _slide_frame(c, slide_num=3, total=total, kicker="WORKING PROTOTYPE · PROVEN & BUILT_SYNTHETIC", title="One-Command Launch, Free-Text Parser & 4-Tier Provenance", subtitle="Public anonymous mode + authenticated Rivne Energy Efficiency Office advisor mode running 100% open-source", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_metric_row(c, 226, 178, [
            (COL_BLUE, "One-Command Boot", "bun run rivne", "Starts OPEA :8102, BFF :3102 & Vue 3 UI :5102 (auto-opens browser)."),
            (COL_GREEN, "Default + Local UI", "EN | UK", "Opens in English (en) with instant Ukrainian toggle (strictly zero ru)."),
            (COL_AMBER, "Stale & Scope Locks", "HTTP 409 + 422", "Blocks stale exports after advisor edit; rejects industrial process audits."),
            (COL_VIOLET, "Cyrillic Reports", "PDF / MD / JSON", "Apache-2.0 Roboto TTF renders full Ukrainian Cyrillic cleanly."),
        ])
        _card(c, 36, 152, PAGE_W - 72, 46, fill=HexColor("#DCFCE7"), stroke=COL_GREEN)
        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(HexColor("#166534"))
        c.drawString(50, 171, "PROVEN: DBN Zone I engine, dual payback, 4-tier provenance, 409 stale-report lock, 422 SME guard, post-translation numeric check, Cyrillic PDF.")
        _card(c, 36, 98, PAGE_W - 72, 44, fill=HexColor("#FEF3C7"), stroke=COL_AMBER)
        c.setFillColor(HexColor("#92400E"))
        c.drawString(50, 116, "BUILT_SYNTHETIC: 2026-Q4 draft UAH tariffs & 3 personas pending Phase 2 Rivne Energy Efficiency Office catalogue sign-off.")
        c.showPage()

        # 4. Architecture
        _slide_frame(c, slide_num=4, total=total, kicker="TECHNICAL APPROACH (35%) · SOVEREIGN GENIE.AI + OPEA", title="Wire-Compatible GENIE.AI Overlay with Ukrainian Patch & DBN Engine", subtitle="Separates deterministic building physics & financial math from grounded bilingual conversational explanations", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_architecture_slide(
            c, accent=COL_AMBER,
            l1=("1. Rivne Advisory Web UI (Vue 3 · en/uk)", ["Public anonymous mode (capability token, zero account/PII)", "Authenticated Energy Efficiency Office Assisted-Use Mode", "Grant sensitivity toggle + Ukrainian Cyrillic PDF report"]),
            l2=("2. Shared Bun BFF + Dual-Access Auth", ["Signed capability tokens for anonymous building profiles", "Keycloak RS256 JWKS for energy_advisor & municipal managers", "HTTP 422 industrial process guard & profile-scoped SSE chat"]),
            l3a=("3A. GENIE.AI OPEA Overlay (FastAPI)", ["Upstream patch adding Ukrainian (uk); zero ru locale", "Post-translation numeric integrity check blocking hallucination", "English SSOT glossary (ОСББ, ІТП, ЦТП, ДБН, Енергодім)"]),
            l3b=("3B. Deterministic DBN V.2.6-31:2021 Engine", ["Zone I (HDD=3,650) transmission + ІТП heat balance", "Dual Owner + Municipal fiscal payback across grant bands", "4-tier provenance & HTTP 409 stale-report export lock"]),
            l4=[
                ("4A. ArangoDB 3.11.14", "Pinned Apache-2.0 OKF_rivne_v1 for DBN clauses & Energodim rules.", COL_TEAL),
                ("4B. Granite / Qwen Open Models", "Self-hosted vLLM + TEI with Ukrainian support; zero external APIs.", COL_VIOLET),
                ("4C. OPSEC Privacy-by-Design", "District-only labels; zero GPS coordinates; municipal ЦТП excluded.", COL_AMBER),
            ],
        )
        c.showPage()

        # 5. Live Dual Payback Chart
        _slide_frame(c, slide_num=5, total=total, kicker="LIVE ENGINE EVIDENCE · DUAL PAYBACK & GRANT SENSITIVITY", title="Unlocking Deep Retrofits: 24.9 yr → 7.5 yr Owner & 12.4 yr Municipal", subtitle="Live scenario output for Andriy's 1978 9-storey OSBB panel building (4,200 m², 540 Gcal/yr baseline)", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_rivne_dual_payback_chart(c, metrics.rivne_andriy_runs)
        c.showPage()

        # 6. DBN Heat Balance Waterfall
        _slide_frame(c, slide_num=6, total=total, kicker="TRANSPARENT PHYSICS · DBN V.2.6-31:2021 ZONE I", title="Every Saved Megawatt-Hour Traces to Explicit R-Value Physics", subtitle="Package B Deep Retrofit cuts specific heating demand from 149.5 -> 89.3 kWh/m²·yr (-40.3%, -252.9 MWh/yr, -62.0 t CO₂/yr)", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_rivne_waterfall_chart(c, metrics.rivne_andriy_runs)
        c.showPage()

        # 7. SME Outage Resilience & OPSEC
        _slide_frame(c, slide_num=7, total=total, kicker="WARTIME RESILIENCE & OPSEC · SME BAKERY TRACK", title="Outage Autonomy Modeling with Zero Critical-Infrastructure Leakage", subtitle="Comparing Hybrid Solar+LFP (2.8 yr net / 3.2 yr gross payback, 4.41 h autonomy) vs. Battery-Only under OPSEC guardrails", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_rivne_sme_chart(c, metrics.rivne_iryna_run)
        c.showPage()

        # 8. 3-Min Demo Script
        _slide_frame(c, slide_num=8, total=total, kicker="LIVE 3-MINUTE DEMO SCRIPT · VERIFIABLE INTERACTIONS", title="Live Walkthrough Choreography for Panel Judges", subtitle="Demonstrating anonymous OSBB modeling, SME resilience, grounded chat, and Assisted-Use Advisor verification", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_demo_beats_slide(c, "bun run rivne   # Opens http://127.0.0.1:5102 (EN default | UK)", [
            ("0:00 – 0:45", "1. One-Click OSBB & Dual Payback", "Click Andriy's 1978 OSBB card; toggle 0% -> 40% -> 50% -> 70% Energodim grant pills and watch Owner vs. Municipal Fiscal Payback bars animate live."),
            ("0:45 – 1:30", "2. SME Outage Resilience & OPSEC", "Click Iryna's Bakery card: compare 4.41 h Solar+LFP autonomy (2.8 yr net payback) vs. Battery-Only buffer and show the HTTP 422 industrial process rejection."),
            ("1:30 – 2:15", "3. Advisor Verification & 409 Stale Lock", "Sign in as Olena (Energy Efficiency Office), verify annual_heating_gcal 540 → 560 with provenance audit note, and show the stale-report lock."),
            ("2:15 – 3:00", "4. Grounded Chat & Ukrainian PDF", "Switch EN → UK in header, ask GENIE.AI about Energodim eligibility & DBN R-values, inspect SSOT citation, and download the Ukrainian Cyrillic PDF."),
        ], acc)
        c.showPage()

        # 9. Impact KPIs
        _slide_frame(c, slide_num=9, total=total, kicker="IMPACT POTENTIAL (25%) · MEASURABLE PHASE 4 TARGETS", title="Scaling Advisory Reach Across Rivne's OSBBs, SMEs & Municipal Stock", subtitle="Targeted outcomes measured with Rivne's Energy Efficiency Office & Office for Decarbonisation in Jul–Dec 2027", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Target Municipal Pilot Outcomes (PHASE4_PILOT)", [
            "3× advisor consultation throughput via structured citizen self-intake + one-click Assisted-Use verification.",
            "≥ 250 preliminary OSBB, SME, and municipal building modernization packages delivered in the 6-month pilot.",
            "100% tariff/programme freshness visibility via automated 180-day catalogue staleness warnings.",
            "Zero OPSEC/PII incidents: zero GPS coordinates stored and clear non-audit legal disclaimers everywhere.",
        ], "National Replication Across Ukrainian Cities", [
            "DBN V.2.6-31:2021 parametric engine extends directly to Ukrainian Climate Zone II by swapping HDD & R targets.",
            "Upstream GENIE.AI Ukrainian (uk) patch benefits every Ukrainian municipality adopting ITU GENIE.AI.",
            "Apache-2.0 stack & dated JSON tariff catalogue enable fast handover to municipal Energy Managers nationwide.",
        ], COL_GREEN, COL_BLUE)
        c.showPage()

        # 10. Roadmap & Budget
        _slide_frame(c, slide_num=10, total=total, kicker="DELIVERY PLAN & ZERO-PROFIT BUDGET · OFFICIAL SLIDE 15", title="Aligned to IEEE HT × UNDP Phases Through Dec 2027 Handover", subtitle="Phase 2 Sprint (Feb–Mar), Phase 3 Prototype ($10K, Apr–Jul), and 6-Month Phase 4 Pilot & Transfer ($30K, Jul–Dec 2027)", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_roadmap_budget_slide(c, [
            ("Core Engineering & DBN Calibration", 4000, COL_NAVY),
            ("EU/Municipal GPU Prototype Hosting", 2500, COL_BLUE),
            ("Ukrainian QA & Advisor Usability", 1500, COL_VIOLET),
            ("OPSEC / Security / Accessibility Audit", 1000, COL_TEAL),
            ("Contingency & Open-Source Packaging", 1000, COL_AMBER),
        ], [
            ("6-Mo Sovereign GPU + HA ($1,200/mo+HA)", 9600, COL_NAVY),
            ("Rivne Office Integration & Catalogue Sync", 9600, COL_BLUE),
            ("OSBB / SME / Advisor Training Clinics", 4800, COL_VIOLET),
            ("Independent Security & OPSEC Review", 3000, COL_TEAL),
            ("Handover Runbooks & Solution Transfer", 3000, COL_MAGENTA),
        ], "Apache-2.0 stack, dated UAH tariff/programme catalogue & Rivne office handover by Dec 2027.")
        c.showPage()

        # 11. Team & Verification
        _slide_frame(c, slide_num=11, total=total, kicker="TEAM CAPABILITY (20%) & VERIFICATION PROOF", title="Verified Engineering Discipline & Portal-Ready Team Structure", subtitle="Automated verification proves DBN physics accuracy, OPSEC compliance, and standalone export hygiene", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Automated Quality & License Gates (PROVEN)", [
            "All Rivne DBN & provenance tests passing via pytest + Bun BFF tests + oxlint + bun check + Vite build.",
            "Automated submission audit enforces uk/en-only manifest (zero ru), zero commercial vendors, zero PII.",
            "Automated license audit proves 100% OSI-permissive dependencies (Apache-2.0, MIT, BSD-3-Clause).",
            "Standalone single-city export ships fresh uv.lock + bun.lock passing CI frozen installs cleanly.",
        ], "Team Roles (Complete Real Bios in IEEE Portal)", [
            "[FILL_IN: Lead AI & Systems Architect — GENIE.AI/OPEA, FastAPI, sovereign GPU & Keycloak OIDC]",
            "[FILL_IN: Building Physics & Energy Policy Lead — DBN V.2.6-31:2021, Energodim finance & Ukrainian QA]",
            "[FILL_IN: Optional Local Civic/Energy Advisor — Rivne Energy Efficiency Office liaison]",
            "Phase 1 Zindi Technical Assessment gate prepared with <=3.0B compliant reproducible pipeline.",
        ], COL_TEAL, COL_AMBER)
        c.showPage()

        # 12. Closing
        _slide_frame(c, slide_num=12, total=total, kicker="SOLUTION TRANSFER COMMITMENT · DECEMBER 2027", title="Transparent Physics, Wartime Safety — Ready for Phase 2 Sprint", subtitle="Helping Rivne residents, SMEs, and municipal advisors turn energy pressure into funded retrofits", footer_left=foot, accent=acc, hero_bg=hero, dark=True)
        _draw_metric_row(c, 118, 168, [
            (HexColor("#38BDF8"), "Run Live Today", "bun run rivne", "Full stack boots locally in seconds with auto-open Web UI."),
            (HexColor("#34D399"), "License Sovereignty", "100% Apache-2.0", "Zero GPL/AGPL/CC-BY-NC & zero commercial API lock-in."),
            (HexColor("#FBBF24"), "Wartime Safeguards", "Zero Coords · uk/en", "OPSEC-safe anonymous intake + verified advisor mode."),
            (HexColor("#A78BFA"), "Handover Target", "31 Dec 2027", "Complete runbooks, dated catalogue & Rivne office transfer."),
        ], dark=True)
        c.showPage()

    else:  # skopje
        hero, acc = COL_SKOPJE_HERO, COL_GREEN
        foot = "PE Parks and Greenery / City of Skopje · Internal municipal staff portal only in v1 (no public app) · Apache-2.0"
        c.setTitle("Skopje Green Infrastructure AI Assistant — Pitch Deck")

        # 1. Cover
        _slide_frame(c, slide_num=1, total=total, kicker="IEEE HUMANITARIAN TECHNOLOGIES × UNDP · GENAI FOR GOOD: CITIES EDITION", title="Skopje Green Infrastructure AI Assistant", subtitle="Internal Staff-Only Green Cadastre, Permit Extraction & Anti-Greenwashing Workspace for PE Parks and Greenery / City of Skopje", footer_left=foot, accent=acc, hero_bg=hero, dark=True)
        _draw_hero_pills(c, 366, ["SDG 11.7 · Urban Green Spaces", "SDG 15 · Urban Forestry & Cooling", "Trilingual: en · mk · sq", "Staff-Only v1 · 100% Apache-2.0"])
        _draw_metric_row(c, 118, 198, [
            (HexColor("#34D399"), "Anti-Greenwashing", "Split Registers", "Promised plantings NEVER inflate Official Green Cadastre counts."),
            (HexColor("#38BDF8"), "Privacy & RBAC", "Fail-Closed PII", "Investor names & EMBG scrubbed before persistence; 3-role RBAC."),
            (HexColor("#FBBF24"), "Metric GIS", "EPSG:32634", "Exact polygon-edge spatial lookup + 3 QGIS GeoJSON layers."),
            (HexColor("#A78BFA"), "Phase 3–4 Funding", "Up to $40,000", "Zero-profit budget through Dec 2027 Solution Transfer to PE Parks."),
        ], dark=True)
        c.showPage()

        # 2. Challenge & UNDP Alignment
        _slide_frame(c, slide_num=2, total=total, kicker="USE CASE ALIGNMENT (20%) · MUNICIPAL NEED & UNDP OBJECTIVES", title="Closing the Permit-to-Cadastre Gap Without Paper-Tree Inflation", subtitle="Connecting UNDP Strategic Objectives (Healthy Planet, Effective Governance) to PE Parks & City of Skopje GIS workflows", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Current Municipal Friction", [
            "Felling permits arrive in mk/sq PDFs or CAD files with ambiguous (КО, КП) parcel IDs and investor PII/EMBG.",
            "Counting promised replacement plantings as active canopy masks tree loss in heat-stressed Čair (+4.2°C, 11.6%) and Centar (+3.9°C, 14.2%).",
            "Upstream ITU GENIE.AI (41 languages) omits both Macedonian (mk) and Albanian (sq).",
            "GIS staff need metric EPSG:32634 polygon-edge queries and clean QGIS GeoJSON exports.",
        ], "UNDP Framework & SDG Alignment (Official Slide 7)", [
            "SDG 11.7 & 13.1 (Urban Cooling & Green Equity): ranks 10 Skopje municipalities by UHI, canopy deficit & overdue trees.",
            "SDG 15 & 16.6 (Transparent Governance): mandatory human approval gate + immutable versioned audit ledger.",
            "Strict v1 Boundary: internal municipal staff portal only (staff_only, public_portal=false).",
            "Open GIS Standards: rejects proprietary .DWG (HTTP 422), parses ASCII .DXF experimentally, exports RFC 7946 GeoJSON.",
        ], COL_GREEN, COL_TEAL)
        c.showPage()

        # 3. Working Prototype
        _slide_frame(c, slide_num=3, total=total, kicker="WORKING PROTOTYPE · PROVEN & BUILT_SYNTHETIC", title="One-Command Launch, 3-Role RBAC & Approved-Only GENIE.AI Chat", subtitle="Fail-closed PII redaction, 403/409/422 approval guards, and transactional outbox proven in running code", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_metric_row(c, 226, 178, [
            (COL_GREEN, "One-Command Boot", "bun run skopje", "Starts OPEA :8103, BFF :3103 & Vue 3 UI :5103 (auto-opens browser)."),
            (COL_BLUE, "Default + Local UI", "EN | MK | SQ", "Opens in English (en) with instant Macedonian & Albanian switch."),
            (COL_AMBER, "Approved-Only Chat", "review_status_approved", "OKF_skopje_v1 strictly blocks unreviewed permits & PII."),
            (COL_VIOLET, "Automated Proof", "13 Pytest + 3 BFF", "Zero lint errors, standalone export verified, Apache-2.0 clean."),
        ])
        _card(c, 36, 152, PAGE_W - 72, 46, fill=HexColor("#DCFCE7"), stroke=COL_GREEN)
        c.setFont("Roboto-Bold", 10.0)
        c.setFillColor(HexColor("#166534"))
        c.drawString(50, 171, "PROVEN: Fail-closed PII redaction, (КО, КП) ambiguity detection, 403/409/422 gates, split registers, EPSG:32634 spatial, 3 QGIS layers.")
        _card(c, 36, 98, PAGE_W - 72, 44, fill=HexColor("#FEF3C7"), stroke=COL_AMBER)
        c.setFillColor(HexColor("#92400E"))
        c.drawString(50, 116, "BUILT_SYNTHETIC: 10-municipality UHI/biotope & permit fixtures pending Phase 2 City of Skopje GIS layers.")
        c.showPage()

        # 4. Architecture
        _slide_frame(c, slide_num=4, total=total, kicker="TECHNICAL APPROACH (35%) · SOVEREIGN GENIE.AI + OPEA", title="Wire-Compatible GENIE.AI Overlay with mk/sq Patch & Outbox", subtitle="Strictly internal staff portal uniting approved-only RAG chat, permit review queues, and metric GIS", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_architecture_slide(
            c, accent=COL_GREEN,
            l1=("1. Internal Staff Portal (Vue 3 · en/mk/sq)", ["Strict staff-only access (public_portal=false in manifest)", "Side-by-side Official Cadastre vs. Obligations diff queue", "Interactive EPSG:32634 spatial map & 3 QGIS GeoJSON exports"]),
            l2=("2. Shared Bun BFF + Keycloak 3-Role RBAC", ["Keycloak RS256 JWKS + city_scope='skopje' claim check", "cadastre_reviewer vs. cadastre_approver vs. gis_planner", "OKF chat locked to review_status_approved labels only"]),
            l3a=("3A. GENIE.AI OPEA Overlay (FastAPI)", ["Upstream patch adding Macedonian (mk) + Albanian (sq)", "Transactional outbox syncing ONLY approved records to chat", "Fail-closed investor PII & EMBG redaction before persistence"]),
            l3b=("3B. Cadastre & Anti-Greenwashing Engine", ["(КО, КП) parcel ambiguity + HTTP 403/409/422 approval gates", "Separate Obligations Register (counted_in_official_cadastre=false)", "EPSG:6316 → 32634 polygon-edge spatial & circumference→DBH"]),
            l4=[
                ("4A. ArangoDB 3.11.14", "Pinned Apache-2.0 OKF_skopje_v1 strictly gated to approved records.", COL_GREEN),
                ("4B. Granite / Qwen + PyProj", "Self-hosted vLLM + TEI + deterministic metric geodesic geometry.", COL_TEAL),
                ("4C. Immutable Audit Ledger", "Every extraction, edit, approval, rejection & verification logged.", COL_NAVY),
            ],
        )
        c.showPage()

        # 5. Anti-Greenwashing State Machine
        _slide_frame(c, slide_num=5, total=total, kicker="RESPONSIBLE AI & GOVERNANCE · ANTI-GREENWASHING WORKFLOW", title="Structurally Impossible to Inflate Canopy with Unplanted Promises", subtitle="Fail-closed PII redaction before storage, mandatory human approval gates, and physically separated Obligations Register", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_skopje_anti_greenwash_slide(c)
        c.showPage()

        # 6. Live 10-Municipality UHI vs Canopy Chart
        _slide_frame(c, slide_num=6, total=total, kicker="LIVE ENGINE EVIDENCE · 10-MUNICIPALITY CUMULATIVE IMPACT", title="Targeting Planting Where Heat Stress & Canopy Deficit Converge", subtitle="Čair (+4.2°C, 11.6% canopy, 8 overdue) and Centar (+3.9°C, 14.2%, 5 overdue) rank top priority across all 10 municipalities", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_skopje_uhi_chart(c, metrics.skopje_impact)
        c.showPage()

        # 7. Spatial CRS, Dendrometry & CAD Guardrails
        _slide_frame(c, slide_num=7, total=total, kicker="GEOSPATIAL & BOTANICAL PRECISION · DETERMINISTIC ENGINE", title="Exact Metric Projection (EPSG:32634), Dendrometry & Open CAD Hygiene", subtitle="Zero coordinate guesswork, canonical binomial taxonomy across mk/sq/en, and clean 3-layer QGIS GeoJSON export", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_skopje_crs_botany_slide(c)
        c.showPage()

        # 8. 3-Min Demo Script
        _slide_frame(c, slide_num=8, total=total, kicker="LIVE 3-MINUTE DEMO SCRIPT · VERIFIABLE INTERACTIONS", title="Live Walkthrough Choreography for Panel Judges", subtitle="Fail-closed PII redaction, parcel ambiguity resolution, split-register anti-greenwashing, and QGIS spatial queries", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_demo_beats_slide(c, "bun run skopje   # Opens http://127.0.0.1:5103 (EN default | MK | SQ)", [
            ("0:00 – 0:45", "1. Fail-Closed PII & Ambiguity Gate", "Load the Ambiguous Macedonian sample (KP 1234/1 + EMBG): show investor name & EMBG redacted immediately, parcel ambiguity flagged, and approval blocked (HTTP 422)."),
            ("0:45 – 1:35", "2. Edit → Split Anti-Greenwashing Commit", "Pick candidate parcel КО Карпош 1, save edit, then Approve as Approver: Official Cadastre bumps v1 → v2 while 6 planned trees stay excluded in the Obligations Register."),
            ("1:35 – 2:20", "3. Spatial Map, Approved Chat & QGIS", "Open Spatial & Chat tab: click Karpoš 1 on the dark-pine EPSG:32634 map, click Ask GENIE About Site, and download RFC 7946 GeoJSON layers directly."),
            ("2:20 – 3:00", "4. Partial Verification & 10-Municipality UHI", "Inspect overdue counts across all 10 municipalities (Čair +4.2°C top priority), verify partial fulfillment tracking, and switch EN / MK / SQ cleanly."),
        ], acc)
        c.showPage()

        # 9. Impact KPIs
        _slide_frame(c, slide_num=9, total=total, kicker="IMPACT POTENTIAL (25%) · MEASURABLE PHASE 4 TARGETS", title="Accelerating Cadastre Updates While Enforcing Replacement Accountability", subtitle="Concrete pilot KPIs evaluated with PE Parks and Greenery and City of Skopje GIS staff in Jul–Dec 2027", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Target Municipal Pilot Outcomes (PHASE4_PILOT)", [
            "≥ 70% reduction in manual permit-to-cadastre transcription time with 100% human approver sign-off.",
            "100% visibility of overdue and partially fulfilled replacement obligations across all 10 Skopje municipalities.",
            "Zero investor PII / EMBG leaks into storage or chat, and zero paper trees counted in Official Green Cadastre.",
            "Direct QGIS workflow integration via 3 standardized RFC 7946 GeoJSON layers.",
        ], "Regional Open-Source Urban Forestry Multiplier", [
            "Upstream GENIE.AI Macedonian (mk) + Albanian (sq) patch unlocks bilingual municipal AI across the region.",
            "EPSG:6316 / 32634 pipeline and split-register anti-greenwashing pattern transfer to any European city cadastre.",
            "100% Apache-2.0 stack guarantees long-term public ownership by PE Parks and City of Skopje.",
        ], COL_GREEN, COL_TEAL)
        c.showPage()

        # 10. Roadmap & Budget
        _slide_frame(c, slide_num=10, total=total, kicker="DELIVERY PLAN & ZERO-PROFIT BUDGET · OFFICIAL SLIDE 15", title="Aligned to IEEE HT × UNDP Phases Through Dec 2027 Handover", subtitle="Phase 2 Sprint (Feb–Mar), Phase 3 Prototype ($10K, Apr–Jul), and 6-Month Phase 4 Pilot & Transfer ($30K, Jul–Dec 2027)", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_roadmap_budget_slide(c, [
            ("Core Engineering & GIS/DXF Calibration", 4000, COL_NAVY),
            ("Municipal/EU GPU Prototype Hosting", 2500, COL_BLUE),
            ("mk/sq Botanist & Reviewer QA", 1500, COL_VIOLET),
            ("PII Redaction & RBAC Security Audit", 1000, COL_TEAL),
            ("Contingency & Open-Source Packaging", 1000, COL_AMBER),
        ], [
            ("6-Mo Sovereign GPU + GIS Mirror ($1,400/mo+HA)", 11400, COL_NAVY),
            ("Live Cadastre & QGIS Pipeline Integration", 8800, COL_BLUE),
            ("PE Parks & GIS Staff Training Clinics", 4400, COL_VIOLET),
            ("External Data Protection & Security Audit", 2800, COL_TEAL),
            ("Handover Runbooks & Solution Transfer", 2600, COL_MAGENTA),
        ], "Apache-2.0 stack, QGIS GeoJSON connector, Keycloak realm & PE Parks handover by Dec 2027.")
        c.showPage()

        # 11. Team & Verification
        _slide_frame(c, slide_num=11, total=total, kicker="TEAM CAPABILITY (20%) & VERIFICATION PROOF", title="Verified Engineering Discipline & Portal-Ready Team Structure", subtitle="Automated verification proves fail-closed PII, RBAC gates, anti-greenwashing math, and standalone isolation", footer_left=foot, accent=acc, hero_bg=hero)
        _draw_two_columns(c, "Automated Quality & License Gates (PROVEN)", [
            "13 Skopje pytest tests + 11 overlay tests + Bun BFF tests + oxlint + bun check + Vite build all green.",
            "Automated submission audit enforces staff_only v1, review_status_approved chat label, zero commercial vendors.",
            "Automated license audit proves 100% OSI-permissive dependencies (Apache-2.0, MIT, BSD-3-Clause).",
            "Standalone single-city export ships fresh uv.lock + bun.lock passing CI frozen installs cleanly.",
        ], "Team Roles (Complete Real Bios in IEEE Portal)", [
            "[FILL_IN: Lead AI & Systems Architect — GENIE.AI/OPEA, FastAPI, sovereign GPU & Keycloak 3-role RBAC]",
            "[FILL_IN: Geospatial & Urban Forestry Data Lead — pyproj/QGIS, DXF/GeoJSON pipelines & mk/sq QA]",
            "[FILL_IN: Optional Local Forestry/GIS Advisor — PE Parks & Greenery / City of Skopje liaison]",
            "Phase 1 Zindi Technical Assessment gate prepared with <=3.0B compliant reproducible pipeline.",
        ], COL_GREEN, COL_BLUE)
        c.showPage()

        # 12. Closing
        _slide_frame(c, slide_num=12, total=total, kicker="SOLUTION TRANSFER COMMITMENT · DECEMBER 2027", title="Honest Canopy Accounting, Sovereign GIS — Ready for Phase 2 Sprint", subtitle="Built for PE Parks and Greenery and City of Skopje staff ownership from day one", footer_left=foot, accent=acc, hero_bg=hero, dark=True)
        _draw_metric_row(c, 118, 168, [
            (HexColor("#34D399"), "Run Live Today", "bun run skopje", "Full stack boots locally in seconds with auto-open Web UI."),
            (HexColor("#38BDF8"), "Zero Greenwashing", "Split Registers", "Promised plantings stay excluded until field-verified."),
            (HexColor("#FBBF24"), "Privacy & Access", "Staff-Only v1", "Fail-closed PII redaction + 3-role Keycloak RBAC."),
            (HexColor("#A78BFA"), "Handover Target", "31 Dec 2027", "Complete Apache-2.0 stack, QGIS connector & staff handover."),
        ], dark=True)
        c.showPage()

    c.save()
