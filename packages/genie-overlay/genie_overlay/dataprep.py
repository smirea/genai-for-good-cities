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


@dataclass(frozen=True)
class ExtractedUnit:
    locator: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


def extract_pdf_bytes(data: bytes) -> list[ExtractedUnit]:
    reader = PdfReader(io.BytesIO(data))
    units: list[ExtractedUnit] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            units.append(ExtractedUnit(locator=f"page:{idx}", text=text, metadata={"page": idx}))
    return units


def extract_docx_bytes(data: bytes) -> list[ExtractedUnit]:
    doc = DocxDocument(io.BytesIO(data))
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
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    units: list[ExtractedUnit] = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        headers = [str(h or f"col_{i}").strip() for i, h in enumerate(rows[0])]
        for r_idx, row in enumerate(rows[1:], start=2):
            if not any(v is not None and str(v).strip() for v in row):
                continue
            pairs = [
                f"{headers[i]}: {row[i]}"
                for i in range(min(len(headers), len(row)))
                if row[i] is not None and str(row[i]).strip()
            ]
            units.append(
                ExtractedUnit(
                    locator=f"sheet:{sheet_name}!row:{r_idx}",
                    text="; ".join(pairs),
                    metadata={"sheet": sheet_name, "row": r_idx},
                )
            )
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
    payload = json.loads(text)
    features = payload.get("features", []) if isinstance(payload, dict) else []
    units: list[ExtractedUnit] = []
    for idx, feat in enumerate(features, start=1):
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


def extract_dxf_bytes(data: bytes) -> list[ExtractedUnit]:
    """Experimental CAD/DXF extractor (MIT ezdxf) for text, mtext, and block attributes."""
    doc = ezdxf.read(io.StringIO(data.decode("utf-8", errors="replace")))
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
        parsed = json.loads(decoded)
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
