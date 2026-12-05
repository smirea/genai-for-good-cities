# SPDX-License-Identifier: Apache-2.0
"""End-to-end Zindi Phase 1 QA pipeline enforcing Train/Test separation and <=3B budget limits."""
from __future__ import annotations

import csv
import hashlib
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
    IMAGE_SUFFIXES,
    ManifestBM25Index,
    TabularSQLWorkspace,
    analyze_geojson_features,
    circumference_to_dbh_cm,
    compute_headway_minutes,
    count_points_within_metric_buffer,
    extract_docx_text_and_tables,
    extract_pdf_tables_and_text,
    gas_m3_to_kwh,
    inspect_cityjson_building,
    is_cityjson_file,
    m2_to_hectares,
    ocr_image_file,
    read_all_xlsx_sheets,
    safe_eval_math,
)

PIPELINE_VERSION = "2026.12.r3"
MAX_GEOJSON_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True)
class QuestionRow:
    question_id: str
    domain: str
    question: str
    context: str
    source_ids: list[str]
    split: str = "test"
    case_id: str = ""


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
        case_col = _pick_column(fieldnames, ("case_id", "CaseID", "case"))

        missing: list[str] = []
        if id_col is None:
            missing.append("ID/question_id")
        if q_col is None:
            missing.append("question/Question")
        if src_col is None:
            # Allow Test.csv without any source_ids column (manifest-wide BM25 retrieval takes over),
            # but still fail fast on mistyped source column headers like `SourceIDs`.
            typo_src = [
                h for h in fieldnames
                if h.lower().replace("_", "").replace("-", "") in {"sourceids", "sourceid", "sources", "files"}
            ]
            if typo_src:
                missing.append("source_ids/sources")
        if missing:
            raise CSVSchemaError(
                f"Questions CSV '{csv_path.name}' missing required column(s): {', '.join(missing)}. "
                f"Found headers: {fieldnames}"
            )
        assert id_col is not None and q_col is not None

        for row_num, row in enumerate(reader, start=2):
            qid = (row.get(id_col) or "").strip()
            if not qid:
                raise CSVSchemaError(f"Questions CSV '{csv_path.name}' row {row_num} has blank '{id_col}'.")
            if qid in seen_ids:
                raise CSVSchemaError(f"Questions CSV '{csv_path.name}' has duplicate question ID '{qid}'.")
            seen_ids.add(qid)
            raw_sources = (row.get(src_col) if src_col else "") or ""
            sids = [s.strip() for s in re.split(r"[;,|]", raw_sources) if s.strip()]
            rows.append(
                QuestionRow(
                    question_id=qid,
                    domain=((row.get(dom_col) if dom_col else None) or "general").strip().lower(),
                    question=(row.get(q_col) or "").strip(),
                    context=((row.get(ctx_col) if ctx_col else None) or "").strip(),
                    source_ids=sids,
                    split=split,
                    case_id=((row.get(case_col) if case_col else None) or "").strip(),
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
        sid_col = _pick_column(fieldnames, ("source_id", "ID", "dataset_id"))
        fname_col = _pick_column(fieldnames, ("filename", "file", "path", "relative_path"))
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


def _merge_allowed_datasets(manifest: dict[str, dict[str, str]], manifest_csv: Path, sources_dir: Path) -> dict[str, dict[str, str]]:
    merged = dict(manifest)
    for cand in (manifest_csv.parent / "AllowedDatasets.csv", sources_dir / "AllowedDatasets.csv"):
        if not cand.exists():
            continue
        try:
            extra = load_source_manifest(cand)
            for sid, meta in extra.items():
                merged.setdefault(sid, meta)
        except Exception:
            continue
    return merged


def _build_sources_file_index(sources_dir: Path) -> tuple[dict[str, Path], dict[str, list[Path]]]:
    """Index all files under sources_dir by relative POSIX path and basename for subfolder-safe resolution."""
    by_rel: dict[str, Path] = {}
    by_name: dict[str, list[Path]] = {}
    if not sources_dir.exists():
        return by_rel, by_name
    for path in sorted(sources_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(sources_dir).as_posix()
        by_rel[rel] = path
        by_rel[rel.lower()] = path
        by_name.setdefault(path.name.lower(), []).append(path)
    return by_rel, by_name


def _resolve_source_path(
    fname: str,
    sources_dir: Path,
    by_rel: dict[str, Path],
    by_name: dict[str, list[Path]],
) -> Path | None:
    if not fname:
        return None
    norm = fname.replace("\\", "/").lstrip("./")
    direct = sources_dir / norm
    if direct.exists() and direct.is_file():
        return direct
    if norm in by_rel:
        return by_rel[norm]
    if norm.lower() in by_rel:
        return by_rel[norm.lower()]
    # Strip a leading `sources/` prefix if the manifest repeats the folder name.
    if norm.lower().startswith("sources/"):
        stripped = norm[len("sources/") :]
        if stripped.lower() in by_rel:
            return by_rel[stripped.lower()]
    base = Path(norm).name.lower()
    hits = by_name.get(base) or []
    if len(hits) == 1:
        return hits[0]
    if hits:
        for h in hits:
            if norm.lower() in h.as_posix().lower():
                return h
        return hits[0]
    return None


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
    """Read bounded, question-aware text/table excerpts with a locator matching ONLY included pages/sheets/rows."""
    suffix = fpath.suffix.lower()
    keywords = _query_keywords(query_text)

    if suffix == ".pdf":
        pages = extract_pdf_tables_and_text(fpath)
        if not pages:
            return "", "empty PDF"

        rendered_pages: list[tuple[int, str]] = []
        for page in pages:
            tag = " [OCR]" if page.get("ocr_used") else (" [SCANNED_IMAGE_NO_OCR]" if page.get("needs_vision") else "")
            page_lines: list[str] = [f"[Page {page['page']}{tag}]"]
            if page["text"]:
                page_lines.append(str(page["text"]))
            elif page.get("needs_vision"):
                page_lines.append(f"Scanned page image without embedded text layer in {fpath.name} (requires OCR or vision model).")
            for tbl in page["tables"]:
                for row in tbl:
                    cells = [str(c).strip() if c is not None else "" for c in row]
                    if any(cells):
                        page_lines.append(" | ".join(cells))
            rendered_pages.append((int(page["page"]), "\n".join(page_lines)))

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
                selected.append((page_num, page_text[:budget]))
                remaining = 0

        selected.sort(key=lambda item: item[0])
        included_nums = [p for p, _ in selected]
        return "\n\n".join(txt for _, txt in selected), _format_page_locator(included_nums)

    if suffix == ".docx":
        doc = extract_docx_text_and_tables(fpath)
        blocks: list[tuple[str, str]] = []
        for idx, para in enumerate(doc["paragraphs"], start=1):
            blocks.append((f"p{idx}", f"[Paragraph {idx}] {para}"))
        for t_idx, tbl in enumerate(doc["tables"], start=1):
            t_txt = "\n".join(" | ".join(r) for r in tbl)
            blocks.append((f"table {t_idx}", f"[Table {t_idx}]\n{t_txt}"))
        if not blocks:
            return "", "empty DOCX"
        ranked = sorted(blocks, key=lambda b: _score_text_for_query(b[1], keywords), reverse=True)
        chosen: list[str] = []
        locs: list[str] = []
        used = 0
        for loc, text in ranked:
            if used + len(text) > max_chars and chosen:
                continue
            chosen.append(text[: max(200, max_chars - used)])
            locs.append(loc)
            used += len(text) + 2
            if used >= max_chars:
                break
        return "\n\n".join(chosen)[:max_chars], f"DOCX ({', '.join(locs[:6])})"

    if suffix in IMAGE_SUFFIXES:
        ocr_res = ocr_image_file(fpath)
        if ocr_res["text"]:
            conf_str = f", mean_conf={ocr_res['mean_confidence']}" if ocr_res["mean_confidence"] is not None else ""
            return ocr_res["text"][:max_chars], f"image OCR{conf_str}"
        return ocr_res["note"], "image (no OCR text available)"

    if suffix == ".xlsx":
        sheets = read_all_xlsx_sheets(fpath)
        sheet_blocks: list[tuple[str, str, list[int]]] = []
        for sh in sheets:
            rows = sh["rows"]
            if not rows:
                continue
            header_cells = [str(c).strip() if c is not None else "" for c in rows[0]]
            header_line = f"[Sheet {sh['sheet']}] Header: " + " | ".join(header_cells)
            ranked_rows: list[tuple[tuple[int, int], int, str]] = []
            for row_idx, row in enumerate(rows[1:], start=2):
                cells = [str(c).strip() if c is not None else "" for c in row]
                if any(cells):
                    entry = f"Row {row_idx}: " + " | ".join(cells)
                    ranked_rows.append((_score_text_for_query(entry, keywords), row_idx, entry))
            ranked_rows.sort(key=lambda item: (item[0][0], item[0][1], -item[1]), reverse=True)
            lines = [header_line]
            inc_rows: list[int] = [1]
            sh_budget = max(600, max_chars // max(1, len(sheets)))
            for _sc, r_idx, entry in ranked_rows:
                if sum(len(x) + 1 for x in lines) + len(entry) > sh_budget and len(lines) > 1:
                    break
                lines.append(entry)
                inc_rows.append(r_idx)
            sheet_blocks.append((sh["sheet"], "\n".join(lines), sorted(inc_rows)))

        sheet_blocks.sort(key=lambda sb: _score_text_for_query(sb[1], keywords), reverse=True)
        out_parts: list[str] = []
        loc_parts: list[str] = []
        rem = max_chars
        for sh_name, text, inc_rows in sheet_blocks:
            if rem <= 0:
                break
            chunk = text[:rem]
            out_parts.append(chunk)
            span = f"rows {inc_rows[0]}-{inc_rows[-1]}" if inc_rows else "empty"
            loc_parts.append(f"sheet {sh_name} ({span})")
            rem -= len(chunk) + 2
        return "\n\n".join(out_parts)[:max_chars], "; ".join(loc_parts) if loc_parts else "empty workbook"

    if suffix == ".csv":
        with fpath.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            reader = list(csv.reader(fh))
        if not reader:
            return "", "empty CSV"
        header_line = "Row 1: " + " | ".join(c.strip() for c in reader[0])
        scored_rows: list[tuple[tuple[int, int], int, str]] = []
        for row_idx, row in enumerate(reader[1:], start=2):
            if any(c.strip() for c in row):
                entry = f"Row {row_idx}: " + " | ".join(c.strip() for c in row)
                scored_rows.append((_score_text_for_query(entry, keywords), row_idx, entry))
        if keywords:
            scored_rows.sort(key=lambda item: (item[0][0], item[0][1], -item[1]), reverse=True)
        lines = [header_line]
        included_rows = [1]
        for _sc, row_idx, entry in scored_rows:
            if sum(len(x) + 1 for x in lines) + len(entry) > max_chars and len(lines) > 1:
                break
            lines.append(entry)
            included_rows.append(row_idx)
        included_rows.sort()
        row_span = f"rows {included_rows[0]}-{included_rows[-1]} of {len(reader)}"
        return "\n".join(lines)[:max_chars], row_span

    if suffix == ".geojson":
        try:
            if fpath.stat().st_size > MAX_GEOJSON_BYTES:
                return (
                    f"GeoJSON '{fpath.name}' exceeds {MAX_GEOJSON_BYTES // (1024 * 1024)} MiB in-memory excerpt limit.",
                    "GeoJSON size limit guard",
                )
            geo = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
            summary = analyze_geojson_features(geo)
            text = json.dumps(summary, ensure_ascii=False, indent=2)
            return text[:max_chars], f"GeoJSON metric summary ({summary['metric_crs']}, {summary['feature_count']} features)"
        except Exception:
            pass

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
    if b"\x00" in raw[:1024]:
        return f"Binary file '{fpath.name}' cannot be read as UTF-8 text.", "binary file"
    decoded = raw.decode("utf-8", errors="replace")
    if len(decoded) <= max_chars or not keywords:
        return decoded[:max_chars], f"chars 0-{min(len(decoded), max_chars)}"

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


def _extract_polygon_from_geojson(fpath: Path) -> list[list[float]] | None:
    try:
        if fpath.stat().st_size > MAX_GEOJSON_BYTES:
            return None
        geo = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None
    for feat in geo.get("features") or []:
        geom = feat.get("geometry") or {}
        if geom.get("type") == "Polygon" and geom.get("coordinates"):
            return geom["coordinates"][0]
        if geom.get("type") == "MultiPolygon" and geom.get("coordinates"):
            return geom["coordinates"][0][0]
    return None


def _deterministic_tool_solve(
    row: QuestionRow,
    resolved_files: list[tuple[str, Path]],
) -> tuple[str | None, list[str], list[str]]:
    """Run strictly non-generative fast-path tools where inputs match deterministically; never crash on schema mismatch."""
    q_low = row.question.lower()
    ctx_low = row.context.lower()
    evidence: list[str] = []

    # 1. CityJSON / CityJSONSeq 3D BAG building height & footprint area in metric CRS.
    for sid, fpath in resolved_files:
        if is_cityjson_file(fpath):
            m_obj = re.search(
                r"(NL\.IMBAG\.Pand\.[A-Za-z0-9._-]+|BLDG_[A-Za-z0-9._-]+)", row.question + " " + row.context
            )
            if m_obj:
                try:
                    info = inspect_cityjson_building(fpath, m_obj.group(1))
                    evidence.append(f"{sid} ({info['evidence']}, CRS={info['crs']})")
                    return (
                        f"Building {info['object_id']} has a height of {info['height_m']} m and a "
                        f"footprint area of {info['footprint_area_m2']} m² (computed in {info['crs']}).",
                        evidence,
                        [],
                    )
                except (KeyError, ValueError, json.JSONDecodeError):
                    pass

    # 2. Transit stop_times headway calculation (guarded against missing columns or <2 departures).
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() in {".csv", ".txt"} and "headway" in q_low:
            m_route = re.search(r"route\s+([A-Za-z0-9_-]+)", row.question, re.IGNORECASE)
            m_stop = re.search(r"stop\s+([A-Za-z0-9_-]+)", row.question, re.IGNORECASE)
            m_win = re.search(r"(\d{1,2}:\d{2})\s*(?:to|-|–)\s*(\d{1,2}:\d{2})", row.question)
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
                if not res.get("schema_error") and res.get("mean_headway_min") is not None:
                    scope_label = "weekday " if svc else ""
                    evidence.append(f"{sid} ({fpath.name}, {res.get('row_range', 'no rows')})")
                    return (
                        f"The mean {scope_label}headway for route {m_route.group(1)} at stop {m_stop.group(1)} "
                        f"between {m_win.group(1)} and {m_win.group(2)} is {res['mean_headway_min']} minutes "
                        f"across {res['count']} departures.",
                        evidence,
                        [],
                    )

    # 3. Metric buffer count of stops around a WGS84 polygon (inline context OR companion polygon GeoJSON).
    geojson_files = [(sid, fp) for sid, fp in resolved_files if fp.suffix.lower() == ".geojson"]
    for sid, fpath in geojson_files:
        if "within" in q_low and "m" in q_low:
            m_buf = re.search(r"within\s+(\d+(?:\.\d+)?)\s*m", q_low)
            m_poly = re.search(r"polygon\s*=\s*(\[\[.*?\]\])", row.context)
            poly: list[list[float]] | None = None
            if m_poly:
                try:
                    poly = json.loads(m_poly.group(1))
                except json.JSONDecodeError:
                    poly = None
            elif len(geojson_files) >= 2:
                for other_sid, other_fp in geojson_files:
                    if other_sid != sid:
                        poly = _extract_polygon_from_geojson(other_fp)
                        if poly:
                            break
            if m_buf and poly:
                try:
                    if fpath.stat().st_size > 50 * 1024 * 1024:
                        continue
                    geojson = json.loads(fpath.read_text(encoding="utf-8"))
                    has_points = any((f.get("geometry") or {}).get("type") == "Point" for f in geojson.get("features", []))
                    if has_points:
                        res = count_points_within_metric_buffer(geojson, poly, buffer_m=float(m_buf.group(1)))
                        evidence.append(f"{sid} ({fpath.name}, features={', '.join(res['feature_ids'])}, CRS={res['metric_crs']})")
                        return (
                            f"{res['count']} stops lie within {int(res['buffer_m'])} m of the target polygon "
                            f"(reprojected to {res['metric_crs']}): {', '.join(res['feature_ids'])}.",
                            evidence,
                            [],
                        )
                except Exception:
                    pass

    # 3b. GeoJSON LineString route length or Polygon area in metric CRS.
    for sid, fpath in geojson_files:
        if any(kw in q_low for kw in ("length", "distance", "kilometer", "kilometre", "km", "area", "hectare", "perimeter")):
            try:
                if fpath.stat().st_size > 50 * 1024 * 1024:
                    continue
                geo = json.loads(fpath.read_text(encoding="utf-8"))
                summary = analyze_geojson_features(geo)
                gcounts = summary["geometry_counts"]
                if ("length" in q_low or "km" in q_low or "kilometer" in q_low or "kilometre" in q_low) and (
                    gcounts.get("LineString", 0) > 0 or gcounts.get("MultiLineString", 0) > 0
                ):
                    evidence.append(f"{sid} ({fpath.name}, {summary['feature_count']} features, CRS={summary['metric_crs']})")
                    return (
                        f"Total route length in {fpath.name} is {summary['total_length_m']} m "
                        f"({summary['total_length_km']} km) across {summary['feature_count']} features "
                        f"(computed in {summary['metric_crs']}).",
                        evidence,
                        [],
                    )
                if ("area" in q_low or "hectare" in q_low) and (
                    gcounts.get("Polygon", 0) > 0 or gcounts.get("MultiPolygon", 0) > 0
                ):
                    evidence.append(f"{sid} ({fpath.name}, {summary['feature_count']} features, CRS={summary['metric_crs']})")
                    return (
                        f"Total polygon area in {fpath.name} is {summary['total_area_m2']} m² "
                        f"({summary['total_area_ha']} ha) across {summary['feature_count']} features "
                        f"(computed in {summary['metric_crs']}).",
                        evidence,
                        [],
                    )
            except Exception:
                pass

    # 4. Gas m3 -> kWh + payback across ALL workbook sheets, matching named measure/building when present.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".xlsx" and ("m3" in q_low or "m³" in q_low or "payback" in q_low):
            sheets = read_all_xlsx_sheets(fpath)
            m_cal = re.search(r"calorific_kwh_per_m3\s*=\s*(\d+(?:\.\d+)?)", ctx_low)
            m_vat = re.search(r"vat_rate\s*=\s*(\d+(?:\.\d+)?)", ctx_low)
            cal = float(m_cal.group(1)) if m_cal else 10.55
            vat = float(m_vat.group(1)) if m_vat else 0.0
            candidates: list[tuple[int, str, int, dict[str, Any]]] = []
            q_toks = _query_keywords(row.question + " " + row.context)
            for sh in sheets:
                rows = sh["rows"]
                if len(rows) < 2:
                    continue
                headers = [str(h or "").strip().lower() for h in rows[0]]
                if "gas_m3_saved" not in headers:
                    continue
                for r_idx, r in enumerate(rows[1:], start=2):
                    rec = dict(zip(headers, r, strict=False))
                    if rec.get("gas_m3_saved") is None:
                        continue
                    row_str = " ".join(str(v or "") for v in rec.values()).lower()
                    score = sum(1 for tok in q_toks if tok in row_str)
                    candidates.append((score, sh["sheet"], r_idx, rec))
            if candidates:
                candidates.sort(key=lambda c: c[0], reverse=True)
                _, sh_name, r_idx, rec = candidates[0]
                kwh = gas_m3_to_kwh(float(rec["gas_m3_saved"]), cal)
                tariff_ex_vat = float(rec.get("tariff_eur_per_kwh_ex_vat") or 0.0)
                capex = float(rec.get("capex_eur") or 0.0)
                annual_savings = kwh * tariff_ex_vat * (1.0 + vat)
                payback = round(capex / annual_savings, 2) if annual_savings > 0 else None
                evidence.append(f"{sid} ({fpath.name}!{sh_name} row {r_idx}) + Context")
                return (
                    f"Annual savings are {kwh:.1f} kWh ({annual_savings:.2f} EUR/year including "
                    f"{int(vat * 100)}% VAT at {cal} kWh/m³), giving a simple payback of {payback} years.",
                    evidence,
                    [],
                )

    # 5. Trees circumference -> DBH (C/pi) and generalized genus filter (any genus found in CSV/question).
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".csv" and "dbh" in q_low:
            try:
                with fpath.open("r", encoding="utf-8", errors="replace", newline="") as fh:
                    reader = csv.DictReader(fh)
                    fields = set(reader.fieldnames or [])
                    if "species" in fields and ("circumference_cm" in fields or "dbh_cm" in fields):
                        all_rows = list(enumerate(reader, start=2))
                        genera = sorted({(r.get("species") or "").strip().split()[0].lower() for _, r in all_rows if (r.get("species") or "").strip()})
                        target_genus = next((g for g in genera if re.search(rf"\b{re.escape(g)}\b", q_low)), None)
                        m_thresh = re.search(r"(?:>=|≥|at least|over|above)\s*(\d+(?:\.\d+)?)\s*cm", q_low)
                        thresh = float(m_thresh.group(1)) if m_thresh else 30.0
                        matching_ids: list[str] = []
                        for row_num, rec in all_rows:
                            species = (rec.get("species") or "").strip().lower()
                            if target_genus and not species.startswith(target_genus):
                                continue
                            if rec.get("dbh_cm"):
                                dbh = float(rec["dbh_cm"])
                            else:
                                circ = float(rec.get("circumference_cm") or 0.0)
                                dbh = circumference_to_dbh_cm(circ)
                            if dbh >= thresh:
                                tid = rec.get("tree_id") or rec.get("id") or f"row_{row_num}"
                                matching_ids.append(f"{tid} (row {row_num}, DBH={dbh:.1f} cm)")
                        genus_label = f"{target_genus.capitalize()}-genus " if target_genus else ""
                        evidence.append(f"{sid} ({fpath.name}: {'; '.join(matching_ids[:20])})")
                        return (
                            f"{len(matching_ids)} {genus_label}trees meet DBH >= {thresh:g} cm "
                            f"(computed as circumference / pi): {', '.join(matching_ids[:20])}.",
                            evidence,
                            [],
                        )
            except Exception:
                pass

    # 6. Green area in hectares with snapshot precedence or ridership coverage abstention.
    for sid, fpath in resolved_files:
        if fpath.suffix.lower() == ".json" and ("hectare" in q_low or "inventory" in q_low or "ridership" in q_low):
            try:
                doc = json.loads(fpath.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(doc, dict):
                continue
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
            if "snapshots" in doc and isinstance(doc["snapshots"], dict):
                m_snap = re.search(r"snapshot\s*=\s*([0-9-]+)", ctx_low)
                chosen = m_snap.group(1) if m_snap else sorted(doc["snapshots"].keys())[-1]
                snap_data = doc["snapshots"].get(chosen, {})
                area_m2 = snap_data.get("district_green_area_m2") if isinstance(snap_data, dict) else None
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

    # Fallback: extract question-aware excerpts (PDF/OCR/DOCX/XLSX/CSV/GeoJSON/JSONL/text) with exact included locators.
    excerpts: list[str] = []
    query_text = f"{row.question} {row.context}".strip()
    for sid, fpath in resolved_files:
        txt, locator = _extract_source_excerpt(fpath, query_text=query_text)
        if txt.strip():
            excerpts.append(f"[{sid} {fpath.name} ({locator})]\n{txt.strip()}")
            evidence.append(f"{sid} ({fpath.name}, {locator})")
    return None, evidence, excerpts


_TOOL_CALL_RE = re.compile(
    r"(?:^|[\s`*_>-])TOOL[_\s]CALL\s*[*`]*\s*:\s*[*`]*\s*(SQL_QUERY|CALC|GEO_ANALYZE|CITYJSON)\s+(.+?)\s*$",
    flags=re.IGNORECASE | re.MULTILINE,
)
_ANY_TOOL_CALL_MARKER_RE = re.compile(r"\bTOOL[_\s]CALL\b\s*[*`]*\s*:", flags=re.IGNORECASE)
_PINNED_REVISION_RE = re.compile(r"^[0-9a-f]{7,40}$", flags=re.IGNORECASE)


def _parse_tool_call(text: str) -> tuple[str, str] | None:
    m = _TOOL_CALL_RE.search(text)
    if not m:
        return None
    arg = m.group(2).strip().rstrip("`").strip()
    if arg.endswith("**"):
        arg = arg[:-2].strip()
    return m.group(1).upper(), arg


def _contains_tool_call_leak(text: str) -> bool:
    return _parse_tool_call(text) is not None or _ANY_TOOL_CALL_MARKER_RE.search(text) is not None


def _extract_final_answer(text: str) -> str:
    m = re.search(r"^\s*(?:[*`-]\s*)*FINAL[_\s]ANSWER\s*[*`]*\s*:\s*([\s\S]+)$", text, flags=re.IGNORECASE | re.MULTILINE)
    if m:
        return m.group(1).strip()
    return text.strip()


def _execute_model_tool_call(
    tool_name: str,
    tool_arg: str,
    *,
    sql_ws: TabularSQLWorkspace,
    files_by_sid: dict[str, Path],
) -> tuple[str, str | None, list[str]]:
    """Execute one non-generative tool requested by the <=3B model; returns (observation, evidence_note, numeric_tokens)."""
    if tool_name == "SQL_QUERY":
        res = sql_ws.execute_readonly_sql(tool_arg, max_rows=30)
        obs = json.dumps(res, ensure_ascii=False)
        nums = re.findall(r"-?\d+(?:\.\d+)?", obs)
        return obs[:2000], f"SQL_QUERY({tool_arg[:120]}) -> {res['returned_count']} rows", nums[:10]

    if tool_name == "CALC":
        val = safe_eval_math(tool_arg)
        obs = f"{tool_arg} = {val:g}"
        return obs, f"CALC({tool_arg}) = {val:g}", [f"{val:g}"]

    if tool_name == "GEO_ANALYZE":
        parts = tool_arg.split()
        sid = parts[0] if parts else ""
        fpath = files_by_sid.get(sid)
        if fpath is None:
            raise ValueError(f"Unknown GeoJSON source_id '{sid}'. Available: {sorted(files_by_sid)}")
        if fpath.stat().st_size > MAX_GEOJSON_BYTES:
            raise ValueError(f"GeoJSON file '{fpath.name}' exceeds 50 MB in-memory analysis cap.")
        pfilter: dict[str, str] = {}
        for tok in parts[1:]:
            if "=" in tok:
                k, v = tok.split("=", 1)
                pfilter[k.strip()] = v.strip()
        geo = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
        res = analyze_geojson_features(geo, property_filter=pfilter or None)
        obs = json.dumps(res, ensure_ascii=False)
        return obs[:2000], f"{sid} ({fpath.name}, CRS={res['metric_crs']}, count={res['feature_count']})", [
            str(res["feature_count"]),
            str(res["total_length_m"]),
            str(res["total_area_m2"]),
        ]

    if tool_name == "CITYJSON":
        parts = tool_arg.split(None, 1)
        if len(parts) != 2:
            raise ValueError("CITYJSON requires '<source_id> <object_id>'")
        sid, obj_id = parts[0].strip(), parts[1].strip()
        fpath = files_by_sid.get(sid)
        if fpath is None:
            raise ValueError(f"Unknown CityJSON source_id '{sid}'.")
        info = inspect_cityjson_building(fpath, obj_id)
        obs = json.dumps(info, ensure_ascii=False)
        nums = [str(v) for v in (info.get("height_m"), info.get("footprint_area_m2")) if v is not None]
        return obs[:2000], f"{sid} ({info['evidence']}, CRS={info['crs']})", nums

    raise ValueError(f"Unsupported tool '{tool_name}'")


def _hash_source_file(h: Any, path: Path) -> None:
    st = path.stat()
    h.update(f"{path.name}:{st.st_size}:".encode())
    with path.open("rb") as fh:
        while chunk := fh.read(65_536):
            h.update(chunk)


def _compute_run_fingerprint(
    *,
    model_id: str,
    model_revision: str,
    runtime_mode: str,
    split: str,
    seed: int,
    enable_thinking: bool,
    max_tool_steps: int,
    max_calls: int,
    max_tokens: int,
    questions_csv: Path,
    manifest_csv: Path,
    sources_dir: Path,
    resolved_manifest_files: list[tuple[str, Path]],
) -> str:
    h = hashlib.sha256()
    meta = {
        "pipeline_version": PIPELINE_VERSION,
        "model_id": model_id,
        "model_revision": model_revision,
        "runtime_mode": runtime_mode,
        "split": split,
        "seed": seed,
        "enable_thinking": enable_thinking,
        "max_tool_steps": max_tool_steps,
        "max_calls": max_calls,
        "max_tokens": max_tokens,
    }
    h.update(json.dumps(meta, sort_keys=True).encode("utf-8"))
    for path in (questions_csv, manifest_csv):
        if path.exists():
            h.update(path.read_bytes())
    for allowed_cand in (manifest_csv.parent / "AllowedDatasets.csv", sources_dir.parent / "AllowedDatasets.csv"):
        if allowed_cand.exists():
            h.update(b"allowed_datasets:")
            h.update(allowed_cand.read_bytes())
            break
    seen: set[Path] = set()
    for sid, fp in sorted(resolved_manifest_files, key=lambda item: (item[0], str(item[1]))):
        res_fp = fp.resolve()
        if res_fp in seen or not fp.exists():
            continue
        seen.add(res_fp)
        h.update(f"src:{sid}:".encode())
        _hash_source_file(h, fp)
    return h.hexdigest()[:24]


def _load_checkpoint(
    checkpoint_path: Path,
    *,
    expected_fingerprint: str,
    max_calls: int,
    max_tokens: int,
) -> dict[str, tuple[SubmissionEntry, int, int]]:
    loaded: dict[str, tuple[SubmissionEntry, int, int]] = {}
    if not checkpoint_path.exists():
        return loaded
    for line in checkpoint_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            if rec.get("run_fingerprint") != expected_fingerprint:
                continue
            if rec.get("status") != "ok":
                continue
            calls_used = int(rec.get("calls_used", 0))
            tokens_generated = int(rec.get("tokens_generated", 0))
            if calls_used < 0 or calls_used > max_calls or tokens_generated < 0 or tokens_generated > max_tokens:
                continue
            qid = str(rec["question_id"])
            ans = str(rec["answer"])
            if not ans.strip() or _contains_tool_call_leak(ans):
                continue
            loaded[qid] = (
                SubmissionEntry(
                    question_id=qid,
                    answer=ans,
                    evidence=[str(e) for e in rec.get("evidence", [])],
                ),
                calls_used,
                tokens_generated,
            )
        except Exception:
            continue
    return loaded


def _append_checkpoint(
    checkpoint_path: Path,
    entry: SubmissionEntry,
    *,
    status: str,
    run_fingerprint: str,
    calls_used: int,
    tokens_generated: int,
) -> None:
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    with checkpoint_path.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "question_id": entry.question_id,
                    "answer": entry.answer,
                    "evidence": entry.evidence,
                    "status": status,
                    "calls_used": calls_used,
                    "tokens_generated": tokens_generated,
                    "run_fingerprint": run_fingerprint,
                },
                ensure_ascii=False,
            )
            + "\n"
        )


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
    max_tool_steps: int = 4,
    allow_offline_test_output: bool = False,
    resume_from_checkpoint: bool = False,
    model_revision: str = "main",
) -> dict[str, Any]:
    questions = load_questions_csv(questions_csv, split=split)
    manifest = _merge_allowed_datasets(load_source_manifest(manifest_csv), manifest_csv, sources_dir)
    by_rel, by_name = _build_sources_file_index(sources_dir)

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

    # Guard against accidentally overwriting an official Submission.md with offline stub outputs.
    offline_smoke_redirect = False
    effective_output_md = output_md
    if (
        split.lower() == "test"
        and model_invoke_fn is None
        and not allow_offline_test_output
        and output_md.name.lower() == "submission.md"
    ):
        effective_output_md = output_md.with_name(f"{output_md.stem}.offline_smoke{output_md.suffix}")
        offline_smoke_redirect = True

    # Build a lazy manifest-wide BM25 index restricted strictly to manifest-listed official sources
    # (only falling back to directory scan if the manifest itself resolved zero files).
    all_manifest_files: list[tuple[str, Path]] = []
    seen_paths: set[Path] = set()
    for sid, meta in manifest.items():
        fp = _resolve_source_path(meta.get("filename", ""), sources_dir, by_rel, by_name)
        if fp is not None:
            all_manifest_files.append((sid, fp))
            seen_paths.add(fp.resolve())
    if not all_manifest_files:
        for fp in by_rel.values():
            if fp.resolve() not in seen_paths:
                all_manifest_files.append((fp.stem, fp))
                seen_paths.add(fp.resolve())

    bm25_index: ManifestBM25Index | None = None

    def _get_bm25() -> ManifestBM25Index:
        nonlocal bm25_index
        if bm25_index is None:
            bm25_index = ManifestBM25Index.build_from_files(all_manifest_files)
        return bm25_index

    def _default_offline_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
        _ = (max_new_tokens, seed)
        m_tool = re.search(r"TOOL_RESULT:\s*(.+)", prompt)
        if m_tool:
            ans = m_tool.group(1).strip()
        else:
            m_ex = re.search(r"SOURCE_EXCERPTS:\n([\s\S]+?)\n(?:TABULAR_SCHEMA:|TOOLS:|FINAL STEP:|Write a concise)", prompt)
            if m_ex:
                excerpt_text = m_ex.group(1).strip()
                ans = f"Source excerpt retrieved (run with ZINDI_USE_LIVE_MODEL=1 for synthesis): {excerpt_text[:400]}"
            else:
                ans = "Insufficient evidence in the provided source files."
        approx_tokens = max(1, len(ans.split()) * 2)
        return RawModelOutput(text=ans, generated_token_count=approx_tokens, thinking_token_count=0)

    invoker = model_invoke_fn or _default_offline_invoker
    run_fingerprint = _compute_run_fingerprint(
        model_id=gateway.spec.model_id,
        model_revision=model_revision,
        runtime_mode="live" if model_invoke_fn is not None else "offline_stub",
        split=split.lower(),
        seed=gateway.seed,
        enable_thinking=enable_thinking,
        max_tool_steps=max_tool_steps,
        max_calls=gateway.max_calls,
        max_tokens=gateway.max_generated_tokens,
        questions_csv=questions_csv,
        manifest_csv=manifest_csv,
        sources_dir=sources_dir,
        resolved_manifest_files=all_manifest_files,
    )
    checkpoint_path = effective_output_md.with_suffix(".checkpoint.jsonl")
    if not resume_from_checkpoint and checkpoint_path.exists():
        checkpoint_path.unlink()
    prior_entries = (
        _load_checkpoint(
            checkpoint_path,
            expected_fingerprint=run_fingerprint,
            max_calls=gateway.max_calls,
            max_tokens=gateway.max_generated_tokens,
        )
        if resume_from_checkpoint
        else {}
    )

    entries: list[SubmissionEntry] = []
    question_errors: dict[str, str] = {}

    for row in questions:
        assert_inference_only(row, mode="inference")
        if row.question_id in prior_entries:
            cached_entry, cached_calls, cached_tokens = prior_entries[row.question_id]
            gateway.record_restored_usage(
                row.question_id,
                calls_used=cached_calls,
                tokens_generated=cached_tokens,
            )
            entries.append(cached_entry)
            continue

        sql_ws = TabularSQLWorkspace()
        row_status = "ok"
        try:
            resolved_files: list[tuple[str, Path]] = []
            for sid in row.source_ids:
                meta = manifest.get(sid)
                fname = meta.get("filename") if meta else sid
                fp = _resolve_source_path(fname or "", sources_dir, by_rel, by_name)
                if fp is not None:
                    resolved_files.append((sid, fp))

            bm25_excerpts: list[str] = []
            bm25_evidence: list[str] = []
            if not resolved_files and all_manifest_files:
                hits = _get_bm25().search(f"{row.question} {row.context}", top_k=5)
                added_sids: set[str] = set()
                for _score, chunk in hits:
                    if chunk.source_id not in added_sids:
                        resolved_files.append((chunk.source_id, chunk.path))
                        added_sids.add(chunk.source_id)
                    bm25_excerpts.append(f"[{chunk.source_id} {chunk.filename} ({chunk.locator})]\n{chunk.text}")
                    bm25_evidence.append(f"{chunk.source_id} ({chunk.filename}, {chunk.locator})")

            tool_answer, evidence, excerpts = _deterministic_tool_solve(row, resolved_files)
            if not excerpts and bm25_excerpts:
                excerpts = bm25_excerpts
                evidence = bm25_evidence

            if tool_answer is not None:
                prompt = (
                    f"Question ID: {row.question_id}\n"
                    f"Context: {row.context}\n"
                    f"Question: {row.question}\n"
                    f"TOOL_RESULT: {tool_answer}\n"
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
                extracted_det = _extract_final_answer(clean_answer)
                if not extracted_det or _contains_tool_call_leak(extracted_det):
                    final_answer = "Insufficient evidence in the provided source files."
                else:
                    final_answer = extracted_det
            else:
                files_by_sid = {sid: fp for sid, fp in resolved_files}
                for sid, fp in resolved_files:
                    sql_ws.load_file(sid, fp)
                schema_block = sql_ws.schema_summary(max_chars=6000)

                if excerpts:
                    joined_excerpts = "\n\n".join(excerpts)[:7000]
                    evidence_block = f"SOURCE_EXCERPTS:\n{joined_excerpts}\n"
                else:
                    evidence_block = "TOOL_RESULT: Insufficient evidence in the provided source files.\n"

                tools_block = ""
                if schema_block or files_by_sid:
                    tools_block = (
                        (f"TABULAR_SCHEMA:\n{schema_block}\n" if schema_block else "")
                        + "TOOLS: If exact aggregation, filtering, joining, arithmetic, or geometry calculation is needed, "
                        "reply with ONE line: `TOOL_CALL: SQL_QUERY <SELECT ...>`, `TOOL_CALL: CALC <expr>`, "
                        "`TOOL_CALL: GEO_ANALYZE <source_id> [prop=val]`, or `TOOL_CALL: CITYJSON <source_id> <object_id>`. "
                        "Otherwise reply directly with the concise final answer.\n"
                    )

                scratch_history: list[str] = []
                tool_numeric_tokens: list[str] = []
                final_answer = "Insufficient evidence in the provided source files."

                for step in range(max_tool_steps + 1):
                    is_final_step = step == max_tool_steps or gateway.remaining_calls(row.question_id) <= 1
                    history_block = ("\n".join(scratch_history) + "\n") if scratch_history else ""
                    active_tools_block = (
                        "FINAL STEP: Do NOT emit TOOL_CALL. Output your concise natural English final answer now.\n"
                        if is_final_step
                        else tools_block
                    )
                    prompt = (
                        f"Question ID: {row.question_id}\n"
                        f"Context: {row.context}\n"
                        f"Question: {row.question}\n"
                        f"{evidence_block}"
                        f"{active_tools_block}"
                        f"{history_block}"
                        "Write a concise natural English answer containing only verified elements, exact units, and scope. "
                        "If the provided evidence does not answer the question, state Insufficient evidence."
                    )
                    raw_out = gateway.generate(
                        question_id=row.question_id,
                        prompt=prompt,
                        max_new_tokens=512,
                        invoke_fn=invoker,
                        purpose="synthesize_final_answer" if step == 0 else f"tool_step_{step}",
                        enable_thinking=enable_thinking,
                    )
                    clean_out, _ = strip_thinking_blocks(raw_out)
                    parsed_call = _parse_tool_call(clean_out) if not is_final_step else None
                    if parsed_call is not None and gateway.remaining_calls(row.question_id) >= 1:
                        t_name, t_arg = parsed_call
                        try:
                            obs, ev_note, nums = _execute_model_tool_call(
                                t_name, t_arg, sql_ws=sql_ws, files_by_sid=files_by_sid
                            )
                            scratch_history.append(f"TOOL_OBSERVATION[{t_name}]: {obs}")
                            if ev_note:
                                evidence.append(ev_note)
                            tool_numeric_tokens.extend(nums)
                        except Exception as tool_exc:
                            scratch_history.append(f"TOOL_ERROR[{t_name}]: {tool_exc}")
                        continue
                    extracted = _extract_final_answer(clean_out)
                    # Never ship a raw TOOL_CALL line as the final submission answer.
                    if not extracted or _contains_tool_call_leak(extracted):
                        final_answer = "Insufficient evidence in the provided source files."
                    else:
                        final_answer = extracted
                    break

                # Optional bounded numeric consistency repair if tool results produced numbers absent from final answer.
                if (
                    tool_numeric_tokens
                    and "insufficient evidence" not in final_answer.lower()
                    and not any(tok in final_answer for tok in tool_numeric_tokens)
                    and gateway.remaining_calls(row.question_id) >= 1
                    and gateway.remaining_tokens(row.question_id) >= 256
                ):
                    repair_prompt = (
                        f"Question ID: {row.question_id}\n"
                        f"Question: {row.question}\n"
                        f"Verified tool observations:\n" + "\n".join(scratch_history) + "\n"
                        f"Draft answer: {final_answer}\n"
                        "Rewrite the final answer so every number and unit matches the verified tool observations exactly."
                    )
                    try:
                        repaired = gateway.generate(
                            question_id=row.question_id,
                            prompt=repair_prompt,
                            max_new_tokens=256,
                            invoke_fn=invoker,
                            purpose="numeric_unit_verification",
                            enable_thinking=False,
                        )
                        clean_rep, _ = strip_thinking_blocks(repaired)
                        rep_extracted = _extract_final_answer(clean_rep) if clean_rep else ""
                        if rep_extracted and not _contains_tool_call_leak(rep_extracted):
                            final_answer = rep_extracted
                    except Exception:
                        # Keep the already-valid draft answer if the optional repair call fails.
                        pass

            entry = SubmissionEntry(question_id=row.question_id, answer=final_answer, evidence=evidence)
        except TrainTestLeakageError:
            raise
        except Exception as exc:
            row_status = "error"
            question_errors[row.question_id] = f"{type(exc).__name__}: {exc}"
            entry = SubmissionEntry(
                question_id=row.question_id,
                answer="Insufficient evidence in the provided source files.",
                evidence=[f"Processing fallback for {row.question_id}: source could not be parsed cleanly."],
            )
        finally:
            sql_ws.close()

        entries.append(entry)
        led = gateway.ledger(row.question_id)
        _append_checkpoint(
            checkpoint_path,
            entry,
            status=row_status,
            run_fingerprint=run_fingerprint,
            calls_used=led.calls_used,
            tokens_generated=led.tokens_generated,
        )

    md = render_submission_markdown(entries, template=template)
    expected_ids = template.question_ids if (template and template.question_ids) else [q.question_id for q in questions]
    validation_errors = validate_submission_markdown(md, expected_ids, template=template)
    for ent in entries:
        if _contains_tool_call_leak(ent.answer):
            validation_errors.append(f"{ent.question_id}: final answer contains raw TOOL_CALL protocol text")
    if validation_errors:
        raise ValueError(f"Generated submission failed validation: {validation_errors}")

    effective_output_md.parent.mkdir(parents=True, exist_ok=True)
    effective_output_md.write_text(md, encoding="utf-8")
    revision_pinned = bool(_PINNED_REVISION_RE.fullmatch(model_revision.strip()))
    upload_ready = (
        split.lower() == "test"
        and model_invoke_fn is not None
        and revision_pinned
        and not offline_smoke_redirect
        and len(question_errors) == 0
        and len(validation_errors) == 0
    )
    return {
        "questions_answered": len(entries),
        "output_path": str(effective_output_md),
        "offline_smoke_redirect": offline_smoke_redirect,
        "revision_pinned": revision_pinned,
        "model_revision": model_revision,
        "upload_ready": upload_ready,
        "run_fingerprint": run_fingerprint,
        "checkpoint_path": str(checkpoint_path),
        "question_errors": question_errors,
        "validation_errors": validation_errors,
        "budget_summary": gateway.summary(),
    }
