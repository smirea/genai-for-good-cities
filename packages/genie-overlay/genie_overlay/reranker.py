# SPDX-License-Identifier: Apache-2.0
"""GENIE.AI reranking strategies and calibrated rank-weighted confidence aggregation."""
from __future__ import annotations

import math
from dataclasses import dataclass

from genie_overlay.protocol import RetrievedChunk
from genie_overlay.store import tokenize


@dataclass(frozen=True)
class RerankResult:
    selected: list[RetrievedChunk]
    retrieval_confidence_score: float
    is_grounded: bool
    strategy_used: str


def calibrate_score(raw: float, method: str = "sigmoid", temperature: float = 1.0) -> float:
    temp = max(1e-3, temperature)
    if method == "none":
        return max(0.0, min(1.0, raw))
    if method == "minmax":
        return max(0.0, min(1.0, raw))
    # Shifted sigmoid centered around 0.35 so low-overlap noise calibrates below 0.3
    # and strong grounded matches calibrate cleanly in 0.70–0.98.
    z = (raw - 0.32) / (0.18 * temp)
    return round(1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z)))), 4)


def compute_rank_weighted_confidence(scores: list[float], decay: float = 0.65) -> float:
    """Rank-weighted exponential-decay aggregate matching GENIE.AI retrieval_confidence_score."""
    if not scores:
        return 0.0
    num = 0.0
    den = 0.0
    for idx, score in enumerate(scores):
        w = decay**idx
        num += w * score
        den += w
    return round(max(0.0, min(1.0, num / den)), 4)


def _overlap_boost(query: str, chunk_text: str) -> float:
    q_terms = set(tokenize(query))
    if not q_terms:
        return 0.0
    c_terms = set(tokenize(chunk_text))
    hits = len(q_terms & c_terms)
    return hits / len(q_terms)


def rerank_chunks(
    query: str,
    candidates: list[RetrievedChunk],
    *,
    strategy: str = "slice",
    top_n: int = 3,
    threshold: float = 0.35,
    calibration: str = "sigmoid",
    temperature: float = 1.0,
    rank_decay: float = 0.65,
) -> RerankResult:
    if not candidates:
        return RerankResult(
            selected=[],
            retrieval_confidence_score=0.0,
            is_grounded=False,
            strategy_used=strategy,
        )

    rescored: list[RetrievedChunk] = []
    for chunk in candidates:
        overlap = _overlap_boost(query, f"{chunk.document_name} {chunk.text} {chunk.original_text}")
        raw = 0.55 * chunk.score + 0.45 * overlap
        if overlap <= 0.0 and chunk.lexical_score <= 0.0 and chunk.dense_score < 0.25:
            continue
        cal = calibrate_score(raw, method=calibration, temperature=temperature)
        rescored.append(chunk.model_copy(update={"score": cal}))

    rescored.sort(key=lambda c: c.score, reverse=True)

    # Filter out pure zero-relevance candidates so unrelated questions abstain cleanly.
    min_relevance = 0.25
    viable = [c for c in rescored if c.score >= min_relevance]

    if strategy == "slice":
        selected = viable[:top_n]
    elif strategy == "threshold":
        selected = [c for c in viable if c.score >= threshold]
    elif strategy == "slice_threshold":
        selected = [c for c in viable[:top_n] if c.score >= threshold]
    elif strategy == "knee_threshold":
        selected = []
        for idx, chunk in enumerate(viable[:top_n]):
            if idx > 0 and (viable[idx - 1].score - chunk.score) > 0.22:
                break
            selected.append(chunk)
    elif strategy == "adaptive":
        selected = []
        for idx, chunk in enumerate(viable[: max(top_n, 5)]):
            cutoff = threshold * (0.9**idx)
            if chunk.score >= cutoff or idx == 0:
                selected.append(chunk)
            if len(selected) >= top_n:
                break
    else:
        selected = viable[:top_n]

    conf = compute_rank_weighted_confidence([c.score for c in selected], decay=rank_decay)
    return RerankResult(
        selected=selected,
        retrieval_confidence_score=conf,
        is_grounded=bool(selected),
        strategy_used=strategy,
    )
