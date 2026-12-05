# SPDX-License-Identifier: Apache-2.0
"""Pure domain logic, EntityGlossary, extraction, CRS matching, and SQLite store for Skopje."""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import shutil
import sqlite3
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

import pdfplumber
from genie_overlay.dataprep import (
    ExtractedUnit,
    MalformedDocumentError,
    chunk_plain_text,
    extract_csv_text,
    extract_docx_bytes,
    extract_dxf_bytes,
    extract_geojson_text,
    extract_pdf_bytes,
    extract_xlsx_bytes,
)
from genie_overlay.entity_glossary import EntityEntry, EntityGlossary, fold_for_matching
from genie_overlay.geo import geometry_centroid, haversine_m, point_in_polygon, transform_point
from pydantic import BaseModel, ConfigDict, Field, field_validator

OKF_GRAPH_NAME = "OKF_skopje_v1"
REVIEW_APPROVED_LABEL = "review_status_approved"
SYNTHETIC_TREE_ID_PREFIX = "SKP-TREE-"
LOW_OCR_CONFIDENCE_THRESHOLD = 0.75


class DomainError(Exception):
    """Base domain error mapped to HTTP status codes at the FastAPI boundary."""

    def __init__(self, code: str, message: str, detail: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail or {}


class DomainPermissionError(DomainError):
    """Caller lacks required role (HTTP 403)."""


class DomainNotFoundError(DomainError):
    """Resource not found (HTTP 404)."""


class DomainConflictError(DomainError):
    """Optimistic concurrency or state conflict (HTTP 409)."""


class DomainValidationError(DomainError):
    """Unresolved ambiguity, unverified OCR, or invalid domain input (HTTP 422)."""


class UnsupportedCadFormatError(DomainError):
    """Unsupported proprietary/GPL CAD format such as DWG (HTTP 415)."""


@dataclass(frozen=True)
class MunicipalityDef:
    municipality_id: str
    name_mk: str
    name_mk_latn: str
    name_sq: str
    name_en: str
    aliases: tuple[str, ...]
    lon: float
    lat: float
    synthetic_uhi_delta_c: float
    synthetic_biotope_canopy_pct: float
    synthetic_impervious_pct: float


# All 10 constituent municipalities of the City of Skopje (synthetic UHI/biotope layers).
SKOPJE_MUNICIPALITIES: tuple[MunicipalityDef, ...] = (
    MunicipalityDef(
        municipality_id="SKP-MUN-CENTAR",
        name_mk="Центар",
        name_mk_latn="Centar",
        name_sq="Qendër",
        name_en="Centar",
        aliases=("Центар", "Centar", "Qendër", "Qender", "Opstina Centar", "Општина Центар"),
        lon=21.4314,
        lat=41.9965,
        synthetic_uhi_delta_c=3.9,
        synthetic_biotope_canopy_pct=14.2,
        synthetic_impervious_pct=74.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-KARPOS",
        name_mk="Карпош",
        name_mk_latn="Karpoš",
        name_sq="Karposh",
        name_en="Karposh",
        aliases=("Карпош", "Karpoš", "Karpos", "Karposh", "Општина Карпош", "Komuna e Karposhit"),
        lon=21.4090,
        lat=42.0020,
        synthetic_uhi_delta_c=3.1,
        synthetic_biotope_canopy_pct=21.8,
        synthetic_impervious_pct=61.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-AERODROM",
        name_mk="Аеродром",
        name_mk_latn="Aerodrom",
        name_sq="Aerodrom",
        name_en="Aerodrom",
        aliases=("Аеродром", "Aerodrom", "Општина Аеродром"),
        lon=21.4660,
        lat=41.9858,
        synthetic_uhi_delta_c=3.6,
        synthetic_biotope_canopy_pct=16.5,
        synthetic_impervious_pct=68.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-KISELA_VODA",
        name_mk="Кисела Вода",
        name_mk_latn="Kisela Voda",
        name_sq="Kisella Vodë",
        name_en="Kisela Voda",
        aliases=("Кисела Вода", "Kisela Voda", "Kisella Vodë", "Kisella Vode", "Општина Кисела Вода"),
        lon=21.4420,
        lat=41.9765,
        synthetic_uhi_delta_c=3.2,
        synthetic_biotope_canopy_pct=18.4,
        synthetic_impervious_pct=64.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-CAIR",
        name_mk="Чаир",
        name_mk_latn="Čair",
        name_sq="Çair",
        name_en="Chair",
        aliases=("Чаир", "Čair", "Çair", "Cair", "Chair", "Општина Чаир", "Komuna e Çairit"),
        lon=21.4410,
        lat=42.0155,
        synthetic_uhi_delta_c=4.2,
        synthetic_biotope_canopy_pct=11.6,
        synthetic_impervious_pct=78.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-GAZI_BABA",
        name_mk="Гази Баба",
        name_mk_latn="Gazi Baba",
        name_sq="Gazi Babë",
        name_en="Gazi Baba",
        aliases=("Гази Баба", "Gazi Baba", "Gazi Babë", "Gazi Babe", "Општина Гази Баба"),
        lon=21.4680,
        lat=42.0120,
        synthetic_uhi_delta_c=2.9,
        synthetic_biotope_canopy_pct=24.5,
        synthetic_impervious_pct=55.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-BUTEL",
        name_mk="Бутел",
        name_mk_latn="Butel",
        name_sq="Butel",
        name_en="Butel",
        aliases=("Бутел", "Butel", "Општина Бутел"),
        lon=21.4450,
        lat=42.0310,
        synthetic_uhi_delta_c=2.6,
        synthetic_biotope_canopy_pct=22.9,
        synthetic_impervious_pct=53.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-GJORCE_PETROV",
        name_mk="Ѓорче Петров",
        name_mk_latn="Gjorče Petrov",
        name_sq="Gjorçe Petrov",
        name_en="Gjorche Petrov",
        aliases=(
            "Ѓорче Петров",
            "Gjorče Petrov",
            "Gjorçe Petrov",
            "Gjorce Petrov",
            "Gjorche Petrov",
            "Општина Ѓорче Петров",
        ),
        lon=21.3530,
        lat=42.0070,
        synthetic_uhi_delta_c=2.4,
        synthetic_biotope_canopy_pct=27.1,
        synthetic_impervious_pct=48.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-SARAJ",
        name_mk="Сарај",
        name_mk_latn="Saraj",
        name_sq="Saraj",
        name_en="Saraj",
        aliases=("Сарај", "Saraj", "Општина Сарај", "Komuna e Sarajit"),
        lon=21.3250,
        lat=42.0000,
        synthetic_uhi_delta_c=1.6,
        synthetic_biotope_canopy_pct=36.4,
        synthetic_impervious_pct=34.0,
    ),
    MunicipalityDef(
        municipality_id="SKP-MUN-SUTO_ORIZARI",
        name_mk="Шуто Оризари",
        name_mk_latn="Šuto Orizari",
        name_sq="Shuto Orizarë",
        name_en="Shuto Orizari",
        aliases=(
            "Шуто Оризари",
            "Šuto Orizari",
            "Suto Orizari",
            "Shuto Orizarë",
            "Shuto Orizare",
            "Shuto Orizari",
            "Општина Шуто Оризари",
        ),
        lon=21.4250,
        lat=42.0400,
        synthetic_uhi_delta_c=3.4,
        synthetic_biotope_canopy_pct=13.8,
        synthetic_impervious_pct=71.0,
    ),
)

MUNICIPALITY_BY_ID: dict[str, MunicipalityDef] = {m.municipality_id: m for m in SKOPJE_MUNICIPALITIES}

_FOLDED_MUNICIPALITY_MAP: dict[str, MunicipalityDef] = {}
for _m in SKOPJE_MUNICIPALITIES:
    for _alias in (_m.municipality_id, _m.name_mk, _m.name_mk_latn, _m.name_sq, _m.name_en, *_m.aliases):
        _FOLDED_MUNICIPALITY_MAP[fold_for_matching(_alias)] = _m


@dataclass(frozen=True)
class BotanicalTaxon:
    canonical_id: str
    canonical_name: str
    taxonomic_rank: Literal["genus", "species"]
    aliases: tuple[str, ...]
    scope_notice: str | None = None


# Strict botanical genus discipline: vernacular genus terms stay at genus level (`spp.`).
BOTANICAL_TAXA: tuple[BotanicalTaxon, ...] = (
    BotanicalTaxon(
        canonical_id="BOT-TILIA-TOMENTOSA",
        canonical_name="Tilia tomentosa",
        taxonomic_rank="species",
        aliases=("сребрена липа", "srebrena lipa", "tilia tomentosa", "silver linden", "bliri i argjendtë"),
    ),
    BotanicalTaxon(
        canonical_id="BOT-TILIA-SPP",
        canonical_name="Tilia spp.",
        taxonomic_rank="genus",
        aliases=("липа", "липи", "lipa", "bliri", "bli", "linden", "tilia", "tilia spp."),
        scope_notice="Genus-level identification (Tilia spp.); never upgrade generic 'липа'/'lipa' to Tilia tomentosa without field botanical verification.",
    ),
    BotanicalTaxon(
        canonical_id="BOT-PLATANUS-ORIENTALIS",
        canonical_name="Platanus orientalis",
        taxonomic_rank="species",
        aliases=(
            "чинар",
            "чинари",
            "činar",
            "cinar",
            "çinar",
            "oriental plane",
            "platanus orientalis",
            "rrapi lindor",
        ),
    ),
    BotanicalTaxon(
        canonical_id="BOT-PLATANUS-SPP",
        canonical_name="Platanus spp.",
        taxonomic_rank="genus",
        aliases=("платан", "платани", "platan", "rrapi", "rrap", "plane tree", "platanus", "platanus spp."),
        scope_notice="Genus-level identification (Platanus spp.); never upgrade generic 'платан'/'platan' to Platanus orientalis without specialist confirmation.",
    ),
    BotanicalTaxon(
        canonical_id="BOT-AESCULUS-SPP",
        canonical_name="Aesculus spp.",
        taxonomic_rank="genus",
        aliases=("див костен", "div kosten", "gështenjë e egër", "geshtenje e eger", "horse chestnut", "aesculus", "aesculus spp."),
        scope_notice="Genus-level identification (Aesculus spp.); bare 'костен' without 'див'/'питом' is ambiguous between Aesculus and Castanea.",
    ),
    BotanicalTaxon(
        canonical_id="BOT-CASTANEA-SPP",
        canonical_name="Castanea spp.",
        taxonomic_rank="genus",
        aliases=("питом костен", "pitom kosten", "sweet chestnut", "castanea", "castanea spp."),
    ),
    BotanicalTaxon(
        canonical_id="BOT-POPULUS-SPP",
        canonical_name="Populus spp.",
        taxonomic_rank="genus",
        aliases=("топола", "тополи", "topola", "topoli", "plep", "plepi", "poplar", "populus", "populus spp."),
    ),
    BotanicalTaxon(
        canonical_id="BOT-ACER-SPP",
        canonical_name="Acer spp.",
        taxonomic_rank="genus",
        aliases=("јавор", "javor", "panjë", "panje", "maple", "acer", "acer spp."),
    ),
    BotanicalTaxon(
        canonical_id="BOT-BETULA-SPP",
        canonical_name="Betula spp.",
        taxonomic_rank="genus",
        aliases=("бреза", "breza", "mështeknë", "meshtekne", "birch", "betula", "betula spp."),
    ),
    BotanicalTaxon(
        canonical_id="BOT-QUERCUS-SPP",
        canonical_name="Quercus spp.",
        taxonomic_rank="genus",
        aliases=("даб", "dab", "lis", "lisi", "oak", "quercus", "quercus spp."),
    ),
    BotanicalTaxon(
        canonical_id="BOT-PINUS-SPP",
        canonical_name="Pinus spp.",
        taxonomic_rank="genus",
        aliases=("бор", "црн бор", "bor", "pishë", "pishe", "pine", "pinus", "pinus spp."),
    ),
    BotanicalTaxon(
        canonical_id="BOT-FRAXINUS-SPP",
        canonical_name="Fraxinus spp.",
        taxonomic_rank="genus",
        aliases=("јасен", "jasen", "frashër", "frasher", "ash", "fraxinus", "fraxinus spp."),
    ),
)

_SORTED_BOTANICAL_ALIASES: list[tuple[str, BotanicalTaxon]] = sorted(
    [(fold_for_matching(alias), taxon) for taxon in BOTANICAL_TAXA for alias in (taxon.canonical_name, *taxon.aliases)],
    key=lambda pair: len(pair[0]),
    reverse=True,
)


def resolve_municipality(raw: str | None) -> MunicipalityDef | None:
    if not raw or not raw.strip():
        return None
    folded = fold_for_matching(raw)
    if folded in _FOLDED_MUNICIPALITY_MAP:
        return _FOLDED_MUNICIPALITY_MAP[folded]
    # Also try stripping leading municipal/cadastral prefixes like "КО Карпош 1" or "Opstina Cair".
    cleaned = re.sub(r"^(?:ko|kk|opstina|komuna e|municipality of)\s+", "", folded).strip()
    cleaned_no_num = re.sub(r"\s+\d+$", "", cleaned).strip()
    for candidate in (cleaned, cleaned_no_num):
        if candidate in _FOLDED_MUNICIPALITY_MAP:
            return _FOLDED_MUNICIPALITY_MAP[candidate]
    for alias, mun in sorted(_FOLDED_MUNICIPALITY_MAP.items(), key=lambda kv: len(kv[0]), reverse=True):
        if len(alias) >= 4 and re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", folded):
            return mun
    return None


_KNOWN_LATIN_GENERA = (
    "Tilia",
    "Platanus",
    "Aesculus",
    "Castanea",
    "Acer",
    "Betula",
    "Quercus",
    "Pinus",
    "Fraxinus",
    "Populus",
    "Ulmus",
    "Robinia",
    "Salix",
    "Prunus",
    "Catalpa",
)
_LATIN_BINOMIAL_RE = re.compile(
    r"\b(" + "|".join(_KNOWN_LATIN_GENERA) + r")\s+([a-z]{3,})\b"
)
_LATIN_NON_EPITHET_WORDS = frozenset(
    {
        "spp", "tree", "trees", "linden", "plane", "maple", "oak", "pine", "ash", "birch", "poplar",
        "and", "or", "the", "for", "with", "near", "from", "at", "on", "in", "by", "of", "to",
        "not", "was", "are", "due", "removal", "removals", "planting", "sapling", "saplings", "parcel",
    }
)
_AMBIGUOUS_CHESTNUT_RE = re.compile(r"(?<!\w)(?:kosten|kostenj|geshtenje|chestnut)(?!\w)", re.IGNORECASE)


def resolve_botanical_species(raw: str | None) -> tuple[str, Literal["genus", "species", "unknown"], bool]:
    """Resolve vernacular/scientific tree name while preserving strict genus vs species discipline."""
    if not raw or not raw.strip():
        return "Unclassified spp.", "unknown", True
    # Preserve explicit Latin species binomials (e.g. 'Tilia cordata') instead of demoting to genus 'Tilia spp.'.
    m_bin = _LATIN_BINOMIAL_RE.search(raw)
    if m_bin and m_bin.group(2).lower() not in _LATIN_NON_EPITHET_WORDS:
        return f"{m_bin.group(1)} {m_bin.group(2).lower()}", "species", False
    folded = fold_for_matching(raw)
    for alias, taxon in _SORTED_BOTANICAL_ALIASES:
        if alias and re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", folded):
            return taxon.canonical_name, taxon.taxonomic_rank, taxon.taxonomic_rank != "species"
    # Bare 'костен' / 'gështenjë' without 'див'/'питом' is ambiguous between Aesculus and Castanea.
    if _AMBIGUOUS_CHESTNUT_RE.search(folded):
        return "Ambiguous chestnut (Aesculus vs Castanea)", "unknown", True
    return raw.strip(), "unknown", True


def circumference_to_dbh_cm(circumference_cm: float) -> float:
    """Convert trunk circumference (obem na steblo) in cm to DBH (diameter at breast height) in cm."""
    if circumference_cm <= 0:
        raise DomainValidationError("INVALID_CIRCUMFERENCE", "Circumference must be positive.")
    dbh = round(circumference_cm / math.pi, 2)
    if dbh > 350.0:
        raise DomainValidationError("INVALID_DBH", f"Derived DBH ({dbh} cm) exceeds plausible maximum (350 cm).")
    return dbh


def normalize_ko(raw: str | None) -> str:
    """Fold cadastral municipality (KO) variants across mk-Cyrl, mk-Latn, sq, and Roman numerals."""
    if not raw:
        return ""
    folded = fold_for_matching(raw)
    folded = re.sub(r"^(?:ko|kk)\s+", "", folded).strip()
    replacements = {
        "karposh": "karpos",
        "qender": "centar",
        "kisella vode": "kisela voda",
        "gazi babe": "gazi baba",
        "shuto orizare": "suto orizari",
        "shuto orizari": "suto orizari",
        "gjorche petrov": "gjorce petrov",
        "chair": "cair",
    }
    for src, dst in replacements.items():
        folded = re.sub(rf"(?<!\w){re.escape(src)}(?!\w)", dst, folded)
    folded = re.sub(r"([a-z])(\d+)$", r"\1 \2", folded)
    # Normalize trailing Roman numeral cadastral suffixes (e.g. 'Карпош I' -> 'karpos 1').
    roman_map = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}
    folded = re.sub(
        r"\s+(iv|iii|ii|i|v)$",
        lambda m: f" {roman_map[m.group(1)]}",
        folded,
    )
    return re.sub(r"\s+", " ", folded).strip()


def normalize_kp(raw: str | None) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"^(?:кп|kp|pk)\.?\s*", "", raw.strip(), flags=re.IGNORECASE)
    return re.sub(r"\s+", "", cleaned)


_CITY_AUTHORITY_ALIASES = {
    "grad skopje",
    "city of skopje",
    "qyteti i shkupit",
    "skopje",
    "shkup",
    "jp parkovi i zelenilo",
    "pe parks and greenery",
    "np parqe dhe gjelberim",
}


def normalize_permit_key(permit_no: str, issuing_authority: str) -> str:
    """Canonicalize permit number across Cyrillic/Latin scripts & punctuation and fold authority aliases."""
    p_folded = fold_for_matching(permit_no)
    p_folded = re.sub(r"^(?:br|no|permit|odobrenie|leje)\.?\s*", "", p_folded)
    p_compact = re.sub(r"[\s\-_/.,:;]+", "", p_folded)

    a_folded = fold_for_matching(issuing_authority)
    if a_folded in _CITY_AUTHORITY_ALIASES or any(h in a_folded for h in ("grad skopje", "city of skopje", "qyteti i shkupit")):
        a_canon = "city_of_skopje"
    else:
        mun = resolve_municipality(issuing_authority)
        a_canon = mun.municipality_id.lower() if mun else re.sub(r"\s+", "_", a_folded)
    return f"{p_compact}::{a_canon}"


