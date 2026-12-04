# SPDX-License-Identifier: Apache-2.0
"""Operator-run offline corpus preprocessing CLI mirroring GENIE.AI document-translation.

Converts source municipal files (PDF, DOCX, XLSX, CSV, GeoJSON, DXF, MD) into
English-SSOT ingestion bundles while preserving original-language text, exact
locators, and city-scoped EntityGlossary protected municipal identifiers.
Failed or offline translations are quarantined rather than written as English.
"""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path

from genie_overlay.dataprep import extract_file_bytes
from genie_overlay.entity_glossary import EntityGlossary
from genie_overlay.llm import LLMClient


def _load_glossary_for_city(city: str | None) -> EntityGlossary:
    if not city:
        return EntityGlossary()
    mod = importlib.import_module(f"projects.{city}.backend.domain")
    for fn_name in ("build_pristina_glossary", "build_rivne_glossary", "build_skopje_glossary"):
        fn = getattr(mod, fn_name, None)
        if callable(fn):
            return fn()
    return EntityGlossary()


def preprocess_file(
    input_path: Path,
    source_lang: str,
    output_path: Path,
    *,
    city: str | None = None,
    llm_client: LLMClient | None = None,
) -> dict[str, object]:
    raw = input_path.read_bytes()
    units = extract_file_bytes(input_path.name, raw)
    glossary = _load_glossary_for_city(city)
    llm = llm_client or LLMClient()
    records = []
    quarantined_count = 0
    for unit in units:
        if source_lang == "en":
            en_text: str | None = unit.text
            status = "passthrough_english"
            quarantined = False
            matched_entities: list[dict[str, object]] = []
        else:
            protected = glossary.protect(unit.text, preserve_surface=False)
            translated, status = llm.translate(protected.protected_text, source_lang=source_lang, target_lang="en")
            matched_entities = list(protected.matched_entities)
            if status in {"translated", "passthrough_english"}:
                en_text = protected.restore(translated)
                quarantined = False
            else:
                # Quarantine untranslated projections instead of indexing non-English text as English SSOT.
                en_text = None
                quarantined = True
                quarantined_count += 1
        records.append(
            {
                "locator": unit.locator,
                "original_language": source_lang,
                "original_text": unit.text,
                "english_projection": en_text,
                "translation_status": status,
                "quarantined": quarantined,
                "matched_entities": matched_entities,
                "metadata": unit.metadata,
            }
        )
    bundle = {
        "source_file": input_path.name,
        "city": city,
        "original_language": source_lang,
        "target_ssot_language": "en",
        "unit_count": len(records),
        "quarantined_count": quarantined_count,
        "units": records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="GENIE.AI English-SSOT offline document preprocessor")
    parser.add_argument("--input", required=True, type=Path, help="Input file (PDF/DOCX/XLSX/CSV/GeoJSON/DXF/MD)")
    parser.add_argument("--source-lang", required=True, choices=["sq", "sr", "uk", "mk", "en"])
    parser.add_argument("--city", default=None, help="Optional city slug to load city-specific EntityGlossary")
    parser.add_argument("--output", required=True, type=Path, help="Output English-SSOT JSON bundle")
    args = parser.parse_args()
    bundle = preprocess_file(args.input, args.source_lang, args.output, city=args.city)
    print(
        f"Preprocessed {args.input.name} ({args.source_lang} -> en): "
        f"{bundle['unit_count']} units ({bundle['quarantined_count']} quarantined) -> {args.output}"
    )


if __name__ == "__main__":
    main()
