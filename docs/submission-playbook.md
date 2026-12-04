# End-to-End Submission Playbook (Do Not Submit Until You Pick ONE City)

This playbook translates the official IEEE Humanitarian Technologies × UNDP rules, FAQs, Info Slides, and Zindi specification into an exact step-by-step execution guide for two co-applicants.

## Hard Deadlines & Rules Gate
- **Deadline (BOTH portals):** **13 December 2026, 23:59 EST** (`2026-12-14T04:59:00Z` on Zindi). Incomplete or late applications are void.
- **One City Only (Official Rules §7):** A team may submit **ONE** application for **ONE** Use Case, and each person may belong to **ONE** team only. Keep this 3-city monorepo private; export ONLY your chosen city via `bun scripts/export-city.ts <city>`.
- **Team Size:** 2 to 4 individuals, all 18+ (or age of majority), non-OFAC-sanctioned jurisdictions, applying as individuals (no companies/organizations). IEEE membership is NOT required.
- **Zindi Team Lock:** No additional team members may join a Zindi team during the **final 5 days** before the deadline; form your 2-person team on Zindi immediately!

---

## Step 1: Phase 1 Technical Assessment on Zindi (Top-100 Gate)

Only the provisional top 100 teams on Zindi advance to panel evaluation of their narrative proposal.

1. Both teammates register on [Zindi](https://zindi.world/competitions/GenAI-for-Good-Challenge). Team leader creates the team and invites teammate **before the 5-day team lock**.
2. Download the official files into `packages/zindi-assessment/data/raw/`:
   - `Train.csv`, `Test.csv`, `SourceManifest.csv`, `AllowedDatasets.csv`, `SampleSubmission.md`, `StarterNotebook.ipynb`
   - Extract `SourceMaterials.zip` into `packages/zindi-assessment/data/raw/sources/`.
3. Verify `SampleSubmission.md` exact heading format against `packages/zindi-assessment/zindi_assessment/submission.py` and adjust if Zindi's template uses custom delimiters.
4. Run our self-contained notebook `packages/zindi-assessment/notebooks/ZindiSubmission.ipynb`:
   - Start with **Profile A (`Qwen/Qwen3-1.7B`, 2.03B, Apache-2.0)** + deterministic non-generative tools (`pypdf`, `pdfplumber`, `openpyxl`, `pyproj`, streaming 3D BAG CityJSON inspector, AST math).
   - Submit an early valid baseline (remember: **1 submission/day, 20 total**).
   - Optionally evaluate **Profile B (`Qwen/Qwen3.5-2B`, 2.27B, Apache-2.0, vision+text)** on `Train.csv` using `packages/zindi-assessment/zindi_assessment/ab_eval.py` (promote B ONLY if overall score >= A, no domain regresses > 2 points, and clean-kernel execution succeeds on pinned public wheels).
5. Select your **2 best submissions** before close. Keep the exact notebook, random seed (`42`), model revision, and `requirements.txt` ready for the **48-hour top-100 code review**.

---

## Step 2: Choose ONE City & Export Standalone Repository

1. Compare the three tracks in [docs/city-comparison.md](city-comparison.md) and run each prototype locally:
   - `bun scripts/start-city.ts pristina` (`http://127.0.0.1:5101`)
   - `bun scripts/start-city.ts rivne` (`http://127.0.0.1:5102`)
   - `bun scripts/start-city.ts skopje` (`http://127.0.0.1:5103`)
2. Pick **ONE** city (`<city>` ∈ `{pristina, rivne, skopje}`) and export its clean single-city Apache-2.0 repository:
   ```bash
   bun scripts/export-city.ts <city> --out ~/code/genai-for-good-<city>
   ```
3. Verify the standalone export has ZERO references to the other two cities (`ls ~/code/genai-for-good-<city>/projects/` shows ONLY `<city>`), and run `uv sync --frozen && uv run pytest && bun install --frozen-lockfile && bun run build:frontend` inside the exported directory.
4. Before publishing the exported repo publicly on GitHub/GitLab or uploading dossier text, submit a quick check via the [IEEE Inquiry Form](https://docs.google.com/forms/d/e/1FAIpQLSfMrjn9ikUHIULDSoL2DUW2Ngt7s1WeC6r5Fsb3g-6_RGyuJA/viewform?usp=dialog) confirming both (a) whether a public prototype repo before 13 December conflicts with Official Rules §16 ("has not been previously published") and (b) how Official Rules §16(E) applies to named open-source stack components (`Keycloak`, `ArangoDB`, `vLLM`, `Vue 3`, `Roboto`, `ibm-granite`) and public municipal entities.

---

## Step 3: Fill Personal Placeholders & Submit Narrative on IEEE Funding Portal

1. Open `projects/<city>/submission/narrative-proposal.md` and `projects/<city>/submission/submission-checklist.md`.
2. Replace every `[FILL_IN: ...]` placeholder with accurate team information (first/last names, emails ONLY in the portal registration fields, relevant engineering experience, honest language-advisor recruitment plan, and GitHub/portfolio link).
3. Double-check compliance before pasting:
   - Zero PII embedded in code, fixtures, or narrative text (Official Rules §16B).
   - Zero third-party cloud, bank, or supplier brand names (Official Rules §16E).
   - Claims honestly tagged (`PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, `PHASE4_PILOT`).
   - If submitting **Pristina**: UNSCR 1244 (1999) footnote present on every Kosovo¹ mention; never call Kosovo a "country".
4. Log in to the [IEEE Funding Portal](https://www.grantinterface.com/Home/Logon?urlkey=ieeecorporate) → click **Apply** → find **GenAI for Good Challenge** → click **Preview** to confirm exact portal field prompts → map the four rubric sections (`Use Case Alignment 20%`, `Impact Potential 25%`, `Team Capability 20%`, `Technical Approach 35%`) from `narrative-proposal.md` + supporting tables from `genie-ai-integration.md`, `responsible-ai-ethics.md`, and `pilot-and-budget-plan.md` → submit **before 13 December 2026, 23:59 EST**.
