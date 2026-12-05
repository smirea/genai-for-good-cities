# Shared Architecture & Frozen Component Contracts

This document defines the exact interfaces shared by all three city implementations (`projects/pristina`, `projects/rivne`, `projects/skopje`).

## 1. Runtime Stack (Wire-Compatible GENIE.AI + OPEA Profile, OSI-Permissive)
- **GENIE.AI OPEA Overlay (`packages/genie-overlay`, Python 3.12 / FastAPI):**
  - Pinned upstream ITU GENIE.AI commit: `0908ca9cba375af3abb3bc7c796a6dbad463bf92`.
  - Upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`, verified with `git apply --check`) adds `sq` (Albanian), `sr` (Serbian), `uk` (Ukrainian), and `mk` (Macedonian) across `nllb-200`, `gemma-3`, `translategemma`, and Apache-2.0 `vllm-apache` in upstream's 41-language `language_registry.json`.
  - `EntityGlossary` performs deterministic diacritic folding (`ë->e`, `ç->c`, `č/ć->c`, `š->s`, `ž->z`, `đ->dj`), Cyrillic-to-Latin transliteration, exact token boundaries, and ambiguity/scope/edition notices before query translation.
  - `create_genie_app(...)` exposes wire-compatible endpoints: `/health`, `/v1/chatqna` (JSON + SSE), `/v1/dataprep/ingest_document`, `/v1/dataprep/ingest_file`, `/v1/dataprep/retract_file`, `/v1/dataprep/documents`, `/v1/documents/{id}/source`, `/v1/retrieval`, `/v1/reranking`, `/v1/translate/markdown`, `/v1/languages`, `/v1/traces`, and mounts each city's `APIRouter` at `/api/domain/{city_id}`.
  - Production target: `infra/genie-ai/docker-compose.override.yaml` layers over upstream `docker-compose.yaml` (verified via `docker compose config`), pinning `arango-vector-db` to `arangodb:3.11.14` (Apache-2.0) alongside `ibm-granite/granite-4.1-8b` (Apache-2.0), `BAAI/bge-large-en-v1.5` (MIT), `BAAI/bge-reranker-v2-m3` (Apache-2.0), Keycloak `26.8.2` (Apache-2.0), OpenTelemetry Collector `0.152.0` (Apache-2.0), VictoriaMetrics `v1.138.0` (Apache-2.0), and VictoriaTraces `v0.9.2` (Apache-2.0). Live GPU Compose and ArangoDB cluster execution are Phase 3/4 targets not yet booted locally.
  - Local dev/CI mode (`GENIE_RUNTIME_MODE=local`): zero-GPU SQLite FTS5 + dense vector + graph + rank-decay retrieval band (`high >= 0.72`, `moderate >= 0.45`, switching to live TEI `BAAI/bge-reranker-v2-m3` when configured) + live `VLLM_LLM_ENDPOINT` when set or explicitly badged `local-grounded` synthesis offline.
- **Single Shared Bun BFF (`packages/genie-bff`, TypeScript / Bun 1.4.5):**
  - Started per city via `GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/<city>/city.manifest.json` (or `GENIE_AUTH_MODE=keycloak` with `KEYCLOAK_INTERNAL_URL`, `KEYCLOAK_ISSUER_URL`, and `KEYCLOAK_REALM` in production).
  - Enforces fail-closed `GENIE_AUTH_MODE`, `city_scope` JWT claim matching, `access_mode` (`staff_only` vs `public_with_staff_mode`), city `supported_languages` on both `/api/chat` and `/api/translate/markdown` (400 on unsupported locale), OKF carrier (`authorized_graph_names`, `exclude_legacy`, `required_chat_labels`), W3C `traceparent`, and proxies `/api/domain/<city>/*` + `/api/chat` + `/api/documents/*`.
- **Shared Vue 3 UI Kit (`packages/genie-ui`, Vue 3 + Vite + TypeScript):**
  - Exports `@genai-cities/genie-ui/theme.css`, `GenieChatPanel`, `GenieBffClient`, and localized `ChatLabels`.
  - Targets WCAG 2.1 AA contrast (pending independent Phase 3 accessibility audit), >=16px body text, keyboard focus outlines, localized chat chrome, and clickable citation drawer showing both English SSOT and original-language text.

## 2. Port Allocation (Non-Overlapping)
| City | OPEA FastAPI (`ports.opea`) | Bun BFF (`ports.bff`) | Vite Vue 3 (`ports.frontend`) |
| --- | --- | --- | --- |
| `pristina` | `8101` | `3101` | `5101` |
| `rivne` | `8102` | `3102` | `5102` |
| `skopje` | `8103` | `3103` | `5103` |

## 3. Required City Directory Layout (`projects/<city>/`)
```
projects/<city>/
├── README.md                    # Standalone city README (promoted to root on export-city.ts)
├── city.manifest.json           # Validated by packages/genie-bff/src/manifest.ts
├── backend/
│   ├── __init__.py
│   ├── app.py                   # Exposes module-level FastAPI `app` + `build_app(db_path=...)`
│   ├── domain.py                # Deterministic domain logic + Pydantic models + EntityGlossary
│   ├── seed.py                  # Idempotent synthetic municipal corpus seeder (explicitly labelled synthetic)
│   └── test_<city>.py           # Fast pytest decision-rule tests (milliseconds, in-process)
├── frontend/
│   ├── package.json             # Vite + Vue 3 SPA depending on @genai-cities/genie-ui
│   ├── index.html
│   ├── vite.config.ts           # Proxies /api to http://127.0.0.1:<bff_port>
│   └── src/
│       ├── main.ts
│       ├── App.vue              # Clean, WCAG 2.1 AA, mobile+desktop responsive Vue 3 app
│       └── locales.ts           # Real localized UI copy for every city language
└── submission/
    ├── narrative-proposal.md    # 4 official IEEE Funding Portal rubric sections (20/25/20/35)
    ├── responsible-ai-ethics.md # Mapped to the 7 official Challenge Ethics Resources + supplemental controls
    ├── genie-ai-integration.md  # Concrete OPEA DAG, ArangoDB 3.11 override, language patch, Keycloak, OTel
    ├── pilot-and-budget-plan.md # Phase 2 Sprint -> $10K Phase 3 -> $30K Phase 4 (Dec 31, 2027), zero profit
    ├── pitch-deck.md            # 10-slide Phase 3 live pitch deck + 3-minute live demo script
    └── submission-checklist.md  # Step-by-step submit guide + Rules §7 ONE-CITY warning + export-city.ts cmd
```

## 4. Non-Negotiable Compliance Rules Across ALL 3 Cities
1. **Apache 2.0 + Permissive Licenses Only:** Every `.py` and `.ts` file starts with an `Apache-2.0` SPDX header. Zero GPL, AGPL, LGPL, or CC-BY-NC dependencies are bundled (verified via `bun scripts/audit-licenses.ts --check` and `THIRD_PARTY.md`).
2. **Claims Honesty Tags in Submission Dossiers:** Use ONLY these four tags:
   - `PROVEN`: backed by a real artifact path, command, and output from this build
   - `BUILT_SYNTHETIC`: runs on clearly labelled synthetic municipal fixtures (never phrased as real municipal data)
   - `PHASE2_DATA`: depends on municipal sprint data, formats, thresholds, or expert validation
   - `PHASE4_PILOT`: outcome metrics measured only during piloting (never fabricate pilot impact percentages)
3. **Official Rules §16(B) & §16(E):**
   - ZERO real PII emails/names/phones in code, seed fixtures, or submission docs. Use `[FILL_IN: ...]` slots for team capability sections.
   - ZERO commercial cloud, bank, supplier, or contractor brand names (say "GPU cloud instance", never commercial hyperscalers, banks, or contractors). Prepare a brand-neutral portal text variant pending organizer guidance on §16(E) for open-source tool names.
4. **Unslopped Prose:** Write concise, declarative technical prose with zero filler and zero em/en dashes.
5. **Single-City Export Discipline (Official Rules §7):** Every `submission-checklist.md` instructs the team to submit **ONLY ONE** city and export ONLY that city via `bun scripts/export-city.ts <city> --out exports/<city>` (excluding `packages/zindi-assessment` by default) while keeping the repository private until organizer confirmation under §16.
