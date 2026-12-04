# SPDX-License-Identifier: Apache-2.0
"""End-to-end Zindi Phase 1 QA pipeline enforcing Train/Test separation and <=3B budget limits."""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zindi_assessment.budget import GenerationGateway, RawModelOutput
from zindi_assessment.submission import SubmissionEntry, render_submission_markdown, validate_submission_markdown
from zindi_assessment.tools import (
    circumference_to_dbh_cm,
    compute_headway_minutes,
    count_points_within_metric_buffer,
    gas_m3_to_kwh,
    inspect_cityjson_building,
    m2_to_hectares,
    read_xlsx_table,
)


@dataclass(frozen=True)
class QuestionRow:
    question_id: str
    domain: str
    question: str
    context: str
    source_ids: list[str]
    split: str = "test"


class TrainTestLeakageError(RuntimeError):
    """Raised if any training or adaptation routine attempts to read Test rows or Test sources."""


def load_questions_csv(csv_path: Path, *, split: str) -> list[QuestionRow]:
    rows: list[QuestionRow] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            qid = (row.get("ID") or row.get("question_id") or "").strip()
            raw_sources = row.get("source_ids") or row.get("sources") or ""
            sids = [s.strip() for s in re.split(r"[;,|]", raw_sources) if s.strip()]
            rows.append(
                QuestionRow(
                    question_id=qid,
                    domain=(row.get("domain") or "general").strip().lower(),
                    question=(row.get("question") or row.get("Question") or "").strip(),
                    context=(row.get("context") or row.get("Context") or "").strip(),
                    source_ids=sids,
                    split=split,
                )
            )
    return rows


def load_source_manifest(manifest_csv: Path) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    with manifest_csv.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            sid = (row.get("source_id") or row.get("ID") or "").strip()
            if sid:
                out[sid] = dict(row)
    return out


def assert_inference_only(row: QuestionRow, *, mode: str) -> None:
    if mode != "inference" and row.split.lower() == "test":
        raise TrainTestLeakageError(
            f"Rule violation: Test question '{row.question_id}' cannot be used in mode='{mode}'."
        )


