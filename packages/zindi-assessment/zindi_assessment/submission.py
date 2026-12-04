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


@dataclass(frozen=True)
class SubmissionTemplate:
    question_ids: list[str]
    answer_heading: str = "### Answer"
    evidence_heading: str = "### Evidence"


def parse_sample_submission_template(sample_md: str) -> SubmissionTemplate:
    """Inspect official SampleSubmission.md to extract exact question order and section headings."""
    sections = re.split(r"^##\s+", sample_md, flags=re.MULTILINE)
    qids: list[str] = []
    answer_heading = "### Answer"
    evidence_heading = "### Evidence"
    for raw in sections[1:]:
        lines = raw.splitlines()
        if not lines:
            continue
        qid = lines[0].strip()
        if qid:
            qids.append(qid)
        body = "\n".join(lines[1:])
        m_ans = re.search(r"^(###\s+.*answer.*)$", body, flags=re.IGNORECASE | re.MULTILINE)
        if m_ans:
            answer_heading = m_ans.group(1).strip()
        m_ev = re.search(r"^(###\s+.*evidence.*)$", body, flags=re.IGNORECASE | re.MULTILINE)
        if m_ev:
            evidence_heading = m_ev.group(1).strip()
    return SubmissionTemplate(
        question_ids=qids,
        answer_heading=answer_heading,
        evidence_heading=evidence_heading,
    )


def render_submission_markdown(
    entries: list[SubmissionEntry],
    *,
    template: SubmissionTemplate | None = None,
) -> str:
    """Render entries matching SampleSubmission.md headings and ID order when a template is provided."""
    ans_h = template.answer_heading if template else "### Answer"
    ev_h = template.evidence_heading if template else "### Evidence"
    ordered = list(entries)
    if template and template.question_ids:
        by_id = {e.question_id: e for e in entries}
        ordered = [by_id[qid] for qid in template.question_ids if qid in by_id]
        extra = [e for e in entries if e.question_id not in set(template.question_ids)]
        ordered.extend(extra)

    blocks: list[str] = []
    for entry in ordered:
        ev_lines = "\n".join(f"- {ev.strip()}" for ev in entry.evidence if ev.strip())
        if not ev_lines:
            ev_lines = "- No supporting evidence located in provided sources."
        blocks.append(
            f"## {entry.question_id}\n\n"
            f"{ans_h}\n{entry.answer.strip()}\n\n"
            f"{ev_h}\n{ev_lines}\n"
        )
    return "\n".join(blocks).strip() + "\n"


def validate_submission_markdown(
    markdown: str,
    expected_ids: list[str],
    *,
    template: SubmissionTemplate | None = None,
) -> list[str]:
    """Validate structure, exact ID coverage (no missing, no duplicates), and non-empty sections."""
    ans_h = template.answer_heading if template else "### Answer"
    ev_h = template.evidence_heading if template else "### Evidence"
    errors: list[str] = []
    sections = re.split(r"^##\s+", markdown, flags=re.MULTILINE)
    found_ids: list[str] = []

    for raw in sections[1:]:
        lines = raw.splitlines()
        qid = lines[0].strip()
        body = "\n".join(lines[1:])
        found_ids.append(qid)

        if ans_h not in body:
            errors.append(f"{qid}: missing '{ans_h}' heading")
        if ev_h not in body:
            errors.append(f"{qid}: missing '{ev_h}' heading")
        m_ans = re.search(rf"{re.escape(ans_h)}\s*\n([\s\S]*?)(?:\n{re.escape(ev_h)}|\Z)", body)
        if not m_ans or not m_ans.group(1).strip():
            errors.append(f"{qid}: blank answer")
        m_ev = re.search(rf"{re.escape(ev_h)}\s*\n([\s\S]*?)\Z", body)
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


def aggregate_case_domain_scores(question_case_scores: list[tuple[str, str, float]]) -> dict[str, float]:
    """Official Zindi hierarchy: question -> case mean -> domain mean -> equal-weight domain overall."""
    by_domain_case: dict[str, dict[str, list[float]]] = {}
    for domain, case_id, score in question_case_scores:
        by_domain_case.setdefault(domain, {}).setdefault(case_id, []).append(score)
    domain_means: dict[str, float] = {}
    for domain, cases in by_domain_case.items():
        case_means = [sum(vals) / len(vals) for vals in cases.values() if vals]
        if case_means:
            domain_means[domain] = round(sum(case_means) / len(case_means), 6)
    overall = round(sum(domain_means.values()) / len(domain_means), 6) if domain_means else 0.0
    return {**domain_means, "overall": overall}


def parse_submission_entries(markdown: str) -> dict[str, tuple[str, str]]:
    """Parse a rendered Submission.md back into `{question_id: (answer_text, evidence_text)}`."""
    out: dict[str, tuple[str, str]] = {}
    sections = re.split(r"^##\s+", markdown, flags=re.MULTILINE)
    for raw in sections[1:]:
        lines = raw.splitlines()
        if not lines:
            continue
        qid = lines[0].strip()
        body = "\n".join(lines[1:])
        m_ans = re.search(r"^###\s+[^\n]*answer[^\n]*\n([\s\S]*?)(?=^###\s+|\Z)", body, flags=re.IGNORECASE | re.MULTILINE)
        m_ev = re.search(r"^###\s+[^\n]*evidence[^\n]*\n([\s\S]*?)\Z", body, flags=re.IGNORECASE | re.MULTILINE)
        out[qid] = ((m_ans.group(1).strip() if m_ans else ""), (m_ev.group(1).strip() if m_ev else ""))
    return out


def score_prediction_against_gold(
    predicted_answer: str,
    predicted_evidence: str,
    gold_answer: str,
    gold_sources: list[str] | None = None,
) -> float:
    """Deterministic Train.csv local proxy for Zindi's 0.8*correctness + 0.2*correctness*evidence rubric."""
    pred_low = predicted_answer.lower()
    gold_low = gold_answer.lower()
    gold_nums = re.findall(r"-?\d+(?:\.\d+)?", gold_low)
    pred_nums = re.findall(r"-?\d+(?:\.\d+)?", pred_low)
    gold_toks = {t for t in re.findall(r"[a-z0-9]{3,}", gold_low)}
    pred_toks = {t for t in re.findall(r"[a-z0-9]{3,}", pred_low)}

    if gold_nums:
        matched_nums = 0
        for gn in gold_nums:
            gv = float(gn)
            if any(abs(float(pn) - gv) <= max(1e-2, abs(gv) * 0.01) for pn in pred_nums):
                matched_nums += 1
        num_ratio = matched_nums / len(gold_nums)
        correctness = 1.0 if num_ratio >= 0.99 else (0.5 if num_ratio >= 0.5 else 0.0)
    else:
        overlap = len(gold_toks & pred_toks) / max(1, len(gold_toks))
        correctness = 1.0 if overlap >= 0.6 else (0.5 if overlap >= 0.3 else 0.0)

    ev_low = predicted_evidence.lower()
    if gold_sources:
        ev_hits = sum(1 for s in gold_sources if s.lower() in ev_low)
        ev_support = 1.0 if ev_hits == len(gold_sources) else (0.5 if ev_hits > 0 else 0.0)
    else:
        ev_support = 1.0 if ev_low and "no supporting evidence" not in ev_low else 0.0

    return score_element(correctness, ev_support)
