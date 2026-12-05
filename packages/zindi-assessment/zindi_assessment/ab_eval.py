# SPDX-License-Identifier: Apache-2.0
"""Reproducible A/B evaluation runner for Zindi Profile A (Qwen3-1.7B) vs Profile B (Qwen3.5-2B).

Applies the promotion rule before spending leaderboard submissions:
Promote Profile B over Profile A ONLY if:
  1. B overall score >= A overall score
  2. No domain (transport, buildings, greenery) regresses by more than 0.02 (2 percentage points)
  3. Clean-kernel execution succeeds within budget (<=15 calls & <=12,000 generated tokens/question)
"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zindi_assessment.budget import GenerationGateway
from zindi_assessment.pipeline import run_zindi_pipeline
from zindi_assessment.submission import (
    aggregate_case_domain_scores,
    aggregate_domain_scores,
    parse_submission_entries,
    score_prediction_against_gold,
)


@dataclass(frozen=True)
class PromotionDecision:
    promote_b: bool
    reason: str
    score_a: dict[str, float]
    score_b: dict[str, float]


def decide_promotion(
    score_a: dict[str, float],
    score_b: dict[str, float],
    *,
    max_domain_regression: float = 0.02,
) -> PromotionDecision:
    if score_b.get("overall", 0.0) <= 0.0:
        return PromotionDecision(
            promote_b=False,
            reason=f"Profile B overall ({score_b.get('overall', 0.0):.4f}) is non-positive; refusing promotion on zero score.",
            score_a=score_a,
            score_b=score_b,
        )
    if score_b.get("overall", 0.0) < score_a.get("overall", 0.0):
        return PromotionDecision(
            promote_b=False,
            reason=f"Profile B overall ({score_b.get('overall', 0.0):.4f}) < Profile A ({score_a.get('overall', 0.0):.4f}).",
            score_a=score_a,
            score_b=score_b,
        )
    for domain in ("transport", "buildings", "greenery"):
        if domain in score_a and domain in score_b:
            drop = score_a[domain] - score_b[domain]
            if drop > max_domain_regression:
                return PromotionDecision(
                    promote_b=False,
                    reason=f"Domain '{domain}' regressed by {drop:.4f} (> {max_domain_regression:.4f} cap).",
                    score_a=score_a,
                    score_b=score_b,
                )
    return PromotionDecision(
        promote_b=True,
        reason="Profile B meets overall parity/gain with no domain regression > 2 points.",
        score_a=score_a,
        score_b=score_b,
    )


def score_submission_against_train_csv(submission_md: Path, train_csv: Path) -> dict[str, float]:
    """Score a generated Markdown submission against Train.csv gold answers using case-macro domain scoring."""
    parsed = parse_submission_entries(submission_md.read_text(encoding="utf-8"))
    case_rows: list[tuple[str, str, float]] = []
    with train_csv.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            qid = (row.get("ID") or row.get("question_id") or "").strip()
            if not qid:
                continue
            domain = (row.get("domain") or row.get("Domain") or "general").strip().lower()
            case_id = (row.get("case_id") or row.get("CaseID") or qid).strip()
            gold = (row.get("answer") or row.get("Answer") or row.get("gold_answer") or "").strip()
            raw_srcs = row.get("source_ids") or row.get("sources") or ""
            gold_srcs = [s.strip() for s in re.split(r"[;,|]", raw_srcs) if s.strip()]
            pred_ans, pred_ev = parsed.get(qid, ("", ""))
            sc = score_prediction_against_gold(pred_ans, pred_ev, gold, gold_srcs)
            case_rows.append((domain, case_id, sc))
    return aggregate_case_domain_scores(case_rows)


def run_ab_comparison(
    *,
    train_csv: Path,
    manifest_csv: Path,
    sources_dir: Path,
    work_dir: Path,
    scorer_fn: Any | None = None,
    invoker_a: Any | None = None,
    invoker_b: Any | None = None,
    sample_submission_md: Path | None = None,
) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_a = work_dir / "submission_A_qwen3_1_7b.md"
    out_b = work_dir / "submission_B_qwen35_2b.md"

    gw_a = GenerationGateway("Qwen/Qwen3-1.7B", seed=42)
    gw_b = GenerationGateway("Qwen/Qwen3.5-2B", seed=42)

    rep_a = run_zindi_pipeline(
        questions_csv=train_csv,
        manifest_csv=manifest_csv,
        sources_dir=sources_dir,
        output_md=out_a,
        gateway=gw_a,
        split="train",
        model_invoke_fn=invoker_a,
        sample_submission_md=sample_submission_md,
    )
    rep_b = run_zindi_pipeline(
        questions_csv=train_csv,
        manifest_csv=manifest_csv,
        sources_dir=sources_dir,
        output_md=out_b,
        gateway=gw_b,
        split="train",
        model_invoke_fn=invoker_b,
        sample_submission_md=sample_submission_md,
    )

    if scorer_fn is not None:
        scores_a = aggregate_domain_scores(scorer_fn(out_a))
        scores_b = aggregate_domain_scores(scorer_fn(out_b))
    else:
        scores_a = score_submission_against_train_csv(out_a, train_csv)
        scores_b = score_submission_against_train_csv(out_b, train_csv)

    if invoker_a is None or invoker_b is None:
        decision = PromotionDecision(
            promote_b=False,
            reason="Promotion requires two verified live model invokers (invoker_a and invoker_b); offline stubs cannot promote Profile B.",
            score_a=scores_a,
            score_b=scores_b,
        )
    elif rep_b.get("question_errors"):
        decision = PromotionDecision(
            promote_b=False,
            reason=f"Profile B had {len(rep_b['question_errors'])} unresolved processing error(s); keeping Profile A.",
            score_a=scores_a,
            score_b=scores_b,
        )
    else:
        decision = decide_promotion(scores_a, scores_b)

    payload = {
        "profile_a": {"model": "Qwen/Qwen3-1.7B", "scores": scores_a, "budget": rep_a["budget_summary"]},
        "profile_b": {"model": "Qwen/Qwen3.5-2B", "scores": scores_b, "budget": rep_b["budget_summary"]},
        "live_verified": invoker_a is not None and invoker_b is not None,
        "promote_b": decision.promote_b,
        "reason": decision.reason,
    }
    (work_dir / "ab_report.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
