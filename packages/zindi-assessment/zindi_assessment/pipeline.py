# SPDX-License-Identifier: Apache-2.0
"""End-to-end Zindi Phase 1 QA pipeline enforcing Train/Test separation and <=3B budget limits."""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zindi_assessment.budget import GenerationGateway, RawModelOutput, strip_thinking_blocks
from zindi_assessment.submission import (
    SubmissionEntry,
    SubmissionTemplate,
    parse_sample_submission_template,
    render_submission_markdown,
    validate_submission_markdown,
)
from zindi_assessment.tools import (
    circumference_to_dbh_cm,
    compute_headway_minutes,
    count_points_within_metric_buffer,
    extract_pdf_tables_and_text,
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


class CSVSchemaError(ValueError):
    """Raised on startup when Train/Test/Manifest CSV headers do not match expected columns."""


def _pick_column(fieldnames: list[str], candidates: tuple[str, ...]) -> str | None:
    for col in candidates:
        if col in fieldnames:
            return col
    return None


def load_questions_csv(csv_path: Path, *, split: str) -> list[QuestionRow]:
    rows: list[QuestionRow] = []
    seen_ids: set[str] = set()
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        if not fieldnames:
            raise CSVSchemaError(f"Questions CSV '{csv_path.name}' has no header row.")

        id_col = _pick_column(fieldnames, ("ID", "question_id"))
        q_col = _pick_column(fieldnames, ("question", "Question"))
        src_col = _pick_column(fieldnames, ("source_ids", "sources"))
        ctx_col = _pick_column(fieldnames, ("context", "Context"))
        dom_col = _pick_column(fieldnames, ("domain", "Domain"))

        missing: list[str] = []
        if id_col is None:
            missing.append("ID/question_id")
        if q_col is None:
            missing.append("question/Question")
        if src_col is None:
            missing.append("source_ids/sources")
        if missing:
            raise CSVSchemaError(
                f"Questions CSV '{csv_path.name}' missing required column(s): {', '.join(missing)}. "
                f"Found headers: {fieldnames}"
            )
        assert id_col is not None and q_col is not None and src_col is not None

        for row_num, row in enumerate(reader, start=2):
            qid = (row.get(id_col) or "").strip()
            if not qid:
                raise CSVSchemaError(f"Questions CSV '{csv_path.name}' row {row_num} has blank '{id_col}'.")
            if qid in seen_ids:
                raise CSVSchemaError(f"Questions CSV '{csv_path.name}' has duplicate question ID '{qid}'.")
            seen_ids.add(qid)
            raw_sources = row.get(src_col) or ""
            sids = [s.strip() for s in re.split(r"[;,|]", raw_sources) if s.strip()]
            rows.append(
                QuestionRow(
                    question_id=qid,
                    domain=((row.get(dom_col) if dom_col else None) or "general").strip().lower(),
                    question=(row.get(q_col) or "").strip(),
                    context=((row.get(ctx_col) if ctx_col else None) or "").strip(),
                    source_ids=sids,
                    split=split,
                )
            )
    return rows


def load_source_manifest(manifest_csv: Path) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    with manifest_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        if not fieldnames:
            raise CSVSchemaError(f"Source manifest CSV '{manifest_csv.name}' has no header row.")
        sid_col = _pick_column(fieldnames, ("source_id", "ID"))
        fname_col = _pick_column(fieldnames, ("filename", "file", "path"))
        missing: list[str] = []
        if sid_col is None:
            missing.append("source_id/ID")
        if fname_col is None:
            missing.append("filename/file/path")
        if missing:
            raise CSVSchemaError(
                f"Source manifest CSV '{manifest_csv.name}' missing required column(s): {', '.join(missing)}. "
                f"Found headers: {fieldnames}"
            )
        assert sid_col is not None and fname_col is not None

        for row_num, row in enumerate(reader, start=2):
            sid = (row.get(sid_col) or "").strip()
            if not sid:
                raise CSVSchemaError(f"Source manifest CSV '{manifest_csv.name}' row {row_num} has blank '{sid_col}'.")
            normalized = dict(row)
            normalized["filename"] = (row.get(fname_col) or "").strip()
            out[sid] = normalized
    return out


def assert_inference_only(row: QuestionRow, *, mode: str) -> None:
    if mode != "inference" and row.split.lower() == "test":
        raise TrainTestLeakageError(
            f"Rule violation: Test question '{row.question_id}' cannot be used in mode='{mode}'."
        )


_QUERY_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "that", "this", "what", "when", "where", "which",
        "how", "many", "much", "does", "are", "was", "were", "have", "has", "had", "into",
        "under", "per", "about", "between", "within", "using", "only", "provided", "source",
    }
)


