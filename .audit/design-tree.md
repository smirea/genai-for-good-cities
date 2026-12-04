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

## Frontier 2 — `[SETTLED]` (Grilled by Opus, 2026-12-04)

All Frontier 2 specifications are frozen in `docs/architecture.md`, `docs/specs/pristina.md`, `docs/specs/rivne.md`, and `docs/specs/skopje.md`. Key Opus-driven settlements:
- **D5 Pristina `[SETTLED]`:** Added `demand_mismatch` coverage-gap flag family (Fatlume's underserved edge neighborhood), added `GET /flags/{id}/brief?format=md|pdf` (Gent's evidence brief), cut `GET /cross-department` into a chat `::labels:permitting` toggle, dual-pass English + `sq`/`sr` directive validator, Serbian Latin+Cyrillic first-class, `insufficient_evidence` on stale GPS, small-count suppression (`k>=5`), UNSCR 1244 footnote on every surface, municipal scope notice on Fushë Kosovë.
- **D6 Rivne `[SETTLED]`:** Public anonymous profile + capability token (NO Keycloak login for residents!) + authenticated `energy_advisor` mode appending `advisor_verified` without overwriting `user_reported`; immutable `scenario_run` with `inputs_hash` + `catalogue_version` + `GET /scenario-runs/{run_id}/report?format=pdf|md|json` (409 on stale edit); BOTH owner (subsidized tariff) & municipal fiscal (actual cost) payback perspectives with low/mid/high ranges; `1 Gcal = 1.163 MWh`, SME critical-load kW boundary rejecting production-process audits (422); NO `ru` locale (400); no brand/bank/contractor names; wartime OPSEC (optional fictional address, no location-linked resilience aggregates, never modify municipal `ЦТП`).
- **D7 Skopje `[SETTLED]`:** Separate `obligations` register (`planned -> executed -> verified`) from official `cadastre` (anti-greenwashing!); chat gated to `::labels:review_status_approved`; added `GET /spatial/near?lon&lat&r` and `GET /obligations`; merged review/approve into `POST /proposals/{id}/decision` with manifest-driven `approver_roles` and strict 403/409/422 gates leaving Cadastre byte-identical; all 10 Skopje municipalities (`mk-Cyrl`/`mk-Latn`/`sq`), `(КО, КП)` parcel key, botanical genus discipline (`липа` -> *Tilia spp.*, `платан` -> *Platanus spp.*), `DBH = C/pi`, permit deduplication, investor PII redaction, dynamic CRS reading, DXF experimental (DWG unsupported due to GPL LibreDWG).
- **D8 Dossiers & Claims Honesty `[SETTLED]`:** Locked 4 strict claim tags (`PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, `PHASE4_PILOT`), Rules §7 single-city standalone export requirement (`scripts/export-city.ts`), Rules §16(E) zero third-party cloud/bank/supplier brands, zero invented impact percentages, Roboto 2.x Apache-2.0 verified TTFs.

