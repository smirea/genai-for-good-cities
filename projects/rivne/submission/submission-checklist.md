# Submission Checklist: Rivne, Ukraine, Energy Advisory AI Assistant

> **CRITICAL DISQUALIFICATION WARNING (Official Rules Section 7).**
> Each team may submit **ONLY ONE** application addressing **ONE** Use Case in the IEEE HT x UNDP GenAI for Good Challenge. Submitting more than one city or joining more than one team causes immediate disqualification. Do NOT link a multi-city monorepo in your portal application. Export ONLY Rivne into a standalone repository with `bun scripts/export-city.ts rivne` before pushing to your public submission repository.

## 1. Deadline and team eligibility verification (Official Rules Sections 7 and 8)

- [ ] Confirm submission deadline: **13 December 2026, 23:59 EST** (Zindi Phase 1 closes `2026-12-14T04:59:00Z`).
- [ ] Confirm team composition: informal group of **2 to 4 individuals**, all aged 18+ (or age of majority), located in eligible non-OFAC-sanctioned jurisdictions, with no corporate entity applicant.
- [ ] Confirm **ONE USE CASE ONLY**: every team member submits under Rivne only and participates in no other city submission.
- [ ] Confirm all team member PII (real names, emails, biographies) is entered ONLY inside the private IEEE Funding Portal registration fields and never committed to code, seed fixtures, or markdown files (Official Rules Section 16(B)).

## 2. Export standalone single-city Apache-2.0 repository

Run the single-city exporter from the monorepo root so the published repository contains ONLY Rivne and its shared Apache-2.0 dependency closure:

```bash
bun scripts/export-city.ts rivne
```

Verify the exported directory (`exports/rivne/`):

- [ ] Confirm `exports/rivne/projects/` contains ONLY `rivne/` (no sibling cities).
- [ ] Confirm `exports/rivne/README.md` is the Rivne standalone README and `LICENSE`, `NOTICE`, and `THIRD_PARTY.md` are at the exported root.
- [ ] Confirm `exports/rivne/projects/rivne/city.manifest.json` lists `"supported_languages": ["uk", "en"]` (no `"ru"`).
- [ ] Initialize a clean public Apache-2.0 repository from `exports/rivne/` and verify the local verification suite passes inside the exported directory before copying the repository URL into the IEEE Funding Portal.

## 3. Pre-submission automated verification commands (`PROVEN`)

Run all checks below and confirm zero errors before uploading any dossier file:

```bash
# Frozen lockfile install (same commands as exported CI)
uv sync --frozen
bun install --frozen-lockfile

# Python lint and Rivne decision-rule tests (homoglyph, math, PATCH/update 422, 409, numeric traceability, Cyrillic PDF, ru block)
uv run ruff check projects/rivne
uv run pytest projects/rivne/backend/test_rivne.py -v

# Frontend production build and oxlint
bun run --cwd projects/rivne/frontend build
bunx oxlint projects/rivne/frontend/src

# License and submission compliance audits
bun scripts/audit-licenses.ts
bun scripts/audit-submissions.ts
```

## 4. Complete `[FILL_IN]` slots in the IEEE Funding Portal

Replace all `[FILL_IN: ...]` placeholders inside the portal form (keep real PII out of the public git repo):

- [ ] `narrative-proposal.md` Section 3 (Team Capability, 20%): fill in team member roles, relevant AI/frontend/energy experience, and the URL of the exported single-city Rivne repository (`exports/rivne/`).
- [ ] Confirm all four IEEE Funding Portal rubric sections are populated from `projects/rivne/submission/narrative-proposal.md`:
  - Use Case Alignment (20%)
  - Impact Potential (25%)
  - Team Capability (20%)
  - Technical Approach (35%)
- [ ] Attach or link `responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md`, and `pitch-deck.md` as supporting documentation where the portal permits.

## 5. Claims honesty and compliance final scan

- [ ] Verify every claim in the submitted proposal matches its evidence tag (`PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, `PHASE4_PILOT`) with zero fabricated pilot savings percentages.
- [ ] Verify zero third-party commercial cloud, bank, supplier, or contractor names appear anywhere in the submission (Official Rules Section 16(E)). Before uploading, confirm via the official IEEE Challenge Inquiry Form whether Section 16(E) permits naming open-source stack components (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public programmes (`Energodim`, Energy Efficiency Fund), and replace any restricted names with generic terms if requested.
- [ ] Verify zero copyrighted DSTU full texts appear in `seed.py` or `submission/` (clause references and `draft_pending_energy_efficiency_office_validation` parameter tables only).
- [ ] Verify Phase 1 Step 1 Zindi Technical Assessment submission (`SampleSubmission.md` + <=3B Apache-2.0 model notebook, max 15 calls and 12,000 tokens per question, strict Train/Test separation) is uploaded to Zindi before `2026-12-14T04:59:00Z`.
