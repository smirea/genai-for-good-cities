# Narrative Proposal: Rivne, Ukraine, Energy Advisory AI Assistant

**Use Case:** Rivne, Ukraine, Energy Advisory AI Assistant (Rivne Energy Efficiency Office and Office for Decarbonisation)
**Submission Track:** IEEE HT x UNDP GenAI for Good Challenge: Cities Edition
**License:** Apache License 2.0 (code, overlay configuration, and synthetic reference fixtures)

## Claims honesty ledger

Every claim in this proposal carries one of four verification tags:

- `PROVEN`: Verified directly by executing code, automated tests, or live HTTP checks in this repository.
- `BUILT_SYNTHETIC`: Implemented and running on clearly labelled synthetic municipal fixtures and draft reference tables (`draft_pending_energy_efficiency_office_validation`).
- `PHASE2_DATA`: Depends on municipal datasets, active grant caps, or expert table sign-off during the Phase 2 Co-Design Sprint with Rivne.
- `PHASE4_PILOT`: Real-world outcome metric that can be measured only during live city piloting through 31 December 2027.

---

## 1. Use case alignment (20%)

### The operational problem in Rivne

Rivne faces two converging pressures on its residential, small-business, and municipal building stock: aging Soviet-era multi-apartment buildings with high heat losses, and wartime power outages that force small businesses to run expensive fuel generators while households manage shortened or disrupted heating seasons. Advisors at the Rivne Energy Efficiency Office and Office for Decarbonisation field repetitive early-stage questions from homeowners association (`OSBB` / `ОСББ`) chairs, housing cooperatives (`ZhBK` / `ЖБК`), and small business owners who arrive with incomplete utility bills, unclear expectations about payback under subsidized residential heat tariffs, and confusion about Ukrainian state building standards (`DBN V.2.6-31:2021`, `DSTU 9190:2022` energy-performance methodology) and Energy Efficiency Fund (`Energodim`) eligibility.

### How our solution fits Rivne's three primary personas

1. **Andriy (52, chair of an `OSBB` in a 1978 9-storey panel block).** Andriy needs a low-friction way to structure building facts before visiting the municipal office, without creating a government login account. In our prototype (`BUILT_SYNTHETIC`, `PROVEN`), he completes a bilingual (`uk`/`en`) Guided Building Profile (or pastes a plain Ukrainian description into our deterministic free-text intake parser) backed by a server-issued capability token (`X-Capability-Token`). He sees missing-data warnings, inspects transparent `DBN V.2.6-31:2021` Zone I heat-balance deltas across Package A (building-owned `ІТП` plus common windows, automatically omitting `ІТП` when `has_building_itp=true`), Package B (deep envelope plus `ІТП`), and Phased Resilience, tests grant sensitivity (`0%` to `70%`), and downloads a Cyrillic PDF report ready for an HOA general assembly or municipal consultation.
2. **Iryna (41, small bakery owner running a diesel generator during blackouts).** Iryna wants to compare premises insulation, hybrid solar PV plus LFP battery backup, and a grid-charged battery buffer against monthly diesel burn (`2.8 kWh/L`). Our SME premises track (`PROVEN`) models premises envelope and critical-load backup sizing in `kW` with outage autonomy hours, while strictly blocking industrial or production process audits (such as commercial oven thermal process optimization) with HTTP 422 (`OUT_OF_SCOPE_SME_INDUSTRIAL_AUDIT`).
3. **Olena (57, senior advisor with 22 years at the Rivne Energy Efficiency Office).** Olena needs fast preparatory triage that never overrides her professional judgment or fabricates calculations. In Assisted-Use Mode (`PROVEN`), she authenticates with the `energy_advisor` role, inspects applicant profiles without street-address exposure (`optional_address` stripped server-side), and verifies fields by appending `advisor_verified` overlays while keeping original `user_reported` values intact. Scenario comparisons show both owner payback at regulated tariffs and municipal fiscal payback at actual unsubsidized heat production costs, directly supporting municipal co-financing decisions.

### Explicit boundaries respected by design

