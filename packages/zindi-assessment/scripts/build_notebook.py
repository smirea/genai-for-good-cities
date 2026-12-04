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
    # Remove multiline `from zindi_assessment... import (...)` blocks first.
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
            """# GenAI for Good Challenge: Cities Edition — Phase 1 Technical Assessment (Zindi)

**License:** Apache-2.0 | **Custom Packages:** None (100% self-contained stdlib + public PyPI packages)

## Compliance Guarantees
- **Single Generative Model (<= 3.0B parameters, Apache-2.0, ungated):**
  - Default baseline: `Qwen/Qwen3-1.7B` (2,031,739,904 params, Apache-2.0)
  - Pre-run alternative: `ibm-granite/granite-3.3-2b-instruct` (2,533,539,840 params, Apache-2.0)
  - Opt-in multimodal candidate: `Qwen/Qwen3.5-2B` (2,274,069,824 params, Apache-2.0; promote only after A/B check on `Train.csv`)
- **Hard Per-Question Budget Guard:** Maximum **15 model calls** and **12,000 generated tokens** per question (pre-inference reservation + post-inference reconciliation including thinking tokens, retries, and self-checks).
- **Non-Generative Analytical Tools Only:** `pypdf`, `pdfplumber`, `openpyxl`, `pyproj` (metric CRS projection), streaming CityJSON reader, AST-safe calculator, optional Tesseract CTC OCR. No SmolDocling, TrOCR, or TableFormer.
- **Strict Train/Test Separation:** Test questions and sources are strictly inference-only.
- **Submission:** Generates validated `Submission.md` matching `SampleSubmission.md`; review locally before uploading manually to Zindi.
"""
        )
    )

    cells.append(
        nbf.v4.new_code_cell(
            """# Cell 1: Configuration & Reproducibility Seeds (Edit paths when dropping official Zindi files)
from __future__ import annotations

import os
import random
from pathlib import Path

SEED = 42
random.seed(SEED)

# Freeze ONE model per run (never switch mid-run):
MODEL_ID = os.getenv("ZINDI_MODEL_ID", "Qwen/Qwen3-1.7B")
ENABLE_THINKING_ON_MATH = False
USE_LIVE_HF_MODEL = os.getenv("ZINDI_USE_LIVE_MODEL", "0") == "1"

DATA_DIR = Path(os.getenv("ZINDI_DATA_DIR", "./data/raw"))
SOURCES_DIR = DATA_DIR / "sources"
TEST_CSV = DATA_DIR / "Test.csv"
MANIFEST_CSV = DATA_DIR / "SourceManifest.csv"
OUTPUT_MD = Path(os.getenv("ZINDI_OUTPUT_MD", "./outputs/Submission.md"))

print(f"Configured model={MODEL_ID} | live_hf={USE_LIVE_HF_MODEL} | seed={SEED}")
"""
        )
    )

    for title, fname in [
        ("Cell 2: Verified <=3B Model Registry & Pre-Inference GenerationGateway", "budget.py"),
        ("Cell 3: Non-Generative Analytical Tools (CSV, XLSX, PDF, GeoJSON, CityJSON 3D BAG)", "tools.py"),
        ("Cell 4: SampleSubmission.md Renderer, Validator & Rubric Scorer", "submission.py"),
        ("Cell 5: End-to-End Inference-Only Zindi Pipeline", "pipeline.py"),
    ]:
        src = _strip_package_imports((SRC_DIR / fname).read_text(encoding="utf-8"))
        cells.append(nbf.v4.new_code_cell(f"# {title}\n{src}"))

    cells.append(
        nbf.v4.new_code_cell(
            """# Cell 6: Live Open-Source HuggingFace Transformers Loader (activated when ZINDI_USE_LIVE_MODEL=1)
def build_hf_invoker(model_id: str, seed: int = 42):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(seed)
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        torch_dtype="auto",
        device_map="auto",
    )
    model.eval()

    def _invoke(prompt: str, max_new_tokens: int, call_seed: int) -> RawModelOutput:
        torch.manual_seed(call_seed)
        messages = [
            {
                "role": "system",
                "content": (
                    "You answer municipal questions concisely in natural English using ONLY verified facts "
                    "from the provided tool output and excerpts. Always include exact units and geographic scope. "
                    "Never invent facts or contradict verified evidence."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        rendered = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(rendered, return_tensors="pt").to(model.device)
        with torch.no_grad():
            output_ids = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
            )
        new_ids = output_ids[0][inputs["input_ids"].shape[1] :]
        text = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
        return RawModelOutput(text=text, generated_token_count=int(new_ids.shape[0]), thinking_token_count=0)

    return _invoke


def run_submission():
    gateway = GenerationGateway(model_id=MODEL_ID, seed=SEED)
    invoker = build_hf_invoker(MODEL_ID, seed=SEED) if USE_LIVE_HF_MODEL else None
    if not TEST_CSV.exists() or not MANIFEST_CSV.exists():
        print(
            f"Official Zindi files not yet present at {DATA_DIR}. "
            "Drop Train.csv, Test.csv, SourceManifest.csv, and extracted sources/ here, then re-run."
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
