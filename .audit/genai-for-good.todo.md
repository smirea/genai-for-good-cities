# GenAI for Good Challenge: Cities Edition — Master Todolist (poteto-mode / figure-it-out)

## Goal
Build an Apache 2.0 monorepo implementing the recommended GENIE.AI + OPEA stack and complete, submission-ready packages (working prototype + Zindi assessment pipeline + Funding Portal narrative proposal + Responsible AI/ethics dossier + pilot/budget plan + pitch deck + submission checklist) for ALL THREE city use cases (Pristina, Rivne, Skopje), without submitting anything, so the user and their friend can review, compare, pick one city, fill personal details, and submit.

## Falsifiable Definition of Done (Phase A Predicate)
1. **Common infrastructure & GENIE.AI overlay (`packages/genie-overlay`, `packages/genie-sdk`, `infra/`)**:
   - Real GENIE.AI OPEA HTTP contracts (`/v1/chatqna`, `/v1/dataprep/ingest_file`, `/v1/dataprep/retract_file`, `/v1/retrieval`, `/v1/reranking`), `search_start` `::labels:` / `::graphs:` / `::no_legacy:` contract, `language-registry.json` patched with `sq`, `sr`, `uk`, `mk` (`nllb-200`, `gemma-3`, `translategemma`), W3C `traceparent` OTel propagation, Keycloak JWKS validator (no `azp` check, `verify_aud: False`), non-copyleft document ingestion (`pypdf`, `python-docx`, `openpyxl`, GeoJSON, DXF), production Docker Compose overlay + runnable in-process local engine.
   - All logic tests (`bun test` + `pytest`) green, `oxlint` + `bun run typecheck` + `ruff check` green.
2. **Shared Zindi Technical Assessment (`packages/zindi-assessment`)**:
   - Complete reproducible inference pipeline + `ZindiSubmission.ipynb` enforcing ≤3B generative model (`Qwen/Qwen3.5-2B` 2.27B Apache 2.0 primary, `Qwen/Qwen3-1.7B` & `ibm-granite/granite-3.3-2b-instruct` alternatives), hard runtime guard ≤15 calls and ≤12,000 generated tokens/question, strict Train/Test separation, deterministic Python/GIS/table tools, exact `SampleSubmission.md` generator + validator + local rubric scorer (`0.8 * correctness + 0.2 * correctness * evidence`), verified end-to-end on realistic multi-domain synthetic case pack.
3. **Three Complete City Projects (`projects/pristina`, `projects/rivne`, `projects/skopje`)** — each built by a dedicated `antigravity/gemini-4-neon` worker in its own worktree, reviewed, and merged cleanly to `master`:
   - Real runnable backend extending `packages/genie-overlay` + Bun BFF + Vue 3 SPA (`gov-chat-frontend` style) + realistic municipal seed corpus + Docker Compose override.
   - All MVP + cleanly modularized optional features working live end-to-end (real HTTP API calls + real UI verification + real export artifacts like Rivne PDF report & Skopje GeoJSON Cadastre diff).
   - Complete `submission/` dossier: `narrative-proposal.md` (all 4 rubric criteria), `responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md` ($10K Phase 3 + $30K Phase 4), `pitch-deck.md`, `submission-checklist.md`.
4. **Compliance, Cross-Model Grilling & Verification**:
   - Automated permissive license audit passes with 0 copyleft (GPL/AGPL/LGPL) dependencies.
   - Submission completeness audit passes across all 3 projects + Zindi.
   - Adapted `t3-grill` completed across alternating `claude-fable-5-2`, `claude-opus-5-5`, and `gpt-6.2-sol` subagents.
   - Final adversarial interrogation (`interrogate`) + cross-model audit trail review (`show-me-your-work`) completed with every verified finding resolved.
   - Root `README.md` provides side-by-side comparison matrix to help user + friend pick their single submission track.
   - Nothing submitted to Zindi or IEEE Funding Portal; working tree clean on `master`; all background servers stopped.

---

## Checklist

### Phase A: Frame & Grounding
- [x] Read Principles section and leaf skills of `poteto-mode`, `t3-grill`, `tests`, `figure-it-out`, `show-me-your-work`, `interrogate`
- [x] Fetch and read all 6 official IEEE/UNDP PDFs (3 use cases, Official Rules, FAQs, Info Slides)
- [x] Fetch and inspect GENIE.AI GitLab repository, OPEA protocol, multilingual SSOT, model guide, and `language-registry.json`
- [x] Fetch public Zindi competition specification, scoring rubric, and datafiles schema
- [x] Verify exact HuggingFace parameter counts and licenses for ≤3B models
- [x] Create `.audit/` tracking files (`genai-for-good.todo.md`, `genai-for-good.tsv`, `design-tree.md`, `learnings.md`) and `docs/challenge-facts.md`