def _query_keywords(query_text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]{3,}", query_text.lower())
        if tok not in _QUERY_STOPWORDS
    }


def _score_text_for_query(text: str, keywords: set[str]) -> tuple[int, int]:
    if not keywords:
        return (0, 0)
    low = text.lower()
    distinct = sum(1 for kw in keywords if kw in low)
    total = sum(low.count(kw) for kw in keywords)
    return (distinct, total)


def _format_page_locator(page_nums: list[int]) -> str:
    if not page_nums:
        return "no pages included"
    ordered = sorted(set(page_nums))
    if len(ordered) == 1:
        return f"page {ordered[0]}"
    if ordered == list(range(ordered[0], ordered[-1] + 1)):
        return f"pages {ordered[0]}-{ordered[-1]}"
    return "pages " + ", ".join(str(p) for p in ordered)


def _extract_source_excerpt(fpath: Path, *, query_text: str = "", max_chars: int = 3000) -> tuple[str, str]:
    """Read bounded, question-aware text/table excerpts with a locator matching ONLY included pages/rows."""
    suffix = fpath.suffix.lower()
    keywords = _query_keywords(query_text)

    if suffix == ".pdf":
        pages = extract_pdf_tables_and_text(fpath)
        if not pages:
            return "", "empty PDF"

        rendered_pages: list[tuple[int, str]] = []
        for page in pages:
            page_lines: list[str] = [f"[Page {page['page']}]"]
            if page["text"]:
                page_lines.append(str(page["text"]))
            for tbl in page["tables"]:
                for row in tbl:
                    cells = [str(c).strip() if c is not None else "" for c in row]
                    if any(cells):
                        page_lines.append(" | ".join(cells))
            rendered_pages.append((int(page["page"]), "\n".join(page_lines)))

        # Rank pages by question relevance so a long boilerplate Page 1 never drops the answer on Page 2+.
        ranked = sorted(
            rendered_pages,
            key=lambda item: (*_score_text_for_query(item[1], keywords), -item[0]),
            reverse=True,
        )
        selected: list[tuple[int, str]] = []
        remaining = max_chars
        for page_num, page_text in ranked:
            if remaining <= 0:
                break
            sep_cost = 2 if selected else 0
            if remaining <= sep_cost:
                break
            budget = remaining - sep_cost
            if len(page_text) <= budget:
                selected.append((page_num, page_text))
                remaining -= len(page_text) + sep_cost
            elif not selected or _score_text_for_query(page_text, keywords)[0] > 0:
                # Preserve at least the matching window of a relevant page rather than dropping it.
                selected.append((page_num, page_text[:budget]))
                remaining = 0

        selected.sort(key=lambda item: item[0])
        included_nums = [p for p, _ in selected]
        return "\n\n".join(txt for _, txt in selected), _format_page_locator(included_nums)

    if suffix == ".xlsx":
        tbl = read_xlsx_table(fpath)
        lines: list[str] = []
        included_rows: list[int] = []
        for row_idx, row in enumerate(tbl["rows"], start=1):
            cells = [str(c).strip() if c is not None else "" for c in row]
            if any(cells):
                entry = f"Row {row_idx}: " + " | ".join(cells)
                if lines and sum(len(x) + 1 for x in lines) + len(entry) > max_chars:
                    break
                lines.append(entry)
                included_rows.append(row_idx)
        row_span = f"rows {included_rows[0]}-{included_rows[-1]}" if included_rows else "empty sheet"
        return "\n".join(lines)[:max_chars], f"sheet {tbl['sheet']} ({row_span})"

    if suffix == ".csv":
        lines = []
        included_rows = []
        with fpath.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            for row_idx, row in enumerate(csv.reader(fh), start=1):
                if any(c.strip() for c in row):
                    entry = f"Row {row_idx}: " + " | ".join(c.strip() for c in row)
                    if lines and sum(len(x) + 1 for x in lines) + len(entry) > max_chars:
                        break
                    lines.append(entry)
                    included_rows.append(row_idx)
        row_span = f"rows {included_rows[0]}-{included_rows[-1]}" if included_rows else "empty CSV"
        return "\n".join(lines)[:max_chars], row_span

    if suffix == ".jsonl":
        lines = []
        included_lines: list[int] = []
        with fpath.open("r", encoding="utf-8", errors="replace") as fh:
            for line_num, line in enumerate(fh, start=1):
                if line.strip():
                    entry = f"Line {line_num}: {line.strip()[:600]}"
                    if lines and sum(len(x) + 1 for x in lines) + len(entry) > max_chars:
                        break
                    lines.append(entry)
                    included_lines.append(line_num)
        line_span = f"lines {included_lines[0]}-{included_lines[-1]}" if included_lines else "empty JSONL"
        return "\n".join(lines)[:max_chars], line_span

    with fpath.open("rb") as fh:
        raw = fh.read(max(max_chars * 8, 65_536))
    decoded = raw.decode("utf-8", errors="replace")
    if len(decoded) <= max_chars or not keywords:
        return decoded[:max_chars], f"chars 0-{min(len(decoded), max_chars)}"

    # Pick the highest-scoring window in long plain-text files.
    step = max(256, max_chars // 2)
    best_start = 0
    best_score = (-1, -1)
    for start in range(0, len(decoded), step):
        chunk = decoded[start : start + max_chars]
        sc = _score_text_for_query(chunk, keywords)
        if sc > best_score:
            best_score = sc
            best_start = start
    end = min(len(decoded), best_start + max_chars)
    return decoded[best_start:end], f"chars {best_start}-{end}"


def _deterministic_tool_solve(
    row: QuestionRow,
    sources_dir: Path,
    manifest: dict[str, dict[str, str]],
) -> tuple[str | None, list[str], list[str]]:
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

    # 1. CityJSON / CityJSONSeq 3D BAG building height & footprint area in metric CRS.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() in {".json", ".jsonl"} and (
            "cityjson" in fpath.name.lower() or "3dbag" in fpath.name.lower()
        ):
            m_obj = re.search(
                r"(NL\.IMBAG\.Pand\.[A-Za-z0-9._-]+|BLDG_[A-Za-z0-9._-]+)", row.question + " " + row.context
            )
            if m_obj:
                info = inspect_cityjson_building(fpath, m_obj.group(1))
                evidence.append(f"{sid} ({info['evidence']}, CRS={info['crs']})")
                return (
                    f"Building {info['object_id']} has a height of {info['height_m']} m and a "
                    f"footprint area of {info['footprint_area_m2']} m² (computed in {info['crs']}).",
                    evidence,
                    [],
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
                    [],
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
                    [],
                )

    # 4. Gas m3 -> kWh + payback with Context calorific value & VAT rule.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".xlsx" and ("m3" in q_low or "m³" in q_low or "payback" in q_low):
            tbl = read_xlsx_table(fpath)
            rows = tbl["rows"]
            if not rows:
                continue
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
                        [],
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
                        matching_ids.append(
                            f"{rec.get('tree_id')} (row {row_num}, DBH={circumference_to_dbh_cm(circ):.1f} cm)"
                        )
            evidence.append(f"{sid} ({fpath.name}: {'; '.join(matching_ids)})")
            return (
                f"{len(matching_ids)} Tilia-genus trees meet DBH >= {thresh:g} cm "
                f"(computed as circumference / pi): {', '.join(matching_ids)}.",
                evidence,
                [],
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
                        [],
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
                        [],
                    )

    # Fallback: extract question-aware excerpts (PDF/XLSX/CSV/JSON/JSONL/text) with exact included locators.
    excerpts: list[str] = []
    query_text = f"{row.question} {row.context}".strip()
    for sid, fpath in resolved_files:
        txt, locator = _extract_source_excerpt(fpath, query_text=query_text)
        if txt.strip():
            excerpts.append(f"[{sid} {fpath.name} ({locator})]\n{txt.strip()}")
            evidence.append(f"{sid} ({fpath.name}, {locator})")
    return None, evidence, excerpts


