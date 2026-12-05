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
from genie_overlay.local_copy import is_language_note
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
    "coverage_concern_demand_unknown",
]
BriefLanguage = Literal["en", "sq", "sr"]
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
    expected_revision_id: str = Field(..., min_length=1, max_length=64)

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
    revision_id: str = ""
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
    revision_id: str = ""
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
    disposition_history: list[FlagDispositionRecord] = Field(default_factory=list)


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
            disambiguation_prompt_i18n=(
                ("sq", "Referencë e paqartë për lagjen 'Mati': specifikoni nëse keni parasysh Mati 1, Mati 2 apo Matiqan."),
                ("sr", "Двосмислена референца на насеље „Мати“: наведите да ли мислите на Мати 1, Мати 2 или Матичане."),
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
            scope_notice_i18n=(
                (
                    "sq",
                    "Fushë Kosova është komunë fqinje e veçantë; statistikat e transportit komunal të Prishtinës "
                    "vlejnë vetëm për stacionet dhe segmentet brenda juridiksionit të Prishtinës.",
                ),
                (
                    "sr",
                    "Косово Поље је засебна суседна општина; статистика градског превоза Приштине важи само за "
                    "стајалишта и деонице унутар надлежности Приштине.",
                ),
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
        r"\b(?:re-?route|redirect|divert|cancel|scrap|abolish|remove|close|eliminate|extend|shorten|discontinue|split|merge|withdraw|suspend|halt)\s+"
        r"(?:the\s+|a\s+|an\s+)?(?:bus\s+)?(?:line|route|stop|service|corridor)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:add|introduce|launch|create|open|establish|deploy|dispatch|assign|allocate|put)\s+"
        r"(?:a\s+|an\s+|new\s+|extra\s+|additional\s+|more\s+|fewer\s+|\d+\s+|(?:one|two|three|four|five|six|several)\s+)?"
        r"(?:extra\s+|additional\s+|more\s+|new\s+|peak\s+|off-peak\s+|morning\s+|evening\s+)*(?:bus\s+)?(?:line|route|stop|bus|buses|vehicle|vehicles|service|departures?|trips?|runs?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:increase|decrease|reduce|cut|double|halve|adjust|change|modify|boost|expand|trim)\s+"
        r"(?:the\s+)?(?:bus\s+)?(?:frequency|headway|schedule|route|line|timetable|service|fleet|capacity)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:run|operate|schedule)\s+(?:bus\s+)?(?:line|route)\s+[a-z0-9]+\s+every\s+\d+\s*(?:min|minute|minutes|hr|hour|hours)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bconsider\s+(?:re-?rout\w*|redirect\w*|divert\w*|add\w*|cancel\w*|withdraw\w*|remov\w*|clos\w*|"
        r"extend\w*|shorten\w*|chang\w*|modif\w*|increas\w*|decreas\w*|reduc\w*|running|operating|deploying|dispatching)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:should|must|ought\s+to|need(?:s)?\s+to|ha(?:s|ve)\s+to|will\s+have\s+to|is\s+to|are\s+to)\s+"
        r"(?:be\s+)?(?:re-?rout\w*|redirect\w*|divert\w*|add\w*|cancel\w*|scrap\w*|abolish\w*|remov\w*|clos\w*|"
        r"increas\w*|decreas\w*|reduc\w*|cut\w*|chang\w*|modif\w*|extend\w*|shorten\w*|deploy\w*|dispatch\w*|"
        r"introduc\w*|launch\w*|open\w*|establish\w*|discontinu\w*|split\w*|merg\w*|replac\w*|adjust\w*|withdraw\w*|suspend\w*|"
        r"run|operat\w*|depart\w*|serv\w*|stop\w*|bypass\w*|shift\w*|mov\w*|maintain\w*|eliminat\w*)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:should|must|ought\s+to|need(?:s)?\s+to|ha(?:s|ve)\s+to)\b[^.!?]{0,60}"
        r"\b(?:every\s+\d+\s*(?:min|minute|minutes|hr|hour|hours)|headway\s+of\s+\d+|frequency\s+of\s+\d+)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:we\s+|i\s+|the\s+assistant\s+|planners?\s+should\s+)?(?:recommend(?:s|ed|ing)?|propos(?:e|es|ed|ing)|advis(?:e|es|ed|ing))\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?<!\bdata\s)(?<!\bgps\s)(?<!\bevidence\s)(?<!\btelemetry\s)(?<!\bmetrics\s)(?<!\brecords\s)(?<!\bobservations\s)"
        r"\bsuggest(?:s|ed|ing)?\s+(?:re-?rout\w*|add\w*|cancel\w*|increas\w*|decreas\w*|chang\w*|extend\w*|shorten\w*|"
        r"clos\w*|mov\w*|shift\w*|run\w*|operat\w*|deploy\w*|dispatch\w*|that\s+(?:the\s+)?(?:city|municipality|line|route|operator|trafiku))\b",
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
        r"\b(?:ndryshoni|ndrysho|devijoni|devijo|ridrejtoni|ridrejto|zgjatni|zgjat|zgjeroni|zgjero|shkurtoni|shkurto|"
        r"anuloni|anulo|hiqni|hiq|mbyllni|mbyll|shtoni|shto|hapni|hap|vendosni|vendos|nderprisni|nderprit)\s+"
        r"(?:nje\s+|\d+\s+|dy\s+|tre\s+|me\s+shume\s+)?(?:linj\w*|rrug\w*|stacion\w*|autobus\w*|orarin)\b"
    ),
    re.compile(r"\b(?:rritni|rrit|zvogeloni|zvogelo|ulni|ul|ndryshoni|ndrysho)\s+(?:frekuenc\w*|orarin|interval\w*)\b"),
    re.compile(
        r"\b(?:duhet|lypset|nevojitet|do\s+te\s+duhej)\s+(?:te\s+)?(?:ndrysh\w*|sht\w*|anul\w*|devij\w*|rrit\w*|zvogel\w*|hiq\w*|heq\w*|"
        r"mbyll\w*|zgjat\w*|zgjer\w*|shkurt\w*|hap\w*|vendos\w*|ul\w*|pezull\w*|nderpr\w*|"
        r"qarkullo\w*|oper\w*|nise\w*|ndal\w*|sherb\w*)\b"
    ),
    re.compile(r"\b(?:rekomando\w*|propozo\w*|sugjero\w*|keshillo\w*|opsioni\s+me\s+i\s+mire|zgjidhja\s+me\s+e\s+mire)\b"),
    re.compile(r"\b(?:devijoni|devijo)\b"),
)

