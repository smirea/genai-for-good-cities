# SPDX-License-Identifier: Apache-2.0
"""Compiles canonical zindi_assessment modules into a zero-custom-packages ZindiSubmission.ipynb."""
from __future__ import annotations

import re
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "zindi_assessment"
OUT_NB = ROOT / "notebooks" / "ZindiSubmission.ipynb"


def _strip_package_imports(source: str) -> str:
    cleaned = re.sub(r"(?m)^\s*from\s+zindi_assessment(?:\.[\w.]+)?\s+import\s*\([\s\S]*?\)\s*\n?", "", source)
    lines = []
    for line in cleaned.splitlines():
        if re.match(r"^\s*from\s+zindi_assessment\b", line):
            continue
        if re.match(r"^\s*import\s+zindi_assessment\b", line):
            continue
        if line.strip() == "from __future__ import annotations":
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def build_notebook(output_path: Path = OUT_NB) -> Path:
    nb = nbf.v4.new_notebook()
    cells = []

    cells.append(
        nbf.v4.new_markdown_cell(
            """# GenAI for Good Challenge: Cities Edition - Phase 1 Technical Assessment (Zindi)

**License:** Apache-2.0 | **Custom Packages:** None (100% self-contained stdlib + public PyPI packages)

## Compliance Guarantees
- **Single Generative Model (<= 3.0B parameters, Apache-2.0, ungated):**
  - Default primary baseline (**Profile A**): `Qwen/Qwen3-1.7B` (2,031,739,904 params, Apache-2.0, `transformers>=4.51.0,<5.0`)
  - Pre-run alternative: `ibm-granite/granite-3.3-2b-instruct` (2,533,539,840 params, Apache-2.0)
  - Experimental Profile B (kept out of primary submission until live A/B passes): `Qwen/Qwen3.5-2B` (2,274,069,824 params, Apache-2.0; requires `transformers>=5.2.0`; text-only invocation in this notebook unless vision tensors are explicitly enabled)
- **Live Profile A Run Command (fresh output directory, upload generated `Submission.md`, NOT `SampleSubmission.md`):**
  ```bash
  ZINDI_USE_LIVE_MODEL=1 ZINDI_MODEL_ID=Qwen/Qwen3-1.7B ZINDI_MODEL_REVISION=<40-char-hf-commit-sha> \
    ZINDI_DATA_DIR=./data/raw ZINDI_OUTPUT_MD=./outputs/live_profile_a/Submission.md \
    uv run python -m zindi_assessment
  ```
  (Or execute all cells of this self-contained `ZindiSubmission.ipynb` directly on a Kaggle/Colab GPU kernel with zero custom packages.)
- **Hard Per-Question Budget Guard:** Maximum **15 model calls** and **12,000 generated tokens** per question (clamped at initialization, pre-inference reservation + post-inference reconciliation including thinking tokens, tool-use steps, and self-checks). Thinking mode is disabled by default (`enable_thinking=False`) and `<think>` blocks are stripped before writing answers.
- **Non-Generative Analytical Tools Only:** `pdfplumber`, `pypdfium2` + optional Tesseract CTC OCR, `python-docx`, all-sheet `openpyxl`, in-memory read-only SQLite `TabularSQLWorkspace` (full-scan typing preserving leading-zero GTFS IDs, `WITH RECURSIVE`, `__row_num__` receipts), `pyproj` metric GeoJSON analyzer (LineString/Polygon/buffer), streaming CityJSON/CityJSONSeq (`GroundSurface` footprint), Unicode-aware manifest-only BM25 retriever, AST-safe calculator. Zero GPL rasterizers; no SmolDocling, TrOCR, or TableFormer.
- **Strict Train/Test Separation & Fingerprinted Checkpointing:** Test questions and sources are strictly inference-only. Checkpoints fingerprint `(model_id, model_revision, runtime_mode, data hashes, settings)` and automatically retry error rows. Running on `Test.csv` without `ZINDI_USE_LIVE_MODEL=1` redirects `Submission.md` to `Submission.offline_smoke.md` so stub excerpts can never be uploaded by mistake.
"""
        )
    )

    cells.append(
        nbf.v4.new_code_cell(
            """# Cell 0: Dependency Installation (run once on a fresh GPU notebook kernel when ZINDI_AUTO_INSTALL=1)
from __future__ import annotations

import os
import subprocess
import sys

REQUIRED_PYPI_PACKAGES = [
    "pdfplumber>=0.11.5,<0.12",
    "pypdfium2>=4.30.0,<5.0",
    "python-docx>=1.1.2,<2.0",
    "openpyxl>=3.1.5,<4.0",
    "pyproj>=3.7.1,<4.0",
    "pillow>=10.4.0,<12.0",
]
LIVE_MODEL_PACKAGES = [
    "torch>=2.4.0,<3.0",
    "transformers>=4.51.0,<5.0",
    "accelerate>=1.0.0,<2.0",
]

if os.getenv("ZINDI_AUTO_INSTALL", "0") == "1":
    pkgs = list(REQUIRED_PYPI_PACKAGES)
    if os.getenv("ZINDI_USE_LIVE_MODEL", "0") == "1":
        pkgs.extend(LIVE_MODEL_PACKAGES)
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *pkgs])
"""
        )
    )

    cells.append(
        nbf.v4.new_code_cell(
            """# Cell 1: Configuration & Reproducibility Seeds (Edit paths when dropping official Zindi files)
import random
from pathlib import Path

SEED = 42
random.seed(SEED)

# Freeze ONE model per run (never switch mid-run):
MODEL_ID = os.getenv("ZINDI_MODEL_ID", "Qwen/Qwen3-1.7B")
MODEL_REVISION = os.getenv("ZINDI_MODEL_REVISION", "main")
ENABLE_THINKING_ON_MATH = os.getenv("ZINDI_ENABLE_THINKING", "0") == "1"
USE_LIVE_HF_MODEL = os.getenv("ZINDI_USE_LIVE_MODEL", "0") == "1"
ALLOW_OFFLINE_SMOKE = os.getenv("ZINDI_ALLOW_OFFLINE_SMOKE", "0") == "1"
# Default to fresh runs (0); enable fingerprinted resume (1) only when continuing an interrupted run.
RESUME_CHECKPOINT = os.getenv("ZINDI_RESUME_CHECKPOINT", "0") == "1"

DATA_DIR = Path(os.getenv("ZINDI_DATA_DIR", "./data/raw"))
SOURCES_DIR = DATA_DIR / "sources"
TEST_CSV = DATA_DIR / "Test.csv"
MANIFEST_CSV = DATA_DIR / "SourceManifest.csv"
SAMPLE_SUBMISSION_MD = DATA_DIR / "SampleSubmission.md"
OUTPUT_MD = Path(os.getenv("ZINDI_OUTPUT_MD", "./outputs/Submission.md"))

print(
    f"Configured model={MODEL_ID}@{MODEL_REVISION} | live_hf={USE_LIVE_HF_MODEL} "
    f"| thinking={ENABLE_THINKING_ON_MATH} | resume={RESUME_CHECKPOINT} | seed={SEED}"
)
"""
        )
    )

    for title, fname in [
        ("Cell 2: Verified <=3B Model Registry & Pre-Inference GenerationGateway", "budget.py"),
        ("Cell 3: Non-Generative Analytical Tools (SQLite, OCR, DOCX, XLSX, PDF, GeoJSON, CityJSON, BM25)", "tools.py"),
        ("Cell 4: SampleSubmission.md Renderer, Validator & Case-Macro Rubric Scorer", "submission.py"),
        ("Cell 5: End-to-End Inference-Only Zindi Pipeline with Bounded Tool Loop & Checkpointing", "pipeline.py"),
    ]:
        src = _strip_package_imports((SRC_DIR / fname).read_text(encoding="utf-8"))
        cells.append(nbf.v4.new_code_cell(f"# {title}\n{src}"))

    cells.append(
        nbf.v4.new_code_cell(
            """# Cell 6: Live Open-Source HuggingFace Transformers Loader (text + multimodal VLM support)
def _resolve_pinned_revision(model_id: str, revision: str) -> str:
    rev = revision.strip()
    if re.fullmatch(r"[0-9a-fA-F]{40}", rev):
        return rev
    from huggingface_hub import HfApi

    info = HfApi().model_info(model_id, revision=rev)
    sha = str(getattr(info, "sha", "") or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        raise RuntimeError(f"Could not resolve immutable 40-char commit SHA for {model_id}@{rev}: got '{sha}'")
    return sha


def build_hf_invoker(
    model_id: str,
    seed: int = 42,
    enable_thinking: bool = ENABLE_THINKING_ON_MATH,
    revision: str = MODEL_REVISION,
):
    import torch

    spec = APPROVED_ZINDI_MODELS.get(model_id)
    if spec is None:
        raise ModelPolicyError(f"Unapproved model '{model_id}'.")

    pinned_rev = _resolve_pinned_revision(model_id, revision)
    torch.manual_seed(seed)
    system_msg = (
        "You answer municipal questions concisely in natural English using ONLY verified facts "
        "from the provided tool output and excerpts. Always include exact units and geographic scope. "
        "When exact tabular counts, sums, joins, arithmetic, or geometry calculations are needed, emit a "
        "single `TOOL_CALL: ...` line before answering. Never invent facts or contradict verified evidence."
    )

    if spec.supports_vision:
        # Experimental Profile B (requires transformers>=5.2.0 for qwen3_5; text-only prompt path).
        from transformers import AutoModelForImageTextToText, AutoProcessor

        processor = AutoProcessor.from_pretrained(model_id, revision=pinned_rev)
        model = AutoModelForImageTextToText.from_pretrained(
            model_id,
            revision=pinned_rev,
            torch_dtype="auto",
            device_map="auto",
        )
        model.eval()
        tokenizer = getattr(processor, "tokenizer", processor)
        resolved_revision = str(getattr(model.config, "_commit_hash", "") or pinned_rev)

        def _invoke_vlm(prompt: str, max_new_tokens: int, call_seed: int) -> RawModelOutput:
            torch.manual_seed(call_seed)
            messages = [
                {"role": "system", "content": [{"type": "text", "text": system_msg}]},
                {"role": "user", "content": [{"type": "text", "text": prompt}]},
            ]
            try:
                rendered = processor.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=enable_thinking,
                )
            except TypeError:
                rendered = processor.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                )
            inputs = processor(text=[rendered], return_tensors="pt").to(model.device)
            with torch.no_grad():
                output_ids = model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                )
            new_ids = output_ids[0][inputs["input_ids"].shape[1] :]
            raw_text = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
            clean_text, thought_text = strip_thinking_blocks(raw_text)
            total_tokens = int(new_ids.shape[0])
            thinking_tokens = len(tokenizer.encode(thought_text, add_special_tokens=False)) if thought_text else 0
            answer_tokens = max(0, total_tokens - thinking_tokens)
            return RawModelOutput(
                text=clean_text,
                generated_token_count=answer_tokens,
                thinking_token_count=thinking_tokens,
            )

        return _invoke_vlm, resolved_revision

    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=pinned_rev)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        revision=pinned_rev,
        torch_dtype="auto",
        device_map="auto",
    )
    model.eval()
    resolved_revision = str(getattr(model.config, "_commit_hash", "") or pinned_rev)

    def _invoke_text(prompt: str, max_new_tokens: int, call_seed: int) -> RawModelOutput:
        torch.manual_seed(call_seed)
        messages = [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": prompt},
        ]
        try:
            rendered = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=enable_thinking,
            )
        except TypeError:
            rendered = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
        inputs = tokenizer(rendered, return_tensors="pt").to(model.device)
        with torch.no_grad():
            output_ids = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
            )
        new_ids = output_ids[0][inputs["input_ids"].shape[1] :]
        raw_text = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
        clean_text, thought_text = strip_thinking_blocks(raw_text)
        total_tokens = int(new_ids.shape[0])
        thinking_tokens = len(tokenizer.encode(thought_text, add_special_tokens=False)) if thought_text else 0
        answer_tokens = max(0, total_tokens - thinking_tokens)
        return RawModelOutput(
            text=clean_text,
            generated_token_count=answer_tokens,
            thinking_token_count=thinking_tokens,
        )

    return _invoke_text, resolved_revision


def run_submission():
    gateway = GenerationGateway(model_id=MODEL_ID, seed=SEED)
    if USE_LIVE_HF_MODEL:
        invoker, resolved_revision = build_hf_invoker(
            MODEL_ID,
            seed=SEED,
            enable_thinking=ENABLE_THINKING_ON_MATH,
            revision=MODEL_REVISION,
        )
    else:
        invoker, resolved_revision = None, MODEL_REVISION
    if not TEST_CSV.exists() or not MANIFEST_CSV.exists():
        print(
            f"Official Zindi files not yet present at {DATA_DIR}. "
            "Drop Train.csv, Test.csv, SourceManifest.csv, SampleSubmission.md, and extracted sources/ here, then re-run."
        )
        return None
    report = run_zindi_pipeline(
        questions_csv=TEST_CSV,
        manifest_csv=MANIFEST_CSV,
        sources_dir=SOURCES_DIR,
        output_md=OUTPUT_MD,
        gateway=gateway,
        split="test",
        model_invoke_fn=invoker,
        sample_submission_md=SAMPLE_SUBMISSION_MD if SAMPLE_SUBMISSION_MD.exists() else None,
        enable_thinking=ENABLE_THINKING_ON_MATH,
        allow_offline_test_output=ALLOW_OFFLINE_SMOKE,
        resume_from_checkpoint=RESUME_CHECKPOINT,
        model_revision=resolved_revision,
    )
    if report.get("offline_smoke_redirect"):
        print(
            "DO NOT UPLOAD: ZINDI_USE_LIVE_MODEL=0 diverted test output to "
            f"{report['output_path']} so offline stub excerpts are never uploaded as Submission.md."
        )
    elif not report.get("revision_pinned"):
        print(
            f"DO NOT UPLOAD: model_revision='{report.get('model_revision')}' is not a pinned commit SHA. "
            "Set ZINDI_MODEL_REVISION=<40-char-sha> before final submission."
        )
    elif not report.get("upload_ready"):
        print(
            f"DO NOT UPLOAD: unresolved question_errors={len(report.get('question_errors', {}))}. "
            "Fix errors and rerun with ZINDI_RESUME_CHECKPOINT=1 to retry failed rows."
        )
    print("Submission generated & validated:", report)
    return report


if __name__ == "__main__":
    run_submission()
"""
        )
    )

    nb["cells"] = cells
    nb["metadata"]["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, str(output_path))
    return output_path


if __name__ == "__main__":
    out = build_notebook()
    print(f"Built self-contained notebook -> {out}")
