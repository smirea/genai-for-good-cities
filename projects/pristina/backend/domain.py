# SPDX-License-Identifier: Apache-2.0
"""Deterministic domain logic, EntityGlossary, dual-pass directive guardrails, and PDF/MD brief builder for Pristina, Kosovo¹."""
from __future__ import annotations

import hashlib
import io
import json
import re
from pathlib import Path
from typing import Any, Literal
from xml.sax.saxutils import escape as xml_escape

import genie_overlay
from genie_overlay.entity_glossary import EntityEntry, EntityGlossary, fold_for_matching
from genie_overlay.geo import haversine_m
from genie_overlay.protocol import SourceDocument
from pydantic import BaseModel, ConfigDict, Field, model_validator
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

UNSCR_1244_FOOTNOTE = (
    "¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999)."
)
PREPARATORY_NOTICE = (
    "Preparatory evidence only. This assistant does not recommend, authorize, or execute bus route, "
    "schedule, or stop changes. All operational transit decisions remain solely with Pristina Mobility Department planners."
)
UNDERREPORTING_CAVEAT = (
    "Digital feedback channels systematically underrepresent older riders, lower-income households, "
    "minority-language residents, and residents without reliable smartphone access. Low complaint volume "
    "never confirms adequate transit coverage."
)
SYNTHETIC_FIXTURE_NOTICE = (
    "Synthetic municipal fixture data (BUILT_SYNTHETIC) for prototyping and verification only. "
    "Real Trafiku Urban GTFS/GPS and Prishtina Smart City feeds require Phase 2 municipal onboarding."
)
ENGINE_VERSION = "pristina-flag-engine-1.0.0"
MIN_FEEDBACK_K = 5

PREPARATORY_REPLACEMENT: dict[str, str] = {
    "en": "Evidence indicates review criteria were met; operational decisions remain solely with Pristina Mobility Department planners.",
    "sq": "Provat tregojnë se kriteret e shqyrtimit janë përmbushur; vendimet operacionale mbeten ekskluzivisht në kompetencë të planifikuesve të Departamentit të Mobilitetit të Prishtinës.",
    "sr": "Докази указују да су критеријуми за преглед испуњени; оперативне одлуке остају искључиво у надлежности планера Одељења за мобилност Приштине.",
}

FlagType = Literal[
    "headway_variance",
    "peak_delay",
    "complaint_surge",
    "insufficient_evidence",
    "demand_mismatch",
]
DispositionStatus = Literal[
    "acknowledged",
    "scheduled_for_review",
    "needs_field_check",
    "dismissed",
]
DataStatus = Literal["sufficient", "insufficient_evidence"]


class BusStop(BaseModel):
    stop_id: str
    name_sq: str
    name_sr_latn: str
    name_sr_cyrl: str
    name_en: str
    neighborhood_id: str
    lon: float
    lat: float
    inside_pristina_jurisdiction: bool = True


class RouteSnapshotMetrics(BaseModel):
    route_id: str
    route_name_sq: str
    route_name_sr_latn: str
    route_name_sr_cyrl: str
    route_name_en: str
    corridor_summary: str
    snapshot_id: str
    snapshot_captured_at: str
    scheduled_headway_min: float
    observed_headway_min: float | None
    mean_peak_delay_min: float | None
    gps_last_seen_at: str | None
    gps_age_hours: float | None
    gps_coverage_pct: float
    complaints_30d_total: int
    complaints_by_neighborhood: dict[str, int]
    stops: list[BusStop]
    evidence_doc_ids: list[str]
    jurisdiction_note: str | None = None
    synthetic_fixture: Literal[True] = True

    @property
    def headway_variance_pct(self) -> float | None:
        if self.observed_headway_min is None or self.scheduled_headway_min <= 0:
            return None
        return round(((self.observed_headway_min - self.scheduled_headway_min) / self.scheduled_headway_min) * 100.0, 1)

    def data_status(self, max_gps_age_hours: float = 72.0, min_gps_coverage_pct: float = 50.0) -> DataStatus:
        if (
            self.gps_age_hours is None
            or self.gps_age_hours > max_gps_age_hours
            or self.gps_coverage_pct < min_gps_coverage_pct
            or self.observed_headway_min is None
        ):
            return "insufficient_evidence"
        return "sufficient"


class NeighborhoodCluster(BaseModel):
    neighborhood_id: str
    name_sq: str
    name_sr_latn: str
    name_sr_cyrl: str
    name_en: str
    lon: float
    lat: float
    inside_pristina_jurisdiction: bool = True
    complaints_30d: int
    evidence_doc_ids: list[str]
    growth_note: str


class FlagThresholdProfile(BaseModel):
    threshold_profile_version: str = Field(default="placeholder-v1.0", min_length=1, max_length=64)
    threshold_profile_status: Literal["placeholder_not_municipal_policy"] = "placeholder_not_municipal_policy"
    max_headway_variance_pct: float = Field(default=25.0, ge=1.0, le=200.0)
    max_peak_delay_min: float = Field(default=8.0, ge=1.0, le=120.0)
    min_route_complaints_30d: int = Field(default=15, ge=1, le=500)
    max_gps_age_hours: float = Field(default=72.0, ge=1.0, le=720.0)
    min_gps_coverage_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    catchment_walk_radius_m: float = Field(default=500.0, ge=100.0, le=3000.0)
    min_edge_complaints_30d: int = Field(default=12, ge=1, le=500)


class EvaluateFlagsRequest(BaseModel):
    snapshot_id: str | None = None
    thresholds: FlagThresholdProfile | None = None


