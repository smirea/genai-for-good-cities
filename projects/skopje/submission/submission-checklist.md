# Submission Checklist: Skopje Green Infrastructure AI Assistant

**Deadline:** 13 December 2026, 23:59 EST (Zindi Technical Assessment closes `2026-12-14T04:59:00Z`)

> **CRITICAL ELIGIBILITY WARNING (Official Rules Section 7, Submit ONLY ONE City):**
> Each team may submit **ONLY ONE** application addressing **ONLY ONE** Use Case (Pristina, Rivne, OR Skopje). Submitting more than one city or joining multiple teams causes **immediate disqualification**.
> Never link the 3-city development monorepo in your IEEE Funding Portal application. Always export the standalone single-city Skopje repository first using `bun scripts/export-city.ts skopje`.

---

## Step 1. Export the standalone single-city Skopje repository

Run from the monorepo root:

```bash
bun scripts/export-city.ts skopje --out ./exports/skopje-submission
```

Verify the exported folder contains only `projects/skopje/`, shared packages (`packages/genie-overlay`, `packages/genie-bff`, `packages/genie-ui`, `packages/zindi-assessment`), `infra/`, `LICENSE`, `NOTICE`, `THIRD_PARTY.md`, and the promoted root `README.md`, with zero files from Pristina or Rivne:

```bash
ls exports/skopje-submission/projects
# Expected output: __init__.py  skopje
```

Publish `exports/skopje-submission/` to a clean public Apache 2.0 Git repository before pasting the repository URL into the IEEE Funding Portal.

---

## Step 2. Verify all automated checks before publishing

Run these commands inside the repository root (and re-run inside the exported single-city folder):

- [ ] Frozen lockfile install clean (matches exported CI): `uv sync --frozen && bun install --frozen-lockfile`
- [ ] Python lint clean: `uv run ruff check projects/skopje` (0 errors)
- [ ] Skopje domain & governance tests pass: `uv run pytest projects/skopje/backend/test_skopje.py -v` (11 passed)
- [ ] Frontend production build clean: `bun run --cwd projects/skopje/frontend build` (0 errors)
- [ ] Frontend lint clean: `bunx oxlint projects/skopje/frontend/src` (0 errors)
- [ ] License audit clean (Official Rules Section 9, zero GPL/AGPL/LGPL): `bun scripts/audit-licenses.ts`
- [ ] Submission compliance audit clean (Official Rules Sections 7, 16B, 16E automated checks): `bun scripts/audit-submissions.ts`
- [ ] Live end-to-end smoke check passed (401 unauth, ambiguous `КП 1234/1`, 403/422/409 byte-identical Cadastre, 200 approve -> obligations only, RFC 7946 GeoJSON, `/spatial/near`, reviewed `/api/chat` citation).

---

## Step 3. Complete Zindi Phase 1 Step 1 Technical Assessment (Top 100 Gate)

- [ ] Register the exact same 2 to 4 individuals (all 18+, no corporate entities) on Zindi and the IEEE Funding Portal.
- [ ] Download official `Train.csv`, `Test.csv`, `SourceMaterials.zip`, `SourceManifest.csv`, and `AllowedDatasets.csv` locally (never commit copyrighted/restricted third-party files outside Apache 2.0 rules).
- [ ] Verify the single generative model stays strictly at or below `3,000,000,000` parameters (compliant Apache 2.0 models: `Qwen/Qwen3-1.7B`, `ibm-granite/granite-3.3-2b-instruct`, or `Qwen/Qwen3.5-2B`), within 15 model calls and 12,000 generated tokens per question, with zero Test leakage.
- [ ] Submit `SampleSubmission.md`-formatted predictions on Zindi before `2026-12-14T04:59:00Z` and keep the compiled standalone notebook ready for the 48-hour Top 100 reproducibility check.

---

## Step 4. Complete the IEEE Funding Portal application (Skopje ONLY)

- [ ] Select **ONLY** the **Skopje, North Macedonia: Green Infrastructure AI Assistant** use case.
- [ ] Replace all `[FILL_IN: ...]` team capability placeholders in `projects/skopje/submission/narrative-proposal.md` inside the private IEEE Funding Portal form (never commit real team emails or personal phone numbers into the public Apache 2.0 repository per Official Rules Section 16B).
- [ ] Paste or upload the 4 rubric sections from `projects/skopje/submission/narrative-proposal.md` (Use Case Alignment 20%, Impact Potential 25%, Team Capability 20%, Technical Approach 35%).
- [ ] Attach or link supporting dossier documents:
  - `projects/skopje/submission/responsible-ai-ethics.md`
  - `projects/skopje/submission/genie-ai-integration.md`
  - `projects/skopje/submission/pilot-and-budget-plan.md`
  - `projects/skopje/submission/pitch-deck.md`
- [ ] Confirm zero commercial cloud, bank, or vendor brand names appear anywhere in the final portal text (Official Rules Section 16E). Before uploading, confirm via the official IEEE Challenge Inquiry Form whether Section 16(E) permits naming open-source stack components (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public municipal entities (`PE Parks and Greenery`, `City of Skopje`), and redact any restricted names if organizers request it.
- [ ] Confirm every synthetic dataset, placeholder tree ID (`SKP-TREE-*`), experimental CAD flag (`experimental_cad_requires_representative_validation`), and unmeasured pilot outcome (`PHASE4_PILOT`) is disclosed accurately.
- [ ] Confirm the linked public repository is the exported standalone Skopje repository (`exports/skopje-submission`) under Apache License 2.0.
