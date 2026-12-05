# Phase 3 Live Pitch Deck and 3-Minute Demo Script: Rivne

Presentation assets: **[Interactive 12-Slide 16:9 HTML Deck](presentation.html)** (`←`/`→`, `N` speaker notes, `G` slide overview, Print PDF) · **[Pure-Vector 16:9 PDF Deck](presentation.pdf)** (Apache-2.0 Roboto TTF with full Ukrainian Cyrillic).

![Rivne Dual Owner vs. Municipal Fiscal Payback](assets/dual-payback-chart.svg)

## Part A: Pitch deck narrative & slides

### Slide 1: Rivne Energy Advisory AI Assistant
- **Headline:** Preliminary building modernization and wartime outage-resilience advisory for Rivne, Ukraine.
- **Core architecture:** Deterministic `DBN V.2.6-31:2021` Zone I heat-balance calculator + entity-safe bilingual GENIE.AI RAG on an Apache-2.0 stack (`PROVEN`).
- **Target users:** `OSBB` chairs (Andriy), small business premises owners (Iryna), municipal kindergarten managers, and Rivne Energy Efficiency Office advisors (Olena).

### Slide 2: The problem on the ground in Rivne
- Aging multi-apartment buildings lose heat while regulated residential tariffs hide the true municipal fiscal cost of district heating (`PHASE2_DATA` for exact local figures).
- Wartime blackouts push small businesses onto diesel generators (`~2.8 kWh/L` draft benchmark) while advisors field repetitive early-stage questions from incomplete utility bills.
- Generic chatbots fail here: LLMs hallucinate payback arithmetic, confuse `ДБН В.2.6-31:2016` with `:2021`, ignore `ОСББ` vs `ЖБК` rules, and risk wartime OPSEC leaks.

### Slide 3: Why deterministic math + GENIE.AI RAG beats a chatbot
- **Zero LLM math (`PROVEN` formulas / `BUILT_SYNTHETIC` draft inputs):** Every cost range, `DBN V.2.6-31` Zone I heat-balance delta (`HDD=3650`, `R0 -> R1`), `ІТП` check, unit conversion (`1 Gcal = 1.163 MWh`, `10.55 kWh/m3`, `2.8 kWh/L`), CO2 cut, autonomy window, and payback runs in pure Python against a dated catalogue.
- **Profile-scoped grounded explanations (`PROVEN`):** GENIE.AI `chatqna` answers standards and financing questions from approved Rivne references plus an ephemeral redacted active-run summary, verified in both English and Ukrainian by `validate_numeric_traceability`.
- **Clear legal boundary (`PROVEN`):** Every run and PDF stamps `preliminary_not_an_energy_audit: true` and points to certified energy audits prepared under `DSTU 9190:2022` methodology.

### Slide 4: Built for Andriy (OSBB) and Iryna (SME) with zero login friction
- Public residents and SMEs use anonymous profiles secured by a server-issued capability token (`X-Capability-Token`), removing any Keycloak registration barrier (`PROVEN`).
- Guided Building Profile + Ukrainian/English free-text intake (`POST /profiles/parse-intake`) computes a live completeness score, flags missing bills, validates field bounds, and tags every field with one of four provenance tiers (`PROVEN`).
- SME premises track sizes critical-load `kW` backup (solar PV + LFP or battery buffer) while rejecting industrial/production process audits with HTTP 422 (`PROVEN`).

### Slide 5: Dual payback honesty, grant sensitivity, and wartime inflation protection
- Every scenario reports **low, mid, and high** bounds alongside a visible `DBN Zone I` heat-balance card (`before -> after kWh/m2*yr`) (`PROVEN`).
- Shows **both** owner payback at regulated tariffs (with interactive `0%`/`40%`/`50%`/`70%` grant sensitivity) and **municipal fiscal payback** at actual unsubsidized heat production cost (`BUILT_SYNTHETIC`).
- Outputs `not recovered within lifetime` whenever payback exceeds measure life, and fires a staleness alert whenever the catalogue is older than 180 days (`PROVEN`).

