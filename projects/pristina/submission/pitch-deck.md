# Pitch deck and 3-minute live demo script: Pristina, Kosovo¹

Presentation assets: **[Interactive 12-Slide 16:9 HTML Deck](presentation.html)** (`←`/`→`, `N` speaker notes, `G` slide overview, Print PDF) · **[Pure-Vector 16:9 PDF Deck](presentation.pdf)** (Apache-2.0 Roboto TTF with Albanian diacritics & Serbian Cyrillic).

Claims tags follow the dossier standard: `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, and `PHASE4_PILOT`.

![Pristina Live Corridor Diagnostics & Stale-GPS Abstention](assets/route-diagnostics-chart.svg)

---

## 10-slide pitch deck

### Slide 1: Title and mission
- **Title:** Pristina, Kosovo¹ Transit Route Planning AI Assistant
- **Subtitle:** Sovereign, trilingual preparatory evidence for municipal mobility planners on GENIE.AI
- **Core promise:** Surface verifiable transit bottlenecks and underserved edge neighborhoods while keeping 100% of operational decisions with human planners.
- **Footnote:** ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 2: The Pristina mobility evidence gap
- Fast suburban growth in Veternik, Mati 2, and Kalabria outpaces legacy bus route reviews.
- Planners like Gent spend review cycles reconciling Trafiku Urban schedules, GPS feeds, IoT traffic digests, and Kuleta Digjitale feedback across Albanian, Serbian, and English.
- Indirect beneficiary: residents like Fatlume in new edge neighborhoods whose long walk to bus stops stays invisible without structured catchment evidence.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 3: Strict preparatory-only boundary (`PROVEN`)
- Staff-only portal (`access_mode: "staff_only"`): no unmoderated public resident chatbot in v1.
- Never recommends, authorizes, or executes route, schedule, or stop changes.
- Multi-layer defence-in-depth: system prompt, Pydantic schema (`extra="forbid"` banning `proposed_action`), and a dual-pass English + Albanian + Serbian (Cyrillic and Latin) pattern-based directive validator.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 4: Built on wire-compatible ITU GENIE.AI + OPEA (`PROVEN` overlay & config; Phase 3 GPU cluster)
- Pinned to upstream GENIE.AI commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`.
- Closed a real upstream gap: upstream GENIE.AI `language-registry.json` has 41 languages and omits Albanian (`sq`) and Serbian (`sr`). Our patch (`0001-add-sq-sr-uk-mk-language-registry.patch`) applies cleanly (`git apply --check`).
- 100% OSI-permissive production target (`docker compose config` verified; live GPU cluster is a Phase 3 milestone): `arangodb:3.11.14`, `ibm-granite/granite-4.1-8b`, `BAAI/bge-large-en-v1.5`, `BAAI/bge-reranker-v2-m3`, `keycloak:26.8.2`, `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0` + `victoriametrics/victoria-traces:v0.9.2`.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 5: Entity-preserving trilingual and dual-script retrieval (`PROVEN`)
- `EntityGlossary` runs before translation: exact token boundaries keep `linja 3` isolated from `3B` and `3C`.
- `Bregu i Diellit`, `Sunčani Breg`, `Сунчани Брег`, and `Suncani Breg` return the exact same top-k municipal document IDs.
- Dual names (`Arbëria` / `Dragodan`) are handled neutrally; bare `Mati` triggers clarification (`Mati 1`, `Mati 2`, `Matiqan`); `Fushë Kosovë` / `Kosovo Polje` injects a separate-municipality scope notice.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 6: Deterministic Route Review Flagging Engine (`PROVEN` / `BUILT_SYNTHETIC`)
- Identical `(snapshot_id, threshold_profile_version, engine_version)` inputs always produce identical flags.
- Editable placeholder thresholds explicitly badged `placeholder_not_municipal_policy` until municipal sign-off in Phase 2 (`PHASE2_DATA`).
- Six flag families: `headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence` (stale GPS >72h never declared clean), `demand_mismatch` (edge cluster >500m with `>= 5` complaints), and `coverage_concern_demand_unknown` (edge cluster >500m with `< 5` privacy-suppressed complaints). Straight-line Haversine stop schematic needs zero GIS layers in MVP.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 7: Immutable revisions, RBAC, and Monday Committee Packets (`PROVEN`)
- Role separation: `mobility_analyst` uses read-only `/flags/preview` and gets HTTP 403 on disposition writes; `mobility_planner` records dispositions with atomic HTTP 409 `FLAG_SUPERSEDED` / `REVISION_CONFLICT` guards in an append-only audit log.
- Re-evaluating thresholds creates immutable flag revisions (`GET /flags/{flag_id}/revisions`) with pinned evidence snapshots and isolates active sign-off per revision so stale dismissals never carry over across threshold changes.
- One-click Markdown and PDF Evidence Briefs plus consolidated Monday Committee Packets (`reportlab` + Apache 2.0 Roboto TTF rendering Albanian diacritics and Serbian Cyrillic cleanly).
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 8: Responsible AI, privacy, and MVP honesty (`PROVEN` / `PHASE2_DATA`)
- Mapped to all 7 official Challenge Ethics Resources (IEEE AIS Standards, OECD, UNESCO, NIST AI RMF, People Centered AI Playbook, AI & Bias, AAAS Decision Tree) as reference frameworks.
- Unified `k >= 5` small-count suppression across Feedback Dashboard, route complaint totals, snapshot diffs, and edge flags, with an explicit digital-divide caveat and `synthetic_demo_only_requires_municipal_export_and_dpia` social-media badge.
- Optional cross-department permitting retrieval is an off-by-default chat scope toggle respecting initial MVP budget exclusions.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 9: Phase 2 -> Phase 3 ($10K) -> Phase 4 ($30K) roadmap (`PHASE2_DATA` / `PHASE4_PILOT`)
- Phase 2 Sprint: replace synthetic fixtures with real Trafiku Urban / Prishtina Smart City schemas, ratify policy thresholds, complete municipal DPIA.
- Phase 3 ($10,000 non-profit grant): deploy containerized vLLM + ArangoDB 3.11 + Keycloak 26.8.2 stack and run trilingual planner acceptance tests.
- Phase 4 (up to $30,000 through 31 December 2027): supervised Mobility Department pilot measuring real review effort, citation accuracy, and edge-neighborhood field checks against pre-pilot baselines.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 10: Team readiness and open-source handover
- `[FILL_IN: 2 to 4 team members and core roles, without personal emails or PII in repository copy]`
- Running code today: **24 standalone pytest tests** (13 Pristina domain + 11 shared GENIE.AI overlay) + **3 Bun BFF contract tests**, built Vue 3 SPA, every file/font/container/default model under Apache 2.0, MIT, or BSD-3-Clause (`PROVEN`).
- Live demonstration ready now via one command (`bun run pristina`, auto-opening `http://127.0.0.1:5101`, or `--no-open`) on ports `8101` (OPEA), `3101` (BFF), and `5101` (Vue 3 staff portal, English default with `SQ` & `SR` pills).
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

