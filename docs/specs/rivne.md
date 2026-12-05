# Implementation & Submission Spec: Rivne, Ukraine: Energy Advisory AI Assistant

> **Historical initial design spec (pre-hardening).** For the authoritative implemented behavior, endpoints, test counts, and submission claims after Council Rounds 1 to 3, see `projects/rivne/README.md`, `projects/rivne/backend/`, and `projects/rivne/submission/`.

**Owner:** Dedicated `neon-rivne` worker (`projects/rivne/` ONLY)
**Ports:** OPEA `8102` | BFF `3102` | Frontend `5102`
**Access Mode:** `public_with_staff_mode` (Residents, HOA/OSBB chairs like Andriy, and SME owners like Iryna use anonymous profiles with a server-issued **capability token** `X-Capability-Token`: NO Keycloak login barrier for residents! Municipal advisors like Olena authenticate with `energy_advisor` / `municipal_energy_manager` JWT roles!)
**Languages:** `uk` (Ukrainian, default), `en` (English). **STRICTLY NO `ru` LOCALE** (BFF returns HTTP 400 on `ru`).
**Wartime OPSEC & Impartiality Rules:**
- Street address is OPTIONAL; district/building-type suffices (data minimization). All seed buildings use clearly fictional addresses.
- NEVER store or aggregate location-linked resilience/outage/generator data in any public or citywide view.
- NEVER propose changes to a `ЦТП` (Central Heating Substation: municipal infrastructure & OPSEC boundary); ONLY building-owned `ІТП` (Individual Heating Substation)!
- NEVER name or rank commercial banks, suppliers, equipment brands, or contractors (impartial municipal advice + Official Rules §16E).
- NEVER include copyrighted paid DSTU standard full texts: store clause references + our own derived draft parameter tables explicitly marked `draft_pending_energy_efficiency_office_validation`.

## 1. Frozen Typed Domain Endpoints (`/api/domain/rivne/*`)
Natural-language questions go through unchanged GENIE.AI `/api/chat` with a **numeric traceability validator** (`post_processor`) verifying that numbers cited in explanations trace back to the active scenario run or dated catalogue! Typed endpoints handle deterministic profiles, DBN calculations, versioned catalogues, and exact PDF/MD/JSON report exports:

1. `GET /api/domain/rivne/catalogue?as_of=<YYYY-MM-DD>`: single versioned, dated reference catalogue containing:
   - Typical modernization measures (external wall thermal insulation per `DBN V.2.6-31:2021`, roof/attic insulation, double/triple low-E windows, building-owned `ITP` / `ІТП` installation with weather compensation, solar PV + LFP battery resilience kit for SMEs/HOAs) with `source_ref`, `effective_date`, `units`, `limitations`, `validation_status: "draft_pending_energy_efficiency_office_validation"`, and low/mid/high UAH/m² or UAH/kW cost ranges + wartime inflation **staleness warning** if `as_of` exceeds 180 days from catalogue date!
   - Financing routes & support programmes (dated reference entries: Energy Efficiency Fund `Energodim` Package A/B for `ОСББ`/HOAs, municipal co-financing notes, national green decarbonization support: explicitly distinguishing `ОСББ` vs `ЖБК` legal-form eligibility and noting current reimbursement caps require Phase 2 dated confirmation!).
   - Dated energy tariffs & unit conversion factors: `1 Gcal = 1.163 MWh`, natural gas calorific value (`kWh/m³`, dated), diesel generator fuel factor (`kWh/litre`, dated), regulated subsidized residential heating tariff vs. actual unsubsidized municipal heat-production cost (for dual payback perspectives!), and short heating-season normalization factor!
