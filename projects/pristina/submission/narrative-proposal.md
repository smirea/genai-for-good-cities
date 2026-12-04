# Narrative proposal: Pristina, Kosovo¹ Transit Route Planning AI Assistant

This proposal covers the four official IEEE Funding Portal evaluation sections and weights: Use Case Alignment (20%), Impact Potential (25%), Team Capability (20%), and Technical Approach (35%).

## Claims honesty legend

Every statement in this dossier carries one of four verification tags:

- `PROVEN`: backed by code, automated tests, or build artifacts verified in this repository.
- `BUILT_SYNTHETIC`: implemented and executable on synthetic municipal fixtures pending live municipal data onboarding.
- `PHASE2_DATA`: requires Municipality of Pristina sprint data, Trafiku Urban feeds, policy thresholds, or staff review during Phase 2.
- `PHASE4_PILOT`: operational outcomes measured only during the Phase 4 municipal pilot through 31 December 2027.

---

## 1. Use case alignment (20%)

### The operational problem in Pristina

Pristina has experienced rapid suburban housing growth in edge neighborhoods including Veternik, Mati 2, and Kalabria, while Trafiku Urban bus corridors and schedules remain anchored to legacy urban boundaries. Municipal mobility planners like Gent must reconcile fragmented bus timetables, vehicle GPS telemetry, Prishtina Smart City IoT traffic feeds, and resident reports from municipal portals such as Kuleta Digjitale before preparing corridor review packages for internal committees.

Today that preparatory work requires manual cross-referencing across incompatible files and Albanian, Serbian, and English records. Two failure modes follow. First, planners spend scarce review cycles assembling baseline evidence for established corridors while peripheral neighborhoods with growing demand wait for visibility. Second, when GPS telemetry goes stale or drops coverage on a route, simple summary spreadsheets risk treating missing data as normal service.

### Why this solution fits the Pristina use case

Our system is a staff-only preparatory evidence assistant (`access_mode: "staff_only"` in `projects/pristina/city.manifest.json`, `PROVEN`) built for Mobility Department planners (`mobility_planner`) and read-only analysts (`mobility_analyst`). Residents like Fatlume are indirect beneficiaries whose underserved neighborhoods become systematically visible to planners through reproducible evidence, without exposing an unmoderated public chatbot or making autonomous service promises.

Every MVP feature maps directly to the Pristina use case requirements:

1. **Grounded multilingual evidence retrieval (`PROVEN` / `BUILT_SYNTHETIC`):** Natural-language chat in Albanian (`sq`), Serbian (`sr`, both Cyrillic and Latin), and English (`en`) backed by GENIE.AI hybrid retrieval, cross-encoder reranking, abstention enforcement, and clickable source inspection showing both English single-source-of-truth text and original-language excerpts.
2. **Deterministic Route Review Flagging (`PROVEN` / `BUILT_SYNTHETIC`):** Evaluates versioned, planner-editable placeholder thresholds (`placeholder_not_municipal_policy`) to surface candidate review items across five structured flag families: `headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence` (stale or sparse GPS), and `demand_mismatch` (edge neighborhoods with high complaint clusters whose nearest Pristina bus stop lies outside a configurable walking catchment computed with `haversine_m` on stop coordinates).
3. **Human-in-the-loop governance and Evidence Briefs (`PROVEN` / `BUILT_SYNTHETIC`):** Every flag object forbids any `proposed_action` field at the Pydantic schema level (`extra="forbid"`). Only `mobility_planner` staff can record dispositions (`acknowledged`, `scheduled_for_review`, `needs_field_check`, `dismissed`) in an append-only audit log (`mobility_analyst` receives HTTP 403). Staff export frozen Markdown or PDF Route Review Evidence Briefs ready for committee packets.
4. **Explicit MVP boundary discipline (`PROVEN`):** Full municipal GIS polygon layers, unstructured urban planning archives, and automatic passenger-counting hardware stay outside initial MVP scope and budget. Optional cross-department permitting retrieval is implemented strictly as an off-by-default chat scope toggle (`categoryLabels: ["permitting"]`), and the optional Resident Feedback Dashboard enforces `k >= 5` small-count suppression with an explicit digital-divide caveat.

