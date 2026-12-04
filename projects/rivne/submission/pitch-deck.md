# Phase 3 Live Pitch Deck and 3-Minute Demo Script: Rivne

## Part A: 10-slide pitch deck

### Slide 1: Rivne Energy Advisory AI Assistant
- **Headline:** Preliminary building modernization and wartime outage-resilience advisory for Rivne, Ukraine.
- **Core architecture:** Deterministic engineering calculator + entity-safe bilingual GENIE.AI RAG on an Apache-2.0 stack (`PROVEN`).
- **Target users:** `OSBB` chairs (Andriy), small business premises owners (Iryna), and Rivne Energy Efficiency Office advisors (Olena).

### Slide 2: The problem on the ground in Rivne
- Aging multi-apartment buildings lose heat while regulated residential tariffs hide the true municipal fiscal cost of district heating (`PHASE2_DATA` for exact local figures).
- Wartime blackouts push small businesses onto diesel generators (`~2.8 kWh/L` draft benchmark) while advisors field repetitive early-stage questions from incomplete utility bills.
- Generic chatbots fail here: LLMs hallucinate payback arithmetic, confuse `ДБН В.2.6-31:2016` with `:2021`, ignore `ОСББ` vs `ЖБК` rules, and risk wartime OPSEC leaks.

### Slide 3: Why deterministic math + GENIE.AI RAG beats a chatbot
- **Zero LLM math (`PROVEN`):** Every cost range, unit conversion (`1 Gcal = 1.163 MWh`, `10.55 kWh/m3`, `2.8 kWh/L`), CO2 cut, autonomy window, and payback runs in pure Python against a dated catalogue.
- **Grounded explanations (`PROVEN`):** GENIE.AI `chatqna` answers standards and financing questions only from approved Rivne references, verified by a numeric traceability `post_processor`.
- **Clear legal boundary (`PROVEN`):** Every run and PDF stamps `preliminary_not_an_energy_audit: true` and points to certified `DSTU 9190:2022` energy audits.

### Slide 4: Built for Andriy (OSBB) and Iryna (SME) with zero login friction
- Public residents and SMEs use anonymous profiles secured by a server-issued capability token (`X-Capability-Token`), removing any Keycloak registration barrier (`PROVEN`).
- Guided Building Profile computes a live completeness score, flags missing bills, captures indoor comfort issues, and tags every field with one of four provenance tiers (`PROVEN`).
- SME premises track sizes critical-load `kW` backup (solar PV + LFP or battery buffer) while rejecting industrial/production process audits with HTTP 422 (`PROVEN`).

### Slide 5: Dual payback honesty and wartime inflation protection
- Every scenario reports **low, mid, and high** bounds instead of false single-point precision (`PROVEN`).
- Shows **both** owner payback at regulated tariffs (before and after grants) and **municipal fiscal payback** at actual unsubsidized heat production cost (`BUILT_SYNTHETIC`).
- Outputs `not recovered within lifetime` whenever payback exceeds measure life, and fires a staleness alert whenever the catalogue is older than 180 days (`PROVEN`).

### Slide 6: Built for Olena (Assisted-Use Mode and Stale-Report Lock)
- Authenticated `energy_advisor` staff inspect profiles and verify fields via `PATCH`, appending `advisor_verified` values and notes without overwriting `user_reported` inputs (`PROVEN`).
- Editing a profile increments `version`; attempting to download an earlier scenario run's PDF returns HTTP 409 so outdated numbers are never brought to an HOA vote (`PROVEN`).
- Cyrillic PDF reports render cleanly via BSD-3-Clause `reportlab` and Apache-2.0 `Roboto` TTF (`ї`, `є`, `ґ`, `і` verified by `pypdf` read-back) (`PROVEN`).

### Slide 7: Wartime OPSEC, impartiality, and Ukrainian language sovereignty
- Street address is optional and omitted from reports and advisor directories; zero public outage or generator location maps exist (`PROVEN`).
- Building-owned `ІТП` only: mentioning municipal `ЦТП` emits an explicit ownership and wartime OPSEC scope notice (`PROVEN`).
- Strictly Ukrainian (`uk`) and English (`en`) only: `ru` requests return HTTP 400 at the BFF (`PROVEN`).
- Zero commercial bank, equipment brand, supplier, or contractor endorsements (`PROVEN`).

### Slide 8: Concrete GENIE.AI + OPEA integration and upstream contribution
- Discovered that upstream ITU GENIE.AI (`commit 0908ca9cba375af3abb3bc7c796a6dbad463bf92`) omits Ukrainian (`uk`) from its 41-language `language-registry.json`; shipped the exact upstream patch (`PROVEN`).
- Built `EntityGlossary` pre-translation protection so Cyrillic `ДБН В.2.6-31` and Latin-B homoglyph `DBN B.2.6-31` return identical citations to `:2021`, while `:2016` flags supersession (`PROVEN`).
- Resolved all four upstream copyleft/non-permissive license landmines (ArangoDB 3.11.14, `granite-4.1-8b`, VictoriaMetrics/VictoriaTraces, `pypdf` + `reportlab`) for 100% Rules Section 9 compliance (`PROVEN`).

