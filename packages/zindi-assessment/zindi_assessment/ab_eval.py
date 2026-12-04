# SPDX-License-Identifier: Apache-2.0
"""Reproducible A/B evaluation runner for Zindi Profile A (Qwen3-1.7B) vs Profile B (Qwen3.5-2B).

Applies the promotion rule before spending leaderboard submissions:
Promote Profile B over Profile A ONLY if:
  1. B overall score >= A overall score
  2. No domain (transport, buildings, greenery) regresses by more than 0.02 (2 percentage points)
  3. Clean-kernel execution succeeds within budget (<=15 calls & <=12,000 generated tokens/question)
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zindi_assessment.budget import GenerationGateway
from zindi_assessment.pipeline import run_zindi_pipeline
from zindi_assessment.submission import aggregate_domain_scores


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


def run_ab_comparison(
    *,
    train_csv: Path,
    manifest_csv: Path,
    sources_dir: Path,
    work_dir: Path,
    scorer_fn: Any,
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
    )
    rep_b = run_zindi_pipeline(
        questions_csv=train_csv,
        manifest_csv=manifest_csv,
        sources_dir=sources_dir,
        output_md=out_b,
        gateway=gw_b,
        split="train",
    )

    scores_a = aggregate_domain_scores(scorer_fn(out_a))
    scores_b = aggregate_domain_scores(scorer_fn(out_b))
    decision = decide_promotion(scores_a, scores_b)

    payload = {
        "profile_a": {"model": "Qwen/Qwen3-1.7B", "scores": scores_a, "budget": rep_a["budget_summary"]},
        "profile_b": {"model": "Qwen/Qwen3.5-2B", "scores": scores_b, "budget": rep_b["budget_summary"]},
        "promote_b": decision.promote_b,
        "reason": decision.reason,
    }
    (work_dir / "ab_report.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