class DispositionRequest(BaseModel):
    status: DispositionStatus
    note: str | None = Field(default=None, max_length=2000)
    rationale: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _ensure_non_empty_note(self) -> DispositionRequest:
        text = (self.note or self.rationale or "").strip()
        if not text:
            raise ValueError("A non-empty planner note or rationale is required to record a disposition.")
        self.note = text
        self.rationale = text
        return self


class FlagDispositionRecord(BaseModel):
    audit_id: int
    flag_id: str
    status: DispositionStatus
    note: str
    actor_sub: str
    actor_name: str
    actor_roles: list[str]
    recorded_at: str


class RouteReviewFlag(BaseModel):
    """Strictly structured preparatory evidence flag with no proposed_action or recommendation field."""

    model_config = ConfigDict(extra="forbid")

    flag_id: str
    flag_type: FlagType
    location_type: Literal["route", "neighborhood"]
    location_id: str
    location_label: str
    snapshot_id: str
    threshold_profile_version: str
    threshold_profile_status: Literal["placeholder_not_municipal_policy"] = "placeholder_not_municipal_policy"
    engine_version: str = ENGINE_VERSION
    triggered_rule: str
    metrics: dict[str, Any]
    evidence_doc_ids: list[str]
    underreporting_caveat: str = UNDERREPORTING_CAVEAT
    preparatory_only: Literal[True] = True
    synthetic_fixture: Literal[True] = True
    disposition: FlagDispositionRecord | None = None


class FeedbackRawCell(BaseModel):
    neighborhood_id: str
    neighborhood_label: str
    theme_id: str
    theme_label_en: str
    theme_label_sq: str
    theme_label_sr: str
    raw_count: int


class SocialSentimentItem(BaseModel):
    corridor_or_area: str
    topic: str
    mention_band: str
    tone_summary: str