- **Not a certified energy audit (`PROVEN`).** Every scenario run sets `preliminary_not_an_energy_audit: true`, and every UI screen, Markdown report, and PDF page displays a bilingual notice stating that outputs are preliminary indicative estimates and do not replace a certified energy audit or energy certificate prepared under `DSTU 9190:2022` calculation methodology.
- **Wartime OPSEC and infrastructure scope (`PROVEN`).** Exact street address is optional and excluded from advisor profile reads, listings, and reports. No public or citywide location-linked outage or generator map exists. Measures cover building-owned `ІТП` only; mentions of municipal `ЦТП` trigger an explicit OPSEC and ownership boundary notice.
- **Impartial public advisory (`PROVEN`).** Neither the catalogue, seed corpus, nor UI names or ranks commercial banks, equipment brands, suppliers, or contractors.
- **Ukrainian and English only (`PROVEN`).** `city.manifest.json` restricts `supported_languages` to `["uk", "en"]`. Any request for `ru` returns HTTP 400 at the BFF and OPEA across chat, translation (both source and target), and report endpoints.

### UNDP Strategic Objectives & UN SDG alignment (Official Slide 7)

This solution directly advances the IEEE HT x UNDP GenAI for Good Strategic Framework:
- **UN SDGs:** **SDG 7.3** (doubling the rate of improvement in building energy efficiency via `DBN V.2.6-31:2021` Zone I retrofits cutting heating intensity `149.5 -> 89.3 kWh/m²·yr`, `-40.3%`) and **SDG 13.1** (wartime grid resilience and diesel displacement for local SMEs).
- **UNDP Strategic Objectives & Accelerators:** *Crisis resilience* (OPSEC-safe outage autonomy modeling), *Healthy planet* (`-62.0 t CO₂/yr` on OSBB deep retrofit), and the *Sustainable finance* accelerator (dual Owner + Municipal fiscal payback unlocking `Energodim` co-financing).

![Rivne Dual Owner vs. Municipal Fiscal Payback](assets/dual-payback-chart.svg)

![Rivne DBN V.2.6-31:2021 Heat-Balance Waterfall](assets/dbn-heat-balance-waterfall.svg)

---

## 2. Impact potential (25%)

### Value delivered to residents, SMEs, and the municipality

The assistant replaces ad hoc spreadsheet lookups and unstructured walk-in intake with a structured, auditable pre-consultation package:

- **Transparent uncertainty and hand-checkable thermal math (`PROVEN` formulas / `BUILT_SYNTHETIC` draft geometry & tariffs).** Every calculated metric outputs low, mid, and high bounds rather than a misleading single point estimate, alongside an explicit `heat_balance_breakdown` showing `HDD=3650`, `R0 -> R1`, component kWh savings, and before/after specific heating intensity (`kWh/m2*yr`). Implausibly low baselines (`< 25 kWh/m2*yr`) raise explicit `data_quality_warnings`. When payback exceeds a measure's engineering lifetime, the engine outputs `not recovered within lifetime`.
- **Dual payback clarity for subsidy policy (`BUILT_SYNTHETIC`, `PHASE2_DATA`).** Under Ukraine's regulated residential heating tariff moratorium, deep facade insulation without grants often fails to pay back within 25 years for residents, even when it saves substantial municipal subsidy spending at actual unsubsidized heat production costs. Showing both perspectives side-by-side (and letting advisors toggle `0%`/`40%`/`50%`/`70%` grant sensitivity) gives HOA boards realistic expectations and gives municipal managers clear fiscal evidence for co-financing.
- **Accessibility and inclusion (`PROVEN` UI implementation; Phase 3 audit).** The Vue 3 interface is built to target WCAG 2.1 AA contrast with at least 16px base typography, localized chat chrome, keyboard focus outlines, and mobile-responsive layouts designed for older non-technical users like Andriy and Olena (independent WCAG 2.1 AA accessibility audit is scheduled in Phase 3). Anonymous capability-token access removes authentication barriers for citizens while preserving staff RBAC.
- **Replicability as a Digital Public Good (`PROVEN`).** All application code, the wire-compatible GENIE.AI overlay, and the Ukrainian language-registry patch carry the Apache 2.0 license with zero copyleft dependencies (`THIRD_PARTY.md`). Any Ukrainian municipality can swap in its own dated tariff catalogue and building-standard draft tables in `projects/<city>/backend/domain.py` without modifying the shared BFF or OPEA core.

### Honest pilot outcome metrics (`PHASE4_PILOT`)

We do not claim unproven time-savings percentages before deployment. During Phase 4 piloting through 31 December 2027, the Rivne Energy Efficiency Office and our team will measure:

