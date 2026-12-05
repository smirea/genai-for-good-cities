# SPDX-License-Identifier: Apache-2.0
"""Self-contained 12-slide 16:9 interactive HTML presentation generator for each city track."""
from __future__ import annotations

from dataclasses import dataclass
from html import escape

UNSCR_1244 = "¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999)."


@dataclass(frozen=True)
class SlideSpec:
    kicker: str
    title: str
    subtitle: str
    body_html: str
    notes: str
    dark: bool = False


@dataclass(frozen=True)
class CityDeckConfig:
    city_id: str
    display_name: str
    short_title: str
    tagline: str
    accent_hex: str
    hero_from: str
    hero_to: str
    sdg_badges: list[str]
    footer_text: str
    slides: list[SlideSpec]


def _inline_svg_clean(svg_text: str) -> str:
    """Strip XML prolog/comments so the SVG embeds cleanly inside HTML5."""
    lines = [
        ln
        for ln in svg_text.splitlines()
        if not ln.lstrip().startswith("<?xml") and not ln.lstrip().startswith("<!--")
    ]
    return "\n".join(lines)


def _metric_cards_html(items: list[tuple[str, str, str, str]]) -> str:
    blocks: list[str] = []
    for accent, label, val, sub in items:
        blocks.append(
            f'<div class="metric-card" style="--accent:{escape(accent)}">'
            f'<div class="m-label">{escape(label)}</div>'
            f'<div class="m-val">{escape(val)}</div>'
            f'<div class="m-sub">{escape(sub)}</div>'
            f"</div>"
        )
    return f'<div class="metric-grid">{"".join(blocks)}</div>'


def _two_col_cards(left_title: str, left_bullets: list[str], right_title: str, right_bullets: list[str], accent_l: str, accent_r: str) -> str:
    def _col(t: str, bs: list[str], acc: str) -> str:
        li = "".join(f"<li>{escape(b)}</li>" for b in bs)
        return (
            f'<div class="info-card" style="--accent:{escape(acc)}">'
            f"<h3>{escape(t)}</h3>"
            f"<ul>{li}</ul>"
            f"</div>"
        )

    return f'<div class="two-col">{_col(left_title, left_bullets, accent_l)}{_col(right_title, right_bullets, accent_r)}</div>'


def _demo_beats_html(cmd: str, beats: list[tuple[str, str, str]]) -> str:
    cards: list[str] = []
    for timing, heading, detail in beats:
        cards.append(
            '<div class="beat-card">'
            f'<span class="beat-time">{escape(timing)}</span>'
            f"<h4>{escape(heading)}</h4>"
            f"<p>{escape(detail)}</p>"
            "</div>"
        )
    return (
        f'<div class="cmd-bar"><code>{escape(cmd)}</code>'
        '<span class="cmd-hint">Auto-opens Web UI in English (en) with one-click local language toggle</span></div>'
        f'<div class="beat-grid">{"".join(cards)}</div>'
    )


def _svg_slide_body(svg_text: str, caption: str) -> str:
    return (
        f'<div class="svg-stage">{_inline_svg_clean(svg_text)}</div>'
        f'<p class="stage-caption">{escape(caption)}</p>'
    )


