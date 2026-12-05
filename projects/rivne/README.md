# Rivne Energy Advisory AI Assistant

Preliminary building energy-modernization and outage-resilience advisory system for Rivne, Ukraine, built on a wire-compatible Apache-2.0 GENIE.AI and OPEA overlay profile.

> **Official Rules Section 7 Notice.** Each team may submit ONLY ONE application addressing ONE city use case in the IEEE HT x UNDP GenAI for Good Challenge. Export this city alone with `bun scripts/export-city.ts rivne --out exports/rivne` and keep it private until written organizer confirmation under Official Rules §16.

## What this system does

Rivne residents, homeowners association (`OSBB` / `ОСББ`) chairs, small business premises owners, and municipal advisors at the Rivne Energy Efficiency Office and Office for Decarbonisation share one open-source web application with two clear boundaries:

1. **Deterministic engineering calculations (`projects/rivne/backend/domain.py`).** Zero LLM arithmetic. Every cost range (low, mid, high UAH), `DBN V.2.6-31:2021` Zone I transmission heat-balance breakdown (`HDD=3650`, `R0 -> R1`, `kWh/m2*yr` before/after), `has_building_itp` awareness, energy conversion (`1 Gcal = 1.163 MWh`, `10.55 kWh/m3` natural gas, `2.8 kWh/L` small diesel generator), short heating-season normalization, CO2 reduction, outage autonomy window, grant-share sensitivity (`0%`/`40%`/`50%`/`70%`), and dual payback metric (owner regulated-tariff payback before and after grants, plus municipal fiscal payback at actual unsubsidized heat cost) runs in pure Python against a versioned, dated reference catalogue (`draft_pending_energy_efficiency_office_validation`). Payback values beyond measure lifetime print `not recovered within lifetime`.
2. **Entity-safe bilingual RAG (`packages/genie-overlay` + `projects/rivne/backend/app.py`).** Natural-language questions in Ukrainian (`uk`) or English (`en`) run through GENIE.AI `chatqna` with an `EntityGlossary` that resolves Cyrillic `ДБН В.2.6-31` and Latin-B homoglyph `DBN B.2.6-31` identically to `DBN-V.2.6-31:2021`, flags superseded editions (`DBN V.2.6-31:2016`, `DSTU B A.2.2-12:2015`), enforces municipal `ЦТП` OPSEC boundaries, injects an ephemeral redacted version-bound scenario summary when a profile is active (`extra_chunks_provider`), and runs post-generation and post-translation numeric traceability warning validators (`post_processor` + `post_translate_context_processor`) that flag figures absent from retrieved sources, the dated catalogue, or the active scenario run.

## Visual overview

![Rivne Sovereign GENIE.AI + OPEA Architecture](submission/assets/architecture-genie-dag.svg)

![Rivne Dual Owner vs. Municipal Fiscal Payback](submission/assets/dual-payback-chart.svg)

## Key safeguards implemented (`PROVEN`)

- **Public access with staff verification.** Residents and SMEs create anonymous building profiles (via guided form or deterministic Ukrainian/English free-text intake `POST /profiles/parse-intake`) protected by a server-issued capability token (`X-Capability-Token`), removing any login barrier. Municipal advisors (`energy_advisor`, `municipal_energy_manager`) authenticate with Keycloak `26.8.2` OIDC JWTs (or dev tokens locally) to append `advisor_verified` overlays without overwriting `user_reported` values.
- **Immutable scenario runs and stale-report lock.** Editing a profile increments `version` (with HTTP 409 optimistic concurrency checking live DB version). Downloading a report for an older scenario run returns HTTP 409 unless `?allow_stale=true` is passed, which stamps `STALE: PROFILE EDITED AFTER SCENARIO RUN` on the output.
- **Cyrillic-safe downloadable reports.** `GET /api/domain/rivne/scenario-runs/{run_id}/report?format=pdf|md|json` generates valid PDF bytes via BSD-3-Clause `reportlab` and bundled Apache-2.0 `Roboto-Regular.ttf` and `Roboto-Bold.ttf` fonts, rendering Ukrainian glyphs (`ї`, `є`, `ґ`, `і`) cleanly.
- **SME scope guardrail.** Small business premises requests cover building envelope and critical-load backup sizing (`kW`). Requests for industrial or production process audits (such as commercial oven thermal process optimization) return HTTP 422.
- **Wartime OPSEC and locale policy.** Street address is optional and stripped from advisor profile reads, listings, and reports. No public location-linked outage or generator map exists. Municipal `ЦТП` changes are barred in favor of building-owned `ІТП`. Only `uk` and `en` locales are enabled; requests for `ru` return HTTP 400 on chat, translation (both source and target), and report endpoints.
- **Impartial municipal advice.** Zero commercial bank, equipment brand, supplier, or contractor endorsements appear in code, seed fixtures, or reports.