_SR_FOLDED_DIRECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:promenite|promeni|ukinite|ukini|uvedite|uvedi|dodajte|dodaj|zatvorite|zatvori|"
        r"preusmerite|preusmeri|produzite|produzi|skratite|skrati|izmenite|izmeni|obustavite|obustavi)\s+"
        r"(?:novu\s+|\d+\s+|dva\s+|tri\s+|vise\s+)?(?:linij\w*|stanic\w*|rut\w*|autobus\w*|red\s+voznje)\b"
    ),
    re.compile(r"\b(?:povecajte|povecaj|smanjite|smanji|izmenite|izmeni|promenite|promeni)\s+(?:frekvencij\w*|ucestalost\w*|interval\w*|red\s+voznje)\b"),
    re.compile(
        r"\b(?:treba(?:lo\s+bi)?|morate|mora(?:lo\s+bi)?|neophodno\s+je|potrebno\s+je|bilo\s+bi\s+dobro)\s+(?:da\s+se\s+|da\s+|se\s+)?(?:promen\w*|izmen\w*|ukin\w*|uved\w*|uves\w*|"
        r"dod\w*|preusmer\w*|povec\w*|smanj\w*|produz\w*|skrat\w*|zatvor\w*|otvor\w*|uspostav\w*|obustav\w*|"
        r"saobrac\w*|vozi\w*|polaz\w*|staj\w*|opsluz\w*|ide|idu)\b"
    ),
    re.compile(r"\b(?:preporuc\w*|predlaz\w*|predloz\w*|savetuj\w*|najbolj\w*\s+opcij\w*|najbolj\w*\s+resenj\w*)\b"),
    re.compile(r"\b(?:preusmerite|preusmeri)\b"),
)

_CONSEQUENT_CLAUSE_SPLIT_RE = re.compile(
    r"(?:,\s*(?:so|therefore|thus|hence|consequently|prandaj|kështu\s+që|keshtu\s+qe|па|тако\s+да|zato|stoga)\s+|;\s*)",
    re.IGNORECASE,
)


_OFFLINE_CITATION_BULLET_RE = re.compile(
    r"^- \*\*\[[A-Za-z0-9._ -]+\]\*\* \([^)]+\):"
)


def _is_quoted_or_attributed_evidence(sentence: str) -> bool:
    stripped = sentence.strip()
    if not stripped:
        return True
    # Only blockquotes and verified offline citation bullets bypass directive filtering;
    # arbitrary quoted strings are still inspected so directives cannot hide behind quotation marks.
    if stripped.startswith(">"):
        return True
    if _OFFLINE_CITATION_BULLET_RE.match(stripped):
        return True
    if is_language_note(stripped):
        return True
    folded = fold_for_matching(stripped)
    return bool(_EVIDENCE_ATTRIBUTION_RE.search(folded))


def _matches_directive_patterns(text: str, language: str = "en") -> bool:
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


def _is_verified_evidence_line(stripped_line: str, sources: list[SourceDocument]) -> bool:
    """Only exempt a citation bullet or blockquote when backed by a real retrieved SourceDocument."""
    if not sources:
        return False
    source_names = {s.document_name.strip().lower() for s in sources if s.document_name}
    source_texts = [s.context_text for s in sources if getattr(s, "context_text", None)]
    m_bullet = _OFFLINE_CITATION_BULLET_RE.match(stripped_line)
    if m_bullet:
        rest = stripped_line[m_bullet.end() :].strip()
        head, sep, body = rest.partition("**:")
        if not sep:
            return False
        head_clean = re.sub(r"\s*\([^)]*\)\s*$", "", head).strip().lower()
        if head_clean not in source_names:
            return False
        body_clean = body.strip()
        if source_texts and body_clean:
            return any(body_clean[:80].lower() in st.lower() for st in source_texts)
        return not _matches_directive_patterns(body_clean, "any")
    if stripped_line.startswith(">"):
        quoted = stripped_line.lstrip("> ").strip()
        if quoted and source_texts:
            return any(quoted[:80].lower() in st.lower() for st in source_texts)
    return False


def contains_operational_directive(text: str, language: str = "en") -> bool:
    """Return True if non-quoted text contains a prescriptive operational transit directive in en, sq, or sr."""
    stripped = text.strip()
    if not stripped or is_language_note(stripped):
        return False
    # Strip blockquote prefix so unverified `> Line 4 should be cancelled.` is inspected like any other sentence.
    inspected = stripped.lstrip("> ").strip() if stripped.startswith(">") else stripped
    # If a sentence begins with resident-feedback attribution, still inspect any consequent tail clause
    # (e.g. "Residents requested more buses, so add 2 extra departures on Line 3.").
    if _EVIDENCE_ATTRIBUTION_RE.search(fold_for_matching(inspected)):
        parts = _CONSEQUENT_CLAUSE_SPLIT_RE.split(inspected)
        if len(parts) <= 1:
            return False
        return any(_matches_directive_patterns(tail, language) for tail in parts[1:])
    return _matches_directive_patterns(inspected, language)


