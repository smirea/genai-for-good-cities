# GenAI for Good Challenge: Cities Edition (3-City Evaluation Monorepo)

Apache-2.0 monorepo implementing a wire-compatible **GENIE.AI + OPEA** overlay profile, the shared **Phase 1 Zindi Technical Assessment** pipeline, and complete, unsubmitted submission packages (6-document dossiers, live-engine SVG charts, and 12-slide 16:9 HTML/PDF pitch decks) for all three IEEE Humanitarian Technologies x UNDP city use cases (**Pristina¹**, **Rivne**, **Skopje**).

## Run Any City Immediately (Auto-Opens Web UI)

Run one command from the repository root (`uv sync && bun install` once first). Each command boots OPEA FastAPI + Shared Bun BFF + Vue 3 SPA (with `GENIE_AUTH_MODE=dev` and **English (`en`)** as the default UI language, plus one-click local language pills) and **automatically opens the Web UI in your browser** once ready (pass `--no-open` to skip opening the browser):

```bash
bun run pristina             # Opens http://127.0.0.1:5101 (EN default | SQ | SR)
bun run rivne                # Opens http://127.0.0.1:5102 (EN default | UK)
bun run skopje               # Opens http://127.0.0.1:5103 (EN default | MK | SQ)

# Skip auto-opening the browser:
bun run pristina --no-open
```

> **Important (Official Rules §7 & §16):** Each team may submit **ONLY ONE** application for **ONE** Use Case. Keep this 3-city monorepo private while deciding. Once you pick one city, export ONLY that city into a standalone Apache-2.0 repository with `bun scripts/export-city.ts <pristina|rivne|skopje>` (which excludes `packages/zindi-assessment` by default to comply with Zindi private code-sharing rules). Do not publish any prototype repository publicly before submission without written organizer confirmation under Official Rules §16. Nothing in this repository has been submitted to Zindi or the IEEE Funding Portal.

---

## TL;DR

