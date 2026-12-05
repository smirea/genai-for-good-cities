# Submission Checklist: Rivne, Ukraine, Energy Advisory AI Assistant

> **CRITICAL DISQUALIFICATION WARNING (Official Rules Section 7).**
> Each team may submit **ONLY ONE** application addressing **ONE** Use Case in the IEEE HT x UNDP GenAI for Good Challenge. Submitting more than one city or joining more than one team causes immediate disqualification. Do NOT link a multi-city monorepo in your portal application. Export ONLY Rivne into a standalone repository with `bun scripts/export-city.ts rivne --out exports/rivne` and keep it private until written organizer confirmation under Official Rules Section 16.

## 1. Deadline and team eligibility verification (Official Rules Sections 7 and 8)

- [ ] Confirm submission deadline: **13 December 2026, 23:59 EST** (Zindi Phase 1 closes `2026-12-14T04:59:00Z`).
- [ ] Confirm team composition: informal group of **2 to 4 individuals**, all aged 18+ (or age of majority), located in eligible non-OFAC-sanctioned jurisdictions, with no corporate entity applicant.
- [ ] Confirm **ONE USE CASE ONLY**: every team member submits under Rivne only and participates in no other city submission.
- [ ] Confirm all team member PII (real names, emails, biographies) is entered ONLY inside the private IEEE Funding Portal registration fields and never committed to code, seed fixtures, or markdown attachments (Official Rules Section 16(B)).

## 2. Export standalone single-city Apache-2.0 repository

Run the single-city exporter from the monorepo root so the exported repository contains ONLY Rivne and its shared Apache-2.0 dependency closure:

```bash
bun scripts/export-city.ts rivne --out exports/rivne
bun scripts/verify-export.ts rivne
```

Verify the exported directory (`exports/rivne/`):

- [ ] Confirm `exports/rivne/projects/` contains ONLY `rivne/` (no sibling cities).
- [ ] Confirm `exports/rivne/README.md` is the Rivne standalone README (with no broken monorepo links) and `LICENSE`, `NOTICE`, and `THIRD_PARTY.md` are at the exported root.
- [ ] Confirm `exports/rivne/projects/rivne/city.manifest.json` lists `"supported_languages": ["en", "uk"]` (`"default_language": "en"`, strictly no `"ru"`).
- [ ] Confirm visual submission assets exist: 5 live-engine SVG charts (`assets/*.svg`), `presentation.html` (12-slide interactive deck), and `presentation.pdf` (pure-vector 16:9 PDF), and live boot works via `bun run rivne [--no-open]`.
- [ ] Confirm `packages/zindi-assessment` is **excluded** from `exports/rivne/` by default so Zindi assessment code is never shared publicly.
- [ ] Keep `exports/rivne/` **PRIVATE** until written confirmation via the IEEE Challenge Inquiry Form clarifies whether publishing a public repository before 13 December conflicts with Official Rules Section 16 ("has not been previously published").

## 3. Pre-submission automated verification commands (`PROVEN`)

Run all checks below and confirm zero errors before uploading any dossier file:

```bash
# Frozen lockfile install (same commands as exported CI)
uv sync --frozen
bun install --frozen-lockfile

# Python lint and Rivne decision-rule tests (10 Rivne tests; 21 pytest + 3 Bun BFF in standalone export)
uv run ruff check projects/rivne
GENIE_AUTH_MODE=dev uv run pytest projects/rivne/backend/test_rivne.py -v

# Frontend production build, typecheck, and oxlint
bun run --cwd projects/rivne/frontend build
bunx oxlint projects/rivne/frontend/src
bun run typecheck

# License and submission compliance audits
bun scripts/audit-licenses.ts --check
bun scripts/audit-submissions.ts --strict-final
```

## 4. Complete `[FILL_IN]` slots in the IEEE Funding Portal

Replace all `[FILL_IN: ...]` placeholders inside the portal form (keep real PII out of git repositories and uploaded attachments):

- [ ] `narrative-proposal.md` Section 3 (Team Capability, 20%): fill in team member roles, relevant AI/frontend/energy experience, and the URL of the exported single-city Rivne repository (`exports/rivne/`) only after confirming Rules Section 16 guidance.
- [ ] Confirm all four IEEE Funding Portal rubric sections are populated from `projects/rivne/submission/narrative-proposal.md`:
  - Use Case Alignment (20%)
  - Impact Potential (25%)
  - Team Capability (20%)
  - Technical Approach (35%)
- [ ] Attach or link `responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md`, and `pitch-deck.md` as supporting documentation where the portal permits.

## 5. Claims honesty and compliance final scan

- [ ] Verify every claim in the submitted proposal matches its evidence tag (`PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, `PHASE4_PILOT`) with zero fabricated pilot savings percentages and honest disclosure that live GPU Compose / ArangoDB cluster boot is a Phase 3/4 milestone.
- [ ] Verify zero third-party commercial cloud, bank, supplier, or contractor names appear anywhere in the submission (Official Rules Section 16(E)). Before uploading, confirm via the official IEEE Challenge Inquiry Form whether Section 16(E) ("any third-party brand or trademark") permits naming open-source stack components (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public programmes (`Energodim`, Energy Efficiency Fund); prepare a brand-neutral portal variant if organizers require generic labels.
- [ ] Verify zero copyrighted DSTU full texts appear in `seed.py` or `submission/` (clause references and `draft_pending_energy_efficiency_office_validation` parameter tables only).
- [ ] Verify Phase 1 Step 1 Zindi Technical Assessment: form the 2 to 4 person team before the 5-day lock, run `packages/zindi-assessment/notebooks/ZindiSubmission.ipynb` with live **Profile A (`Qwen/Qwen3-1.7B`, Apache-2.0, `ZINDI_RESUME_CHECKPOINT=0`, max 15 calls and 12,000 tokens per question)**, and upload ONLY the generated **`Submission.md`** (NEVER upload `SampleSubmission.md` or `Submission.offline_smoke.md`) before `2026-12-14T04:59:00Z`. Keep the notebook, pinned `ZINDI_MODEL_REVISION`, and `requirements.txt` private for the 48-hour top-100 review window.