def build_skopje_glossary() -> EntityGlossary:
    """Build reviewed trilingual EntityGlossary for City of Skopje urban forestry & Green Cadastre."""
    entries: list[EntityEntry] = []

    for mun in SKOPJE_MUNICIPALITIES:
        entries.append(
            EntityEntry(
                canonical_id=mun.municipality_id,
                entity_type="municipality",
                canonical_name=f"{mun.name_mk_latn} ({mun.name_mk} / {mun.name_sq})",
                aliases=mun.aliases,
                municipality=mun.name_mk_latn,
            )
        )

    entries.extend(
        [
            EntityEntry(
                canonical_id="SKP-AUTH-GRAD",
                entity_type="authority",
                canonical_name="City of Skopje (Град Скопје)",
                aliases=("Град Скопје", "Grad Skopje", "City of Skopje", "Qyteti i Shkupit"),
                scope_notice=(
                    "City of Skopje (Град Скопје) is the metropolitan authority spanning 10 constituent municipalities; "
                    "confirm whether counts refer to metropolitan City of Skopje or an individual municipality."
                ),
            ),
            EntityEntry(
                canonical_id="SKP-AUTH-PARKS",
                entity_type="public_enterprise",
                canonical_name="PE Parks and Greenery (ЈП Паркови и зеленило)",
                aliases=(
                    "ЈП Паркови и зеленило",
                    "JP Parkovi i zelenilo",
                    "PE Parks and Greenery",
                    "NP Parqe dhe Gjelbërim",
                    "NP Parqe dhe Gjelberim",
                ),
            ),
            EntityEntry(
                canonical_id="SKP-SYS-CADASTRE",
                entity_type="registry",
                canonical_name="Green Cadastre (Зелен катастар)",
                aliases=(
                    "Зелен катастар",
                    "Zelen katastar",
                    "Green Cadastre",
                    "Kadastra e Gjelbër",
                    "Kadastra e Gjelber",
                ),
                scope_notice=(
                    "The official Green Cadastre records executed and verified trees and green zones only; "
                    "planned compensatory plantings are tracked separately in the Obligations Register."
                ),
            ),
            EntityEntry(
                canonical_id="SKP-PLAN-DUP",
                entity_type="urban_plan",
                canonical_name="Detailed Urban Plan (ДУП / DUP)",
                aliases=("ДУП", "DUP", "PDU", "Детален урбанистички план", "Detailed Urban Plan"),
                scope_notice="ДУП (Detailed Urban Plan) governs parcel-level blocks and differs in legal scope from ГУП (General Urban Plan).",
            ),
            EntityEntry(
                canonical_id="SKP-PLAN-GUP",
                entity_type="urban_plan",
                canonical_name="General Urban Plan (ГУП / GUP)",
                aliases=("ГУП", "GUP", "PGU", "Генерален урбанистички план", "General Urban Plan"),
                scope_notice="ГУП (General Urban Plan) sets citywide strategic zoning and differs from parcel-level ДУП.",
            ),
            EntityEntry(
                canonical_id="SKP-DOC-BOQ",
                entity_type="document_type",
                canonical_name="Bill of Quantities (предмер-пресметка)",
                aliases=("предмер-пресметка", "предмер", "predmer", "predmer-presmetka", "paramasë", "paramase", "Bill of Quantities"),
            ),
            EntityEntry(
                canonical_id="SKP-PARCEL-1234-1-AMBIG",
                entity_type="parcel",
                canonical_name="KP 1234/1",
                aliases=("КП 1234/1", "KP 1234/1", "PK 1234/1"),
                ambiguous_with=("КО Карпош 1", "КО Центар 1", "KO Karposh 1", "KO Centar 1", "KK Karposh 1", "KK Qendër 1"),
                disambiguation_prompt=(
                    "Parcel КП 1234/1 exists in both КО Карпош 1 (Karpoš) and КО Центар 1 (Centar). "
                    "Specify the Cadastral Municipality (КО) to resolve uniquely."
                ),
            ),
        ]
    )

    for taxon in BOTANICAL_TAXA:
        entries.append(
            EntityEntry(
                canonical_id=taxon.canonical_id,
                entity_type="botanical_taxon",
                canonical_name=taxon.canonical_name,
                aliases=taxon.aliases,
                scope_notice=taxon.scope_notice,
            )
        )

    return EntityGlossary(entries)


_PUBLIC_INSTITUTION_HINTS = (
    "град скопје",
    "grad skopje",
    "city of skopje",
    "qyteti i shkupit",
    "јп паркови",
    "jp parkovi",
    "pe parks",
    "np parqe",
    "ndermarrja publike",
    "општина",
    "opstina",
    "komuna",
    "municipality",
    "министерство",
    "ministry",
    "јавно претпријатие",
    "public enterprise",
    "сектор за",
    "sektor za",
    "одделение за",
    "oddelenie za",
    "инспекторат",
    "inspektorat",
    "дирекција",
    "управа за",
)
_FOLDED_PUBLIC_INSTITUTION_HINTS = tuple(fold_for_matching(h) for h in _PUBLIC_INSTITUTION_HINTS)


def _is_public_institution(text: str) -> bool:
    folded = fold_for_matching(text)
    return any(re.search(rf"(?<!\w){re.escape(hint)}(?!\w)", folded) for hint in _FOLDED_PUBLIC_INSTITUTION_HINTS)


_INVESTOR_LABEL_PATTERN = (
    r"(?:Инвеститор(?:от)?|Подносител(?:от)?(?:\s+на\s+барање)?|Барател(?:от)?|Странка(?:та)?|Сопственик(?:от)?|Корисник(?:от)?|"
    r"Семејство(?:то)?|Граѓанин(?:от)?|"
    r"Потпишал|Потписано\s+од|Поднел|Поднесено\s+од|Управител(?:от)?|Полномошник(?:от)?|"
    r"Investitor(?:i)?|Aplikant(?:i)?|Kërkues(?:i)?|Kerkues(?:i)?|Pal(?:a|ë|e)|Pronar(?:i)?|Familja|Qytetar(?:i)?|"
    r"Nënshkruar\s+nga|Nenshkruar\s+nga|Përfaqësues(?:i)?|Perfaqesues(?:i)?|"
    r"Investor|Applicant|Owner|Family|Submitted\s+by|Signed\s+by|Prepared\s+by|Issued\s+to|Representative)"
)

_INVESTOR_LINE_RE = re.compile(
    rf"(?P<label>{_INVESTOR_LABEL_PATTERN}\s*(?:[:\-]\s*|\s+))"
    r"(?P<value>[^\n;]+?)(?=(?:\s*(?:,|;|\n|$|"
    r"(?<!\bд-р)(?<!\bм-р)(?<!\bинж)(?<!\bул)(?<!\bбул)(?<!\bбр)(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\btel)(?<!\bтел)(?<!\b[A-ZА-ЯЃЌЅЉЊЏ])\.|"
    r"\b(?:ЕМБГ|EMBG|JMBG|лична\s+карта|л\.?\s*к\.?|КП|KP|PK|КО|KO|KK|тел\.?|tel\.?|phone|со\s+адреса|адреса|adresa|ул\.|бул\.|rr\.|rruga|"
    r"Заменско|Компензаторно|Одобрение|Сеча|Mbjellje|Leje|Prerje|Permit|Parcel)\b)))",
    re.IGNORECASE,
)
_EMBG_RE = re.compile(
    r"(?P<label>(?:ЕМБГ|EMBG|JMBG|ID\s*No\.?)\s*[:\-]?\s*)(?P<value>\d(?:[\s\-]?\d){8,14})",
    re.IGNORECASE,
)
_BARE_EMBG_RE = re.compile(r"(?<!\d)(?:\d{13}|\d{4}[\s\-]\d{3}[\s\-]\d{3}[\s\-]\d{3})(?!\d)")
_ID_CARD_RE = re.compile(
    r"(?P<label>(?:лична\s+карта|л\.?\s*к\.?|letërnjoftim(?:i)?|leternjoftim(?:i)?|ID\s*card|пасош|passport)\s*(?:бр\.?|nr\.?|no\.?)?\s*[:\-]?\s*)"
    r"(?P<value>[A-ZА-Я0-9][A-ZА-Я0-9\-/]{4,17})",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?:(?:\+389|00389|07\d)[\s\-/]?\d{2,3}[\s\-/]?\d{3}(?:[\s\-/]?\d{2,3})?|"
    r"(?:(?:тел\.?|tel\.?|phone)\s*[:\-]?\s*)?\(?0[2-4]\d?\)?[\s\-/]\d{3,4}[\s\-/]\d{3,4})",
    re.IGNORECASE,
)
_ADDRESS_PERSONAL_RE = re.compile(
    r"(?P<label>(?:Адреса\s+на\s+инвеститор|со\s+адреса(?:\s+на\s+живеење)?|Adresa\s+e\s+investitorit|me\s+adres[ëe]|"
    r"Investor\s+address|Адреса\s*[:\-]\s*|Adresa\s*[:\-]\s*|"
    r"(?:ул\.|бул\.|rr\.)\s*))(?P<value>[^\n;]+?)(?=(?:\s*(?:,|;|\n|$|\b(?:КП|KP|PK|КО|KO|KK|тел\.?|tel\.?|ЕМБГ|EMBG|лична\s+карта)\b)))"
    r"|(?P<rruga_label>\b(?:rruga|улица)\s+)(?P<rruga_value>[^\n,;]+?\s+(?:nr\.?\s*|бр\.?\s*)?\d+[\w/\-]*)",
    re.IGNORECASE,
)
_UPPER_LATIN = r"A-ZÀ-ÖØ-ÞĆČĐŠŽÇËĞİÖŞÜ"
_LOWER_LATIN = r"a-zà-öø-ÿćčđšžçëğıöşü"
_UPPER_CYRL = r"А-ЯЃЌЅЉЊЏЈЂЋ"
_LOWER_CYRL = r"а-яѓќѕљњџјђћ"
_RESIDUAL_PII_CUE_RE = re.compile(
    rf"(?:"
    rf"\b(?:д-р|м-р|г-дин|Dr|Mr|Ms)\.\s+[{_UPPER_CYRL}{_UPPER_LATIN}][{_LOWER_CYRL}{_LOWER_LATIN}{_UPPER_CYRL}{_UPPER_LATIN}\-]+|"
    rf"\b(?:[{_UPPER_CYRL}]\.\s*[{_UPPER_CYRL}][{_LOWER_CYRL}\-]{{2,}}|[{_UPPER_LATIN}]\.\s*[{_UPPER_LATIN}][{_LOWER_LATIN}\-]{{2,}})|"
    rf"\b(?:by|од|nga)\s+[{_UPPER_CYRL}{_UPPER_LATIN}][{_LOWER_CYRL}{_LOWER_LATIN}\-]{{2,}}\s+[{_UPPER_CYRL}{_UPPER_LATIN}][{_LOWER_CYRL}{_LOWER_LATIN}\-]{{2,}}\b|"
    rf"\b[{_UPPER_CYRL}][{_LOWER_CYRL}\-]{{2,}}\s+[{_UPPER_CYRL}][{_LOWER_CYRL}\-]{{2,}}\b|"
    rf"\b[{_UPPER_CYRL}]{{3,}}\s+[{_UPPER_CYRL}]{{3,}}\b|"
    rf"\b[{_UPPER_LATIN}][{_LOWER_LATIN}\-]{{2,}}\s+(?:[{_UPPER_LATIN}]\.\s+)?[{_UPPER_LATIN}][{_LOWER_LATIN}\-]{{2,}}\b|"
    rf"\b[{_UPPER_LATIN}]{{3,}}\s+[{_UPPER_LATIN}]{{3,}}\b"
    rf")"
)
_RESIDUAL_INVESTOR_LABEL_RE = re.compile(rf"\b{_INVESTOR_LABEL_PATTERN}\b\s*[:\-]?\s*([^\n,;]+)?", re.IGNORECASE)

_SAFE_CAPITALIZED_TERMS = frozenset(
    {
        "grad skopje",
        "city skopje",
        "city of",
        "qyteti shkupit",
        "jane sandanski",
        "gjorce petrov",
        "gjorche petrov",
        "kisela voda",
        "kisella vode",
        "gazi baba",
        "gazi babe",
        "suto orizari",
        "shuto orizare",
        "shuto orizari",
        "gradski park",
        "parku qytetit",
        "green cadastre",
        "zelen katastar",
        "kadastra gjelber",
        "parks greenery",
        "parkovi zelenilo",
        "parqe gjelberim",
        "detailed urban",
        "general urban",
        "urban plan",
        "obligations register",
        "compensatory planting",
        "replacement planting",
        "removal permit",
        "removal approval",
        "permit no",
        "field verified",
        "redacted investor",
        "redacted address",
        "north macedonia",
        "vodno park",
        "karpos centar",
        "stara carsija",
        "tilia tomentosa",
        "tilia cordata",
        "tilia spp",
        "platanus orientalis",
        "platanus acerifolia",
        "platanus spp",
        "aesculus hippocastanum",
        "castanea sativa",
        "acer platanoides",
        "quercus robur",
        "pinus nigra",
        "populus nigra",
        "betula pendula",
        "fraxinus excelsior",
        "partizanski odredi",
        "ilindenska bulevar",
        "aleksandar makedonski",
        "koce metalec",
        "mitropolit teodosij",
        "teodosij gologanov",
        "juzhen bulevar",
        "juzen bulevar",
        "makedonska falanga",
        "kuzman josifovski",
        "sveti kliment",
        "kliment ohridski",
        "bojan iliev",
        "bulevar ilinden",
        "bulevar partizanski",
        "bulevar jane",
        "bulevar srbija",
        "bulevar goce",
        "goce delcev",
        "dame gruev",
        "nikola karev",
        "petar acev",
        "vasil glavinov",
        "filip vtori",
        "krste misirkov",
        "vidoe smilevski",
        "metodija andonov",
        "koco racin",
        "kocho racin",
        "kosta novakovic",
        "stiv naumov",
        "orcel nikolov",
        "orce nikolov",
        "mihail cakov",
        "kiril metodij",
        "kral marko",
        "sveti kiril",
        "dimitrija cupovski",
        "vostanicka ulica",
        "prashka ulica",
        "pariska ulica",
        "londonska ulica",
        "belgradska ulica",
        "bitolska ulica",
        "ohridska ulica",
        "tetovska ulica",
        "kumanovska ulica",
        "prilepska ulica",
        "strumicka ulica",
        "kavadarecka ulica",
        "veleska ulica",
        "gostivarska ulica",
        "debarska ulica",
        "kicevska ulica",
        "resenska ulica",
        "stipska ulica",
        "kocanska ulica",
        "radoviska ulica",
        "gevgeliska ulica",
        "berovska ulica",
        "delcevska ulica",
        "vinicka ulica",
        "probistipska ulica",
        "kratovska ulica",
        "krivopalanecka ulica",
        "krusevska ulica",
        "demirkapiska ulica",
        "negotinska ulica",
        "valandovska ulica",
        "dojranska ulica",
        "bogdanska ulica",
        "svetinikolska ulica",
        "makedonskobrodska ulica",
        "struska ulica",
        "pehcavska ulica",
        "skopje north",
        "skopje city",
        "skopje green",
        "municipality centar",
        "municipality karpos",
        "municipality aerodrom",
        "municipality cair",
        "municipality butel",
        "municipality saraj",
        "opstina centar",
        "opstina karpos",
        "opstina aerodrom",
        "opstina cair",
        "opstina butel",
        "opstina saraj",
        "komuna qender",
        "komuna karpos",
        "komuna aerodrom",
        "komuna cair",
        "komuna butel",
        "komuna saraj",
        "ko centar",
        "ko karpos",
        "ko aerodrom",
        "ko cair",
        "ko butel",
        "ko saraj",
        "ko kisela",
        "ko gazi",
        "ko gjorce",
        "ko suto",
        "kk qender",
        "kk karpos",
        "kk cair",
        "kk saraj",
        "jp parkovi",
        "pe parks",
        "np parqe",
        "tree removal",
        "tree inventory",
        "existing trees",
        "approved removals",
        "verified executed",
        "due date",
        "source crs",
        "trunk circumference",
        "species canonical",
        "cadastral parcel",
        "cadastral municipality",
        "municipal permit",
        "public enterprise",
        "urban forestry",
        "synthetic fixture",
        "bill quantities",
    }
)
_SAFE_FIRST_WORD_HINTS = frozenset(
    {
        "odobrenie",
        "resenie",
        "baranje",
        "zapisnik",
        "predmer",
        "elaborat",
        "proekt",
        "izvestaj",
        "odluka",
        "sektor",
        "oddelenie",
        "grad",
        "opstina",
        "komuna",
        "qyteti",
        "leje",
        "vendim",
        "kerkesa",
        "raport",
        "projekt",
        "mbjellje",
        "prerje",
        "heqje",
        "kadastra",
        "katastar",
        "parcela",
        "parcel",
        "permit",
        "decision",
        "approval",
        "sector",
        "department",
        "municipality",
        "city",
        "park",
        "parku",
        "parkot",
        "bulevar",
        "ulica",
        "rruga",
        "street",
        "boulevard",
        "zone",
        "zona",
        "block",
        "blok",
        "tree",
        "trees",
        "tilia",
        "platanus",
        "aesculus",
        "castanea",
        "acer",
        "betula",
        "quercus",
        "pinus",
        "fraxinus",
        "populus",
        "zamensko",
        "kompenzatorno",
        "izvrseno",
        "postojni",
        "postojecki",
        "secha",
        "seca",
        "otstranuvanje",
        "obem",
        "dijametar",
        "diametri",
        "perimetri",
        "datum",
        "rok",
        "deri",
    }
)


def _has_residual_pii_risk(text: str) -> bool:
    for m_lbl in _RESIDUAL_INVESTOR_LABEL_RE.finditer(text):
        tail = (m_lbl.group(1) or "").strip()
        if not tail or tail.startswith("[REDACTED_"):
            continue
        if _is_public_institution(tail):
            continue
        return True
    if _EMAIL_RE.search(text) or _BARE_EMBG_RE.search(text):
        return True
    for m in _RESIDUAL_PII_CUE_RE.finditer(text):
        raw_match = m.group(0)
        if "[REDACTED_" in raw_match:
            continue
        snippet = fold_for_matching(raw_match)
        if _is_public_institution(snippet):
            continue
        if snippet in _SAFE_CAPITALIZED_TERMS:
            continue
        tokens = snippet.split()
        if len(tokens) == 2 and not re.search(r"\.", raw_match) and (
            tokens[0] in _SAFE_FIRST_WORD_HINTS or tokens[1] in _SAFE_FIRST_WORD_HINTS
        ):
            continue
        return True
    return False


def _redact_residual_pii_cues(text: str) -> tuple[str, list[dict[str, str]]]:
    """Fail-closed scrubber: masks any residual PII cues BEFORE persistence or API return."""
    redactions: list[dict[str, str]] = []
    out = text

    def _sub_res_lbl(match: re.Match[str]) -> str:
        tail = (match.group(1) or "").strip()
        if not tail or tail.startswith("[REDACTED_") or _is_public_institution(tail):
            return match.group(0)
        redactions.append({"field": "residual_investor_label", "replacement": "[REDACTED_POTENTIAL_PII]"})
        full = match.group(0)
        idx = full.rfind(tail)
        return f"{full[:idx]}[REDACTED_POTENTIAL_PII]" if idx >= 0 else "[REDACTED_POTENTIAL_PII]"

    out = _RESIDUAL_INVESTOR_LABEL_RE.sub(_sub_res_lbl, out)
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    out = _BARE_EMBG_RE.sub("[REDACTED_EMBG]", out)

    def _sub_res_cue(match: re.Match[str]) -> str:
        raw_match = match.group(0)
        if "[REDACTED_" in raw_match:
            return raw_match
        snippet = fold_for_matching(raw_match)
        if _is_public_institution(snippet) or snippet in _SAFE_CAPITALIZED_TERMS:
            return raw_match
        tokens = snippet.split()
        if len(tokens) == 2 and not re.search(r"\.", raw_match) and (
            tokens[0] in _SAFE_FIRST_WORD_HINTS or tokens[1] in _SAFE_FIRST_WORD_HINTS
        ):
            return raw_match
        redactions.append({"field": "residual_pii_cue", "replacement": "[REDACTED_POTENTIAL_PII]"})
        return "[REDACTED_POTENTIAL_PII]"

    out = _RESIDUAL_PII_CUE_RE.sub(_sub_res_cue, out)
    return out, redactions


