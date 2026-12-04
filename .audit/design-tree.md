# Design Tree (Adapted `t3-grill` — Multi-Model Autonomous Grilling)

This document tracks the architectural and submission design tree across grill rounds with **Fable** (`claude-fable-5-2`), **Sol** (`gpt-6.2-sol`), and **Opus** (`claude-opus-5-5`).

## Status Legend
- `[FRONTIER]` — Active unsettled decision being grilled in the current round
- `[SETTLED]` — Decided with multi-model critique recorded in `.audit/genai-for-good.tsv`
- `[DOWNSTREAM]` — Unblocked once its parent frontier settles

---

## Frontier 1 (Grill Round 1 — Fable + Sol)

### D1. Monorepo Layout & Polyglot Runtime Strategy `[FRONTIER]`
- **Proposal:**
  - Monorepo using **Bun workspaces** (for TypeScript BFF, Vue 3 frontends, shared SDK, verification scripts) + **uv Python workspace** (for GENIE.AI OPEA microservices overlay, domain Python services, Zindi pipeline).
  - Directory layout:
    - `packages/genie-overlay/` (Python 3.11+ GENIE.AI OPEA overlay: `chatqna`, `dataprep`, `retriever`, `reranker`, `language_registry`, `tracing`, `auth`, `local_store` + `arango_store`, `llm_provider`)
    - `packages/genie-sdk/` (TypeScript/Bun shared BFF router, SSE streaming proxy, OIDC/dev auth middleware, W3C `traceparent`, shared Vue 3 `gov-chat` UI components & theme)
    - `packages/zindi-assessment/` (Shared Phase 1 Step 1 Zindi ML technical assessment pipeline + notebook + evaluator)
    - `infra/` (GENIE.AI Docker Compose overlay, Keycloak realm JSONs, VictoriaMetrics/Grafana dashboards, offline `document-translation` CLI)
    - `projects/pristina/`, `projects/rivne/`, `projects/skopje/` (each self-contained: `backend/` Python OPEA extension + Bun BFF, `frontend/` Vue 3 SPA, `data/` synthetic municipal seed corpus, `docker-compose.yml`, `submission/` complete IEEE dossier)
    - `scripts/` (`audit-licenses.ts`, `audit-submissions.ts`, `verify-all.ts`)
- **Open tradeoffs to grill:**
  1. Should each city have its own thin Bun BFF + Python FastAPI OPEA service, OR should the Bun BFF sit as a single shared service parameterized by city config while each city owns its Python domain microservice + Vue 3 SPA? (Balance between clean standalone "submit just 1 project" extractability vs. zero duplication.)
  2. How do we make each `projects/<city>/` **trivially extractable** into a standalone Apache 2.0 repo when the user picks 1 city to submit, without breaking monorepo sharing?

### D2. GENIE.AI Fidelity vs. Local Zero-GPU Runnability `[FRONTIER]`
- **Proposal:**
  - Implement exact GENIE.AI wire contracts (`/v1/chatqna` SSE + metadata `source_documents`, `retrieval_confidence_score`, `confidence_score`, `is_grounded`, `query_translation_status`; `/v1/dataprep/ingest_file` + `/v1/dataprep/retract_file`; `search_start` `chunk::labels:...::graphs:...::no_legacy:`; JWKS validator without `azp`; W3C `traceparent`).
  - Dual runtime backend controlled by `GENIE_RUNTIME_MODE=local|opea`:
    - `opea` (production): targets real ArangoDB + TEI + vLLM + Keycloak + VictoriaTraces via `infra/genie-ai/docker-compose.override.yaml`.
    - `local` (default dev/demo/CI): in-process SQLite FTS5 + dense TF-IDF/hashed-embedding hybrid RRF + graph edges + calibrated reranker + deterministic grounded synthesizer (or live Ollama/vLLM via `VLLM_LLM_ENDPOINT` when set!).
  - Ship upstream-compatible `language-registry.json` extension adding `sq`, `sr`, `uk`, `mk` (`nllb-200`, `gemma-3`, `translategemma`) + offline `document-translation` CLI preserving GENIE.AI's English SSOT (`text_en` BM25 invariant).
- **Open tradeoffs to grill:**
  1. Does dual-mode (`local` vs `opea`) risk "fake AI" criticism if judges run it locally without a GPU, OR is a clean OpenAI-compatible `VLLM_LLM_ENDPOINT` + explicit `deterministic-grounded` offline mode (clearly surfaced in UI/API telemetry) the strongest engineering choice?
  2. For Pristina (`sq`/`sr`/`en`), Rivne (`uk`/`en`), and Skopje (`mk`/`sq`/`en`), what are the subtle failure modes of GENIE.AI's English-SSOT pipeline on Cyrillic/Albanian municipal proper nouns (street names, neighborhood names like *Bregu i Diellit*, *Veternik*, *Centar*, *Karpoš*, Ukrainian *DBN V.2.6-31* / *OSBB*, Macedonian *Зелен катастар*) and how should our overlay handle them?

