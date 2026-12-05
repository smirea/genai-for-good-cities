# Phase 1 Step 1: Zindi Technical Assessment Pipeline

Shared open-source (Apache-2.0) technical assessment harness for the [IEEE HT × UNDP GenAI for Good Challenge: Cities Edition on Zindi](https://zindi.world/competitions/GenAI-for-Good-Challenge).

## Why This Matters First
- Zindi filters the **top 100 provisional teams** before the expert panel reads any city narrative proposal.
- Zindi allows **1 submission/day** and **20 submissions total** before **2026-12-14T04:59:00Z** (13 December 2026, 23:59 EST).
- Top-100 teams have **48 hours** to submit reproducible code that passes model, budget, and Train/Test separation audits.

## Hard Rule Compliance Built Into Code
1. **One Generative Model <= 3,000,000,000 Parameters (`budget.py`):**
   - Verified directly against HuggingFace `safetensors.total` (2026-12-04):
     - Default text baseline: `Qwen/Qwen3-1.7B` (2,031,739,904 params, Apache-2.0, ungated)
     - Pre-run alternative: `ibm-granite/granite-3.3-2b-instruct` (2,533,539,840 params, Apache-2.0, ungated)
     - Opt-in multimodal candidate: `Qwen/Qwen3.5-2B` (2,274,069,824 params, Apache-2.0, ungated, `image-text-to-text`)
   - Explicitly blocks models > 3.0B (`Qwen2.5-3B-Instruct` 3.086B, `Llama-3.2-3B` 3.213B, `SmolLM3-3B` 3.075B, `granite-4.0-micro` 3.403B).
2. **Pre-Inference Budget Reservation (`GenerationGateway`):**
   - Reserves 1 call + `max_new_tokens` BEFORE invoking the model, reconciles raw generated tokens (including thinking tokens, retries, self-checks), and hard-fails before exceeding **15 calls** or **12,000 generated tokens per question**.
3. **Non-Generative Analytical Tools Only (`tools.py`):**
   - `pdfplumber` (MIT), `pypdfium2` (Apache-2.0 / BSD-3-Clause) + optional Tesseract CTC OCR (Apache-2.0), `python-docx` (MIT), all-sheet `openpyxl` (MIT), `Pillow` (MIT-CMU), `pyproj` (MIT, location-aware metric CRS reprojection before buffers/areas/lengths), in-memory read-only SQLite `TabularSQLWorkspace` (full-scan typing preserving leading-zero GTFS IDs, `WITH RECURSIVE` with a 2-second execution timeout, `__row_num__` receipts), streaming 3D BAG CityJSON / CityJSONSeq inspector (`EPSG:28992`, `GroundSurface` footprint), Unicode-aware manifest-only BM25 retriever, AST-safe math evaluator, and deterministic unit conversions (`1 Gcal = 1.163 MWh`, `m³ -> kWh`, `C/pi -> DBH`, `m² -> ha`).
   - Strictly excludes generative helpers (no SmolDocling, TrOCR, TableFormer, or secondary generative translator).
4. **Zero Custom Packages in Submission Notebook (`notebooks/ZindiSubmission.ipynb`):**
   - Compiled directly from `zindi_assessment/*.py` via `uv run python packages/zindi-assessment/scripts/build_notebook.py` with zero `zindi_assessment` or `genie_overlay` imports.

## How to Run with Real Zindi Data (Manual Upload Only)
1. Log in to Zindi with your team account, join the challenge, and download `Train.csv`, `Test.csv`, `SourceManifest.csv`, `AllowedDatasets.csv`, `SampleSubmission.md`, and `SourceMaterials.zip` into `packages/zindi-assessment/data/raw/` (extract `SourceMaterials.zip` into `packages/zindi-assessment/data/raw/sources/`).
2. Run A/B model comparison on `Train.csv`:
   - Profile A: `ZINDI_MODEL_ID=Qwen/Qwen3-1.7B` + deterministic tools + optional Tesseract (Apache-2.0) OCR.
   - Profile B: `ZINDI_MODEL_ID=Qwen/Qwen3.5-2B` (promote B only if overall Train score > 0 and >= A, no domain regresses > 2 points, and clean-kernel execution succeeds on public wheels).
3. For live GPU execution, create a dedicated live inference environment with the pinned HuggingFace/PyTorch wheels (`uv venv .venv-zindi && uv pip install --python .venv-zindi/bin/python -r packages/zindi-assessment/requirements.txt && uv pip install --python .venv-zindi/bin/python -e packages/zindi-assessment` — the lightweight monorepo `pyproject.toml` intentionally omits heavy `torch`/`transformers`/`accelerate` wheels). Then generate `outputs/Submission.md` either via CLI:
   ```bash
   ZINDI_USE_LIVE_MODEL=1 ZINDI_MODEL_ID=Qwen/Qwen3-1.7B ZINDI_MODEL_REVISION='<40-char-sha>' \
     ZINDI_DATA_DIR=./packages/zindi-assessment/data/raw \
     ZINDI_OUTPUT_MD=./outputs/live_profile_a/Submission.md \
     .venv-zindi/bin/python -m zindi_assessment
   ```
   (or omit `ZINDI_MODEL_REVISION` to resolve and pin the immutable 40-char commit SHA before loading tokenizer and weights), or by running all cells of `notebooks/ZindiSubmission.ipynb` on a GPU kernel with `ZINDI_USE_LIVE_MODEL=1`. Inspect the validation report (`upload_ready: true`, `revision_pinned: true`) and upload manually on Zindi.

## Verification Status
- `BUILT_SYNTHETIC`: Verified end-to-end on synthetic multi-domain fixtures (transport headway & metric buffer, 3D BAG CityJSON EPSG:28992 height/footprint, gas m³->kWh + VAT payback, *Tilia* DBH `C/pi`, snapshot precedence, abstention) and verified standalone execution of `notebooks/ZindiSubmission.ipynb` from an empty temporary directory.
- `REQUIRES_OFFICIAL_ZINDI_DATA`: Real `Train.csv`/`Test.csv`/`SampleSubmission.md` compatibility and leaderboard score require downloading the authenticated Zindi files locally.