def build_city_deck_configs(
    pristina_svgs: dict[str, str],
    rivne_svgs: dict[str, str],
    skopje_svgs: dict[str, str],
) -> dict[str, CityDeckConfig]:
    """Construct all 3 single-city 12-slide presentation specs (strictly isolated per city)."""
    # ------------------------------------------------------------------
    # PRISTINA
    # ------------------------------------------------------------------
    pristina_slides = [
        SlideSpec(
            kicker="IEEE HUMANITARIAN TECHNOLOGIES × UNDP · GENAI FOR GOOD: CITIES EDITION",
            title="Pristina¹ Transit Route Planning AI Assistant",
            subtitle="Preparatory, Evidence-Grounded Municipal Decision Support for the Pristina Mobility Department & Trafiku Urban",
            dark=True,
            body_html=(
                '<div class="hero-pills">'
                '<span class="h-pill">SDG 11.2 · Sustainable Transport</span>'
                '<span class="h-pill">SDG 16 · Effective Governance</span>'
                '<span class="h-pill">Trilingual: en · sq · sr (Latn+Cyrl)</span>'
                '<span class="h-pill">100% Apache-2.0 · GENIE.AI + OPEA</span>'
                "</div>"
                + _metric_cards_html([
                    ("#38bdf8", "Core Architecture", "GENIE.AI + OPEA", "Upstream language_registry.json patch for sq & sr"),
                    ("#a78bfa", "Flagging Engine", "6 Rule Families", "Deterministic variance, delay, surge, stale GPS, catchment"),
                    ("#34d399", "Privacy & Governance", "k ≥ 5 + CAS 409", "Complementary suppression + dual-pass directive guard"),
                    ("#fbbf24", "Phase 3–4 Funding", "Up to $40,000", "Zero-profit budget through Dec 2027 Solution Transfer"),
                ])
            ),
            notes="Open strong: state the exact problem Pristina Mobility Department planners face every Monday—assembling headway, delay, and multilingual resident feedback into a review brief without risking unauthorized AI directives or privacy leaks.",
        ),
        SlideSpec(
            kicker="USE CASE ALIGNMENT (20%) · MUNICIPAL NEED & UNDP OBJECTIVES",
            title="Rapid Urban Growth Outpaces Static Transit Review Workflows",
            subtitle="Connecting UNDP Strategic Objectives (Effective Governance, Healthy Planet, Prosperity) to real Pristina¹ corridor bottlenecks",
            body_html=_two_col_cards(
                "Current Planner Friction (Phase 1 Ground Truth)",
                [
                    "Growth neighborhoods (Veternik South 979m, Mati 2 East 970m, Kalabria SW 748m) sit well beyond 500m walk catchments.",
                    "Corridor KPIs, stale AVL/GPS telemetry (e.g., Line 4: 100h age), and trilingual resident reports live in disconnected spreadsheets.",
                    "Upstream ITU GENIE.AI (41 languages) omits both Albanian (sq) and Serbian (sr), blocking direct municipal adoption.",
                    "Planners need auditable evidence briefs—never opaque AI commands that alter bus routes without human authority.",
                ],
                "UNDP Framework & SDG Alignment (Official Slide 7)",
                [
                    "SDG 11.2 (Safe, Affordable Public Transport): surfaces underserved corridors for equitable stop & frequency planning.",
                    "SDG 16.6 (Accountable Institutions): immutable revision IDs, HTTP 409 CAS conflict guards, and full disposition logs.",
                    "UNDP Digital & AI Transformation Accelerator: sovereign self-hosted Apache-2.0 stack ready for City handover.",
                    "Strict Constitutional & Political Sensitivity: UNSCR 1244 (1999) footnote everywhere; zero political borders drawn.",
                ],
                "#0284c7",
                "#6d28d9",
            ),
            notes="Highlight that our solution directly solves the upstream ITU GENIE.AI language gap (sq and sr) while staying strictly preparatory—human planners hold 100% authority over schedules and stops.",
        ),
        SlideSpec(
            kicker="WORKING PROTOTYPE · PROVEN & BUILT_SYNTHETIC",
            title="One-Command Launch, Trilingual UX & Honest Evidence Tagging",
            subtitle="Everything demonstrated today runs locally on open-source software with zero commercial cloud APIs",
            body_html=(
                _metric_cards_html([
                    ("#0284c7", "One-Command Boot", "bun run pristina", "Boots OPEA :8101 + BFF :3101 + Vue 3 UI :5101 (auto-opens)"),
                    ("#059669", "Default + Local UI", "EN | SQ | SR", "Opens in English (en); one-click Albanian & Serbian switch"),
                    ("#6d28d9", "Automated Proof", "12 Pytest + 3 BFF", "Zero lint errors, standalone export verified, Apache-2.0 clean"),
                    ("#d97706", "Committee Export", "Trilingual PDF", "Apache-2.0 Roboto TTF renders Albanian & Serbian Cyrillic cleanly"),
                ])
                + '<div class="tag-strip">'
                '<span class="tag-box t-green"><strong>PROVEN:</strong> Upstream patch, auth RBAC, CAS 409, k ≥ 5, directive guard, PDF export</span>'
                '<span class="tag-box t-amber"><strong>BUILT_SYNTHETIC:</strong> 7 Trafiku Urban corridor fixtures pending Phase 2 live GTFS/AVL</span>'
                '<span class="tag-box t-blue"><strong>PHASE4_PILOT:</strong> Live municipal GPU cluster & weekly committee KPI evaluation</span>'
                "</div>"
            ),
            notes="Emphasize our evidence discipline: judges can inspect the working app live via `bun run pristina`, and every metric clearly distinguishes proven software behavior from Phase 1 synthetic data.",
        ),
        SlideSpec(
            kicker="TECHNICAL APPROACH (35%) · SOVEREIGN GENIE.AI + OPEA",
            title="Wire-Compatible GENIE.AI Overlay with Trilingual Patch",
            subtitle="Preserves ITU GENIE.AI API contracts while adding Albanian (sq), Serbian (sr), and deterministic transit engines",
            body_html=_svg_slide_body(
                pristina_svgs["architecture-genie-dag.svg"],
                "Upstream patch verified via git apply --check; ArangoDB pinned to 3.11.14 (Apache-2.0); VictoriaMetrics & VictoriaTraces replace copyleft monitoring.",
            ),
            notes="Walk top-to-bottom: Vue 3 UI -> Shared Bun BFF with Keycloak RBAC -> OPEA ChatQnA + Deterministic Transit Engine -> Apache-2.0 ArangoDB 3.11.14 & self-hosted Granite/Qwen models.",
        ),
        SlideSpec(
            kicker="LIVE ENGINE EVIDENCE · CORRIDOR DIAGNOSTICS",
            title="Deterministic Flagging Across All 7 Corridors (2026-11-w4)",
            subtitle="Flags Line 3 (42% headway variance, 10.6m delay) and cleanly abstains on Line 4 when GPS data is 100h stale",
            body_html=_svg_slide_body(
                pristina_svgs["route-diagnostics-chart.svg"],
                "Generated directly from projects.pristina.backend.app in-memory evaluation of snapshot 2026-11-w4 (placeholder thresholds).",
            ),
            notes="Point directly to Line 3 (clearly flagged for headway variance and peak delay) and Line 4 (red abstention bar: 100h stale GPS and 18% coverage—never hallucinates a fake headway number).",
        ),
        SlideSpec(
            kicker="SPATIAL EQUITY & PRIVACY · ZERO-BORDER CATCHMENT",
            title="Identifying Edge-Growth Gaps Without Exposing Citizens",
            subtitle="Metric walking distances surface underserved neighborhoods while unified k ≥ 5 complementary suppression blocks subtraction attacks",
            body_html=_svg_slide_body(
                pristina_svgs["catchment-equity-chart.svg"],
                "Zero political boundaries rendered anywhere; k ≥ 5 complementary suppression matches identically across UI, API, and PDF briefs.",
            ),
            notes="Explain complementary suppression in 15 seconds: on Line 3 (24 complaints), suppressing only Mati 1 (<5) would let anyone subtract Veternik + Ulpiana from 24 to recover it—so our engine automatically suppresses the second-smallest cell too.",
        ),
        SlideSpec(
            kicker="RESPONSIBLE AI & GOVERNANCE · HARD-CODED IN CODE",
            title="Five Enforced Guardrails — Zero Unchecked AI Directives",
            subtitle="Every safety requirement is verified in automated tests and CI checks, not left to prompt-engineering hope",
            body_html=_svg_slide_body(
                pristina_svgs["governance-guardrail-matrix.svg"],
                "Dual-pass directive guard tests pass in English, Albanian, and Serbian; permitting cross-department scope remains OFF by default.",
            ),
            notes="Stress that Responsible AI here is architectural: a planner cannot even accidentally emit an operational bus rerouting command from chat, and stale disposition overwrites fail fast with HTTP 409.",
        ),
        SlideSpec(
            kicker="LIVE 3-MINUTE DEMO SCRIPT · VERIFIABLE INTERACTIONS",
            title="Live Walkthrough Choreography for Panel Judges",
            subtitle="Every click exercises real FastAPI + BFF + Vue 3 endpoints with instant visual and PDF proof",
            body_html=_demo_beats_html(
                "bun run pristina   # Web UI http://127.0.0.1:5101 (EN default | SQ | SR)",
                [
                    ("0:00 – 0:40", "1. Guarded Trilingual Evidence Chat", "Switch EN/SQ/SR pills in header; ask a prescriptive reroute question to show the dual-pass directive guard abstaining, then inspect an English SSOT + original source citation."),
                    ("0:40 – 1:30", "2. Deterministic Flags & CAS Audit", "Open Review Flags: compare Line 3 (42% variance) vs. Line 4 (Stale GPS abstention). Record a Mobility Planner disposition with rationale and show immutable audit history."),
                    ("1:30 – 2:20", "3. Zero-Border Corridor Map & PDF", "Open Route Profiles: drag the catchment slider (500m → 750m) on the dark schematic map to watch Veternik & Mati 2 respond, then export the Monday Committee Packet PDF."),
                    ("2:20 – 3:00", "4. k ≥ 5 Privacy Feedback Dashboard", "Open Resident Feedback: demonstrate unified k ≥ 5 primary + complementary suppression and explicit DPIA warning on synthetic social-media sentiment."),
                ],
            ),
            notes="Rehearse this 4-beat cadence cleanly under 3 minutes: 1) Chat + directive guard, 2) Flags + CAS disposition, 3) Interactive zero-border map + PDF download, 4) k>=5 privacy dashboard.",
        ),
        SlideSpec(
            kicker="IMPACT POTENTIAL (25%) · MEASURABLE PHASE 4 TARGETS",
            title="From Fragmented Spreadsheets to Weekly Evidence Briefs",
            subtitle="Concrete pilot KPIs evaluated with Pristina Mobility Department planners during July–December 2027",
            body_html=_two_col_cards(
                "Target Municipal Pilot Outcomes (PHASE4_PILOT)",
                [
                    "≥ 60% reduction in planner time spent assembling Monday route-review evidence packets from raw feeds.",
                    "100% traceability of flagged corridors to versioned data snapshots, threshold profiles, and planner dispositions.",
                    "Zero unauthorized route directives and zero k < 5 re-identification disclosures across all committee exports.",
                    "Full trilingual equity: identical analytical depth in Albanian (sq), Serbian (sr Latin+Cyrillic), and English (en).",
                ],
                "Replication & Regional Open-Source Multiplier",
                [
                    "Upstream ITU GENIE.AI language_registry.json patch immediately unlocks Albanian and Serbian for any Western Balkans city.",
                    "Manifest-driven Shared BFF (`city.manifest.json`) lets neighboring municipalities onboard with zero fork divergence.",
                    "Zero proprietary cloud or copyleft lock-in guarantees long-term municipal IT sovereignty after December 2027.",
                ],
                "#0d9488",
                "#0284c7",
            ),
            notes="Connect every target KPI cleanly to Phase 4 measurement while emphasizing that our upstream GENIE.AI language patch scales far beyond a single municipality.",
        ),
        SlideSpec(
            kicker="DELIVERY PLAN & ZERO-PROFIT BUDGET · OFFICIAL SLIDE 15",
            title="Aligned to IEEE HT × UNDP Phases Through Dec 2027 Handover",
            subtitle="Phase 2 Sprint (Feb–Mar), Phase 3 Prototype ($10K, Apr–Jul), and 6-Month Phase 4 Pilot & Transfer ($30K, Jul–Dec 2027)",
            body_html=_svg_slide_body(
                pristina_svgs["roadmap-budget-chart.svg"],
                "Zero-profit direct cost allocation: $1,200/mo × 6 months sovereign GPU ($7,200) + $2,400 staging/backups = $9,600 Phase 4 hosting.",
            ),
            notes="Call out alignment to the organizers' exact Phase 4 6-month pilot window (July–December 2027) and explicit budget allocation for Solution Transfer to the City.",
        ),
        SlideSpec(
            kicker="TEAM CAPABILITY (20%) & VERIFICATION PROOF",
            title="Verified Engineering Discipline & Portal-Ready Team Structure",
            subtitle="Automated verification suite proves code quality, OSI licensing, and standalone repository isolation",
            body_html=_two_col_cards(
                "Automated Quality & License Gates (PROVEN)",
                [
                    "All backend & overlay tests passing via pytest + Bun BFF contract tests + oxlint + bun check + Vite production build.",
                    "Automated license notice verification confirms 100% OSI-permissive dependencies (Apache-2.0, MIT, BSD-3-Clause).",
                    "Automated submission audit validates UNSCR 1244 (1999) compliance, zero commercial vendor brands, and zero PII emails.",
                    "Standalone single-city export ships locked uv.lock + bun.lock passing CI frozen installs cleanly.",
                ],
                "Team Roles & Municipal Readiness (Complete in IEEE Portal)",
                [
                    "[FILL_IN: Lead AI & Systems Architect — GENIE.AI/OPEA, FastAPI, sovereign GPU & Keycloak OIDC delivery]",
                    "[FILL_IN: Geospatial & Civic Data Lead — GTFS/AVL telemetry, QGIS/pyproj, trilingual NLP & DPIA governance]",
                    "[FILL_IN: Optional Local Civic/Transit Advisor — Pristina Mobility Department stakeholder engagement]",
                    "Phase 1 Zindi Technical Assessment gate prepared with <=3.0B compliant reproducible pipeline.",
                ],
                "#059669",
                "#6d28d9",
            ),
            notes="Remind the team to fill the 2+ member real bios and GitHub/LinkedIn proof inside the IEEE Funding Portal form (worth 20% of total score).",
        ),
        SlideSpec(
            kicker="SOLUTION TRANSFER COMMITMENT · DECEMBER 2027",
            title="Built for Institutional Ownership — Ready for Phase 2 Sprint",
            subtitle="Open-source, trilingual, evidence-only transit intelligence designed to outlive the pilot",
            dark=True,
            body_html=(
                _metric_cards_html([
                    ("#38bdf8", "Run Live Today", "bun run pristina", "Full stack boots locally in seconds with auto-open UI"),
                    ("#34d399", "License Sovereignty", "100% Apache-2.0", "Zero GPL/AGPL/CC-BY-NC & zero commercial API lock-in"),
                    ("#a78bfa", "Ethical Proof", "5 Hard Guardrails", "Directive guard, stale-GPS abstention, k ≥ 5, 409 CAS, UNSCR 1244"),
                    ("#fbbf24", "Handover Target", "31 Dec 2027", "Complete runbooks, Keycloak realm & Mobility Dept. transfer"),
                ])
                + f'<p class="closing-foot">{escape(UNSCR_1244)}</p>'
            ),
            notes="Close with confidence: invite judges to test any corridor, switch EN/SQ/SR live, and inspect the exported Monday Committee Packet PDF.",
        ),
    ]

    # ------------------------------------------------------------------
    # RIVNE
    # ------------------------------------------------------------------
    rivne_slides = [
        SlideSpec(
            kicker="IEEE HUMANITARIAN TECHNOLOGIES × UNDP · GENAI FOR GOOD: CITIES EDITION",
            title="Rivne Energy Advisory AI Assistant",
            subtitle="Preliminary Building Modernization, Dual Fiscal Payback & Wartime Outage Resilience for Rivne Residents, SMEs & Advisors",
            dark=True,
            body_html=(
                '<div class="hero-pills">'
                '<span class="h-pill">SDG 7.3 · Energy Efficiency</span>'
                '<span class="h-pill">SDG 13 · Climate & Grid Resilience</span>'
                '<span class="h-pill">Bilingual: en · uk (Zero ru)</span>'
                '<span class="h-pill">100% Apache-2.0 · GENIE.AI + OPEA</span>'
                "</div>"
                + _metric_cards_html([
                    ("#38bdf8", "Physics Core", "DBN V.2.6-31:2021", "Zone I (HDD=3,650) deterministic heat-balance engine"),
                    ("#34d399", "Dual Payback", "Owner + Municipal", "Exposes 12.4 yr municipal payback hidden by regulated heat tariffs"),
                    ("#fbbf24", "Wartime OPSEC", "Zero Coordinates", "Anonymous capability tokens; municipal ЦТП strictly out of scope"),
                    ("#a78bfa", "Phase 3–4 Funding", "Up to $40,000", "Zero-profit budget through Dec 2027 Solution Transfer"),
                ])
            ),
            notes="Open with Rivne's dual reality: homeowners and SMEs face both winter heating inefficiency and wartime grid outages, while subsidized heat tariffs hide huge municipal budget savings unless modeled explicitly.",
        ),
        SlideSpec(
            kicker="USE CASE ALIGNMENT (20%) · MUNICIPAL NEED & UNDP OBJECTIVES",
            title="Solving Tariff Distortion & Grid Resilience Without Compromising OPSEC",
            subtitle="Directly advancing UNDP Strategic Objectives (Crisis Resilience, Healthy Planet, Prosperity) for Rivne's Energy Efficiency Office",
            body_html=_two_col_cards(
                "Core Bottlenecks for Rivne Buildings & Advisors",
                [
                    "Regulated district heat tariffs (1,920 UAH/Gcal) make deep retrofits look like 24.9-year paybacks to OSBBs, hiding the 12.4-year payback to the municipal budget (3,850 UAH/Gcal real cost).",
                    "Small businesses (e.g., bakeries burning 5,040 L/yr diesel during 6 h/day blackouts) need honest solar+LFP autonomy ranges, not sales hype.",
                    "Upstream ITU GENIE.AI (41 languages) omits Ukrainian (uk); wartime OPSEC forbids geocoding building addresses or exposing shared ЦТП infrastructure.",
                    "Preliminary guidance must never claim legal equivalence to a certified Ukrainian energy audit.",
                ],
                "UNDP Framework & SDG Alignment (Official Slide 7)",
                [
                    "SDG 7.3 (Energy Efficiency): cuts specific heating intensity from 149.5 → 89.3 kWh/m²·yr (-40.3%, -253 MWh/yr).",
                    "SDG 13.1 (Crisis & Climate Resilience): sizes SME outage autonomy (4.4–5.5 h) while cutting 10.7 t CO₂/yr of diesel.",
                    "UNDP Sustainable Finance Accelerator: interactive 0/40/50/70% Energodim grant sensitivity unlocks co-financing applications.",
                    "Dual Public + Assisted-Use Access: anonymous citizens get instant estimates; Office advisors verify bills with 4-tier provenance.",
                ],
                "#d97706",
                "#059669",
            ),
            notes="Emphasize the Dual Payback insight: showing both the homeowner view AND the municipal fiscal view gives Rivne's Office for Decarbonisation an immediate business case for co-financing.",
        ),
        SlideSpec(
            kicker="WORKING PROTOTYPE · PROVEN & BUILT_SYNTHETIC",
            title="One-Command Launch, Free-Text Parser & 4-Tier Provenance",
            subtitle="Public anonymous mode + authenticated Rivne Energy Efficiency Office advisor mode running 100% open-source",
            body_html=(
                _metric_cards_html([
                    ("#0284c7", "One-Command Boot", "bun run rivne", "Boots OPEA :8102 + BFF :3102 + Vue 3 UI :5102 (auto-opens)"),
                    ("#059669", "Default + Local UI", "EN | UK", "Opens in English (en); instant Ukrainian toggle (zero ru)"),
                    ("#d97706", "Stale Lock & Audit", "HTTP 409 + 422", "Blocks stale exports after advisor edit; rejects industrial audits"),
                    ("#6d28d9", "Cyrillic Reports", "PDF / MD / JSON", "Apache-2.0 Roboto TTF renders full Ukrainian Cyrillic cleanly"),
                ])
                + '<div class="tag-strip">'
                '<span class="tag-box t-green"><strong>PROVEN:</strong> DBN engine, dual payback, 4-tier provenance, 409 stale lock, 422 SME guard, Cyrillic PDF</span>'
                '<span class="tag-box t-amber"><strong>BUILT_SYNTHETIC:</strong> 2026-Q4 draft UAH tariffs & 3 demo personas pending Phase 2 Rivne calibration</span>'
                '<span class="tag-box t-blue"><strong>PHASE4_PILOT:</strong> Live Rivne Energy Efficiency Office deployment & OSBB/SME intake KPIs</span>'
                "</div>"
            ),
            notes="Walk through the honest provenance tags so judges see exactly what is proven in deterministic code today vs. what tariff/catalogue tables Rivne's Office confirms in Phase 2.",
        ),
        SlideSpec(
            kicker="TECHNICAL APPROACH (35%) · SOVEREIGN GENIE.AI + OPEA",
            title="Wire-Compatible GENIE.AI Overlay with Ukrainian Patch & DBN Engine",
            subtitle="Separates deterministic physics & financial math from grounded conversational explanations",
            body_html=_svg_slide_body(
                rivne_svgs["architecture-genie-dag.svg"],
                "Post-translation numeric integrity check prevents LLM chat from contradicting deterministic DBN V.2.6-31:2021 outputs.",
            ),
            notes="Highlight why LLM arithmetic is banned: every kWh, Gcal, UAH, and payback year is computed deterministically in Python, and chat responses are checked against the active run.",
        ),
        SlideSpec(
            kicker="LIVE ENGINE EVIDENCE · DUAL PAYBACK & GRANT SENSITIVITY",
            title="Unlocking Deep Retrofits: 24.9 yr → 7.5 yr Owner & 12.4 yr Municipal",
            subtitle="Live scenario output for Andriy's 1978 9-storey OSBB panel building (4,200 m², 540 Gcal/yr baseline)",
            body_html=_svg_slide_body(
                rivne_svgs["dual-payback-chart.svg"],
                "Computed live from projects.rivne.backend.app across 0%, 40%, 50%, and 70% Energodim co-financing tiers.",
            ),
            notes="Pause on this chart—it is Rivne's winning insight. Without grants, deep retrofit looks unviable to an HOA (24.9 yr). With 70% Energodim grant it drops to 7.5 yr, and even at 0% grant it pays back in 12.4 yr to the municipal budget.",
        ),
        SlideSpec(
            kicker="TRANSPARENT PHYSICS · DBN V.2.6-31:2021 ZONE I",
            title="Every Saved Megawatt-Hour Traces to Explicit R-Value Physics",
            subtitle="Package B Deep Retrofit cuts specific heating demand from 149.5 → 89.3 kWh/m²·yr (-40.3%, -252.9 MWh/yr, -62.0 t CO₂/yr)",
            body_html=_svg_slide_body(
                rivne_svgs["dbn-heat-balance-waterfall.svg"],
                "Transparent component deltas: Wall (-141.7 MWh), Building ІТП (-71.4 MWh), Windows (-21.0 MWh), Roof (-18.7 MWh).",
            ),
            notes="Show how transparent the engineering is: wall insulation delivers 56% of the savings and building-level ІТП weather compensation delivers 28%, all traceable to DBN Zone I R-values.",
        ),
        SlideSpec(
            kicker="WARTIME RESILIENCE & OPSEC · SME BAKERY TRACK",
            title="Outage Autonomy Modeling with Zero Critical-Infrastructure Leakage",
            subtitle="Comparing Hybrid Solar+LFP (2.8 yr net / 3.2 yr gross payback, 4.41 h autonomy) vs. Battery-Only under OPSEC guardrails",
            body_html=_svg_slide_body(
                rivne_svgs["sme-resilience-opsec-chart.svg"],
                "Zero coordinates stored, municipal ЦТП never modeled, and industrial process audits blocked cleanly with HTTP 422.",
            ),
            notes="Explain why judges love the OPSEC design: wartime resilience is modeled with zero geocoded addresses and zero central heating substation (ЦТП) exposure, while honest ranges show battery-only buffer does not pay back on fuel alone.",
        ),
        SlideSpec(
            kicker="LIVE 3-MINUTE DEMO SCRIPT · VERIFIABLE INTERACTIONS",
            title="Live Walkthrough Choreography for Panel Judges",
            subtitle="Demonstrating anonymous OSBB modeling, SME resilience, grounded chat, and Assisted-Use Advisor verification",
            body_html=_demo_beats_html(
                "bun run rivne   # Web UI http://127.0.0.1:5102 (EN default | UK)",
                [
                    ("0:00 – 0:45", "1. One-Click OSBB & Dual Payback", "Click Andriy's 1978 OSBB card; watch the animated Dual-Payback chart update live as you toggle 0% → 40% → 50% → 70% Energodim grants alongside Municipal Fiscal Payback."),
                    ("0:45 – 1:30", "2. SME Outage Resilience & OPSEC", "Click Iryna's Bakery card: inspect 4.41 h Solar+LFP autonomy (2.8 yr net payback) vs. Battery-Only buffer, and test the HTTP 422 industrial process guard."),
                    ("1:30 – 2:15", "3. Advisor Verification & 409 Stale Lock", "Sign in as Olena (Energy Efficiency Office), verify annual_heating_gcal from 540 → 560 with provenance audit note, and show the stale-report warning requiring recalculation."),
                    ("2:15 – 3:00", "4. Grounded Chat & Ukrainian PDF", "Toggle EN → UK in header, ask GENIE.AI about Energodim eligibility & DBN R-values, inspect English SSOT vs. Ukrainian source, and export the Ukrainian Cyrillic PDF."),
                ],
            ),
            notes="Hit all 4 moments in 3 minutes: 1) Dual-payback grant toggle, 2) SME bakery outage resilience, 3) Advisor 4-tier provenance & 409 stale lock, 4) Bilingual EN/UK switch + Cyrillic PDF.",
        ),
        SlideSpec(
            kicker="IMPACT POTENTIAL (25%) · MEASURABLE PHASE 4 TARGETS",
            title="Scaling Advisory Reach Across Rivne's OSBBs, SMEs & Municipal Stock",
            subtitle="Targeted outcomes measured with Rivne's Energy Efficiency Office & Office for Decarbonisation in Jul–Dec 2027",
            body_html=_two_col_cards(
                "Target Municipal Pilot Outcomes (PHASE4_PILOT)",
                [
                    "3× advisor consultation throughput via structured citizen self-intake + one-click Assisted-Use verification.",
                    "≥ 250 preliminary OSBB, SME, and municipal building modernization packages generated during the 6-month pilot.",
                    "100% tariff/programme freshness visibility via automated 180-day catalogue staleness warnings.",
                    "Zero OPSEC/PII incidents: zero GPS coordinates stored and zero unverified claims of certified-audit equivalence.",
                ],
                "National Replication Across Ukrainian Municipalities",
                [
                    "DBN V.2.6-31:2021 parametric engine extends directly to Ukrainian Climate Zone II by swapping HDD & target R-values.",
                    "Upstream GENIE.AI Ukrainian (uk) patch benefits every Ukrainian city adopting ITU GENIE.AI.",
                    "Clean Apache-2.0 stack & dated JSON tariff catalogue allow rapid transfer to municipal Energy Managers nationwide.",
                ],
                "#059669",
                "#0284c7",
            ),
            notes="Highlight national scalability across Ukraine: every city shares DBN V.2.6-31:2021 and Energodim, so swapping local tariff tables replicates the platform with minimal cost.",
        ),
        SlideSpec(
            kicker="DELIVERY PLAN & ZERO-PROFIT BUDGET · OFFICIAL SLIDE 15",
            title="Aligned to IEEE HT × UNDP Phases Through Dec 2027 Handover",
            subtitle="Phase 2 Sprint (Feb–Mar), Phase 3 Prototype ($10K, Apr–Jul), and 6-Month Phase 4 Pilot & Transfer ($30K, Jul–Dec 2027)",
            body_html=_svg_slide_body(
                rivne_svgs["roadmap-budget-chart.svg"],
                "Zero-profit direct cost allocation: $1,200/mo × 6 months sovereign GPU ($7,200) + $2,400 staging/HA = $9,600 Phase 4 hosting.",
            ),
            notes="Note exact alignment with official Slide 15 timelines and explicit handover deliverables for Rivne's Energy Efficiency Office & Office for Decarbonisation.",
        ),
        SlideSpec(
            kicker="TEAM CAPABILITY (20%) & VERIFICATION PROOF",
            title="Verified Engineering Discipline & Portal-Ready Team Structure",
            subtitle="Automated verification suite proves DBN physics accuracy, OPSEC compliance, and standalone export hygiene",
            body_html=_two_col_cards(
                "Automated Quality & License Gates (PROVEN)",
                [
                    "All Rivne DBN & provenance tests passing via pytest + Bun BFF tests + oxlint + bun check + Vite build.",
                    "Automated submission audit enforces uk/en-only manifest (zero ru), zero commercial vendors, and zero PII emails.",
                    "Automated license notice verification proves 100% OSI-permissive dependencies (Apache-2.0, MIT, BSD-3-Clause).",
                    "Standalone single-city export ships locked uv.lock + bun.lock passing CI frozen installs cleanly.",
                ],
                "Team Roles & Municipal Readiness (Complete in IEEE Portal)",
                [
                    "[FILL_IN: Lead AI & Systems Architect — GENIE.AI/OPEA, FastAPI, sovereign GPU & Keycloak OIDC delivery]",
                    "[FILL_IN: Building Physics & Energy Policy Lead — DBN V.2.6-31:2021, Energodim finance & Ukrainian QA]",
                    "[FILL_IN: Optional Local Civic/Energy Advisor — Rivne Energy Efficiency Office stakeholder liaison]",
                    "Phase 1 Zindi Technical Assessment gate prepared with <=3.0B compliant reproducible pipeline.",
                ],
                "#0f766e",
                "#d97706",
            ),
            notes="Remind the team to fill the 2+ member real bios inside the IEEE Funding Portal form (worth 20% of total score).",
        ),
        SlideSpec(
            kicker="SOLUTION TRANSFER COMMITMENT · DECEMBER 2027",
            title="Transparent Physics, Wartime Safety — Ready for Phase 2 Sprint",
            subtitle="Helping Rivne residents, SMEs, and municipal advisors turn energy pressure into funded retrofits",
            dark=True,
            body_html=(
                _metric_cards_html([
                    ("#38bdf8", "Run Live Today", "bun run rivne", "Full stack boots locally in seconds with auto-open UI"),
                    ("#34d399", "License Sovereignty", "100% Apache-2.0", "Zero GPL/AGPL/CC-BY-NC & zero commercial API lock-in"),
                    ("#fbbf24", "Wartime Safeguards", "Zero Coords · uk/en", "OPSEC-safe, anonymous intake + advisor verification"),
                    ("#a78bfa", "Handover Target", "31 Dec 2027", "Complete runbooks, dated catalogue & Rivne office transfer"),
                ])
            ),
            notes="Close decisively: invite judges to test Andriy's OSBB dual-payback sensitivity and Iryna's bakery resilience live.",
        ),
    ]

    # ------------------------------------------------------------------
    # SKOPJE
    # ------------------------------------------------------------------
    skopje_slides = [
        SlideSpec(
            kicker="IEEE HUMANITARIAN TECHNOLOGIES × UNDP · GENAI FOR GOOD: CITIES EDITION",
            title="Skopje Green Infrastructure AI Assistant",
            subtitle="Internal Staff-Only Green Cadastre, Permit Extraction & Anti-Greenwashing Workspace for PE Parks and Greenery / City of Skopje",
            dark=True,
            body_html=(
                '<div class="hero-pills">'
                '<span class="h-pill">SDG 11.7 · Urban Green Spaces</span>'
                '<span class="h-pill">SDG 15 · Urban Forestry & Cooling</span>'
                '<span class="h-pill">Trilingual: en · mk · sq</span>'
                '<span class="h-pill">Staff-Only v1 · 100% Apache-2.0</span>'
                "</div>"
                + _metric_cards_html([
                    ("#34d399", "Anti-Greenwashing", "Split Registers", "Promised plantings NEVER inflate Official Cadastre counts"),
                    ("#38bdf8", "Privacy & RBAC", "Fail-Closed PII", "Investor names & EMBG scrubbed before storage; 3-role RBAC"),
                    ("#fbbf24", "Metric GIS", "EPSG:32634", "Exact polygon-edge spatial lookup + 3 QGIS GeoJSON layers"),
                    ("#a78bfa", "Phase 3–4 Funding", "Up to $40,000", "Zero-profit budget through Dec 2027 Solution Transfer"),
                ])
            ),
            notes="Open with Skopje's sharpest differentiator: this is a strictly internal staff-only workspace that eliminates permit-to-cadastre lag AND structurally prevents paper-tree greenwashing.",
        ),
        SlideSpec(
            kicker="USE CASE ALIGNMENT (20%) · MUNICIPAL NEED & UNDP OBJECTIVES",
            title="Closing the Permit-to-Cadastre Gap Without Paper-Tree Inflation",
            subtitle="Connecting UNDP Strategic Objectives (Healthy Planet, Effective Governance) to PE Parks & Greenery and City of Skopje GIS workflows",
            body_html=_two_col_cards(
                "Current Municipal Friction (Phase 1 Ground Truth)",
                [
                    "Felling permits arrive in Macedonian & Albanian PDFs or CAD files with ambiguous parcel numbers (e.g., KP 1234/1 exists in both Karpoš 1 and Centar 1) and investor PII/EMBG.",
                    "Counting promised compensatory plantings as active canopy masks real urban tree loss—especially in heat-stressed Čair (+4.2°C, 11.6% canopy) and Centar (+3.9°C, 14.2%).",
                    "Upstream ITU GENIE.AI (41 languages) omits both Macedonian (mk) and Albanian (sq).",
                    "GIS staff need metric EPSG:32634 polygon-edge queries and clean QGIS GeoJSON exports—never raw LLM guesses.",
                ],
                "UNDP Framework & SDG Alignment (Official Slide 7)",
                [
                    "SDG 11.7 & 13.1 (Urban Cooling & Green Equity): ranks 10 Skopje municipalities by UHI delta, canopy deficit, and overdue obligations.",
                    "SDG 15 & 16.6 (Transparent Environmental Governance): mandatory human approval gate + immutable versioned audit ledger.",
                    "Strict v1 Boundary: internal municipal staff portal only (`staff_only`, `public_portal=false`)—protects citizen privacy and permit review integrity.",
                    "Open-Source Interoperability: rejects proprietary .DWG cleanly (HTTP 422), parses ASCII .DXF experimentally, exports RFC 7946 GeoJSON.",
                ],
                "#059669",
                "#0d9488",
            ),
            notes="Highlight why Skopje's anti-greenwashing architecture stands out: felled trees decrement the Official Cadastre immediately on approval, while promised replacements stay quarantined until field inspection.",
        ),
        SlideSpec(
            kicker="WORKING PROTOTYPE · PROVEN & BUILT_SYNTHETIC",
            title="One-Command Launch, 3-Role RBAC & Approved-Only GENIE.AI Chat",
            subtitle="Every safety gate—fail-closed PII, 403/409/422 approval guards, transactional outbox—is proven in running code",
            body_html=(
                _metric_cards_html([
                    ("#059669", "One-Command Boot", "bun run skopje", "Boots OPEA :8103 + BFF :3103 + Vue 3 UI :5103 (auto-opens)"),
                    ("#0284c7", "Default + Local UI", "EN | MK | SQ", "Opens in English (en); one-click Macedonian & Albanian switch"),
                    ("#d97706", "Zero Unreviewed Chat", "review_status_approved", "OKF_skopje_v1 strictly blocks unapproved permits & PII"),
                    ("#6d28d9", "Automated Proof", "13 Pytest + 3 BFF", "Zero lint errors, standalone export verified, Apache-2.0 clean"),
                ])
                + '<div class="tag-strip">'
                '<span class="tag-box t-green"><strong>PROVEN:</strong> Fail-closed PII, (КО, КП) disambiguation, 403/409/422 gates, split registers, EPSG:32634, QGIS exports</span>'
                '<span class="tag-box t-amber"><strong>BUILT_SYNTHETIC:</strong> 10-municipality UHI/biotope & permit fixtures pending Phase 2 City of Skopje GIS layers</span>'
                '<span class="tag-box t-blue"><strong>PHASE4_PILOT:</strong> Live PE Parks & City GIS deployment with field verification KPIs</span>'
                "</div>"
            ),
            notes="Stress that our OKF chat layer enforces `review_status_approved` at the BFF and OPEA layers—no draft permit or unredacted investor name can ever enter chat.",
        ),
        SlideSpec(
            kicker="TECHNICAL APPROACH (35%) · SOVEREIGN GENIE.AI + OPEA",
            title="Wire-Compatible GENIE.AI Overlay with mk/sq Patch & Transactional Outbox",
            subtitle="Strictly internal staff portal uniting approved-only RAG chat, permit review queues, and metric GIS",
            body_html=_svg_slide_body(
                skopje_svgs["architecture-genie-dag.svg"],
                "Transactional outbox guarantees SQLite Cadastre commits stay synchronized with OKF_skopje_v1 chat indexing with retry reconciliation.",
            ),
            notes="Walk through the 3 Keycloak roles (cadastre_reviewer, cadastre_approver, gis_planner) and the transactional outbox that keeps chat strictly synced to approved records.",
        ),
        SlideSpec(
            kicker="RESPONSIBLE AI & GOVERNANCE · ANTI-GREENWASHING STATE MACHINE",
            title="Structurally Impossible to Inflate Canopy with Unplanted Promises",
            subtitle="Fail-closed PII redaction before storage, mandatory human approval gates, and physically separated Obligations Register",
            body_html=_svg_slide_body(
                skopje_svgs["anti-greenwashing-workflow.svg"],
                "Partial verification supported: verifying 3 of 6 required trees adds 3 to Official Cadastre while keeping 3 flagged as overdue.",
            ),
            notes="Walk the split commit arrow: this single diagram answers every governance question a municipal environmental judge will ask.",
        ),
        SlideSpec(
            kicker="LIVE ENGINE EVIDENCE · 10-MUNICIPALITY CUMULATIVE IMPACT",
            title="Targeting Planting Where Heat Stress & Canopy Deficit Converge",
            subtitle="Čair (+4.2°C, 11.6% canopy, 8 overdue) and Centar (+3.9°C, 14.2%, 5 overdue) rank top priority across all 10 municipalities",
            body_html=_svg_slide_body(
                skopje_svgs["uhi-priority-ranking-chart.svg"],
                "Live computed output from /api/domain/skopje/analytics/cumulative-impact (exportable directly to QGIS as Layer 3 GeoJSON).",
            ),
            notes="Point out the stark equity gradient: Čair has +4.2°C heat island and just 11.6% canopy plus 8 overdue replacement trees, vs. Saraj at +1.6°C and 36.4% canopy.",
        ),
        SlideSpec(
            kicker="GEOSPATIAL & BOTANICAL PRECISION · DETERMINISTIC ENGINE",
            title="Exact Metric Projection (EPSG:32634), Dendrometry & Open CAD Hygiene",
            subtitle="Zero coordinate guesswork, canonical binomial taxonomy across mk/sq/en, and clean 3-layer QGIS GeoJSON export",
            body_html=_svg_slide_body(
                skopje_svgs["spatial-crs-botany-card.svg"],
                "Circumference-to-DBH (÷ π) prevents 3.14× trunk-diameter errors; proprietary .DWG rejected with HTTP 422 instructing open .DXF/GeoJSON.",
            ),
            notes="Highlight real domain craftsmanship: circumference vs. DBH confusion and missing EPSG:6316 definitions are classic municipal forestry bugs—both are caught deterministically.",
        ),
        SlideSpec(
            kicker="LIVE 3-MINUTE DEMO SCRIPT · VERIFIABLE INTERACTIONS",
            title="Live Walkthrough Choreography for Panel Judges",
            subtitle="Demonstrating fail-closed PII redaction, parcel ambiguity resolution, split-register anti-greenwashing, and QGIS spatial queries",
            body_html=_demo_beats_html(
                "bun run skopje   # Web UI http://127.0.0.1:5103 (EN default | MK | SQ)",
                [
                    ("0:00 – 0:45", "1. Fail-Closed PII & Ambiguity Gate", "Load the Ambiguous Macedonian sample (KP 1234/1 + EMBG): show investor name & EMBG redacted immediately, parcel ambiguity flagged, and approval blocked with HTTP 422."),
                    ("0:45 – 1:35", "2. Human Edit → Split Anti-Greenwashing Commit", "Pick candidate parcel КО Карпош 1, save edit, then click Approve as Approver: Official Cadastre bumps v1 → v2 while 6 planned trees stay excluded in the Obligations Register."),
                    ("1:35 – 2:20", "3. Spatial Map, Approved Chat & QGIS Export", "Open Spatial & Chat tab: click Karpoš 1 on the dark-pine EPSG:32634 map, click Ask GENIE About Site, and download RFC 7946 GeoJSON layers directly."),
                    ("2:20 – 3:00", "4. Partial Verification & 10-Municipality UHI", "Open Obligations & Heat Island tabs: verify overdue counts across all 10 municipalities (Čair +4.2°C top priority) and toggle EN / MK / SQ cleanly."),
                ],
            ),
            notes="This 3-minute script showcases all 4 winning engineering pillars live—no mocked screenshots, real SQLite CAS commits, real GeoJSON downloads.",
        ),
        SlideSpec(
            kicker="IMPACT POTENTIAL (25%) · MEASURABLE PHASE 4 TARGETS",
            title="Accelerating Cadastre Updates While Enforcing Replacement Accountability",
            subtitle="Concrete pilot KPIs evaluated with PE Parks and Greenery and City of Skopje GIS staff in Jul–Dec 2027",
            body_html=_two_col_cards(
                "Target Municipal Pilot Outcomes (PHASE4_PILOT)",
                [
                    "≥ 70% reduction in manual permit-to-cadastre transcription time while keeping 100% human approver sign-off.",
                    "100% visibility of overdue and partially fulfilled replacement planting obligations across all 10 Skopje municipalities.",
                    "Zero investor PII / EMBG leaks into storage or chat, and zero unverified paper trees in Official Green Cadastre counts.",
                    "Seamless QGIS adoption via 3 standardized RFC 7946 GeoJSON layers (Official Cadastre, Obligations, Priority Greening).",
                ],
                "Regional Open-Source Urban Forestry Multiplier",
                [
                    "Upstream GENIE.AI Macedonian (mk) + Albanian (sq) patch immediately unlocks bilingual municipal AI across North Macedonia and the region.",
                    "EPSG:6316 / EPSG:32634 pipeline and split-register anti-greenwashing pattern apply directly to any European municipal tree cadastre.",
                    "Zero proprietary GIS or cloud lock-in guarantees long-term public ownership by PE Parks and City of Skopje.",
                ],
                "#059669",
                "#0d9488",
            ),
            notes="Connect every operational KPI directly to what PE Parks & Greenery and City GIS planners care about on Monday morning.",
        ),
        SlideSpec(
            kicker="DELIVERY PLAN & ZERO-PROFIT BUDGET · OFFICIAL SLIDE 15",
            title="Aligned to IEEE HT × UNDP Phases Through Dec 2027 Handover",
            subtitle="Phase 2 Sprint (Feb–Mar), Phase 3 Prototype ($10K, Apr–Jul), and 6-Month Phase 4 Pilot & Transfer ($30K, Jul–Dec 2027)",
            body_html=_svg_slide_body(
                skopje_svgs["roadmap-budget-chart.svg"],
                "Zero-profit direct cost allocation: $1,400/mo × 6 months sovereign GPU ($8,400) + $3,000 failover/GIS mirror = $11,400 Phase 4 hosting.",
            ),
            notes="Call out the 6-month Phase 4 pilot window (July–December 2027) and full QGIS + Keycloak handover budget.",
        ),
        SlideSpec(
            kicker="TEAM CAPABILITY (20%) & VERIFICATION PROOF",
            title="Verified Engineering Discipline & Portal-Ready Team Structure",
            subtitle="Automated verification suite proves fail-closed PII, RBAC gates, anti-greenwashing math, and standalone isolation",
            body_html=_two_col_cards(
                "Automated Quality & License Gates (PROVEN)",
                [
                    "13 Skopje pytest tests + 11 overlay tests + Bun BFF contract tests + oxlint + bun check + Vite build all green.",
                    "Automated submission audit enforces staff_only v1, review_status_approved chat label, zero commercial vendors, zero PII.",
                    "Automated license notice verification proves 100% OSI-permissive dependencies (Apache-2.0, MIT, BSD-3-Clause).",
                    "Standalone single-city export ships locked uv.lock + bun.lock passing CI frozen installs cleanly.",
                ],
                "Team Roles & Municipal Readiness (Complete in IEEE Portal)",
                [
                    "[FILL_IN: Lead AI & Systems Architect — GENIE.AI/OPEA, FastAPI, sovereign GPU & Keycloak 3-role RBAC]",
                    "[FILL_IN: Geospatial & Urban Forestry Data Lead — pyproj/QGIS, DXF/GeoJSON pipelines & mk/sq QA]",
                    "[FILL_IN: Optional Local Forestry/GIS Advisor — PE Parks & Greenery / City of Skopje liaison]",
                    "Phase 1 Zindi Technical Assessment gate prepared with <=3.0B compliant reproducible pipeline.",
                ],
                "#047857",
                "#0284c7",
            ),
            notes="Remind the team to fill the 2+ member real bios inside the IEEE Funding Portal form (worth 20% of total score).",
        ),
        SlideSpec(
            kicker="SOLUTION TRANSFER COMMITMENT · DECEMBER 2027",
            title="Honest Canopy Accounting, Sovereign GIS — Ready for Phase 2 Sprint",
            subtitle="Built for PE Parks and Greenery and City of Skopje staff ownership from day one",
            dark=True,
            body_html=(
                _metric_cards_html([
                    ("#34d399", "Run Live Today", "bun run skopje", "Full stack boots locally in seconds with auto-open UI"),
                    ("#38bdf8", "Zero Greenwashing", "Split Registers", "Promised trees stay excluded until field-verified"),
                    ("#fbbf24", "Privacy & Access", "Staff-Only v1", "Fail-closed PII redaction + 3-role Keycloak RBAC"),
                    ("#a78bfa", "Handover Target", "31 Dec 2027", "Complete Apache-2.0 stack, QGIS connector & staff handover"),
                ])
            ),
            notes="Close strong: invite judges to test the ambiguous permit extraction, watch the split commit into Obligations vs. Official Cadastre, and download the live QGIS GeoJSON layers.",
        ),
    ]

    return {
        "pristina": CityDeckConfig(
            city_id="pristina",
            display_name="Pristina, Kosovo¹",
            short_title="Pristina¹ Transit Route Planning AI Assistant",
            tagline="Preparatory Evidence-Grounded Transit Intelligence (GENIE.AI + OPEA)",
            accent_hex="#0284c7",
            hero_from="#0b1f4d",
            hero_to="#173b82",
            sdg_badges=["SDG 11.2", "SDG 16.6"],
            footer_text=UNSCR_1244,
            slides=pristina_slides,
        ),
        "rivne": CityDeckConfig(
            city_id="rivne",
            display_name="Rivne, Ukraine",
            short_title="Rivne Energy Advisory AI Assistant",
            tagline="DBN V.2.6-31:2021 Modernization, Dual Payback & Outage Resilience (GENIE.AI + OPEA)",
            accent_hex="#0f766e",
            hero_from="#0f2942",
            hero_to="#164e63",
            sdg_badges=["SDG 7.3", "SDG 13.1"],
            footer_text="Rivne Energy Efficiency Office & Office for Decarbonisation · Preliminary indicative estimate only · Apache-2.0",
            slides=rivne_slides,
        ),
        "skopje": CityDeckConfig(
            city_id="skopje",
            display_name="Skopje, North Macedonia",
            short_title="Skopje Green Infrastructure AI Assistant",
            tagline="Staff-Only Green Cadastre, Permit Extraction & Anti-Greenwashing Workspace (GENIE.AI + OPEA)",
            accent_hex="#047857",
            hero_from="#063b2c",
            hero_to="#0d5c46",
            sdg_badges=["SDG 11.7", "SDG 15"],
            footer_text="PE Parks and Greenery / City of Skopje · Internal municipal staff portal only in v1 (no public app) · Apache-2.0",
            slides=skopje_slides,
        ),
    }