---

## 2. Impact potential (25%)

### Direct value for municipal staff and indirect benefit for underserved residents

The assistant addresses a specific governance bottleneck: turning dispersed transit records into auditable, bilingual-neutral preparatory briefs without surrendering municipal judgment to opaque automation.

- **Faster, reproducible review preparation (`PHASE4_PILOT`):** During Phase 4 piloting with the Pristina Mobility Department, we will measure baseline versus pilot hours spent assembling route review briefs, citation verification rates by planners, and the share of committee reviews backed by deterministic snapshot IDs. We intentionally report zero fabricated time-savings percentages before pilot measurement.
- **Visibility for fast-growing edge neighborhoods (`BUILT_SYNTHETIC`, validated in `PHASE2_DATA` and `PHASE4_PILOT`):** By computing stop-to-cluster walking distance from stop coordinates alone via `haversine_m`, the `demand_mismatch` detector surfaces underserved peripheral clusters such as Veternik South, Mati 2 East, and Kalabria Southwest without waiting for expensive GIS layer integration.
- **Protection against silent data blind spots (`PROVEN`):** Stale GPS telemetry (>72 hours or <50% coverage) always yields `data_status: "insufficient_evidence"` and raises an `insufficient_evidence` flag rather than declaring a route clean.
- **Linguistic equity and municipal sovereignty (`PROVEN`):** Albanian (`sq`), Serbian Cyrillic (`sr`), Serbian Latin (`sr`), and English (`en`) queries over the same neighborhood (`Bregu i Diellit`, `Sunčani Breg`, `Сунчани Брег`, `Suncani Breg`) resolve through `EntityGlossary` to the exact same top-k document IDs. Dual neighborhood names such as `Arbëria` / `Dragodan` are treated neutrally, and queries referencing neighboring municipality `Fushë Kosovë` / `Kosovo Polje` automatically append a jurisdictional scope notice.
- **Open-source reuse across cities (`PROVEN`):** All code, fonts, containers, and default models use OSI-permissive non-copyleft licenses (Apache 2.0, MIT, BSD-3-Clause), including an upstream-ready GENIE.AI `language_registry.json` extension adding Albanian (`sq`) and Serbian (`sr`) support for any municipality adopting GENIE.AI.

---

## 3. Team capability (20%)

> **Official Rules Section 16(B) compliance:** Team member identities, legal names, and contact emails are submitted exclusively in the IEEE Funding Portal registration form and are omitted from this repository. Complete the bracketed fields below inside the portal submission form before uploading.

- **Team size and eligibility:** `[FILL_IN: 2 to 4 individuals, all age 18+, non-OFAC-sanctioned jurisdictions, informal team with no corporate entity applicant per Official Rules Section 8]`
- **Team Lead / Systems & GENIE.AI Architect:** `[FILL_IN: role summary, relevant municipal AI or open-source infrastructure experience, portfolio URL]`
- **Backend / Transit Telemetry & Evaluation Engineer:** `[FILL_IN: role summary, Python/FastAPI/GIS/data pipeline experience]`
- **Frontend / Multilingual Accessibility & UX Engineer:** `[FILL_IN: role summary, Vue 3, WCAG 2.1 AA, Albanian/Serbian/English localization experience]`
- **Urban Mobility & Responsible AI Advisor (optional 4th member):** `[FILL_IN: role summary, transit planning, DPIA, and stakeholder facilitation experience]`
- **Readiness to collaborate with Municipality of Pristina:** Our codebase already isolates all municipal policy thresholds (`placeholder_not_municipal_policy`), synthetic data fixtures (`projects/pristina/backend/seed.py`), and Keycloak realm roles (`infra/keycloak/realm-cities-template.json`) so Phase 2 Sprint workshops with Pristina Mobility Department staff can replace synthetic fixtures with real municipal schemas without rewriting core pipelines (`PROVEN` architecture, `PHASE2_DATA` onboarding).
- **Standalone repository link for portal submission:** `[FILL_IN: URL of single-city Apache 2.0 repository exported via bun scripts/export-city.ts pristina]`

