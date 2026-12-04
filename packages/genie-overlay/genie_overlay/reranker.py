# SPDX-License-Identifier: Apache-2.0
"""GENIE.AI reranking strategies (TEI cross-encoder + local overlap fallback) and confidence aggregation."""
from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Literal

import httpx

from genie_overlay.protocol import RetrievedChunk
from genie_overlay.store import tokenize


@dataclass(frozen=True)
class RerankResult:
    selected: list[RetrievedChunk]
    retrieval_confidence_score: float
    is_grounded: bool
    strategy_used: str
    reranker_backend: str = "local-overlap"
    retrieval_quality_band: Literal["high", "moderate", "low", "none"] = "none"


class TEIRerankerClient:
    """HTTP client for HuggingFace TEI cross-encoder (/rerank, Apache-2.0 BAAI/bge-reranker-v2-m3)."""

    def __init__(
        self,
        endpoint: str | None = None,
        *,
        http_client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.endpoint = (endpoint if endpoint is not None else os.getenv("TEI_RERANKER_ENDPOINT", "")).rstrip("/")
        self._client = http_client
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.endpoint)

    def score_pairs(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        payload = {"query": query, "texts": texts, "truncate": True}
        if self._client is not None:
            resp = self._client.post(f"{self.endpoint}/rerank", json=payload, timeout=self.timeout)
        else:
            resp = httpx.post(f"{self.endpoint}/rerank", json=payload, timeout=self.timeout)
        resp.raise_for_status()
        items = resp.json()
        scores = [0.0] * len(texts)
        for item in items:
            idx = int(item["index"])
            if 0 <= idx < len(scores):
                scores[idx] = float(item["score"])
        return scores


def quality_band_for_confidence(score: float, is_grounded: bool) -> Literal["high", "moderate", "low", "none"]:
    if not is_grounded or score <= 0.0:
        return "none"
    if score >= 0.72:
        return "high"
    if score >= 0.45:
        return "moderate"
    return "low"


def calibrate_score(raw: float, method: str = "sigmoid", temperature: float = 1.0) -> float:
    temp = max(1e-3, temperature)
    if method == "none":
        return max(0.0, min(1.0, raw))
    if method == "minmax":
        return max(0.0, min(1.0, raw))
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
    tei_reranker: TEIRerankerClient | None = None,
) -> RerankResult:
    if not candidates:
        return RerankResult(
            selected=[],
            retrieval_confidence_score=0.0,
            is_grounded=False,
            strategy_used=strategy,
            reranker_backend="tei-cross-encoder" if (tei_reranker and tei_reranker.enabled) else "local-overlap",
            retrieval_quality_band="none",
        )

    client = tei_reranker or TEIRerankerClient()
    rescored: list[RetrievedChunk] = []
    backend_used = "local-overlap"

    if client.enabled:
        texts = [f"{c.document_name} {c.text}" for c in candidates]
        tei_scores = client.score_pairs(query, texts)
        backend_used = "tei-cross-encoder"
        for chunk, raw_logit in zip(candidates, tei_scores, strict=True):
            cal = round(max(0.0, min(1.0, raw_logit)), 4) if 0.0 <= raw_logit <= 1.0 else calibrate_score(raw_logit, method=calibration, temperature=temperature)
            rescored.append(chunk.model_copy(update={"score": cal}))
    else:
        for chunk in candidates:
            overlap = _overlap_boost(query, f"{chunk.document_name} {chunk.text} {chunk.original_text}")
            raw = 0.55 * chunk.score + 0.45 * overlap
            if overlap <= 0.0 and chunk.lexical_score <= 0.0 and chunk.dense_score < 0.25:
                continue
            cal = calibrate_score(raw, method=calibration, temperature=temperature)
            rescored.append(chunk.model_copy(update={"score": cal}))

    rescored.sort(key=lambda c: c.score, reverse=True)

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
    grounded = bool(selected)
    return RerankResult(
        selected=selected,
        retrieval_confidence_score=conf,
        is_grounded=grounded,
        strategy_used=strategy,
        reranker_backend=backend_used,
        retrieval_quality_band=quality_band_for_confidence(conf, grounded),
    )