## Directory layout

- `projects/rivne/city.manifest.json`: City manifest validated by `packages/genie-bff/src/manifest.ts` (`uk`/`en`, ports `8102`/`3102`/`5102`, `public_with_staff_mode`, hybrid OKF graph `OKF_rivne_v1`).
- `projects/rivne/backend/domain.py`: Deterministic calculations, DBN Zone I heat-balance model, free-text intake parser, `EntityGlossary`, versioned dated catalogue (`draft_pending_energy_efficiency_office_validation`), numeric traceability validator, Markdown and PDF renderers.
- `projects/rivne/backend/seed.py`: Idempotent synthetic reference corpus and clearly labelled fictional demo profiles.
- `projects/rivne/backend/app.py`: FastAPI OPEA overlay app exposing `/v1/chatqna` and `/api/domain/rivne/*`.
- `projects/rivne/backend/test_rivne.py`: In-process pytest suite (10 tests; 21 pytest + 3 Bun BFF tests in standalone export) verifying domain, OPSEC, math, intake, profile-scoped chat + source resolution, and locale invariants.
- `projects/rivne/frontend/`: Responsive Vue 3 SPA targeting WCAG 2.1 AA (`uk` and `en` UI, persona quick-loaders for Andriy, Iryna, Municipal Kindergarten, and Olena, 4 workflow tabs).
- `projects/rivne/submission/`: Complete 6-document IEEE HT x UNDP submission dossier.

## Run locally

Start all three local processes with one command from the repository root (`bun run rivne` sets `GENIE_AUTH_MODE=dev` and automatically opens `http://127.0.0.1:5102` once ready; pass `--no-open` to skip opening the browser):

```bash
bun run rivne            # Auto-opens http://127.0.0.1:5102 (EN default | UK)
bun run rivne --no-open  # Start stack without opening a browser tab
```

Or run each process explicitly in separate terminals:

```bash
# Terminal 1: Python GENIE.AI OPEA + Rivne domain backend (port 8102)
GENIE_AUTH_MODE=dev uv run uvicorn projects.rivne.backend.app:app --host 127.0.0.1 --port 8102

# Terminal 2: Shared Bun BFF configured by city.manifest.json (port 3102)
GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/rivne/city.manifest.json

# Terminal 3: Vue 3 SPA dev server (port 5102, proxies /api to 127.0.0.1:3102)
bun run --cwd projects/rivne/frontend dev
```

## Verify locally

```bash
uv run ruff check projects/rivne
GENIE_AUTH_MODE=dev uv run pytest projects/rivne/backend/test_rivne.py -v
bun run --cwd projects/rivne/frontend build
bunx oxlint projects/rivne/frontend/src
```

## Export standalone single-city repository

```bash
bun scripts/export-city.ts rivne --out exports/rivne
```

This creates `exports/rivne/` containing only Rivne, the shared Apache-2.0 `packages/` closure (omitting `packages/zindi-assessment` by default to comply with Zindi private code-sharing rules), `infra/`, and legal notices (`LICENSE`, `NOTICE`, `THIRD_PARTY.md`).

## Submission dossier & pitch deck

- **12-Slide Presentation:** [Interactive HTML Deck](submission/presentation.html) · [Pure-Vector 16:9 PDF](submission/presentation.pdf)
- [Narrative proposal](submission/narrative-proposal.md)
- [Responsible AI, wartime OPSEC, and ethics plan](submission/responsible-ai-ethics.md)
- [GENIE.AI and OPEA integration architecture](submission/genie-ai-integration.md)
- [Pilot delivery roadmap and budget plan](submission/pilot-and-budget-plan.md)
- [Phase 3 pitch deck and 3-minute live demo script](submission/pitch-deck.md)
- [Submission checklist and Rules Section 7 compliance guide](submission/submission-checklist.md)

## License

Apache License 2.0. See `LICENSE`, `NOTICE`, and `THIRD_PARTY.md`.