def build_pristina_glossary() -> EntityGlossary:
    """Build reviewed trilingual/dual-script EntityGlossary for Pristina, Kosovo¹."""
    entries = [
        # Exact token-boundary Trafiku Urban line identifiers (1, 1A, 3, 3B, 3C, 4, 7C) with sq/sr inflections.
        EntityEntry(
            canonical_id="PRLINE1",
            entity_type="bus_route",
            canonical_name="Line 1",
            aliases=(
                "line 1", "linja 1", "linjës 1", "linjes 1", "linjën 1", "linjen 1",
                "linija 1", "liniji 1", "linije 1", "liniju 1",
                "линија 1", "линији 1", "линије 1", "линију 1", "route 1", "bus 1",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRLINE1A",
            entity_type="bus_route",
            canonical_name="Line 1A",
            aliases=(
                "1a", "1а", "line 1a", "linja 1a", "linjës 1a", "linjes 1a", "linjën 1a", "linjen 1a",
                "linija 1a", "liniji 1a", "linije 1a", "liniju 1a",
                "линија 1а", "линији 1а", "линије 1а", "линију 1а", "route 1a", "bus 1a",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRLINE3",
            entity_type="bus_route",
            canonical_name="Line 3",
            aliases=(
                "line 3", "linja 3", "linjës 3", "linjes 3", "linjën 3", "linjen 3",
                "linija 3", "liniji 3", "linije 3", "liniju 3",
                "линија 3", "линији 3", "линије 3", "линију 3", "route 3", "bus 3",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRLINE3B",
            entity_type="bus_route",
            canonical_name="Line 3B",
            aliases=(
                "3b", "3б", "line 3b", "linja 3b", "linjës 3b", "linjes 3b", "linjën 3b", "linjen 3b",
                "linija 3b", "liniji 3b", "linije 3b", "liniju 3b",
                "линија 3б", "линији 3б", "линије 3б", "линију 3б", "route 3b", "bus 3b",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRLINE3C",
            entity_type="bus_route",
            canonical_name="Line 3C",
            aliases=(
                "3c", "3ц", "line 3c", "linja 3c", "linjës 3c", "linjes 3c", "linjën 3c", "linjen 3c",
                "linija 3c", "liniji 3c", "linije 3c", "liniju 3c",
                "линија 3ц", "линији 3ц", "линије 3ц", "линију 3ц", "route 3c", "bus 3c",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRLINE4",
            entity_type="bus_route",
            canonical_name="Line 4",
            aliases=(
                "line 4", "linja 4", "linjës 4", "linjes 4", "linjën 4", "linjen 4",
                "linija 4", "liniji 4", "linije 4", "liniju 4",
                "линија 4", "линији 4", "линије 4", "линију 4", "route 4", "bus 4",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRLINE7C",
            entity_type="bus_route",
            canonical_name="Line 7C",
            aliases=(
                "7c", "7ц", "line 7c", "linja 7c", "linjës 7c", "linjes 7c", "linjën 7c", "linjen 7c",
                "linija 7c", "liniji 7c", "linije 7c", "liniju 7c",
                "линија 7ц", "линији 7ц", "линије 7ц", "линију 7ц", "route 7c", "bus 7c",
            ),
            municipality="Pristina",
        ),
        # Neutral trilingual/dual-script Pristina neighborhoods.
        EntityEntry(
            canonical_id="PRNBHBREGU",
            entity_type="neighborhood",
            canonical_name="Bregu i Diellit / Sunčani Breg",
            aliases=(
                "Bregu i Diellit", "Bregut të Diellit", "Sunčani Breg", "Сунчани Брег",
                "Sunčanom Bregu", "Сунчаном Брегу", "Suncani Breg", "Sunny Hill",
            ),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHULPIANA",
            entity_type="neighborhood",
            canonical_name="Ulpiana / Ulpijana",
            aliases=("Ulpiana", "Ulpianë", "Ulpianës", "Ulpijana", "Ulpijani", "Улпијана", "Улпијани"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHDARDANIA",
            entity_type="neighborhood",
            canonical_name="Dardania / Dardanija",
            aliases=("Dardania", "Dardanisë", "Dardanija", "Dardaniji", "Дарданија", "Дарданији"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHARBERIA",
            entity_type="neighborhood",
            canonical_name="Arbëria / Dragodan",
            aliases=("Arbëria", "Arbërisë", "Arberia", "Dragodan", "Dragodanu", "Драгодан", "Драгодану"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHMATIQAN",
            entity_type="neighborhood",
            canonical_name="Matiqan / Matičane",
            aliases=("Matiqan", "Matiqanit", "Matičane", "Matičanu", "Maticane", "Матичане", "Матичану"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHMATI1",
            entity_type="neighborhood",
            canonical_name="Mati 1",
            aliases=("Mati 1", "Мати 1"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHMATI2",
            entity_type="neighborhood",
            canonical_name="Mati 2",
            aliases=("Mati 2", "Мати 2"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHMATIAMBIG",
            entity_type="neighborhood",
            canonical_name="Mati",
            aliases=("Mati", "Мати"),
            municipality="Pristina",
            ambiguous_with=("Mati 1", "Mati 2", "Matiqan"),
            disambiguation_prompt=(
                "Ambiguous neighborhood reference 'Mati': please specify whether you mean "
                "Mati 1, Mati 2, or Matiqan (Matičane / Матичане)."
            ),
        ),
        EntityEntry(
            canonical_id="PRNBHVETERNIK",
            entity_type="neighborhood",
            canonical_name="Veternik",
            aliases=("Veternik", "Veterniku", "Veternikut", "Ветерник", "Ветернику"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHKALABRIA",
            entity_type="neighborhood",
            canonical_name="Kalabria",
            aliases=("Kalabria", "Kalabrisë", "Kalabrija", "Kalabriji", "Калабрија", "Калабрији"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHEMSHIR",
            entity_type="neighborhood",
            canonical_name="Emshir",
            aliases=("Emshir", "Emshirit", "Емшир", "Емширу"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHGERMIA",
            entity_type="neighborhood",
            canonical_name="Gërmia / Germija",
            aliases=("Gërmia", "Gërmisë", "Germia", "Germija", "Germiji", "Гермија", "Гермији"),
            municipality="Pristina",
        ),
        EntityEntry(
            canonical_id="PRNBHQENDRA",
            entity_type="neighborhood",
            canonical_name="Qendra / Centar",
            aliases=("Qendra", "Qendër", "Centar", "Centru", "Центар", "Центру", "Pristina Center"),
            municipality="Pristina",
        ),
        # Separate neighboring municipality requiring explicit scope notice.
        EntityEntry(
            canonical_id="EXTFUSHEKOSOVE",
            entity_type="neighboring_municipality",
            canonical_name="Fushë Kosovë / Kosovo Polje",
            aliases=(
                "Fushë Kosovë",
                "Fushe Kosove",
                "Fushë-Kosovë",
                "Fushe-Kosove",
                "Fushë Kosova",
                "Kosovo Polje",
                "Косово Поље",
            ),
            municipality="Fushë Kosovë / Kosovo Polje",
            scope_notice=(
                "Fushë Kosovë / Kosovo Polje is a separate neighboring municipality; "
                "Pristina municipal transit statistics apply only to stops and segments inside Pristina jurisdiction."
            ),
        ),
    ]
    return EntityGlossary(entries)


# Reported resident/evidence attribution prefixes must NEVER be rewritten as assistant directives.
_EVIDENCE_ATTRIBUTION_RE = re.compile(
    r"^(?:"
    r"(?:residents?|riders?|commuters?|citizens?|passengers?|petitioners?|respondents?|complaints?|feedback|surveys?)\s+"
    r"(?:asked|requested|reported|submitted|noted|stated|called\s+for|demanded|urged|suggested|complained)|"
    r"(?:banor\w*|qytetar\w*|udhetar\w*|ankes\w*)\s+(?:kerkuan|raportuan|parashtruan|theksuan)|"
    r"(?:gradjan\w*|stanovnic\w*|putnic\w*|korisnic\w*|zalb\w*|prituzb\w*)\s+(?:su\s+)?(?:trazil\w*|zahteval\w*|prijavil\w*|navel\w*)"
    r")\b",
    re.IGNORECASE,
)

_EN_DIRECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:re-?route|redirect|divert|cancel|scrap|abolish|remove|close|eliminate|extend|shorten|discontinue|split|merge)\s+"
        r"(?:the\s+|a\s+)?(?:bus\s+)?(?:line|route|stop|service|corridor)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:add|introduce|launch|create|open|establish|deploy|dispatch)\s+"
        r"(?:a\s+|new\s+|extra\s+|additional\s+)?(?:bus\s+)?(?:line|route|stop|buses|service)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:increase|decrease|reduce|cut|double|halve|adjust|change|modify)\s+"
        r"(?:the\s+)?(?:bus\s+)?(?:frequency|headway|schedule|route|line|timetable)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:should|must|ought\s+to|need(?:s)?\s+to|will\s+have\s+to)\s+"
        r"(?:be\s+)?(?:re-?rout\w*|redirect\w*|divert\w*|add\w*|cancel\w*|scrap\w*|abolish\w*|remov\w*|clos\w*|"
        r"increas\w*|decreas\w*|reduc\w*|cut\w*|chang\w*|modif\w*|extend\w*|shorten\w*|deploy\w*|dispatch\w*|"
        r"introduc\w*|launch\w*|open\w*|establish\w*|discontinu\w*|split\w*|merg\w*|replac\w*|adjust\w*|"
        r"run|operat\w*|depart\w*|serv\w*|stop\w*|bypass\w*|shift\w*|mov\w*|maintain\w*)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:should|must|ought\s+to|need(?:s)?\s+to)\b[^.!?]{0,60}"
        r"\b(?:every\s+\d+\s*(?:min|minute|minutes|hr|hour|hours)|headway\s+of\s+\d+|frequency\s+of\s+\d+)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:we\s+)?(?:recommend(?:s|ed|ing)?|propos(?:e|es|ed|ing)|suggest(?:s|ed|ing)?|advis(?:e|es|ed|ing))\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:the\s+)?(?:best|optimal|recommended|preferred)\s+(?:option|action|move|choice|step|course)\s+(?:is|would\s+be)\s+to\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bit\s+is\s+(?:advisable|recommended|best|preferable)\s+to\b", re.IGNORECASE),
)

# Matched against fold_for_matching() output, covering Albanian diacritics + ASCII and Serbian Cyrillic + Latin.
_SQ_FOLDED_DIRECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:ndryshoni|devijoni|ridrejtoni|zgjatni|zgjeroni|shkurtoni|anuloni|hiqni|mbyllni|shtoni|hapni|vendosni|nderprisni)\s+"
        r"(?:nje\s+)?(?:linj\w*|rrug\w*|stacion\w*|autobus\w*|orarin)\b"
    ),
    re.compile(r"\b(?:rritni|zvogeloni|ulni|ndryshoni)\s+(?:frekuenc\w*|orarin|interval\w*)\b"),
    re.compile(
        r"\b(?:duhet|lypset|nevojitet)\s+(?:te\s+)?(?:ndrysh\w*|sht\w*|anul\w*|devij\w*|rrit\w*|zvogel\w*|hiq\w*|heq\w*|"
        r"mbyll\w*|zgjat\w*|zgjer\w*|shkurt\w*|hap\w*|vendos\w*|ul\w*|pezull\w*|nderpr\w*|"
        r"qarkullo\w*|oper\w*|nise\w*|ndal\w*|sherb\w*)\b"
    ),
    re.compile(r"\b(?:rekomando\w*|propozo\w*|sugjero\w*|keshillo\w*|opsioni\s+me\s+i\s+mire|zgjidhja\s+me\s+e\s+mire)\b"),
    re.compile(r"\bdevijoni\b"),
)

_SR_FOLDED_DIRECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:promenite|ukinite|uvedite|dodajte|zatvorite|preusmerite|produzite|skratite|izmenite|obustavite)\s+"
        r"(?:novu\s+)?(?:linij\w*|stanic\w*|rut\w*|autobus\w*|red\s+voznje)\b"
    ),
    re.compile(r"\b(?:povecajte|smanjite|izmenite|promenite)\s+(?:frekvencij\w*|ucestalost\w*|interval\w*|red\s+voznje)\b"),
    re.compile(
        r"\b(?:treba|morate|mora|neophodno\s+je|potrebno\s+je)\s+(?:da\s+se\s+|da\s+|se\s+)?(?:promen\w*|izmen\w*|ukin\w*|uved\w*|"
        r"dod\w*|preusmer\w*|povec\w*|smanj\w*|produz\w*|skrat\w*|zatvor\w*|otvor\w*|uspostav\w*|obustav\w*|"
        r"saobrac\w*|vozi\w*|polaz\w*|staj\w*|opsluz\w*|ide|idu)\b"
    ),
    re.compile(r"\b(?:preporuc\w*|predlaz\w*|predloz\w*|savetuj\w*|najbolj\w*\s+opcij\w*|najbolj\w*\s+resenj\w*)\b"),
    re.compile(r"\bpreusmerite\b"),
)


def _is_quoted_or_attributed_evidence(sentence: str) -> bool:
    stripped = sentence.strip()
    if not stripped:
        return True
    if stripped.startswith((">", '"', "«", "„", "- **[")):
        return True
    if stripped.startswith("[Offline grounded mode:"):
        return True
    folded = fold_for_matching(stripped)
    return bool(_EVIDENCE_ATTRIBUTION_RE.search(folded))


def contains_operational_directive(text: str, language: str = "en") -> bool:
    """Return True if non-quoted text contains a prescriptive operational transit directive in en, sq, or sr."""
    if _is_quoted_or_attributed_evidence(text):
        return False
    if any(pat.search(text) for pat in _EN_DIRECTIVE_PATTERNS):
        return True
    folded = fold_for_matching(text)
    if language in {"sq", "any"} and any(pat.search(folded) for pat in _SQ_FOLDED_DIRECTIVE_PATTERNS):
        return True
    if language in {"sr", "any"} and any(pat.search(folded) for pat in _SR_FOLDED_DIRECTIVE_PATTERNS):
        return True
    if language not in {"en", "sq", "sr"}:
        return any(pat.search(folded) for pat in (*_SQ_FOLDED_DIRECTIVE_PATTERNS, *_SR_FOLDED_DIRECTIVE_PATTERNS))
    return False


def _neutralize_directives(text: str, *, language: str, check_localized: bool) -> str:
    replacement = PREPARATORY_REPLACEMENT.get(language, PREPARATORY_REPLACEMENT["en"])
    out_lines: list[str] = []
    replaced_any = False

    for line in text.splitlines():
        stripped_line = line.strip()
        if not stripped_line or stripped_line.startswith((">", "- **[", "[Offline grounded mode:")):
            out_lines.append(line)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", line)
        cleaned_sentences: list[str] = []
        for sent in sentences:
            hit = contains_operational_directive(sent, language="any" if check_localized else "en")
            if hit:
                replaced_any = True
                if not cleaned_sentences or cleaned_sentences[-1] != replacement:
                    cleaned_sentences.append(replacement)
            else:
                cleaned_sentences.append(sent)
        out_lines.append(" ".join(cleaned_sentences))

    if not replaced_any:
        return text
    return "\n".join(out_lines)


def enforce_preparatory_only_en(text: str, _sources: list[SourceDocument]) -> str:
    """Pass 1 validator: runs on English SSOT text BEFORE translation."""
    return _neutralize_directives(text, language="en", check_localized=False)


def enforce_preparatory_only_localized(text: str, language: str, _sources: list[SourceDocument]) -> str:
    """Pass 2 validator: runs on localized sq/sr/en output AFTER translation."""
    lang = language if language in PREPARATORY_REPLACEMENT else "en"
    return _neutralize_directives(text, language=lang, check_localized=True)


def suppress_complaint_breakdown(
    counts_by_neighborhood: dict[str, int],
    *,
    k: int = MIN_FEEDBACK_K,
) -> tuple[dict[str, int | str], int]:
    """Enforce k >= 5 primary and secondary small-count suppression on neighborhood complaint maps."""
    threshold = max(MIN_FEEDBACK_K, int(k))
    primary_suppressed = [nbh for nbh, cnt in counts_by_neighborhood.items() if 0 < int(cnt) < threshold]
    suppressed_keys = set(primary_suppressed)

    # Secondary suppression prevents recovering a lone suppressed cell by subtracting from the route total.
    if len(suppressed_keys) == 1:
        unsuppressed = sorted(
            ((int(cnt), nbh) for nbh, cnt in counts_by_neighborhood.items() if nbh not in suppressed_keys and int(cnt) >= threshold),
            key=lambda pair: (pair[0], pair[1]),
        )
        if unsuppressed:
            suppressed_keys.add(unsuppressed[0][1])

    out: dict[str, int | str] = {}
    for nbh, cnt in sorted(counts_by_neighborhood.items()):
        if nbh in suppressed_keys:
            out[nbh] = f"<{threshold} (suppressed)" if int(cnt) < threshold else "suppressed (complement protection)"
        else:
            out[nbh] = int(cnt)
    return out, len(suppressed_keys)


def _deterministic_flag_id(
    snapshot_id: str,
    _thresholds: FlagThresholdProfile,
    flag_type: FlagType,
    location_type: str,
    location_id: str,
) -> str:
    """Key flag IDs stably on (snapshot, location, flag_type) so threshold relabels keep planner dispositions."""
    canonical = json.dumps(
        {
            "engine_version": ENGINE_VERSION,
            "snapshot_id": snapshot_id,
            "flag_type": flag_type,
            "location_type": location_type,
            "location_id": location_id,
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8]
    safe_loc = re.sub(r"[^a-z0-9]+", "-", location_id.lower()).strip("-")
    return f"flg-{snapshot_id}-{safe_loc}-{flag_type}-{digest}"


def evaluate_route_review_flags(
    *,
    snapshot_id: str,
    routes: list[RouteSnapshotMetrics],
    neighborhoods: list[NeighborhoodCluster],
    thresholds: FlagThresholdProfile,
    existing_dispositions: dict[str, FlagDispositionRecord] | None = None,
) -> list[RouteReviewFlag]:
    """Deterministic Route Review Flagging Engine (existing-route flags + edge demand_mismatch)."""
    dispositions = existing_dispositions or {}
    flags: list[RouteReviewFlag] = []

    all_in_jurisdiction_stops: list[tuple[str, BusStop]] = [
        (route.route_id, stop)
        for route in routes
        for stop in route.stops
        if stop.inside_pristina_jurisdiction
    ]

    for route in sorted(routes, key=lambda r: r.route_id):
        loc_label = f"Line {route.route_id} ({route.route_name_sq} / {route.route_name_sr_latn})"
        status = route.data_status(
            max_gps_age_hours=thresholds.max_gps_age_hours,
            min_gps_coverage_pct=thresholds.min_gps_coverage_pct,
        )

        if status == "insufficient_evidence":
            fid = _deterministic_flag_id(snapshot_id, thresholds, "insufficient_evidence", "route", route.route_id)
            age_txt = "missing" if route.gps_age_hours is None else f"{route.gps_age_hours:.1f} h"
            flags.append(
                RouteReviewFlag(
                    flag_id=fid,
                    flag_type="insufficient_evidence",
                    location_type="route",
                    location_id=route.route_id,
                    location_label=loc_label,
                    snapshot_id=snapshot_id,
                    threshold_profile_version=thresholds.threshold_profile_version,
                    triggered_rule=(
                        f"GPS telemetry is stale or incomplete (age {age_txt}, coverage {route.gps_coverage_pct:.1f}%) "
                        f"against placeholder freshness limits (<= {thresholds.max_gps_age_hours:.1f} h, "
                        f">= {thresholds.min_gps_coverage_pct:.1f}% coverage). Route cannot be marked clean."
                    ),
                    metrics={
                        "gps_age_hours": route.gps_age_hours,
                        "max_gps_age_hours": thresholds.max_gps_age_hours,
                        "gps_coverage_pct": route.gps_coverage_pct,
                        "min_gps_coverage_pct": thresholds.min_gps_coverage_pct,
                        "data_status": "insufficient_evidence",
                        "complaints_30d_total": route.complaints_30d_total,
                    },
                    evidence_doc_ids=list(route.evidence_doc_ids),
                    disposition=dispositions.get(fid),
                )
            )
        else:
            variance = route.headway_variance_pct
            if variance is not None and variance >= thresholds.max_headway_variance_pct:
                fid = _deterministic_flag_id(snapshot_id, thresholds, "headway_variance", "route", route.route_id)
                flags.append(
                    RouteReviewFlag(
                        flag_id=fid,
                        flag_type="headway_variance",
                        location_type="route",
                        location_id=route.route_id,
                        location_label=loc_label,
                        snapshot_id=snapshot_id,
                        threshold_profile_version=thresholds.threshold_profile_version,
                        triggered_rule=(
                            f"Observed headway variance {variance:.1f}% (scheduled {route.scheduled_headway_min:.1f} min, "
                            f"observed {route.observed_headway_min:.1f} min) meets or exceeds placeholder threshold "
                            f"{thresholds.max_headway_variance_pct:.1f}%."
                        ),
                        metrics={
                            "scheduled_headway_min": route.scheduled_headway_min,
                            "observed_headway_min": route.observed_headway_min,
                            "headway_variance_pct": variance,
                            "threshold_max_headway_variance_pct": thresholds.max_headway_variance_pct,
                            "gps_coverage_pct": route.gps_coverage_pct,
                        },
                        evidence_doc_ids=list(route.evidence_doc_ids),
                        disposition=dispositions.get(fid),
                    )
                )

            if route.mean_peak_delay_min is not None and route.mean_peak_delay_min >= thresholds.max_peak_delay_min:
                fid = _deterministic_flag_id(snapshot_id, thresholds, "peak_delay", "route", route.route_id)
                flags.append(
                    RouteReviewFlag(
                        flag_id=fid,
                        flag_type="peak_delay",
                        location_type="route",
                        location_id=route.route_id,
                        location_label=loc_label,
                        snapshot_id=snapshot_id,
                        threshold_profile_version=thresholds.threshold_profile_version,
                        triggered_rule=(
                            f"Mean peak delay {route.mean_peak_delay_min:.1f} min meets or exceeds placeholder "
                            f"threshold {thresholds.max_peak_delay_min:.1f} min."
                        ),
                        metrics={
                            "mean_peak_delay_min": route.mean_peak_delay_min,
                            "threshold_max_peak_delay_min": thresholds.max_peak_delay_min,
                            "gps_age_hours": route.gps_age_hours,
                            "gps_coverage_pct": route.gps_coverage_pct,
                        },
                        evidence_doc_ids=list(route.evidence_doc_ids),
                        disposition=dispositions.get(fid),
                    )
                )

        if route.complaints_30d_total >= thresholds.min_route_complaints_30d:
            fid = _deterministic_flag_id(snapshot_id, thresholds, "complaint_surge", "route", route.route_id)
            suppressed_map, suppressed_cells = suppress_complaint_breakdown(route.complaints_by_neighborhood)
            flags.append(
                RouteReviewFlag(
                    flag_id=fid,
                    flag_type="complaint_surge",
                    location_type="route",
                    location_id=route.route_id,
                    location_label=loc_label,
                    snapshot_id=snapshot_id,
                    threshold_profile_version=thresholds.threshold_profile_version,
                    triggered_rule=(
                        f"30-day resident complaints ({route.complaints_30d_total}) meet or exceed placeholder "
                        f"threshold ({thresholds.min_route_complaints_30d})."
                    ),
                    metrics={
                        "complaints_30d_total": route.complaints_30d_total,
                        "threshold_min_route_complaints_30d": thresholds.min_route_complaints_30d,
                        "suppression_k": MIN_FEEDBACK_K,
                        "suppressed_neighborhood_cells": suppressed_cells,
                        "complaints_by_neighborhood": suppressed_map,
                    },
                    evidence_doc_ids=list(route.evidence_doc_ids),
                    disposition=dispositions.get(fid),
                )
            )

    # Coverage-gap flag family (demand_mismatch): underserved edge neighborhoods with high complaints and no stop within walking catchment.
    for nbh in sorted(neighborhoods, key=lambda n: n.neighborhood_id):
        if not nbh.inside_pristina_jurisdiction:
            continue
        if not all_in_jurisdiction_stops:
            continue
        nearest_dist_m = float("inf")
        nearest_stop: BusStop | None = None
        nearest_route_id = ""
        for rid, stop in all_in_jurisdiction_stops:
            dist = haversine_m(nbh.lon, nbh.lat, stop.lon, stop.lat)
            if dist < nearest_dist_m:
                nearest_dist_m = dist
                nearest_stop = stop
                nearest_route_id = rid

        rounded_dist = round(nearest_dist_m, 1)
        if rounded_dist > thresholds.catchment_walk_radius_m and nbh.complaints_30d >= thresholds.min_edge_complaints_30d:
            fid = _deterministic_flag_id(snapshot_id, thresholds, "demand_mismatch", "neighborhood", nbh.neighborhood_id)
            loc_label = f"{nbh.name_sq} / {nbh.name_sr_latn} ({nbh.name_sr_cyrl})"
            suppressed = nbh.complaints_30d < MIN_FEEDBACK_K
            complaint_display: int | str = f"<{MIN_FEEDBACK_K} (suppressed)" if suppressed else nbh.complaints_30d
            flags.append(
                RouteReviewFlag(
                    flag_id=fid,
                    flag_type="demand_mismatch",
                    location_type="neighborhood",
                    location_id=nbh.neighborhood_id,
                    location_label=loc_label,
                    snapshot_id=snapshot_id,
                    threshold_profile_version=thresholds.threshold_profile_version,
                    triggered_rule=(
                        f"Edge neighborhood cluster recorded {complaint_display} access complaints in 30 days "
                        f"(>= placeholder {thresholds.min_edge_complaints_30d}) and nearest Pristina bus stop is "
                        f"{rounded_dist:.1f} m away (> placeholder {thresholds.catchment_walk_radius_m:.1f} m walking catchment)."
                    ),
                    metrics={
                        "complaints_30d": complaint_display,
                        "suppressed_under_k": suppressed,
                        "suppression_k": MIN_FEEDBACK_K,
                        "threshold_min_edge_complaints_30d": thresholds.min_edge_complaints_30d,
                        "nearest_stop_distance_m": rounded_dist,
                        "catchment_walk_radius_m": thresholds.catchment_walk_radius_m,
                        "nearest_stop_id": nearest_stop.stop_id if nearest_stop else None,
                        "nearest_stop_name": nearest_stop.name_sq if nearest_stop else None,
                        "nearest_route_id": nearest_route_id,
                        "centroid_lon": nbh.lon,
                        "centroid_lat": nbh.lat,
                    },
                    evidence_doc_ids=list(nbh.evidence_doc_ids),
                    disposition=dispositions.get(fid),
                )
            )

    flags.sort(key=lambda f: (f.location_type, f.location_id, f.flag_type))
    return flags


def build_feedback_dashboard(
    raw_cells: list[FeedbackRawCell],
    social_sentiment: list[SocialSentimentItem],
    *,
    min_cell_count: int = MIN_FEEDBACK_K,
) -> dict[str, Any]:
    """Aggregate resident complaint themes with mandatory k >= 5 small-count suppression."""
    k = max(MIN_FEEDBACK_K, int(min_cell_count))
    cells: list[dict[str, Any]] = []
    suppressed_count = 0

    for cell in raw_cells:
        if 0 < cell.raw_count < k:
            suppressed_count += 1
            cells.append(
                {
                    "neighborhood_id": cell.neighborhood_id,
                    "neighborhood_label": cell.neighborhood_label,
                    "theme_id": cell.theme_id,
                    "theme_label_en": cell.theme_label_en,
                    "theme_label_sq": cell.theme_label_sq,
                    "theme_label_sr": cell.theme_label_sr,
                    "count": None,
                    "suppressed": True,
                    "display_value": f"<{k} (suppressed)",
                }
            )
        else:
            cells.append(
                {
                    "neighborhood_id": cell.neighborhood_id,
                    "neighborhood_label": cell.neighborhood_label,
                    "theme_id": cell.theme_id,
                    "theme_label_en": cell.theme_label_en,
                    "theme_label_sq": cell.theme_label_sq,
                    "theme_label_sr": cell.theme_label_sr,
                    "count": cell.raw_count,
                    "suppressed": False,
                    "display_value": str(cell.raw_count),
                }
            )

    return {
        "city_id": "pristina",
        "optional_feature": True,
        "synthetic_fixture": True,
        "suppression_k": k,
        "suppressed_cell_count": suppressed_count,
        "underreporting_caveat": UNDERREPORTING_CAVEAT,
        "cells": cells,
        "social_media_sentiment": {
            "data_origin": "synthetic_demo_only_requires_municipal_export_and_dpia",
            "requires_dpia": True,
            "scraping_enabled": False,
            "caveat": (
                "Synthetic demonstration records only. Live municipal deployment requires an approved "
                "municipal data export agreement and completed Data Protection Impact Assessment (DPIA)."
            ),
            "items": [item.model_dump() for item in social_sentiment],
        },
        "preparatory_notice": PREPARATORY_NOTICE,
        "footnote": UNSCR_1244_FOOTNOTE,
    }


def render_flag_brief_markdown(
    *,
    flag: RouteReviewFlag,
    evidence_docs: list[dict[str, Any]],
    audit_history: list[FlagDispositionRecord],
) -> str:
    lines: list[str] = [
        "# Pristina, Kosovo¹ Route Review Evidence Brief",
        "",
        f"> **{PREPARATORY_NOTICE}**",
        "",
        f"> *{SYNTHETIC_FIXTURE_NOTICE}*",
        "",
        "## Flag Metadata",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Flag ID | `{flag.flag_id}` |",
        f"| Flag Type | `{flag.flag_type}` |",
        f"| Scope | `{flag.location_type}`: {flag.location_label} (`{flag.location_id}`) |",
        f"| Snapshot ID | `{flag.snapshot_id}` |",
        f"| Threshold Profile | `{flag.threshold_profile_version}` (`{flag.threshold_profile_status}`) |",
        f"| Engine Version | `{flag.engine_version}` |",
        "",
        "## Triggered Criterion",
        "",
        flag.triggered_rule,
        "",
        "## Frozen Deterministic Metrics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
    ]
    for key, value in flag.metrics.items():
        val_str = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
        lines.append(f"| `{key}` | `{val_str}` |")

    lines.extend(
        [
            "",
            "## Equity and Data Caveat",
            "",
            flag.underreporting_caveat,
            "",
            "## Linked Municipal Evidence Citations",
            "",
        ]
    )
    if not evidence_docs:
        lines.append("- No linked chunks found in current index.")
    else:
        for doc in evidence_docs:
            snippet = " ".join(str(doc.get("snippet", "")).split())
            if len(snippet) > 320:
                snippet = snippet[:317].rsplit(" ", 1)[0] + "..."
            lines.append(
                f"- **{doc['document_name']}** (`{doc['document_id']}`, locator `{doc.get('locator', 'sec-1')}`, "
                f"original `{doc.get('original_language', 'en')}`): {snippet}"
            )

    lines.extend(["", "## Human Planner Disposition Trail (Append-Only)", ""])
    if not audit_history:
        lines.append("- Pending Mobility Planner review. No disposition recorded.")
    else:
        for rec in audit_history:
            lines.append(
                f"- `{rec.recorded_at}` | **{rec.status}** by `{rec.actor_name}` (`{rec.actor_sub}`) — {rec.note}"
            )

    lines.extend(["", "---", "", UNSCR_1244_FOOTNOTE, ""])
    return "\n".join(lines)


_FONTS_REGISTERED = False


def _ensure_roboto_fonts() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    fonts_dir = Path(genie_overlay.__file__).resolve().parent / "data" / "fonts"
    reg_path = fonts_dir / "Roboto-Regular.ttf"
    bold_path = fonts_dir / "Roboto-Bold.ttf"
    if not reg_path.exists() or not bold_path.exists():
        raise FileNotFoundError(f"Bundled Apache-2.0 Roboto TTF fonts missing in {fonts_dir}")
    pdfmetrics.registerFont(TTFont("Roboto", str(reg_path)))
    pdfmetrics.registerFont(TTFont("Roboto-Bold", str(bold_path)))
    pdfmetrics.registerFontFamily(
        "Roboto",
        normal="Roboto",
        bold="Roboto-Bold",
        italic="Roboto",
        boldItalic="Roboto-Bold",
    )
    _FONTS_REGISTERED = True


def render_flag_brief_pdf(
    *,
    flag: RouteReviewFlag,
    evidence_docs: list[dict[str, Any]],
    audit_history: list[FlagDispositionRecord],
) -> bytes:
    """Generate a real PDF Route Review Evidence Brief with Apache-2.0 Roboto supporting Albanian & Serbian Cyrillic."""
    _ensure_roboto_fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Pristina Route Review Brief - {flag.flag_id}",
        author="GENIE.AI Pristina Mobility Evidence Assistant",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PristinaTitle",
        parent=styles["Heading1"],
        fontName="Roboto-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0b4f8c"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "PristinaH2",
        parent=styles["Heading2"],
        fontName="Roboto-Bold",
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#111827"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "PristinaBody",
        parent=styles["BodyText"],
        fontName="Roboto",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#111827"),
    )
    warn_style = ParagraphStyle(
        "PristinaWarn",
        parent=body_style,
        fontName="Roboto-Bold",
        fontSize=9.0,
        leading=12.5,
        backColor=colors.HexColor("#fef7e0"),
        borderColor=colors.HexColor("#d9a326"),
        borderWidth=0.75,
        borderPadding=6,
        textColor=colors.HexColor("#6b4000"),
    )
    foot_style = ParagraphStyle(
        "PristinaFoot",
        parent=body_style,
        fontName="Roboto",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#4b5563"),
    )

    story: list[Any] = [
        Paragraph(
            xml_escape("Pristina, Kosovo¹ / Приштина, Косово¹ — Route Review Evidence Brief"),
            title_style,
        ),
        Paragraph(xml_escape(PREPARATORY_NOTICE), warn_style),
        Spacer(1, 5),
        Paragraph(xml_escape(SYNTHETIC_FIXTURE_NOTICE), foot_style),
        Spacer(1, 8),
        Paragraph("Flag Metadata", h2_style),
    ]

    meta_rows = [
        [Paragraph("<b>Field</b>", body_style), Paragraph("<b>Value</b>", body_style)],
        [Paragraph("Flag ID", body_style), Paragraph(xml_escape(flag.flag_id), body_style)],
        [Paragraph("Flag Type", body_style), Paragraph(xml_escape(flag.flag_type), body_style)],
        [
            Paragraph("Scope", body_style),
            Paragraph(xml_escape(f"{flag.location_type}: {flag.location_label} ({flag.location_id})"), body_style),
        ],
        [Paragraph("Snapshot ID", body_style), Paragraph(xml_escape(flag.snapshot_id), body_style)],
        [
            Paragraph("Threshold Profile", body_style),
            Paragraph(
                xml_escape(f"{flag.threshold_profile_version} ({flag.threshold_profile_status})"),
                body_style,
            ),
        ],
        [Paragraph("Engine Version", body_style), Paragraph(xml_escape(flag.engine_version), body_style)],
    ]
    meta_table = Table(meta_rows, colWidths=[45 * mm, 130 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f6")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)

    story.append(Paragraph("Triggered Review Criterion", h2_style))
    story.append(Paragraph(xml_escape(flag.triggered_rule), body_style))

    story.append(Paragraph("Frozen Deterministic Metrics", h2_style))
    metric_rows = [[Paragraph("<b>Metric</b>", body_style), Paragraph("<b>Value</b>", body_style)]]
    for key, value in flag.metrics.items():
        val_str = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
        metric_rows.append([Paragraph(xml_escape(key), body_style), Paragraph(xml_escape(val_str), body_style)])
    metric_table = Table(metric_rows, colWidths=[65 * mm, 110 * mm])
    metric_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f6")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(metric_table)

    story.append(Paragraph("Equity and Underreporting Caveat", h2_style))
    story.append(Paragraph(xml_escape(flag.underreporting_caveat), body_style))

    story.append(Paragraph("Linked Municipal Evidence Citations", h2_style))
    if not evidence_docs:
        story.append(Paragraph("No linked source documents in index.", body_style))
    else:
        for ev in evidence_docs:
            snippet = " ".join(str(ev.get("snippet", "")).split())
            if len(snippet) > 300:
                snippet = snippet[:297].rsplit(" ", 1)[0] + "..."
            entry_text = (
                f"• {ev['document_name']} [{ev['document_id']} / {ev.get('locator', 'sec-1')} / "
                f"{ev.get('original_language', 'en')}]: {snippet}"
            )
            story.append(Paragraph(xml_escape(entry_text), body_style))
            story.append(Spacer(1, 3))

    story.append(Paragraph("Human Planner Disposition Trail (Append-Only)", h2_style))
    if not audit_history:
        story.append(Paragraph("Pending Mobility Planner review. No disposition recorded yet.", body_style))
    else:
        for rec in audit_history:
            rec_line = f"• {rec.recorded_at} | {rec.status} | {rec.actor_name} ({rec.actor_sub}) — {rec.note}"
            story.append(Paragraph(xml_escape(rec_line), body_style))
            story.append(Spacer(1, 2))

    story.append(Spacer(1, 10))
    story.append(Paragraph(xml_escape(UNSCR_1244_FOOTNOTE), foot_style))

    doc.build(story)
    return buf.getvalue()