def redact_investor_pii(text: str) -> tuple[str, list[dict[str, str]]]:
    """Strip private investor/owner names (with titles/initials), EMBG/ID cards, emails, phones, and street addresses."""
    redactions: list[dict[str, str]] = []
    out = text

    def _sub_investor(match: re.Match[str]) -> str:
        val = match.group("value").strip()
        if not val or val.startswith("[REDACTED_"):
            return match.group(0)
        if _is_public_institution(val):
            return match.group(0)
        redactions.append({"field": "investor_name", "replacement": "[REDACTED_INVESTOR]"})
        return f"{match.group('label')}[REDACTED_INVESTOR]"

    out = _INVESTOR_LINE_RE.sub(_sub_investor, out)

    def _sub_addr(match: re.Match[str]) -> str:
        lbl = match.group("label") or match.group("rruga_label") or ""
        val = (match.group("value") or match.group("rruga_value") or "").strip()
        if not val or val.startswith("[REDACTED_"):
            return match.group(0)
        redactions.append({"field": "investor_address", "replacement": "[REDACTED_ADDRESS]"})
        return f"{lbl}[REDACTED_ADDRESS]"

    out = _ADDRESS_PERSONAL_RE.sub(_sub_addr, out)

    def _sub_id_card(match: re.Match[str]) -> str:
        val = match.group("value").strip()
        if not val or val.startswith("[REDACTED_"):
            return match.group(0)
        redactions.append({"field": "id_card", "replacement": "[REDACTED_ID]"})
        return f"{match.group('label')}[REDACTED_ID]"

    out = _ID_CARD_RE.sub(_sub_id_card, out)

    def _sub_embg(match: re.Match[str]) -> str:
        redactions.append({"field": "embg_national_id", "replacement": "[REDACTED_EMBG]"})
        return f"{match.group('label')}[REDACTED_EMBG]"

    out = _EMBG_RE.sub(_sub_embg, out)

    def _sub_bare_embg(_match: re.Match[str]) -> str:
        redactions.append({"field": "embg_national_id", "replacement": "[REDACTED_EMBG]"})
        return "[REDACTED_EMBG]"

    out = _BARE_EMBG_RE.sub(_sub_bare_embg, out)

    def _sub_email(_match: re.Match[str]) -> str:
        redactions.append({"field": "email", "replacement": "[REDACTED_EMAIL]"})
        return "[REDACTED_EMAIL]"

    out = _EMAIL_RE.sub(_sub_email, out)

    def _sub_phone(_match: re.Match[str]) -> str:
        redactions.append({"field": "phone", "replacement": "[REDACTED_PHONE]"})
        return "[REDACTED_PHONE]"

    out = _PHONE_RE.sub(_sub_phone, out)
    return out, redactions


def _available_tesseract_langs(tesseract_bin: str) -> set[str]:
    try:
        res = subprocess.run([tesseract_bin, "--list-langs"], check=False, capture_output=True, text=True, timeout=10)
        lines = (res.stdout or "").splitlines()
        return {line.strip() for line in lines[1:] if line.strip()}
    except Exception:
        return set()