### Phase B: Multi-Model Grill & Workflow Design (Adapted `t3-grill`)
- [x] Grill Round 1 (Frontier 1: Stack, Monorepo Architecture, GENIE.AI Integration, Zindi ≤3B Strategy, Licensing) with **Sol** (`gpt-6.2-sol`)
- [x] Synthesize Grill Round 1 answers, update `.audit/design-tree.md` and `.audit/genai-for-good.tsv`
- [x] Grill Round 2 (Frontier 2: Per-City Domain Invariants, UI/UX, Submission Dossier Rigor, Risk Register) with **Opus** (`claude-opus-5-5`)
- [x] Lock final Architecture & Per-City Specs (`docs/architecture.md`, `docs/specs/{pristina,rivne,skopje}.md`) and commit to `master`

### Phase C1: Common Infrastructure & Shared Packages (Coordinator on `master`)
- [x] Set up monorepo root (`LICENSE` Apache 2.0, `NOTICE`, `package.json` Bun workspaces, `pyproject.toml` uv workspace, `.oxlintrc.json`, `tsconfig.json`, `lefthook.yml`, `.bun-version`)
- [x] Build `packages/genie-overlay` (Python OPEA microservices core, `genieai_api_protocol`, `label_contract`, `tracing`, `keycloak_token_validator`, patched `language-registry.json` with `sq`/`sr`/`uk`/`mk`, non-copyleft `dataprep`, hybrid BM25+vector+graph `retriever`, calibrated `reranker`, `chatqna` orchestrator with SSE + abstention + LLM/translation adapters) + `pytest` logic suite
- [x] Build `packages/genie-bff` + `packages/genie-ui` (single manifest-driven Bun BFF, SSE client/proxy, Keycloak/dev JWT auth middleware, W3C `traceparent`, shared WCAG 2.1 AA Vue 3 `GenieChatPanel`) + `bun test` logic suite
- [x] Build `infra/` (pinned GENIE.AI Docker Compose override, Keycloak realm template, VictoriaMetrics/VictoriaTraces OTel config, `document-translation` offline CLI)
- [x] Build `packages/zindi-assessment` (complete ≤3B pipeline with hard 15-call / 12k-token guard, PDF/table/GeoJSON/CityJSON 3D BAG tools, `SampleSubmission.md` generator + validator + rubric scorer, zero-custom-packages `ZindiSubmission.ipynb`, synthetic multi-domain empty-dir verification run)
- [x] Build `scripts/` verification levers (`audit-licenses.ts`, `audit-submissions.ts`, `export-city.ts`, `verify-all.ts`, `smoke-reference-slice.ts`)
- [x] Verify all common infra checks + live OPEA+BFF reference slice green & commit cleanly to `master`

### Phase C2: Dedicated Implementation Neon Subagents (Disjoint Directories + Coordinator Commits)
- [x] Dispatch `neon-pristina` (`antigravity/gemini-4-neon`) for `projects/pristina`
- [x] Dispatch `neon-rivne` (`antigravity/gemini-4-neon`) for `projects/rivne`
- [x] Dispatch `neon-skopje` (`antigravity/gemini-4-neon`) for `projects/skopje`
- [x] Independently verify each worker's output (ruff, pytest, Vite build, oxlint, bun check), record & cross-apply learnings (`bun run --cwd` fix across scripts, `vite-env.d.ts` steered to Skopje, ReportLab `registerFontFamily` cross-applied to Rivne)
- [x] Run full 3-city live OPEA+BFF smoke test (`scripts/smoke-cities.ts`) + standalone single-city export verification (`scripts/verify-export.ts`) for Pristina, Rivne, and Skopje
- [x] Update root `README.md` with executive TL;DR, 3-city comparison matrix, quickstart, and standalone export guide

### Phase D & E: Adversarial Interrogation, Fixes & Cross-Model Audit Trail Review
- [x] Grill Round 3 (Single rotated model: **Fable** `claude-fable-5-2`) — adversarial interrogation & rubric/compliance probe across all 3 projects + Zindi + shared overlay (18 HIGH, 16 MEDIUM found)
- [x] Fix every verified Fable finding in 6 atomic commits (`592ced3`, `90bb400`, `9262528`, `c693336`, `ab4de86`, `77bca20`), clean em/en dashes, re-run `verify-all.ts` (49 pytest, 3 bun test) + `smoke-cities.ts` + `verify-export.ts` (frozen lockfiles)
- [x] Audit `.audit/genai-for-good.tsv` against run history and run final cross-model trail review (`show-me-your-work`) rotating to **Sol** (`cursor/gpt-6.2-sol`), fix all 7 blocking defects (`9e6f744`), supersede overstated row 16 cleanly, and re-verify
- [x] Confirm zero servers running, push clean `master` to `origin`, nothing submitted externally, deliver final report with dispatch ledger and Attention section