- **Challenge:** [IEEE Humanitarian Technologies x UNDP GenAI for Good Challenge: Cities Edition](https://ieeeht.org/get-involved/funding-opportunities/genai-for-good/) (up to **$40,000 USD** per winning track: **$10,000** Phase 3 prototype grant for 9 Finalists + up to **$30,000** Phase 4 pilot award for 3 Winners through **31 December 2027**).
- **Deadline (BOTH portals):** **13 December 2026, 23:59 EST** (`2026-12-14T04:59:00Z` on Zindi).
- **Phase 1 Gate #1 (Zindi Technical Assessment):** Top 100 provisional teams advance to panel review. Strict limits: **1 generative model <= 3.0B parameters**, **<= 15 calls**, **<= 12,000 generated tokens/question**, open-source tools only, zero custom packages in notebook. Ready at [packages/zindi-assessment/notebooks/ZindiSubmission.ipynb](packages/zindi-assessment/notebooks/ZindiSubmission.ipynb) (generates `Submission.md`).
- **Phase 1 Gate #2 (IEEE Funding Portal Narrative):** Scored on Technical Approach (35%), Impact Potential (25%), Use Case Alignment (20%), and Team Capability (20%). Complete 6-document dossiers live in `projects/<city>/submission/`.
- **GENIE.AI Upstream Gap Solved:** Upstream ITU GENIE.AI (`0908ca9c`, 41 languages) omits all four pilot languages (`sq`, `sr`, `uk`, `mk`). Our wire-compatible overlay (`packages/genie-overlay`) ships an upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`, verified with `git apply --check`), an entity-safe English SSOT glossary, and a Compose override (`infra/genie-ai/docker-compose.override.yaml`, verified via `docker compose config`) that pins `arango-vector-db` to `arangodb:3.11.14` (Apache-2.0) alongside Apache-2.0 Granite/Qwen models, Apache-2.0 VictoriaMetrics/VictoriaTraces, and Apache-2.0 Roboto TTF fonts with zero GPL/AGPL/LGPL/CC-BY-NC dependencies. Live GPU Compose and ArangoDB cluster execution remain Phase 3/4 targets not yet booted locally.

---

## Choose ONE City: Side-by-Side Comparison

![GenAI for Good Cities Edition — 3-City Evaluation Matrix](docs/assets/city-rubric-comparison.svg)

Full analysis and pre-submission schedule: [docs/city-comparison.md](docs/city-comparison.md) and [docs/submission-playbook.md](docs/submission-playbook.md).

| City Track | Languages | Pitch Deck | Key Verified Capabilities (`BUILT_SYNTHETIC` / `PROVEN`) | Standalone Export |
| --- | --- | --- | --- | --- |
| **[Pristina, Kosovo¹](projects/pristina/README.md):** Transit Route Planning | `en` (default), `sq`, `sr` (Latn+Cyrl) | [HTML](projects/pristina/submission/presentation.html) · [PDF](projects/pristina/submission/presentation.pdf) | Trilingual entity-safe GENIE.AI chat, 6 deterministic flag families (`headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence`, `demand_mismatch`, `coverage_concern_demand_unknown`), immutable revisions with HTTP 409 CAS, dual-pass `en`/`sq`/`sr` directive guard, unified `k >= 5` suppression, Monday Committee Packet PDF, zero-border schematic | `bun scripts/export-city.ts pristina` |
| **[Rivne, Ukraine](projects/rivne/README.md):** Energy Advisory | `en` (default), `uk` (no `ru`) | [HTML](projects/rivne/submission/presentation.html) · [PDF](projects/rivne/submission/presentation.pdf) | Guided & free-text building profile (HOA, SME premises, municipal) rejecting industrial process audits (422), 4-tier provenance, deterministic `DBN V.2.6-31:2021` Zone I heat-balance engine with dual Owner + Municipal fiscal payback, grant sensitivity, 409 stale-report lock, profile-scoped chat with post-translation numeric check, Ukrainian Cyrillic PDF report | `bun scripts/export-city.ts rivne` |
| **[Skopje, North Macedonia](projects/skopje/README.md):** Green Infrastructure | `en` (default), `mk`, `sq` | [HTML](projects/skopje/submission/presentation.html) · [PDF](projects/skopje/submission/presentation.pdf) | Macedonian/Albanian permit & experimental DXF extractor with fail-closed investor PII redaction & permit dedup, `(КО, КП)` parcel ambiguity detection, 403/409/422 approval gates keeping Cadastre byte-identical, separate anti-greenwashing Obligations register with partial-overdue tracking, transactional chat-index outbox, `EPSG:32634` polygon-edge `/spatial/near`, 3 QGIS GeoJSON layers, approved-only chat (`review_status_approved`) | `bun scripts/export-city.ts skopje` |

---

## Repository Structure

```
.
├── packages/
│   ├── genie-overlay/        # Wire-compatible GENIE.AI OPEA overlay (chatqna, dataprep, retriever, reranker,
│   │                         # language_registry.json + sq/sr/uk/mk patch, EntityGlossary, pyproj geo, JWKS auth)
│   ├── genie-bff/            # Single shared Bun BFF parameterized by projects/<city>/city.manifest.json
│   ├── genie-ui/             # Shared Vue 3 WCAG 2.1 AA gov-chat UI kit & SSE client
│   └── zindi-assessment/     # Phase 1 Zindi <=3B pipeline, SQLite/Geo/BM25/OCR tools & zero-custom-pkg notebook
├── infra/
│   ├── genie-ai/             # Pinned upstream ITU GENIE.AI patch + Compose override (OSI-permissive profile)
│   ├── keycloak/             # Keycloak OIDC realm template with city_scope mapper & municipal roles
│   ├── observability/        # Apache-2.0 OpenTelemetry Collector -> VictoriaMetrics & VictoriaTraces
│   └── document-translation/ # Operator offline English-SSOT preprocessing CLI
├── projects/
│   ├── pristina/             # Complete backend + Vue 3 SPA + 6-doc IEEE submission dossier
│   ├── rivne/                # Complete backend + Vue 3 SPA + 6-doc IEEE submission dossier
│   └── skopje/               # Complete backend + Vue 3 SPA + 6-doc IEEE submission dossier
├── docs/                     # Challenge ground truth, frozen architecture/specs, comparison & submission playbook
├── scripts/                  # audit-licenses.ts, audit-submissions.ts, export-city.ts, start-city.ts, verify-all.ts
├── .audit/                   # Decision trail TSV, master checklist, design tree & learnings
├── LICENSE / NOTICE / THIRD_PARTY.md
```

---

## Quickstart

### Prerequisites
- [Bun](https://bun.sh) `1.4.5` (`.bun-version`)
- [uv](https://docs.astral.sh/uv/) with Python `3.12` (`.python-version`)

### Install & Verify Everything
```bash
uv sync
bun install
bun scripts/verify-all.ts        # oxlint, bun check, bun test (3 tests), ruff, pytest (63 tests), license & submission audits
bun scripts/smoke-cities.ts      # boots all 3 real OPEA + BFF stacks and exercises live APIs & PDF/GeoJSON exports
bun scripts/verify-export.ts     # exports all 3 cities into isolated temp dirs and verifies standalone build + tests + zero cross-city leakage
```

### Run Any City Locally (One Command)
`bun run <city>` (backed by `scripts/start-city.ts`) sets `GENIE_AUTH_MODE=dev` automatically for local testing and opens the Web UI once all three services answer (production deployments require `GENIE_AUTH_MODE=keycloak`):
```bash
bun run pristina [--no-open]   # Web UI http://127.0.0.1:5101 | BFF :3101 | OPEA :8101
bun run rivne [--no-open]      # Web UI http://127.0.0.1:5102 | BFF :3102 | OPEA :8102
bun run skopje [--no-open]     # Web UI http://127.0.0.1:5103 | BFF :3103 | OPEA :8103
bun run visuals:generate       # Regenerates all 16 live-engine SVGs + 3 HTML/PDF pitch decks
```

### Export ONE City for Submission
```bash
bun scripts/export-city.ts <pristina|rivne|skopje> --out exports/<city>
```
`packages/zindi-assessment` is omitted from single-city exports by default so Zindi assessment code stays private. Pass `--include-zindi` only for private internal packaging.

---

## Audit Trail & Decision History

This monorepo was built and hardened through multi-model rotating design grills and three adversarial council review rounds (**Grok**, **Fable**, **Sol**, **Neon**), followed by dedicated **Sol** code reviews. Review the append-only decision trail at [.audit/genai-for-good.tsv](.audit/genai-for-good.tsv), the master checklist at [.audit/genai-for-good.todo.md](.audit/genai-for-good.todo.md), and cross-project engineering learnings at [.audit/learnings.md](.audit/learnings.md).

<sub>¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).</sub>
