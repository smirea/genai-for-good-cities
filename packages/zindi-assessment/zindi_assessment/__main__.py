# SPDX-License-Identifier: Apache-2.0
"""CLI entry point for running the Zindi Phase 1 assessment pipeline directly."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from zindi_assessment.budget import (
    APPROVED_ZINDI_MODELS,
    GenerationGateway,
    ModelPolicyError,
    RawModelOutput,
    strip_thinking_blocks,
)
from zindi_assessment.pipeline import run_zindi_pipeline

_PINNED_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")


def _resolve_pinned_revision(model_id: str, revision: str) -> str:
    """Resolve a mutable branch/tag to one immutable 40-char commit SHA BEFORE loading tokenizer or weights."""
    rev = revision.strip()
    if _PINNED_SHA_RE.fullmatch(rev):
        return rev
    from huggingface_hub import HfApi

    info = HfApi().model_info(model_id, revision=rev)
    sha = str(getattr(info, "sha", "") or "").strip()
    if not _PINNED_SHA_RE.fullmatch(sha):
        raise RuntimeError(f"Could not resolve immutable 40-char commit SHA for {model_id}@{rev}: got '{sha}'")
    return sha


def build_hf_invoker(
    model_id: str,
    *,
    seed: int = 42,
    enable_thinking: bool = False,
    revision: str = "main",
) -> tuple[Any, str]:
    """Load one approved <=3B HuggingFace model and return `(invoker, resolved_commit_sha)`."""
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
        resolved_rev = str(getattr(model.config, "_commit_hash", "") or pinned_rev)

        def _invoke_vlm(prompt: str, max_new_tokens: int, call_seed: int) -> RawModelOutput:
            torch.manual_seed(call_seed)
            messages = [
                {"role": "system", "content": [{"type": "text", "text": system_msg}]},
                {"role": "user", "content": [{"type": "text", "text": prompt}]},
            ]
            try:
                rendered = processor.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking
                )
            except TypeError:
                rendered = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = processor(text=[rendered], return_tensors="pt").to(model.device)
            with torch.no_grad():
                output_ids = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
            new_ids = output_ids[0][inputs["input_ids"].shape[1] :]
            raw_text = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
            clean_text, thought_text = strip_thinking_blocks(raw_text)
            total_tokens = int(new_ids.shape[0])
            thinking_tokens = len(tokenizer.encode(thought_text, add_special_tokens=False)) if thought_text else 0
            return RawModelOutput(
                text=clean_text,
                generated_token_count=max(0, total_tokens - thinking_tokens),
                thinking_token_count=thinking_tokens,
            )

        return _invoke_vlm, resolved_rev

    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=pinned_rev)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        revision=pinned_rev,
        torch_dtype="auto",
        device_map="auto",
    )
    model.eval()
    resolved_rev = str(getattr(model.config, "_commit_hash", "") or pinned_rev)

    def _invoke_text(prompt: str, max_new_tokens: int, call_seed: int) -> RawModelOutput:
        torch.manual_seed(call_seed)
        messages = [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": prompt},
        ]
        try:
            rendered = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking
            )
        except TypeError:
            rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(rendered, return_tensors="pt").to(model.device)
        with torch.no_grad():
            output_ids = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
        new_ids = output_ids[0][inputs["input_ids"].shape[1] :]
        raw_text = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
        clean_text, thought_text = strip_thinking_blocks(raw_text)
        total_tokens = int(new_ids.shape[0])
        thinking_tokens = len(tokenizer.encode(thought_text, add_special_tokens=False)) if thought_text else 0
        return RawModelOutput(
            text=clean_text,
            generated_token_count=max(0, total_tokens - thinking_tokens),
            thinking_token_count=thinking_tokens,
        )

    return _invoke_text, resolved_rev


def main() -> int:
    if any(arg in {"-h", "--help"} for arg in sys.argv[1:]):
        print(
            "Usage: uv run python -m zindi_assessment\n"
            "Environment variables:\n"
            "  ZINDI_MODEL_ID          Approved <=3B model (default: Qwen/Qwen3-1.7B)\n"
            "  ZINDI_MODEL_REVISION    Immutable HF commit SHA (default: main; auto-resolved on live load)\n"
            "  ZINDI_USE_LIVE_MODEL    1 to run live HuggingFace inference, 0 for offline smoke\n"
            "  ZINDI_DATA_DIR          Directory containing Test.csv, SourceManifest.csv, SampleSubmission.md, sources/\n"
            "  ZINDI_OUTPUT_MD         Target Submission.md output path\n"
            "  ZINDI_SPLIT             test (default) or train\n"
            "  ZINDI_RESUME_CHECKPOINT 1 to resume a fingerprinted run, 0 for fresh run (default)\n"
            "  ZINDI_ENABLE_THINKING   1 to enable thinking mode, 0 (default)\n"
        )
        return 0

    model_id = os.getenv("ZINDI_MODEL_ID", "Qwen/Qwen3-1.7B")
    model_revision = os.getenv("ZINDI_MODEL_REVISION", "main")
    use_live = os.getenv("ZINDI_USE_LIVE_MODEL", "0") == "1"
    enable_thinking = os.getenv("ZINDI_ENABLE_THINKING", "0") == "1"
    allow_offline = os.getenv("ZINDI_ALLOW_OFFLINE_SMOKE", "0") == "1"
    resume = os.getenv("ZINDI_RESUME_CHECKPOINT", "0") == "1"
    split = os.getenv("ZINDI_SPLIT", "test").strip().lower()
    seed = int(os.getenv("ZINDI_SEED", "42"))

    data_dir = Path(os.getenv("ZINDI_DATA_DIR", "./data/raw"))
    sources_dir = data_dir / "sources"
    questions_csv = data_dir / ("Train.csv" if split == "train" else "Test.csv")
    manifest_csv = data_dir / "SourceManifest.csv"
    sample_md = data_dir / "SampleSubmission.md"
    output_md = Path(os.getenv("ZINDI_OUTPUT_MD", "./outputs/Submission.md"))

    if not questions_csv.exists() or not manifest_csv.exists():
        print(
            f"Missing official Zindi files in {data_dir} ({questions_csv.name}, {manifest_csv.name}).",
            file=sys.stderr,
        )
        return 2

    gateway = GenerationGateway(model_id=model_id, seed=seed)
    invoker = None
    resolved_revision = model_revision
    if use_live:
        invoker, resolved_revision = build_hf_invoker(
            model_id,
            seed=seed,
            enable_thinking=enable_thinking,
            revision=model_revision,
        )

    report = run_zindi_pipeline(
        questions_csv=questions_csv,
        manifest_csv=manifest_csv,
        sources_dir=sources_dir,
        output_md=output_md,
        gateway=gateway,
        split=split,
        model_invoke_fn=invoker,
        sample_submission_md=sample_md if sample_md.exists() else None,
        enable_thinking=enable_thinking,
        allow_offline_test_output=allow_offline,
        resume_from_checkpoint=resume,
        model_revision=resolved_revision,
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
