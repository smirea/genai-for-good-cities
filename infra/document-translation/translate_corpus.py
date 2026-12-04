# SPDX-License-Identifier: Apache-2.0
"""Operator-run offline corpus preprocessing CLI mirroring GENIE.AI document-translation.

Converts source municipal files (PDF, DOCX, XLSX, CSV, GeoJSON, DXF, MD) into
English-SSOT ingestion bundles while preserving original-language text, exact
locators, and protected municipal identifiers.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from genie_overlay.dataprep import extract_file_bytes
from genie_overlay.llm import LLMClient


def preprocess_file(input_path: Path, source_lang: str, output_path: Path) -> dict[str, object]:
    raw = input_path.read_bytes()
    units = extract_file_bytes(input_path.name, raw)
    llm = LLMClient()
    records = []
    for unit in units:
        en_text, status = llm.translate(unit.text, source_lang=source_lang, target_lang="en")
        records.append(
            {
                "locator": unit.locator,
                "original_language": source_lang,
                "original_text": unit.text,
                "english_projection": en_text,
                "translation_status": status,
                "metadata": unit.metadata,
            }
        )
    bundle = {
        "source_file": input_path.name,
        "original_language": source_lang,
        "target_ssot_language": "en",
        "unit_count": len(records),
        "units": records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="GENIE.AI English-SSOT offline document preprocessor")
    parser.add_argument("--input", required=True, type=Path, help="Input file (PDF/DOCX/XLSX/CSV/GeoJSON/DXF/MD)")
    parser.add_argument("--source-lang", required=True, choices=["sq", "sr", "uk", "mk", "en"])
    parser.add_argument("--output", required=True, type=Path, help="Output English-SSOT JSON bundle")
    args = parser.parse_args()
    bundle = preprocess_file(args.input, args.source_lang, args.output)
    print(f"Preprocessed {args.input.name} ({args.source_lang} -> en): {bundle['unit_count']} units -> {args.output}")


if __name__ == "__main__":
    main()
