# Shared Architecture & Frozen Worker Contracts

This document freezes the exact seams shared by all three city submissions (`projects/pristina`, `projects/rivne`, `projects/skopje`). Each city worker owns **ONLY** `projects/<city>/` and MUST NOT modify root configs, `packages/*`, `infra/*`, `scripts/*`, `docs/*`, or `.audit/*`.

## 1. Runtime Stack (Recommended GENIE.AI + OPEA Stack, OSI-Permissive)
- **GENIE.AI OPEA Overlay (`packages/genie-overlay`, Python 3.12 / FastAPI):**
  - Pinned upstream ITU GENIE.AI commit: `0908ca9cba375af3abb3bc7c796a6dbad463bf92`.
  - Patched `language_registry.json` adding `sq` (Albanian), `sr` (Serbian), `uk` (Ukrainian), `mk` (Macedonian) across `nllb-200`, `gemma-3`, `translategemma`, and Apache-2.0 `vllm-apache`.
  - `EntityGlossary` with deterministic diacritic folding (`ë->e`, `ç->c`, `č/ć->c`, `š->s`, `ž->z`, `đ->dj`) + Cyrillic-to-Latin transliteration + exact token boundaries + ambiguity/scope/edition notices.
  - `create_genie_app(...)` exposes `/health`, `/v1/chatqna` (JSON + SSE), `/v1/dataprep/ingest_document`, `/v1/dataprep/ingest_file`, `/v1/dataprep/retract_file`, `/v1/dataprep/documents`, `/v1/documents/{id}/source`, `/v1/retrieval`, `/v1/reranking`, `/v1/languages`, `/v1/traces`, and mounts each city's `APIRouter` at `/api/domain/{city_id}`.
  - Production target: `infra/genie-ai/docker-compose.override.yaml` (ArangoDB 3.11 Apache-2.0, `ibm-granite/granite-4.1-8b` Apache-2.0, `BAAI/bge-large-en-v1.5` MIT, `BAAI/bge-reranker-v2-m3` Apache-2.0, Keycloak 26.1 Apache-2.0, VictoriaMetrics + VictoriaTraces Apache-2.0).
  - Local dev/CI mode (`GENIE_RUNTIME_MODE=local`): zero-GPU SQLite FTS5 + dense vector + graph + calibrated reranker + live `VLLM_LLM_ENDPOINT` when set or explicitly badged `local-grounded` synthesis offline.
- **Single Shared Bun BFF (`packages/genie-bff`, TypeScript / Bun 1.4.5):**
  - Started per city via `bun packages/genie-bff/src/cli.ts --manifest projects/<city>/city.manifest.json`.
  - Enforces `access_mode` (`staff_only` vs `public_with_staff_mode`), city `supported_languages` (400 on unsupported locale), OKF carrier (`authorized_graph_names`, `exclude_legacy`, `required_chat_labels`), W3C `traceparent`, and proxies `/api/domain/<city>/*` + `/api/chat` + `/api/documents/*`.
- **Shared Vue 3 UI Kit (`packages/genie-ui`, Vue 3 + Vite + TypeScript):**
  - Import `@genai-cities/genie-ui/theme.css`, `GenieChatPanel`, and `GenieBffClient`.
  - WCAG 2.1 AA contrast, >=16px body text, keyboard focus outlines, clickable citation drawer showing both English SSOT and original-language text.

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
│   ├── seed.py                  # Idempotent synthetic municipal corpus seeder (explicitly labelled synthetic!)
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
    ├── responsible-ai-ethics.md # Mapped to all 7 official IEEE/UNDP ethics resources + risk register
    ├── genie-ai-integration.md  # Concrete OPEA DAG, ArangoDB, language-registry patch, Keycloak, OTel
    ├── pilot-and-budget-plan.md # Phase 2 Sprint -> $10K Phase 3 -> $30K Phase 4 (Dec 31, 2027), zero profit
    ├── pitch-deck.md            # 10-slide Phase 3 live pitch deck + 3-minute live demo script
    └── submission-checklist.md  # Step-by-step submit guide + Rules §7 ONE-CITY warning + export-city.ts cmd
```

## 4. Non-Negotiable Compliance Rules Across ALL 3 Cities
1. **Apache 2.0 + Permissive Licenses Only:** Every new `.py` and `.ts` file starts with `# SPDX-License-Identifier: Apache-2.0` or `// SPDX-License-Identifier: Apache-2.0`. Add ZERO new npm or PyPI dependencies without coordinator approval (everything needed is already installed at root: FastAPI, Pydantic, pypdf, pdfplumber, python-docx, openpyxl, reportlab + Apache-2.0 Roboto TTFs, pyproj, ezdxf, Vue 3, Vite).
2. **Claims Honesty Tags in Submission Dossiers:** Use ONLY these four tags:
   - `PROVEN` — backed by a real artifact path, command, and output from this build
   - `BUILT_SYNTHETIC` — runs on clearly labelled synthetic municipal fixtures (never phrased as real municipal data!)
   - `PHASE2_DATA` — depends on municipal sprint data, formats, thresholds, or expert validation
   - `PHASE4_PILOT` — outcome metrics measured only during piloting (NEVER invent percentages like "saves 60% of time"!)
3. **Official Rules §16(B) & §16(E):**
   - ZERO real PII emails/names/phones in code, seed fixtures, or submission docs. Use `[FILL_IN: ...]` slots for team capability sections.
   - ZERO third-party commercial cloud/bank/supplier/contractor brand names (say "GPU cloud instance", never AWS/GCP/Azure; never name commercial banks or contractors).
4. **Unslopped Prose (`unslop` skill):** Write concise, declarative technical prose. No AI filler words (delve, foster, pivotal, showcase, vibrant, tapestry, utilize, leverage), no em dashes, no generic claims that could fit any other project.
5. **Single-City Export Discipline (Official Rules §7):** Every `submission-checklist.md` MUST instruct the team to submit **ONLY ONE** city and export ONLY that city via `bun scripts/export-city.ts <city>` before linking a portfolio/repository URL.
