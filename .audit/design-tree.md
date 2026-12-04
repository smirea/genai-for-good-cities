# Design Tree (Adapted `t3-grill` — Multi-Model Autonomous Grilling)

This document tracks the architectural and submission design tree across single-model rotating grill rounds:
- **Round 1 (Frontier 1):** Sol (`codex/gpt-6.2-sol`) — COMPLETE
- **Round 2 (Frontier 2):** Opus (`claudeAgent/claude-opus-5-5`) — NEXT
- **Round 3 (Mid-course Cross-Project Critique):** Fable (`claudeAgent/claude-fable-5-2`) — PLANNED
- **Round 4 (Final Adversarial Interrogation & Trail Audit):** Rotating Sol / Opus / Fable — PLANNED

---

## Frontier 1 — `[SETTLED]` (Grilled by Sol, 2026-12-04)

### D1. Monorepo, Single Shared BFF & Standalone Single-City Export `[SETTLED]`
- **Decision:**
  - Single shared Bun BFF (`packages/genie-bff`) driven by a typed `projects/<city>/city.manifest.json` (zero BFF duplication across cities).
  - Single shared Python OPEA overlay (`packages/genie-overlay`) implementing GENIE.AI `chatqna` / `dataprep` / `retriever` / `reranker` + loading each city's domain FastAPI router from `projects/<city>/backend/` under `/api/domain/<city>/*`.
  - Single shared Vue 3 component library (`packages/genie-ui`, `gov-chat-frontend` style) consumed by each city's Vue 3 SPA (`projects/<city>/frontend/`).
  - Strict worktree write isolation: coordinator owns root, `packages/*`, `infra/*`, `scripts/*`, `.audit/*`, `docs/*`; each `neon` worker owns ONLY `projects/<city>/`.
  - Real `scripts/export-city.ts <city>` bundles one city + its shared dependency closure (`packages/genie-overlay`, `packages/genie-bff`, `packages/genie-ui`, `packages/zindi-assessment`, `infra/`, lockfiles, Apache 2.0 `LICENSE`, `NOTICE`, `THIRD_PARTY.md`) and is verified to build & boot from an empty directory.
  - Freeze & verify one runnable shared reference slice before dispatching the 3 `neon` workers.

### D2. GENIE.AI Fidelity, Entity-Safe Multilingual SSOT & Runtime Modes `[SETTLED]`
- **Decision:**
  - Pin upstream ITU GENIE.AI commit in `infra/genie-ai/UPSTREAM.md` and implement exact GENIE.AI wire contracts (`/v1/chatqna` SSE + metadata `source_documents`, `retrieval_confidence_score`, `confidence_score`, `is_grounded`, `query_translation_status`; `/v1/dataprep/ingest_file` & `/v1/dataprep/retract_file`; `search_start` `chunk::labels:...::graphs:...::no_legacy:...::sticky:...`; JWKS validator without `azp`; W3C `traceparent`).
  - Ship upstream-compatible `language-registry.json` extension adding `sq`, `sr`, `uk`, `mk` + offline `document-translation` CLI.
  - **Entity-safe English SSOT:** Store original text + exact source locators alongside English SSOT projections. Run a city-scoped `EntityGlossary` resolver BEFORE query translation to protect canonical stop/route names, Ukrainian standards (`DBN V.2.6-31`), and Skopje parcel/tree IDs (`KP`, `GC-SKP-*`), keeping citation URLs outside translation, asking for clarification on ambiguous aliases, and surfacing `query_translation_status` + sourced English fallback on translation failure.
  - Explicit `GENIE_RUNTIME_MODE=local|opea`: `local` runs SQLite FTS5 + dense vector + graph + calibrated reranker + live OpenAI-compatible/vLLM endpoint when `VLLM_LLM_ENDPOINT` is set or explicitly badged `deterministic-grounded` synthesis offline; `opea` targets full GENIE.AI Docker Compose.
  - Defense-in-depth auth: OIDC JWKS validation at `chatqna` boundary + city audience/RBAC role enforcement at BFF and staff write endpoints.