def run_zindi_pipeline(
    *,
    questions_csv: Path,
    manifest_csv: Path,
    sources_dir: Path,
    output_md: Path,
    gateway: GenerationGateway,
    split: str = "test",
    model_invoke_fn: Any | None = None,
    sample_submission_md: Path | None = None,
    enable_thinking: bool = False,
) -> dict[str, Any]:
    questions = load_questions_csv(questions_csv, split=split)
    manifest = load_source_manifest(manifest_csv)

    template: SubmissionTemplate | None = None
    if sample_submission_md is not None and sample_submission_md.exists():
        template = parse_sample_submission_template(sample_submission_md.read_text(encoding="utf-8"))
        if template.question_ids:
            q_ids = {q.question_id for q in questions}
            t_ids = set(template.question_ids)
            if q_ids != t_ids:
                raise CSVSchemaError(
                    f"Question IDs in '{questions_csv.name}' do not match '{sample_submission_md.name}'. "
                    f"Missing from CSV: {sorted(t_ids - q_ids)}; Extra in CSV: {sorted(q_ids - t_ids)}."
                )

    entries: list[SubmissionEntry] = []

    def _default_offline_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
        _ = (max_new_tokens, seed)
        m_tool = re.search(r"TOOL_RESULT:\s*(.+)", prompt)
        if m_tool:
            ans = m_tool.group(1).strip()
        else:
            m_ex = re.search(r"SOURCE_EXCERPTS:\n([\s\S]+?)\nWrite a concise natural English answer", prompt)
            if m_ex:
                excerpt_text = m_ex.group(1).strip()
                ans = f"Source excerpt retrieved (run with ZINDI_USE_LIVE_MODEL=1 for synthesis): {excerpt_text[:400]}"
            else:
                ans = "Insufficient evidence in the provided source files."
        approx_tokens = max(1, len(ans.split()) * 2)
        return RawModelOutput(text=ans, generated_token_count=approx_tokens, thinking_token_count=0)

    invoker = model_invoke_fn or _default_offline_invoker

    for row in questions:
        assert_inference_only(row, mode="inference")
        tool_answer, evidence, excerpts = _deterministic_tool_solve(row, sources_dir, manifest)

        if tool_answer is not None:
            evidence_block = f"TOOL_RESULT: {tool_answer}\n"
        elif excerpts:
            joined_excerpts = "\n\n".join(excerpts)[:8000]
            evidence_block = f"SOURCE_EXCERPTS:\n{joined_excerpts}\n"
        else:
            evidence_block = "TOOL_RESULT: Insufficient evidence in the provided source files.\n"

        prompt = (
            f"Question ID: {row.question_id}\n"
            f"Context: {row.context}\n"
            f"Question: {row.question}\n"
            f"{evidence_block}"
            "Write a concise natural English answer containing only verified elements, exact units, and scope. "
            "If the provided evidence does not answer the question, state Insufficient evidence."
        )
        raw_answer = gateway.generate(
            question_id=row.question_id,
            prompt=prompt,
            max_new_tokens=512,
            invoke_fn=invoker,
            purpose="synthesize_final_answer",
            enable_thinking=enable_thinking,
        )
        clean_answer, _ = strip_thinking_blocks(raw_answer)
        final_answer = clean_answer or "Insufficient evidence in the provided source files."
        entries.append(SubmissionEntry(question_id=row.question_id, answer=final_answer, evidence=evidence))

    md = render_submission_markdown(entries, template=template)
    expected_ids = template.question_ids if (template and template.question_ids) else [q.question_id for q in questions]
    validation_errors = validate_submission_markdown(md, expected_ids, template=template)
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
