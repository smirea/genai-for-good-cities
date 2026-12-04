# SPDX-License-Identifier: Apache-2.0
"""SampleSubmission.md formatter, validator, and local Zindi rubric scorer."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SubmissionEntry:
    question_id: str
    answer: str
    evidence: list[str]


def render_submission_markdown(entries: list[SubmissionEntry]) -> str:
    """Render entries into the exact Zindi SampleSubmission.md structure."""
    blocks: list[str] = []
    for entry in entries:
        ev_lines = "\n".join(f"- {ev.strip()}" for ev in entry.evidence if ev.strip())
        if not ev_lines:
            ev_lines = "- No supporting evidence located in provided sources."
        blocks.append(
            f"## {entry.question_id}\n\n"
            f"### Answer\n{entry.answer.strip()}\n\n"
            f"### Evidence\n{ev_lines}\n"
        )
    return "\n".join(blocks).strip() + "\n"


def validate_submission_markdown(markdown: str, expected_ids: list[str]) -> list[str]:
    """Validate structure, exact ID coverage (no missing, no duplicates), and non-empty sections."""
    errors: list[str] = []
    sections = re.split(r"^##\s+", markdown, flags=re.MULTILINE)
    found_ids: list[str] = []

    for raw in sections[1:]:
        lines = raw.splitlines()
        qid = lines[0].strip()
        body = "\n".join(lines[1:])
        found_ids.append(qid)

        if "### Answer" not in body:
            errors.append(f"{qid}: missing '### Answer' heading")
        if "### Evidence" not in body:
            errors.append(f"{qid}: missing '### Evidence' heading")
        m_ans = re.search(r"### Answer\s*\n([\s\S]*?)(?:\n### Evidence|\Z)", body)
        if not m_ans or not m_ans.group(1).strip():
            errors.append(f"{qid}: blank answer")
        m_ev = re.search(r"### Evidence\s*\n([\s\S]*?)\Z", body)
        if not m_ev or not m_ev.group(1).strip():
            errors.append(f"{qid}: blank evidence")

    seen: set[str] = set()
    for qid in found_ids:
        if qid in seen:
            errors.append(f"Duplicate question ID: {qid}")
        seen.add(qid)

    expected_set = set(expected_ids)
    missing = [qid for qid in expected_ids if qid not in seen]
    extra = [qid for qid in found_ids if qid not in expected_set]
    if missing:
        errors.append(f"Missing Test IDs: {', '.join(missing)}")
    if extra:
        errors.append(f"Unexpected Test IDs: {', '.join(extra)}")
    return errors


def score_element(correctness: float, evidence_support: float) -> float:
    """Official Zindi element formula: 0.8 * correctness + 0.2 * correctness * evidence_support."""
    if correctness not in (0.0, 0.5, 1.0):
        raise ValueError(f"correctness must be in {{0, 0.5, 1}}, got {correctness}")
    if evidence_support not in (0.0, 0.5, 1.0):
        raise ValueError(f"evidence_support must be in {{0, 0.5, 1}}, got {evidence_support}")
    return round(0.8 * correctness + 0.2 * correctness * evidence_support, 6)


def score_question(element_scores: list[tuple[float, float]]) -> float:
    if not element_scores:
        return 0.0
    vals = [score_element(c, e) for c, e in element_scores]
    return round(sum(vals) / len(vals), 6)


def aggregate_domain_scores(question_scores: list[tuple[str, float]]) -> dict[str, float]:
    """Average equally across the three Zindi domains (transport, buildings, greenery)."""
    by_domain: dict[str, list[float]] = {}
    for domain, score in question_scores:
        by_domain.setdefault(domain, []).append(score)
    domain_means = {d: round(sum(vals) / len(vals), 6) for d, vals in by_domain.items() if vals}
    overall = round(sum(domain_means.values()) / len(domain_means), 6) if domain_means else 0.0
    return {**domain_means, "overall": overall}