2. `POST /api/domain/rivne/profiles`: creates a Guided Building Profile for one of 3 tracks (`residential_hoa` MVP, `sme_premises` optional, `municipal_building` optional). Returns `{ profile, capability_token }`.
   - **SME Process-Audit Guardrail:** If `sme_premises` payload requests industrial/production process audit (e.g. `include_industrial_process_audit: true` or industrial oven thermal process optimization), returns **HTTP 422** explaining that the SME track covers building envelope & critical-load backup sizing (kW) only, NOT industrial/production process audits!
   - Computes `completeness_score` (0-100%) and explicit `missing_fields` flags, plus indoor comfort concerns (low temperature, dampness, drafts, outage hours).
   - Tags EVERY field with one of the 4 required provenance tiers: `verified_municipal_record`, `user_reported`, `advisor_verified`, `dated_reference_assumption`.
3. `GET /api/domain/rivne/profiles/{profile_id}`: reads profile (requires matching `X-Capability-Token` OR authenticated `energy_advisor` / `municipal_energy_manager` role).
4. `PATCH /api/domain/rivne/profiles/{profile_id}`: field-level update. When called by an authenticated `energy_advisor` (Olena: Assisted-Use Mode!), appends an `advisor_verified` overlay value and note **WITHOUT overwriting the original `user_reported` value**! Increments `profile_version`.
5. `POST /api/domain/rivne/profiles/{profile_id}/scenarios`: **100% deterministic calculation engine (zero LLM math!)** producing an **immutable `scenario_run`** storing `run_id`, `profile_id`, `profile_version`, `inputs_hash`, `catalogue_version`, `preliminary_not_an_energy_audit: true`, and comparing 3 realistic scenarios (e.g. for Andriy's HOA: *Package A Quick Wins (ITP + Windows)* vs *Package B Deep Thermal Retrofit (DBN V.2.6-31 Envelope + ITP)* vs *Phased Resilience*; for Iryna's Bakery SME: *Envelope + Efficiency* vs *Hybrid Solar PV + Battery Backup replacing Diesel Generator* vs *Battery-Only Peak/Outage Buffer*):
   - Every numeric output carries **low / mid / high** ranges (capex UAH, annual energy savings kWh/Gcal, CO₂ tonnes/yr, outage autonomy hours for resilience measures).
   - Computes **BOTH payback perspectives**:
     - `owner_payback_years` (low/mid/high at regulated subsidized tariff, before & after eligible grant co-financing)
     - `municipal_fiscal_payback_years` (low/mid/high at actual unsubsidized heating cost: demonstrating Olena's municipal budget savings!)
   - Whenever payback exceeds measure lifetime (e.g. >25 years), explicitly outputs `"not recovered within lifetime"` instead of misleading numbers!
6. `GET /api/domain/rivne/scenario-runs/{run_id}/report?format=pdf|md|json`: keyed by immutable `run_id`!
   - If the underlying profile has been edited (`profile.version != run.profile_version`), returns **HTTP 409** unless `?allow_stale=true` (in which case report stamps a bold `STALE: PROFILE EDITED AFTER SCENARIO RUN` warning!).
   - **`format=pdf`:** Real downloadable PDF generated via BSD-3-Clause **`reportlab`** using bundled Apache-2.0 **`Roboto-Regular.ttf` + `Roboto-Bold.ttf`** (`packages/genie-overlay/genie_overlay/data/fonts/`) so Ukrainian Cyrillic (`ї`, `є`, `ґ`, `і`) renders crisply! Contains: Building Profile & Provenance Table, Completeness & Missing Data Flags, Scenario Comparison Table (Low/Mid/High + Dual Payback Perspectives), Financing Options Notes, Consultation Next-Steps Checklist, Source Dates, and prominent *"Preliminary Indicative Estimate: Not a Substitute for a Certified Energy Audit"* disclaimer!

## 2. Mandatory Guardrails & EntityGlossary Collision Invariants
- **Reviewed `EntityGlossary` (`backend/domain.py`):**
  - `ДБН В.2.6-31:2021` (aliases: `DBN V.2.6-31`, `DBN B.2.6-31` Latin-B homoglyph!, `ДБН В.2.6-31`, `DBN V.2.6-31:2021`) -> canonical `DBN-V.2.6-31:2021`
  - `ДБН В.2.6-31:2016` (alias `DBN V.2.6-31:2016`) -> canonical `DBN-V.2.6-31:2016` with `superseded_by="DBN V.2.6-31:2021"`!
  - `ДСТУ 9190:2022` (`DSTU 9190`, `DSTU 9190:2022`) and `ДСТУ Б А.2.2-12:2015` (marked superseded!)
  - `Енергодім` / `Energodim`, `Фонд енергоефективності` / `Energy Efficiency Fund`
  - Legal forms: `ОСББ` / `OSBB` / `HOA` vs `ЖБК` / `ZhBK` / `housing cooperative`
  - Heating infrastructure: `ІТП` / `ITP` (building-owned) vs `ЦТП` / `CTP` (municipal: with `scope_notice` barring municipal ЦТП modifications!)
  - Units: `Гкал`, `кВт·год`, `м³`, `грн`
- **Mandatory Tests (`backend/test_rivne.py`):**
  1. Collision test: `"Чи відповідає утеплення стін вимогам ДБН В.2.6-31?"` and `"...DBN B.2.6-31..."` (Latin B homoglyph!) resolve identically to `:2021` with identical citation IDs; `"...ДБН В.2.6-31:2016..."` resolves to `:2016` with superseded edition notice pointing to `:2021`; standard code survives translation byte-for-byte!
  2. Deterministic formula checks: `1 Gcal = 1.163 MWh`, gas `m³ -> kWh`, generator `litres -> kWh`, low/mid/high ranges, BOTH owner & municipal payback perspectives, `"not recovered within lifetime"` when payback > lifetime!
  3. SME industrial process audit input rejected with HTTP 422 while critical-load kW backup sizing succeeds (Iryna's bakery)!
  4. Advisor `PATCH` appends `advisor_verified` without overwriting `user_reported`; stale `scenario_run` report returns HTTP 409 after profile edit!
  5. PDF report endpoint returns valid `%PDF` bytes containing Ukrainian Cyrillic text (verified by reading back with `pypdf`!) and preliminary disclaimer!
  6. BFF rejects `ru` locale with HTTP 400!

## 3. Vue 3 Frontend (`projects/rivne/frontend/`)
- Clean bilingual (`uk` / `en`, NO `ru`!) accessible UI (16px+, WCAG 2.1 AA for Olena 57 & Andriy 52):
  - Persona quick-loaders: **Andriy (HOA / ОСББ Multi-Apartment)**, **Iryna (SME Bakery Premises + Outage Resilience)**, **Olena (Authenticated Advisor Mode)**!
  - Tab 1 (MVP): **Guided Building Profile** (step-by-step form with completeness meter, missing-field warnings, optional address privacy note, indoor comfort flags, provenance badges).
  - Tab 2 (MVP): **Scenario Comparison & Export Report** (deterministic low/mid/high comparison cards showing BOTH Owner & Municipal payback perspectives, preliminary disclaimer banner, one-click **Download PDF Report** & Markdown/JSON export).
  - Tab 3 (MVP + Optional): **GENIE.AI Advisory Chat & Financing Catalogue** (`GenieChatPanel` + dated financing/measures explorer showing source dates & validation status).
  - Tab 4 (Optional): **Assisted-Use Advisor Panel** (authenticate as Olena `energy_advisor`, verify/annotate user fields preserving original user values).

## 4. Submission Dossier (`projects/rivne/submission/`)
All 6 docs (`narrative-proposal.md`, `responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md`, `pitch-deck.md`, `submission-checklist.md`): unslopped, claims-honest (`PROVEN`/`BUILT_SYNTHETIC`/`PHASE2_DATA`/`PHASE4_PILOT`, clearly marking calculation tables as drafts pending Energy Efficiency Office validation and deferring citywide aggregates to Phase 4), zero brand/bank/contractor names, wartime OPSEC addressed rigorously, `[FILL_IN]` slots for team capability, and exact `export-city.ts rivne` instruction!