def render_html_deck(cfg: CityDeckConfig) -> str:
    """Render a self-contained 12-slide 16:9 interactive HTML deck with notes drawer, overview grid & print CSS."""
    total = len(cfg.slides)
    slides_html: list[str] = []
    overview_items: list[str] = []

    for idx, sl in enumerate(cfg.slides, start=1):
        dark_cls = " slide-dark" if sl.dark else ""
        active_cls = " active" if idx == 1 else ""
        slides_html.append(
            f'''<section class="slide{dark_cls}{active_cls}" data-index="{idx}" data-notes="{escape(sl.notes, quote=True)}" aria-label="Slide {idx}: {escape(sl.title, quote=True)}">
  <div class="slide-accent"></div>
  <header class="slide-head">
    <div class="slide-kicker">{escape(sl.kicker)}</div>
    <h1 class="slide-title">{escape(sl.title)}</h1>
    <p class="slide-subtitle">{escape(sl.subtitle)}</p>
  </header>
  <div class="slide-body">{sl.body_html}</div>
  <footer class="slide-foot">
    <span>{escape(cfg.footer_text)}</span>
    <span class="slide-num">{idx:02d} / {total:02d}</span>
  </footer>
</section>'''
        )
        overview_items.append(
            f'<button type="button" class="ov-card" data-jump="{idx}">'
            f'<span class="ov-num">{idx:02d}</span>'
            f'<strong>{escape(sl.title)}</strong>'
            f'<span class="ov-kicker">{escape(sl.kicker)}</span>'
            f"</button>"
        )

    return f'''<!doctype html>
<!-- SPDX-License-Identifier: Apache-2.0 -->
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{escape(cfg.short_title)} — Pitch Presentation (12 Slides)</title>
<style>
  :root {{
    --hero-from: {cfg.hero_from};
    --hero-to: {cfg.hero_to};
    --accent: {cfg.accent_hex};
    --bg: #0f172a;
    --slide-bg: #f8fafc;
    --surface: #ffffff;
    --ink: #0f172a;
    --ink-mid: #334155;
    --muted: #64748b;
    --border: #e2e8f0;
    --font: "Inter", "Roboto", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    --mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: var(--font);
    -webkit-font-smoothing: antialiased;
  }}
  .deck-viewport {{
    min-height: 700px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 18px 20px 76px;
  }}
  .slide {{
    display: none;
    position: relative;
    width: min(1200px, calc(100vw - 40px));
    aspect-ratio: 16 / 9;
    background: var(--slide-bg);
    border-radius: 18px;
    overflow: hidden;
    box-shadow: 0 24px 64px rgba(2, 6, 23, 0.55);
    padding: 36px 46px 26px;
    flex-direction: column;
    justify-content: space-between;
    animation: slideIn 0.24s ease both;
  }}
  .slide.active {{ display: flex; }}
  .slide-dark {{
    background: linear-gradient(135deg, var(--hero-from) 0%, var(--hero-to) 100%);
    color: #f8fafc;
  }}
  .slide-accent {{
    position: absolute;
    inset: 0 0 auto 0;
    height: 6px;
    background: linear-gradient(90deg, #6d28d9 0%, var(--accent) 55%, #0d9488 100%);
  }}
  @keyframes slideIn {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  .slide-head {{ margin-bottom: 14px; }}
  .slide-kicker {{
    font-size: 11.5px;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 6px;
  }}
  .slide-dark .slide-kicker {{ color: #7dd3fc; }}
  .slide-title {{
    margin: 0;
    font-size: clamp(22px, 2.35vw, 32px);
    font-weight: 800;
    letter-spacing: -0.02em;
    line-height: 1.15;
    color: #0b1f4d;
  }}
  .slide-dark .slide-title {{ color: #ffffff; font-size: clamp(26px, 2.8vw, 38px); }}
  .slide-subtitle {{
    margin: 6px 0 0;
    font-size: clamp(12.5px, 1.18vw, 15.5px);
    color: var(--muted);
    max-width: 92ch;
  }}
  .slide-dark .slide-subtitle {{ color: #cbd5e1; }}
  .slide-body {{
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 14px;
    min-height: 0;
  }}
  .slide-foot {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    padding-top: 10px;
    border-top: 1px solid var(--border);
    font-size: 11px;
    color: var(--muted);
  }}
  .slide-dark .slide-foot {{
    border-top-color: rgba(255, 255, 255, 0.16);
    color: #cbd5e1;
  }}
  .slide-num {{ font-family: var(--mono); font-weight: 700; flex: 0 0 auto; }}
  .hero-pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 6px; }}
  .h-pill {{
    background: rgba(255, 255, 255, 0.13);
    border: 1px solid rgba(255, 255, 255, 0.24);
    color: #f8fafc;
    border-radius: 999px;
    padding: 5px 14px;
    font-size: 12px;
    font-weight: 700;
  }}
  .metric-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
  }}
  .metric-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-top: 4px solid var(--accent);
    border-radius: 12px;
    padding: 15px 16px;
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
  }}
  .slide-dark .metric-card {{
    background: rgba(255, 255, 255, 0.09);
    border-color: rgba(255, 255, 255, 0.16);
    border-top: 4px solid var(--accent);
    color: #ffffff;
  }}
  .m-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
  .slide-dark .m-label {{ color: #bae6fd; }}
  .m-val {{ font-size: 20px; font-weight: 800; margin: 5px 0 4px; color: var(--ink); }}
  .slide-dark .m-val {{ color: #ffffff; }}
  .m-sub {{ font-size: 11.8px; line-height: 1.4; color: var(--ink-mid); }}
  .slide-dark .m-sub {{ color: #e2e8f0; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .info-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-top: 4px solid var(--accent);
    border-radius: 14px;
    padding: 18px 20px;
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
  }}
  .info-card h3 {{ margin: 0 0 10px; font-size: 15.5px; font-weight: 800; color: #0b1f4d; }}
  .info-card ul {{ margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 8px; }}
  .info-card li {{ font-size: 13px; line-height: 1.46; color: var(--ink-mid); }}
  .tag-strip {{ display: flex; flex-direction: column; gap: 7px; }}
  .tag-box {{
    padding: 8px 13px;
    border-radius: 9px;
    font-size: 12.2px;
    border: 1px solid var(--border);
  }}
  .t-green {{ background: #dcfce7; color: #166534; border-color: #86efac; }}
  .t-amber {{ background: #fef3c7; color: #92400e; border-color: #fcd34d; }}
  .t-blue {{ background: #e0f2fe; color: #075985; border-color: #7dd3fc; }}
  .svg-stage {{
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .svg-stage svg {{
    width: 100%;
    height: auto;
    max-height: 445px;
    display: block;
  }}
  .stage-caption {{
    margin: 0;
    text-align: center;
    font-size: 11.8px;
    color: var(--muted);
  }}
  .cmd-bar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    background: #0f172a;
    color: #38bdf8;
    border-radius: 10px;
    padding: 10px 16px;
    font-family: var(--mono);
    font-size: 13px;
  }}
  .cmd-hint {{ font-family: var(--font); font-size: 12px; color: #cbd5e1; }}
  .beat-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 13px; }}
  .beat-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 4px solid var(--accent);
    border-radius: 12px;
    padding: 13px 16px;
  }}
  .beat-time {{
    display: inline-block;
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 700;
    background: #e0f2fe;
    color: #075985;
    border-radius: 999px;
    padding: 2px 9px;
    margin-bottom: 5px;
  }}
  .beat-card h4 {{ margin: 0 0 4px; font-size: 14px; color: #0b1f4d; }}
  .beat-card p {{ margin: 0; font-size: 12.2px; line-height: 1.44; color: var(--ink-mid); }}
  .closing-foot {{ margin: 4px 0 0; font-size: 11.5px; color: #cbd5e1; text-align: center; }}

  /* Floating Controls Bar */
  .controls {{
    position: fixed;
    bottom: 14px;
    left: 50%;
    transform: translateX(-50%);
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(15, 23, 42, 0.92);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 999px;
    padding: 7px 14px;
    color: #f8fafc;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
    backdrop-filter: blur(10px);
    z-index: 40;
  }}
  .ctrl-btn {{
    border: 1px solid rgba(255, 255, 255, 0.2);
    background: rgba(255, 255, 255, 0.08);
    color: #f8fafc;
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
    cursor: pointer;
  }}
  .ctrl-btn:hover {{ background: rgba(255, 255, 255, 0.18); }}
  .progress-wrap {{ width: 140px; height: 6px; border-radius: 999px; background: rgba(255, 255, 255, 0.16); overflow: hidden; }}
  .progress-bar {{ height: 100%; background: linear-gradient(90deg, #38bdf8, #34d399); transition: width 0.2s ease; }}
  .ctrl-counter {{ font-family: var(--mono); font-size: 12px; min-width: 52px; text-align: center; }}

  /* Speaker Notes Drawer */
  .notes-drawer {{
    position: fixed;
    bottom: 66px;
    left: 50%;
    transform: translateX(-50%);
    width: min(920px, calc(100vw - 32px));
    background: rgba(15, 23, 42, 0.96);
    color: #e2e8f0;
    border: 1px solid rgba(56, 189, 248, 0.35);
    border-radius: 14px;
    padding: 14px 18px;
    font-size: 13px;
    line-height: 1.5;
    box-shadow: 0 14px 40px rgba(0, 0, 0, 0.55);
    display: none;
    z-index: 45;
  }}
  .notes-drawer.open {{ display: block; }}
  .notes-drawer strong {{ color: #7dd3fc; display: block; margin-bottom: 4px; font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.06em; }}

  /* Overview Modal Grid */
  .overview-modal {{
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 23, 0.92);
    padding: 28px;
    display: none;
    overflow-y: auto;
    z-index: 50;
  }}
  .overview-modal.open {{ display: block; }}
  .ov-grid {{
    max-width: 1120px;
    margin: 16px auto 0;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 12px;
  }}
  .ov-card {{
    text-align: left;
    background: #1e293b;
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 14px;
    color: #f8fafc;
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }}
  .ov-card:hover {{ border-color: #38bdf8; background: #26354d; }}
  .ov-num {{ font-family: var(--mono); font-size: 11px; color: #38bdf8; font-weight: 700; }}
  .ov-kicker {{ font-size: 10px; color: #94a3b8; }}

  @media print {{
    @page {{ size: 13.333in 7.5in; margin: 0; }}
    body {{ background: #ffffff; }}
    .controls, .notes-drawer, .overview-modal {{ display: none !important; }}
    .deck-viewport {{ display: block; padding: 0; }}
    .slide {{
      display: flex !important;
      width: 13.333in;
      height: 7.5in;
      border-radius: 0;
      box-shadow: none;
      page-break-after: always;
      break-after: page;
    }}
  }}
</style>
</head>
<body>
<main class="deck-viewport" id="deck">
{chr(10).join(slides_html)}
</main>

<aside class="notes-drawer" id="notesDrawer" aria-live="polite">
  <strong>Presenter Notes (Press N to hide)</strong>
  <div id="notesBody"></div>
</aside>

<div class="overview-modal" id="overviewModal" role="dialog" aria-label="Slide overview">
  <div style="max-width:1120px;margin:0 auto;display:flex;justify-content:space-between;align-items:center;color:#fff">
    <strong>{escape(cfg.short_title)} — All {total} Slides (Press G or Esc to close)</strong>
    <button type="button" class="ctrl-btn" id="closeOverview">Close</button>
  </div>
  <div class="ov-grid">{"".join(overview_items)}</div>
</div>

<nav class="controls" aria-label="Presentation controls">
  <button type="button" class="ctrl-btn" id="prevBtn" aria-label="Previous slide">← Prev</button>
  <span class="ctrl-counter" id="counter">01 / {total:02d}</span>
  <div class="progress-wrap"><div class="progress-bar" id="progressBar" style="width:{100 / total:.2f}%"></div></div>
  <button type="button" class="ctrl-btn" id="nextBtn" aria-label="Next slide">Next →</button>
  <button type="button" class="ctrl-btn" id="notesBtn" title="Toggle speaker notes (N)">Notes (N)</button>
  <button type="button" class="ctrl-btn" id="gridBtn" title="Slide grid (G)">Grid (G)</button>
  <button type="button" class="ctrl-btn" id="printBtn" title="Print / Save 16:9 PDF">Print PDF</button>
</nav>

<script>
(() => {{
  const slides = Array.from(document.querySelectorAll('.slide'));
  const total = slides.length;
  let current = 0;
  const counter = document.getElementById('counter');
  const progressBar = document.getElementById('progressBar');
  const notesDrawer = document.getElementById('notesDrawer');
  const notesBody = document.getElementById('notesBody');
  const overview = document.getElementById('overviewModal');

  function show(idx) {{
    current = Math.max(0, Math.min(total - 1, idx));
    slides.forEach((s, i) => s.classList.toggle('active', i === current));
    counter.textContent = String(current + 1).padStart(2, '0') + ' / ' + String(total).padStart(2, '0');
    progressBar.style.width = (((current + 1) / total) * 100).toFixed(2) + '%';
    notesBody.textContent = slides[current].dataset.notes || '';
  }}

  document.getElementById('prevBtn').addEventListener('click', () => show(current - 1));
  document.getElementById('nextBtn').addEventListener('click', () => show(current + 1));
  document.getElementById('notesBtn').addEventListener('click', () => notesDrawer.classList.toggle('open'));
  document.getElementById('gridBtn').addEventListener('click', () => overview.classList.toggle('open'));
  document.getElementById('closeOverview').addEventListener('click', () => overview.classList.remove('open'));
  document.getElementById('printBtn').addEventListener('click', () => window.print());
  document.querySelectorAll('.ov-card').forEach((btn) => {{
    btn.addEventListener('click', () => {{
      show(Number(btn.dataset.jump) - 1);
      overview.classList.remove('open');
    }});
  }});

  window.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{ e.preventDefault(); show(current + 1); }}
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{ e.preventDefault(); show(current - 1); }}
    else if (e.key === 'Home') {{ show(0); }}
    else if (e.key === 'End') {{ show(total - 1); }}
    else if (e.key === 'n' || e.key === 'N') {{ notesDrawer.classList.toggle('open'); }}
    else if (e.key === 'g' || e.key === 'G') {{ overview.classList.toggle('open'); }}
    else if (e.key === 'Escape') {{ overview.classList.remove('open'); notesDrawer.classList.remove('open'); }}
  }});
  show(0);
}})();
</script>
</body>
</html>
'''
