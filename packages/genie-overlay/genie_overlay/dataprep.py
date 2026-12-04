# SPDX-License-Identifier: Apache-2.0
"""Non-copyleft document parsers and chunker matching GENIE.AI dataprep semantics."""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ezdxf
import openpyxl
from docx import Document as DocxDocument
from pypdf import PdfReader


class MalformedDocumentError(ValueError):
    """Raised when an uploaded binary or structured document cannot be parsed."""


@dataclass(frozen=True)
class ExtractedUnit:
    locator: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


def extract_pdf_bytes(data: bytes) -> list[ExtractedUnit]:
    try:
        reader = PdfReader(io.BytesIO(data))
        units: list[ExtractedUnit] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                units.append(ExtractedUnit(locator=f"page:{idx}", text=text, metadata={"page": idx}))
        return units
    except Exception as exc:
        raise MalformedDocumentError(f"Malformed PDF upload: {exc}") from exc


def extract_docx_bytes(data: bytes) -> list[ExtractedUnit]:
    try:
        doc = DocxDocument(io.BytesIO(data))
    except Exception as exc:
        raise MalformedDocumentError(f"Malformed DOCX upload: {exc}") from exc
    units: list[ExtractedUnit] = []
    for idx, para in enumerate(doc.paragraphs, start=1):
        text = para.text.strip()
        if text:
            units.append(ExtractedUnit(locator=f"para:{idx}", text=text, metadata={"paragraph": idx}))
    for t_idx, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            units.append(
                ExtractedUnit(
                    locator=f"table:{t_idx}",
                    text="\n".join(rows),
                    metadata={"table": t_idx},
                )
            )
    return units


def extract_xlsx_bytes(data: bytes) -> list[ExtractedUnit]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:
        raise MalformedDocumentError(f"Malformed XLSX upload: {exc}") from exc
    units: list[ExtractedUnit] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            non_empty = [
                (idx, row)
                for idx, row in enumerate(rows, start=1)
                if any(v is not None and str(v).strip() for v in row)
            ]
            if not non_empty:
                continue

            # Detect the first multi-cell header row; preserve title/metadata rows above it too.
            header_pos = 0
            for pos, (_row_num, row) in enumerate(non_empty):
                filled = [v for v in row if v is not None and str(v).strip()]
                if len(filled) >= 2:
                    header_pos = pos
                    break

            for row_num, row in non_empty[:header_pos]:
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if vals:
                    units.append(
                        ExtractedUnit(
                            locator=f"sheet:{sheet_name}!row:{row_num}",
                            text="; ".join(vals),
                            metadata={"sheet": sheet_name, "row": row_num},
                        )
                    )

            header_row_num, header_row = non_empty[header_pos]
            data_rows = non_empty[header_pos + 1 :]
            if not data_rows:
                # Single-row sheet or columnar key-value block with 1 row.
                vals = [str(v).strip() for v in header_row if v is not None and str(v).strip()]
                if vals:
                    units.append(
                        ExtractedUnit(
                            locator=f"sheet:{sheet_name}!row:{header_row_num}",
                            text="; ".join(vals),
                            metadata={"sheet": sheet_name, "row": header_row_num},
                        )
                    )
                continue

            max_cols = max(len(header_row), *(len(r) for _, r in data_rows))
            headers = [
                str(header_row[i]).strip() if i < len(header_row) and header_row[i] is not None and str(header_row[i]).strip() else f"col_{i}"
                for i in range(max_cols)
            ]
            for r_idx, row in data_rows:
                pairs = [
                    f"{headers[i]}: {str(row[i]).strip()}"
                    for i in range(len(row))
                    if row[i] is not None and str(row[i]).strip()
                ]
                if pairs:
                    units.append(
                        ExtractedUnit(
                            locator=f"sheet:{sheet_name}!row:{r_idx}",
                            text="; ".join(pairs),
                            metadata={"sheet": sheet_name, "row": r_idx},
                        )
                    )
    finally:
        wb.close()
    return units


def extract_csv_text(text: str) -> list[ExtractedUnit]:
    reader = csv.DictReader(io.StringIO(text))
    units: list[ExtractedUnit] = []
    for r_idx, row in enumerate(reader, start=2):
        pairs = [f"{k}: {v}" for k, v in row.items() if k and v is not None and str(v).strip()]
        if pairs:
            units.append(ExtractedUnit(locator=f"row:{r_idx}", text="; ".join(pairs), metadata={"row": r_idx}))
    return units


