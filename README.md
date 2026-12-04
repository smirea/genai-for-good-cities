# GenAI for Good Challenge: Cities Edition (3-City Evaluation Monorepo)

Apache-2.0 monorepo implementing the recommended **GENIE.AI + OPEA** stack, the shared **Phase 1 Zindi Technical Assessment**, and complete, unsubmitted submission packages for all three IEEE Humanitarian Technologies × UNDP city use cases (**Pristina¹**, **Rivne**, **Skopje**).

> **Important (Official Rules §7 & §16):** Each team may submit **ONLY ONE** application for **ONE** Use Case. Keep this 3-city monorepo private while deciding. Once you pick one city, export ONLY that city into a standalone Apache-2.0 repository with `bun scripts/export-city.ts <pristina|rivne|skopje>`. Nothing in this repository has been submitted to Zindi or the IEEE Funding Portal.

---

## TL;DR

- **Challenge:** [IEEE Humanitarian Technologies × UNDP GenAI for Good Challenge: Cities Edition](https://ieeeht.org/get-involved/funding-opportunities/genai-for-good/) (up to **$40,000 USD** per winning track: **$10,000** Phase 3 prototype grant for 9 Finalists + up to **$30,000** Phase 4 pilot award for 3 Winners through **31 December 2027**).
- **Deadline (BOTH portals):** **13 December 2026, 23:59 EST** (`2026-12-14T04:59:00Z` on Zindi).
- **Phase 1 Gate #1 — Zindi Technical Assessment:** Top 100 provisional teams advance to panel review. Strict limits: **1 generative model <= 3.0B parameters**, **<= 15 calls**, **<= 12,000 generated tokens/question**, open-source tools only, zero custom packages in notebook. Ready at [packages/zindi-assessment/notebooks/ZindiSubmission.ipynb](packages/zindi-assessment/notebooks/ZindiSubmission.ipynb).
- **Phase 1 Gate #2 — IEEE Funding Portal Narrative:** Scored on Technical Approach (35%), Impact Potential (25%), Use Case Alignment (20%), and Team Capability (20%). Complete 6-document dossiers live in `projects/<city>/submission/`.
- **GENIE.AI Upstream Gap Solved:** Upstream ITU GENIE.AI (`0908ca9c`, 41 languages) omits all four pilot languages (`sq`, `sr`, `uk`, `mk`). Our shared overlay (`packages/genie-overlay`) ships the upstream-compatible `language_registry.json` patch, entity-safe English SSOT glossary, and OSI-permissive Docker Compose override (pinning ArangoDB 3.11 Apache-2.0, Apache-2.0 Granite/Qwen models, Apache-2.0 VictoriaMetrics/VictoriaTraces, and Apache-2.0 Roboto TTF fonts; zero GPL/AGPL/LGPL/CC-BY-NC dependencies).

---

## Choose ONE City: Side-by-Side Comparison

Full analysis and pre-submission schedule: [docs/city-comparison.md](docs/city-comparison.md) and [docs/submission-playbook.md](docs/submission-playbook.md).

| City Track | Languages | Access Model (v1) | Key Verified Capabilities (`BUILT_SYNTHETIC` / `PROVEN`) | Standalone Export |
| --- | --- | --- | --- | --- |
| **[Pristina, Kosovo¹](projects/pristina/README.md)** — Transit Route Planning | `sq`, `sr` (Latin+Cyrillic), `en` | `staff_only` (Mobility Dept.) | Trilingual entity-safe GENIE.AI chat, deterministic route-review & `demand_mismatch` coverage-gap flags, stale-GPS `insufficient_evidence`, dual-pass `en`/`sq`/`sr` non-recommendation guard, `k >= 5` feedback dashboard, Cyrillic/Albanian PDF Evidence Brief | `bun scripts/export-city.ts pristina` |
| **[Rivne, Ukraine](projects/rivne/README.md)** — Energy Advisory | `uk`, `en` (no `ru`) | `public_with_staff_mode` (anonymous capability token + authenticated advisors) | Guided building profile (HOA, SME premises, municipal) rejecting industrial process audits (422), 4-tier provenance, deterministic `DBN V.2.6-31:2021` engine with dual Owner + Municipal fiscal payback, 409 stale-report lock, Ukrainian Cyrillic PDF report | `bun scripts/export-city.ts rivne` |
| **[Skopje, North Macedonia](projects/skopje/README.md)** — Green Infrastructure | `mk`, `sq`, `en` | `staff_only` (PE Parks & Greenery, no public app in v1) | Macedonian/Albanian permit & experimental DXF extractor with investor PII redaction & permit dedup, `(КО, КП)` parcel ambiguity detection, 403/409/422 approval gates keeping Cadastre byte-identical, separate anti-greenwashing Obligations register, `/spatial/near`, RFC 7946 GeoJSON export, approved-only chat (`review_status_approved`) | `bun scripts/export-city.ts skopje` |

---

## Repository Structure

```
.
├── packages/
│   ├── genie-overlay/        # Python GENIE.AI OPEA overlay (chatqna, dataprep, retriever, reranker,
│   │                         # language_registry.json + sq/sr/uk/mk patch, EntityGlossary, pyproj geo, JWKS auth)
│   ├── genie-bff/            # Single shared Bun BFF parameterized by projects/<city>/city.manifest.json
│   ├── genie-ui/             # Shared Vue 3 WCAG 2.1 AA gov-chat UI kit & SSE client
│   └── zindi-assessment/     # Phase 1 Zindi <=3B pipeline, pre-inference budget guard & zero-custom-pkg notebook
├── infra/
│   ├── genie-ai/             # Pinned upstream ITU GENIE.AI Compose override (OSI-permissive profile)
│   ├── keycloak/             # Keycloak OIDC realm template for all municipal roles
│   ├── observability/        # Apache-2.0 OpenTelemetry Collector -> VictoriaMetrics & VictoriaTraces
│   └── document-translation/ # Operator offline English-SSOT preprocessing CLI
├── projects/
│   ├── pristina/             # Complete backend + Vue 3 SPA + 6-doc IEEE submission dossier
│   ├── rivne/                # Complete backend + Vue 3 SPA + 6-doc IEEE submission dossier
│   └── skopje/               # Complete backend + Vue 3 SPA + 6-doc IEEE submission dossier
├── docs/                     # Challenge ground truth, frozen architecture/specs, comparison & submission playbook
├── scripts/                  # audit-licenses.ts, audit-submissions.ts, export-city.ts, start-city.ts, verify-all.ts
├── .audit/                   # poteto-mode todolist, show-me-your-work decision trail TSV, design tree & learnings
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
bun scripts/verify-all.ts        # oxlint, bun check, bun test, ruff, pytest (40 tests), license & submission audits
bun scripts/smoke-cities.ts      # boots all 3 real OPEA + BFF stacks and exercises live APIs & PDF/GeoJSON exports
bun scripts/verify-export.ts     # exports all 3 cities into isolated temp dirs and verifies standalone build + tests
```

### Run Any City Locally (One Command)
```bash
bun scripts/start-city.ts pristina   # Web UI http://127.0.0.1:5101 | BFF :3101 | OPEA :8101
bun scripts/start-city.ts rivne      # Web UI http://127.0.0.1:5102 | BFF :3102 | OPEA :8102
bun scripts/start-city.ts skopje     # Web UI http://127.0.0.1:5103 | BFF :3103 | OPEA :8103
```

### Export ONE City for Submission
```bash
bun scripts/export-city.ts <pristina|rivne|skopje> --out ~/code/genai-for-good-<city>
```

---

## Audit Trail & Decision History

This monorepo was built using `poteto-mode` with multi-model rotating design grills (**Sol** → **Opus** → **Fable**) and dedicated per-city `neon` implementation workers. Review the full append-only decision trail at [.audit/genai-for-good.tsv](.audit/genai-for-good.tsv), the master checklist at [.audit/genai-for-good.todo.md](.audit/genai-for-good.todo.md), and cross-project engineering learnings at [.audit/learnings.md](.audit/learnings.md).

<sub>¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).</sub>