### Slide 9: Phase 2 validation, $10K prototype, and $30K pilot to Dec 2027
- **Phase 2 Sprint (`PHASE2_DATA`):** Rivne Energy Efficiency Office validates and signs real unit costs, tariffs, active `Energodim` caps, and cleared historical audit summaries.
- **Phase 3 ($10,000 USD):** Full GPU deployment (`granite-4.1-8b` + ArangoDB 3.11 + Keycloak 26.1), auditor formula sign-off, and Rivne usability testing.
- **Phase 4 ($30,000 USD through 31 Dec 2027, `PHASE4_PILOT`):** Assisted-use soft launch, public beta, quarterly inflation refreshes, empirical pilot measurement, and municipal handover.

### Slide 10: Ready to validate with Rivne
- Running code today: 6 in-process decision-rule tests passing, Vue 3 production bundle built, live OPEA + BFF smoke verified (`PROVEN`).
- Standalone single-city Apache-2.0 repository exportable in one command (`bun scripts/export-city.ts rivne`) (`PROVEN`).
- Ask to jury and Rivne owners: approve Phase 2 validation of the draft cost, tariff, and financing tables so Olena, Andriy, and Iryna can pilot Rivne's own verified numbers.

---

## Part B: 3-minute live demo script

Start the three local servers before the pitch (`uvicorn` on `8102`, `genie-bff` on `3102`, `vite` on `5102`) and open `http://localhost:5102` in Ukrainian (`uk`).

- **0:00 to 0:45 (Andriy, OSBB chair, anonymous access and dual payback):**
  1. Point to the bilingual preliminary disclaimer banner and the `uk`/`en` toggle (no `ru`).
  2. Click **Андрій (ОСББ, панельний будинок 1978 р.)**. Show that an anonymous profile is created with a server capability token (no login screen), completeness score, and 4-tier provenance table.
  3. On Tab 2 (**Сценарії та PDF-звіт**), compare Package A (`ІТП` + windows) and Package B (`ДБН В.2.6-31:2021`). Highlight how gross owner payback exceeds 25 years (`not recovered within lifetime`) under subsidized residential heat tariffs, while after-grant owner payback and **Municipal Fiscal Payback** recover within lifetime.
  4. Click **Завантажити PDF (кирилиця)** and open the downloaded file to show crisp Ukrainian Cyrillic (`ї`, `є`, `ґ`, `і`) and the preliminary audit disclaimer box.

- **0:45 to 1:35 (Iryna, SME bakery, outage backup and 422 scope guardrail):**
  1. Return to Tab 1 and click **Ірина (Пекарня МСБ + резерв на відключення)** (`12 kW` critical load, `6 h/day` outages, `420 L/mo` diesel).
  2. Show Tab 2 displaying Hybrid Solar PV + LFP Backup and Battery-Only Buffer with outage autonomy hours and displaced diesel cost at `2.8 kWh/L`.
  3. Return to Tab 1, check **Включити аудит промислового виробничого процесу / печей**, and click submit. Show the live HTTP 422 banner blocking industrial oven process audits while keeping premises critical-load sizing open.

- **1:35 to 2:20 (Olena, authenticated advisor, non-overwrite and HTTP 409 stale guard):**
  1. Click **Олена (Радник Офісу · Асистований режим)** to sign in with the `energy_advisor` role and open Tab 4.
  2. Inspect Andriy's profile, verify `annual_heating_gcal = 560` with note `"Підтверджено за річною квитанцією"`, and submit `PATCH`.
  3. Switch to Tab 1 to show `user_reported_value = 540` preserved alongside `advisor_verified_value = 560` at `v2`. Switch to Tab 2 to show the red STALE banner blocking stale PDF export (HTTP 409) until re-run.

- **2:20 to 3:00 (GENIE.AI Chat, DBN homoglyph resolution, and ЦТП OPSEC boundary):**
  1. Open Tab 3 (**Чат GENIE.AI і Каталог**). Submit `"Чи відповідає утеплення стін вимогам DBN B.2.6-31?"` (Latin B homoglyph). Show grounded `DBN V.2.6-31:2021` citations and click a source chip to open the English SSOT + original Ukrainian evidence drawer.
  2. Submit `"Чи можна модернізувати муніципальний ЦТП?"` and point out the automatic OPSEC scope notice restricting work to building-owned `ІТП`.
  3. Briefly scroll to the dated catalogue (`draft_pending_energy_efficiency_office_validation`) and close with the Phase 2 validation ask.