### D3. Zindi Phase 1 Technical Assessment (`≤3B`, 15 calls, 12k tokens, No Custom Packages) `[SETTLED]`
- **Decision:**
  - Default text baseline: **`Qwen/Qwen3-1.7B`** (2,031,739,904 params, Apache 2.0, ungated), pre-run alternative **`ibm-granite/granite-3.3-2b-instruct`** (2,533,539,840 params, Apache 2.0), opt-in multimodal vision+text **`Qwen/Qwen3.5-2B`** (2,274,069,824 params, Apache 2.0, promoted only after clean-kernel text+image verification on pinned public wheels).
  - Strictly ONE generative model frozen per run (zero secondary generative translators/OCR models).
  - Single `GenerationGateway` reserving call + remaining token allowance BEFORE inference and reconciling against raw generated token IDs (including thinking/retries/self-checks), charging full reservation on unknown usage.
  - Canonical source in `packages/zindi-assessment/src/` + generator compiling a 100% self-contained `ZindiSubmission.ipynb` with zero custom package imports, tested from an empty directory.
  - Clearly distinguish synthetic local verification from gated official Zindi files (`Train.csv`/`Test.csv`/`SampleSubmission.md`).

### D4. Strict Permissive Licensing Allowlist & Release Evidence `[SETTLED]`
- **Decision:**
  - Strict OSI permissive allowlist (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `PSF-2.0`, `0BSD`, `Unlicense`, `CC0-1.0`). Zero GPL/AGPL/LGPL/CC-BY-NC/Source-Available in our code or default runtime stack.
  - Explicitly resolve upstream GENIE.AI license landmines:
    - Pin **ArangoDB Community 3.11** (last Apache 2.0 release; document 3.12+ source-available shift) + SQLite (Public Domain) local backend.
    - Default to **Apache 2.0 models** (`ibm-granite/granite-4.1-8b` or `Qwen/Qwen2.5-7B-Instruct` for BOTH chat AND translation; `BAAI/bge-large-en-v1.5` MIT; `BAAI/bge-reranker-v2-m3` Apache 2.0), avoiding NLLB-200 (CC-BY-NC) and Gemma 3 (custom terms) in the OSI-pure default profile.
    - Use **VictoriaMetrics + VictoriaTraces + OTel Collector** (Apache 2.0); mark upstream Grafana (AGPLv3) as strictly external/optional.
    - Use `pypdf` (BSD-3-Clause), `pdfplumber` (MIT), `reportlab` (BSD-3-Clause), `python-docx` (MIT), `openpyxl` (MIT), `shapely` (BSD-3-Clause), `pyproj` (MIT), `ezdxf` (MIT).
  - `scripts/audit-licenses.ts` inventories JS/TS, Python, Docker images, and model registry entries and fails on disallowed or unresolved licenses.
  - Commit logic tests only per `tests/SKILL.md` (`oxlint`, `bun check`, `bun test`, `ruff`, `pytest`) and prove real end-to-end flows on built apps (including Rivne PDF export, Skopje approval + GeoJSON export + denied/stale approval checks, Pristina route flag + non-recommendation check, PII & UNSCR 1244 notice scans).

---

## Frontier 2 — `[FRONTIER]` (Grill Round 2 — Opus)

### D5. Pristina, Kosovo¹ — Transit Route Planning AI Assistant `[FRONTIER]`
- **Proposed domain endpoints vs. shared chat:**
  - Shared `/api/chat` (GENIE.AI ChatQnA) handles natural-language multilingual (`sq`/`sr`/`en`) evidence synthesis & Q&A with clickable source attribution.
  - Typed domain endpoints (`/api/domain/pristina/*`):
    - `GET /routes` & `GET /routes/{route_id}/evidence` — structured route profile pulling Trafiku Urban schedules, GPS headway/delay metrics, IoT traffic speeds, and neighborhood complaints.
    - `POST /flags/evaluate` & `GET /flags` — deterministic **Route Review Flagging** engine evaluating explicit planner-configured thresholds (e.g., peak headway variance >25%, average delay >8 min, complaint density >15/month in underserved edge neighborhood) and returning strictly preparatory flags with evidence links.
    - `POST /flags/{flag_id}/review` — Human-in-the-Loop planner disposition (`acknowledged`, `scheduled_for_review`, `dismissed`, `needs_field_check`) by `mobility_planner` role with audit log.
    - `GET /feedback/dashboard` (optional feature tab) — structured neighborhood complaint theme counts + labelled synthetic social-media sentiment aggregates.
    - `GET /cross-department` (optional toggle) — opt-in retrieval scope adding urban development/permitting records via GENIE.AI `::labels:` filter (strictly excluded from default MVP scope per brief!).
- **Proposed non-recommendation guardrail:**
  - Both prompt policy (`CHATQNA_SYSTEM_PROMPT`) AND output validator (`enforce_preparatory_only`) check that outputs flag evidence/gaps without issuing operational directives ("reroute Line 3", "cancel stop X") — and UI displays a persistent "Preparatory Evidence Only — Municipal Planner Review Required" badge + mandatory UNSCR 1244 (1999) footnote.
