# Submission Checklist: Skopje Green Infrastructure AI Assistant

**Deadline:** 13 December 2026, 23:59 EST (Zindi Technical Assessment closes `2026-12-14T04:59:00Z`)

> **CRITICAL ELIGIBILITY WARNING (Official Rules Section 7, Submit ONLY ONE City):**
> Each team may submit **ONLY ONE** application addressing **ONLY ONE** Use Case in the IEEE HT x UNDP GenAI for Good Challenge. Submitting more than one city or joining multiple teams causes **immediate disqualification**.
> Never link a multi-city development monorepo in your IEEE Funding Portal application. Always export the standalone single-city Skopje repository first using `bun scripts/export-city.ts skopje --out exports/skopje` and keep it private until written organizer confirmation under Official Rules Section 16.

---

## Step 1. Export the standalone single-city Skopje repository

Run from the monorepo root:

```bash
bun scripts/export-city.ts skopje --out exports/skopje
bun scripts/verify-export.ts skopje
```

Verify the exported folder contains only `projects/skopje/`, shared packages (`packages/genie-overlay`, `packages/genie-bff`, `packages/genie-ui`), `infra/`, `LICENSE`, `NOTICE`, `THIRD_PARTY.md`, and the promoted root `README.md`, with zero files or references from any other city and with `packages/zindi-assessment` **excluded** by default (to respect Zindi private code-sharing rules):

```bash
ls exports/skopje/projects
# Expected output: __init__.py  skopje
```

Keep `exports/skopje/` **PRIVATE** until written confirmation via the IEEE Challenge Inquiry Form clarifies whether publishing a public repository before 13 December conflicts with Official Rules Section 16 ("has not been previously published").

---

## Step 2. Verify all automated checks before publishing

Run these commands inside the repository root (and re-run inside the exported single-city folder):

- [ ] Frozen lockfile install clean (matches exported CI): `uv sync --frozen && bun install --frozen-lockfile`
- [ ] Python lint clean: `uv run ruff check projects/skopje` (0 errors)
- [ ] Skopje domain & governance tests pass: `GENIE_AUTH_MODE=dev uv run pytest projects/skopje/backend/test_skopje.py -v` (14 Skopje tests; 25 pytest + 3 Bun BFF in standalone export)
- [ ] Frontend production build clean: `bun run --cwd projects/skopje/frontend build` (0 errors)
- [ ] Frontend lint and typecheck clean: `bunx oxlint projects/skopje/frontend/src && bun run typecheck` (0 errors)
- [ ] License audit clean (Official Rules Section 9, zero GPL/AGPL/LGPL): `bun scripts/audit-licenses.ts --check`
- [ ] Submission compliance audit clean (Official Rules Sections 7, 16B, 16E automated checks): `bun scripts/audit-submissions.ts --strict-final`
- [ ] Visual submission assets verified: 5 live-engine SVG charts (`assets/*.svg`), `presentation.html` (12-slide interactive deck), and `presentation.pdf` (pure-vector 16:9 PDF).
- [ ] Live end-to-end smoke check passed (`bun run skopje [--no-open]`: auto-opens `http://127.0.0.1:5103` in English default with `MK`/`SQ` pills; 401 unauth, ambiguous `КП 1234/1`, 403/422/409 byte-identical Cadastre, 200 approve -> obligations only + transactional chat outbox, 3 QGIS RFC 7946 GeoJSON layers, `EPSG:32634` `/spatial/near`, reviewed `/api/chat` citation).

---

## Step 3. Complete Zindi Phase 1 Step 1 Technical Assessment (Top 100 Gate)

- [ ] Register the exact same 2 to 4 individuals (all 18+, no corporate entities) on Zindi and the IEEE Funding Portal before the 5-day Zindi team lock.
- [ ] Download official `Train.csv`, `Test.csv`, `SourceMaterials.zip`, `SourceManifest.csv`, `SampleSubmission.md`, and `AllowedDatasets.csv` locally into `packages/zindi-assessment/data/raw/` (never commit competition files).
- [ ] Verify the single generative model stays strictly at or below `3,000,000,000` parameters (compliant Apache 2.0 models: `Qwen/Qwen3-1.7B` Profile A primary, `ibm-granite/granite-3.3-2b-instruct`, or `Qwen/Qwen3.5-2B` Profile B text-only candidate requiring `transformers>=5.2.0`), within 15 model calls and 12,000 generated tokens per question, with zero Test leakage and `ZINDI_RESUME_CHECKPOINT=0`.
- [ ] Run `packages/zindi-assessment/notebooks/ZindiSubmission.ipynb` with a live model and upload ONLY the generated **`Submission.md`** (NEVER upload `SampleSubmission.md` or `Submission.offline_smoke.md`) on Zindi before `2026-12-14T04:59:00Z`. Keep the compiled notebook, pinned `ZINDI_MODEL_REVISION`, and `requirements.txt` private and ready for the 48-hour Top 100 reproducibility check.

---

## Step 4. Complete the IEEE Funding Portal application (Skopje ONLY)

- [ ] Select **ONLY** the **Skopje, North Macedonia: Green Infrastructure AI Assistant** use case.
- [ ] Replace all `[FILL_IN: ...]` team capability placeholders in `projects/skopje/submission/narrative-proposal.md` inside the private IEEE Funding Portal registration form only (keeping uploaded attachments and exported repositories PII-free per Official Rules Section 16B).
- [ ] Paste or upload the 4 rubric sections from `projects/skopje/submission/narrative-proposal.md` (Use Case Alignment 20%, Impact Potential 25%, Team Capability 20%, Technical Approach 35%).
- [ ] Attach or link supporting dossier documents:
  - `projects/skopje/submission/responsible-ai-ethics.md`
  - `projects/skopje/submission/genie-ai-integration.md`
  - `projects/skopje/submission/pilot-and-budget-plan.md`
  - `projects/skopje/submission/pitch-deck.md`
- [ ] Confirm zero commercial cloud, bank, or vendor brand names appear anywhere in the final portal text (Official Rules Section 16E). Before uploading, confirm via the official IEEE Challenge Inquiry Form whether Section 16(E) ("any third-party brand or trademark") permits naming open-source stack components (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public municipal entities (`PE Parks and Greenery`, `City of Skopje`); prepare a brand-neutral portal variant if organizers require generic labels.
- [ ] Confirm every synthetic dataset, placeholder tree ID (`SKP-TREE-*`), experimental CAD flag (`experimental_cad_requires_representative_validation`), OCR fixture note, Phase 3/4 live GPU Compose note, and unmeasured pilot outcome (`PHASE4_PILOT`) is disclosed accurately.
- [ ] Link the standalone Apache 2.0 Skopje repository (`exports/skopje`) only after confirming Rules Section 16 public-repo guidance.