def _ocr_image_with_tsv_confidence(
    tesseract_bin: str,
    image_path: Path,
    langs: str,
) -> tuple[str, float | None]:
    """Run Apache-2.0 Tesseract OCR returning (extracted_text, mean_word_confidence_0_to_1)."""
    res = subprocess.run(
        [tesseract_bin, str(image_path), "stdout", "-l", langs, "tsv"],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    words: list[str] = []
    confs: list[float] = []
    for idx, line in enumerate((res.stdout or "").splitlines()):
        if idx == 0:
            continue
        cols = line.split("\t")
        if len(cols) < 12:
            continue
        word = cols[11].strip()
        if not word:
            continue
        words.append(word)
        try:
            c = float(cols[10])
            if c >= 0:
                confs.append(c / 100.0)
        except ValueError:
            pass
    mean_conf = round(sum(confs) / len(confs), 3) if confs else None
    return " ".join(words).strip(), mean_conf


def _run_optional_tesseract_ocr(
    data: bytes,
    *,
    is_image: bool = False,
    page_indices: list[int] | None = None,
) -> tuple[list[ExtractedUnit], float, list[str]]:
    """Permissive Apache-2.0 pypdfium2 + Tesseract OCR hook (zero copyleft rasterizer)."""
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        return (
            [ExtractedUnit(locator="page:1#ocr", text="", metadata={"page": 1, "ocr_available": False})],
            0.35,
            ["low_confidence_ocr", "ocr_unavailable_manual_entry_required"],
        )

    installed = _available_tesseract_langs(tesseract_bin)
    wanted = ["mkd", "sqi", "eng"]
    present = [lang for lang in wanted if lang in installed]
    missing_pilot_langs = any(lang not in installed for lang in ("mkd", "sqi"))
    lang_arg = "+".join(present) if present else "eng"

    units: list[ExtractedUnit] = []
    page_confs: list[float] = []
    extra_flags: list[str] = []
    if missing_pilot_langs:
        extra_flags.append("ocr_missing_mkd_sqi_traineddata")

    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            image_entries: list[tuple[int, Path]] = []
            if is_image:
                img_path = Path(tmpdir) / "scan_img.png"
                img_path.write_bytes(data)
                image_entries.append((1, img_path))
            else:
                import pypdfium2 as pdfium

                pdf_doc = pdfium.PdfDocument(data)
                target_pages = page_indices if page_indices is not None else list(range(len(pdf_doc)))
                for zero_idx in target_pages:
                    if zero_idx < 0 or zero_idx >= len(pdf_doc):
                        continue
                    page = pdf_doc[zero_idx]
                    bitmap = page.render(scale=2.0)
                    pil_img = bitmap.to_pil()
                    out_png = Path(tmpdir) / f"page-{zero_idx + 1}.png"
                    pil_img.save(out_png)
                    image_entries.append((zero_idx + 1, out_png))
                pdf_doc.close()

            for page_num, img_path in image_entries:
                txt, mean_conf = _ocr_image_with_tsv_confidence(tesseract_bin, img_path, lang_arg)
                if txt:
                    units.append(
                        ExtractedUnit(
                            locator=f"page:{page_num}#ocr",
                            text=txt,
                            metadata={"page": page_num, "ocr": True, "ocr_langs": lang_arg, "ocr_confidence": mean_conf},
                        )
                    )
                    if mean_conf is not None:
                        page_confs.append(mean_conf)
        except Exception:
            return (
                [ExtractedUnit(locator="page:1#ocr", text="", metadata={"page": 1, "ocr_error": True})],
                0.35,
                ["low_confidence_ocr", "ocr_failed_manual_entry_required", *extra_flags],
            )

    if not units:
        return (
            [ExtractedUnit(locator="page:1#ocr", text="", metadata={"page": 1, "ocr_empty": True})],
            0.35,
            ["low_confidence_ocr", "ocr_empty_manual_entry_required", *extra_flags],
        )

    observed_conf = round(sum(page_confs) / len(page_confs), 3) if page_confs else 0.62
    if missing_pilot_langs:
        # Without mkd/sqi traineddata, cap confidence below manual verification threshold.
        observed_conf = min(observed_conf, 0.68)
    if observed_conf < LOW_OCR_CONFIDENCE_THRESHOLD and "low_confidence_ocr" not in extra_flags:
        extra_flags.insert(0, "low_confidence_ocr")
    return units, observed_conf, extra_flags


def extract_units_from_upload(
    filename: str,
    data: bytes,
) -> tuple[list[ExtractedUnit], Literal["text_layer", "ocr", "table", "dxf"], list[str], float]:
    """Extract units with exact source locators from PDF, DOCX, XLSX, DXF, CSV, GeoJSON, or text."""
    suffix = Path(filename).suffix.lower()
    if suffix == ".dwg":
        raise UnsupportedCadFormatError(
            "DWG_UNSUPPORTED_LICENSE_CONSTRAINT",
            (
                "Proprietary DWG files are unsupported: LibreDWG is GPL-3.0 (prohibited under Challenge "
                "Official Rules section 9) and ODA is proprietary. Export the drawing to open DXF "
                "(supported experimentally via MIT ezdxf) or RFC 7946 GeoJSON."
            ),
            {"filename": filename, "supported_formats": [".pdf", ".docx", ".xlsx", ".dxf", ".geojson", ".csv", ".txt"]},
        )

    if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        ocr_units, ocr_conf, ocr_flags = _run_optional_tesseract_ocr(data, is_image=True)
        return ocr_units, "ocr", ocr_flags, ocr_conf

    if suffix == ".pdf":
        try:
            units = extract_pdf_bytes(data)
        except MalformedDocumentError as exc:
            raise DomainValidationError("MALFORMED_FILE", str(exc), {"filename": filename}) from exc
        table_units: list[ExtractedUnit] = []
        total_pages = 0
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                total_pages = len(pdf.pages)
                for p_idx, page in enumerate(pdf.pages, start=1):
                    tables = page.extract_tables() or []
                    for t_idx, table in enumerate(tables, start=1):
                        rows = [
                            " | ".join((cell or "").strip() for cell in row)
                            for row in table
                            if any((cell or "").strip() for cell in row)
                        ]
                        if rows:
                            table_units.append(
                                ExtractedUnit(
                                    locator=f"page:{p_idx}#table:{t_idx}",
                                    text="\n".join(rows),
                                    metadata={"page": p_idx, "table": t_idx},
                                )
                            )
        except Exception:
            table_units = []

        # Per-page OCR fallback for mixed PDFs (searchable cover + scanned attachment pages).
        text_pages = {int(u.metadata.get("page", 0)) for u in units if len(u.text.strip()) >= 25}
        table_pages = {int(u.metadata.get("page", 0)) for u in table_units}
        covered_pages = text_pages | table_pages
        scan_zero_indices = [p - 1 for p in range(1, total_pages + 1) if p not in covered_pages]

        combined = [*units, *table_units]
        if combined and not scan_zero_indices:
            method: Literal["text_layer", "ocr", "table", "dxf"] = "table" if table_units and not units else "text_layer"
            return combined, method, [], 0.92
        if combined and scan_zero_indices:
            ocr_units, ocr_conf, ocr_flags = _run_optional_tesseract_ocr(data, page_indices=scan_zero_indices)
            non_empty_ocr = [u for u in ocr_units if u.text.strip()]
            return [*combined, *non_empty_ocr], "ocr", ocr_flags, min(0.85, ocr_conf)
        ocr_units, ocr_conf, ocr_flags = _run_optional_tesseract_ocr(data)
        return ocr_units, "ocr", ocr_flags, ocr_conf

    try:
        if suffix == ".docx":
            return extract_docx_bytes(data), "text_layer", [], 0.94

        if suffix == ".xlsx":
            return extract_xlsx_bytes(data), "table", [], 0.96

        if suffix == ".dxf":
            units = extract_dxf_bytes(data)
            return units, "dxf", ["experimental_cad_requires_representative_validation"], 0.78

        if suffix == ".csv":
            return extract_csv_text(data.decode("utf-8", errors="replace")), "table", [], 0.95

        if suffix in {".geojson", ".json"}:
            decoded = data.decode("utf-8", errors="replace")
            try:
                parsed = json.loads(decoded)
            except Exception as exc:
                raise MalformedDocumentError(f"Malformed JSON/GeoJSON upload: {exc}") from exc
            if isinstance(parsed, dict) and parsed.get("type") == "FeatureCollection":
                return extract_geojson_text(decoded), "table", [], 0.95
            return [ExtractedUnit(locator="json:root", text=json.dumps(parsed, ensure_ascii=False))], "text_layer", [], 0.92
    except MalformedDocumentError as exc:
        raise DomainValidationError("MALFORMED_FILE", str(exc), {"filename": filename}) from exc

    text = data.decode("utf-8", errors="replace").strip()
    return chunk_plain_text(text, locator_prefix="section"), "text_layer", [], 0.92


def resolve_coordinates_to_wgs84(
    x: float,
    y: float,
    source_crs: str | None,
) -> tuple[float | None, float | None, dict[str, Any], list[str], list[str]]:
    """Dynamically transform coordinates to WGS84 (EPSG:4326) and record CRS uncertainty."""
    flags: list[str] = []
    reasons: list[str] = []
    crs_clean = (source_crs or "").strip().upper()
    looks_geographic = -180.0 <= x <= 180.0 and -90.0 <= y <= 90.0

    if not crs_clean:
        if looks_geographic:
            return (
                round(x, 6),
                round(y, 6),
                {
                    "source_crs": "EPSG:4326 (inferred geographic degrees)",
                    "target_crs": "EPSG:4326",
                    "crs_pipeline": "direct geographic coordinates (no reprojection)",
                    "uncertainty_m": 1.0,
                },
                flags,
                ["Coordinates treated as WGS84 geographic degrees (assumed <=1.0 m precision)."],
            )
        flags.append("undeclared_crs_requires_verification")
        reasons.append(
            f"Projected coordinate pair ({x}, {y}) lacks a declared source CRS; staff must confirm "
            "whether coordinates are EPSG:6316 (Macedonia State CRS) or EPSG:32634 (UTM 34N)."
        )
        return (
            None,
            None,
            {
                "source_crs": "UNDECLARED",
                "target_crs": "EPSG:4326",
                "crs_pipeline": "blocked pending CRS declaration",
                "uncertainty_m": None,
            },
            flags,
            reasons,
        )

    if crs_clean in {"EPSG:4326", "CRS84", "OGC:CRS84", "WGS84"}:
        return (
            round(x, 6),
            round(y, 6),
            {
                "source_crs": crs_clean,
                "target_crs": "EPSG:4326",
                "crs_pipeline": f"{crs_clean} -> EPSG:4326 (identity)",
                "uncertainty_m": 0.5,
            },
            flags,
            [f"Source CRS {crs_clean} read dynamically from input metadata (uncertainty <=0.5 m)."],
        )

    try:
        lon, lat = transform_point(x, y, crs_clean, "EPSG:4326")
    except Exception as exc:
        flags.append("undeclared_crs_requires_verification")
        reasons.append(f"CRS transformation failed for declared CRS '{crs_clean}': {exc}")
        return (
            None,
            None,
            {
                "source_crs": crs_clean,
                "target_crs": "EPSG:4326",
                "crs_pipeline": f"{crs_clean} -> EPSG:4326 (failed)",
                "uncertainty_m": None,
            },
            flags,
            reasons,
        )

    uncertainty_m = 2.5 if crs_clean in {"EPSG:6316", "EPSG:31277", "EPSG:3909"} else 0.5
    reasons.append(
        f"Coordinates transformed via pyproj ({crs_clean} -> EPSG:4326); datum/reprojection uncertainty ~{uncertainty_m} m."
    )
    return (
        round(lon, 6),
        round(lat, 6),
        {
            "source_crs": crs_clean,
            "target_crs": "EPSG:4326",
            "crs_pipeline": f"{crs_clean} -> EPSG:4326 via pyproj",
            "uncertainty_m": uncertainty_m,
        },
        flags,
        reasons,
    )


class TreeItemModel(BaseModel):
    count: int = 1
    species_raw: str
    species_canonical: str
    taxonomic_rank: Literal["genus", "species", "unknown"]
    circumference_cm: float | None = None
    dbh_cm: float | None = None
    source_locator: str
    source_snippet: str


class ObligationExtractModel(BaseModel):
    required_trees: int
    species_raw: str | None = None
    species_canonical: str = "Tilia spp."
    due_date: str | None = None
    source_locator: str
    source_snippet: str


class FieldProvenance(BaseModel):
    field: str
    value: Any
    source_locator: str
    source_snippet: str
    extraction_method: Literal["text_layer", "ocr", "table", "dxf"]
    confidence: float
    needs_manual_verification: bool = False


class ProposalEditsModel(BaseModel):
    """Strict typed validation model for expert-review proposal edits (rejects invalid types with 422)."""

    model_config = ConfigDict(extra="forbid")

    cadastral_municipality_ko: str | None = Field(default=None, max_length=120)
    parcel_kp: str | None = Field(default=None, max_length=64)
    municipality_id: str | None = None
    source_crs: str | None = Field(default=None, max_length=64)
    coordinates: tuple[float, float] | None = None
    verify_low_confidence_ocr: bool | None = None
    verify_pii_redacted: bool | None = None
    redacted_text: str | None = Field(default=None, max_length=20_000)
    verify_empty_extraction: bool | None = None
    compensatory_trees: int | None = Field(default=None, ge=0, le=10_000)
    due_date: date | None = None

    @field_validator("municipality_id")
    @classmethod
    def _validate_municipality_id(cls, v: str | None) -> str | None:
        if v is not None and v not in MUNICIPALITY_BY_ID:
            raise ValueError(f"Unknown municipality_id '{v}'. Allowed: {sorted(MUNICIPALITY_BY_ID)}")
        return v

    @field_validator("compensatory_trees", mode="before")
    @classmethod
    def _no_bool_trees(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("compensatory_trees must be an integer, not a boolean.")
        return v

    @field_validator("coordinates", mode="before")
    @classmethod
    def _validate_coordinates(cls, v: Any) -> Any:
        if v is None:
            return None
        if not isinstance(v, (list, tuple)) or len(v) != 2:
            raise ValueError("coordinates must be a [x, y] pair of numbers.")
        if isinstance(v[0], bool) or isinstance(v[1], bool):
            raise ValueError("coordinates must be numeric, not booleans.")
        return (float(v[0]), float(v[1]))


class DecisionRequest(BaseModel):
    action: Literal["edit", "approve", "reject"]
    expected_cadastre_version: int = Field(..., ge=1)
    edits: ProposalEditsModel = Field(default_factory=ProposalEditsModel)
    reviewer_note: str | None = Field(default=None, max_length=2000)


class ObligationStatusUpdateRequest(BaseModel):
    status: Literal["planned", "executed", "verified", "overdue"]
    verified_trees: int | None = Field(default=None, ge=0, le=10_000)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("verified_trees", mode="before")
    @classmethod
    def _no_bool_verified(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("verified_trees must be an integer, not a boolean.")
        return v


_KO_RE = re.compile(
    r"(?<!\w)(?:КО|KO|KK)\.?\s+([А-Яа-яЃѓЌќЅѕЉљЊњЏџЈјA-Za-zÀ-ž]+(?:\s+[А-Яа-яЃѓЌќЅѕЉљЊњЏџЈјA-Za-zÀ-ž]+)?(?:\s+\d+)?)",
    re.IGNORECASE,
)
_KP_RE = re.compile(r"(?<!\w)(?:КП|KP|PK)\.?\s*(?:бр\.?\s*)?(\d+(?:/\d+)?)", re.IGNORECASE)
_PERMIT_NO_RE = re.compile(
    r"(?:Бр\.|Br\.|Permit(?:\s*No\.?)?|УП1|UP1|SKP-[A-Z0-9-]+)\s*[:#]?\s*([A-Za-z0-9][A-Za-z0-9\-/]{3,})",
    re.IGNORECASE,
)
_REMOVAL_RE = re.compile(
    r"(?:сеча\s+на|сечење\s+на|да\s+се\s+исечат|отстранување\s+на|"
    r"prerje(?:n)?\s+(?:të|te|e)|prerja\s+e|heqje(?:n)?\s+(?:të|te|e)|heqja\s+e|të\s+priten|te\s+priten|"
    r"removal\s+(?:of|approval\s+for)|felling\s+of|remove|fell)\s+"
    r"(?P<count>\d+)\s*(?P<unit>дрвја|дрво|стебла|drurëve|drureve|drurë|drure|pemëve|pemeve|pemë|peme|trees?|stems?|m2|m²|m3|m³|м2|м²|sq\.?\s*m)?\s*"
    r"(?P<species>[А-Яа-яЃѓЌќЅѕЉљЊњЏџЈјA-Za-zÀ-ž]+(?:\s+[А-Яа-яЃѓЌќЅѕЉљЊњЏџЈјA-Za-zÀ-ž]+)?)?",
    re.IGNORECASE,
)
_NON_TREE_AREA_UNIT_RE = re.compile(r"^(?:m2|m²|m3|m³|м2|м²|sq\.?\s*m)$", re.IGNORECASE)
_NON_TREE_MATERIAL_RE = re.compile(r"\b(?:asphalt|concrete|pavement|curb|kerb|fence|wall|асфалт|бетон|ограда|asfalt|beton)\b", re.IGNORECASE)
_REFUSED_PERMIT_RE = re.compile(
    r"(?:не\s+се\s+одобрува|се\s+одбива|одбиено\s+барање|refuzohet|nuk\s+lejohet|nuk\s+miratohet|"
    r"request\s+(?:is\s+)?(?:denied|refused|rejected)|permit\s+(?:is\s+)?(?:denied|refused|rejected))",
    re.IGNORECASE,
)
_REMOVAL_INTENT_CUE_RE = re.compile(
    r"\b(?:сеча|сечење|отстранување|prerje(?:n)?|prerja|heqje(?:n)?|heqja|removal|felling)\b",
    re.IGNORECASE,
)
_EXISTING_RE = re.compile(
    r"(?:постојни|постоечки|ekzistuese|existing)\s+(?:дрвја|стебла|pemë|trees?)\s*[:\-]?\s*(?P<count>\d+)",
    re.IGNORECASE,
)
_CIRCUMFERENCE_RE = re.compile(
    r"(?:обем(?:\s+на\s+стебло)?|perimetri|circumference(?:_cm)?)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|см|m|м)?\b",
    re.IGNORECASE,
)
_DBH_RE = re.compile(
    r"(?:DBH|дијаметар(?:\s+на\s+градна\s+висина)?|diametri)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|см|m|м)?\b",
    re.IGNORECASE,
)
_COMPENSATORY_RE = re.compile(
    r"(?:заменско\s+садење|компензаторно\s+садење|mbjellje\s+kompensuese(?:\s+e\s+detyrueshme)?|"
    r"compensatory\s+planting|replacement\s+planting)\s*[:\-]?\s*(?:на\s+)?(?P<count>\d+)\s*"
    r"(?:дрвја|садници|pemë|peme|fidanë|trees?|saplings?)?",
    re.IGNORECASE,
)
_OBLIGATION_ITEM_RE = re.compile(
    r"(?P<count>\d+)\s*(?:дрвја|дрво|садници|стебла|pemë|peme|fidanë|fidane|trees?|saplings?)\b",
    re.IGNORECASE,
)
_EXECUTED_PLANTING_RE = re.compile(
    r"(?:извршено\s+и\s+потврдено\s+садење|verified\s+executed\s+planting|mbjellje\s+e\s+verifikuar)\s*[:\-]?\s*(?P<count>\d+)",
    re.IGNORECASE,
)


def _extract_obligations_from_clause(clause: str, fallback_text: str, locator: str) -> list[ObligationExtractModel]:
    """Extract one or more per-species/per-date planting obligations from a single planting clause."""
    item_matches = list(_OBLIGATION_ITEM_RE.finditer(clause))
    if not item_matches:
        return []
    out: list[ObligationExtractModel] = []
    for idx, item in enumerate(item_matches):
        req_count = int(item.group("count"))
        sub_start = item.start()
        sub_end = item_matches[idx + 1].start() if idx + 1 < len(item_matches) else len(clause)
        sub = clause[sub_start:sub_end].strip(" ,;")
        due_date: str | None = None
        dm_iso = _DUE_DATE_ISO_RE.search(sub) or (_DUE_DATE_ISO_RE.search(clause) if len(item_matches) == 1 else None)
        if dm_iso:
            due_date = dm_iso.group(1)
        else:
            dm_dmy = _DUE_DATE_DMY_RE.search(sub) or (_DUE_DATE_DMY_RE.search(clause) if len(item_matches) == 1 else None)
            if dm_dmy:
                due_date = f"{dm_dmy.group(3)}-{dm_dmy.group(2)}-{dm_dmy.group(1)}"
        canonical_sp, _, _ = resolve_botanical_species(sub)
        if canonical_sp == "Unclassified spp." or canonical_sp == sub.strip():
            canonical_sp, _, _ = resolve_botanical_species(clause if len(item_matches) == 1 else fallback_text)
        if canonical_sp == "Unclassified spp." or canonical_sp == clause.strip() or canonical_sp == fallback_text.strip():
            canonical_sp, _, _ = resolve_botanical_species(fallback_text)
        if canonical_sp == "Unclassified spp." or canonical_sp == fallback_text.strip():
            canonical_sp = "Tilia spp."
        out.append(
            ObligationExtractModel(
                required_trees=req_count,
                species_raw=canonical_sp,
                species_canonical=canonical_sp,
                due_date=due_date,
                source_locator=locator,
                source_snippet=sub[:220],
            )
        )
    return out
_DUE_DATE_ISO_RE = re.compile(r"(?:до|deri(?:\s+më)?|by|due(?:\s+date)?)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)
_DUE_DATE_DMY_RE = re.compile(r"(?:до|deri(?:\s+më)?|by|due)\s*[:\-]?\s*(\d{2})\.(\d{2})\.(\d{4})", re.IGNORECASE)
_COORD_PAIR_RE = re.compile(
    r"(?:lon|x)\s*[:=]\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(?:lat|y)\s*[:=]\s*(-?\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_CRS_RE = re.compile(r"\b(EPSG:\d{4,5}|CRS84)\b", re.IGNORECASE)


def _clean_ko_capture(raw_ko: str) -> str:
    # Stop KO capture before stray trailing keywords like "КП", "KP", "PK", "на", "во".
    cleaned = re.split(r"\b(?:КП|KP|PK|на|во|në|ne|at|in)\b", raw_ko, maxsplit=1, flags=re.IGNORECASE)[0]
    return re.sub(r"\s+", " ", cleaned).strip(" ,.;:")


def _extract_circumference_and_dbh(text: str, flags: list[str]) -> tuple[float | None, float | None]:
    circ_m = _CIRCUMFERENCE_RE.search(text)
    if circ_m:
        raw_val = float(circ_m.group(1).replace(",", "."))
        unit = (circ_m.group(2) or "cm").lower()
        circ_cm = round(raw_val * 100.0, 2) if unit in {"m", "м"} else raw_val
        if circ_cm <= 0.0 or (circ_cm / math.pi) > 350.0:
            if "implausible_dbh_requires_review" not in flags:
                flags.append("implausible_dbh_requires_review")
            return circ_cm, None
        return circ_cm, circumference_to_dbh_cm(circ_cm)
    dbh_m = _DBH_RE.search(text)
    if dbh_m:
        raw_val = float(dbh_m.group(1).replace(",", "."))
        unit = (dbh_m.group(2) or "cm").lower()
        dbh_val = round(raw_val * 100.0, 2) if unit in {"m", "м"} else round(raw_val, 2)
        if dbh_val <= 0.0 or dbh_val > 350.0:
            if "implausible_dbh_requires_review" not in flags:
                flags.append("implausible_dbh_requires_review")
            return None, None
        return None, dbh_val
    return None, None


def parse_permit_units(
    *,
    units: list[ExtractedUnit],
    extraction_method: Literal["text_layer", "ocr", "table", "dxf"],
    base_confidence: float,
    base_flags: list[str],
    permit_no: str | None = None,
    issuing_authority: str | None = None,
    language: str = "mk",
    source_crs: str | None = None,
    coordinates: tuple[float, float] | None = None,
) -> dict[str, Any]:
    """Parse redacted permit text/units into structured urban-forestry fields with exact locators."""
    redacted_units: list[ExtractedUnit] = []
    all_redactions: list[dict[str, str]] = []
    residual_pii_flagged = False
    for u in units:
        red_text, red_log = redact_investor_pii(u.text)
        all_redactions.extend(red_log)
        if _has_residual_pii_risk(red_text):
            residual_pii_flagged = True
            red_text, res_log = _redact_residual_pii_cues(red_text)
            all_redactions.extend(res_log)
        redacted_units.append(ExtractedUnit(locator=u.locator, text=red_text, metadata=dict(u.metadata)))

    full_text = "\n".join(u.text for u in redacted_units if u.text).strip()
    provenance: list[FieldProvenance] = []
    flags = list(dict.fromkeys(base_flags))
    needs_manual = base_confidence < LOW_OCR_CONFIDENCE_THRESHOLD
    if needs_manual and "low_confidence_ocr" not in flags:
        flags.append("low_confidence_ocr")

    resolved_permit_no = (permit_no or "").strip()
    if not resolved_permit_no:
        m = _PERMIT_NO_RE.search(full_text)
        if m:
            matched_full = m.group(0).strip()
            resolved_permit_no = matched_full if matched_full.upper().startswith("SKP-") else m.group(1).strip()
        else:
            digest = hashlib.sha256(full_text.encode("utf-8")).hexdigest()[:8].upper()
            resolved_permit_no = f"SKP-AUTO-{digest}"

    resolved_authority = (issuing_authority or "").strip() or "City of Skopje"

    ko_val: str | None = None
    kp_val: str | None = None
    municipality_id: str | None = None
    detected_crs = source_crs
    detected_coords = coordinates

    existing_trees: list[TreeItemModel] = []
    approved_removals: list[TreeItemModel] = []
    obligations: list[ObligationExtractModel] = []
    executed_plantings: list[TreeItemModel] = []
    is_refused_permit = bool(_REFUSED_PERMIT_RE.search(full_text))
    if is_refused_permit and "refused_permit_no_cadastre_removal" not in flags:
        flags.append("refused_permit_no_cadastre_removal")

    for u in redacted_units:
        txt = u.text
        if not txt:
            continue

        if not detected_crs:
            cm = _CRS_RE.search(txt)
            if cm:
                detected_crs = cm.group(1).upper()

        if detected_coords is None:
            if u.metadata.get("x") is not None and u.metadata.get("y") is not None:
                detected_coords = (float(u.metadata["x"]), float(u.metadata["y"]))
            else:
                coord_m = _COORD_PAIR_RE.search(txt)
                if coord_m:
                    detected_coords = (float(coord_m.group(1)), float(coord_m.group(2)))

        if ko_val is None:
            km = _KO_RE.search(txt)
            if km:
                cleaned_ko = _clean_ko_capture(km.group(1))
                if cleaned_ko:
                    ko_val = f"КО {cleaned_ko}" if not cleaned_ko.upper().startswith(("КО ", "KO ", "KK ")) else cleaned_ko
                    provenance.append(
                        FieldProvenance(
                            field="cadastral_municipality_ko",
                            value=ko_val,
                            source_locator=u.locator,
                            source_snippet=km.group(0)[:180],
                            extraction_method=extraction_method,
                            confidence=base_confidence,
                            needs_manual_verification=needs_manual,
                        )
                    )

        if kp_val is None:
            pm = _KP_RE.search(txt)
            if pm:
                kp_val = normalize_kp(pm.group(1))
                provenance.append(
                    FieldProvenance(
                        field="parcel_kp",
                        value=kp_val,
                        source_locator=u.locator,
                        source_snippet=pm.group(0)[:180],
                        extraction_method=extraction_method,
                        confidence=base_confidence,
                        needs_manual_verification=needs_manual,
                    )
                )

        if municipality_id is None:
            mun = resolve_municipality(ko_val or txt)
            if mun:
                municipality_id = mun.municipality_id

        circ_cm, dbh_cm = _extract_circumference_and_dbh(txt, flags)

        if not is_refused_permit:
            rem_matches = list(_REMOVAL_RE.finditer(txt))
            for idx_r, rem in enumerate(rem_matches):
                unit_str = (rem.group("unit") or "").strip()
                raw_sp = (rem.group("species") or "").strip()
                local_end = rem_matches[idx_r + 1].start() if idx_r + 1 < len(rem_matches) else min(len(txt), rem.end() + 120)
                local_slice = txt[rem.start() : local_end]
                if unit_str and _NON_TREE_AREA_UNIT_RE.match(unit_str):
                    continue
                if _NON_TREE_MATERIAL_RE.search(raw_sp or local_slice[:50]):
                    continue
                count = int(rem.group("count"))
                local_circ, local_dbh = _extract_circumference_and_dbh(local_slice, flags)
                use_circ = local_circ if local_circ is not None else circ_cm
                use_dbh = local_dbh if local_dbh is not None else dbh_cm
                canonical_sp, rank, _ = resolve_botanical_species(raw_sp or local_slice)
                if not raw_sp or rank == "unknown":
                    canonical_sp, rank, _ = resolve_botanical_species(local_slice)
                    if rank == "unknown":
                        canonical_sp, rank, _ = resolve_botanical_species(txt)
                    if not raw_sp:
                        raw_sp = canonical_sp
                item = TreeItemModel(
                    count=count,
                    species_raw=raw_sp,
                    species_canonical=canonical_sp,
                    taxonomic_rank=rank,
                    circumference_cm=use_circ,
                    dbh_cm=use_dbh,
                    source_locator=u.locator,
                    source_snippet=local_slice[:220],
                )
                approved_removals.append(item)
                provenance.append(
                    FieldProvenance(
                        field="approved_removals",
                        value=item.model_dump(),
                        source_locator=u.locator,
                        source_snippet=local_slice[:220],
                        extraction_method=extraction_method,
                        confidence=base_confidence,
                        needs_manual_verification=needs_manual,
                    )
                )

        for ex_m in _EXISTING_RE.finditer(txt):
            count = int(ex_m.group("count"))
            canonical_sp, rank, _ = resolve_botanical_species(txt)
            existing_trees.append(
                TreeItemModel(
                    count=count,
                    species_raw=canonical_sp,
                    species_canonical=canonical_sp,
                    taxonomic_rank=rank,
                    circumference_cm=circ_cm,
                    dbh_cm=dbh_cm,
                    source_locator=u.locator,
                    source_snippet=txt[:220],
                )
            )

        comp_matches = [] if is_refused_permit else list(_COMPENSATORY_RE.finditer(txt))
        for idx_c, comp in enumerate(comp_matches):
            clause_start = comp.start()
            clause_end = comp_matches[idx_c + 1].start() if idx_c + 1 < len(comp_matches) else len(txt)
            local_clause = txt[clause_start:clause_end]
            clause_cut = re.split(r"[;\n]|\.\s+(?=[А-ЯЃЌЅЉЊЏA-Z])", local_clause, maxsplit=1)[0]
            extracted_obls = _extract_obligations_from_clause(clause_cut, txt, u.locator)
            if not extracted_obls:
                req_count = int(comp.group("count"))
                due_date: str | None = None
                dm_iso = _DUE_DATE_ISO_RE.search(clause_cut) or _DUE_DATE_ISO_RE.search(local_clause)
                if dm_iso:
                    due_date = dm_iso.group(1)
                else:
                    dm_dmy = _DUE_DATE_DMY_RE.search(clause_cut) or _DUE_DATE_DMY_RE.search(local_clause)
                    if dm_dmy:
                        due_date = f"{dm_dmy.group(3)}-{dm_dmy.group(2)}-{dm_dmy.group(1)}"
                canonical_sp, _, _ = resolve_botanical_species(clause_cut)
                if canonical_sp == "Unclassified spp." or canonical_sp == clause_cut.strip():
                    canonical_sp, _, _ = resolve_botanical_species(txt)
                if canonical_sp == "Unclassified spp." or canonical_sp == txt.strip():
                    canonical_sp = "Tilia spp."
                extracted_obls = [
                    ObligationExtractModel(
                        required_trees=req_count,
                        species_raw=canonical_sp,
                        species_canonical=canonical_sp,
                        due_date=due_date,
                        source_locator=u.locator,
                        source_snippet=clause_cut[:220],
                    )
                ]
            for obl in extracted_obls:
                obligations.append(obl)
                provenance.append(
                    FieldProvenance(
                        field="compensatory_planting_obligations",
                        value=obl.model_dump(),
                        source_locator=u.locator,
                        source_snippet=obl.source_snippet[:220],
                        extraction_method=extraction_method,
                        confidence=base_confidence,
                        needs_manual_verification=needs_manual,
                    )
                )

        for exec_m in _EXECUTED_PLANTING_RE.finditer(txt):
            count = int(exec_m.group("count"))
            canonical_sp, rank, _ = resolve_botanical_species(txt)
            executed_plantings.append(
                TreeItemModel(
                    count=count,
                    species_raw=canonical_sp,
                    species_canonical=canonical_sp,
                    taxonomic_rank=rank,
                    circumference_cm=circ_cm,
                    dbh_cm=dbh_cm,
                    source_locator=u.locator,
                    source_snippet=txt[:220],
                )
            )

    if municipality_id is None and ko_val:
        mun = resolve_municipality(ko_val)
        if mun:
            municipality_id = mun.municipality_id

    if (residual_pii_flagged or _has_residual_pii_risk(full_text)) and "pii_manual_review_required" not in flags:
        flags.append("pii_manual_review_required")

    if (
        any("Ambiguous chestnut" in t.species_canonical for t in (*approved_removals, *existing_trees, *executed_plantings))
        and "ambiguous_botanical_taxon_requires_review" not in flags
    ):
        flags.append("ambiguous_botanical_taxon_requires_review")

    if (
        not is_refused_permit
        and _REMOVAL_INTENT_CUE_RE.search(full_text)
        and not approved_removals
        and "removal_permit_zero_removals_extracted" not in flags
    ):
        flags.append("removal_permit_zero_removals_extracted")

    effective_confidence = base_confidence
    if not is_refused_permit and not existing_trees and not approved_removals and not obligations and not executed_plantings:
        effective_confidence = min(effective_confidence, 0.55)
        if "no_structured_items_extracted_manual_review_required" not in flags:
            flags.append("no_structured_items_extracted_manual_review_required")

    return {
        "permit_no": resolved_permit_no,
        "issuing_authority": resolved_authority,
        "dedup_key": normalize_permit_key(resolved_permit_no, resolved_authority),
        "language": language,
        "extraction_method": extraction_method,
        "base_confidence": effective_confidence,
        "extraction_flags": flags,
        "cadastral_municipality_ko": ko_val,
        "parcel_kp": kp_val,
        "municipality_id": municipality_id,
        "source_crs": detected_crs,
        "raw_coordinates": list(detected_coords) if detected_coords else None,
        "existing_trees": [t.model_dump() for t in existing_trees],
        "approved_removals": [t.model_dump() for t in approved_removals],
        "compensatory_planting_obligations": [o.model_dump() for o in obligations],
        "executed_plantings": [t.model_dump() for t in executed_plantings],
        "field_provenance": [p.model_dump() for p in provenance],
        "redacted_text": full_text,
        "redaction_log": all_redactions,
        "source_units": [{"locator": u.locator, "text": u.text, "metadata": u.metadata} for u in redacted_units],
    }


class SkopjeDomainStore:
    """SQLite domain repository keeping official Green Cadastre strictly separate from Obligations."""

    def __init__(self, db_path: str | Path = ":memory:", *, approver_roles: set[str] | None = None) -> None:
        self.db_path = str(db_path)
        self.approver_roles: set[str] = set(approver_roles or {"cadastre_approver"})
        self.reviewer_roles: set[str] = {"cadastre_reviewer", *self.approver_roles}
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=15.0)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA busy_timeout = 5000")
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS cadastre_meta (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                cadastre_version INTEGER NOT NULL,
                last_modified_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS parcels (
                parcel_id TEXT PRIMARY KEY,
                ko_display TEXT NOT NULL,
                ko_norm TEXT NOT NULL,
                kp TEXT NOT NULL,
                municipality_id TEXT NOT NULL,
                street_address TEXT NOT NULL,
                lon REAL NOT NULL,
                lat REAL NOT NULL,
                source_crs TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_parcels_kp ON parcels(kp);

            CREATE TABLE IF NOT EXISTS cadastre_trees (
                tree_id TEXT PRIMARY KEY,
                parcel_id TEXT NOT NULL,
                ko_display TEXT NOT NULL,
                kp TEXT NOT NULL,
                municipality_id TEXT NOT NULL,
                species_canonical TEXT NOT NULL,
                taxonomic_rank TEXT NOT NULL,
                dbh_cm REAL NOT NULL,
                circumference_cm REAL NOT NULL,
                status TEXT NOT NULL,
                lon REAL NOT NULL,
                lat REAL NOT NULL,
                source_crs TEXT NOT NULL,
                permit_ref TEXT,
                obligation_id TEXT,
                verified_by TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cadastre_zones (
                zone_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                municipality_id TEXT NOT NULL,
                zone_type TEXT NOT NULL,
                area_m2 REAL NOT NULL,
                geometry_json TEXT NOT NULL,
                source_crs TEXT NOT NULL,
                related_document_id TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS extractions (
                extraction_id TEXT PRIMARY KEY,
                dedup_key TEXT UNIQUE NOT NULL,
                permit_no TEXT NOT NULL,
                issuing_authority TEXT NOT NULL,
                language TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                source_artifacts_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS proposals (
                proposal_id TEXT PRIMARY KEY,
                extraction_id TEXT NOT NULL,
                permit_no TEXT NOT NULL,
                issuing_authority TEXT NOT NULL,
                status TEXT NOT NULL,
                cadastre_version_at_match INTEGER NOT NULL,
                committed_cadastre_version INTEGER,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS obligations (
                obligation_id TEXT PRIMARY KEY,
                dedup_key TEXT UNIQUE NOT NULL,
                permit_no TEXT NOT NULL,
                issuing_authority TEXT NOT NULL,
                proposal_id TEXT,
                municipality_id TEXT NOT NULL,
                ko_display TEXT NOT NULL,
                kp TEXT NOT NULL,
                required_trees INTEGER NOT NULL,
                verified_trees INTEGER NOT NULL DEFAULT 0,
                species_canonical TEXT NOT NULL,
                due_date TEXT,
                status TEXT NOT NULL,
                lon REAL NOT NULL,
                lat REAL NOT NULL,
                related_document_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor_sub TEXT NOT NULL,
                actor_name TEXT NOT NULL,
                actor_roles_json TEXT NOT NULL,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                detail_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS skopje_index_outbox (
                op_id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                action TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                last_error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_skopje_outbox_status ON skopje_index_outbox(status, op_id);
            """
        )
        # Lightweight additive columns for existing SQLite databases.
        for tbl, col, ddl in (
            ("cadastre_trees", "removal_stage", "TEXT NOT NULL DEFAULT 'none'"),
            ("proposals", "chat_index_status", "TEXT NOT NULL DEFAULT 'not_applicable'"),
            ("obligations", "chat_index_status", "TEXT NOT NULL DEFAULT 'not_applicable'"),
        ):
            cols = {r["name"] for r in cur.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if col not in cols:
                cur.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {ddl}")
        row = cur.execute("SELECT cadastre_version FROM cadastre_meta WHERE id = 1").fetchone()
        if row is None:
            cur.execute(
                "INSERT INTO cadastre_meta (id, cadastre_version, last_modified_at) VALUES (1, 1, ?)",
                ("2026-12-01T09:00:00+00:00",),
            )
        self._conn.commit()

    def set_chat_index_status(self, target_type: Literal["proposal", "obligation"], target_id: str, status: str) -> None:
        if target_type == "proposal":
            self._conn.execute("UPDATE proposals SET chat_index_status = ? WHERE proposal_id = ?", (status, target_id))
        else:
            self._conn.execute("UPDATE obligations SET chat_index_status = ? WHERE obligation_id = ?", (status, target_id))
        self._conn.commit()

    def _enqueue_index_op_tx(
        self,
        *,
        target_type: Literal["proposal", "obligation"],
        target_id: str,
        document_id: str,
        action: Literal["ingest", "retract"],
        payload: dict[str, Any],
        now: str,
    ) -> None:
        # Supersede any older pending ops for the same document_id so stale retries never overwrite newer state.
        self._conn.execute(
            "UPDATE skopje_index_outbox SET status = 'superseded', updated_at = ? WHERE document_id = ? AND status IN ('pending', 'pending_retry')",
            (now, document_id),
        )
        # Write durable outbox entry inside the caller's active SQLite transaction (never commits separately).
        self._conn.execute(
            """
            INSERT INTO skopje_index_outbox
                (target_type, target_id, document_id, action, payload_json, status, attempts, last_error, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'pending', 0, NULL, ?, ?)
            """,
            (target_type, target_id, document_id, action, json.dumps(payload, ensure_ascii=False), now, now),
        )
        if target_type == "proposal":
            self._conn.execute("UPDATE proposals SET chat_index_status = 'pending_retry' WHERE proposal_id = ?", (target_id,))
        else:
            self._conn.execute("UPDATE obligations SET chat_index_status = 'pending_retry' WHERE obligation_id = ?", (target_id,))

    def get_masked_retract_document_ids(self) -> set[str]:
        """Return document_ids that must be hidden from chat (pending retractions OR non-approved/non-verified state)."""
        masked: set[str] = set()
        outbox_rows = self._conn.execute(
            "SELECT DISTINCT document_id FROM skopje_index_outbox WHERE action = 'retract' AND status IN ('pending', 'pending_retry')"
        ).fetchall()
        masked.update(str(r["document_id"]) for r in outbox_rows)
        non_verified_obls = self._conn.execute(
            "SELECT obligation_id FROM obligations WHERE status != 'verified'"
        ).fetchall()
        for r in non_verified_obls:
            masked.add(f"SKP-VERIFIED-{r['obligation_id']}")
        non_approved_props = self._conn.execute(
            "SELECT payload_json FROM proposals WHERE status != 'approved'"
        ).fetchall()
        for r in non_approved_props:
            try:
                p = json.loads(r["payload_json"])
                if p.get("approved_document_id"):
                    masked.add(str(p["approved_document_id"]))
            except Exception:
                continue
        return masked

    def list_pending_outbox(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT op_id, target_type, target_id, document_id, action, status, attempts, last_error, created_at, updated_at "
            "FROM skopje_index_outbox WHERE status IN ('pending', 'pending_retry') ORDER BY op_id ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def reconcile_index_outbox(self, genie_store: Any) -> dict[str, Any]:
        """Idempotently replay pending durable outbox operations against the GENIE.AI knowledge store."""
        rows = self._conn.execute(
            "SELECT * FROM skopje_index_outbox WHERE status IN ('pending', 'pending_retry') ORDER BY op_id ASC"
        ).fetchall()
        processed = 0
        failed = 0
        last_status_by_target: dict[tuple[str, str], str] = {}
        for r in rows:
            op_id = int(r["op_id"])
            target_type = str(r["target_type"])
            target_id = str(r["target_id"])
            doc_id = str(r["document_id"])
            action = str(r["action"])
            payload = json.loads(r["payload_json"])
            now = datetime.now(UTC).isoformat()
            try:
                if action == "ingest":
                    locator = "permit:approved" if target_type == "proposal" else "obligation:verified"
                    genie_store.ingest_chunks(
                        document_id=payload["document_id"],
                        document_name=payload["document_name"],
                        url=f"/v1/documents/{payload['document_id']}/source",
                        graph_name=payload["graph_name"],
                        language=payload["language"],
                        category_labels=payload["category_labels"],
                        service_labels=payload["service_labels"],
                        units=[(locator, payload["english_text"], payload["original_text"], payload["metadata"])],
                        entities=payload["entities"],
                    )
                    final_target_status = "indexed"
                else:
                    genie_store.retract_document(doc_id)
                    final_target_status = "retracted"
                self._conn.execute(
                    "UPDATE skopje_index_outbox SET status = 'done', attempts = attempts + 1, last_error = NULL, updated_at = ? WHERE op_id = ?",
                    (now, op_id),
                )
                if target_type == "proposal":
                    self._conn.execute(
                        "UPDATE proposals SET chat_index_status = ? WHERE proposal_id = ?",
                        (final_target_status, target_id),
                    )
                else:
                    self._conn.execute(
                        "UPDATE obligations SET chat_index_status = ? WHERE obligation_id = ?",
                        (final_target_status, target_id),
                    )
                self._conn.commit()
                last_status_by_target[(target_type, target_id)] = final_target_status
                processed += 1
            except Exception as exc:
                failed += 1
                self._conn.execute(
                    "UPDATE skopje_index_outbox SET status = 'pending_retry', attempts = attempts + 1, last_error = ?, updated_at = ? WHERE op_id = ?",
                    (str(exc)[:500], now, op_id),
                )
                if target_type == "proposal":
                    self._conn.execute(
                        "UPDATE proposals SET chat_index_status = 'pending_retry' WHERE proposal_id = ?",
                        (target_id,),
                    )
                else:
                    self._conn.execute(
                        "UPDATE obligations SET chat_index_status = 'pending_retry' WHERE obligation_id = ?",
                        (target_id,),
                    )
                self._conn.commit()
                last_status_by_target[(target_type, target_id)] = "pending_retry"
        return {
            "processed": processed,
            "failed": failed,
            "pending_remaining": len(self.list_pending_outbox()),
            "statuses": {f"{k[0]}:{k[1]}": v for k, v in last_status_by_target.items()},
        }

    def get_cadastre_meta(self) -> tuple[int, str]:
        row = self._conn.execute("SELECT cadastre_version, last_modified_at FROM cadastre_meta WHERE id = 1").fetchone()
        return int(row["cadastre_version"]), str(row["last_modified_at"])

    def record_external_audit(
        self,
        *,
        actor_sub: str,
        actor_name: str,
        actor_roles: set[str] | frozenset[str],
        action: str,
        target_type: str,
        target_id: str,
        detail: dict[str, Any],
    ) -> None:
        self._record_audit(
            actor_sub=actor_sub,
            actor_name=actor_name,
            actor_roles=actor_roles,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
        )
        self._conn.commit()

    def _record_audit(
        self,
        *,
        actor_sub: str,
        actor_name: str,
        actor_roles: set[str] | frozenset[str],
        action: str,
        target_type: str,
        target_id: str,
        detail: dict[str, Any],
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO audit_log
                (timestamp, actor_sub, actor_name, actor_roles_json, action, target_type, target_id, detail_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(UTC).isoformat(),
                actor_sub,
                actor_name,
                json.dumps(sorted(actor_roles)),
                action,
                target_type,
                target_id,
                json.dumps(detail, ensure_ascii=False),
            ),
        )

    def upsert_extraction(
        self,
        *,
        parsed: dict[str, Any],
        source_filename: str,
        actor_sub: str,
        actor_name: str,
        actor_roles: set[str] | frozenset[str],
    ) -> dict[str, Any]:
        """Idempotently store extraction keyed on (permit_no, issuing_authority) to prevent double-counting."""
        now = datetime.now(UTC).isoformat()
        dedup_key = str(parsed["dedup_key"])
        existing = self._conn.execute("SELECT * FROM extractions WHERE dedup_key = ?", (dedup_key,)).fetchone()
        artifact_entry = {
            "filename": source_filename,
            "extraction_method": parsed["extraction_method"],
            "confidence": parsed["base_confidence"],
            "uploaded_at": now,
        }

        if existing is not None:
            extraction_id = str(existing["extraction_id"])
            old_payload = json.loads(existing["payload_json"])
            artifacts = json.loads(existing["source_artifacts_json"])
            artifacts.append(artifact_entry)

            # Merge without duplicating tree removals or compensatory obligations.
            merged = dict(old_payload)
            if not merged.get("cadastral_municipality_ko") and parsed.get("cadastral_municipality_ko"):
                merged["cadastral_municipality_ko"] = parsed["cadastral_municipality_ko"]
            if not merged.get("parcel_kp") and parsed.get("parcel_kp"):
                merged["parcel_kp"] = parsed["parcel_kp"]
            if not merged.get("municipality_id") and parsed.get("municipality_id"):
                merged["municipality_id"] = parsed["municipality_id"]
            if not merged.get("approved_removals") and parsed.get("approved_removals"):
                merged["approved_removals"] = parsed["approved_removals"]
            if not merged.get("compensatory_planting_obligations") and parsed.get("compensatory_planting_obligations"):
                merged["compensatory_planting_obligations"] = parsed["compensatory_planting_obligations"]
            # Higher-confidence digital copy (e.g., DOCX) can supersede low-confidence OCR text while keeping provenance.
            if parsed["base_confidence"] > old_payload.get("base_confidence", 0.0):
                merged["base_confidence"] = parsed["base_confidence"]
                merged["extraction_method"] = parsed["extraction_method"]
                merged["redacted_text"] = parsed["redacted_text"] or merged["redacted_text"]
                merged["field_provenance"] = [*old_payload.get("field_provenance", []), *parsed["field_provenance"]]

            flags = list(dict.fromkeys([*old_payload.get("extraction_flags", []), *parsed["extraction_flags"], "duplicate_permit_merged"]))
            merged["extraction_flags"] = flags
            merged["duplicate_detected"] = True
            merged["duplicate_of_extraction_id"] = extraction_id

            self._conn.execute(
                """
                UPDATE extractions
                SET payload_json = ?, source_artifacts_json = ?, updated_at = ?
                WHERE extraction_id = ?
                """,
                (json.dumps(merged, ensure_ascii=False), json.dumps(artifacts, ensure_ascii=False), now, extraction_id),
            )
            self._record_audit(
                actor_sub=actor_sub,
                actor_name=actor_name,
                actor_roles=actor_roles,
                action="extract_duplicate_merged",
                target_type="extraction",
                target_id=extraction_id,
                detail={"permit_no": parsed["permit_no"], "source_filename": source_filename},
            )
            self._conn.commit()
            return {
                "extraction_id": extraction_id,
                **merged,
                "source_artifacts": artifacts,
                "review_status": "unreviewed_pending_match",
                "indexed_in_chat": False,
            }

        digest = hashlib.sha256(dedup_key.encode("utf-8")).hexdigest()[:10]
        extraction_id = f"EXT-{digest}"
        payload = {**parsed, "duplicate_detected": False, "duplicate_of_extraction_id": None}
        artifacts = [artifact_entry]
        self._conn.execute(
            """
            INSERT INTO extractions
                (extraction_id, dedup_key, permit_no, issuing_authority, language, payload_json, source_artifacts_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                extraction_id,
                dedup_key,
                parsed["permit_no"],
                parsed["issuing_authority"],
                parsed["language"],
                json.dumps(payload, ensure_ascii=False),
                json.dumps(artifacts, ensure_ascii=False),
                now,
                now,
            ),
        )
        self._record_audit(
            actor_sub=actor_sub,
            actor_name=actor_name,
            actor_roles=actor_roles,
            action="extract",
            target_type="extraction",
            target_id=extraction_id,
            detail={"permit_no": parsed["permit_no"], "source_filename": source_filename},
        )
        self._conn.commit()
        return {
            "extraction_id": extraction_id,
            **payload,
            "source_artifacts": artifacts,
            "review_status": "unreviewed_pending_match",
            "indexed_in_chat": False,
        }

    def _find_matching_parcels(self, ko_raw: str | None, kp_raw: str | None) -> list[dict[str, Any]]:
        kp = normalize_kp(kp_raw)
        if not kp:
            return []
        rows = self._conn.execute("SELECT * FROM parcels WHERE kp = ? ORDER BY parcel_id", (kp,)).fetchall()
        parcels = [dict(r) for r in rows]
        if not parcels:
            return []
        ko_norm = normalize_ko(ko_raw)
        if not ko_norm:
            return parcels
        exact = [p for p in parcels if p["ko_norm"] == ko_norm]
        if exact:
            return exact
        # Allow municipality prefix match (e.g., "КО Карпош" matching "КО Карпош 1" if unique).
        prefix = [p for p in parcels if p["ko_norm"].startswith(ko_norm) or ko_norm.startswith(p["ko_norm"])]
        return prefix or parcels

    def _build_proposal_payload(self, extraction: dict[str, Any], extraction_id: str) -> dict[str, Any]:
        ko_raw = extraction.get("cadastral_municipality_ko")
        kp_raw = extraction.get("parcel_kp")
        flags: list[str] = list(dict.fromkeys(extraction.get("extraction_flags", [])))
        reasons: list[str] = []
        crs_info: dict[str, Any] = {
            "source_crs": extraction.get("source_crs") or "EPSG:4326",
            "target_crs": "EPSG:4326",
            "crs_pipeline": "parcel centroid lookup (EPSG:4326)",
            "uncertainty_m": 1.0,
        }

        if "experimental_cad_requires_representative_validation" in flags:
            reasons.append(
                "Extracted from experimental DXF CAD parser (MIT ezdxf); requires validation against representative City of Skopje CAD files."
            )
        if "low_confidence_ocr" in flags:
            reasons.append(
                "OCR confidence fell below 0.75; reviewer must manually verify extracted counts, species, and parcel identifiers before approval."
            )
        if "refused_permit_no_cadastre_removal" in flags:
            reasons.append(
                "Permit text indicates a refused/denied request; no tree removals or obligations were extracted and Cadastre approval is blocked."
            )
        if "pii_manual_review_required" in flags:
            reasons.append(
                "Residual personal-data cues detected; redact private names, IDs, or residential addresses in redacted_text before approval."
            )

        matched_lon: float | None = None
        matched_lat: float | None = None
        raw_coords = extraction.get("raw_coordinates")
        if raw_coords and len(raw_coords) == 2:
            lon, lat, crs_info, crs_flags, crs_reasons = resolve_coordinates_to_wgs84(
                float(raw_coords[0]), float(raw_coords[1]), extraction.get("source_crs")
            )
            matched_lon, matched_lat = lon, lat
            for f in crs_flags:
                if f not in flags:
                    flags.append(f)
            reasons.extend(crs_reasons)

        candidates = self._find_matching_parcels(ko_raw, kp_raw)
        selected_parcel: dict[str, Any] | None = None

        if kp_raw:
            if not ko_raw and len(candidates) > 1:
                if "ambiguous_parcel" not in flags:
                    flags.append("ambiguous_parcel")
                cand_summary = ", ".join(
                    f"{c['ko_display']} / КП {c['kp']} ({MUNICIPALITY_BY_ID[c['municipality_id']].name_mk_latn})"
                    for c in candidates
                )
                reasons.append(
                    f"Parcel КП {kp_raw} lacks a Cadastral Municipality (КО) and matches {len(candidates)} parcels: {cand_summary}."
                )
            elif len(candidates) == 1:
                selected_parcel = candidates[0]
                flags = [f for f in flags if f != "ambiguous_parcel"]
                if matched_lon is None or matched_lat is None:
                    matched_lon = float(selected_parcel["lon"])
                    matched_lat = float(selected_parcel["lat"])
                    crs_info = {
                        "source_crs": selected_parcel["source_crs"],
                        "target_crs": "EPSG:4326",
                        "crs_pipeline": f"{selected_parcel['source_crs']} -> EPSG:4326 (parcel reference)",
                        "uncertainty_m": 1.5,
                    }
            elif len(candidates) > 1:
                if "ambiguous_parcel" not in flags:
                    flags.append("ambiguous_parcel")
                reasons.append(f"Provided КО '{ko_raw}' did not uniquely disambiguate parcel КП {kp_raw}.")
            else:
                if "unmatched_parcel" not in flags:
                    flags.append("unmatched_parcel")
                reasons.append(f"Parcel ({ko_raw or 'missing КО'}, КП {kp_raw}) was not found in the synthetic parcel index.")
        else:
            if "missing_parcel_identifier" not in flags:
                flags.append("missing_parcel_identifier")
            reasons.append("Document did not contain an identifiable parcel key (КО, КП).")

        municipality_id = (
            selected_parcel["municipality_id"]
            if selected_parcel
            else extraction.get("municipality_id") or "SKP-MUN-CENTAR"
        )
        mun = MUNICIPALITY_BY_ID.get(municipality_id, SKOPJE_MUNICIPALITIES[0])
        if matched_lon is None or matched_lat is None:
            matched_lon, matched_lat = mun.lon, mun.lat

        # Match active Cadastre trees on the resolved parcel for any approved removal items.
        proposed_cadastre_actions: list[dict[str, Any]] = []
        if selected_parcel:
            parcel_trees = self._conn.execute(
                """
                SELECT * FROM cadastre_trees
                WHERE parcel_id = ? AND status = 'active'
                ORDER BY tree_id
                """,
                (selected_parcel["parcel_id"],),
            ).fetchall()
            available_trees = [dict(r) for r in parcel_trees]
            for rem in extraction.get("approved_removals", []):
                count_needed = int(rem.get("count", 1))
                sp = rem.get("species_canonical", "Unclassified spp.")
                matched_ids: list[str] = []

                def _species_matches(target_sp: str, cand_sp: str) -> bool:
                    if target_sp == "Unclassified spp.":
                        return True
                    if cand_sp == target_sp:
                        return True
                    if target_sp.endswith(" spp."):
                        return cand_sp.startswith(target_sp[:-4])
                    return False

                same_sp = [t for t in available_trees if _species_matches(sp, str(t["species_canonical"]))]
                for candidate_tree in same_sp:
                    if len(matched_ids) >= count_needed:
                        break
                    matched_ids.append(candidate_tree["tree_id"])
                if len(matched_ids) < count_needed:
                    if "species_mismatch_requires_review" not in flags:
                        flags.append("species_mismatch_requires_review")
                    reasons.append(
                        f"Parcel {selected_parcel['ko_display']} / КП {selected_parcel['kp']} has only {len(matched_ids)} "
                        f"active matching '{sp}' tree(s) for {count_needed} requested removal(s); wrong-species fallback is disabled."
                    )
                available_trees = [t for t in available_trees if t["tree_id"] not in matched_ids]
                proposed_cadastre_actions.append(
                    {
                        "action_type": "REMOVE_EXISTING_TREE",
                        "removal_stage_on_approve": "authorized_pending_field",
                        "tree_ids": matched_ids,
                        "requested_count": count_needed,
                        "species_raw": rem.get("species_raw"),
                        "species_canonical": sp,
                        "taxonomic_rank": rem.get("taxonomic_rank", "genus"),
                        "circumference_cm": rem.get("circumference_cm"),
                        "dbh_cm": rem.get("dbh_cm"),
                        "parcel_id": selected_parcel["parcel_id"],
                        "ko_display": selected_parcel["ko_display"],
                        "kp": selected_parcel["kp"],
                        "municipality_id": municipality_id,
                        "source_locator": rem.get("source_locator"),
                        "source_snippet": rem.get("source_snippet"),
                    }
                )

            for exec_plant in extraction.get("executed_plantings", []):
                proposed_cadastre_actions.append(
                    {
                        "action_type": "VERIFY_EXECUTED_PLANTING",
                        "count": int(exec_plant.get("count", 1)),
                        "species_canonical": exec_plant.get("species_canonical", "Tilia spp."),
                        "taxonomic_rank": exec_plant.get("taxonomic_rank", "genus"),
                        "dbh_cm": exec_plant.get("dbh_cm") or 6.0,
                        "parcel_id": selected_parcel["parcel_id"],
                        "ko_display": selected_parcel["ko_display"],
                        "kp": selected_parcel["kp"],
                        "municipality_id": municipality_id,
                        "lon": matched_lon,
                        "lat": matched_lat,
                        "source_locator": exec_plant.get("source_locator"),
                    }
                )

        # Planned compensatory plantings NEVER go into proposed_cadastre_actions (anti-greenwashing!).
        proposed_obligation_actions: list[dict[str, Any]] = []
        for obl in extraction.get("compensatory_planting_obligations", []):
            proposed_obligation_actions.append(
                {
                    "action_type": "REGISTER_PLANTING_OBLIGATION",
                    "target_register": "obligations_only_not_cadastre",
                    "status": "planned",
                    "required_trees": int(obl.get("required_trees", 0)),
                    "species_canonical": obl.get("species_canonical", "Tilia spp."),
                    "due_date": obl.get("due_date"),
                    "permit_no": extraction["permit_no"],
                    "issuing_authority": extraction["issuing_authority"],
                    "ko_display": selected_parcel["ko_display"] if selected_parcel else (ko_raw or "UNRESOLVED_KO"),
                    "kp": selected_parcel["kp"] if selected_parcel else (kp_raw or "UNRESOLVED_KP"),
                    "municipality_id": municipality_id,
                    "lon": matched_lon,
                    "lat": matched_lat,
                    "source_locator": obl.get("source_locator"),
                    "source_snippet": obl.get("source_snippet"),
                }
            )

        return {
            "extraction_id": extraction_id,
            "permit_no": extraction["permit_no"],
            "issuing_authority": extraction["issuing_authority"],
            "dedup_key": extraction["dedup_key"],
            "language": extraction["language"],
            "extraction_method": extraction["extraction_method"],
            "base_confidence": extraction["base_confidence"],
            "cadastral_municipality_ko": selected_parcel["ko_display"] if selected_parcel else ko_raw,
            "parcel_kp": selected_parcel["kp"] if selected_parcel else kp_raw,
            "municipality_id": municipality_id,
            "municipality_name": mun.name_mk_latn,
            "matched_parcel": selected_parcel,
            "candidate_parcels": candidates,
            "coordinates": {"lon": matched_lon, "lat": matched_lat},
            "crs_info": crs_info,
            "uncertainty_flags": flags,
            "uncertainty_reasons": reasons,
            "proposed_cadastre_actions": proposed_cadastre_actions,
            "proposed_obligation_actions": proposed_obligation_actions,
            "field_provenance": extraction.get("field_provenance", []),
            "redacted_text": extraction.get("redacted_text", ""),
            "redaction_log": extraction.get("redaction_log", []),
            "source_units": extraction.get("source_units", []),
            "governance_notice": (
                "Expert review proposes Green Cadastre and Obligations Register updates only. "
                "Approval never issues municipal permitting or enforcement decisions."
            ),
        }

    def create_or_refresh_proposal(
        self,
        *,
        extraction_id: str,
        actor_sub: str,
        actor_name: str,
        actor_roles: set[str] | frozenset[str],
    ) -> dict[str, Any]:
        ext_row = self._conn.execute("SELECT * FROM extractions WHERE extraction_id = ?", (extraction_id,)).fetchone()
        if ext_row is None:
            raise DomainNotFoundError("EXTRACTION_NOT_FOUND", f"Extraction '{extraction_id}' not found.")
        extraction = json.loads(ext_row["payload_json"])
        cad_ver, _ = self.get_cadastre_meta()
        payload = self._build_proposal_payload(extraction, extraction_id)
        now = datetime.now(UTC).isoformat()

        existing = self._conn.execute(
            "SELECT * FROM proposals WHERE extraction_id = ? AND status = 'pending_review'",
            (extraction_id,),
        ).fetchone()

        if existing is not None:
            proposal_id = str(existing["proposal_id"])
            self._conn.execute(
                """
                UPDATE proposals
                SET cadastre_version_at_match = ?, payload_json = ?, updated_at = ?
                WHERE proposal_id = ?
                """,
                (cad_ver, json.dumps(payload, ensure_ascii=False), now, proposal_id),
            )
        else:
            proposal_id = f"PROP-{hashlib.sha256(f'{extraction_id}:{now}'.encode()).hexdigest()[:10]}"
            self._conn.execute(
                """
                INSERT INTO proposals
                    (proposal_id, extraction_id, permit_no, issuing_authority, status,
                     cadastre_version_at_match, committed_cadastre_version, payload_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'pending_review', ?, NULL, ?, ?, ?)
                """,
                (
                    proposal_id,
                    extraction_id,
                    extraction["permit_no"],
                    extraction["issuing_authority"],
                    cad_ver,
                    json.dumps(payload, ensure_ascii=False),
                    now,
                    now,
                ),
            )

        self._record_audit(
            actor_sub=actor_sub,
            actor_name=actor_name,
            actor_roles=actor_roles,
            action="match_proposal",
            target_type="proposal",
            target_id=proposal_id,
            detail={
                "extraction_id": extraction_id,
                "cadastre_version": cad_ver,
                "uncertainty_flags": payload["uncertainty_flags"],
            },
        )
        self._conn.commit()
        return self.get_proposal(proposal_id)

    def _hydrate_proposal(self, row: sqlite3.Row) -> dict[str, Any]:
        payload = json.loads(row["payload_json"])
        return {
            "proposal_id": row["proposal_id"],
            "extraction_id": row["extraction_id"],
            "permit_no": row["permit_no"],
            "issuing_authority": row["issuing_authority"],
            "status": row["status"],
            "chat_index_status": row["chat_index_status"],
            "cadastre_version": int(row["cadastre_version_at_match"]),
            "committed_cadastre_version": row["committed_cadastre_version"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            **payload,
        }

    def list_proposals(self, status: str | None = None) -> list[dict[str, Any]]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM proposals WHERE status = ? ORDER BY updated_at DESC, proposal_id",
                (status,),
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM proposals ORDER BY updated_at DESC, proposal_id").fetchall()
        return [self._hydrate_proposal(r) for r in rows]

    def get_proposal(self, proposal_id: str) -> dict[str, Any]:
        row = self._conn.execute("SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
        if row is None:
            raise DomainNotFoundError("PROPOSAL_NOT_FOUND", f"Proposal '{proposal_id}' not found.")
        return self._hydrate_proposal(row)

    def decide_proposal(
        self,
        *,
        proposal_id: str,
        decision: DecisionRequest,
        actor_sub: str,
        actor_name: str,
        actor_roles: set[str] | frozenset[str],
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """Execute edit/reject/approve workflow with strict 403/409/422 gates.

        Returns `(updated_proposal, approved_document_for_genie_or_none)`.
        On 403, 409, or 422, zero mutations occur so Cadastre and Obligations stay byte-identical.
        """
        role_set = set(actor_roles)
        if decision.action == "approve":
            if not (role_set & self.approver_roles):
                raise DomainPermissionError(
                    "APPROVER_ROLE_REQUIRED",
                    f"Only roles {sorted(self.approver_roles)} may approve Green Cadastre commits; caller roles: {sorted(role_set)}.",
                )
        elif not (role_set & self.reviewer_roles):
            raise DomainPermissionError(
                "REVIEWER_ROLE_REQUIRED",
                f"Only roles {sorted(self.reviewer_roles)} may edit or reject proposals; caller roles: {sorted(role_set)}.",
            )

        row = self._conn.execute("SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
        if row is None:
            raise DomainNotFoundError("PROPOSAL_NOT_FOUND", f"Proposal '{proposal_id}' not found.")
        if row["status"] != "pending_review":
            raise DomainConflictError(
                "PROPOSAL_ALREADY_DECIDED",
                f"Proposal '{proposal_id}' is already '{row['status']}' and cannot be modified.",
            )

        payload = json.loads(row["payload_json"])
        now = datetime.now(UTC).isoformat()

        if decision.action == "reject":
            payload["reviewer_note"] = decision.reviewer_note or "Rejected during expert review."
            payload["decided_by"] = {"sub": actor_sub, "name": actor_name, "roles": sorted(role_set)}
            self._conn.execute(
                "UPDATE proposals SET status = 'rejected', payload_json = ?, updated_at = ? WHERE proposal_id = ?",
                (json.dumps(payload, ensure_ascii=False), now, proposal_id),
            )
            self._record_audit(
                actor_sub=actor_sub,
                actor_name=actor_name,
                actor_roles=role_set,
                action="reject_proposal",
                target_type="proposal",
                target_id=proposal_id,
                detail={"note": payload["reviewer_note"]},
            )
            self._conn.commit()
            return self.get_proposal(proposal_id), None

        if decision.action == "edit":
            ext_row = self._conn.execute(
                "SELECT * FROM extractions WHERE extraction_id = ?", (row["extraction_id"],)
            ).fetchone()
            extraction = json.loads(ext_row["payload_json"]) if ext_row else dict(payload)
            edits = decision.edits.model_dump(exclude_unset=True)

            if "cadastral_municipality_ko" in edits and edits["cadastral_municipality_ko"] is not None:
                extraction["cadastral_municipality_ko"] = edits["cadastral_municipality_ko"]
                mun = resolve_municipality(edits["cadastral_municipality_ko"])
                if mun:
                    extraction["municipality_id"] = mun.municipality_id
            if "parcel_kp" in edits and edits["parcel_kp"] is not None:
                extraction["parcel_kp"] = normalize_kp(str(edits["parcel_kp"]))
            if "municipality_id" in edits and edits["municipality_id"] is not None:
                extraction["municipality_id"] = edits["municipality_id"]
            if "source_crs" in edits:
                extraction["source_crs"] = edits["source_crs"]
            if "coordinates" in edits and edits["coordinates"] is not None:
                extraction["raw_coordinates"] = list(edits["coordinates"])
            if edits.get("verify_low_confidence_ocr") is True:
                extraction["extraction_flags"] = [
                    f
                    for f in extraction.get("extraction_flags", [])
                    if f not in {"low_confidence_ocr", "ocr_unavailable_manual_entry_required", "ocr_failed_manual_entry_required", "ocr_empty_manual_entry_required"}
                ]
                extraction["base_confidence"] = max(float(extraction.get("base_confidence", 0.0)), 0.95)
            if "redacted_text" in edits and edits["redacted_text"] is not None:
                cleaned_text, extra_redactions = redact_investor_pii(str(edits["redacted_text"]))
                extraction["redacted_text"] = cleaned_text
                extraction["source_units"] = [
                    {"locator": "manual_redaction", "text": cleaned_text, "metadata": {"edited_by": actor_name}}
                ]
                extraction["redaction_log"] = [*list(extraction.get("redaction_log", [])), *extra_redactions]
                if _has_residual_pii_risk(cleaned_text):
                    if "pii_manual_review_required" not in extraction.get("extraction_flags", []):
                        extraction.setdefault("extraction_flags", []).append("pii_manual_review_required")
                else:
                    extraction["extraction_flags"] = [
                        f for f in extraction.get("extraction_flags", []) if f != "pii_manual_review_required"
                    ]
            if edits.get("verify_pii_redacted") is True:
                current_redacted = str(extraction.get("redacted_text") or "")
                re_redacted, extra_redactions = redact_investor_pii(current_redacted)
                if extra_redactions:
                    extraction["redacted_text"] = re_redacted
                    extraction["redaction_log"] = [*list(extraction.get("redaction_log", [])), *extra_redactions]
                if _has_residual_pii_risk(str(extraction.get("redacted_text") or "")):
                    raise DomainValidationError(
                        "RESIDUAL_PII_STILL_PRESENT",
                        "Cannot clear pii_manual_review_required while unredacted personal-data cues remain in redacted_text. "
                        "Edit redacted_text to replace private names, IDs, or addresses with [REDACTED_INVESTOR] first.",
                    )
                extraction["extraction_flags"] = [
                    f for f in extraction.get("extraction_flags", []) if f != "pii_manual_review_required"
                ]
            if edits.get("verify_empty_extraction") is True:
                extraction["extraction_flags"] = [
                    f
                    for f in extraction.get("extraction_flags", [])
                    if f != "no_structured_items_extracted_manual_review_required"
                ]
            if "compensatory_trees" in edits and edits["compensatory_trees"] is not None:
                trees_n = int(edits["compensatory_trees"])
                due_iso = edits["due_date"].isoformat() if isinstance(edits.get("due_date"), date) else None
                if extraction.get("compensatory_planting_obligations"):
                    extraction["compensatory_planting_obligations"][0]["required_trees"] = trees_n
                else:
                    extraction["compensatory_planting_obligations"] = [
                        {
                            "required_trees": trees_n,
                            "species_raw": "Tilia spp.",
                            "species_canonical": "Tilia spp.",
                            "due_date": due_iso,
                            "source_locator": "manual_review_edit",
                            "source_snippet": "Added during expert review edit.",
                        }
                    ]
                extraction["extraction_flags"] = [
                    f
                    for f in extraction.get("extraction_flags", [])
                    if f != "no_structured_items_extracted_manual_review_required"
                ]
            if "due_date" in edits and edits["due_date"] is not None and extraction.get("compensatory_planting_obligations"):
                extraction["compensatory_planting_obligations"][0]["due_date"] = edits["due_date"].isoformat()

            rebuilt = self._build_proposal_payload(extraction, str(row["extraction_id"]))
            if edits.get("verify_low_confidence_ocr") is True:
                rebuilt["uncertainty_flags"] = [f for f in rebuilt["uncertainty_flags"] if f != "low_confidence_ocr"]
                rebuilt["ocr_verified_by"] = actor_name
            if edits.get("verify_pii_redacted") is True:
                rebuilt["uncertainty_flags"] = [f for f in rebuilt["uncertainty_flags"] if f != "pii_manual_review_required"]
                rebuilt["pii_verified_by"] = actor_name
            rebuilt["reviewer_note"] = decision.reviewer_note or payload.get("reviewer_note")

            serializable_edits = {
                k: (v.isoformat() if isinstance(v, date) else v) for k, v in edits.items()
            }
            self._conn.execute(
                "UPDATE extractions SET payload_json = ?, updated_at = ? WHERE extraction_id = ?",
                (json.dumps(extraction, ensure_ascii=False), now, row["extraction_id"]),
            )
            self._conn.execute(
                "UPDATE proposals SET payload_json = ?, updated_at = ? WHERE proposal_id = ?",
                (json.dumps(rebuilt, ensure_ascii=False), now, proposal_id),
            )
            self._record_audit(
                actor_sub=actor_sub,
                actor_name=actor_name,
                actor_roles=role_set,
                action="edit_proposal",
                target_type="proposal",
                target_id=proposal_id,
                detail={"edits": serializable_edits, "uncertainty_flags_after": rebuilt["uncertainty_flags"]},
            )
            self._conn.commit()
            return self.get_proposal(proposal_id), None

        # action == "approve"
        flags: list[str] = list(payload.get("uncertainty_flags", []))
        blocking = [
            f
            for f in flags
            if f in {
                "ambiguous_parcel",
                "low_confidence_ocr",
                "undeclared_crs_requires_verification",
                "unmatched_parcel",
                "missing_parcel_identifier",
                "pii_manual_review_required",
                "no_structured_items_extracted_manual_review_required",
                "species_mismatch_requires_review",
                "removal_permit_zero_removals_extracted",
                "ambiguous_botanical_taxon_requires_review",
                "implausible_dbh_requires_review",
                "refused_permit_no_cadastre_removal",
            }
        ]
        if blocking:
            raise DomainValidationError(
                "UNRESOLVED_PROPOSAL_BLOCKERS",
                f"Cannot approve proposal with unresolved flags: {', '.join(blocking)}. Edit and verify first.",
                {"blocking_flags": blocking, "uncertainty_reasons": payload.get("uncertainty_reasons", [])},
            )

        # Fail-closed PII check immediately before any commit or OKF_skopje_v1 chat indexing.
        final_redacted_text, extra_approve_red = redact_investor_pii(str(payload.get("redacted_text") or ""))
        if extra_approve_red:
            payload["redacted_text"] = final_redacted_text
            payload["redaction_log"] = [*list(payload.get("redaction_log", [])), *extra_approve_red]
        if _has_residual_pii_risk(final_redacted_text):
            raise DomainValidationError(
                "RESIDUAL_PII_STILL_PRESENT",
                "Cannot approve or index permit text while unredacted personal-data cues remain in redacted_text.",
                {"blocking_flags": ["pii_manual_review_required"]},
            )

        current_ver, _ = self.get_cadastre_meta()
        if decision.expected_cadastre_version != current_ver:
            raise DomainConflictError(
                "STALE_CADASTRE_VERSION",
                f"Expected cadastre_version {decision.expected_cadastre_version}, but current version is {current_ver}.",
                {"expected_cadastre_version": decision.expected_cadastre_version, "current_cadastre_version": current_ver},
            )
        if int(row["cadastre_version_at_match"]) != current_ver:
            raise DomainConflictError(
                "STALE_PROPOSAL_MATCH_VERSION",
                (
                    f"Proposal '{proposal_id}' was matched at cadastre_version {row['cadastre_version_at_match']}, "
                    f"but current version is {current_ver}. Re-match the extraction before approving."
                ),
                {
                    "cadastre_version_at_match": int(row["cadastre_version_at_match"]),
                    "current_cadastre_version": current_ver,
                },
            )

        dedup_key = str(payload["dedup_key"])
        already_approved = self._conn.execute(
            """
            SELECT p.proposal_id FROM proposals p
            JOIN extractions e ON e.extraction_id = p.extraction_id
            WHERE e.dedup_key = ? AND p.status = 'approved'
            """,
            (dedup_key,),
        ).fetchone()
        if already_approved is not None:
            raise DomainConflictError(
                "PERMIT_ALREADY_APPROVED",
                f"Permit with canonical key '{dedup_key}' was already approved under proposal '{already_approved['proposal_id']}'.",
                {"existing_proposal_id": str(already_approved["proposal_id"]), "dedup_key": dedup_key},
            )

        new_ver = current_ver + 1
        permit_no = str(row["permit_no"])
        issuing_authority = str(row["issuing_authority"])
        approved_doc_id = f"SKP-PERMIT-{hashlib.sha256(dedup_key.encode('utf-8')).hexdigest()[:10].upper()}"

        # Apply ONLY executed/verified actions to the official Green Cadastre.
        applied_cadastre_changes: list[dict[str, Any]] = []
        for act in payload.get("proposed_cadastre_actions", []):
            atype = act.get("action_type")
            if atype == "REMOVE_EXISTING_TREE":
                for tid in act.get("tree_ids", []):
                    self._conn.execute(
                        """
                        UPDATE cadastre_trees
                        SET status = 'removed', removal_stage = 'authorized_pending_field', permit_ref = ?, verified_by = ?, updated_at = ?
                        WHERE tree_id = ? AND status = 'active'
                        """,
                        (permit_no, actor_name, now, tid),
                    )
                applied_cadastre_changes.append(act)
            elif atype == "VERIFY_EXECUTED_PLANTING":
                for idx in range(int(act.get("count", 1))):
                    seq = self._conn.execute("SELECT COUNT(*) AS c FROM cadastre_trees").fetchone()["c"] + 1
                    new_tree_id = f"{SYNTHETIC_TREE_ID_PREFIX}{seq:04d}"
                    dbh = float(act.get("dbh_cm") or 6.0)
                    self._conn.execute(
                        """
                        INSERT INTO cadastre_trees
                            (tree_id, parcel_id, ko_display, kp, municipality_id, species_canonical, taxonomic_rank,
                             dbh_cm, circumference_cm, status, lon, lat, source_crs, permit_ref, obligation_id, verified_by, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, 'EPSG:4326', ?, NULL, ?, ?)
                        """,
                        (
                            new_tree_id,
                            act["parcel_id"],
                            act["ko_display"],
                            act["kp"],
                            act["municipality_id"],
                            act["species_canonical"],
                            act.get("taxonomic_rank", "genus"),
                            dbh,
                            round(dbh * math.pi, 2),
                            float(act["lon"]) + idx * 0.00003,
                            float(act["lat"]),
                            permit_no,
                            actor_name,
                            now,
                        ),
                    )
                applied_cadastre_changes.append(act)

        # Record EACH planned compensatory planting with a unique obligation_id & dedup_key (separate Obligations Register).
        recorded_obligations: list[dict[str, Any]] = []
        for obl_idx, obl in enumerate(payload.get("proposed_obligation_actions", []), start=1):
            obl_dedup_key = f"{dedup_key}::obl:{obl_idx}"
            obl_id = f"OBL-{hashlib.sha256(obl_dedup_key.encode('utf-8')).hexdigest()[:10].upper()}"
            self._conn.execute(
                """
                INSERT INTO obligations
                    (obligation_id, dedup_key, permit_no, issuing_authority, proposal_id, municipality_id,
                     ko_display, kp, required_trees, verified_trees, species_canonical, due_date, status,
                     lon, lat, related_document_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 'planned', ?, ?, ?, ?, ?)
                ON CONFLICT(dedup_key) DO UPDATE SET
                    proposal_id = excluded.proposal_id,
                    municipality_id = excluded.municipality_id,
                    ko_display = excluded.ko_display,
                    kp = excluded.kp,
                    required_trees = excluded.required_trees,
                    species_canonical = excluded.species_canonical,
                    due_date = excluded.due_date,
                    lon = excluded.lon,
                    lat = excluded.lat,
                    related_document_id = excluded.related_document_id,
                    updated_at = excluded.updated_at
                """,
                (
                    obl_id,
                    obl_dedup_key,
                    permit_no,
                    issuing_authority,
                    proposal_id,
                    obl["municipality_id"],
                    obl["ko_display"],
                    obl["kp"],
                    int(obl["required_trees"]),
                    obl["species_canonical"],
                    obl.get("due_date"),
                    float(obl["lon"]),
                    float(obl["lat"]),
                    approved_doc_id,
                    now,
                    now,
                ),
            )
            recorded_obligations.append({**obl, "obligation_id": obl_id, "status": "planned"})

        self._conn.execute(
            "UPDATE cadastre_meta SET cadastre_version = ?, last_modified_at = ? WHERE id = 1",
            (new_ver, now),
        )
        payload["reviewer_note"] = decision.reviewer_note or payload.get("reviewer_note")
        payload["approved_by"] = {"sub": actor_sub, "name": actor_name, "roles": sorted(role_set)}
        payload["approved_at"] = now
        payload["approved_document_id"] = approved_doc_id
        payload["applied_cadastre_changes"] = applied_cadastre_changes
        payload["recorded_obligations"] = recorded_obligations
        self._conn.execute(
            """
            UPDATE proposals
            SET status = 'approved', committed_cadastre_version = ?, payload_json = ?, updated_at = ?
            WHERE proposal_id = ?
            """,
            (new_ver, json.dumps(payload, ensure_ascii=False), now, proposal_id),
        )
        self._record_audit(
            actor_sub=actor_sub,
            actor_name=actor_name,
            actor_roles=role_set,
            action="approve_proposal",
            target_type="proposal",
            target_id=proposal_id,
            detail={
                "permit_no": permit_no,
                "previous_cadastre_version": current_ver,
                "new_cadastre_version": new_ver,
                "cadastre_actions_count": len(applied_cadastre_changes),
                "obligations_recorded_count": len(recorded_obligations),
                "governance_note": "Cadastre & obligation registry update only; no permitting or enforcement determination issued.",
            },
        )
        mun = MUNICIPALITY_BY_ID.get(payload["municipality_id"], SKOPJE_MUNICIPALITIES[0])
        rem_summary = ", ".join(
            f"{a['requested_count']} {a['species_canonical']} (DBH {a.get('dbh_cm') or 'n/a'} cm)"
            for a in applied_cadastre_changes
            if a.get("action_type") == "REMOVE_EXISTING_TREE"
        ) or "none"
        obl_summary = ", ".join(
            f"{o['required_trees']} {o['species_canonical']} replacement planting obligation due {o.get('due_date') or 'TBD'} (status: planned, tracked in Obligations Register only)"
            for o in recorded_obligations
        ) or "none"

        english_ssot = (
            f"Reviewed and approved municipal permit {permit_no} issued by {issuing_authority} for "
            f"{payload.get('cadastral_municipality_ko')} / KP {payload.get('parcel_kp')} in municipality "
            f"{mun.name_mk_latn} ({mun.name_mk} / {mun.name_sq}, {mun.municipality_id}). "
            f"Approved tree removals committed to Green Cadastre: {rem_summary}. "
            f"Compensatory replacement planting recorded separately in Obligations Register (not yet in official Green Cadastre until verified on site): {obl_summary}. "
            f"Redacted permit text: {payload.get('redacted_text', '')}"
        )
        genie_doc = {
            "document_id": approved_doc_id,
            "document_name": f"Reviewed Permit {permit_no} ({payload.get('cadastral_municipality_ko')} KP {payload.get('parcel_kp')})",
            "graph_name": OKF_GRAPH_NAME,
            "language": payload.get("language", "mk"),
            "category_labels": [REVIEW_APPROVED_LABEL, "reviewed_permit", f"municipality:{mun.municipality_id}"],
            "service_labels": ["green_cadastre", "compensatory_obligations"],
            "english_text": english_ssot,
            "original_text": payload.get("redacted_text") or english_ssot,
            "entities": [
                permit_no,
                mun.municipality_id,
                mun.name_mk_latn,
                mun.name_mk,
                mun.name_sq,
                f"KP {payload.get('parcel_kp')}",
                str(payload.get("cadastral_municipality_ko") or ""),
            ],
            "metadata": {
                "permit_no": permit_no,
                "proposal_id": proposal_id,
                "cadastre_version": new_ver,
                "review_status": "approved",
                "pii_redacted": True,
            },
        }
        # Persist outbox op atomically inside the SAME SQLite transaction as approval!
        self._enqueue_index_op_tx(
            target_type="proposal",
            target_id=proposal_id,
            document_id=approved_doc_id,
            action="ingest",
            payload=genie_doc,
            now=now,
        )
        self._conn.commit()
        return self.get_proposal(proposal_id), genie_doc

    @staticmethod
    def _effective_obligation_status(row: sqlite3.Row, today_iso: str) -> tuple[str, bool]:
        raw_status = str(row["status"])
        due = row["due_date"]
        req_n = int(row["required_trees"])
        ver_n = int(row["verified_trees"])
        unfulfilled = max(0, req_n - ver_n)
        is_past_due = bool(due and str(due) < today_iso and unfulfilled > 0)
        # Even partially verified obligations (e.g. 3 of 5 planted past due date) are overdue for the shortfall.
        if is_past_due:
            return "overdue", True
        return raw_status, False

    def list_obligations(self, municipality_id: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        today_iso = date.today().isoformat()
        query = "SELECT * FROM obligations WHERE 1=1"
        params: list[Any] = []
        if municipality_id:
            query += " AND municipality_id = ?"
            params.append(municipality_id)
        query += " ORDER BY CASE status WHEN 'overdue' THEN 0 WHEN 'planned' THEN 1 WHEN 'executed' THEN 2 ELSE 3 END, due_date, obligation_id"
        rows = self._conn.execute(query, params).fetchall()
        out = []
        for r in rows:
            eff_status, is_past_due = self._effective_obligation_status(r, today_iso)
            if status and eff_status != status and r["status"] != status:
                continue
            mun = MUNICIPALITY_BY_ID.get(r["municipality_id"])
            unfulfilled = max(0, int(r["required_trees"]) - int(r["verified_trees"]))
            out.append(
                {
                    **dict(r),
                    "effective_status": eff_status,
                    "is_past_due": is_past_due,
                    "unfulfilled_trees": unfulfilled,
                    "municipality_name_mk": mun.name_mk if mun else r["municipality_id"],
                    "municipality_name_sq": mun.name_sq if mun else r["municipality_id"],
                    "municipality_name_en": mun.name_en if mun else r["municipality_id"],
                    "counted_in_official_cadastre": r["status"] == "verified",
                }
            )
        return out

    def update_obligation_status(
        self,
        *,
        obligation_id: str,
        req: ObligationStatusUpdateRequest,
        actor_sub: str,
        actor_name: str,
        actor_roles: set[str] | frozenset[str],
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """Advance compensatory obligation lifecycle (`planned/overdue -> executed -> verified`).

        Returns `(updated_obligation, genie_index_instruction_or_none)` so verified plantings are
        indexed into `OKF_skopje_v1` (and retracted if reverted).
        """
        role_set = set(actor_roles)
        is_approver = bool(role_set & self.approver_roles)
        is_reviewer = bool(role_set & self.reviewer_roles)

        if not is_reviewer:
            raise DomainPermissionError(
                "REVIEWER_ROLE_REQUIRED",
                f"Only roles {sorted(self.reviewer_roles)} may update obligation state.",
            )

        row = self._conn.execute("SELECT * FROM obligations WHERE obligation_id = ?", (obligation_id,)).fetchone()
        if row is None:
            raise DomainNotFoundError("OBLIGATION_NOT_FOUND", f"Obligation '{obligation_id}' not found.")

        prev_status = str(row["status"])
        required_trees = int(row["required_trees"])
        already_verified = int(row["verified_trees"])

        if req.status == "verified" and not is_approver:
            raise DomainPermissionError(
                "APPROVER_ROLE_REQUIRED",
                f"Only roles {sorted(self.approver_roles)} may verify plantings into the official Green Cadastre.",
            )
        if prev_status == "verified" and not is_approver:
            raise DomainPermissionError(
                "APPROVER_ROLE_REQUIRED",
                f"Only roles {sorted(self.approver_roles)} may modify or revert a verified obligation.",
            )
        if req.verified_trees is not None and not is_approver:
            raise DomainPermissionError(
                "APPROVER_ROLE_REQUIRED",
                f"Only roles {sorted(self.approver_roles)} may set verified_trees counts.",
            )

        allowed_transitions: dict[str, set[str]] = {
            "planned": {"planned", "executed", "overdue"},
            "overdue": {"overdue", "executed"},
            "executed": {"executed", "verified", "overdue"},
            "verified": {"verified", "executed", "planned"},
        }
        if req.status not in allowed_transitions.get(prev_status, set()):
            raise DomainValidationError(
                "INVALID_OBLIGATION_TRANSITION",
                f"Cannot transition obligation '{obligation_id}' directly from '{prev_status}' to '{req.status}'. "
                "Mark planting 'executed' before field verification.",
                {"from_status": prev_status, "to_status": req.status},
            )

        if req.status == "verified":
            target_verified = int(req.verified_trees) if req.verified_trees is not None else required_trees
            if target_verified < 1 or target_verified > required_trees:
                raise DomainValidationError(
                    "INVALID_VERIFIED_TREE_COUNT",
                    f"verified_trees ({target_verified}) must be between 1 and required_trees ({required_trees}).",
                    {"verified_trees": target_verified, "required_trees": required_trees},
                )
        else:
            if req.verified_trees is not None and req.verified_trees != 0:
                raise DomainValidationError(
                    "INVALID_VERIFIED_TREE_COUNT",
                    f"verified_trees must be 0 when status is '{req.status}' (got {req.verified_trees}).",
                )
            target_verified = 0

        clean_note, _ = redact_investor_pii(req.note or "")
        if req.status == "verified" and target_verified > 0 and clean_note and _has_residual_pii_risk(clean_note):
            raise DomainValidationError(
                "PII_IN_FIELD_NOTE",
                "Field verification note appears to contain personal data; remove private names, IDs, or addresses before verifying.",
            )

        now = datetime.now(UTC).isoformat()
        cadastre_mutated = False
        current_ver, _ = self.get_cadastre_meta()

        if req.status == "verified" and target_verified > already_verified:
            parcel_row = self._conn.execute(
                "SELECT parcel_id FROM parcels WHERE ko_display = ? AND kp = ?",
                (row["ko_display"], row["kp"]),
            ).fetchone()
            parcel_id = parcel_row["parcel_id"] if parcel_row else f"PARCEL-{row['municipality_id']}"
            to_add = target_verified - already_verified
            seq_start = self._conn.execute("SELECT COUNT(*) AS c FROM cadastre_trees").fetchone()["c"]
            for i in range(1, to_add + 1):
                tree_id = f"{SYNTHETIC_TREE_ID_PREFIX}{seq_start + i:04d}"
                dbh = 6.5
                self._conn.execute(
                    """
                    INSERT INTO cadastre_trees
                        (tree_id, parcel_id, ko_display, kp, municipality_id, species_canonical, taxonomic_rank,
                         dbh_cm, circumference_cm, status, removal_stage, lon, lat, source_crs, permit_ref, obligation_id, verified_by, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'genus', ?, ?, 'active', 'none', ?, ?, 'EPSG:4326', ?, ?, ?, ?)
                    """,
                    (
                        tree_id,
                        parcel_id,
                        row["ko_display"],
                        row["kp"],
                        row["municipality_id"],
                        row["species_canonical"],
                        dbh,
                        round(dbh * math.pi, 2),
                        float(row["lon"]) + i * 0.000025,
                        float(row["lat"]),
                        row["permit_no"],
                        obligation_id,
                        actor_name,
                        now,
                    ),
                )
            cadastre_mutated = True
        elif target_verified < already_verified:
            to_revert = already_verified - target_verified
            linked_trees = self._conn.execute(
                """
                SELECT tree_id FROM cadastre_trees
                WHERE obligation_id = ? AND status = 'active'
                ORDER BY tree_id DESC LIMIT ?
                """,
                (obligation_id, to_revert),
            ).fetchall()
            for tr in linked_trees:
                self._conn.execute(
                    "UPDATE cadastre_trees SET status = 'reverted', verified_by = ?, updated_at = ? WHERE tree_id = ?",
                    (actor_name, now, tr["tree_id"]),
                )
            if linked_trees:
                cadastre_mutated = True

        new_ver = current_ver + 1 if cadastre_mutated else current_ver
        if cadastre_mutated:
            self._conn.execute(
                "UPDATE cadastre_meta SET cadastre_version = ?, last_modified_at = ? WHERE id = 1",
                (new_ver, now),
            )

        self._conn.execute(
            "UPDATE obligations SET status = ?, verified_trees = ?, updated_at = ? WHERE obligation_id = ?",
            (req.status, target_verified, now, obligation_id),
        )
        self._record_audit(
            actor_sub=actor_sub,
            actor_name=actor_name,
            actor_roles=role_set,
            action=f"obligation_status_{req.status}",
            target_type="obligation",
            target_id=obligation_id,
            detail={
                "from_status": prev_status,
                "status": req.status,
                "previous_verified_trees": already_verified,
                "verified_trees": target_verified,
                "note": clean_note or None,
            },
        )
        updated = self._conn.execute("SELECT * FROM obligations WHERE obligation_id = ?", (obligation_id,)).fetchone()
        mun = MUNICIPALITY_BY_ID.get(str(updated["municipality_id"]), SKOPJE_MUNICIPALITIES[0])
        ver_doc_id = f"SKP-VERIFIED-{obligation_id}"
        genie_instruction: dict[str, Any] | None = None
        if req.status == "verified" and target_verified > 0:
            rem_unfulfilled = max(0, required_trees - target_verified)
            summary_en = (
                f"Field-verified compensatory planting record for obligation {obligation_id} (permit {updated['permit_no']}) "
                f"at {updated['ko_display']} / KP {updated['kp']} in {mun.name_mk_latn} ({mun.name_mk} / {mun.name_sq}). "
                f"{target_verified} of {required_trees} required {updated['species_canonical']} tree(s) verified on site by {actor_name} "
                f"and promoted to official Green Cadastre (version {new_ver}). "
                f"Remaining unfulfilled balance: {rem_unfulfilled} tree(s). Field note: {clean_note or 'none'}."
            )
            genie_instruction = {
                "action": "ingest",
                "document_id": ver_doc_id,
                "document_name": f"Verified Planting {obligation_id} ({updated['permit_no']})",
                "graph_name": OKF_GRAPH_NAME,
                "language": "en",
                "category_labels": [REVIEW_APPROVED_LABEL, "verified_planting", f"municipality:{mun.municipality_id}"],
                "service_labels": ["green_cadastre", "compensatory_obligations"],
                "english_text": summary_en,
                "original_text": summary_en,
                "entities": [
                    obligation_id,
                    str(updated["permit_no"]),
                    mun.municipality_id,
                    mun.name_mk_latn,
                    mun.name_mk,
                    mun.name_sq,
                    str(updated["species_canonical"]),
                ],
                "metadata": {
                    "obligation_id": obligation_id,
                    "permit_no": str(updated["permit_no"]),
                    "verified_trees": target_verified,
                    "required_trees": required_trees,
                    "cadastre_version": new_ver,
                    "review_status": "approved",
                },
            }
            self._enqueue_index_op_tx(
                target_type="obligation",
                target_id=obligation_id,
                document_id=ver_doc_id,
                action="ingest",
                payload=genie_instruction,
                now=now,
            )
        elif prev_status == "verified" and req.status != "verified":
            genie_instruction = {"action": "retract", "document_id": ver_doc_id}
            self._enqueue_index_op_tx(
                target_type="obligation",
                target_id=obligation_id,
                document_id=ver_doc_id,
                action="retract",
                payload=genie_instruction,
                now=now,
            )

        self._conn.commit()
        updated = self._conn.execute("SELECT * FROM obligations WHERE obligation_id = ?", (obligation_id,)).fetchone()
        today_iso = date.today().isoformat()
        eff_status, is_past_due = self._effective_obligation_status(updated, today_iso)
        result = {
            **dict(updated),
            "effective_status": eff_status,
            "is_past_due": is_past_due,
            "unfulfilled_trees": max(0, int(updated["required_trees"]) - int(updated["verified_trees"])),
            "counted_in_official_cadastre": updated["status"] == "verified",
        }
        return result, genie_instruction

    @staticmethod
    def _point_to_polygon_edge_distance_m(lon: float, lat: float, polygon_rings: list[list[list[float]]]) -> float:
        """Exact projected metric (EPSG:32634) distance in meters from point to polygon exterior & interior rings."""
        if not polygon_rings or not polygon_rings[0]:
            return float("inf")
        px, py = transform_point(lon, lat, "EPSG:4326", "EPSG:32634")
        min_d = float("inf")
        for ring in polygon_rings:
            if not ring or len(ring) < 2:
                continue
            ring_m = [transform_point(float(pt[0]), float(pt[1]), "EPSG:4326", "EPSG:32634") for pt in ring]
            for i in range(len(ring_m)):
                ax, ay = ring_m[i]
                bx, by = ring_m[(i + 1) % len(ring_m)]
                dx, dy = bx - ax, by - ay
                if dx == 0.0 and dy == 0.0:
                    d = math.hypot(px - ax, py - ay)
                else:
                    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
                    d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
                if d < min_d:
                    min_d = d
        return min_d

    def spatial_near(self, *, lon: float, lat: float, radius_m: float) -> dict[str, Any]:
        if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
            raise DomainValidationError("INVALID_COORDINATES", "Coordinates out of WGS84 range.")
        if radius_m <= 0 or radius_m > 50_000:
            raise DomainValidationError("INVALID_RADIUS", "Radius must be between 1 and 50000 meters.")

        today_iso = date.today().isoformat()
        trees_out: list[dict[str, Any]] = []
        for r in self._conn.execute("SELECT * FROM cadastre_trees WHERE status != 'reverted' ORDER BY tree_id").fetchall():
            dist = haversine_m(lon, lat, float(r["lon"]), float(r["lat"]))
            if dist <= radius_m:
                trees_out.append({**dict(r), "distance_m": round(dist, 1)})
        trees_out.sort(key=lambda item: item["distance_m"])

        zones_out: list[dict[str, Any]] = []
        related_docs: set[str] = set()
        for r in self._conn.execute("SELECT * FROM cadastre_zones ORDER BY zone_id").fetchall():
            geom = json.loads(r["geometry_json"])
            inside = geom.get("type") == "Polygon" and point_in_polygon(lon, lat, geom["coordinates"])
            if inside:
                dist = 0.0
                dist_method = "inside_polygon"
            elif geom.get("type") == "Polygon":
                dist = self._point_to_polygon_edge_distance_m(lon, lat, geom["coordinates"])
                dist_method = "EPSG:32634_polygon_edge"
            else:
                cx, cy = geometry_centroid(geom)
                dist = haversine_m(lon, lat, cx, cy)
                dist_method = "centroid_fallback"
            if dist <= radius_m:
                zones_out.append(
                    {
                        "zone_id": r["zone_id"],
                        "name": r["name"],
                        "municipality_id": r["municipality_id"],
                        "zone_type": r["zone_type"],
                        "area_m2": r["area_m2"],
                        "inside_zone": inside,
                        "distance_m": round(dist, 1),
                        "distance_method": dist_method,
                        "related_document_id": r["related_document_id"],
                    }
                )
                if r["related_document_id"]:
                    related_docs.add(r["related_document_id"])
        zones_out.sort(key=lambda item: item["distance_m"])

        obligations_out: list[dict[str, Any]] = []
        for r in self._conn.execute("SELECT * FROM obligations ORDER BY obligation_id").fetchall():
            dist = haversine_m(lon, lat, float(r["lon"]), float(r["lat"]))
            if dist <= radius_m:
                eff_status, is_past_due = self._effective_obligation_status(r, today_iso)
                unfulfilled = max(0, int(r["required_trees"]) - int(r["verified_trees"]))
                obligations_out.append(
                    {
                        **dict(r),
                        "effective_status": eff_status,
                        "is_past_due": is_past_due,
                        "unfulfilled_trees": unfulfilled,
                        "distance_m": round(dist, 1),
                        "counted_in_official_cadastre": r["status"] == "verified",
                    }
                )
                if r["related_document_id"]:
                    related_docs.add(r["related_document_id"])
        obligations_out.sort(key=lambda item: item["distance_m"])

        return {
            "query": {"lon": lon, "lat": lat, "radius_m": radius_m, "crs": "EPSG:4326", "metric_crs": "EPSG:32634"},
            "cadastre_trees": trees_out,
            "green_zones": zones_out,
            "obligations": obligations_out,
            "related_document_ids": sorted(related_docs),
            "summary": {
                "active_trees_within_radius": sum(1 for t in trees_out if t["status"] == "active"),
                "removed_trees_within_radius": sum(1 for t in trees_out if t["status"] == "removed"),
                "green_zones_within_radius": len(zones_out),
                "obligations_within_radius": len(obligations_out),
                "planned_obligation_trees_within_radius": sum(int(o["unfulfilled_trees"]) for o in obligations_out),
            },
        }

    def export_cadastre_geojson(self) -> dict[str, Any]:
        """Deterministic RFC 7946 FeatureCollection of official Green Cadastre records only (reverted rows excluded)."""
        cad_ver, last_mod = self.get_cadastre_meta()
        today_iso = date.today().isoformat()
        features: list[dict[str, Any]] = []

        tree_rows = self._conn.execute(
            "SELECT * FROM cadastre_trees WHERE status != 'reverted' ORDER BY tree_id"
        ).fetchall()
        active_count = 0
        removed_count = 0
        for r in tree_rows:
            if r["status"] == "active":
                active_count += 1
            elif r["status"] == "removed":
                removed_count += 1
            features.append(
                {
                    "type": "Feature",
                    "id": r["tree_id"],
                    "geometry": {
                        "type": "Point",
                        "coordinates": [float(r["lon"]), float(r["lat"])],
                    },
                    "properties": {
                        "record_kind": "official_cadastre_tree",
                        "tree_id": r["tree_id"],
                        "parcel_id": r["parcel_id"],
                        "cadastral_municipality_ko": r["ko_display"],
                        "parcel_kp": r["kp"],
                        "municipality_id": r["municipality_id"],
                        "species_canonical": r["species_canonical"],
                        "taxonomic_rank": r["taxonomic_rank"],
                        "dbh_cm": float(r["dbh_cm"]),
                        "circumference_cm": float(r["circumference_cm"]),
                        "status": r["status"],
                        "removal_stage": r["removal_stage"],
                        "source_crs": r["source_crs"],
                        "permit_ref": r["permit_ref"],
                        "verified_by": r["verified_by"],
                        "updated_at": r["updated_at"],
                        "synthetic_demo_data": True,
                    },
                }
            )

        zone_rows = self._conn.execute("SELECT * FROM cadastre_zones ORDER BY zone_id").fetchall()
        for r in zone_rows:
            features.append(
                {
                    "type": "Feature",
                    "id": r["zone_id"],
                    "geometry": json.loads(r["geometry_json"]),
                    "properties": {
                        "record_kind": "official_cadastre_green_zone",
                        "zone_id": r["zone_id"],
                        "name": r["name"],
                        "municipality_id": r["municipality_id"],
                        "zone_type": r["zone_type"],
                        "area_m2": float(r["area_m2"]),
                        "source_crs": r["source_crs"],
                        "synthetic_demo_data": True,
                    },
                }
            )

        obl_rows = self._conn.execute(
            "SELECT status, required_trees, verified_trees, due_date FROM obligations ORDER BY obligation_id"
        ).fetchall()
        eff_statuses = [self._effective_obligation_status(r, today_iso)[0] for r in obl_rows]
        obligations_summary = {
            "planned_obligations": sum(1 for s in eff_statuses if s == "planned"),
            "executed_obligations": sum(1 for s in eff_statuses if s == "executed"),
            "verified_obligations": sum(1 for r in obl_rows if r["status"] == "verified"),
            "overdue_obligations": sum(1 for s in eff_statuses if s == "overdue"),
            "unverified_planned_trees_excluded_from_cadastre": sum(
                max(0, int(r["required_trees"]) - int(r["verified_trees"])) for r in obl_rows
            ),
        }

        return {
            "type": "FeatureCollection",
            "metadata": {
                "city_id": "skopje",
                "cadastre_version": cad_ver,
                "last_modified_at": last_mod,
                "crs": "EPSG:4326",
                "rfc7946_compliant": True,
                "synthetic_demo_data": True,
                "tree_id_prefix": SYNTHETIC_TREE_ID_PREFIX,
                "official_cadastre_only": True,
                "active_tree_count": active_count,
                "removed_tree_count": removed_count,
                "green_zone_count": len(zone_rows),
                "obligations_summary": obligations_summary,
            },
            "features": features,
        }

    def export_obligations_geojson(self) -> dict[str, Any]:
        """Separate RFC 7946 GeoJSON layer for Compensatory Planting Obligations (NEVER merged into Official Cadastre)."""
        cad_ver, last_mod = self.get_cadastre_meta()
        obls = self.list_obligations()
        features: list[dict[str, Any]] = []
        for o in obls:
            features.append(
                {
                    "type": "Feature",
                    "id": o["obligation_id"],
                    "geometry": {"type": "Point", "coordinates": [float(o["lon"]), float(o["lat"])]},
                    "properties": {
                        "record_kind": "compensatory_obligation_excluded_from_cadastre",
                        "obligation_id": o["obligation_id"],
                        "permit_no": o["permit_no"],
                        "municipality_id": o["municipality_id"],
                        "ko_display": o["ko_display"],
                        "kp": o["kp"],
                        "species_canonical": o["species_canonical"],
                        "required_trees": int(o["required_trees"]),
                        "verified_trees": int(o["verified_trees"]),
                        "unfulfilled_trees": int(o["unfulfilled_trees"]),
                        "status": o["status"],
                        "effective_status": o["effective_status"],
                        "is_past_due": bool(o["is_past_due"]),
                        "due_date": o["due_date"],
                        "counted_in_official_cadastre": bool(o["counted_in_official_cadastre"]),
                    },
                }
            )
        return {
            "type": "FeatureCollection",
            "metadata": {
                "city_id": "skopje",
                "layer_role": "compensatory_obligations_register_separate_from_cadastre",
                "cadastre_version": cad_ver,
                "last_modified_at": last_mod,
                "crs": "EPSG:4326",
                "rfc7946_compliant": True,
                "obligation_count": len(features),
                "total_unfulfilled_trees": sum(int(o["unfulfilled_trees"]) for o in obls),
            },
            "features": features,
        }

    def export_priority_greening_geojson(self) -> dict[str, Any]:
        """QGIS-ready 10-municipality Priority Greening & UHI GeoJSON layer."""
        analytics = self.cumulative_impact_analytics()
        features = [
            {
                "type": "Feature",
                "id": m["municipality_id"],
                "geometry": {"type": "Point", "coordinates": [m["centroid"]["lon"], m["centroid"]["lat"]]},
                "properties": {
                    "record_kind": "municipality_priority_greening",
                    **{k: v for k, v in m.items() if k != "centroid"},
                },
            }
            for m in analytics["municipalities"]
        ]
        return {
            "type": "FeatureCollection",
            "metadata": {
                "city_id": "skopje",
                "data_layer_badge": analytics["data_layer_badge"],
                "cadastre_version": analytics["cadastre_version"],
                "crs": "EPSG:4326",
                "rfc7946_compliant": True,
                "disclaimer": analytics["disclaimer"],
            },
            "features": features,
        }

    def cumulative_impact_analytics(self) -> dict[str, Any]:
        """Join live Cadastre + Obligations (including partial/executed shortfalls & past-due) across all 10 municipalities."""
        today_iso = date.today().isoformat()
        rows_out: list[dict[str, Any]] = []
        for mun in SKOPJE_MUNICIPALITIES:
            t_stats = self._conn.execute(
                """
                SELECT
                    SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_trees,
                    SUM(CASE WHEN status = 'removed' THEN 1 ELSE 0 END) AS removed_trees
                FROM cadastre_trees
                WHERE municipality_id = ? AND status != 'reverted'
                """,
                (mun.municipality_id,),
            ).fetchone()
            obl_rows = self._conn.execute(
                "SELECT status, required_trees, verified_trees, due_date FROM obligations WHERE municipality_id = ?",
                (mun.municipality_id,),
            ).fetchall()

            active_trees = int(t_stats["active_trees"] or 0)
            removed_trees = int(t_stats["removed_trees"] or 0)
            unfulfilled_trees = 0
            overdue_trees = 0
            verified_repl = 0
            for o in obl_rows:
                shortfall = max(0, int(o["required_trees"]) - int(o["verified_trees"]))
                unfulfilled_trees += shortfall
                verified_repl += int(o["verified_trees"])
                eff_status, is_past_due = self._effective_obligation_status(o, today_iso)
                if eff_status == "overdue" or is_past_due:
                    overdue_trees += shortfall

            priority_score = round(
                mun.synthetic_uhi_delta_c * 18.0
                + max(0.0, 28.0 - mun.synthetic_biotope_canopy_pct) * 1.6
                + removed_trees * 5.0
                + overdue_trees * 3.0
                + unfulfilled_trees * 1.2,
                1,
            )
            priority_tier = (
                "critical" if priority_score >= 95.0 else "high" if priority_score >= 70.0 else "moderate"
            )
            flag_reasons: list[str] = []
            if mun.synthetic_uhi_delta_c >= 3.5:
                flag_reasons.append("elevated_urban_heat_island")
            if mun.synthetic_biotope_canopy_pct < 18.0:
                flag_reasons.append("low_biotope_canopy")
            if overdue_trees > 0:
                flag_reasons.append("overdue_compensatory_obligations")
            if removed_trees > verified_repl:
                flag_reasons.append("uncompensated_canopy_loss")

            rows_out.append(
                {
                    "municipality_id": mun.municipality_id,
                    "name_mk": mun.name_mk,
                    "name_mk_latn": mun.name_mk_latn,
                    "name_sq": mun.name_sq,
                    "name_en": mun.name_en,
                    "centroid": {"lon": mun.lon, "lat": mun.lat},
                    "uhi_delta_c": mun.synthetic_uhi_delta_c,
                    "biotope_canopy_pct": mun.synthetic_biotope_canopy_pct,
                    "impervious_surface_pct": mun.synthetic_impervious_pct,
                    "active_cadastre_trees": active_trees,
                    "removed_cadastre_trees": removed_trees,
                    "unfulfilled_obligation_trees": unfulfilled_trees,
                    "overdue_obligation_trees": overdue_trees,
                    "verified_replacement_trees": verified_repl,
                    "priority_score": priority_score,
                    "priority_tier": priority_tier,
                    "flag_reasons": flag_reasons,
                }
            )

        rows_out.sort(key=lambda item: item["priority_score"], reverse=True)
        cad_ver, _ = self.get_cadastre_meta()
        return {
            "city_id": "skopje",
            "data_layer_badge": "synthetic_demo_layers",
            "cadastre_version": cad_ver,
            "municipality_count": len(rows_out),
            "disclaimer": (
                "Urban Heat Island (uhi_delta_c) and Biotope canopy percentages are synthetic demonstration layers "
                "(BUILT_SYNTHETIC) pending Phase 2 municipal GIS exports from the City of Skopje."
            ),
            "municipalities": rows_out,
        }

    def list_audit_log(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM audit_log ORDER BY audit_id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            {
                "audit_id": r["audit_id"],
                "timestamp": r["timestamp"],
                "actor_sub": r["actor_sub"],
                "actor_name": r["actor_name"],
                "actor_roles": json.loads(r["actor_roles_json"]),
                "action": r["action"],
                "target_type": r["target_type"],
                "target_id": r["target_id"],
                "detail": json.loads(r["detail_json"]),
            }
            for r in rows
        ]