- **Proposed entity glossary & collision demo:**
  - Trilingual alias table mapping Albanian / Serbian / English names for key routes & neighborhoods (`Bregu i Diellit` / `Sunčani Breg` / `Sunny Hill`, `Matiqan` / `Matičane`, `Veternik`, `Kalabria` / `Emshir`, `Fushë Kosovë` / `Kosovo Polje`, `Gërmia`, `Trafiku Urban` Lines `1`, `1A`, `3`, `3B`, `3C`, `4`, `7C`).
  - Collision test case: `Line 3` vs `Line 3B` / `Line 3C` and `Bregu i Diellit` (Albanian) vs `Sunčani Breg` (Serbian) query resolution!

### D6. Rivne, Ukraine — Energy Advisory AI Assistant `[FRONTIER]`
- **Proposed domain endpoints vs. shared chat:**
  - Shared `/api/chat` (GENIE.AI ChatQnA) handles plain-language Ukrainian (`uk`) / English (`en`) explanations of Ukrainian standards (`DBN V.2.6-31`, `DSTU`), modernization options, and financing programs (Energodim, Ukrainian Decarbonization Fund), grounded in ingested reference documents.
  - Typed domain endpoints (`/api/domain/rivne/*`):
    - `POST /profiles` / `GET /profiles/{id}` / `PATCH /profiles/{id}` — Guided Building Profile supporting 3 tracks (`residential_hoa` MVP, `sme_premises` optional — explicitly rejecting industrial/production process audit inputs!, `municipal_building` optional) with completeness score, missing-field flags, and **4-tier provenance tagging** (`verified_municipal_record`, `user_reported`, `dated_reference_assumption`, `deterministic_calculation`).
    - `POST /profiles/{id}/scenarios` — **100% deterministic calculation engine** (Python, zero LLM math!) based on dated Ukrainian **DBN V.2.6-31** climate zone & thermal resistance benchmarks + curated dated measure catalogue (wall/roof insulation, windows, Individual Heating Substation / ITP, solar PV + LFP battery resilience replacing diesel generator for SMEs). Computes UAH & USD indicative capex ranges (low/mid/high), kWh/Gcal savings, CO₂ reduction, outage autonomy hours, simple payback, and Energodim up-to-70% reimbursement impact — ALWAYS stamped `preliminary_not_an_energy_audit: true` with explicit source dates & uncertainty ranges.
    - `GET /profiles/{id}/report.pdf` & `GET /profiles/{id}/report.md` — real downloadable PDF (generated via BSD-3-Clause `reportlab` with Cyrillic-capable Apache/SIL font!) and Markdown/JSON report containing profile, provenance table, completeness gaps, scenario comparison, financing routes, and consultation checklist.
    - `GET /financing` — dated financing catalogue (Energodim Package A/B, Ukrainian Decarbonization Fund, municipal co-financing, bank green loans).
    - `POST /profiles/{id}/advisor-verify` (optional Assisted-Use Mode) — `energy_advisor` role (Olena) verifies/annotates fields without overwriting original user input.
    - `GET /overview/citywide` (optional) — anonymised aggregate demand stats with explicit sample size & representativeness warning.