---

## 4. Technical approach (35%)

### GENIE.AI and OPEA architecture

The implementation builds directly on the pinned ITU/UNICC GENIE.AI commit (`0908ca9cba375af3abb3bc7c796a6dbad463bf92`) and its OPEA microservice DAG (`packages/genie-overlay`, `packages/genie-bff`, `packages/genie-ui`, `infra/genie-ai/docker-compose.override.yaml`, `PROVEN`):

- **Upstream language-registry gap closed (`PROVEN`):** Upstream GENIE.AI defines 41 languages and omits Albanian (`sq`) and Serbian (`sr`). Our overlay ships a patched `packages/genie-overlay/genie_overlay/data/language_registry.json` adding `sq` (`als_Latn` / `Albanian`) and `sr` (`srp_Cyrl` / `Serbian`) across all translation profiles, with an Apache 2.0 default inference and translation route (`ibm-granite/granite-4.1-8b` on vLLM) to avoid non-commercial model terms.
- **Entity-preserving English single source of truth (`PROVEN`):** `EntityGlossary` (`packages/genie-overlay/genie_overlay/entity_glossary.py` and `projects/pristina/backend/domain.py`) runs deterministically before query translation. It folds diacritics (`ë` to `e`, `ç` to `c`, `č`/`ć` to `c`, `š` to `s`, `ž` to `z`, `đ` to `dj`), transliterates Cyrillic to Latin, enforces exact token boundaries (preventing `linja 3` from colliding with `3B` or `3C`), flags ambiguous bare `Mati`, and injects scope notices for `Fushë Kosovë` / `Kosovo Polje`.
- **Dual-pass operational-directive guardrail (`PROVEN`):** Pass 1 (`enforce_preparatory_only_en`) inspects English SSOT responses before translation; Pass 2 (`enforce_preparatory_only_localized`) inspects localized Albanian and Serbian (Cyrillic and Latin) output after translation. Any operational directive such as rerouting a line, adding a route, canceling a stop, or changing frequency is neutralized into preparatory evidence framing.
- **Deterministic domain API (`PROVEN` / `BUILT_SYNTHETIC`):** Natural-language evidence questions run through GENIE.AI `/api/chat` (`POST /v1/chatqna`). Deterministic route profiles, flag evaluation, RBAC dispositions, Markdown/PDF brief exports, and `k >= 5` suppressed feedback summaries run through typed endpoints under `/api/domain/pristina/*`.
- **Sovereign OSI-permissive production target (`PROVEN` compose specification, `PHASE2_DATA` / `PHASE4_PILOT` deployment):** `infra/genie-ai/docker-compose.override.yaml` pins ArangoDB `3.11.14` (final Apache 2.0 Community release), `ibm-granite/granite-4.1-8b` (Apache 2.0), `BAAI/bge-large-en-v1.5` (MIT), `BAAI/bge-reranker-v2-m3` (Apache 2.0), Keycloak `26.1` (Apache 2.0), and VictoriaMetrics plus VictoriaTraces (Apache 2.0) with W3C `traceparent` propagation. PDF briefs use BSD-3-Clause `reportlab` and bundled Apache 2.0 Roboto TTF fonts with full Albanian and Serbian Cyrillic glyph coverage.
- **Zero-GPU local verification mode (`PROVEN`):** Local development and CI run on SQLite FTS5 BM25 + dense vector + graph hybrid retrieval with calibrated reranking and offline grounded synthesis, verified by 10 in-process pytest invariant checks and a live OPEA + BFF HTTP smoke suite.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