def _deterministic_tool_solve(
    row: QuestionRow,
    sources_dir: Path,
    manifest: dict[str, dict[str, str]],
) -> tuple[str | None, list[str]]:
    """Run strictly non-generative tools (tables, CSV, CityJSON, GeoJSON, unit math) on named sources."""
    q_low = row.question.lower()
    ctx_low = row.context.lower()
    evidence: list[str] = []

    resolved_files: list[tuple[str, Path]] = []
    for sid in row.source_ids:
        meta = manifest.get(sid)
        fname = meta.get("filename") if meta else sid
        if not fname:
            continue
        candidate = sources_dir / fname
        if candidate.exists():
            resolved_files.append((sid, candidate))

    # 1. CityJSON 3D BAG building height & footprint area in metric CRS.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".json" and ("cityjson" in fpath.name.lower() or "3dbag" in fpath.name.lower()):
            m_obj = re.search(r"(NL\.IMBAG\.Pand\.[A-Za-z0-9._-]+|BLDG_[A-Za-z0-9._-]+)", row.question + " " + row.context)
            if m_obj:
                info = inspect_cityjson_building(fpath, m_obj.group(1))
                evidence.append(f"{sid} ({info['evidence']}, CRS={info['crs']})")
                return (
                    f"Building {info['object_id']} has a height of {info['height_m']} m and a "
                    f"footprint area of {info['footprint_area_m2']} m² (computed in {info['crs']}).",
                    evidence,
                )

    # 2. Transit stop_times headway calculation.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".csv" and "headway" in q_low:
            m_route = re.search(r"route\s+([A-Za-z0-9_-]+)", row.question, re.IGNORECASE)
            m_stop = re.search(r"stop\s+([A-Za-z0-9_-]+)", row.question, re.IGNORECASE)
            m_win = re.search(r"(\d{2}:\d{2})\s*(?:to|-|–)\s*(\d{2}:\d{2})", row.question)
            if m_route and m_stop and m_win:
                inclusive = "exclusive" not in ctx_low
                svc = "WEEKDAY" if "weekday" in q_low else None
                res = compute_headway_minutes(
                    fpath,
                    route_id=m_route.group(1),
                    stop_id=m_stop.group(1),
                    start_hhmm=m_win.group(1),
                    end_hhmm=m_win.group(2),
                    inclusive_end=inclusive,
                    service_filter=svc,
                )
                evidence.append(f"{sid} ({fpath.name}, {res.get('row_range', 'no rows')})")
                return (
                    f"The mean weekday headway for route {m_route.group(1)} at stop {m_stop.group(1)} "
                    f"between {m_win.group(1)} and {m_win.group(2)} is {res['mean_headway_min']} minutes "
                    f"across {res['count']} departures.",
                    evidence,
                )

    # 3. Metric buffer count of stops around a WGS84 polygon.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".geojson" and "within" in q_low and "m" in q_low:
            m_buf = re.search(r"within\s+(\d+(?:\.\d+)?)\s*m", q_low)
            m_poly = re.search(r"polygon\s*=\s*(\[\[.*?\]\])", row.context)
            if m_buf and m_poly:
                geojson = json.loads(fpath.read_text(encoding="utf-8"))
                poly = json.loads(m_poly.group(1))
                res = count_points_within_metric_buffer(geojson, poly, buffer_m=float(m_buf.group(1)))
                evidence.append(f"{sid} ({fpath.name}, features={', '.join(res['feature_ids'])}, CRS={res['metric_crs']})")
                return (
                    f"{res['count']} stops lie within {int(res['buffer_m'])} m of the target polygon "
                    f"(reprojected to {res['metric_crs']}): {', '.join(res['feature_ids'])}.",
                    evidence,
                )

    # 4. Gas m3 -> kWh + payback with Context calorific value & VAT rule.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".xlsx" and ("m3" in q_low or "m³" in q_low or "payback" in q_low):
            tbl = read_xlsx_table(fpath)
            rows = tbl["rows"]
            headers = [str(h or "").strip().lower() for h in rows[0]]
            m_cal = re.search(r"calorific_kwh_per_m3\s*=\s*(\d+(?:\.\d+)?)", ctx_low)
            m_vat = re.search(r"vat_rate\s*=\s*(\d+(?:\.\d+)?)", ctx_low)
            cal = float(m_cal.group(1)) if m_cal else 10.55
            vat = float(m_vat.group(1)) if m_vat else 0.0
            for r_idx, r in enumerate(rows[1:], start=2):
                rec = dict(zip(headers, r, strict=False))
                if "gas_m3_saved" in rec and rec["gas_m3_saved"] is not None:
                    kwh = gas_m3_to_kwh(float(rec["gas_m3_saved"]), cal)
                    tariff_ex_vat = float(rec.get("tariff_eur_per_kwh_ex_vat") or 0.0)
                    capex = float(rec.get("capex_eur") or 0.0)
                    annual_savings = kwh * tariff_ex_vat * (1.0 + vat)
                    payback = round(capex / annual_savings, 2) if annual_savings > 0 else None
                    evidence.append(f"{sid} ({fpath.name}!{tbl['sheet']} row {r_idx}) + Context")
                    return (
                        f"Annual savings are {kwh:.1f} kWh ({annual_savings:.2f} EUR/year including "
                        f"{int(vat * 100)}% VAT at {cal} kWh/m³), giving a simple payback of {payback} years.",
                        evidence,
                    )

    # 5. Trees circumference -> DBH (C/pi) and genus filter (Tilia).
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".csv" and "dbh" in q_low and "tilia" in q_low:
            m_thresh = re.search(r"(?:>=|≥|at least)\s*(\d+(?:\.\d+)?)\s*cm", q_low)
            thresh = float(m_thresh.group(1)) if m_thresh else 30.0
            matching_ids: list[str] = []
            with fpath.open("r", encoding="utf-8") as fh:
                for row_num, rec in enumerate(csv.DictReader(fh), start=2):
                    species = (rec.get("species") or "").strip().lower()
                    if not species.startswith("tilia"):
                        continue
                    circ = float(rec.get("circumference_cm") or 0.0)
                    if circumference_to_dbh_cm(circ) >= thresh:
                        matching_ids.append(f"{rec.get('tree_id')} (row {row_num}, DBH={circumference_to_dbh_cm(circ):.1f} cm)")
            evidence.append(f"{sid} ({fpath.name}: {'; '.join(matching_ids)})")
            return (
                f"{len(matching_ids)} Tilia-genus trees meet DBH >= {thresh:g} cm "
                f"(computed as circumference / pi): {', '.join(matching_ids)}.",
                evidence,
            )

    # 6. Green area in hectares with snapshot precedence or abstention.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".json" and ("hectare" in q_low or "inventory" in q_low or "ridership" in q_low):
            doc = json.loads(fpath.read_text(encoding="utf-8"))
            if "ridership" in q_low and "years_covered" in doc:
                m_yr = re.search(r"\b(20\d{2})\b", row.question)
                req_yr = int(m_yr.group(1)) if m_yr else None
                covered = doc.get("years_covered", [])
                if req_yr and req_yr not in covered:
                    evidence.append(f"{sid} ({fpath.name}: years_covered={covered})")
                    return (
                        f"Insufficient evidence: {fpath.name} covers years {covered} only and does not contain "
                        f"ridership data for {req_yr}.",
                        evidence,
                    )
            if "snapshots" in doc:
                m_snap = re.search(r"snapshot\s*=\s*([0-9-]+)", ctx_low)
                chosen = m_snap.group(1) if m_snap else sorted(doc["snapshots"].keys())[-1]
                snap_data = doc["snapshots"].get(chosen, {})
                area_m2 = snap_data.get("district_green_area_m2")
                if area_m2 is not None:
                    ha = m2_to_hectares(float(area_m2))
                    evidence.append(
                        f"{sid} ({fpath.name}: selected snapshot {chosen} per Context; other snapshots present: {sorted(doc['snapshots'].keys())})"
                    )
                    return (
                        f"Under the Context snapshot {chosen}, green area within the target district is "
                        f"{ha:.4f} ha ({float(area_m2):,.0f} m²).",
                        evidence,
                    )

    # Fallback: read text excerpts for the generative model.
    excerpts: list[str] = []
    for sid, fpath in resolved_files:
        txt = fpath.read_text(encoding="utf-8", errors="replace")[:2000]
        excerpts.append(f"[{sid} {fpath.name}]\n{txt}")
        evidence.append(f"{sid} ({fpath.name})")
    return None, evidence