### Slide 6: Built for Olena (Assisted-Use Mode and Stale-Report Lock)
- Authenticated `energy_advisor` staff inspect profiles (with `optional_address` stripped across advisor `GET`/`PATCH`, listings, scenario-run snapshots, and reports) and verify fields via `PATCH`, enforcing HTTP 409 optimistic version concurrency and appending `advisor_verified` values without overwriting `user_reported` inputs (`PROVEN`).
- Editing a profile increments `version`; attempting to download an earlier scenario run's PDF returns HTTP 409 so outdated numbers are never brought to an HOA vote (`PROVEN`).
- Cyrillic PDF reports render cleanly via BSD-3-Clause `reportlab` and Apache-2.0 `Roboto` TTF (`ї`, `є`, `ґ`, `і` verified by `pypdf` read-back) (`PROVEN`).

### Slide 7: Wartime OPSEC, impartiality, and Ukrainian language sovereignty
- Street address is optional and stripped from advisor profile reads/updates, listings, scenario-run snapshots, and reports; zero public outage or generator location maps exist (`PROVEN`).
- Building-owned `ІТП` only (and omitted if already installed): mentioning municipal `ЦТП` emits an explicit ownership and wartime OPSEC scope notice (`PROVEN`).
- Strictly Ukrainian (`uk`) and English (`en`) only: `ru` requests return HTTP 400 across chat, translation (source and target), and reports (`PROVEN`).
- Zero commercial bank, equipment brand, supplier, or contractor endorsements (`PROVEN`).

