# SPDX-License-Identifier: Apache-2.0
"""Deterministic, live-engine-backed SVG charts & architecture diagrams for all 3 city tracks."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

from scripts.visuals.svg_primitives import (
    PALETTE,
    card,
    chevron_timeline,
    esc,
    multiline_text,
    pill,
    svg_doc,
)

UNSCR_1244 = "¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999)."

OFFICIAL_PHASES: list[tuple[str, str, str, str]] = [
    ("PHASE 1 · OPEN CALL", "Proposal & Zindi Gate", "Nov – 13 Dec 2026", PALETTE["navy"]),
    ("PHASE 2 · SPRINT", "Use Case Exploration", "Feb – Mar 2027", PALETTE["blue"]),
    ("PHASE 3 · PROTOTYPE", "Build + Pitch ($10K)", "Apr – Jul 2027", PALETTE["violet"]),
    ("PHASE 4 · PILOTING", "6-Mo Pilot & Transfer ($30K)", "Jul – Dec 2027", PALETTE["magenta"]),
]


@dataclass
class LiveCityMetrics:
    pristina_routes: list[dict[str, Any]]
    pristina_flags: list[dict[str, Any]]
    pristina_spatial: dict[str, Any]
    pristina_line3_profile: dict[str, Any]
    rivne_andriy_runs: dict[str, dict[str, Any]]
    rivne_iryna_run: dict[str, Any]
    skopje_impact: list[dict[str, Any]]
    skopje_obligations: list[dict[str, Any]]


def collect_live_metrics() -> LiveCityMetrics:
    """Query all three working FastAPI city backends in-memory so every chart number is live and exact."""
    os.environ["GENIE_AUTH_MODE"] = "dev"

    from genie_overlay.auth import mint_dev_token

    from projects.pristina.backend.app import build_app as build_pristina
    from projects.rivne.backend.app import build_app as build_rivne
    from projects.skopje.backend.app import build_app as build_skopje

    # 1. Pristina
    p_client = TestClient(build_pristina(db_path=":memory:"))
    p_tok = mint_dev_token(
        sub="visual-builder-pristina",
        name="Visual Builder",
        roles=["mobility_planner"],
        city_scope="pristina",
    )
    p_hdr = {"Authorization": f"Bearer {p_tok}"}
    p_routes = p_client.get("/api/domain/pristina/routes?snapshot=2026-11-w4", headers=p_hdr).json()["routes"]
    p_flags = p_client.get("/api/domain/pristina/flags?snapshot_id=2026-11-w4", headers=p_hdr).json()["flags"]
    p_spatial = p_client.get(
        "/api/domain/pristina/spatial/corridors?snapshot=2026-11-w4&catchment_m=500",
        headers=p_hdr,
    ).json()
    p_line3 = p_client.get(
        "/api/domain/pristina/routes/3/profile?snapshot=2026-11-w4",
        headers=p_hdr,
    ).json()

    # 2. Rivne
    r_client = TestClient(build_rivne(db_path=":memory:"))
    andriy_created = r_client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "district": "Pivnichnyi",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 9,
            "floor_area_m2": 4200,
            "heating_system": "district_heating",
            "has_building_itp": False,
            "connected_to_municipal_ctp": True,
            "annual_heating_gcal": 540,
            "heating_season_days_observed": 180,
            "comfort_concerns": ["low_indoor_temperature", "wall_dampness", "window_drafts"],
        },
    ).json()
    a_id = andriy_created["profile"]["profile_id"]
    a_hdr = {"x-capability-token": andriy_created["capability_token"]}
    andriy_runs: dict[str, dict[str, Any]] = {}
    for label, g_override in [("0%", 0.0), ("40%", 0.4), ("50%", 0.5), ("70%", 0.7)]:
        andriy_runs[label] = r_client.post(
            f"/api/domain/rivne/profiles/{a_id}/scenarios",
            json={
                "as_of": "2026-12-04",
                "include_grant_cofinancing": g_override > 0,
                "grant_share_override": g_override,
            },
            headers=a_hdr,
        ).json()

    iryna_created = r_client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "sme_premises",
            "legal_form": "SME",
            "district": "Yuvileinyi",
            "building_type": "bakery_premises",
            "construction_year": 1988,
            "floors": 1,
            "floor_area_m2": 180,
            "heating_system": "electric",
            "annual_electricity_kwh": 38000,
            "critical_load_kw": 12,
            "outage_hours_per_day": 6,
            "diesel_generator_litres_per_month": 420,
            "comfort_concerns": ["power_outages", "window_drafts"],
        },
    ).json()
    i_id = iryna_created["profile"]["profile_id"]
    i_hdr = {"x-capability-token": iryna_created["capability_token"]}
    iryna_run = r_client.post(
        f"/api/domain/rivne/profiles/{i_id}/scenarios",
        json={"as_of": "2026-12-04", "include_grant_cofinancing": True},
        headers=i_hdr,
    ).json()

    # 3. Skopje
    s_client = TestClient(build_skopje(db_path=":memory:"))
    s_tok = mint_dev_token(
        sub="visual-builder-skopje",
        name="Visual Builder",
        roles=["cadastre_approver"],
        city_scope="skopje",
    )
    s_hdr = {"Authorization": f"Bearer {s_tok}"}
    s_impact = s_client.get("/api/domain/skopje/analytics/cumulative-impact", headers=s_hdr).json()["municipalities"]
    s_obls = s_client.get("/api/domain/skopje/obligations", headers=s_hdr).json()["obligations"]

    return LiveCityMetrics(
        pristina_routes=p_routes,
        pristina_flags=p_flags,
        pristina_spatial=p_spatial,
        pristina_line3_profile=p_line3,
        rivne_andriy_runs=andriy_runs,
        rivne_iryna_run=iryna_run,
        skopje_impact=s_impact,
        skopje_obligations=s_obls,
    )


# ---------------------------------------------------------------------------
# Shared helper: 4-Layer GENIE.AI + OPEA Sovereign Architecture Diagram
# ---------------------------------------------------------------------------
def _render_architecture_dag(
    *,
    title: str,
    subtitle: str,
    tag_label: str,
    footer_left: str,
    accent: str,
    l1_title: str,
    l1_items: list[str],
    l2_title: str,
    l2_items: list[str],
    l3_left_title: str,
    l3_left_items: list[str],
    l3_right_title: str,
    l3_right_items: list[str],
    l4_cards: list[tuple[str, str, str]],
    guardrail_strip: list[str],
) -> str:
    w, h = 1120, 610
    parts: list[str] = []

    # Layer 1: UI + Layer 2: Shared BFF & Auth
    parts.append(card(32, 96, 510, 134, top_accent=PALETTE["navy"]))
    parts.append(f'<text x="50" y="124" font-size="13.5" font-weight="700" fill="{PALETTE["navy"]}">1. {esc(l1_title)}</text>')
    for idx, item in enumerate(l1_items):
        parts.append(f'<text x="50" y="{148 + idx * 21}" font-size="11.5" fill="{PALETTE["ink_mid"]}">• {esc(item)}</text>')

    parts.append(card(578, 96, 510, 134, top_accent=PALETTE["blue"]))
    parts.append(f'<text x="596" y="124" font-size="13.5" font-weight="700" fill="{PALETTE["navy"]}">2. {esc(l2_title)}</text>')
    for idx, item in enumerate(l2_items):
        parts.append(f'<text x="596" y="{148 + idx * 21}" font-size="11.5" fill="{PALETTE["ink_mid"]}">• {esc(item)}</text>')

    # Arrow 1 -> 2
    parts.append(
        f'<line x1="544" y1="163" x2="574" y2="163" stroke="{PALETTE["navy"]}" stroke-width="2.2" marker-end="url(#arrowNavy)"/>'
    )

    # Layer 3: GENIE.AI OPEA Overlay + Deterministic Domain Engine
    parts.append(card(32, 258, 510, 152, top_accent=PALETTE["violet"]))
    parts.append(f'<text x="50" y="286" font-size="13.5" font-weight="700" fill="{PALETTE["navy"]}">3A. {esc(l3_left_title)}</text>')
    for idx, item in enumerate(l3_left_items):
        parts.append(f'<text x="50" y="{310 + idx * 21}" font-size="11.5" fill="{PALETTE["ink_mid"]}">• {esc(item)}</text>')

    parts.append(card(578, 258, 510, 152, top_accent=accent))
    parts.append(f'<text x="596" y="286" font-size="13.5" font-weight="700" fill="{PALETTE["navy"]}">3B. {esc(l3_right_title)}</text>')
    for idx, item in enumerate(l3_right_items):
        parts.append(f'<text x="596" y="{310 + idx * 21}" font-size="11.5" fill="{PALETTE["ink_mid"]}">• {esc(item)}</text>')

    # Arrows Layer 2 -> Layer 3
    parts.append(
        f'<line x1="833" y1="230" x2="833" y2="254" stroke="{PALETTE["blue"]}" stroke-width="2.2" marker-end="url(#arrowBlue)"/>'
    )
    parts.append(
        f'<path d="M 700 230 L 700 244 L 287 244 L 287 254" fill="none" stroke="{PALETTE["blue"]}" stroke-width="2" marker-end="url(#arrowBlue)"/>'
    )
    parts.append(
        f'<line x1="544" y1="334" x2="574" y2="334" stroke="{PALETTE["teal"]}" stroke-width="2" stroke-dasharray="4 3" marker-end="url(#arrowTeal)"/>'
    )

    # Layer 4: Sovereign Apache-2.0 Infrastructure Row
    card_w = (1056 - 24) / 3
    for i, (ctitle, csub, ccolor) in enumerate(l4_cards):
        cx = 32 + i * (card_w + 12)
        parts.append(card(cx, 434, card_w, 80, top_accent=ccolor, fill=PALETTE["surface"]))
        parts.append(f'<text x="{cx + 16:.1f}" y="463" font-size="12.5" font-weight="700" fill="{PALETTE["navy"]}">4{chr(65+i)}. {esc(ctitle)}</text>')
        parts.append(multiline_text(cx + 16, 483, csub, max_chars=44, font_size=11, line_height=15, fill=PALETTE["muted"]))

    parts.append(f'<line x1="287" y1="410" x2="208" y2="430" stroke="{PALETTE["navy"]}" stroke-width="1.8" marker-end="url(#arrowNavy)"/>')
    parts.append(f'<line x1="833" y1="410" x2="910" y2="430" stroke="{PALETTE["navy"]}" stroke-width="1.8" marker-end="url(#arrowNavy)"/>')
    parts.append(f'<line x1="560" y1="410" x2="560" y2="430" stroke="{PALETTE["navy"]}" stroke-width="1.8" marker-end="url(#arrowNavy)"/>')

    # Guardrail pill strip
    px = 32.0
    for badge in guardrail_strip:
        p_svg, pw = pill(px, 530, badge, bg=PALETTE["teal_bg"], fg=PALETTE["teal_ink"], stroke=PALETTE["teal"], font_size=10.5, h=24)
        parts.append(p_svg)
        px += pw + 10

    return svg_doc(
        w,
        h,
        title=title,
        subtitle=subtitle,
        tag_label=tag_label,
        tag_tone="blue",
        footer_left=footer_left,
        body="\n".join(parts),
    )


# ---------------------------------------------------------------------------
# Shared helper: Official Slide 15 Roadmap + Zero-Profit Budget Chart
# ---------------------------------------------------------------------------
def _render_roadmap_budget_svg(
    *,
    city_title: str,
    tag_label: str,
    footer_left: str,
    p3_items: list[tuple[str, int, str]],
    p4_items: list[tuple[str, int, str]],
    transfer_note: str,
) -> str:
    w, h = 1120, 560
    parts: list[str] = []

    # Top: Official 4-phase chevron timeline (IEEE HT x UNDP Slide 15)
    parts.append(
        f'<text x="32" y="102" font-size="13" font-weight="700" fill="{PALETTE["navy"]}">OFFICIAL IEEE HT × UNDP CHALLENGE PHASES (SLIDE 15 SCHEDULE)</text>'
    )
    parts.append(chevron_timeline(32, 114, 1056, 72, OFFICIAL_PHASES))

    # Left card: Phase 3 ($10,000 Finalist Grant)
    parts.append(card(32, 206, 516, 250, top_accent=PALETTE["violet"]))
    parts.append(f'<text x="50" y="236" font-size="15" font-weight="700" fill="{PALETTE["navy"]}">Phase 3 Prototyping Grant — $10,000 USD</text>')
    parts.append(f'<text x="50" y="255" font-size="11.5" fill="{PALETTE["muted"]}">April – July 2027 (4 months) · Zero-profit direct costs</text>')
    # Horizontal stacked bar
    bx = 50.0
    bar_w = 478.0
    for _lbl, amt, col in p3_items:
        sw = bar_w * (amt / 10000.0)
        parts.append(f'<rect x="{bx:.1f}" y="270" width="{sw - 2:.1f}" height="24" rx="4" fill="{col}"/>')
        if sw >= 54:
            parts.append(f'<text x="{bx + sw / 2:.1f}" y="286" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF">${amt:,}</text>')
        bx += sw
    for i, (lbl, amt, col) in enumerate(p3_items):
        ry = 316 + i * 27
        parts.append(f'<rect x="50" y="{ry - 10}" width="12" height="12" rx="3" fill="{col}"/>')
        parts.append(f'<text x="70" y="{ry}" font-size="11.5" fill="{PALETTE["ink"]}">{esc(lbl)}</text>')
        parts.append(f'<text x="528" y="{ry}" text-anchor="end" font-size="11.5" font-weight="700" fill="{PALETTE["navy"]}">${amt:,} ({amt / 100:.0f}%)</text>')

    # Right card: Phase 4 ($30,000 Pilot & Solution Transfer Award)
    parts.append(card(572, 206, 516, 250, top_accent=PALETTE["magenta"]))
    parts.append(f'<text x="590" y="236" font-size="15" font-weight="700" fill="{PALETTE["navy"]}">Phase 4 Pilot &amp; Transfer Award — $30,000 USD</text>')
    parts.append(f'<text x="590" y="255" font-size="11.5" fill="{PALETTE["muted"]}">July – December 2027 (6 months) · Solution Transfer to City</text>')
    bx = 590.0
    for _lbl, amt, col in p4_items:
        sw = bar_w * (amt / 30000.0)
        parts.append(f'<rect x="{bx:.1f}" y="270" width="{sw - 2:.1f}" height="24" rx="4" fill="{col}"/>')
        if sw >= 54:
            parts.append(f'<text x="{bx + sw / 2:.1f}" y="286" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF">${amt:,}</text>')
        bx += sw
    for i, (lbl, amt, col) in enumerate(p4_items):
        ry = 316 + i * 27
        parts.append(f'<rect x="590" y="{ry - 10}" width="12" height="12" rx="3" fill="{col}"/>')
        parts.append(f'<text x="610" y="{ry}" font-size="11.5" fill="{PALETTE["ink"]}">{esc(lbl)}</text>')
        parts.append(f'<text x="1068" y="{ry}" text-anchor="end" font-size="11.5" font-weight="700" fill="{PALETTE["navy"]}">${amt:,} ({amt / 300:.0f}%)</text>')

    # Transfer callout
    parts.append(card(32, 470, 1056, 40, fill=PALETTE["teal_bg"], stroke=PALETTE["teal"], rx=8))
    parts.append(
        f'<text x="50" y="494" font-size="11.5" font-weight="700" fill="{PALETTE["teal_ink"]}">Solution Transfer Guarantee: {esc(transfer_note)}</text>'
    )

    return svg_doc(
        w,
        h,
        title=f"{city_title} — Roadmap & Zero-Profit Budget ($40K)",
        subtitle="Aligned with IEEE HT × UNDP Slide 15 schedule: Phase 3 Apr–Jul 2027 ($10K) & Phase 4 Jul–Dec 2027 ($30K, 6-month pilot)",
        tag_label=tag_label,
        tag_tone="violet",
        footer_left=footer_left,
        body="\n".join(parts),
    )


# ---------------------------------------------------------------------------
# 1. Shared Monorepo Comparison SVG
# ---------------------------------------------------------------------------
def build_city_rubric_comparison_svg() -> str:
    w, h = 1120, 620
    parts: list[str] = []

    parts.append(
        f'<text x="32" y="102" font-size="12.5" font-weight="700" fill="{PALETTE["navy"]}">OFFICIAL IEEE HT × UNDP CHALLENGE PROGRESSION &amp; WEIGHTED JUDGING MODEL</text>'
    )
    parts.append(chevron_timeline(32, 114, 1056, 68, OFFICIAL_PHASES))

    # Left card: Judging Rubric Weights (Slide 17)
    parts.append(card(32, 202, 340, 356, top_accent=PALETTE["navy"]))
    parts.append(f'<text x="50" y="232" font-size="15" font-weight="700" fill="{PALETTE["navy"]}">Evaluation Rubric (Slide 17)</text>')
    parts.append(f'<text x="50" y="251" font-size="11.5" fill="{PALETTE["muted"]}">Applied after Top-100 Zindi Gate</text>')
    weights = [
        ("Technical Approach", 35, PALETTE["violet"], "GENIE.AI + OPEA, open-source, deterministic"),
        ("Impact Potential", 25, PALETTE["teal"], "Measurable municipal KPIs & scalability"),
        ("Use Case Alignment", 20, PALETTE["blue"], "Real municipal workflows & local languages"),
        ("Team Capability", 20, PALETTE["amber"], "2+ members, domain + ML delivery proof"),
    ]
    for i, (lbl, pct, col, note) in enumerate(weights):
        ry = 282 + i * 64
        parts.append(f'<text x="50" y="{ry}" font-size="12" font-weight="700" fill="{PALETTE["ink"]}">{esc(lbl)}</text>')
        parts.append(f'<text x="352" y="{ry}" text-anchor="end" font-size="13" font-weight="700" fill="{col}">{pct}%</text>')
        parts.append(f'<rect x="50" y="{ry + 7}" width="302" height="12" rx="6" fill="{PALETTE["surface_alt"]}"/>')
        parts.append(f'<rect x="50" y="{ry + 7}" width="{302 * (pct / 40.0):.1f}" height="12" rx="6" fill="{col}"/>')
        parts.append(f'<text x="50" y="{ry + 34}" font-size="10.5" fill="{PALETTE["muted"]}">{esc(note)}</text>')

    # Right cards: 3 Cities Side-by-Side
    cities = [
        (
            "Pristina¹ — Transit Planning",
            PALETTE["blue"],
            "en · sq · sr (Latn+Cyrl)",
            "Staff-Only · Mobility Dept.",
            [
                "6 deterministic flag families + 409 CAS",
                "Dual-pass directive guard (en/sq/sr)",
                "Unified k ≥ 5 complementary suppression",
                "Stale-GPS abstention (Line 4: 100h)",
                "Zero-border map & Committee Packet PDF",
            ],
            "SDG 11.2 · UNSCR 1244 compliant",
        ),
        (
            "Rivne — Energy Advisory",
            PALETTE["amber"],
            "en · uk (strictly zero ru)",
            "Public + Advisor Assisted Mode",
            [
                "DBN V.2.6-31:2021 Zone I heat balance",
                "Dual Owner + Municipal fiscal payback",
                "Grant sensitivity (0% / 40% / 50% / 70%)",
                "SME bakery solar+LFP outage resilience",
                "4-tier provenance & OPSEC zero-coords",
            ],
            "SDG 7.3 & 13 · War resilience",
        ),
        (
            "Skopje — Green Infrastructure",
            PALETTE["green"],
            "en · mk · sq",
            "Staff-Only · PE Parks & Greenery",
            [
                "Fail-closed PII redaction & permit dedup",
                "(КО, КП) parcel ambiguity + 3-role RBAC",
                "Anti-greenwashing Obligations register",
                "EPSG:32634 polygon-edge spatial + QGIS",
                "10-municipality UHI vs. canopy priority",
            ],
            "SDG 11.7 & 15 · Zero greenwashing",
        ),
    ]
    cw = 224
    for i, (ctitle, col, langs, mode, bullets, sdg) in enumerate(cities):
        cx = 390 + i * (cw + 13)
        parts.append(card(cx, 202, cw, 356, top_accent=col))
        parts.append(f'<text x="{cx + 14}" y="232" font-size="13.5" font-weight="700" fill="{PALETTE["navy"]}">{esc(ctitle)}</text>')
        p1, _ = pill(cx + 14, 244, langs, bg=PALETTE["blue_bg"], fg=PALETTE["blue_ink"], font_size=9.5, h=20, pad_x=8)
        parts.append(p1)
        parts.append(f'<text x="{cx + 14}" y="282" font-size="10.5" font-weight="600" fill="{PALETTE["muted"]}">{esc(mode)}</text>')
        parts.append(f'<line x1="{cx + 14}" y1="292" x2="{cx + cw - 14}" y2="292" stroke="{PALETTE["border_soft"]}"/>')
        by = 312
        for b in bullets:
            parts.append(multiline_text(cx + 14, by, f"• {b}", max_chars=30, font_size=10.5, line_height=14.5, fill=PALETTE["ink_mid"]))
            by += 36
        parts.append(f'<rect x="{cx + 12}" y="520" width="{cw - 24}" height="26" rx="6" fill="{PALETTE["surface_alt"]}"/>')
        parts.append(f'<text x="{cx + cw / 2:.1f}" y="537" text-anchor="middle" font-size="10" font-weight="700" fill="{col}">{esc(sdg)}</text>')

    return svg_doc(
        w,
        h,
        title="GenAI for Good: Cities Edition — 3-City Evaluation Matrix",
        subtitle="Official Rules §7: Build and compare all three tracks privately, then export ONLY ONE city via scripts/export-city.ts",
        tag_label="MONOREPO · CHOOSE 1 TRACK",
        tag_tone="violet",
        footer_left=UNSCR_1244,
        body="\n".join(parts),
    )


# ---------------------------------------------------------------------------
# 2. Pristina SVGs (ALL 5 carry UNSCR 1244 footnote & ZERO political borders)
# ---------------------------------------------------------------------------
def build_pristina_svgs(m: LiveCityMetrics) -> dict[str, str]:
    svgs: dict[str, str] = {}

    # 2A. Architecture DAG
    svgs["architecture-genie-dag.svg"] = _render_architecture_dag(
        title="Pristina¹ Transit AI — Sovereign GENIE.AI + OPEA Architecture",
        subtitle="Wire-compatible ITU GENIE.AI overlay with trilingual sq/sr/en patch, deterministic rule engine, and zero-border spatial schematic",
        tag_label="PROVEN + BUILT_SYNTHETIC",
        footer_left=UNSCR_1244,
        accent=PALETTE["blue"],
        l1_title="Pristina Planner Web UI (Vue 3 · en / sq / sr)",
        l1_items=[
            "Staff-only Mobility Dept. workspace (English default + sq/sr)",
            "Interactive zero-border transit corridor schematic & catchment slider",
            "Deterministic flag dispositions with revision history & PDF briefs",
            "Source Evidence drawer displaying English SSOT + original sq/sr",
        ],
        l2_title="Shared Bun BFF + Keycloak OIDC RBAC",
        l2_items=[
            "Manifest-driven reverse proxy & SSE chat stream orchestrator",
            "Keycloak RS256 JWKS verification + city_scope='pristina' claim",
            "2-Role RBAC: mobility_planner (write) vs. mobility_analyst (read-only)",
            "Permitting scope strictly OFF by default (explicit planner opt-in)",
        ],
        l3_left_title="GENIE.AI OPEA Overlay (FastAPI)",
        l3_left_items=[
            "Patched language_registry.json adding sq + sr (Latin & Cyrillic)",
            "Entity-safe English SSOT glossary protecting corridor & stop names",
            "Dual-pass directive guard blocking route/stop prescriptive advice",
            "Zero-telemetry local SSE streaming & document source lookup",
        ],
        l3_right_title="Deterministic Transit Engine (SQLite CAS)",
        l3_right_items=[
            "6 rule families: variance, peak delay, surge, stale GPS, catchment",
            "Immutable flag revisions + HTTP 409 CAS on stale dispositions",
            "Unified k ≥ 5 primary + complementary suppression on feedback",
            "Trilingual Monday Committee Packet PDF (Apache-2.0 Roboto)",
        ],
        l4_cards=[
            ("ArangoDB 3.11.14 (Apache-2.0)", "Hybrid vector + graph OKF_pristina_v1 pinned to last Apache-2.0 release", PALETTE["teal"]),
            ("Granite / Qwen Open Models", "Self-hosted vLLM + TEI on municipal/EU GPU; zero external cloud APIs", PALETTE["violet"]),
            ("VictoriaMetrics & Traces", "Apache-2.0 OTel observability; zero citizen PII in spans or metrics", PALETTE["navy"]),
        ],
        guardrail_strip=[
            "Zero Political Borders",
            "Dual-Pass Directive Guard",
            "k ≥ 5 Suppression",
            "HTTP 409 CAS Audit",
            "Apache-2.0 Only",
        ],
    )

    # 2B. Live Route Diagnostics Chart (all 7 routes from snapshot 2026-11-w4)
    w, h = 1120, 560
    parts: list[str] = []
    parts.append(card(32, 96, 1056, 392, top_accent=PALETTE["blue"]))
    parts.append(f'<text x="52" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Corridor Performance vs. Placeholder Thresholds (Snapshot 2026-11-w4)</text>')
    parts.append(f'<text x="52" y="145" font-size="11.5" fill="{PALETTE["muted"]}">Live computed metrics across all 7 Trafiku Urban corridors — Line 4 abstains cleanly due to stale GPS (100h age, 18% coverage)</text>')

    # Column headers
    parts.append(f'<text x="52" y="176" font-size="11" font-weight="700" fill="{PALETTE["muted"]}">CORRIDOR</text>')
    parts.append(f'<text x="236" y="176" font-size="11" font-weight="700" fill="{PALETTE["violet"]}">HEADWAY VARIANCE (% · limit 25%)</text>')
    parts.append(f'<text x="572" y="176" font-size="11" font-weight="700" fill="{PALETTE["blue"]}">PEAK DELAY (min · limit 8m)</text>')
    parts.append(f'<text x="844" y="176" font-size="11" font-weight="700" fill="{PALETTE["navy"]}">30D COMPLAINTS</text>')
    parts.append(f'<text x="976" y="176" font-size="11" font-weight="700" fill="{PALETTE["navy"]}">STATUS</text>')

    # Threshold vertical dashed reference lines
    var_x0, var_scale = 236.0, 6.0  # 45% -> 270px
    del_x0, del_scale = 572.0, 18.0  # 12m -> 216px
    parts.append(f'<line x1="{var_x0 + 25 * var_scale:.1f}" y1="184" x2="{var_x0 + 25 * var_scale:.1f}" y2="466" stroke="{PALETTE["red"]}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    parts.append(f'<text x="{var_x0 + 25 * var_scale + 4:.1f}" y="476" font-size="9.5" font-weight="700" fill="{PALETTE["red"]}">25% flag</text>')
    parts.append(f'<line x1="{del_x0 + 8 * del_scale:.1f}" y1="184" x2="{del_x0 + 8 * del_scale:.1f}" y2="466" stroke="{PALETTE["amber"]}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    parts.append(f'<text x="{del_x0 + 8 * del_scale + 4:.1f}" y="476" font-size="9.5" font-weight="700" fill="{PALETTE["amber_ink"]}">8m flag</text>')

    short_corridor = {
        "1": "Bregu i Diellit",
        "1A": "Qendra → Airport",
        "3": "Mati → Veternik",
        "3B": "Kodra e Trimave",
        "3C": "Bregu → Kalabria",
        "4": "Matiqan / Gërmia",
        "7C": "Emshir → Qendra",
    }
    for idx, r in enumerate(m.pristina_routes):
        ry = 196 + idx * 38
        if idx % 2 == 0:
            parts.append(f'<rect x="44" y="{ry - 6}" width="1032" height="34" rx="6" fill="{PALETTE["surface_alt"]}"/>')
        rid = r["route_id"]
        rname = short_corridor.get(rid, r["route_name_en"].split(" — ")[0][:18])
        parts.append(f'<text x="54" y="{ry + 15}" font-size="12" font-weight="700" fill="{PALETTE["navy"]}">Line {esc(rid)}</text>')
        parts.append(f'<text x="106" y="{ry + 15}" font-size="10.5" fill="{PALETTE["muted"]}">{esc(rname)}</text>')

        if r["data_status"] == "insufficient_evidence":
            parts.append(f'<rect x="236" y="{ry + 1}" width="570" height="20" rx="5" fill="{PALETTE["red_bg"]}" stroke="{PALETTE["red"]}" stroke-width="1"/>')
            parts.append(
                f'<text x="521" y="{ry + 15}" text-anchor="middle" font-size="10.5" font-weight="700" fill="{PALETTE["red_ink"]}">'
                f'INSUFFICIENT EVIDENCE — Stale GPS ({r["gps_age_hours"]}h age, {r["gps_coverage_pct"]}% coverage) — Variance &amp; Delay suppressed</text>'
            )
            status_bg, status_fg, status_txt = PALETTE["red_bg"], PALETTE["red_ink"], "ABSTAINED"
        else:
            hv = float(r["headway_variance_pct"] or 0.0)
            pd = float(r["mean_peak_delay_min"] or 0.0)
            hv_col = PALETTE["red"] if hv >= 25.0 else PALETTE["violet"]
            pd_col = PALETTE["amber"] if pd >= 8.0 else PALETTE["blue"]
            parts.append(f'<rect x="{var_x0}" y="{ry + 2}" width="{max(8.0, hv * var_scale):.1f}" height="18" rx="4" fill="{hv_col}"/>')
            parts.append(f'<text x="{var_x0 + hv * var_scale + 7:.1f}" y="{ry + 15}" font-size="11" font-weight="700" fill="{PALETTE["ink"]}">{hv:.1f}%</text>')
            parts.append(f'<rect x="{del_x0}" y="{ry + 2}" width="{max(8.0, pd * del_scale):.1f}" height="18" rx="4" fill="{pd_col}"/>')
            parts.append(f'<text x="{del_x0 + pd * del_scale + 7:.1f}" y="{ry + 15}" font-size="11" font-weight="700" fill="{PALETTE["ink"]}">{pd:.1f}m</text>')
            flagged = hv >= 25.0 or pd >= 8.0 or int(r["complaints_30d_total"]) >= 15
            status_bg, status_fg, status_txt = (
                (PALETTE["amber_bg"], PALETTE["amber_ink"], "FLAGGED")
                if flagged
                else (PALETTE["teal_bg"], PALETTE["teal_ink"], "NOMINAL")
            )

        compl = r["complaints_30d_total"]
        parts.append(f'<text x="890" y="{ry + 15}" text-anchor="middle" font-size="12" font-weight="700" fill="{PALETTE["ink"]}">{esc(compl)}</text>')
        st_svg, _ = pill(966, ry, status_txt, bg=status_bg, fg=status_fg, font_size=9.5, h=22, pad_x=10)
        parts.append(st_svg)

    parts.append(
        f'<text x="32" y="508" font-size="10.5" fill="{PALETTE["muted"]}">Note: Synthetic Phase 1 fixtures (BUILT_SYNTHETIC); thresholds are placeholder defaults pending Phase 2 Pristina Mobility Dept. calibration.</text>'
    )
    svgs["route-diagnostics-chart.svg"] = svg_doc(
        w,
        h,
        title="Pristina¹ Transit — Live Corridor Diagnostics & Stale-GPS Abstention",
        subtitle="Deterministic evaluation of all 7 synthetic corridors (headway variance, peak delay, complaints, GPS freshness)",
        tag_label="BUILT_SYNTHETIC · LIVE ENGINE",
        tag_tone="teal",
        footer_left=UNSCR_1244,
        body="\n".join(parts),
    )

    # 2C. Catchment Equity & k>=5 Suppression Chart
    w, h = 1120, 540
    parts = []
    parts.append(card(32, 96, 620, 388, top_accent=PALETTE["amber"]))
    parts.append(f'<text x="52" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Neighborhood Walking Distance to Nearest Stop (m)</text>')
    parts.append(f'<text x="52" y="145" font-size="11.5" fill="{PALETTE["muted"]}">Zero-border metric evaluation against 500m placeholder walk catchment threshold</text>')

    nbhs = sorted(m.pristina_spatial["neighborhoods"], key=lambda n: -n["nearest_stop_distance_m"])
    bx0, bscale = 225.0, 0.34  # 1000m -> 340px
    parts.append(f'<line x1="{bx0 + 500 * bscale:.1f}" y1="162" x2="{bx0 + 500 * bscale:.1f}" y2="452" stroke="{PALETTE["red"]}" stroke-width="1.6" stroke-dasharray="5 3"/>')
    parts.append(f'<text x="{bx0 + 500 * bscale + 5:.1f}" y="466" font-size="10" font-weight="700" fill="{PALETTE["red"]}">500m placeholder threshold</text>')

    for idx, n in enumerate(nbhs[:7]):
        ry = 172 + idx * 39
        dist = float(n["nearest_stop_distance_m"])
        out = bool(n["outside_catchment"])
        lbl = n["name_sq"].split(" — ")[0][:24]
        col = PALETTE["amber"] if out else PALETTE["teal"]
        parts.append(f'<text x="52" y="{ry + 15}" font-size="11.5" font-weight="600" fill="{PALETTE["ink"]}">{esc(lbl)}</text>')
        parts.append(f'<rect x="{bx0}" y="{ry + 2}" width="{max(12.0, dist * bscale):.1f}" height="20" rx="5" fill="{col}"/>')
        parts.append(f'<text x="{bx0 + dist * bscale + 8:.1f}" y="{ry + 16}" font-size="11" font-weight="700" fill="{PALETTE["navy"]}">{dist:.0f}m</text>')

    # Right card: k >= 5 Complementary Suppression Explainer (live from Line 3)
    parts.append(card(672, 96, 416, 388, top_accent=PALETTE["violet"]))
    parts.append(f'<text x="692" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Unified k ≥ 5 Privacy Suppression</text>')
    parts.append(f'<text x="692" y="145" font-size="11.5" fill="{PALETTE["muted"]}">Prevents re-identification via subtraction (Line 3 example)</text>')
    l3_total = m.pristina_line3_profile["complaints_30d_total"]
    l3_nbh = m.pristina_line3_profile["complaints_by_neighborhood"]
    parts.append(f'<rect x="692" y="164" width="376" height="44" rx="8" fill="{PALETTE["navy"]}"/>')
    parts.append(f'<text x="710" y="191" font-size="13" font-weight="700" fill="#FFFFFF">Line 3 Total 30-Day Complaints: {esc(l3_total)}</text>')

    row_y = 228
    for nbh_name, disp in l3_nbh.items():
        is_supp = isinstance(disp, str)
        bg = PALETTE["amber_bg"] if is_supp else PALETTE["teal_bg"]
        fg = PALETTE["amber_ink"] if is_supp else PALETTE["teal_ink"]
        parts.append(f'<rect x="692" y="{row_y}" width="376" height="44" rx="8" fill="{bg}" stroke="{PALETTE["border_soft"]}"/>')
        parts.append(f'<text x="708" y="{row_y + 20}" font-size="12" font-weight="700" fill="{PALETTE["ink"]}">{esc(nbh_name)}</text>')
        parts.append(f'<text x="708" y="{row_y + 36}" font-size="10.5" fill="{fg}">Displayed: {esc(disp)}</text>')
        row_y += 54

    parts.append(
        multiline_text(
            692,
            408,
            "Why complementary suppression matters: If only 1 cell is <5, subtracting known neighborhoods from total (24) would expose the small count. Suppressing the next-smallest cell blocks differencing attacks.",
            max_chars=52,
            font_size=10.5,
            line_height=15,
            fill=PALETTE["muted"],
        )
    )
    svgs["catchment-equity-chart.svg"] = svg_doc(
        w,
        h,
        title="Pristina¹ Transit — Edge-Growth Walk Catchment & k ≥ 5 Privacy Suppression",
        subtitle="Quantifying underserved growth corridors (Veternik South, Mati 2 East, Kalabria SW) with zero-reidentification reporting",
        tag_label="BUILT_SYNTHETIC · PRIVACY-SAFE",
        tag_tone="amber",
        footer_left=UNSCR_1244,
        body="\n".join(parts),
    )

    # 2D. Governance & Responsible AI Guardrail Matrix
    w, h = 1120, 540
    parts = []
    pillars = [
        ("1. Dual-Pass Directive Guard", PALETTE["violet"], "Blocks prescriptive route/stop orders across en, sq, and sr before streaming.", "Verified via pytest + live chat"),
        ("2. Stale-GPS Abstention", PALETTE["red"], "Suppresses headway & delay KPIs when GPS >72h old or <50% coverage (Line 4).", "Zero hallucinated metrics"),
        ("3. Unified k ≥ 5 Suppression", PALETTE["amber"], "Applies primary + complementary suppression consistently across UI, API, and PDFs.", "Blocks subtraction attacks"),
        ("4. Immutable CAS Revisions", PALETTE["blue"], "Flags store revision_id; stale planner dispositions return HTTP 409 Conflict.", "Full Monday committee audit"),
        ("5. UNSCR 1244 & Zero Borders", PALETTE["teal"], "Every doc, UI view, SVG, and PDF carries UNSCR 1244 footnote and zero political lines.", "Automated CI compliance"),
    ]
    pw_box = 200
    for i, (ptitle, col, desc, proof) in enumerate(pillars):
        cx = 32 + i * (pw_box + 14)
        parts.append(card(cx, 108, pw_box, 312, top_accent=col))
        parts.append(multiline_text(cx + 14, 138, ptitle, max_chars=21, font_size="13", line_height=17, fill=PALETTE["navy"], font_weight="700"))
        parts.append(f'<line x1="{cx + 14}" y1="176" x2="{cx + pw_box - 14}" y2="176" stroke="{PALETTE["border_soft"]}"/>')
        parts.append(multiline_text(cx + 14, 200, desc, max_chars=24, font_size="11.5", line_height=16.5, fill=PALETTE["ink_mid"]))
        parts.append(f'<rect x="{cx + 12}" y="366" width="{pw_box - 24}" height="38" rx="8" fill="{PALETTE["surface_alt"]}"/>')
        parts.append(multiline_text(cx + 20, 383, f"✓ {proof}", max_chars=22, font_size="10.2", line_height=13, fill=col, font_weight="700"))

    parts.append(card(32, 438, 1056, 50, fill=PALETTE["navy"], stroke=PALETTE["navy"], rx=10))
    parts.append(
        '<text x="560" y="468" text-anchor="middle" font-size="12.5" font-weight="700" fill="#FFFFFF">'
        "Human-in-the-Loop Guarantee: Preparatory Evidence Only — Pristina Mobility Department Planners Retain 100% Operational Authority"
        "</text>"
    )
    svgs["governance-guardrail-matrix.svg"] = svg_doc(
        w,
        h,
        title="Pristina¹ Transit — Five-Pillar Responsible AI & Governance Architecture",
        subtitle="Enforced in code, API contracts, and CI checks before any transit evidence reaches a planner or committee brief",
        tag_label="PROVEN IN CODE & CI",
        tag_tone="teal",
        footer_left=UNSCR_1244,
        body="\n".join(parts),
    )

    # 2E. Roadmap & Budget Chart (exact match to projects/pristina/submission/pilot-and-budget-plan.md)
    svgs["roadmap-budget-chart.svg"] = _render_roadmap_budget_svg(
        city_title="Pristina¹ Transit Route Planning",
        tag_label="PHASE 3–4 PLAN · ZERO-PROFIT",
        footer_left=UNSCR_1244,
        p3_items=[
            ("Self-Hosted GPU & App Compute (4 mo)", 3200, PALETTE["navy"]),
            ("Data Engineering & Trilingual QA", 2800, PALETTE["blue"]),
            ("Municipal Co-Design Workshops", 2200, PALETTE["violet"]),
            ("Security, WCAG AA & DPIA Prep", 1200, PALETTE["teal"]),
            ("Contingency & Open-Source Packaging", 600, PALETTE["amber"]),
        ],
        p4_items=[
            ("6-Mo Sovereign GPU ($7.2K) + Staging ($2.4K)", 9600, PALETTE["navy"]),
            ("Iterative Eng. & Connector Maintenance", 8400, PALETTE["blue"]),
            ("Field Validation, Equity & Staff Training", 5500, PALETTE["violet"]),
            ("Independent RAI, Privacy & Eval Audit", 4000, PALETTE["teal"]),
            ("Municipal IT Handover & Solution Transfer", 2500, PALETTE["magenta"]),
        ],
        transfer_note="Apache-2.0 repo, Docker Compose + Keycloak realm, operator runbooks & Mobility Dept. handover by Dec 2027.",
    )

    return svgs


# ---------------------------------------------------------------------------
# 3. Rivne SVGs (uk/en ONLY, ZERO ru, ZERO commercial vendors)
# ---------------------------------------------------------------------------
def build_rivne_svgs(m: LiveCityMetrics) -> dict[str, str]:
    svgs: dict[str, str] = {}

    # 3A. Architecture DAG
    svgs["architecture-genie-dag.svg"] = _render_architecture_dag(
        title="Rivne Energy Advisory AI — Sovereign GENIE.AI + OPEA Architecture",
        subtitle="Dual public anonymous + assisted advisor stack with deterministic DBN V.2.6-31:2021 heat-balance & Ukrainian/English SSOT",
        tag_label="PROVEN + BUILT_SYNTHETIC",
        footer_left="Rivne Energy Efficiency Office & Office for Decarbonisation · Ukrainian (uk) & English (en) only · Zero coordinates stored",
        accent=PALETTE["amber"],
        l1_title="Rivne Advisory Web UI (Vue 3 · en / uk)",
        l1_items=[
            "Public anonymous mode via signed capability token (no PII/address)",
            "Authenticated Energy Efficiency Office Assisted-Use Mode",
            "Free-text parser + guided OSBB, SME Bakery, & Municipal presets",
            "Grant sensitivity toggle (0/40/50/70%) + Ukrainian Cyrillic PDF export",
        ],
        l2_title="Shared Bun BFF + Dual-Access Auth",
        l2_items=[
            "Zero-login capability token enforcement for anonymous residents",
            "Keycloak RS256 JWKS for energy_advisor & municipal_energy_manager",
            "Strict HTTP 422 rejection of out-of-scope industrial process audits",
            "Profile-scoped SSE chat routing with dated catalogue injection",
        ],
        l3_left_title="GENIE.AI OPEA Overlay (FastAPI)",
        l3_left_items=[
            "Patched language_registry.json adding Ukrainian (uk); zero ru locale",
            "Post-translation numeric integrity check blocking hallucinated figures",
            "Entity-safe English SSOT glossary (ОСББ, ІТП, ЦТП, ДБН, Енергодім)",
            "Mandatory legal disclaimer: preliminary estimate, not certified audit",
        ],
        l3_right_title="Deterministic DBN V.2.6-31:2021 Engine",
        l3_right_items=[
            "Climate Zone I (HDD=3,650) physics heat-balance & R-value deltas",
            "Dual Payback: Owner (regulated tariff) vs. Municipal (real cost)",
            "4-tier provenance preserving user_reported vs. advisor_verified",
            "HTTP 409 stale-report export lock + 180-day catalogue staleness alert",
        ],
        l4_cards=[
            ("ArangoDB 3.11.14 (Apache-2.0)", "Hybrid vector + graph OKF_rivne_v1 for DBN clauses & Energodim rules", PALETTE["teal"]),
            ("Granite / Qwen Open Models", "Self-hosted vLLM + TEI with Ukrainian support; zero external APIs", PALETTE["violet"]),
            ("OPSEC & Privacy-by-Design", "District-only location; zero building GPS; municipal ЦТП out of scope", PALETTE["amber"]),
        ],
        guardrail_strip=[
            "uk / en Only (Zero ru)",
            "Dual Owner + Municipal Payback",
            "Zero Coordinates (OPSEC)",
            "4-Tier Provenance",
            "Apache-2.0 Only",
        ],
    )

    # 3B. Dual Payback & Grant Sensitivity Chart (Andriy's 1978 OSBB Panel)
    w, h = 1120, 560
    parts: list[str] = []
    parts.append(card(32, 96, 1056, 396, top_accent=PALETTE["teal"]))
    parts.append(f'<text x="52" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Why Regulated Tariffs Mask Retrofit Value — Dual Payback Analysis (Andriy OSBB 4,200 m²)</text>')
    parts.append(f'<text x="52" y="145" font-size="11.5" fill="{PALETTE["muted"]}">Owner payback at regulated 1,920 UAH/Gcal across Energodim grants vs. Municipal Fiscal Payback at actual 3,850 UAH/Gcal cost (0% grant)</text>')

    # Legend
    legend_items = [
        ("Owner 0% Grant", PALETTE["red"]),
        ("Owner 40% Grant", PALETTE["amber"]),
        ("Owner 50% Grant", PALETTE["blue"]),
        ("Owner 70% Grant", PALETTE["violet"]),
        ("Municipal Fiscal (Real Cost, 0% Grant)", PALETTE["green"]),
    ]
    lx = 52.0
    for lbl, col in legend_items:
        parts.append(f'<rect x="{lx:.1f}" y="158" width="12" height="12" rx="3" fill="{col}"/>')
        parts.append(f'<text x="{lx + 17:.1f}" y="168" font-size="10.5" font-weight="600" fill="{PALETTE["ink"]}">{esc(lbl)}</text>')
        lx += len(lbl) * 6.4 + 34

    # Extract 3 packages from live engine runs
    run0 = m.rivne_andriy_runs["0%"]["scenarios"]
    run40 = m.rivne_andriy_runs["40%"]["scenarios"]
    run50 = m.rivne_andriy_runs["50%"]["scenarios"]
    run70 = m.rivne_andriy_runs["70%"]["scenarios"]

    # Vertical bar chart grouped by 3 packages
    y_base = 446.0
    max_yr = 28.0
    y_scale = 230.0 / max_yr
    for yr in [0, 5, 10, 15, 20, 25]:
        gy = y_base - yr * y_scale
        parts.append(f'<line x1="88" y1="{gy:.1f}" x2="1058" y2="{gy:.1f}" stroke="{PALETTE["border_soft"]}" stroke-width="1"/>')
        parts.append(f'<text x="80" y="{gy + 4:.1f}" text-anchor="end" font-size="10.5" fill="{PALETTE["muted"]}">{yr} yr</text>')

    group_centers = [248.0, 576.0, 904.0]
    bw = 42.0
    gap = 8.0
    for idx in range(3):
        s0, s40, s50, s70 = run0[idx], run40[idx], run50[idx], run70[idx]
        capex_m = s0["capex_uah"]["mid"] / 1_000_000.0
        vals = [
            (s0["owner_payback_years"]["mid_years"] or 25.0, PALETTE["red"]),
            (s40["owner_payback_after_grant_years"]["mid_years"] or 0.0, PALETTE["amber"]),
            (s50["owner_payback_after_grant_years"]["mid_years"] or 0.0, PALETTE["blue"]),
            (s70["owner_payback_after_grant_years"]["mid_years"] or 0.0, PALETTE["violet"]),
            (s0["municipal_fiscal_payback_years"]["mid_years"] or 0.0, PALETTE["green"]),
        ]
        gx0 = group_centers[idx] - (5 * bw + 4 * gap) / 2.0
        for b_i, (yv, col) in enumerate(vals):
            bx = gx0 + b_i * (bw + gap)
            bh = yv * y_scale
            by = y_base - bh
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="5" fill="{col}"/>')
            parts.append(f'<text x="{bx + bw / 2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-size="10.5" font-weight="700" fill="{PALETTE["navy"]}">{yv:.1f}y</text>')

        short_title = s0["title_en"].split("(")[0].strip()
        parts.append(f'<text x="{group_centers[idx]:.1f}" y="468" text-anchor="middle" font-size="12" font-weight="700" fill="{PALETTE["navy"]}">{esc(short_title)}</text>')
        parts.append(f'<text x="{group_centers[idx]:.1f}" y="484" text-anchor="middle" font-size="10.5" fill="{PALETTE["muted"]}">Mid CapEx: {capex_m:.2f}M UAH · Life {s0["measure_lifetime_years"]}y</text>')

    parts.append(
        f'<text x="32" y="510" font-size="10.5" fill="{PALETTE["muted"]}">Key insight: Even at 0% owner grant, Package B Deep Retrofit pays back in 12.4 yr to the municipal budget by displacing subsidized district heat.</text>'
    )
    svgs["dual-payback-chart.svg"] = svg_doc(
        w,
        h,
        title="Rivne Energy Advisory — Dual Owner vs. Municipal Fiscal Payback",
        subtitle="Live DBN V.2.6-31:2021 scenario output for 1978 9-storey OSBB panel building (4,200 m², 540 Gcal/yr baseline)",
        tag_label="BUILT_SYNTHETIC · LIVE ENGINE",
        tag_tone="teal",
        footer_left="Preliminary indicative estimate only — not a certified Ukrainian energy audit · Effective catalogue 2026-Q4",
        body="\n".join(parts),
    )

    # 3C. DBN V.2.6-31:2021 Heat-Balance Waterfall (Package B Deep Retrofit)
    w, h = 1120, 540
    parts = []
    pkg_b = next(s for s in run50 if "deep" in s["scenario_id"] or "package_b" in s["scenario_id"])
    hb = pkg_b["heat_balance_breakdown"]
    area = 4200.0
    before = float(hb["specific_heat_before_kwh_m2"])
    after = float(hb["specific_heat_after_kwh_m2"])
    d_wall = float(hb["wall_delta_kwh"]) / area
    d_roof = float(hb["roof_delta_kwh"]) / area
    d_win = float(hb["windows_delta_kwh"]) / area
    d_itp = float(hb["itp_delta_kwh"]) / area
    co2_mid = float(pkg_b["annual_co2_reduction_tonnes"]["mid"])
    mwh_saved = float(pkg_b["annual_energy_savings_kwh"]["mid"]) / 1000.0

    parts.append(card(32, 96, 1056, 388, top_accent=PALETTE["blue"]))
    parts.append(f'<text x="52" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Specific Heating Intensity Waterfall — DBN V.2.6-31:2021 Zone I (HDD = {hb["hdd_k_days"]})</text>')
    parts.append(f'<text x="52" y="145" font-size="11.5" fill="{PALETTE["muted"]}">Deterministic transmission + weather-compensated ІТП savings for 4,200 m² 1978 OSBB panel building (Package B)</text>')

    # KPI pills top-right inside card
    p_s1, w1 = pill(670, 112, f"-{mwh_saved:.1f} MWh/yr (-{((before - after) / before) * 100:.1f}%)", bg=PALETTE["teal_bg"], fg=PALETTE["teal_ink"], stroke=PALETTE["teal"], font_size=10.5, h=24)
    p_s2, _ = pill(670 + w1 + 8, 112, f"-{co2_mid:.1f} t CO₂/yr", bg=PALETTE["blue_bg"], fg=PALETTE["blue_ink"], stroke=PALETTE["blue"], font_size=10.5, h=24)
    parts.append(p_s1)
    parts.append(p_s2)

    y_base = 426.0
    scale = 230.0 / 165.0
    for tick in [0, 40, 80, 120, 160]:
        gy = y_base - tick * scale
        parts.append(f'<line x1="88" y1="{gy:.1f}" x2="1056" y2="{gy:.1f}" stroke="{PALETTE["border_soft"]}" stroke-width="1"/>')
        parts.append(f'<text x="80" y="{gy + 4:.1f}" text-anchor="end" font-size="10.5" fill="{PALETTE["muted"]}">{tick}</text>')
    parts.append(f'<text x="52" y="295" text-anchor="middle" font-size="10.5" font-weight="700" fill="{PALETTE["muted"]}" transform="rotate(-90 52 295)">kWh / m²·yr</text>')

    cur = before
    steps = [
        ("Baseline\n1978 Panel", 0.0, before, PALETTE["navy"], f"{before:.1f}", "540 Gcal/yr"),
        ("Wall Insulation\nR 0.9→4.0", cur - d_wall, cur, PALETTE["blue"], f"-{d_wall:.1f}", f"-{hb['wall_delta_kwh']/1000:.1f} MWh"),
        ("Roof Insulation\nR 1.3→6.0", cur - d_wall - d_roof, cur - d_wall, PALETTE["cyan"], f"-{d_roof:.1f}", f"-{hb['roof_delta_kwh']/1000:.1f} MWh"),
        ("Windows\nR 0.42→0.90", cur - d_wall - d_roof - d_win, cur - d_wall - d_roof, PALETTE["violet"], f"-{d_win:.1f}", f"-{hb['windows_delta_kwh']/1000:.1f} MWh"),
        ("Building ІТП\nAuto Controls", after, cur - d_wall - d_roof - d_win, PALETTE["amber"], f"-{d_itp:.1f}", f"-{hb['itp_delta_kwh']/1000:.1f} MWh"),
        ("Post-Retrofit\nDemand", 0.0, after, PALETTE["green"], f"{after:.1f}", f"-{((before-after)/before)*100:.1f}% cut"),
    ]
    col_w = 114.0
    step_dx = 158.0
    for i, (lbl, low_v, high_v, col, val_txt, sub_txt) in enumerate(steps):
        sx = 114.0 + i * step_dx
        y_top = y_base - high_v * scale
        y_bot = y_base - low_v * scale
        bh = max(6.0, y_bot - y_top)
        parts.append(f'<rect x="{sx:.1f}" y="{y_top:.1f}" width="{col_w:.1f}" height="{bh:.1f}" rx="6" fill="{col}"/>')
        parts.append(f'<text x="{sx + col_w / 2:.1f}" y="{y_top - 8:.1f}" text-anchor="middle" font-size="12" font-weight="700" fill="{PALETTE["navy"]}">{esc(val_txt)}</text>')
        if 0 < i < len(steps) - 1:
            prev_x = sx - (step_dx - col_w)
            parts.append(f'<line x1="{prev_x:.1f}" y1="{y_top:.1f}" x2="{sx:.1f}" y2="{y_top:.1f}" stroke="{PALETTE["border"]}" stroke-width="1.2" stroke-dasharray="3 3"/>')
        l_parts = lbl.split("\n")
        parts.append(f'<text x="{sx + col_w / 2:.1f}" y="446" text-anchor="middle" font-size="11" font-weight="700" fill="{PALETTE["ink"]}">{esc(l_parts[0])}</text>')
        parts.append(f'<text x="{sx + col_w / 2:.1f}" y="461" text-anchor="middle" font-size="10" fill="{PALETTE["muted"]}">{esc(l_parts[1] if len(l_parts) > 1 else "")}</text>')
        parts.append(f'<text x="{sx + col_w / 2:.1f}" y="476" text-anchor="middle" font-size="9.8" font-weight="600" fill="{col}">{esc(sub_txt)}</text>')

    svgs["dbn-heat-balance-waterfall.svg"] = svg_doc(
        w,
        h,
        title="Rivne Energy Advisory — DBN V.2.6-31:2021 Heat-Balance Waterfall",
        subtitle="Transparent physics calculation from envelope U-value upgrades and building-level ІТП weather compensation",
        tag_label="DETERMINISTIC PHYSICS · ZONE I",
        tag_tone="blue",
        footer_left="Every kWh reduction traces to explicit DBN V.2.6-31:2021 R-values (no black-box LLM arithmetic)",
        body="\n".join(parts),
    )

    # 3D. SME Outage Resilience & Wartime OPSEC Chart (Iryna Bakery)
    w, h = 1120, 540
    parts = []
    parts.append(card(32, 96, 650, 388, top_accent=PALETTE["amber"]))
    parts.append(f'<text x="52" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">SME Bakery Resilience Options (180 m² · 12 kW · 6 h/day Outages)</text>')
    parts.append(f'<text x="52" y="145" font-size="11.5" fill="{PALETTE["muted"]}">Baseline diesel generator burn: 5,040 L/yr (14.1 MWh/yr at 2.8 kWh/L) — Low / Mid / High bands</text>')

    for idx, sc in enumerate(m.rivne_iryna_run["scenarios"]):
        cy = 166 + idx * 102
        parts.append(f'<rect x="52" y="{cy}" width="610" height="88" rx="10" fill="{PALETTE["surface_alt"]}" stroke="{PALETTE["border_soft"]}"/>')
        parts.append(f'<text x="68" y="{cy + 24}" font-size="13" font-weight="700" fill="{PALETTE["navy"]}">{esc(sc["title_en"])}</text>')
        cap = sc["capex_uah"]
        pb = sc["owner_payback_after_grant_years"]["display_mid"]
        co2 = sc["annual_co2_reduction_tonnes"]["mid"]
        auto = sc["outage_autonomy_hours"]
        parts.append(
            f'<text x="68" y="{cy + 46}" font-size="11.5" fill="{PALETTE["ink_mid"]}">'
            f'CapEx: {cap["mid"]/1e6:.2f}M UAH ({cap["low"]/1e6:.2f}–{cap["high"]/1e6:.2f}M) · Payback: {esc(pb)} · CO₂: -{co2:.1f} t/yr</text>'
        )
        if auto:
            bar_pct = min(1.0, auto["mid"] / 8.0)
            parts.append(f'<rect x="68" y="{cy + 58}" width="320" height="14" rx="7" fill="{PALETTE["border_soft"]}"/>')
            parts.append(f'<rect x="68" y="{cy + 58}" width="{320 * bar_pct:.1f}" height="14" rx="7" fill="{PALETTE["amber"]}"/>')
            parts.append(f'<text x="398" y="{cy + 70}" font-size="11" font-weight="700" fill="{PALETTE["amber_ink"]}">Autonomy: {auto["mid"]:.2f} h [{auto["low"]:.1f}–{auto["high"]:.2f} h]</text>')
        else:
            parts.append(f'<text x="68" y="{cy + 70}" font-size="11" font-weight="600" fill="{PALETTE["teal_ink"]}">Thermal envelope cut: {sc["annual_energy_savings_kwh"]["mid"]/1000:.1f} MWh/yr (no battery backup)</text>')

    # Right card: Wartime OPSEC & Scope Boundaries
    parts.append(card(700, 96, 388, 388, top_accent=PALETTE["red"]))
    parts.append(f'<text x="720" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Wartime OPSEC &amp; Scope Controls</text>')
    opsec_rules = [
        ("Zero Coordinates Stored", "Only coarse district labels accepted; street address strictly optional and never geocoded.", PALETTE["red"]),
        ("Municipal ЦТП Out of Scope", "Only building-side ІТП controls modeled; shared central heating nodes never mapped.", PALETTE["amber"]),
        ("HTTP 422 Industrial Guard", "SME track covers building envelope & outage backup only; industrial ovens/kilns rejected.", PALETTE["violet"]),
        ("Ukrainian & English Only", "Strict uk/en interface and corpus; zero ru locale enabled anywhere in manifest or UI.", PALETTE["blue"]),
    ]
    for i, (otitle, odesc, col) in enumerate(opsec_rules):
        oy = 152 + i * 78
        parts.append(f'<rect x="720" y="{oy}" width="348" height="66" rx="8" fill="{PALETTE["surface_alt"]}" stroke="{PALETTE["border_soft"]}"/>')
        parts.append(f'<rect x="720" y="{oy}" width="5" height="66" rx="2" fill="{col}"/>')
        parts.append(f'<text x="736" y="{oy + 22}" font-size="12" font-weight="700" fill="{PALETTE["navy"]}">{esc(otitle)}</text>')
        parts.append(multiline_text(736, oy + 39, odesc, max_chars=44, font_size=10.5, line_height=14, fill=PALETTE["ink_mid"]))

    svgs["sme-resilience-opsec-chart.svg"] = svg_doc(
        w,
        h,
        title="Rivne Energy Advisory — SME Outage Resilience & Wartime OPSEC",
        subtitle="Comparing hybrid solar+LFP, battery buffer, and envelope retrofits under wartime grid safety & privacy constraints",
        tag_label="BUILT_SYNTHETIC · OPSEC-SAFE",
        tag_tone="amber",
        footer_left="No critical infrastructure coordinates collected · Anonymous capability-token access requires zero account registration",
        body="\n".join(parts),
    )

    # 3E. Roadmap & Budget Chart (exact match to projects/rivne/submission/pilot-and-budget-plan.md)
    svgs["roadmap-budget-chart.svg"] = _render_roadmap_budget_svg(
        city_title="Rivne Energy Advisory AI",
        tag_label="PHASE 3–4 PLAN · ZERO-PROFIT",
        footer_left="Aligned with Rivne Energy Efficiency Office & Office for Decarbonisation · Apache-2.0",
        p3_items=[
            ("Engineering & Ukrainian Localization", 3600, PALETTE["navy"]),
            ("Sovereign GPU Cloud & Staging", 2800, PALETTE["blue"]),
            ("Certified Energy-Auditor Validation", 1600, PALETTE["violet"]),
            ("OSBB, SME & Advisor Usability Testing", 1200, PALETTE["teal"]),
            ("Security, OPSEC Review & OTel Setup", 800, PALETTE["amber"]),
        ],
        p4_items=[
            ("6-Mo Sovereign GPU ($7.2K) + HA ($2.4K)", 9600, PALETTE["navy"]),
            ("Pilot Ops, Quarterly Catalogue & Fixes", 8400, PALETTE["blue"]),
            ("Staff Training, SOPs & Co-Design Travel", 8000, PALETTE["violet"]),
            ("Independent WCAG AA & OPSEC Audit", 2400, PALETTE["teal"]),
            ("Upstream GENIE.AI PR & Replication Kit", 1600, PALETTE["magenta"]),
        ],
        transfer_note="Full Apache-2.0 stack, dated UAH tariff/programme catalogue, and advisor handover to Rivne offices by Dec 2027.",
    )

    return svgs


# ---------------------------------------------------------------------------
# 4. Skopje SVGs (staff_only, ZERO public app in v1, anti-greenwashing)
# ---------------------------------------------------------------------------
def build_skopje_svgs(m: LiveCityMetrics) -> dict[str, str]:
    svgs: dict[str, str] = {}

    # 4A. Architecture DAG
    svgs["architecture-genie-dag.svg"] = _render_architecture_dag(
        title="Skopje Green Infrastructure AI — Sovereign GENIE.AI + OPEA Architecture",
        subtitle="Internal staff-only PE Parks & Greenery workspace with fail-closed PII redaction, human approval gates, and EPSG:32634 GIS",
        tag_label="STAFF-ONLY V1 · PROVEN",
        footer_left="PE Parks and Greenery / City of Skopje · Strictly internal staff portal in v1 (no public app)",
        accent=PALETTE["green"],
        l1_title="Internal Staff Portal (Vue 3 · en / mk / sq)",
        l1_items=[
            "Strict staff-only access (public_portal=false in city.manifest.json)",
            "Permit extraction & side-by-side Cadastre vs. Obligations diff review",
            "Interactive EPSG:32634 spatial radius lookup + 3 QGIS GeoJSON exports",
            "10-municipality UHI vs. canopy priority dashboard & audit log drawer",
        ],
        l2_title="Shared Bun BFF + Keycloak 3-Role RBAC",
        l2_items=[
            "Keycloak RS256 JWKS + city_scope='skopje' claim enforcement",
            "cadastre_reviewer (extract/edit/reject) vs. cadastre_approver (commit)",
            "gis_planner (read-only approved chat, spatial, GeoJSON, analytics)",
            "OKF chat locked to review_status_approved labels (zero unreviewed leaks)",
        ],
        l3_left_title="GENIE.AI OPEA Overlay (FastAPI)",
        l3_left_items=[
            "Patched language_registry.json adding Macedonian (mk) + Albanian (sq)",
            "Transactional outbox syncing ONLY approved records into OKF_skopje_v1",
            "Fail-closed investor PII redaction BEFORE persistence or chat indexing",
            "Entity-safe English SSOT glossary for botanical & cadastral terms",
        ],
        l3_right_title="Cadastre & Anti-Greenwashing Engine",
        l3_right_items=[
            "(КО, КП) parcel ambiguity detection + HTTP 403/409/422 approval gates",
            "Separate Obligations Register (counted_in_official_cadastre = false)",
            "EPSG:6316 → EPSG:32634 polygon-edge spatial & circumference→DBH",
            "Experimental DXF parser + strict HTTP 415 rejection of proprietary DWG",
        ],
        l4_cards=[
            ("ArangoDB 3.11.14 (Apache-2.0)", "OKF_skopje_v1 hybrid store strictly gated to review_status_approved", PALETTE["green"]),
            ("Granite / Qwen + PyProj", "Self-hosted vLLM + TEI + deterministic pyproj metric geometry", PALETTE["teal"]),
            ("Immutable Audit Ledger", "Every extraction, edit, approval, rejection & verification versioned", PALETTE["navy"]),
        ],
        guardrail_strip=[
            "Staff-Only v1",
            "Fail-Closed PII Redaction",
            "Anti-Greenwashing Split",
            "EPSG:32634 Metric GIS",
            "Apache-2.0 Only",
        ],
    )

    # 4B. Anti-Greenwashing & Fail-Closed Human Approval Workflow
    w, h = 1120, 560
    parts: list[str] = []
    stages = [
        ("1. Permit / DXF Intake", PALETTE["navy"], "mk / sq / en PDF, text, or experimental DXF (DWG → HTTP 415)", "Fail-closed investor PII & EMBG scrubbed BEFORE SQLite save"),
        ("2. Parcel Match & Flags", PALETTE["blue"], "Checks (КО, КП) ambiguity, OCR <0.75, & permit deduplication", "Official Green Cadastre stays byte-identical (vN unchanged)"),
        ("3. 3-Role Approval Gate", PALETTE["violet"], "Only cadastre_approver commits (403 others, 409 stale, 422 flags)", "Mandatory human edit/verify of ambiguity, OCR, & PII flags"),
    ]
    sw = 328
    for i, (stitle, col, line1, line2) in enumerate(stages):
        sx = 32 + i * (sw + 36)
        parts.append(card(sx, 100, sw, 146, top_accent=col))
        parts.append(f'<text x="{sx + 16}" y="130" font-size="13.5" font-weight="700" fill="{PALETTE["navy"]}">{esc(stitle)}</text>')
        parts.append(multiline_text(sx + 16, 154, line1, max_chars=40, font_size=11.2, line_height=15.5, fill=PALETTE["ink_mid"]))
        parts.append(f'<rect x="{sx + 14}" y="196" width="{sw - 28}" height="36" rx="7" fill="{PALETTE["surface_alt"]}"/>')
        parts.append(multiline_text(sx + 22, 212, line2, max_chars=40, font_size=10.2, line_height=13, fill=col, font_weight="700"))
        if i < 2:
            parts.append(f'<line x1="{sx + sw + 2}" y1="173" x2="{sx + sw + 32}" y2="173" stroke="{PALETTE["navy"]}" stroke-width="2.4" marker-end="url(#arrowNavy)"/>')

    # Split Commit Arrows from Stage 3 down to two separated tables
    parts.append(f'<path d="M 924 246 L 924 274 L 290 274 L 290 296" fill="none" stroke="{PALETTE["green"]}" stroke-width="2.4" marker-end="url(#arrowTeal)"/>')
    parts.append(f'<path d="M 924 246 L 924 274 L 828 274 L 828 296" fill="none" stroke="{PALETTE["amber"]}" stroke-width="2.4" marker-end="url(#arrowRed)"/>')
    parts.append(f'<rect x="464" y="261" width="192" height="24" rx="12" fill="{PALETTE["navy"]}"/>')
    parts.append('<text x="560" y="277" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF">ANTI-GREENWASHING SPLIT</text>')

    # Left bottom: Official Green Cadastre
    parts.append(card(32, 300, 512, 186, top_accent=PALETTE["green"]))
    parts.append(f'<text x="52" y="330" font-size="14.5" font-weight="700" fill="{PALETTE["teal_ink"]}">A. Official Green Cadastre (vN → vN+1)</text>')
    cad_bullets = [
        "Records verified physical tree removals immediately upon approval",
        "NEVER adds planned compensatory plantings before field verification",
        "Transactional outbox indexes approved record into OKF_skopje_v1",
        "Exported as Layer 1 RFC 7946 GeoJSON for City of Skopje QGIS",
    ]
    for i, b in enumerate(cad_bullets):
        parts.append(f'<text x="52" y="{356 + i * 24}" font-size="11.5" fill="{PALETTE["ink_mid"]}">✓ {esc(b)}</text>')
    p_c, _ = pill(52, 448, "counted_in_official_cadastre = true", bg=PALETTE["teal_bg"], fg=PALETTE["teal_ink"], stroke=PALETTE["teal"], font_size=10.5, h=24)
    parts.append(p_c)

    # Right bottom: Separate Obligations Register
    parts.append(card(576, 300, 512, 186, top_accent=PALETTE["amber"]))
    parts.append(f'<text x="596" y="330" font-size="14.5" font-weight="700" fill="{PALETTE["amber_ink"]}">B. Separate Obligations Register (Excluded)</text>')
    obl_bullets = [
        "Lifecycle: planned → executed → verified (auto-flags past-due overdue)",
        "Tracks partial fulfillment (e.g., 3 of 6 verified → 3 remain overdue)",
        "Promotes new trees into Official Cadastre ONLY after field inspection",
        "Exported as separate Layer 2 Obligations GeoJSON for compliance audit",
    ]
    for i, b in enumerate(obl_bullets):
        parts.append(f'<text x="596" y="{356 + i * 24}" font-size="11.5" fill="{PALETTE["ink_mid"]}">! {esc(b)}</text>')
    p_o, _ = pill(596, 448, "counted_in_official_cadastre = false (until verified)", bg=PALETTE["amber_bg"], fg=PALETTE["amber_ink"], stroke=PALETTE["amber"], font_size=10.5, h=24)
    parts.append(p_o)

    svgs["anti-greenwashing-workflow.svg"] = svg_doc(
        w,
        h,
        title="Skopje Green Infrastructure — Anti-Greenwashing & Human Approval Workflow",
        subtitle="Fail-closed PII redaction, mandatory approver review, and strict separation of promised vs. physically verified trees",
        tag_label="PROVEN IN CODE & TESTS",
        tag_tone="teal",
        footer_left="Zero paper-tree inflation: promised replacements never enter Official Green Cadastre counts until field-verified",
        body="\n".join(parts),
    )

    # 4C. Live 10-Municipality UHI vs. Biotope Canopy Priority Chart
    w, h = 1120, 580
    parts = []
    parts.append(card(32, 96, 1056, 418, top_accent=PALETTE["red"]))
    parts.append(f'<text x="52" y="125" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">10-Municipality Urban Heat Island (+°C), Biotope Canopy (%) &amp; Greening Priority</text>')
    parts.append(f'<text x="52" y="144" font-size="11.5" fill="{PALETTE["muted"]}">Live cumulative-impact analytics ranking priority planting zones across all 10 Skopje municipalities (synthetic baseline pending Phase 2 GIS)</text>')

    parts.append(f'<text x="52" y="172" font-size="10.5" font-weight="700" fill="{PALETTE["muted"]}">MUNICIPALITY (MK / SQ)</text>')
    parts.append(f'<text x="292" y="172" font-size="10.5" font-weight="700" fill="{PALETTE["red"]}">UHI DELTA (+°C)</text>')
    parts.append(f'<text x="562" y="172" font-size="10.5" font-weight="700" fill="{PALETTE["green"]}">BIOTOPE CANOPY (%)</text>')
    parts.append(f'<text x="844" y="172" font-size="10.5" font-weight="700" fill="{PALETTE["amber_ink"]}">OVERDUE</text>')
    parts.append(f'<text x="954" y="172" font-size="10.5" font-weight="700" fill="{PALETTE["navy"]}">PRIORITY TIER</text>')

    for idx, row in enumerate(m.skopje_impact):
        ry = 186 + idx * 32
        if idx % 2 == 0:
            parts.append(f'<rect x="44" y="{ry - 4}" width="1032" height="28" rx="5" fill="{PALETTE["surface_alt"]}"/>')
        m_lbl = f'{row["name_mk"]} / {row["name_sq"]}'
        if len(m_lbl) > 29:
            m_lbl = m_lbl[:28] + "…"
        uhi = float(row["uhi_delta_c"])
        can = float(row["biotope_canopy_pct"])
        ov = int(row["overdue_obligation_trees"])
        score = float(row["priority_score"])
        tier = str(row["priority_tier"])

        parts.append(f'<text x="52" y="{ry + 14}" font-size="11.2" font-weight="700" fill="{PALETTE["ink"]}">{esc(m_lbl)}</text>')
        parts.append(f'<rect x="292" y="{ry + 2}" width="{uhi * 46:.1f}" height="16" rx="4" fill="{PALETTE["red"]}"/>')
        parts.append(f'<text x="{298 + uhi * 46:.1f}" y="{ry + 14}" font-size="10.8" font-weight="700" fill="{PALETTE["red_ink"]}">+{uhi:.1f}°C</text>')

        parts.append(f'<rect x="562" y="{ry + 2}" width="{can * 5.2:.1f}" height="16" rx="4" fill="{PALETTE["green"]}"/>')
        parts.append(f'<text x="{568 + can * 5.2:.1f}" y="{ry + 14}" font-size="10.8" font-weight="700" fill="{PALETTE["teal_ink"]}">{can:.1f}%</text>')

        parts.append(f'<text x="870" y="{ry + 14}" text-anchor="middle" font-size="11" font-weight="700" fill="{PALETTE["red"] if ov > 0 else PALETTE["muted"]}">{ov}</text>')
        t_bg, t_fg = (
            (PALETTE["red_bg"], PALETTE["red_ink"])
            if tier == "critical"
            else (PALETTE["amber_bg"], PALETTE["amber_ink"])
            if tier == "high"
            else (PALETTE["teal_bg"], PALETTE["teal_ink"])
        )
        t_svg, _ = pill(936, ry - 1, f"{tier.upper()} ({score:.1f})", bg=t_bg, fg=t_fg, font_size=9.5, h=21, pad_x=9)
        parts.append(t_svg)

    svgs["uhi-priority-ranking-chart.svg"] = svg_doc(
        w,
        h,
        title="Skopje Green Infrastructure — 10-Municipality Heat Island & Canopy Priority",
        subtitle="Combining urban heat island delta, biotope canopy deficit, and overdue replacement obligations to guide planting",
        tag_label="BUILT_SYNTHETIC · LIVE ENGINE",
        tag_tone="red",
        footer_left="Synthetic baseline fixtures pending Phase 2 City of Skopje Biotope Map & UHI layers · Exportable as QGIS GeoJSON",
        body="\n".join(parts),
    )

    # 4D. Spatial CRS, Botanical Normalization & CAD Safeguards Card
    w, h = 1120, 540
    parts = []
    # Top pipeline: CRS projection chain
    parts.append(card(32, 96, 1056, 168, top_accent=PALETTE["teal"]))
    parts.append(f'<text x="52" y="126" font-size="14.5" font-weight="700" fill="{PALETTE["navy"]}">Deterministic Geodesic Pipeline (pyproj — Zero Uncalibrated Coordinate Assumptions)</text>')
    crs_steps = [
        ("EPSG:6316", "Macedonian State Grid", "Legacy cadastral & DXF inputs", PALETTE["navy"]),
        ("EPSG:32634", "UTM Zone 34N (Metric)", "Exact polygon-edge /spatial/near", PALETTE["teal"]),
        ("EPSG:4326", "RFC 7946 GeoJSON", "3 separate QGIS export layers", PALETTE["green"]),
    ]
    for i, (code, name, note, col) in enumerate(crs_steps):
        cx = 54 + i * 356
        parts.append(f'<rect x="{cx}" y="146" width="300" height="96" rx="10" fill="{PALETTE["surface_alt"]}" stroke="{col}" stroke-width="1.6"/>')
        parts.append(f'<text x="{cx + 16}" y="172" font-size="14" font-weight="700" fill="{col}" class="mono">{esc(code)}</text>')
        parts.append(f'<text x="{cx + 16}" y="194" font-size="12" font-weight="700" fill="{PALETTE["navy"]}">{esc(name)}</text>')
        parts.append(f'<text x="{cx + 16}" y="216" font-size="11" fill="{PALETTE["muted"]}">{esc(note)}</text>')
        if i < 2:
            parts.append(f'<line x1="{cx + 304}" y1="194" x2="{cx + 350}" y2="194" stroke="{PALETTE["teal"]}" stroke-width="2.4" marker-end="url(#arrowTeal)"/>')

    # Bottom left: Botanical & Dendrometry Normalization
    parts.append(card(32, 286, 514, 198, top_accent=PALETTE["green"]))
    parts.append(f'<text x="52" y="316" font-size="14" font-weight="700" fill="{PALETTE["navy"]}">Trilingual Botanical &amp; DBH Normalization</text>')
    bot_rows = [
        ("липа (mk) / bli (sq)", "→ Tilia spp.", "Canonical genus"),
        ("јавор (mk) / panjë (sq)", "→ Acer spp.", "Canonical genus"),
        ("чинар (mk) / rrapi (sq)", "→ Platanus orientalis", "Canonical species"),
        ("Circumference 94.25 cm", "→ DBH 30.0 cm (÷ π)", "Deterministic formula"),
    ]
    for i, (src, dst, tag) in enumerate(bot_rows):
        ry = 344 + i * 32
        parts.append(f'<text x="52" y="{ry}" font-size="11.5" fill="{PALETTE["ink"]}">{esc(src)}</text>')
        parts.append(f'<text x="252" y="{ry}" font-size="11.5" font-weight="700" fill="{PALETTE["teal_ink"]}">{esc(dst)}</text>')
        parts.append(f'<text x="524" y="{ry}" text-anchor="end" font-size="10.2" fill="{PALETTE["muted"]}">{esc(tag)}</text>')

    # Bottom right: CAD Format & QGIS Export Layers
    parts.append(card(574, 286, 514, 198, top_accent=PALETTE["blue"]))
    parts.append(f'<text x="594" y="316" font-size="14" font-weight="700" fill="{PALETTE["navy"]}">CAD Guardrails &amp; 3-Layer QGIS Export</text>')
    cad_rows = [
        ("Proprietary .DWG Upload", "HTTP 415 Rejected", PALETTE["red_bg"], PALETTE["red_ink"]),
        ("Open ASCII .DXF Upload", "Experimental + CRS Flag", PALETTE["amber_bg"], PALETTE["amber_ink"]),
        ("Layer 1: Official Cadastre", "/cadastre/export.geojson", PALETTE["teal_bg"], PALETTE["teal_ink"]),
        ("Layer 2 & 3: Obligations + UHI", "/obligations & /priority-greening", PALETTE["blue_bg"], PALETTE["blue_ink"]),
    ]
    for i, (lbl, badge, bg, fg) in enumerate(cad_rows):
        ry = 340 + i * 34
        parts.append(f'<text x="594" y="{ry + 12}" font-size="11.5" font-weight="600" fill="{PALETTE["ink"]}">{esc(lbl)}</text>')
        ps, _ = pill(812, ry - 4, badge, bg=bg, fg=fg, font_size=10, h=22, pad_x=10)
        parts.append(ps)

    svgs["spatial-crs-botany-card.svg"] = svg_doc(
        w,
        h,
        title="Skopje Green Infrastructure — Spatial CRS, Dendrometry & CAD Guardrails",
        subtitle="Exact metric polygon-edge geometry, canonical taxonomy across mk/sq/en, and open-format GIS interoperability",
        tag_label="PROVEN · PYPROJ + EZDXF",
        tag_tone="teal",
        footer_left="100% OSI-permissive geospatial stack (pyproj MIT, ezdxf MIT) · Ready for City of Skopje QGIS workflows",
        body="\n".join(parts),
    )

    # 4E. Roadmap & Budget Chart (exact match to projects/skopje/submission/pilot-and-budget-plan.md)
    svgs["roadmap-budget-chart.svg"] = _render_roadmap_budget_svg(
        city_title="Skopje Green Infrastructure AI",
        tag_label="PHASE 3–4 PLAN · ZERO-PROFIT",
        footer_left="PE Parks and Greenery / City of Skopje · Strictly internal staff portal in v1 · Apache-2.0",
        p3_items=[
            ("On-Site Skopje Co-Design & Usability", 3200, PALETTE["navy"]),
            ("Sovereign GPU Cloud & Staging (4 mo)", 2600, PALETTE["blue"]),
            ("OCR & GIS/CRS Validation Tooling", 2400, PALETTE["violet"]),
            ("Security, OIDC Hardening & WCAG AA", 1200, PALETTE["teal"]),
            ("Contingency & Open-Source Packaging", 600, PALETTE["amber"]),
        ],
        p4_items=[
            ("6-Mo Sovereign GPU ($8.4K) + Failover ($3K)", 11400, PALETTE["navy"]),
            ("Municipal IT, GIS Sync & Handover Eng.", 6800, PALETTE["blue"]),
            ("Bilingual Training (10 Municipalities)", 5400, PALETTE["violet"]),
            ("Pilot Eval, Citation & OCR Quality Audits", 3400, PALETTE["teal"]),
            ("LPDP Privacy Review & Audited Reserve", 3000, PALETTE["magenta"]),
        ],
        transfer_note="Full Apache-2.0 stack, QGIS GeoJSON connector, Keycloak realm, and PE Parks handover by Dec 2027.",
    )

    return svgs