def _neutralize_directives(
    text: str,
    *,
    language: str,
    check_localized: bool,
    sources: list[SourceDocument],
) -> str:
    replacement = PREPARATORY_REPLACEMENT.get(language, PREPARATORY_REPLACEMENT["en"])
    out_lines: list[str] = []
    replaced_any = False

    for line in text.splitlines():
        stripped_line = line.strip()
        if not stripped_line or is_language_note(stripped_line) or _is_verified_evidence_line(stripped_line, sources):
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


def enforce_preparatory_only_en(text: str, sources: list[SourceDocument]) -> str:
    """Pass 1 validator: runs on English SSOT text BEFORE translation."""
    return _neutralize_directives(text, language="en", check_localized=False, sources=sources)


def enforce_preparatory_only_localized(text: str, language: str, sources: list[SourceDocument]) -> str:
    """Pass 2 validator: runs on localized sq/sr/en output AFTER translation."""
    lang = language if language in PREPARATORY_REPLACEMENT else "en"
    return _neutralize_directives(text, language=lang, check_localized=True, sources=sources)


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
                        "complaints_30d_total": (
                            f"<{MIN_FEEDBACK_K} (suppressed)"
                            if route.complaints_30d_total < MIN_FEEDBACK_K
                            else route.complaints_30d_total
                        ),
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

        effective_route_min = max(MIN_FEEDBACK_K, thresholds.min_route_complaints_30d)
        if route.complaints_30d_total >= effective_route_min:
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
                        f"threshold ({effective_route_min})."
                    ),
                    metrics={
                        "complaints_30d_total": route.complaints_30d_total,
                        "threshold_min_route_complaints_30d": effective_route_min,
                        "suppression_k": MIN_FEEDBACK_K,
                        "suppressed_neighborhood_cells": suppressed_cells,
                        "complaints_by_neighborhood": suppressed_map,
                    },
                    evidence_doc_ids=list(route.evidence_doc_ids),
                    disposition=dispositions.get(fid),
                )
            )

    # Coverage-gap flag family: enforce k >= 5 disclosure floor across evaluation AND preview.
    effective_edge_min = max(MIN_FEEDBACK_K, thresholds.min_edge_complaints_30d)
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
        if rounded_dist > thresholds.catchment_walk_radius_m:
            suppressed = nbh.complaints_30d < MIN_FEEDBACK_K
            complaint_display: int | str = f"<{MIN_FEEDBACK_K} (suppressed)" if suppressed else nbh.complaints_30d
            loc_label = f"{nbh.name_sq} / {nbh.name_sr_latn} ({nbh.name_sr_cyrl})"
            # Never branch into demand_mismatch when count is below k=5 disclosure floor.
            if not suppressed and nbh.complaints_30d >= effective_edge_min:
                fid = _deterministic_flag_id(snapshot_id, thresholds, "demand_mismatch", "neighborhood", nbh.neighborhood_id)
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
                            f"(>= placeholder {effective_edge_min}) and nearest Pristina bus stop is "
                            f"{rounded_dist:.1f} m away (> placeholder {thresholds.catchment_walk_radius_m:.1f} m straight-line catchment)."
                        ),
                        metrics={
                            "complaints_30d": complaint_display,
                            "suppressed_under_k": suppressed,
                            "suppression_k": MIN_FEEDBACK_K,
                            "threshold_min_edge_complaints_30d": effective_edge_min,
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
            else:
                fid = _deterministic_flag_id(
                    snapshot_id, thresholds, "coverage_concern_demand_unknown", "neighborhood", nbh.neighborhood_id
                )
                flags.append(
                    RouteReviewFlag(
                        flag_id=fid,
                        flag_type="coverage_concern_demand_unknown",
                        location_type="neighborhood",
                        location_id=nbh.neighborhood_id,
                        location_label=loc_label,
                        snapshot_id=snapshot_id,
                        threshold_profile_version=thresholds.threshold_profile_version,
                        triggered_rule=(
                            f"Nearest Pristina bus stop is {rounded_dist:.1f} m away (> placeholder "
                            f"{thresholds.catchment_walk_radius_m:.1f} m straight-line catchment). Digital complaints "
                            f"({complaint_display}) are below placeholder volume threshold ({effective_edge_min}); "
                            "low digital complaint volume never confirms adequate transit coverage."
                        ),
                        metrics={
                            "complaints_30d": complaint_display,
                            "suppressed_under_k": suppressed,
                            "suppression_k": MIN_FEEDBACK_K,
                            "threshold_min_edge_complaints_30d": effective_edge_min,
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

    stamped: list[RouteReviewFlag] = []
    for f in flags:
        rev_payload = json.dumps(
            {
                "flag_id": f.flag_id,
                "threshold_profile_version": f.threshold_profile_version,
                "triggered_rule": f.triggered_rule,
                "metrics": f.metrics,
                "evidence_doc_ids": f.evidence_doc_ids,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        rev_id = f"rev-{hashlib.sha256(rev_payload.encode('utf-8')).hexdigest()[:12]}"
        stamped.append(f.model_copy(update={"revision_id": rev_id}))

    stamped.sort(key=lambda f: (f.location_type, f.location_id, f.flag_type))
    return stamped


def diff_snapshots(
    *,
    from_snapshot_id: str,
    to_snapshot_id: str,
    from_routes: list[RouteSnapshotMetrics],
    to_routes: list[RouteSnapshotMetrics],
    neighborhoods: list[NeighborhoodCluster],
    thresholds: FlagThresholdProfile | None = None,
) -> dict[str, Any]:
    """Deterministic period-over-period route telemetry and flag delta between two snapshots."""
    prof = thresholds or FlagThresholdProfile()
    from_by_id = {r.route_id: r for r in from_routes}
    to_by_id = {r.route_id: r for r in to_routes}
    route_deltas: list[dict[str, Any]] = []
    for rid in sorted(set(from_by_id) | set(to_by_id)):
        r0 = from_by_id.get(rid)
        r1 = to_by_id.get(rid)
        v0 = r0.headway_variance_pct if r0 else None
        v1 = r1.headway_variance_pct if r1 else None
        d0 = r0.mean_peak_delay_min if r0 else None
        d1 = r1.mean_peak_delay_min if r1 else None
        c0 = r0.complaints_30d_total if r0 else 0
        c1 = r1.complaints_30d_total if r1 else 0
        c0_sup = c0 < MIN_FEEDBACK_K
        c1_sup = c1 < MIN_FEEDBACK_K
        c0_disp: int | str = f"<{MIN_FEEDBACK_K} (suppressed)" if c0_sup else c0
        c1_disp: int | str = f"<{MIN_FEEDBACK_K} (suppressed)" if c1_sup else c1
        delta_c: int | None = None if (c0_sup or c1_sup) else (c1 - c0)
        route_deltas.append(
            {
                "route_id": rid,
                "from_data_status": r0.data_status() if r0 else "missing",
                "to_data_status": r1.data_status() if r1 else "missing",
                "from_headway_variance_pct": v0,
                "to_headway_variance_pct": v1,
                "delta_headway_variance_pct": round(v1 - v0, 1) if (v0 is not None and v1 is not None) else None,
                "from_peak_delay_min": d0,
                "to_peak_delay_min": d1,
                "delta_peak_delay_min": round(d1 - d0, 1) if (d0 is not None and d1 is not None) else None,
                "from_complaints_30d": c0_disp,
                "to_complaints_30d": c1_disp,
                "delta_complaints_30d": delta_c,
                "complaints_suppressed": c0_sup or c1_sup,
                "suppression_k": MIN_FEEDBACK_K,
            }
        )

    f0 = evaluate_route_review_flags(
        snapshot_id=from_snapshot_id, routes=from_routes, neighborhoods=neighborhoods, thresholds=prof
    )
    f1 = evaluate_route_review_flags(
        snapshot_id=to_snapshot_id, routes=to_routes, neighborhoods=neighborhoods, thresholds=prof
    )
    keys0 = {(f.location_type, f.location_id, f.flag_type) for f in f0}
    keys1 = {(f.location_type, f.location_id, f.flag_type) for f in f1}

    return {
        "city_id": "pristina",
        "from_snapshot_id": from_snapshot_id,
        "to_snapshot_id": to_snapshot_id,
        "route_deltas": route_deltas,
        "newly_triggered_flags": [
            {"location_type": lt, "location_id": lid, "flag_type": ft}
            for (lt, lid, ft) in sorted(keys1 - keys0)
        ],
        "resolved_flags": [
            {"location_type": lt, "location_id": lid, "flag_type": ft}
            for (lt, lid, ft) in sorted(keys0 - keys1)
        ],
        "persisting_flag_count": len(keys0 & keys1),
        "preparatory_notice": PREPARATORY_NOTICE,
        "footnote": UNSCR_1244_FOOTNOTE,
    }


def build_feedback_dashboard(
    raw_cells: list[FeedbackRawCell],
    social_sentiment: list[SocialSentimentItem],
    *,
    min_cell_count: int = MIN_FEEDBACK_K,
) -> dict[str, Any]:
    """Aggregate resident complaint themes with mandatory k >= 5 primary AND row/column secondary suppression."""
    k = max(MIN_FEEDBACK_K, int(min_cell_count))
    primary_indices = {idx for idx, cell in enumerate(raw_cells) if 0 < cell.raw_count < k}
    suppressed_indices = set(primary_indices)

    # Secondary suppression by neighborhood row and by theme column prevents recovery via subtraction.
    for group_key in ("neighborhood_id", "theme_id"):
        groups: dict[str, list[int]] = {}
        for idx, cell in enumerate(raw_cells):
            groups.setdefault(getattr(cell, group_key), []).append(idx)
        for member_indices in groups.values():
            sup_in_group = [i for i in member_indices if i in suppressed_indices]
            if len(sup_in_group) == 1:
                candidates = sorted(
                    (raw_cells[i].raw_count, raw_cells[i].neighborhood_id, raw_cells[i].theme_id, i)
                    for i in member_indices
                    if i not in suppressed_indices and raw_cells[i].raw_count >= k
                )
                if candidates:
                    suppressed_indices.add(candidates[0][3])

    cells: list[dict[str, Any]] = []
    secondary_count = 0
    for idx, cell in enumerate(raw_cells):
        if idx in primary_indices:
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
                    "suppression_reason": "primary_below_k",
                    "display_value": f"<{k} (suppressed)",
                }
            )
        elif idx in suppressed_indices:
            secondary_count += 1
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
                    "suppression_reason": "secondary_complement",
                    "display_value": "suppressed (complement protection)",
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
                    "suppression_reason": None,
                    "display_value": str(cell.raw_count),
                }
            )

    return {
        "city_id": "pristina",
        "optional_feature": True,
        "synthetic_fixture": True,
        "suppression_k": k,
        "suppressed_cell_count": len(suppressed_indices),
        "primary_suppressed_count": len(primary_indices),
        "secondary_suppressed_count": secondary_count,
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


_BRIEF_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Pristina, Kosovo¹ / Приштина, Косово¹ — Route Review Evidence Brief",
        "packet_title": "Pristina, Kosovo¹ / Приштина, Косово¹ — Consolidated Route Committee Packet",
        "preparatory": PREPARATORY_NOTICE,
        "synthetic": SYNTHETIC_FIXTURE_NOTICE,
        "meta_h": "Flag Metadata",
        "route_h": "Route Snapshot Summary",
        "criteria_h": "Triggered Review Criterion",
        "metrics_h": "Frozen Deterministic Metrics",
        "equity_h": "Equity and Underreporting Caveat",
        "evidence_h": "Linked Municipal Evidence Citations (EN SSOT + Original Excerpts)",
        "audit_h": "Human Planner Disposition Trail (Append-Only)",
        "flags_h": "Active Route Review Flags",
        "stops_h": "In-Jurisdiction Corridor Stops",
        "pending_disp": "Pending Mobility Planner review. No disposition recorded yet.",
        "no_docs": "No linked source documents in index.",
        "field": "Field",
        "value": "Value",
        "metric": "Metric",
        "footnote": UNSCR_1244_FOOTNOTE,
    },
    "sq": {
        "title": "Prishtinë, Kosovë¹ / Приштина, Косово¹ — Përmbledhje e Provave për Shqyrtim të Linjës",
        "packet_title": "Prishtinë, Kosovë¹ / Приштина, Косово¹ — Dosja e Konsoliduar e Komisionit për Linjën",
        "preparatory": (
            "Vetëm prova përgatitore. Ky asistent nuk rekomandon, nuk autorizon dhe nuk zbaton ndryshime të linjave, "
            "orareve apo stacioneve të autobusëve. Të gjitha vendimet operacionale mbeten ekskluzivisht te planifikuesit e Departamentit të Mobilitetit të Prishtinës."
        ),
        "synthetic": (
            "Të dhëna sintetike komunale (BUILT_SYNTHETIC) vetëm për prototipim dhe verifikim. "
            "Të dhënat reale Trafiku Urban GTFS/GPS kërkojnë integrimin komunal në Fazën 2."
        ),
        "meta_h": "Metadatat e Sinjalit (Flag)",
        "route_h": "Përmbledhja e Gjendjes së Linjës",
        "criteria_h": "Kriteri i Aktivizuar i Shqyrtimit",
        "metrics_h": "Metrikat Deterministike të Ngrira",
        "equity_h": "Paralajmërimi për Barazi dhe Nën-raportim",
        "evidence_h": "Citimet e Provave Komunale (EN SSOT + Burimi Origjinal)",
        "audit_h": "Gjurma e Auditimit të Planifikuesit (Vetëm Shtim)",
        "flags_h": "Sinjalet Aktive për Shqyrtim të Linjës",
        "stops_h": "Stacionet brenda Juridiksionit të Prishtinës",
        "pending_disp": "Në pritje të shqyrtimit nga Planifikuesi i Mobilitetit. Ende nuk ka vendim të regjistruar.",
        "no_docs": "Nuk u gjetën dokumente burimore të lidhura në indeks.",
        "field": "Fusha",
        "value": "Vlera",
        "metric": "Metrika",
        "footnote": "¹ Referencat ndaj Kosovës duhet të kuptohen në kontekstin e Rezolutës 1244 (1999) të Këshillit të Sigurimit.",
    },
    "sr": {
        "title": "Приштина, Косово¹ / Prishtinë, Kosovë¹ — Доказни сажетак за преглед линије",
        "packet_title": "Приштина, Косово¹ / Prishtinë, Kosovë¹ — Обједињени пакет за комисију о линији",
        "preparatory": (
            "Само припремни докази. Овај асистент не препоручује, не одобрава и не спроводи измене аутобуских линија, "
            "реда вожње или стајалишта. Све оперативне одлуке остају искључиво у надлежности планера Одељења за мобилност Приштине."
        ),
        "synthetic": (
            "Синтетички општински подаци (BUILT_SYNTHETIC) искључиво за прототип и верификацију. "
            "Реални Trafiku Urban GTFS/GPS токови захтевају општинску интеграцију у Фази 2."
        ),
        "meta_h": "Метаподаци ознаке (Flag)",
        "route_h": "Сажетак снимка линије",
        "criteria_h": "Активирани критеријум прегледа",
        "metrics_h": "Замрзнуте детерминистичке метрике",
        "equity_h": "Напомена о правичности и недовољном пријављивању",
        "evidence_h": "Повезани општински докази (EN SSOT + изворни одломци)",
        "audit_h": "Ревизиони траг планера (само додавање)",
        "flags_h": "Активне ознаке за преглед линије",
        "stops_h": "Стајалишта у надлежности Приштине",
        "pending_disp": "Чека преглед планера мобилности. Још нема евидентиране диспозиције.",
        "no_docs": "Нису пронађени повезани изворни документи у индексу.",
        "field": "Поље",
        "value": "Вредност",
        "metric": "Метрика",
        "footnote": "¹ Позивања на Косово разумеју се у контексту Резолуције Савета безбедности УН 1244 (1999).",
    },
}


def render_flag_brief_markdown(
    *,
    flag: RouteReviewFlag,
    evidence_docs: list[dict[str, Any]],
    audit_history: list[FlagDispositionRecord],
    lang: BriefLanguage = "en",
) -> str:
    lbl = _BRIEF_LABELS.get(lang, _BRIEF_LABELS["en"])
    lines: list[str] = [
        f"# {lbl['title']}",
        "",
        f"> **{lbl['preparatory']}**",
        "",
        f"> *{lbl['synthetic']}*",
        "",
        f"## {lbl['meta_h']}",
        "",
        f"| {lbl['field']} | {lbl['value']} |",
        "| --- | --- |",
        f"| Flag ID | `{flag.flag_id}` |",
        f"| Immutable Revision ID | `{flag.revision_id}` |",
        f"| Flag Type | `{flag.flag_type}` |",
        f"| Scope | `{flag.location_type}`: {flag.location_label} (`{flag.location_id}`) |",
        f"| Snapshot ID | `{flag.snapshot_id}` |",
        f"| Threshold Profile | `{flag.threshold_profile_version}` (`{flag.threshold_profile_status}`) |",
        f"| Engine Version | `{flag.engine_version}` |",
        "",
        f"## {lbl['criteria_h']}",
        "",
        flag.triggered_rule,
        "",
        f"## {lbl['metrics_h']}",
        "",
        f"| {lbl['metric']} | {lbl['value']} |",
        "| --- | --- |",
    ]
    for key, value in flag.metrics.items():
        val_str = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
        lines.append(f"| `{key}` | `{val_str}` |")

    lines.extend(
        [
            "",
            f"## {lbl['equity_h']}",
            "",
            flag.underreporting_caveat,
            "",
            f"## {lbl['evidence_h']}",
            "",
        ]
    )
    if not evidence_docs:
        lines.append(f"- {lbl['no_docs']}")
    else:
        for doc in evidence_docs:
            snippet = " ".join(str(doc.get("snippet", "")).split())
            if len(snippet) > 420:
                snippet = snippet[:417].rsplit(" ", 1)[0] + "..."
            orig_excerpt = str(doc.get("original_excerpt") or "").strip()
            orig_part = f" | Original ({doc.get('original_language', 'en')}): {orig_excerpt[:220]}" if orig_excerpt else ""
            lines.append(
                f"- **{doc['document_name']}** (`{doc['document_id']}`, locator `{doc.get('locator', 'sec-1')}`, "
                f"original `{doc.get('original_language', 'en')}`): {snippet}{orig_part}"
            )

    lines.extend(["", f"## {lbl['audit_h']}", ""])
    if not audit_history:
        lines.append(f"- {lbl['pending_disp']}")
    else:
        for rec in audit_history:
            rev_tag = f" [rev `{rec.revision_id}`]" if rec.revision_id else ""
            lines.append(
                f"- `{rec.recorded_at}`{rev_tag} | **{rec.status}** by `{rec.actor_name}` (`{rec.actor_sub}`) - {rec.note}"
            )

    lines.extend(["", "---", "", lbl["footnote"], ""])
    if lang != "en":
        lines.append(UNSCR_1244_FOOTNOTE)
        lines.append("")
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


def _pdf_styles() -> dict[str, ParagraphStyle]:
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "PristinaBody",
        parent=styles["BodyText"],
        fontName="Roboto",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#111827"),
    )
    return {
        "title": ParagraphStyle(
            "PristinaTitle",
            parent=styles["Heading1"],
            fontName="Roboto-Bold",
            fontSize=14.5,
            leading=18.5,
            textColor=colors.HexColor("#0b4f8c"),
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "PristinaH2",
            parent=styles["Heading2"],
            fontName="Roboto-Bold",
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor("#111827"),
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": body_style,
        "warn": ParagraphStyle(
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
        ),
        "foot": ParagraphStyle(
            "PristinaFoot",
            parent=body_style,
            fontName="Roboto",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.HexColor("#4b5563"),
        ),
    }


def _styled_table(rows: list[list[Any]], col_widths: list[float]) -> Table:
    tbl = Table(rows, colWidths=col_widths)
    tbl.setStyle(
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
    return tbl


def render_flag_brief_pdf(
    *,
    flag: RouteReviewFlag,
    evidence_docs: list[dict[str, Any]],
    audit_history: list[FlagDispositionRecord],
    lang: BriefLanguage = "en",
) -> bytes:
    """Generate a trilingual (en/sq/sr) PDF Route Review Evidence Brief with Apache-2.0 Roboto."""
    _ensure_roboto_fonts()
    lbl = _BRIEF_LABELS.get(lang, _BRIEF_LABELS["en"])
    st = _pdf_styles()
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

    body_style = st["body"]
    story: list[Any] = [
        Paragraph(xml_escape(lbl["title"]), st["title"]),
        Paragraph(xml_escape(lbl["preparatory"]), st["warn"]),
        Spacer(1, 5),
        Paragraph(xml_escape(lbl["synthetic"]), st["foot"]),
        Spacer(1, 8),
        Paragraph(xml_escape(lbl["meta_h"]), st["h2"]),
    ]

    meta_rows = [
        [Paragraph(f"<b>{xml_escape(lbl['field'])}</b>", body_style), Paragraph(f"<b>{xml_escape(lbl['value'])}</b>", body_style)],
        [Paragraph("Flag ID", body_style), Paragraph(xml_escape(flag.flag_id), body_style)],
        [Paragraph("Revision ID", body_style), Paragraph(xml_escape(flag.revision_id), body_style)],
        [Paragraph("Flag Type", body_style), Paragraph(xml_escape(flag.flag_type), body_style)],
        [Paragraph("Scope", body_style), Paragraph(xml_escape(f"{flag.location_type}: {flag.location_label} ({flag.location_id})"), body_style)],
        [Paragraph("Snapshot ID", body_style), Paragraph(xml_escape(flag.snapshot_id), body_style)],
        [Paragraph("Threshold Profile", body_style), Paragraph(xml_escape(f"{flag.threshold_profile_version} ({flag.threshold_profile_status})"), body_style)],
        [Paragraph("Engine Version", body_style), Paragraph(xml_escape(flag.engine_version), body_style)],
    ]
    story.append(_styled_table(meta_rows, [45 * mm, 130 * mm]))

    story.append(Paragraph(xml_escape(lbl["criteria_h"]), st["h2"]))
    story.append(Paragraph(xml_escape(flag.triggered_rule), body_style))

    story.append(Paragraph(xml_escape(lbl["metrics_h"]), st["h2"]))
    metric_rows = [[Paragraph(f"<b>{xml_escape(lbl['metric'])}</b>", body_style), Paragraph(f"<b>{xml_escape(lbl['value'])}</b>", body_style)]]
    for key, value in flag.metrics.items():
        val_str = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
        metric_rows.append([Paragraph(xml_escape(key), body_style), Paragraph(xml_escape(val_str), body_style)])
    story.append(_styled_table(metric_rows, [65 * mm, 110 * mm]))

    story.append(Paragraph(xml_escape(lbl["equity_h"]), st["h2"]))
    story.append(Paragraph(xml_escape(flag.underreporting_caveat), body_style))

    story.append(Paragraph(xml_escape(lbl["evidence_h"]), st["h2"]))
    if not evidence_docs:
        story.append(Paragraph(xml_escape(lbl["no_docs"]), body_style))
    else:
        for ev in evidence_docs:
            snippet = " ".join(str(ev.get("snippet", "")).split())
            if len(snippet) > 380:
                snippet = snippet[:377].rsplit(" ", 1)[0] + "..."
            orig_excerpt = str(ev.get("original_excerpt") or "").strip()
            orig_part = f" | Original ({ev.get('original_language', 'en')}): {orig_excerpt[:180]}" if orig_excerpt else ""
            entry_text = (
                f"• {ev['document_name']} [{ev['document_id']} / {ev.get('locator', 'sec-1')} / "
                f"{ev.get('original_language', 'en')}]: {snippet}{orig_part}"
            )
            story.append(Paragraph(xml_escape(entry_text), body_style))
            story.append(Spacer(1, 3))

    story.append(Paragraph(xml_escape(lbl["audit_h"]), st["h2"]))
    if not audit_history:
        story.append(Paragraph(xml_escape(lbl["pending_disp"]), body_style))
    else:
        for rec in audit_history:
            rev_tag = f" [rev {rec.revision_id}]" if rec.revision_id else ""
            rec_line = f"• {rec.recorded_at}{rev_tag} | {rec.status} | {rec.actor_name} ({rec.actor_sub}) - {rec.note}"
            story.append(Paragraph(xml_escape(rec_line), body_style))
            story.append(Spacer(1, 2))

    story.append(Spacer(1, 10))
    story.append(Paragraph(xml_escape(lbl["footnote"]), st["foot"]))
    if lang != "en":
        story.append(Paragraph(xml_escape(UNSCR_1244_FOOTNOTE), st["foot"]))

    doc.build(story)
    return buf.getvalue()


def render_route_packet_markdown(
    *,
    route: RouteSnapshotMetrics,
    route_flags: list[RouteReviewFlag],
    evidence_docs: list[dict[str, Any]],
    audit_by_flag: dict[str, list[FlagDispositionRecord]],
    lang: BriefLanguage = "en",
) -> str:
    """Render a consolidated Monday Committee Packet for a single bus route (all flags, stops, citations, audit trail)."""
    lbl = _BRIEF_LABELS.get(lang, _BRIEF_LABELS["en"])
    suppressed_map, _ = suppress_complaint_breakdown(route.complaints_by_neighborhood)
    lines: list[str] = [
        f"# {lbl['packet_title']} - Line {route.route_id}",
        "",
        f"> **{lbl['preparatory']}**",
        "",
        f"> *{lbl['synthetic']}*",
        "",
        f"## {lbl['route_h']}",
        "",
        f"| {lbl['field']} | {lbl['value']} |",
        "| --- | --- |",
        f"| Route | Line {route.route_id}: {route.route_name_sq} / {route.route_name_sr_latn} ({route.route_name_sr_cyrl}) |",
        f"| Snapshot ID | `{route.snapshot_id}` ({route.snapshot_captured_at}) |",
        f"| Data Status | `{route.data_status()}` (GPS age: `{route.gps_age_hours}` h, coverage: `{route.gps_coverage_pct}%`) |",
        f"| Headway (Scheduled / Observed / Variance) | `{route.scheduled_headway_min} min` / `{route.observed_headway_min} min` / `{route.headway_variance_pct}%` |",
        f"| Mean Peak Delay | `{route.mean_peak_delay_min} min` |",
        f"| 30-Day Complaints (Suppressed k>=5) | Total `{'<5 (suppressed)' if route.complaints_30d_total < MIN_FEEDBACK_K else route.complaints_30d_total}` (`{json.dumps(suppressed_map, ensure_ascii=False)}`) |",
        "",
        f"## {lbl['stops_h']}",
        "",
    ]
    for stp in route.stops:
        scope_tag = "Pristina" if stp.inside_pristina_jurisdiction else "Neighboring Municipality (out of scope)"
        lines.append(f"- `{stp.stop_id}` {stp.name_sq} / {stp.name_sr_latn} ({stp.name_sr_cyrl}) [{scope_tag}]")

    lines.extend(["", f"## {lbl['flags_h']} ({len(route_flags)})", ""])
    if not route_flags:
        lines.append("- No active flags for this route in the selected snapshot.")
    else:
        for flg in route_flags:
            lines.append(f"### `{flg.flag_type}` (`{flg.flag_id}` / rev `{flg.revision_id}`)")
            lines.append("")
            lines.append(flg.triggered_rule)
            lines.append("")
            hist = audit_by_flag.get(flg.flag_id) or []
            if not hist:
                lines.append(f"- {lbl['pending_disp']}")
            else:
                for rec in hist:
                    lines.append(f"- `{rec.recorded_at}` [rev `{rec.revision_id}`] | **{rec.status}** by `{rec.actor_name}` - {rec.note}")
            lines.append("")

    lines.extend([f"## {lbl['evidence_h']}", ""])
    if not evidence_docs:
        lines.append(f"- {lbl['no_docs']}")
    else:
        for ev in evidence_docs:
            snippet = " ".join(str(ev.get("snippet", "")).split())[:380]
            lines.append(f"- **{ev['document_name']}** (`{ev['document_id']}` / `{ev.get('locator', 'sec-1')}`): {snippet}")

    lines.extend(["", f"## {lbl['equity_h']}", "", UNDERREPORTING_CAVEAT, "", "---", "", lbl["footnote"], ""])
    if lang != "en":
        lines.append(UNSCR_1244_FOOTNOTE)
        lines.append("")
    return "\n".join(lines)


def render_route_packet_pdf(
    *,
    route: RouteSnapshotMetrics,
    route_flags: list[RouteReviewFlag],
    evidence_docs: list[dict[str, Any]],
    audit_by_flag: dict[str, list[FlagDispositionRecord]],
    lang: BriefLanguage = "en",
) -> bytes:
    """Generate a consolidated trilingual PDF Monday Committee Packet for a single Pristina bus route."""
    _ensure_roboto_fonts()
    lbl = _BRIEF_LABELS.get(lang, _BRIEF_LABELS["en"])
    st = _pdf_styles()
    body = st["body"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Pristina Route Committee Packet - Line {route.route_id}",
        author="GENIE.AI Pristina Mobility Evidence Assistant",
    )
    suppressed_map, _ = suppress_complaint_breakdown(route.complaints_by_neighborhood)
    story: list[Any] = [
        Paragraph(xml_escape(f"{lbl['packet_title']} - Line {route.route_id}"), st["title"]),
        Paragraph(xml_escape(lbl["preparatory"]), st["warn"]),
        Spacer(1, 5),
        Paragraph(xml_escape(lbl["synthetic"]), st["foot"]),
        Spacer(1, 8),
        Paragraph(xml_escape(lbl["route_h"]), st["h2"]),
        _styled_table(
            [
                [Paragraph(f"<b>{xml_escape(lbl['field'])}</b>", body), Paragraph(f"<b>{xml_escape(lbl['value'])}</b>", body)],
                [Paragraph("Route", body), Paragraph(xml_escape(f"Line {route.route_id}: {route.route_name_sq} / {route.route_name_sr_latn} ({route.route_name_sr_cyrl})"), body)],
                [Paragraph("Snapshot", body), Paragraph(xml_escape(f"{route.snapshot_id} ({route.snapshot_captured_at})"), body)],
                [Paragraph("Data Status", body), Paragraph(xml_escape(f"{route.data_status()} (GPS age={route.gps_age_hours} h, coverage={route.gps_coverage_pct}%)"), body)],
                [Paragraph("Headway", body), Paragraph(xml_escape(f"sched {route.scheduled_headway_min} min | obs {route.observed_headway_min} min | var {route.headway_variance_pct}%"), body)],
                [Paragraph("Mean Peak Delay", body), Paragraph(xml_escape(f"{route.mean_peak_delay_min} min"), body)],
                [Paragraph("30d Complaints (k>=5)", body), Paragraph(xml_escape(f"total={'<5 (suppressed)' if route.complaints_30d_total < MIN_FEEDBACK_K else route.complaints_30d_total} {json.dumps(suppressed_map, ensure_ascii=False)}"), body)],
            ],
            [45 * mm, 130 * mm],
        ),
        Paragraph(xml_escape(lbl["stops_h"]), st["h2"]),
    ]

    stop_rows = [
        [Paragraph("<b>Stop ID</b>", body), Paragraph("<b>Stop (SQ / SR)</b>", body), Paragraph("<b>Scope</b>", body)]
    ]
    for stp in route.stops:
        scope_tag = "Pristina" if stp.inside_pristina_jurisdiction else "Neighboring (out of scope)"
        stop_rows.append(
            [
                Paragraph(xml_escape(stp.stop_id), body),
                Paragraph(xml_escape(f"{stp.name_sq} / {stp.name_sr_latn} ({stp.name_sr_cyrl})"), body),
                Paragraph(xml_escape(scope_tag), body),
            ]
        )
    story.append(_styled_table(stop_rows, [44 * mm, 88 * mm, 43 * mm]))
    story.append(Paragraph(xml_escape(f"{lbl['flags_h']} ({len(route_flags)})"), st["h2"]))

    if not route_flags:
        story.append(Paragraph("No active flags for this route in the selected snapshot.", body))
    else:
        for flg in route_flags:
            story.append(Paragraph(xml_escape(f"• [{flg.flag_type}] {flg.flag_id} (rev {flg.revision_id}): {flg.triggered_rule}"), body))
            hist = audit_by_flag.get(flg.flag_id) or []
            if not hist:
                story.append(Paragraph(xml_escape(f"  - {lbl['pending_disp']}"), st["foot"]))
            else:
                for rec in hist:
                    story.append(Paragraph(xml_escape(f"  - {rec.recorded_at} [{rec.status}] {rec.actor_name}: {rec.note}"), st["foot"]))
            story.append(Spacer(1, 3))

    story.append(Paragraph(xml_escape(lbl["evidence_h"]), st["h2"]))
    for ev in evidence_docs:
        snippet = " ".join(str(ev.get("snippet", "")).split())[:340]
        story.append(Paragraph(xml_escape(f"• {ev['document_name']} [{ev['document_id']} / {ev.get('locator', 'sec-1')}]: {snippet}"), body))
        story.append(Spacer(1, 2))

    story.append(Paragraph(xml_escape(lbl["equity_h"]), st["h2"]))
    story.append(Paragraph(xml_escape(UNDERREPORTING_CAVEAT), body))
    story.append(Spacer(1, 8))
    story.append(Paragraph(xml_escape(lbl["footnote"]), st["foot"]))
    if lang != "en":
        story.append(Paragraph(xml_escape(UNSCR_1244_FOOTNOTE), st["foot"]))

    doc.build(story)
    return buf.getvalue()