- **Proposed entity glossary & collision demo:**
  - Ukrainian/English canonical codes: `DBN V.2.6-31` (`ДБН В.2.6-31`), `DSTU 9190` (`ДСТУ 9190`), `OSBB` (`ОСББ` — HOA), `ITP` (`ІТП` — Individual Heating Substation), `Energodim` (`Енергодім`), Rivne districts (`Pivnichnyi`, `Yuvileinyi`, `Tsentr`, `Boierka`).
  - Collision test case: Residential district-heating tariff subsidy vs. actual municipal cost (Olena's fiscal incentive!) and SME premises retrofit vs. disallowed bakery oven industrial process audit (Iryna!).

### D7. Skopje, North Macedonia — Green Infrastructure AI Assistant `[FRONTIER]`
- **Proposed domain endpoints vs. shared chat:**
  - **Internal staff-only posture (NO public-facing app in v1):** BFF requires authenticated staff role (`cadastre_reviewer`, `cadastre_approver`, `gis_planner`).
  - Shared `/api/chat` handles plain-language Macedonian (`mk`), Albanian (`sq`), and English (`en`) queries across Green Cadastre + reviewed permit documents with clickable evidence links.
  - Typed domain endpoints (`/api/domain/skopje/*`):
    - `POST /documents/extract` — ingests permit PDF (`pypdf`/`pdfplumber`), DOCX (`python-docx`), BoQ XLSX (`openpyxl`), or experimental CAD DXF (`ezdxf`, clearly flagged `experimental_cad_requires_representative_validation`) -> extracts structured tree inventory, approved removals, mandatory compensatory/replacement planting obligations, species, DBH, and parcel/address references with exact source page/row snippet.
    - `POST /extractions/{id}/match` — **Location Matching & Proposed GIS Updates** against Skopje Green Cadastre GeoJSON using `shapely` + `pyproj` (EPSG:6316 / WGS84) + parcel/street matcher -> proposes georeferenced GeoJSON Feature diffs (`REMOVE_TREE`, `PLANT_COMPENSATORY`, `UPDATE_GREEN_ZONE`) with explicit `match_confidence`, `uncertainty_reasons` (e.g., partial parcel match, unverified coordinate precision, missing species), and `cadastre_version` (optimistic concurrency lock!).
    - `POST /proposals/{id}/review` & `POST /proposals/{id}/approve` — **Expert Review Workflow** (Elena at PE Parks and Greenery): edit extracted fields/coordinates, require explicit `cadastre_approver` role + matching `expected_cadastre_version` (rejects unauthorized roles with 403 and stale versions with 409 leaving Cadastre unchanged!). No autonomous permitting or enforcement decisions ever executed.
    - `GET /cadastre/export.geojson` — exports approved Green Cadastre GeoJSON + audit trail.
    - `GET /analytics/cumulative-impact` & `GET /analytics/priority-greening` (optional tabs) — joins Green Cadastre + Urban Heat Island (UHI °C anomaly) + Biotope sensitivity layers across Skopje municipalities (`Centar`, `Karpoš`, `Aerodrom`, `Kisela Voda`, `Čair`, `Gazi Baba`) to flag net canopy deficit and priority planting zones.
- **Proposed entity glossary & collision demo:**
  - Macedonian Cyrillic / Latin / Albanian / botanical species lookup: `Зелен катастар` (`Green Cadastre`), `ЈП Паркови и зеленило` (`PE Parks and Greenery`), `КП` (`KP` cadastral parcel), municipalities (`Центар`/`Centar`/`Qendër`, `Чаир`/`Čair`/`Çair`, `Карпош`/`Karpoš`), species (`Platanus orientalis` / `Чинар`, `Tilia tomentosa` / `Сребрена липа`).
  - Collision test case: Same street name across two Skopje municipalities (e.g. parcel/street near Centar–Karpoš boundary) forcing explicit `ambiguous_location` uncertainty flag + human disambiguation before approval!

### D8. Submission Dossier Strategy (95%+ Rubric Target & Claims Honesty) `[FRONTIER]`
- **Structure for every city (`projects/<city>/submission/`):**
  1. `narrative-proposal.md` — structured to the exact 4 IEEE Funding Portal rubric groups: Use Case Alignment (20%), Impact Potential (25%), Team Capability (20% with explicit `[FILL_IN: ...]` team member slots, zero fake bios/PII!), Technical Approach (35% with concrete GENIE.AI integration + measured local prototype evidence).
  2. `responsible-ai-ethics.md` — mapped to all 7 official IEEE/UNDP ethics resources (IEEE AIS/7000, OECD AI, UNESCO Ethics, NIST AI RMF, People-Centered AI, Bias & Remedies, AAAS Decision Tree) + city-specific risk register (wartime OPSEC/critical infrastructure sensitivity for Rivne; non-autonomy & multilingual equity for Pristina; staff-only access & anti-greenwashing auditability for Skopje).
  3. `genie-ai-integration.md` — exact OPEA DAG, ArangoDB collections, `::labels:` taxonomy, `language-registry.json` extension, Keycloak RBAC, OTel spans, and license compliance table.
  4. `pilot-and-budget-plan.md` — Phase 2 Sprint → Phase 3 ($10,000 fixed grant) → Phase 4 (up to $30,000 pilot through Dec 31, 2027) line-item budget (zero profit; cloud/GPU, optional city visit, translation/audit validation, workshops) + measurable pilot KPIs.
  5. `pitch-deck.md` — 10-slide Phase 3 live pitch deck + 3-minute live demo script.
  6. `submission-checklist.md` — step-by-step "just submit it" guide with explicit Official Rules §7 warning (**pick ONE city only**).
- **Claims honesty boundary:** Clearly label every metric as `PROVEN_IN_PROTOTYPE` (verified against our runnable stack & synthetic fixtures) vs. `REQUIRES_CITY_SPRINT_DATA` (actual municipal datasets, real staff validation, pilot outcomes).