---

## 3-minute live demo script

Pre-demo startup (one command from repository root; sets `GENIE_AUTH_MODE=dev` and automatically opens `http://127.0.0.1:5101` once ready; pass `--no-open` to skip opening the browser):

```bash
bun run pristina
```

> **Zero-GPU local demo note:** In local zero-GPU mode, chat responses transparently badge `Mode: local-grounded` and `Translation: offline_passthrough` so judges see exact retrieval citations, entity resolution, and deterministic guardrails without GPU hosting; live vLLM (`ibm-granite/granite-4.1-8b`) activates in Phase 3.

1. **0:00 - 0:25 | Staff-only posture, trilingual parity, and preparatory banner**
   - `bun run pristina` automatically opens `http://127.0.0.1:5101` in English (`en`, default). Point out the `Municipal Staff Only` and `BUILT_SYNTHETIC` badges, live KPI strip, persistent preparatory-only banner, and UNSCR 1244 (1999) footer.
   - Click the header language pills across **EN**, **SQ** (Shqip), and **SR** (Српски), noting that chat labels and buttons localize completely.

2. **0:25 - 1:10 | Tab 1 (Evidence Chat): collision safety, script parity, and scope guardrails**
   - Keep the optional `permitting` toggle **OFF** (showing MVP transit-only scope).
   - Submit `linja 3` -> show all returned source chips belong exclusively to Line 3 (zero `3B`/`3C` leakage), with `Mode: local-grounded`. Click a source chip to open the Source Evidence Drawer showing both English SSOT and Albanian/Serbian original text.
   - Submit `Сунчани Брег` (or `Bus coverage in Mati` / `Fushë Kosovë`) -> show identical document retrieval to `Bregu i Diellit`, the bare-`Mati` clarification prompt (`Mati 1`, `Mati 2`, `Matiqan`), and the neighboring-municipality scope notice.

3. **1:10 - 2:20 | Tab 3 (Zero-Border Corridor Schematic & Monday Committee Packet) + Tab 2 (Immutable Flag Revisions & RBAC)**
   - Open **Route Profiles** -> show the **zero-border walking-catchment SVG schematic** (adjust the catchment slider; switch to `sr` to show Serbian Cyrillic neighborhood labels like `Сунчани Брег` with zero borders drawn). Select **Line 4** -> show stale GPS (100h, 18% coverage) marked `Insufficient Evidence`, never "clean". Select **Line 3** -> click **Committee Packet PDF** to download a complete Monday Committee Packet with ordered stop table and period-over-period snapshot delta.
   - Open **Route Review Flags** -> show `placeholder_not_municipal_policy` editable thresholds and click **Run Deterministic Evaluation**. Highlight the explicit **Preparatory flag only (no proposed route action)** badge on `demand_mismatch` (**Veternik South Residential Extension**) and `insufficient_evidence` (**Line 4**).
   - Switch role dropdown to **Mobility Analyst (Read-only)** -> click Evaluate to show non-persisting `/flags/preview` (with persisted-only controls disabled). Switch back to **Mobility Planner (Gent)** -> save `scheduled_for_review`, re-evaluate under a new threshold, and open **Revision history** to prove the earlier revision and its pinned PDF brief remain reproducible while active sign-off resets for the new revision.

4. **2:20 - 3:00 | Tab 4 (Optional Resident Feedback Dashboard) and close**
   - Open **Resident Feedback (Optional)** -> highlight `k >= 5` suppressed cells (`<5 (suppressed)`), the digital-divide underreporting caveat, and the red `synthetic_demo_only_requires_municipal_export_and_dpia` badge on social-media sentiment.
   - Close by restating readiness for Phase 2 municipal data onboarding and Phase 4 piloting through 31 December 2027.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