def extract_geojson_text(text: str) -> list[ExtractedUnit]:
    try:
        payload = json.loads(text)
    except Exception as exc:
        raise MalformedDocumentError(f"Malformed GeoJSON upload: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise MalformedDocumentError("Malformed GeoJSON upload: expected FeatureCollection object with features list.")
    features = payload.get("features", [])
    units: list[ExtractedUnit] = []
    for idx, feat in enumerate(features, start=1):
        if not isinstance(feat, dict):
            continue
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        fid = feat.get("id") or props.get("id") or props.get("tree_id") or props.get("parcel_id") or f"f{idx}"
        prop_str = "; ".join(f"{k}: {v}" for k, v in props.items() if v is not None)
        geom_str = f"geometry={geom.get('type')} coords={geom.get('coordinates')}"
        units.append(
            ExtractedUnit(
                locator=f"feature:{fid}",
                text=f"{prop_str}; {geom_str}",
                metadata={"feature_id": str(fid), "geometry_type": geom.get("type")},
            )
        )
    return units


_DXF_CODEPAGE_MAP: dict[str, str] = {
    "ANSI_1251": "cp1251",
    "ANSI_1250": "cp1250",
    "ANSI_1252": "cp1252",
    "ANSI_1253": "cp1253",
    "ANSI_1254": "cp1254",
    "ANSI_1257": "cp1257",
    "DOS866": "cp866",
    "UTF-8": "utf-8",
}


def _detect_dxf_encoding(data: bytes) -> str:
    head = data[:16384].decode("latin-1", errors="ignore")
    m = re.search(r"\$DWGCODEPAGE\s+3\s+([A-Za-z0-9_-]+)", head)
    if m:
        cp = m.group(1).strip().upper()
        if cp in _DXF_CODEPAGE_MAP:
            return _DXF_CODEPAGE_MAP[cp]
    # Also handle AC1021+ (R2007+) UTF-8 vs older R2000/R2004 ANSI files.
    try:
        data.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1251"


def extract_dxf_bytes(data: bytes) -> list[ExtractedUnit]:
    """Experimental CAD/DXF extractor (MIT ezdxf) respecting `$DWGCODEPAGE` (e.g. ANSI_1251)."""
    encoding = _detect_dxf_encoding(data)
    try:
        decoded = data.decode(encoding, errors="replace")
        doc = ezdxf.read(io.StringIO(decoded))
    except Exception as exc:
        raise MalformedDocumentError(f"Malformed DXF upload: {exc}") from exc
    msp = doc.modelspace()
    units: list[ExtractedUnit] = []
    for idx, entity in enumerate(msp, start=1):
        etype = entity.dxftype()
        layer = getattr(entity.dxf, "layer", "0")
        if etype == "TEXT":
            txt = (entity.dxf.text or "").strip()
            ins = getattr(entity.dxf, "insert", None)
            if txt:
                units.append(
                    ExtractedUnit(
                        locator=f"dxf:layer:{layer}#entity:{idx}",
                        text=f"[DXF TEXT layer={layer}] {txt}",
                        metadata={
                            "layer": layer,
                            "dxftype": etype,
                            "encoding": encoding,
                            "x": float(ins.x) if ins else None,
                            "y": float(ins.y) if ins else None,
                            "experimental_cad": True,
                        },
                    )
                )
        elif etype == "MTEXT":
            txt = entity.plain_text().strip()
            ins = getattr(entity.dxf, "insert", None)
            if txt:
                units.append(
                    ExtractedUnit(
                        locator=f"dxf:layer:{layer}#entity:{idx}",
                        text=f"[DXF MTEXT layer={layer}] {txt}",
                        metadata={
                            "layer": layer,
                            "dxftype": etype,
                            "encoding": encoding,
                            "x": float(ins.x) if ins else None,
                            "y": float(ins.y) if ins else None,
                            "experimental_cad": True,
                        },
                    )
                )
        elif etype == "INSERT":
            attribs = {a.dxf.tag: a.dxf.text for a in entity.attribs if a.dxf.text}
            if attribs:
                ins = getattr(entity.dxf, "insert", None)
                summary = "; ".join(f"{k}: {v}" for k, v in attribs.items())
                units.append(
                    ExtractedUnit(
                        locator=f"dxf:layer:{layer}#block:{entity.dxf.name}#{idx}",
                        text=f"[DXF BLOCK {entity.dxf.name} layer={layer}] {summary}",
                        metadata={
                            "layer": layer,
                            "dxftype": etype,
                            "encoding": encoding,
                            "block": entity.dxf.name,
                            "x": float(ins.x) if ins else None,
                            "y": float(ins.y) if ins else None,
                            "experimental_cad": True,
                        },
                    )
                )
    return units


def extract_file_bytes(filename: str, data: bytes) -> list[ExtractedUnit]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return extract_pdf_bytes(data)
    if suffix == ".docx":
        return extract_docx_bytes(data)
    if suffix == ".xlsx":
        return extract_xlsx_bytes(data)
    if suffix == ".csv":
        return extract_csv_text(data.decode("utf-8", errors="replace"))
    if suffix in {".geojson", ".json"}:
        decoded = data.decode("utf-8", errors="replace")
        try:
            parsed = json.loads(decoded)
        except Exception as exc:
            raise MalformedDocumentError(f"Malformed JSON upload: {exc}") from exc
        if isinstance(parsed, dict) and parsed.get("type") == "FeatureCollection":
            return extract_geojson_text(decoded)
        return [ExtractedUnit(locator="json:root", text=json.dumps(parsed, ensure_ascii=False))]
    if suffix == ".dxf":
        return extract_dxf_bytes(data)
    text = data.decode("utf-8", errors="replace").strip()
    return chunk_plain_text(text)


def chunk_plain_text(
    text: str,
    *,
    locator_prefix: str = "section",
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[ExtractedUnit]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text.strip()) if p.strip()]
    if not paragraphs:
        return []
    units: list[ExtractedUnit] = []
    buf: list[str] = []
    buf_len = 0
    chunk_num = 1

    for para in paragraphs:
        if buf_len + len(para) + 2 > max_chars and buf:
            joined = "\n\n".join(buf)
            units.append(ExtractedUnit(locator=f"{locator_prefix}:{chunk_num}", text=joined))
            chunk_num += 1
            tail = joined[-overlap_chars:] if overlap_chars > 0 and len(joined) > overlap_chars else ""
            buf = [tail, para] if tail else [para]
            buf_len = sum(len(x) for x in buf)
        else:
            buf.append(para)
            buf_len += len(para) + 2

    if buf:
        units.append(ExtractedUnit(locator=f"{locator_prefix}:{chunk_num}", text="\n\n".join(buf)))
    return units