### Slide 8: Wire-compatible GENIE.AI + OPEA integration (`PROVEN` overlay & config; Phase 3 GPU cluster)
- Discovered that upstream ITU GENIE.AI (`commit 0908ca9cba375af3abb3bc7c796a6dbad463bf92`) omits Ukrainian (`uk`) from its 41-language `language-registry.json`; shipped the verified upstream patch (`0001-add-sq-sr-uk-mk-language-registry.patch`, clean under `git apply --check`) (`PROVEN`).
- Built `EntityGlossary` pre-translation protection so Cyrillic `ДБН В.2.6-31` and Latin-B homoglyph `DBN B.2.6-31` return identical citations to `:2021`, while `:2016` flags supersession (`PROVEN`).
- Resolved all three upstream non-permissive container/model licenses (`arangodb:3.11.14`, `ibm-granite/granite-4.1-8b`, `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, `victoriametrics/victoria-traces:v0.9.2` via verified `docker compose config` layering; live GPU cluster is a Phase 3 milestone), plus BSD-3-Clause `reportlab` + Apache-2.0 Roboto TTF for Cyrillic PDFs (`PROVEN`).

### Slide 9: Phase 2 validation, $10K prototype, and $30K pilot to Dec 2027
- **Phase 2 Sprint (`PHASE2_DATA`):** Rivne Energy Efficiency Office validates and signs real unit costs, thermal geometry ratios, tariffs, active `Energodim` caps, and cleared historical audit summaries.
- **Phase 3 ($10,000 USD):** Full GPU deployment (`granite-4.1-8b` + ArangoDB `3.11.14` + Keycloak `26.8.2`), auditor formula sign-off, and independent WCAG 2.1 AA + Rivne usability testing.
- **Phase 4 ($30,000 USD through 31 Dec 2027, `PHASE4_PILOT`):** Assisted-use soft launch, public beta, quarterly inflation refreshes, empirical pilot measurement, and municipal handover.

### Slide 10: Ready to validate with Rivne
- Running code today: **21 standalone pytest tests** (10 Rivne domain + 11 shared GENIE.AI overlay) plus **3 Bun BFF contract tests**, Vue 3 production bundle built, local OPEA + BFF HTTP smoke verification script passed (`PROVEN`).
- Standalone single-city Apache-2.0 repository with zero copyleft dependencies (`PROVEN`).
- Ask to jury and Rivne owners: approve Phase 2 validation of the draft cost, geometry, tariff, and financing tables so Olena, Andriy, and Iryna can pilot Rivne's own verified numbers.

---

## Part B: 3-minute live demo script

Pre-demo startup (one command from repository root; sets `GENIE_AUTH_MODE=dev` and automatically opens `http://127.0.0.1:5102` once ready; pass `--no-open` to skip opening the browser):

```bash
bun run rivne
```

> **Zero-GPU local demo note:** In local zero-GPU mode, chat responses transparently badge `Mode: local-grounded` and `Translation: offline_passthrough` so judges see exact retrieval citations, DBN homoglyph resolution, and numeric traceability without GPU hosting; live vLLM (`ibm-granite/granite-4.1-8b`) activates in Phase 3.

`bun run rivne` automatically opens `http://127.0.0.1:5102` in English (`en`, default) with one-click switching to Ukrainian (`UK`) in the header pill bar (strictly zero `ru`).

- **0:00 to 0:50 (Andriy, OSBB chair, free-text intake, hand-checkable DBN Zone I heat balance, and dual payback):**
  1. Point to the bilingual preliminary disclaimer banner and the `uk`/`en` toggle (no `ru`).
  2. Paste `"9-поверховий панельний будинок ОСББ 1978 р., 4200 м2, 540 Гкал, немає ІТП"` into the free-text intake bar and click **Заповнити форму** (or click **Андрій (ОСББ, панельний будинок 1978 р.)**). Show the anonymous capability token (no login screen), completeness score, and 4-tier provenance table.
  3. On Tab 2 (**Сценарії та PDF-звіт**), show the **Dual Payback SVG Chart** and the **DBN Zone I Heat-Balance Breakdown** card (`HDD=3650`, `kWh/m2*yr` before -> after, wall/roof/window/ITP kWh deltas). Click the **0% / 50% / 70%** Grant Sensitivity chips to show owner payback flipping from `not recovered within lifetime` to recoverable while **Municipal Fiscal Payback** recovers rapidly even at 0% grant.
  4. Click **Завантажити PDF (кирилиця)** and open the downloaded file to show crisp Ukrainian Cyrillic (`ї`, `є`, `ґ`, `і`), redacted address, and the preliminary audit disclaimer box.

- **0:50 to 1:35 (Iryna, SME bakery, outage backup and 422 scope guardrail):**
  1. Return to Tab 1 and click **Ірина (Пекарня МСБ + резерв на відключення)** (`12 kW` critical load, `6 h/day` outages, `420 L/mo` diesel).
  2. Show Tab 2 displaying Hybrid Solar PV + LFP Backup and Battery-Only Buffer with outage autonomy hours, per-scenario systemwide payback basis (not hardcoded heat tariffs), and displaced diesel cost at `2.8 kWh/L`.
  3. Return to Tab 1, check **Включити аудит промислового виробничого процесу / печей**, and click submit. Show the live HTTP 422 banner blocking industrial oven process audits while keeping premises critical-load sizing open.

- **1:35 to 2:20 (Olena, authenticated advisor, non-overwrite and HTTP 409 stale guard):**
  1. Click **Олена (Радник Офісу · Асистований режим)** to sign in with the `energy_advisor` role and open Tab 4.
  2. Select the newly created OSBB session profile from Step 1 (showing zero street-address PII), verify `annual_heating_gcal = 560` with note `"Підтверджено за річною квитанцією"`, and submit `PATCH`.
  3. Switch to Tab 1 to show `user_reported_value = 540` preserved alongside `advisor_verified_value = 560` at `v2`. Switch to Tab 2 to show the red STALE banner where default PDF export blocks with **HTTP 409** until re-run (with explicit opt-in `STALE` watermark override only when an advisor intentionally exports an outdated draft).

- **2:20 to 3:00 (Profile-scoped GENIE.AI Chat, DBN homoglyph resolution, and ЦТП OPSEC boundary):**
  1. Open Tab 3 (**Чат GENIE.AI і Каталог**). Submit `"Чи відповідає утеплення стін вимогам DBN B.2.6-31?"` (Latin B homoglyph). Show grounded `DBN V.2.6-31:2021` citations (`Mode: local-grounded`) and click both a standard chip and the active `profile-run:<run_id>` source chip to open the Source Evidence Drawer.
  2. Submit `"Чи можна модернізувати муніципальний ЦТП?"` and point out the automatic OPSEC scope notice restricting work to building-owned `ІТП`.
  3. Scroll to the dated catalogue (`draft_pending_energy_efficiency_office_validation`) and close with the Phase 2 validation ask.