### D3. Zindi Phase 1 Technical Assessment Architecture (≤3B Model Rule) `[FRONTIER]`
- **Proposal:**
  - Primary model: **`Qwen/Qwen3.5-2B`** (2,274,069,824 params, strictly ≤ 3B, Apache 2.0, ungated, native `image-text-to-text` multimodal for maps/scans/plans!).
  - Configurable alternatives: `ibm-granite/granite-3.3-2b-instruct` (2.53B, Apache 2.0) and `Qwen/Qwen3-1.7B` (2.03B, Apache 2.0).
  - Non-generative deterministic tool layer (permitted by Zindi rules): `pypdf` + `pdfplumber` (PDF text/tables), `openpyxl`/`pandas` (XLSX/CSV), `shapely` + `pyproj` (GeoJSON/spatial joins/distances/areas/buffers), hybrid BM25 + `BAAI/bge-large-en-v1.5` + `BAAI/bge-reranker-v2-m3` retrieval, Python AST-safe calculator.
  - Hard runtime `BudgetTracker` raising before call #16 or token #12,001 per question (with thinking-token budget cap so reasoning never blows the 12,000-token ceiling!).
  - Deliverable: clean Python package + self-contained `ZindiSubmission.ipynb` (zero custom packages per Zindi rule: "Custom packages in your submission notebook will not be accepted" — inlined stdlib + standard PyPI packages!) + local verifier for `SampleSubmission.md` format and rubric (`0.8 * correctness + 0.2 * correctness * evidence`).
- **Open tradeoffs to grill:**
  1. Notice Zindi's rule: `"Custom packages in your submission notebook will not be accepted."` How should we structure `packages/zindi-assessment` so we have clean modular code in the monorepo AND a script that generates/verifies a 100% self-contained `ZindiSubmission.ipynb` with zero custom package imports?
  2. Notice `Qwen/Qwen3.5-2B` is newer (`qwen3_5` architecture) — what `transformers` / `vllm` version risk exists on standard Kaggle/Colab/Zindi reviewer environments, and should we design a rock-solid model adapter supporting both `Qwen/Qwen3.5-2B` (multimodal) and `Qwen/Qwen3-1.7B` / `ibm-granite/granite-3.3-2b-instruct` (widely supported)?
  3. Because we do NOT have the gated Zindi `Train.csv`/`Test.csv`/`SampleSubmission.md` files (no login bypass!), how do we design the schema adapter and synthetic case pack so the user can drop real Zindi files in with minimal/zero edits?

### D4. Testing, Licensing & Verification Gates `[FRONTIER]`
- **Proposal:**
  - Follow `tests/SKILL.md` and `tests/setup.md`:
    - TypeScript: `oxlint` (`.oxlintrc.json`), `bun check` (`typecheck` script, `types: ["bun"]`), `bun test` for decision-rule logic tests only (no browser/UI/wiring tests).
    - Python: `ruff check` + `pytest` for domain invariants & contract tests only (e.g. Rivne DBN energy formulas, Zindi 15-call/12k-token budget guard, GENIE.AI label-contract encode/decode, Skopje GIS matching & human-approval gate, Pristina non-recommendation guardrail).
    - Live verification: actually start each app's backend + BFF + Vite/Vue frontend and verify real HTTP flows, SSE streaming, PDF export, GeoJSON export, and UI rendering (using `preview_*` ONLY if asked — wait: user didn't ask for browser preview, so verify via real HTTP API + Vite build + headless checks or real curl/bun scripts; wait let's check `poteto-mode` vs T3 browser rules!).
  - Automated license audit (`scripts/audit-licenses.ts`): inspect every `package.json` / `bun.lock` / `pyproject.toml` / `uv.lock` dependency license and fail on ANY copyleft (GPL/AGPL/LGPL) or non-OSI license.

---

## Frontier 2 (Grill Round 2 — Opus, after Frontier 1 settles) `[DOWNSTREAM]`
- D5. Pristina MVP + Optional Feature Boundaries, Non-Recommendation Guardrail & Corpus Design
- D6. Rivne Deterministic Calculation Engine (DBN V.2.6-31), Data Provenance Tiers, Wartime Resilience & PDF Report
- D7. Skopje Document/DXF Extraction, Green Cadastre GeoJSON Matching Uncertainty & Internal Staff-Only Approval Workflow
- D8. Narrative Proposal Strategy (Scoring 95%+ on 35/25/20/20 Rubric), Responsible AI Dossier & $10K/$30K Budgets
