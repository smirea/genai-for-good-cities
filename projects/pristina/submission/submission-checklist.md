# Submission checklist: Pristina, Kosovo¹ Transit Route Planning AI Assistant

Follow every step below before submitting to the IEEE HT and UNDP GenAI for Good Challenge: Cities Edition (deadline: 13 December 2026, 23:59 EST; Zindi closes 2026-12-14T04:59:00Z).

> **CRITICAL COMPLIANCE WARNING (Official Rules Section 7: ONE CITY ONLY):** Each team may submit **ONLY ONE** application addressing **ONLY ONE** city use case. Submitting multiple city applications or joining multiple teams causes **immediate disqualification**. NEVER link the 3-city development monorepo in the IEEE Funding Portal. Export ONLY Pristina into a clean standalone single-city repository first using `bun scripts/export-city.ts pristina`.

---

## Step 1: Export a standalone single-city Pristina repository

Run the single-city exporter from the workspace root so no other city directory or reference is present in the repository you publish:

```bash
bun scripts/export-city.ts pristina
```

Inspect the exported directory (`exports/pristina/`):
1. Confirm `exports/pristina/projects/` contains ONLY `pristina/` (and `projects/__init__.py`).
2. Confirm `exports/pristina/README.md` is the standalone Pristina README containing the UNSCR 1244 (1999) footnote.
3. Confirm `LICENSE` (Apache 2.0), `NOTICE`, `THIRD_PARTY.md`, `packages/genie-overlay`, `packages/genie-bff`, `packages/genie-ui`, `packages/zindi-assessment`, and `infra/` are present.
4. Initialize a fresh public Apache 2.0 git repository from `exports/pristina/` and verify its remote URL before pasting into the IEEE Funding Portal.

---

## Step 2: Run all local verification gates

Run all commands below inside the exported repository (or workspace root) and verify zero errors:

```bash
uv sync --frozen
bun install --frozen-lockfile
uv run ruff check projects/pristina
uv run pytest projects/pristina/backend/test_pristina.py -v
bun run --cwd projects/pristina/frontend build
bunx oxlint projects/pristina/frontend/src
bun run typecheck
bun scripts/audit-licenses.ts
bun scripts/audit-submissions.ts
```

Verify live end-to-end runtime (OPEA + Bun BFF):
- Unauthenticated `POST /api/chat` returns HTTP `401`.
- Authenticated `POST /api/chat` (`stream: true`, `language: "sq"`) returns SSE frames ending in `data: [DONE]` with `"is_grounded": true`.
- `POST /api/domain/pristina/flags/evaluate` (`mobility_planner` only; returns HTTP `403` for `mobility_analyst`, which uses non-persisting `POST /api/domain/pristina/flags/preview`) emits both `demand_mismatch` and `insufficient_evidence` flags with `threshold_profile_status: "placeholder_not_municipal_policy"` and zero `proposed_action` fields.
- `POST /api/domain/pristina/flags/{flag_id}/disposition` returns HTTP `403` for `mobility_analyst` and HTTP `200` for `mobility_planner`.
- `GET /api/domain/pristina/flags/{flag_id}/brief?format=pdf` returns valid `%PDF-` bytes with Albanian diacritics, Serbian Cyrillic, preparatory disclaimer, and UNSCR 1244 footnote.

---

## Step 3: Official Rules eligibility and content checklist

- [ ] **Official Rules Section 7 (Single Use Case):** Confirmed team is submitting ONLY Pristina, Kosovo¹ and NO other city application.
- [ ] **Official Rules Section 8 (Team Size & Eligibility):** Informal team of 2 to 4 individuals, all age 18+ (or age of majority), non-OFAC-sanctioned jurisdictions, no corporate entity applicant.
- [ ] **Official Rules Section 9 (Apache 2.0 & OSI-Permissive Licensing):** Every `.py`, `.ts`, and `.vue` file carries `SPDX-License-Identifier: Apache-2.0`; `THIRD_PARTY.md` passes `audit-licenses.ts` with zero GPL/AGPL/LGPL, CC BY-NC, or source-available dependencies.
- [ ] **Official Rules Section 16(B) (No PII in Artifacts):** Confirmed zero real team emails, phone numbers, or personal names appear in code, fixtures, or submission markdown; `[FILL_IN: ...]` team fields completed ONLY inside the IEEE Funding Portal form.
- [ ] **Official Rules Section 16(E) (No Third-Party Commercial Brands & Open-Source Naming Confirmation):** Confirmed zero commercial cloud, bank, or contractor brand names appear in the narrative, ethics, integration, budget, or pitch documents. Before uploading, submit a quick question via the official IEEE Challenge Inquiry Form confirming whether Section 16(E) permits naming open-source stack components (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public municipal operators/services (`Trafiku Urban`, `Kuleta Digjitale`), and redact any restricted names if organizers request it.
- [ ] **UNSCR 1244 (1999) Legal/Political Compliance:** Confirmed every document, manifest, UI footer, and PDF/MD brief carries the exact UNSCR 1244 (1999) footnote, never calls Kosovo a "country", renders no national borders, and treats dual neighborhood names (`Arbëria` / `Dragodan`, `Bregu i Diellit` / `Sunčani Breg`) neutrally.
- [ ] **Claims Honesty Check:** Confirmed every claim uses `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, or `PHASE4_PILOT`, synthetic fixtures are clearly labelled, and zero unmeasured pilot percentage outcomes are claimed.

---

## Step 4: Portal upload sequence

1. **Phase 1 Step 1 (Zindi Technical Assessment):** Complete Zindi team registration (2 to 4 members), run the strictly <=3B Apache 2.0 compliant pipeline (`packages/zindi-assessment`), and submit `SampleSubmission.md` before `2026-12-14T04:59:00Z`. Keep the clean notebook ready for the 48-hour top-100 reproducibility verification window.
2. **Phase 1 Step 2 (IEEE Funding Portal):**
   - Select **Pristina, Kosovo¹: Transit Route Planning AI Assistant** as the single city use case.
   - Enter team member details in the registration form (replacing `[FILL_IN: ...]` placeholders in the portal form only).
   - Paste or upload the four rubric sections from `submission/narrative-proposal.md`.
   - Attach supporting documents (`responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md`, `pitch-deck.md`) and link the standalone Apache 2.0 repository exported from `exports/pristina/`.
   - Review confirmation receipt before 13 December 2026, 23:59 EST.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