1. Share of walk-in and online consultations arriving with a structured preliminary profile (`completeness_score >= 70%`) and exported PDF packet (`PHASE4_PILOT`).
2. Median advisor preparation time per consultation compared against a 4-week pre-deployment baseline logged by Olena's office (`PHASE4_PILOT`).
3. Share of `OSBB` and SME applicants who advance to a formal certified energy audit or financing application after receiving an indicative report (`PHASE4_PILOT`).
4. Zero OPSEC incidents, zero commercial endorsement violations, and numeric-traceability warning rates tracked across quarterly transcript audits (`PHASE4_PILOT`).

---

## 3. Team capability (20%)

Per Official Rules Section 8 and Section 16(B), team member names, biographies, and personal contact information are submitted in the IEEE Funding Portal registration form rather than embedded as PII in public artifacts. Complete the slots below inside the portal submission form before uploading:

- **Team size and eligibility:** `[FILL_IN: 2 to 4 individuals, all aged 18+, non-OFAC-sanctioned jurisdictions, informal team with no corporate entity applicant]`
- **Lead AI and Backend Engineer:** `[FILL_IN: role summary, Python/FastAPI/RAG/OPEA systems experience, repository/portfolio URL after single-city export]`
- **Frontend and Accessibility Engineer:** `[FILL_IN: role summary, Vue 3/TypeScript/WCAG 2.1 AA bilingual UI experience]`
- **Energy Domain and Municipal Co-Design Specialist:** `[FILL_IN: role summary, building thermal engineering, Ukrainian DBN/DSTU standards familiarity, or municipal energy efficiency collaboration experience]`
- **Readiness for Rivne collaboration:** `[FILL_IN: Ukrainian/English working language coverage, timezone overlap with EET/EEST, availability for Phase 2 Sprint workshops and Phase 4 pilot validation through 31 December 2027]`

### Demonstrated technical readiness in this repository (`PROVEN`)

Rather than submitting slideware, the team has built and verified a working end-to-end Rivne application on top of the wire-compatible GENIE.AI + OPEA architecture:

- Working FastAPI OPEA overlay (`projects/rivne/backend/app.py`) and deterministic engineering engine (`projects/rivne/backend/domain.py`) passing **21 standalone pytest tests** (10 Rivne domain + 11 shared GENIE.AI overlay) plus **3 Bun BFF contract tests** in under 1 second (`PROVEN`).
- Working shared Bun BFF (`packages/genie-bff`) enforcing manifest languages (`400` on `ru` for chat and translation), hybrid OKF graph routing, W3C `traceparent`, and dual anonymous/JWT authentication (`PROVEN`).
- Working bilingual Vue 3 SPA (`projects/rivne/frontend`) verified with Vite production build and `oxlint` (`PROVEN`).
- Verified Apache-2.0 and permissive dependency closure across all Python packages, JS/TS packages, Roboto Cyrillic fonts, container images, and Apache-2.0 models (`PROVEN`).

---

## 4. Technical approach (35%)

### Separation of deterministic math from generative retrieval

The central architectural decision in Rivne is strict separation between deterministic engineering calculations and natural-language RAG explanation:

1. **Deterministic calculation core (`projects/rivne/backend/domain.py`, `PROVEN` formulas / `BUILT_SYNTHETIC` draft geometry & costs).** No LLM ever computes UAH capital cost, energy conversion, thermal transmission delta, CO2 reduction, outage autonomy, or payback. Pure Python functions ingest typed profile records and a single versioned catalogue (`rivne-draft-2026-09-01`, `validation_status: draft_pending_energy_efficiency_office_validation`), compute a single consistent capped `DBN V.2.6-31:2021` Zone I heat balance (`HDD=3650`, `R0 -> R1`, with floor-area ratios `0.48`/`0.72`/`0.045` and `HDD` explicitly tagged as draft assumptions pending office validation), normalize shortened heating seasons (`180 / observed_days`), apply exact conversions (`1 Gcal = 1.163 MWh`, `10.55 kWh/m3`, `2.8 kWh/L`), and persist immutable `scenario_run` records keyed by `run_id`, `profile_version`, `inputs_hash`, and `catalogue_version`.
2. **Four-tier data provenance and non-destructive advisor verification (`PROVEN`).** Every building profile field carries one of four provenance tags (`verified_municipal_record`, `user_reported`, `advisor_verified`, `dated_reference_assumption`). When an advisor sends `PATCH /api/domain/rivne/profiles/{id}`, the backend validates optimistic version concurrency against the live database row (returning HTTP 409 on conflict), appends `advisor_verified_value` and `advisor_note` while leaving `user_reported_value` unchanged, increments `profile.version`, and blocks stale report downloads with HTTP 409 unless `?allow_stale=true` stamps a bold `STALE` warning.
3. **Wartime inflation staleness guard (`PROVEN`).** `GET /api/domain/rivne/catalogue?as_of=YYYY-MM-DD` computes catalogue age against `effective_date` and emits `stale_warning: true` whenever `age_days > 180`, alerting users and advisors to refresh prices during inflationary periods.
4. **Wire-compatible GENIE.AI OPEA overlay with Ukrainian language-registry patch (`PROVEN` patch & Compose layering; Phase 3 / `PHASE4_PILOT` live GPU cluster).** Upstream ITU GENIE.AI (`commit 0908ca9cba375af3abb3bc7c796a6dbad463bf92`) omits Ukrainian (`uk`) from its 41-language `language-registry.json`. Our repository ships the verified upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`, clean under `git apply --check`) and verified `docker-compose.override.yaml` (`docker compose config` joins city services to `genieai_network` and pins `arango-vector-db` to `arangodb:3.11.14` Apache-2.0 with a 5,000-chunk bounded dense scan cap alongside `keycloak:26.8.2`, `vllm-openai:v0.29.0`, `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, and `victoriametrics/victoria-traces:v0.9.2`). Live GPU Compose and ArangoDB cluster execution have not been booted locally and remain Phase 3 and `PHASE4_PILOT` targets.
5. **Pre-translation `EntityGlossary`, profile-scoped RAG, and post-translation numeric warning validator (`PROVEN`).** Before Ukrainian queries cross into English SSOT retrieval, `EntityGlossary` folds Cyrillic and Latin homoglyphs so `ДБН В.2.6-31` and `DBN B.2.6-31` resolve to `DBN-V.2.6-31:2021`, flags superseded editions (`DBN V.2.6-31:2016`, `DSTU B A.2.2-12:2015`), and attaches mandatory scope notices for `ЦТП` and `ЖБК`. When a resident or advisor asks chat about an active profile (`profile_id` + capability token or advisor JWT), `extra_chunks_provider` injects an ephemeral redacted version-bound scenario summary (`profile-run:<run_id>`) whose source chip opens directly in the Source Evidence Drawer via authorized `source_resolver` lookup (returning HTTP 404 to unauthorized callers). Both English (`post_processor`) and translated Ukrainian (`post_translate_context_processor`) replies pass through `validate_numeric_traceability` (covering scale multipliers such as `1,25 млн грн`, `млрд`, `12k`, `тисячі`, `€`/`$`, and NBSP-grouped numbers) to append an explicit verification warning whenever a figure does not trace to retrieved chunks, the catalogue, or the active run.
6. **Cyrillic PDF export without copyleft licenses (`PROVEN`).** Report generation uses BSD-3-Clause `reportlab` with bundled Apache-2.0 `Roboto-Regular.ttf` and `Roboto-Bold.ttf` fonts. Unit tests extract text from the rendered PDF using BSD-3-Clause `pypdf` to prove Ukrainian Cyrillic characters (`ї`, `є`, `ґ`, `і`) and the preliminary disclaimer survive rendering.

### Phase 2 municipal data dependencies (`PHASE2_DATA`)

All reference tables in Phase 1 are explicitly marked `draft_pending_energy_efficiency_office_validation` and contain no redistributed copyrighted DSTU texts. During the Phase 2 Co-Design Sprint with Rivne, we will replace draft numbers with office-signed values for:

- Current Rivne construction unit cost bands (walls, roofs, windows, building-owned `ІТП`, hybrid PV and LFP storage) and archetypes/geometry ratios (`PHASE2_DATA`).
- Current regulated residential heating tariff and unsubsidized municipal district heating production cost (`PHASE2_DATA`).
- Active Energy Efficiency Fund `Energodim` Package A and B reimbursement shares, per-project caps, and Rivne City Council co-financing rules (`PHASE2_DATA`).
- Anonymised past Rivne energy audit summaries cleared by the Energy Efficiency Office for ingestion into `OKF_rivne_v1` (`PHASE2_DATA`).
