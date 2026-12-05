# End-to-End Submission Playbook (Do Not Submit Until You Pick ONE City)

This playbook translates the official IEEE Humanitarian Technologies x UNDP rules, FAQs, Info Slides, and Zindi specification into an exact step-by-step execution guide for two co-applicants.

## Hard Deadlines & Rules Gate
- **Deadline (BOTH portals):** **13 December 2026, 23:59 EST** (`2026-12-14T04:59:00Z` on Zindi). Incomplete or late applications are void.
- **One City Only (Official Rules §7):** A team may submit **ONE** application for **ONE** Use Case, and each person may belong to **ONE** team only. Keep this 3-city monorepo private; export ONLY your chosen city via `bun scripts/export-city.ts <city> --out exports/<city>`.
- **Team Size:** 2 to 4 individuals, all 18+ (or age of majority), non-OFAC-sanctioned jurisdictions, applying as individuals (no companies/organizations). IEEE membership is NOT required.
- **Zindi Team Lock:** No additional team members may join a Zindi team during the **final 5 days** before the deadline; form your 2-person team on Zindi immediately.

---

## Step 1: Phase 1 Technical Assessment on Zindi (Top-100 Gate)

Only the provisional top 100 teams on Zindi advance to panel evaluation of their narrative proposal.

1. Both teammates register on [Zindi](https://zindi.world/competitions/GenAI-for-Good-Challenge). Team leader creates the team and invites teammate **before the 5-day team lock**.
2. Download the official files into `packages/zindi-assessment/data/raw/`:
   - `Train.csv`, `Test.csv`, `SourceManifest.csv`, `AllowedDatasets.csv`, `SampleSubmission.md`, `StarterNotebook.ipynb`
   - Extract `SourceMaterials.zip` into `packages/zindi-assessment/data/raw/sources/`.
3. Verify `SampleSubmission.md` exact heading format against `packages/zindi-assessment/zindi_assessment/submission.py` and adjust if Zindi's template uses custom delimiters.
4. Run our self-contained notebook `packages/zindi-assessment/notebooks/ZindiSubmission.ipynb` (or the equivalent CLI command with `ZINDI_RESUME_CHECKPOINT=0` and a pinned `ZINDI_MODEL_REVISION` commit SHA):
   - Start with **Profile A (`Qwen/Qwen3-1.7B`, 2.03B, Apache-2.0)** + deterministic non-generative tools (SQLite `TabularSQLWorkspace` with exact-type preservation, `GEO_ANALYZE` via `pyproj` with 50 MB guard, Unicode-aware `BM25_SEARCH`, `pypdf` + `pdfplumber` + `pypdfium2`/optional Tesseract OCR, `openpyxl`, streaming 3D BAG CityJSON inspector, and AST math).
   - **Upload ONLY the generated `Submission.md` from a real live model run** (NEVER upload `SampleSubmission.md`, `Submission.offline_smoke.md`, or any file whose report sets `upload_ready: false`). Remember: **1 submission/day, 20 total**.
   - Optionally evaluate **Profile B (`Qwen/Qwen3.5-2B`, 2.27B, Apache-2.0)** on `Train.csv` using `packages/zindi-assessment/zindi_assessment/ab_eval.py` with both `invoker_a` and `invoker_b` live (note: Profile B requires `transformers>=5.2.0` and currently runs text-only in `pipeline.py`; promote B ONLY if live overall score >= A, zero Profile B errors, no domain regresses > 2 points, and clean-kernel execution succeeds on pinned public wheels).
5. Select your **2 best submissions** before close. Keep the exact notebook, random seed (`42`), pinned `ZINDI_MODEL_REVISION`, and `packages/zindi-assessment/requirements.txt` ready for the **48-hour top-100 code review**. Do NOT share Zindi assessment code publicly before competition close.

---

## Step 2: Choose ONE City & Export Standalone Repository

1. Compare the three tracks in [docs/city-comparison.md](city-comparison.md) and run each prototype locally (`scripts/start-city.ts` sets `GENIE_AUTH_MODE=dev` automatically):
   - `bun scripts/start-city.ts pristina` (`http://127.0.0.1:5101`)
   - `bun scripts/start-city.ts rivne` (`http://127.0.0.1:5102`)
   - `bun scripts/start-city.ts skopje` (`http://127.0.0.1:5103`)
2. Pick **ONE** city (`<city>` in `{pristina, rivne, skopje}`) and export its clean single-city Apache-2.0 repository (this omits `packages/zindi-assessment` by default to respect Zindi code-sharing rules, and strips monorepo-only paths):
   ```bash
   bun scripts/export-city.ts <city> --out exports/<city>
   ```
3. Verify the standalone export has ZERO references to the other two cities (`bun scripts/verify-export.ts <city>`), and confirm standalone tests & frontend build inside `exports/<city>`:
   ```bash
   cd exports/<city>
   uv sync --frozen && GENIE_AUTH_MODE=dev uv run pytest
   bun install --frozen-lockfile && bun run build:frontend
   ```
4. **Official Rules §16 & §16(E) Pre-Publication Check:** Keep `exports/<city>` **PRIVATE** until you receive written confirmation via the [IEEE Inquiry Form](https://docs.google.com/forms/d/e/1FAIpQLSfMrjn9ikUHIULDSoL2DUW2Ngt7s1WeC6r5Fsb3g-6_RGyuJA/viewform?usp=dialog) regarding both:
   - (a) whether publishing a prototype repository publicly before 13 December conflicts with Official Rules §16 ("has not been previously published"), and
   - (b) how Official Rules §16(E) ("any third-party brand or trademark") applies to open-source component names (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public municipal entities. Keep a brand-neutral portal narrative variant ready if organizers require generic software-category labels in the portal text.

---

## Step 3: Fill Personal Placeholders & Submit Narrative on IEEE Funding Portal

1. Open `projects/<city>/submission/narrative-proposal.md` and `projects/<city>/submission/submission-checklist.md`.
2. Replace every `[FILL_IN: ...]` placeholder with accurate team information (place personal names and email addresses ONLY in the private portal registration fields, never inside narrative attachments or exported code).
3. Run the strict pre-submission check on your finalized dossier:
   ```bash
   bun scripts/audit-submissions.ts --strict-final
   ```
   Double-check compliance before pasting:
   - Zero PII embedded in code, fixtures, or narrative text (Official Rules §16B).
   - Zero commercial cloud, bank, or supplier brand names (Official Rules §16E).
   - Claims honestly tagged (`PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, `PHASE4_PILOT`).
   - If submitting **Pristina**: UNSCR 1244 (1999) footnote present on every Kosovo¹ mention; never call Kosovo a "country"; zero political borders on any map or schematic.
4. Log in to the [IEEE Funding Portal](https://www.grantinterface.com/Home/Logon?urlkey=ieeecorporate) -> click **Apply** -> find **GenAI for Good Challenge** -> click **Preview** to confirm exact portal field prompts -> map the four rubric sections (`Use Case Alignment 20%`, `Impact Potential 25%`, `Team Capability 20%`, `Technical Approach 35%`) from `narrative-proposal.md` plus supporting tables from `genie-ai-integration.md`, `responsible-ai-ethics.md`, and `pilot-and-budget-plan.md` -> submit **before 13 December 2026, 23:59 EST**.

---

<sub>¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).</sub>