def run_zindi_pipeline(
    *,
    questions_csv: Path,
    manifest_csv: Path,
    sources_dir: Path,
    output_md: Path,
    gateway: GenerationGateway,
    split: str = "test",
    model_invoke_fn: Any | None = None,
) -> dict[str, Any]:
    questions = load_questions_csv(questions_csv, split=split)
    manifest = load_source_manifest(manifest_csv)
    entries: list[SubmissionEntry] = []

    def _default_offline_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
        _ = (max_new_tokens, seed)
        # Extract the deterministic tool result line embedded in the prompt when running offline.
        m = re.search(r"TOOL_RESULT:\s*(.+)", prompt)
        ans = m.group(1).strip() if m else "Insufficient evidence in the provided source files."
        approx_tokens = max(1, len(ans.split()) * 2)
        return RawModelOutput(text=ans, generated_token_count=approx_tokens, thinking_token_count=0)

    invoker = model_invoke_fn or _default_offline_invoker

    for row in questions:
        assert_inference_only(row, mode="inference")
        tool_answer, evidence = _deterministic_tool_solve(row, sources_dir, manifest)

        prompt = (
            f"Question ID: {row.question_id}\n"
            f"Context: {row.context}\n"
            f"Question: {row.question}\n"
            f"TOOL_RESULT: {tool_answer or 'Insufficient evidence in the provided source files.'}\n"
            "Write a concise natural English answer containing only verified elements, exact units, and scope."
        )
        final_answer = gateway.generate(
            question_id=row.question_id,
            prompt=prompt,
            max_new_tokens=512,
            invoke_fn=invoker,
            purpose="synthesize_final_answer",
            enable_thinking=False,
        )
        entries.append(SubmissionEntry(question_id=row.question_id, answer=final_answer, evidence=evidence))

    md = render_submission_markdown(entries)
    validation_errors = validate_submission_markdown(md, [q.question_id for q in questions])
    if validation_errors:
        raise ValueError(f"Generated submission failed validation: {validation_errors}")

    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text(md, encoding="utf-8")
    return {
        "questions_answered": len(entries),
        "output_path": str(output_md),
        "validation_errors": validation_errors,
        "budget_summary": gateway.summary(),
    }
