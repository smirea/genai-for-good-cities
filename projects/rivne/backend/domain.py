# SPDX-License-Identifier: Apache-2.0
"""Deterministic domain logic, EntityGlossary, numeric traceability, and PDF reporting for Rivne."""
from __future__ import annotations

import hashlib
import io
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal
from xml.sax.saxutils import escape as xml_escape

import genie_overlay
from genie_overlay.entity_glossary import EntityEntry, EntityGlossary
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

CATALOGUE_VERSION = "rivne-draft-2026-09-01"
CATALOGUE_EFFECTIVE_DATE = "2026-09-01"
CATALOGUE_STALENESS_DAYS = 180
VALIDATION_STATUS = "draft_pending_energy_efficiency_office_validation"

GCAL_TO_MWH = 1.163
GCAL_TO_KWH = 1163.0
NATURAL_GAS_KWH_PER_M3 = 10.55
DIESEL_GENERATOR_KWH_PER_LITRE = 2.8
HEATING_SEASON_STANDARD_DAYS = 180
RIVNE_ZONE1_HDD_K_DAYS = 3650.0
DBN_ZONE1_R_TARGETS = {"wall": 4.0, "roof": 6.0, "window": 0.90}

NOT_RECOVERED_LABEL = "not recovered within lifetime"
NOT_RECOVERED_LABEL_UK = "не окуповується за строк служби"
PRELIMINARY_DISCLAIMER_EN = (
    "Preliminary Indicative Estimate — Not a Substitute for a Certified Energy Audit under Ukrainian Law "
    "(DSTU 9190:2022 / Law on Energy Efficiency of Buildings). All unit costs, tariffs, and grant ceilings are "
    "dated draft assumptions pending Rivne Energy Efficiency Office validation."
)
PRELIMINARY_DISCLAIMER_UK = (
    "Попередня орієнтовна оцінка — не замінює сертифікований енергоаудит відповідно до законодавства України "
    "(ДСТУ 9190:2022). Усі питомі вартості, тарифи та ліміти грантів є датованими проєктними припущеннями, "
    "які потребують валідації Офісу з енергоефективності Рівного."
)
CTP_SCOPE_NOTICE = (
    "Municipal Central Heating Substations (ЦТП / CTP) are municipal utility infrastructure outside building-owner "
    "modification scope and subject to wartime infrastructure OPSEC. Advisory measures apply strictly to "
    "building-owned Individual Heating Substations (ІТП / ITP)."
)
CTP_SCOPE_NOTICE_UK = (
    "Муніципальні центральні теплові пункти (ЦТП) є комунальною інфраструктурою: власники будинку не можуть їх "
    "модернізувати, а дані про них захищені воєнними вимогами OPSEC. Рекомендації стосуються лише будинкового "
    "індивідуального теплового пункту (ІТП)."
)
ZHBK_SCOPE_NOTICE_UK = (
    "Житлово-будівельні кооперативи (ЖБК) не отримують автоматичного доступу до грантів «Енергодім» Фонду "
    "енергоефективності: потрібен статус зареєстрованого ОСББ. Уточніть умови муніципального співфінансування або "
    "кроки перетворення."
)
ZHBK_SCOPE_NOTICE = (
    "Housing cooperatives (ZhBK) do not automatically qualify for Energy Efficiency Fund Energodim grants, "
    "which require registered OSBB status. Verify current municipal co-financing rules or conversion steps."
)

ProvenanceTier = Literal[
    "verified_municipal_record",
    "user_reported",
    "advisor_verified",
    "dated_reference_assumption",
]
TrackType = Literal["residential_hoa", "sme_premises", "municipal_building"]

_SME_PROCESS_AUDIT_RE = re.compile(
    r"(industrial\s+process|production\s+(?:line|process)|oven\s+thermal\s+process|"
    r"kiln\s+efficiency|manufacturing\s+process|промислов\w*\s+процес|виробнич\w*\s+(?:ліні|процес|аудит)|"
    r"пекарськ\w*\s+печ\w*\s+(?:аудит|оптимізац))",
    re.IGNORECASE,
)

_FONTS_REGISTERED = False


def _ensure_roboto_fonts() -> tuple[str, str]:
    global _FONTS_REGISTERED
    if not _FONTS_REGISTERED:
        fonts_dir = Path(genie_overlay.__file__).resolve().parent / "data" / "fonts"
        regular = fonts_dir / "Roboto-Regular.ttf"
        bold = fonts_dir / "Roboto-Bold.ttf"
        pdfmetrics.registerFont(TTFont("RivneRoboto", str(regular)))
        pdfmetrics.registerFont(TTFont("RivneRobotoBold", str(bold)))
        pdfmetrics.registerFontFamily(
            "RivneRoboto",
            normal="RivneRoboto",
            bold="RivneRobotoBold",
            italic="RivneRoboto",
            boldItalic="RivneRobotoBold",
        )
        _FONTS_REGISTERED = True
    return "RivneRoboto", "RivneRobotoBold"


def build_rivne_glossary() -> EntityGlossary:
    """Reviewed Ukrainian/English building standards, financing, legal-form, and infrastructure glossary."""
    entries = [
        EntityEntry(
            canonical_id="DBN-V.2.6-31:2021",
            entity_type="building_standard",
            canonical_name="DBN V.2.6-31:2021",
            aliases=(
                "ДБН В.2.6-31:2021",
                "DBN V.2.6-31:2021",
                "DBN B.2.6-31:2021",
                "ДБН В.2.6-31",
                "DBN V.2.6-31",
                "DBN B.2.6-31",
            ),
        ),
        EntityEntry(
            canonical_id="DBN-V.2.6-31:2016",
            entity_type="building_standard",
            canonical_name="DBN V.2.6-31:2016",
            aliases=(
                "ДБН В.2.6-31:2016",
                "DBN V.2.6-31:2016",
                "DBN B.2.6-31:2016",
            ),
            superseded_by="DBN V.2.6-31:2021",
        ),
        EntityEntry(
            canonical_id="DSTU-9190:2022",
            entity_type="energy_audit_standard",
            canonical_name="DSTU 9190:2022",
            aliases=(
                "ДСТУ 9190:2022",
                "DSTU 9190:2022",
                "ДСТУ 9190",
                "DSTU 9190",
            ),
        ),
        EntityEntry(
            canonical_id="DSTU-B-A.2.2-12:2015",
            entity_type="energy_audit_standard",
            canonical_name="DSTU B A.2.2-12:2015",
            aliases=(
                "ДСТУ Б А.2.2-12:2015",
                "DSTU B A.2.2-12:2015",
                "ДСТУ Б А.2.2-12",
                "DSTU B A.2.2-12",
            ),
            superseded_by="DSTU 9190:2022",
        ),
        EntityEntry(
            canonical_id="PROG-ENERGODIM",
            entity_type="financing_programme",
            canonical_name="Energodim",
            aliases=("Енергодім", "Energodim", "програма Енергодім"),
        ),
        EntityEntry(
            canonical_id="ORG-EEF",
            entity_type="public_institution",
            canonical_name="Energy Efficiency Fund",
            aliases=(
                "Фонд енергоефективності",
                "Фонду енергоефективності",
                "Energy Efficiency Fund",
                "EEF",
            ),
        ),
        EntityEntry(
            canonical_id="LEGAL-OSBB",
            entity_type="legal_form",
            canonical_name="OSBB / ОСББ (HOA)",
            aliases=("ОСББ", "OSBB", "HOA", "homeowners association"),
        ),
        EntityEntry(
            canonical_id="LEGAL-ZHBK",
            entity_type="legal_form",
            canonical_name="ZhBK / ЖБК (Housing Cooperative)",
            aliases=("ЖБК", "ZhBK", "housing cooperative"),
            scope_notice=ZHBK_SCOPE_NOTICE,
            scope_notice_i18n=(("uk", ZHBK_SCOPE_NOTICE_UK),),
        ),
        EntityEntry(
            canonical_id="INFRA-ITP",
            entity_type="heating_infrastructure",
            canonical_name="ITP / ІТП (Building-Owned)",
            aliases=(
                "ІТП",
                "ITP",
                "індивідуальний тепловий пункт",
                "individual heating substation",
            ),
        ),
        EntityEntry(
            canonical_id="INFRA-CTP",
            entity_type="heating_infrastructure",
            canonical_name="CTP / ЦТП (Municipal)",
            aliases=(
                "ЦТП",
                "CTP",
                "центральний тепловий пункт",
                "central heating substation",
            ),
            scope_notice=CTP_SCOPE_NOTICE,
            scope_notice_i18n=(("uk", CTP_SCOPE_NOTICE_UK),),
        ),
        EntityEntry(
            canonical_id="UNIT-GCAL",
            entity_type="energy_unit",
            canonical_name="Gcal (Гкал)",
            aliases=("Гкал", "Gcal"),
        ),
        EntityEntry(
            canonical_id="UNIT-KWH",
            entity_type="energy_unit",
            canonical_name="kWh (кВт·год)",
            aliases=("кВт·год", "кВт год", "кВт.год", "kWh"),
        ),
        EntityEntry(
            canonical_id="UNIT-M3",
            entity_type="energy_unit",
            canonical_name="m3 (м³)",
            aliases=("м³", "м3", "m3", "куб.м"),
        ),
        EntityEntry(
            canonical_id="UNIT-UAH",
            entity_type="currency_unit",
            canonical_name="UAH (грн)",
            aliases=("грн", "UAH"),
        ),
    ]
    return EntityGlossary(entries)


class RangeTriple(BaseModel):
    low: float
    mid: float
    high: float


class PaybackRange(BaseModel):
    low_years: float | None = None
    mid_years: float | None = None
    high_years: float | None = None
    display_low: str
    display_mid: str
    display_high: str
    exceeds_lifetime: bool
    basis: str
    basis_uk: str


class ProfileFieldRecord(BaseModel):
    value: Any
    provenance: ProvenanceTier
    user_reported_value: Any = None
    advisor_verified_value: Any = None
    advisor_note: str | None = None
    advisor_verification_superseded: bool = False
    verified_by: str | None = None
    verified_at: str | None = None


def _reject_bool_for_number(v: Any) -> Any:
    if isinstance(v, bool):
        raise ValueError("Boolean is not a valid numeric value.")
    return v


class ProfileUpdatesModel(BaseModel):
    """Strict typed validation model for PATCH /profiles/{id} updates and verified municipal fields."""

    model_config = ConfigDict(extra="forbid")

    legal_form: Literal["OSBB", "ZhBK", "SME", "municipal", "unregistered_hoa"] | None = None
    district: str | None = Field(default=None, max_length=120)
    optional_address: str | None = Field(default=None, max_length=240)
    building_type: str | None = Field(default=None, max_length=120)
    construction_year: int | None = Field(default=None, ge=1850, le=2030)
    floors: int | None = Field(default=None, ge=1, le=60)
    floor_area_m2: float | None = Field(default=None, gt=0, le=500000)
    apartments_count: int | None = Field(default=None, ge=1, le=5000)
    heating_system: Literal["district_heating", "individual_gas", "electric", "solid_fuel", "heat_pump"] | None = None
    has_building_itp: bool | None = None
    connected_to_municipal_ctp: bool | None = None
    annual_heating_gcal: float | None = Field(default=None, ge=0, le=100000)
    annual_gas_m3: float | None = Field(default=None, ge=0, le=10000000)
    annual_electricity_kwh: float | None = Field(default=None, ge=0, le=50000000)
    heating_season_days_observed: int | None = Field(default=None, ge=30, le=240)
    critical_load_kw: float | None = Field(default=None, ge=0, le=2000)
    outage_hours_per_day: float | None = Field(default=None, ge=0, le=24)
    diesel_generator_litres_per_month: float | None = Field(default=None, ge=0, le=50000)

    @field_validator(
        "construction_year",
        "floors",
        "floor_area_m2",
        "apartments_count",
        "annual_heating_gcal",
        "annual_gas_m3",
        "annual_electricity_kwh",
        "heating_season_days_observed",
        "critical_load_kw",
        "outage_hours_per_day",
        "diesel_generator_litres_per_month",
        mode="before",
    )
    @classmethod
    def _no_bool_numbers(cls, v: Any) -> Any:
        return _reject_bool_for_number(v)


class ProfileCreateRequest(BaseModel):
    track: TrackType = "residential_hoa"
    legal_form: Literal["OSBB", "ZhBK", "SME", "municipal", "unregistered_hoa"] | None = None
    district: str | None = Field(default=None, max_length=120)
    optional_address: str | None = Field(default=None, max_length=240)
    building_type: str | None = Field(default=None, max_length=120)
    construction_year: int | None = Field(default=None, ge=1850, le=2030)
    floors: int | None = Field(default=None, ge=1, le=60)
    floor_area_m2: float | None = Field(default=None, gt=0, le=500000)
    apartments_count: int | None = Field(default=None, ge=1, le=5000)
    heating_system: Literal["district_heating", "individual_gas", "electric", "solid_fuel", "heat_pump"] | None = None
    has_building_itp: bool | None = None
    connected_to_municipal_ctp: bool | None = None
    annual_heating_gcal: float | None = Field(default=None, ge=0, le=100000)
    annual_gas_m3: float | None = Field(default=None, ge=0, le=10000000)
    annual_electricity_kwh: float | None = Field(default=None, ge=0, le=50000000)
    heating_season_days_observed: int | None = Field(default=None, ge=30, le=240)
    critical_load_kw: float | None = Field(default=None, ge=0, le=2000)
    outage_hours_per_day: float | None = Field(default=None, ge=0, le=24)
    diesel_generator_litres_per_month: float | None = Field(default=None, ge=0, le=50000)
    comfort_concerns: list[str] = Field(default_factory=list)
    include_industrial_process_audit: bool = False
    process_audit_notes: str | None = None
    verified_municipal_fields: dict[str, Any] = Field(default_factory=dict)

    @field_validator("verified_municipal_fields")
    @classmethod
    def _validate_verified_fields(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not value:
            return {}
        validated = ProfileUpdatesModel.model_validate(value)
        return validated.model_dump(exclude_unset=True)


class ProfilePatchRequest(BaseModel):
    updates: dict[str, Any] = Field(default_factory=dict)
    expected_version: int | None = Field(default=None, ge=1)
    note: str | None = Field(default=None, max_length=1000)
    comfort_concerns: list[str] | None = None
    include_industrial_process_audit: bool = False
    process_audit_notes: str | None = None

    @field_validator("updates")
    @classmethod
    def _validate_updates(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not value:
            return {}
        # Separate SME scope guard keys from profile data fields so validate_sme_scope still raises 422 clearly.
        scope_keys = {"include_industrial_process_audit", "process_audit_notes"}
        data_updates = {k: v for k, v in value.items() if k not in scope_keys}
        if data_updates:
            validated = ProfileUpdatesModel.model_validate(data_updates)
            cleaned = validated.model_dump(exclude_unset=True)
            for k in ("floor_area_m2", "floors", "heating_system"):
                if k in cleaned and cleaned[k] is None:
                    raise ValueError(f"Field '{k}' cannot be set to null.")
        else:
            cleaned = {}
        for sk in scope_keys:
            if sk in value:
                cleaned[sk] = value[sk]
        return cleaned


class ScenarioRunRequest(BaseModel):
    as_of: str | None = None
    include_grant_cofinancing: bool = True
    grant_share_override: float | None = Field(default=None, ge=0.0, le=0.70)


class FreeTextIntakeRequest(BaseModel):
    text: str = Field(min_length=3, max_length=2000)


def parse_guided_intake_text(text: str) -> dict[str, Any]:
    """Deterministically extract and validate structured Rivne building profile fields from Ukrainian or English free text."""
    low = text.lower()
    raw_extracted: dict[str, Any] = {}
    notes: list[str] = []

    # Track & legal form detection (aligned to frontend <select> option values)
    if any(k in low for k in ("пекар", "bakery")):
        raw_extracted["track"] = "sme_premises"
        raw_extracted["legal_form"] = "SME"
        raw_extracted["building_type"] = "bakery_premises"
    elif any(k in low for k in ("кав'ярн", "cafe", "sme", "мсп", "магазин", "shop", "офіс", "office", "бізнес", "підприємств", "retail")):
        raw_extracted["track"] = "sme_premises"
        raw_extracted["legal_form"] = "SME"
        raw_extracted["building_type"] = "retail_premises"
    elif any(k in low for k in ("садок", "садочок", "kindergarten", "школ", "school", "лікарн", "hospital", "муніципальн", "municipal", "комунальн")):
        raw_extracted["track"] = "municipal_building"
        raw_extracted["legal_form"] = "municipal"
        if any(k in low for k in ("садок", "садочок", "kindergarten")):
            raw_extracted["building_type"] = "kindergarten"
        elif any(k in low for k in ("школ", "school")):
            raw_extracted["building_type"] = "school"
    else:
        raw_extracted["track"] = "residential_hoa"
        if any(k in low for k in ("осбб", "osbb", "hoa")):
            raw_extracted["legal_form"] = "OSBB"
        elif any(k in low for k in ("жбк", "zhbk", "кооператив", "cooperative")):
            raw_extracted["legal_form"] = "ZhBK"

    if "building_type" not in raw_extracted:
        if any(k in low for k in ("панель", "panel")):
            raw_extracted["building_type"] = "panel_multi_apartment"
        elif any(k in low for k in ("цегл", "brick")):
            raw_extracted["building_type"] = "brick_multi_apartment"

    num_pat = r"(\d{1,3}(?:[ ,]\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)"
    if m_yr := re.search(r"\b(19\d{2}|20[0-2]\d)\b", text):
        raw_extracted["construction_year"] = int(m_yr.group(1))
    if m_fl := re.search(r"(\d{1,2})\s*(?:-?\s*поверх|floors?|stor(?:ey|ies|y))", low):
        raw_extracted["floors"] = int(m_fl.group(1))
    if m_area := re.search(rf"{num_pat}\s*(?:м2|м²|m2|m²|кв\.?\s*м)", low):
        raw_extracted["floor_area_m2"] = _parse_locale_number(m_area.group(1))
    if m_apt := re.search(r"(\d{1,4})\s*(?:квартир\w*|кв\.(?!\s*м)|apartments?|flats?)", low):
        raw_extracted["apartments_count"] = int(m_apt.group(1))
    if m_gcal := re.search(rf"{num_pat}\s*(?:гкал|gcal)", low):
        raw_extracted["annual_heating_gcal"] = _parse_locale_number(m_gcal.group(1))
    if m_gas := re.search(rf"{num_pat}\s*(?:м3|м³|m3|куб\.?м)", low):
        raw_extracted["annual_gas_m3"] = _parse_locale_number(m_gas.group(1))
    if m_kw := re.search(rf"{num_pat}\s*(?:квт\b|kw\b)", low):
        raw_extracted["critical_load_kw"] = _parse_locale_number(m_kw.group(1))
    if m_out := re.search(rf"{num_pat}\s*(?:год(?:ин)?|hours?|hrs?)\s*(?:відключ|без\s+світла|outage)", low):
        raw_extracted["outage_hours_per_day"] = _parse_locale_number(m_out.group(1))
    if m_dsl := re.search(rf"{num_pat}\s*(?:л(?:ітр\w*)?|l|litres?|liters?)\s*(?:дизел|diesel|пальн)", low):
        raw_extracted["diesel_generator_litres_per_month"] = _parse_locale_number(m_dsl.group(1))

    # Heating system & ITP/CTP status (handle explicit negation before positive match)
    ctp_negated = any(
        k in low
        for k in ("без цтп", "немає цтп", "не має цтп", "не підключено до цтп", "without ctp", "no ctp", "not connected to ctp")
    )
    if any(k in low for k in ("централіз", "центральн", "district heat", "тепломереж")) or (
        not ctp_negated and any(k in low for k in ("цтп", "ctp"))
    ):
        raw_extracted["heating_system"] = "district_heating"
    elif re.search(r"індивідуальн\w*\s+газ|газов\w*\s+котел|individual\s+gas|gas\s+boiler", low):
        raw_extracted["heating_system"] = "individual_gas"
    elif any(k in low for k in ("електроопал", "electric heat", "електрич")):
        raw_extracted["heating_system"] = "electric"

    if any(k in low for k in ("немає ітп", "без ітп", "no itp", "without itp", "не має ітп")):
        raw_extracted["has_building_itp"] = False
    elif any(k in low for k in ("є ітп", "встановлено ітп", "має ітп", "has itp", "already has itp", "with itp")):
        raw_extracted["has_building_itp"] = True

    if ctp_negated:
        raw_extracted["connected_to_municipal_ctp"] = False
    elif any(k in low for k in ("цтп", "ctp")):
        raw_extracted["connected_to_municipal_ctp"] = True
        notes.append(CTP_SCOPE_NOTICE)
    if raw_extracted.get("legal_form") == "ZhBK":
        notes.append(ZHBK_SCOPE_NOTICE)

    # Validate each extracted numeric/domain field against ProfileUpdatesModel bounds so invalid values (e.g. floors=0) are rejected.
    extracted: dict[str, Any] = {}
    rejected_fields: dict[str, str] = {}
    for key, val in raw_extracted.items():
        if key == "track":
            extracted[key] = val
            continue
        try:
            validated = ProfileUpdatesModel.model_validate({key: val})
            extracted[key] = getattr(validated, key)
        except Exception as exc:
            rejected_fields[key] = f"Invalid extracted value '{val}': {exc}"

    return {
        "parsed_fields": extracted,
        "field_count": len(extracted),
        "rejected_fields": rejected_fields,
        "scope_notices": notes,
        "provenance": "user_reported",
    }


def gcal_to_mwh(gcal: float) -> float:
    return round(gcal * GCAL_TO_MWH, 4)


def gcal_to_kwh(gcal: float) -> float:
    return round(gcal * GCAL_TO_KWH, 2)


def gas_m3_to_kwh(m3: float) -> float:
    return round(m3 * NATURAL_GAS_KWH_PER_M3, 2)


def diesel_litres_to_kwh(litres: float) -> float:
    return round(litres * DIESEL_GENERATOR_KWH_PER_LITRE, 2)


def normalize_heating_season(
    value: float,
    observed_days: int | None,
    standard_days: int = HEATING_SEASON_STANDARD_DAYS,
) -> tuple[float, float]:
    """Normalize shortened wartime heating-season consumption to a standard 180-day Rivne season."""
    if not observed_days or observed_days >= standard_days:
        return round(value, 2), 1.0
    factor = round(standard_days / float(observed_days), 4)
    return round(value * factor, 2), factor


def compute_single_payback(
    capex_uah: float,
    annual_savings_uah: float,
    lifetime_years: int,
) -> tuple[float | None, str, bool]:
    if annual_savings_uah <= 0:
        return None, NOT_RECOVERED_LABEL, True
    years = round(capex_uah / annual_savings_uah, 1)
    if years > float(lifetime_years):
        return None, NOT_RECOVERED_LABEL, True
    return years, f"{years:.1f} yr", False


_PAYBACK_BASIS_UK = {
    "Owner commercial tariff": "Комерційний тариф власника",
    "Owner commercial tariff (gross, before support)": "Комерційний тариф власника (брутто, до підтримки)",
    "Unsubsidized commercial/municipal energy cost basis": "Несубсидована комерційна / муніципальна вартість енергії",
    "Displaced diesel fuel + commercial grid offset (gross)": "Заміщене дизельне паливо + зменшення закупівлі з мережі (брутто)",
    "Displaced diesel fuel + grid offset": "Заміщене дизельне паливо + зменшення закупівлі з мережі",
    "Systemwide unsubsidized fuel & grid cost avoidance": "Системна економія на несубсидованому паливі та мережі",
    "Net diesel-vs-grid fuel spread (gross)": "Різниця вартості дизеля та мережі (брутто)",
    "Net diesel-vs-grid fuel spread": "Різниця вартості дизеля та мережі",
    "Unsubsidized fuel displacement basis": "Несубсидоване заміщення палива",
    "Owner regulated tariff": "Регульований тариф власника",
    "Owner regulated tariff (gross, before grant)": "Регульований тариф власника (брутто, до гранту)",
    "Owner regulated tariff (gross; excludes unpriced outage-continuity value)": (
        "Регульований тариф власника (брутто; без неоціненої цінності безперервності під час відключень)"
    ),
    "Municipal fiscal payback at actual unsubsidized heat cost (3850 UAH/Gcal draft)": (
        "Бюджетна окупність громади за фактичною несубсидованою вартістю тепла (3850 грн/Гкал, проєкт)"
    ),
}
_GRANT_SUFFIX_RE = re.compile(r"^(?P<prefix>.+) \((?:after indicative (?P<pct>\d+)% support|no grant co-financing applied)\)$")


def payback_basis_uk(basis: str) -> str:
    if basis in _PAYBACK_BASIS_UK:
        return _PAYBACK_BASIS_UK[basis]
    match = _GRANT_SUFFIX_RE.match(basis)
    if match and match["prefix"] in _PAYBACK_BASIS_UK:
        prefix = _PAYBACK_BASIS_UK[match["prefix"]]
        if match["pct"]:
            return f"{prefix} (після орієнтовної підтримки {match['pct']}%)"
        return f"{prefix} (без грантового співфінансування)"
    return basis


def compute_payback_range(
    capex: RangeTriple,
    annual_savings_uah: RangeTriple,
    lifetime_years: int,
    basis: str,
) -> PaybackRange:
    low_y, low_s, low_ex = compute_single_payback(capex.low, annual_savings_uah.high, lifetime_years)
    mid_y, mid_s, mid_ex = compute_single_payback(capex.mid, annual_savings_uah.mid, lifetime_years)
    high_y, high_s, high_ex = compute_single_payback(capex.high, annual_savings_uah.low, lifetime_years)
    return PaybackRange(
        low_years=low_y,
        mid_years=mid_y,
        high_years=high_y,
        display_low=low_s,
        display_mid=mid_s,
        display_high=high_s,
        exceeds_lifetime=(low_ex or mid_ex or high_ex),
        basis=basis,
        basis_uk=payback_basis_uk(basis),
    )


def build_catalogue(as_of: str | None = None) -> dict[str, Any]:
    """Single versioned, dated reference catalogue with staleness check and draft validation status."""
    effective = date.fromisoformat(CATALOGUE_EFFECTIVE_DATE)
    if as_of:
        try:
            ref_date = date.fromisoformat(as_of)
        except ValueError as exc:
            raise ValueError(f"Invalid as_of date '{as_of}'; expected YYYY-MM-DD.") from exc
    else:
        ref_date = datetime.now(UTC).date()

    age_days = (ref_date - effective).days
    stale_warning = age_days > CATALOGUE_STALENESS_DAYS
    staleness_notice: str | None = None
    staleness_notice_uk: str | None = None
    if stale_warning:
        staleness_notice = (
            f"Catalogue '{CATALOGUE_VERSION}' is {age_days} days old relative to as_of={ref_date.isoformat()} "
            f"(threshold: {CATALOGUE_STALENESS_DAYS} days). Wartime construction and energy price inflation require "
            "refreshing unit costs and tariffs with the Rivne Energy Efficiency Office before quoting."
        )
        staleness_notice_uk = (
            f"Каталогу «{CATALOGUE_VERSION}» {age_days} дн. станом на {ref_date.isoformat()} "
            f"(поріг: {CATALOGUE_STALENESS_DAYS} дн.). Через воєнне подорожчання будівництва та енергії оновіть "
            "питомі вартості й тарифи з Офісом з енергоефективності Рівного, перш ніж наводити розрахунки."
        )
    elif age_days < 0:
        staleness_notice = (
            f"Requested as_of={ref_date.isoformat()} precedes catalogue effective_date={CATALOGUE_EFFECTIVE_DATE}."
        )
        staleness_notice_uk = (
            f"Обрана дата {ref_date.isoformat()} передує даті набрання чинності каталогу {CATALOGUE_EFFECTIVE_DATE}."
        )

    return {
        "catalogue_version": CATALOGUE_VERSION,
        "effective_date": CATALOGUE_EFFECTIVE_DATE,
        "as_of": ref_date.isoformat(),
        "age_days": age_days,
        "staleness_threshold_days": CATALOGUE_STALENESS_DAYS,
        "stale_warning": stale_warning,
        "staleness_notice": staleness_notice,
        "staleness_notice_uk": staleness_notice_uk,
        "validation_status": VALIDATION_STATUS,
        "disclaimer": PRELIMINARY_DISCLAIMER_EN,
        "conversions_and_tariffs": {
            "effective_date": CATALOGUE_EFFECTIVE_DATE,
            "validation_status": VALIDATION_STATUS,
            "gcal_to_mwh": GCAL_TO_MWH,
            "gcal_to_kwh": GCAL_TO_KWH,
            "natural_gas_kwh_per_m3": NATURAL_GAS_KWH_PER_M3,
            "diesel_generator_kwh_per_litre": DIESEL_GENERATOR_KWH_PER_LITRE,
            "heating_season_standard_days": HEATING_SEASON_STANDARD_DAYS,
            "climate_zone": "Temperature Zone I (Rivne Oblast, DBN V.2.6-31:2021)",
            "tariffs_uah": {
                "district_heating_regulated_per_gcal": 1913.0,
                "district_heating_actual_municipal_cost_per_gcal": 3850.0,
                "natural_gas_residential_per_m3": 7.96,
                "natural_gas_commercial_per_m3": 16.50,
                "electricity_residential_per_kwh": 4.32,
                "electricity_sme_per_kwh": 8.60,
                "diesel_per_litre": {"low": 54.0, "mid": 58.0, "high": 64.0},
            },
            "emission_factors": {
                "co2_kg_per_kwh_district_heat": 0.245,
                "co2_kg_per_kwh_gas": 0.202,
                "co2_kg_per_kwh_grid_electricity": 0.180,
                "co2_kg_per_litre_diesel": 2.68,
            },
            "source_ref": (
                "Derived draft engineering conversion and Rivne municipal tariff table "
                "(clause references only; requires Phase 2 Energy Efficiency Office validation)."
            ),
        },
        "measures": [
            {
                "measure_id": "wall_insulation_dbn_2021",
                "name_en": "External Wall Thermal Insulation (DBN V.2.6-31:2021)",
                "name_uk": "Зовнішнє утеплення стін (ДБН В.2.6-31:2021)",
                "standard_ref": "DBN V.2.6-31:2021 (Zone I wall R_q_min >= 4.0 m2*K/W clause reference)",
                "source_ref": "DBN V.2.6-31:2021 clause reference + Rivne draft unit-cost table",
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "units": "UAH/m2_facade",
                "unit_cost_uah": {"low": 2600.0, "mid": 3300.0, "high": 4200.0},
                "heating_savings_share": {"low": 0.22, "mid": 0.30, "high": 0.38},
                "lifetime_years": 25,
                "limitations": (
                    "Indicative facade cost only. Excludes structural joint remediation, balcony glazing repairs, "
                    "and heritage facade constraints. Certified energy audit required before tender."
                ),
                "limitations_uk": (
                    "Лише орієнтовна вартість фасадних робіт. Не враховує ремонт міжпанельних швів, ремонт засклення балконів і обмеження для пам'яток архітектури. Перед тендером потрібен сертифікований енергоаудит."
                ),
            },
            {
                "measure_id": "roof_attic_insulation",
                "name_en": "Roof & Attic Floor Insulation (DBN V.2.6-31:2021)",
                "name_uk": "Утеплення даху та горищного перекриття (ДБН В.2.6-31:2021)",
                "standard_ref": "DBN V.2.6-31:2021 (Zone I roof R_q_min >= 6.0 m2*K/W clause reference)",
                "source_ref": "DBN V.2.6-31:2021 clause reference + Rivne draft unit-cost table",
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "units": "UAH/m2_roof",
                "unit_cost_uah": {"low": 1400.0, "mid": 1850.0, "high": 2400.0},
                "heating_savings_share": {"low": 0.08, "mid": 0.12, "high": 0.16},
                "lifetime_years": 25,
                "limitations": "Assumes sound waterproofing membrane; roof waterproofing replacement adds capex.",
                "limitations_uk": (
                    "Передбачає справну гідроізоляційну мембрану; заміна покрівельної гідроізоляції збільшує капітальні витрати."
                ),
            },
            {
                "measure_id": "windows_low_e",
                "name_en": "Common-Area Double/Triple Low-E Windows",
                "name_uk": "Заміна вікон у місцях загального користування на енергоефективні",
                "standard_ref": "DBN V.2.6-31:2021 (Zone I window R_q_min >= 0.90 m2*K/W clause reference)",
                "source_ref": "DBN V.2.6-31:2021 clause reference + Rivne draft unit-cost table",
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "units": "UAH/m2_window",
                "unit_cost_uah": {"low": 7500.0, "mid": 9500.0, "high": 12000.0},
                "heating_savings_share": {"low": 0.06, "mid": 0.09, "high": 0.12},
                "lifetime_years": 20,
                "limitations": "Covers stairwells, entrances, and common corridors; private apartment windows excluded.",
                "limitations_uk": (
                    "Охоплює сходові клітки, входи та спільні коридори; вікна приватних квартир не враховано."
                ),
            },
            {
                "measure_id": "itp_weather_compensation",
                "name_en": "Building-Owned Individual Heating Substation (ITP / ІТП) with Weather Compensation",
                "name_uk": "Встановлення будинкового ІТП з погодним регулюванням",
                "standard_ref": "DBN V.2.6-31:2021 & DSTU 9190:2022 building heating control reference",
                "source_ref": "Rivne draft ITP modernization benchmark (building-owned ITP only; CTP excluded)",
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "units": "UAH/m2_heated",
                "unit_cost_uah": {"low": 190.0, "mid": 250.0, "high": 330.0},
                "heating_savings_share": {"low": 0.12, "mid": 0.18, "high": 0.24},
                "lifetime_years": 15,
                "limitations": (
                    "Strictly applies to building-owned ІТП inside the building boundary. Modifications to municipal "
                    "ЦТП (Central Heating Substations) are outside scope and barred for legal and wartime OPSEC reasons."
                ),
                "limitations_uk": (
                    "Стосується лише будинкового ІТП у межах будівлі. Зміни муніципальних ЦТП (центральних теплових пунктів) поза межами застосування й заборонені з правових міркувань та з міркувань OPSEC воєнного часу."
                ),
            },
            {
                "measure_id": "solar_pv_lfp_resilience",
                "name_en": "Hybrid Solar PV + LFP Battery Critical-Load Resilience Kit",
                "name_uk": "Гібридна СЕС + LFP акумулятор для критичного навантаження під час відключень",
                "standard_ref": "Ukrainian grid-interconnection & electrical safety rules (critical-load backup sizing)",
                "source_ref": "Rivne draft resilience kit benchmark (bundled PV + 2 kWh LFP storage per kW)",
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "units": "UAH/kW_installed",
                "unit_cost_uah": {"low": 46000.0, "mid": 56000.0, "high": 70000.0},
                "heating_savings_share": {"low": 0.0, "mid": 0.0, "high": 0.0},
                "lifetime_years": 15,
                "limitations": (
                    "Sizes electrical backup for premises critical loads (kW) only. Excludes industrial process "
                    "equipment redesign. Roof structural load check required prior to installation."
                ),
                "limitations_uk": (
                    "Розраховує резервне живлення лише для критичного навантаження приміщення (кВт). Не охоплює перепроєктування промислового технологічного обладнання. Перед монтажем потрібна перевірка несучої здатності покрівлі."
                ),
            },
            {
                "measure_id": "battery_backup_buffer",
                "name_en": "LFP Battery + Hybrid Inverter Outage Buffer (Grid-Charged)",
                "name_uk": "Акумуляторний LFP-буфер з гібридним інвертором для резервного живлення",
                "standard_ref": "Premises electrical backup & fire-safety placement guidance",
                "source_ref": "Rivne draft LFP storage benchmark (10-year cycle life reference)",
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "units": "UAH/kWh_storage",
                "unit_cost_uah": {"low": 18000.0, "mid": 23000.0, "high": 29000.0},
                "heating_savings_share": {"low": 0.0, "mid": 0.0, "high": 0.0},
                "lifetime_years": 10,
                "limitations": (
                    "Depends on grid recharging windows between scheduled outages; reduces diesel runtime without "
                    "requiring rooftop PV area."
                ),
                "limitations_uk": (
                    "Залежить від вікон заряджання від мережі між плановими відключеннями; скорочує роботу дизель-генератора без потреби в площі покрівлі для СЕС."
                ),
            },
        ],
        "financing_programmes": [
            {
                "programme_id": "energodim_package_a",
                "name_en": "Energy Efficiency Fund — Energodim (Package A: Light)",
                "name_uk": "Фонд енергоефективності — Енергодім (Пакет А: Легкий)",
                "administrator": "Energy Efficiency Fund (Фонд енергоефективності)",
                "eligible_tracks": ["residential_hoa"],
                "eligible_legal_forms": ["OSBB"],
                "excluded_legal_forms": ["ZhBK", "unregistered_hoa"],
                "indicative_grant_share": 0.40,
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "source_ref": "Energy Efficiency Fund Energodim programme reference (dated 2026-09-01)",
                "limitations": (
                    "Requires registered ОСББ (OSBB / HOA). Housing cooperatives (ЖБК / ZhBK) must verify conversion "
                    "or use municipal co-financing. Active reimbursement percentage and per-project caps must be "
                    "confirmed with the Rivne Energy Efficiency Office at application time."
                ),
                "limitations_uk": (
                    "Потрібне зареєстроване ОСББ. Житлово-будівельні кооперативи (ЖБК) мають перевірити можливість перетворення або скористатися муніципальним співфінансуванням. Чинний відсоток відшкодування та ліміти на проєкт слід підтвердити в Офісі енергоефективності Рівного під час подання заявки."
                ),
            },
            {
                "programme_id": "energodim_package_b",
                "name_en": "Energy Efficiency Fund — Energodim (Package B: Comprehensive)",
                "name_uk": "Фонд енергоефективності — Енергодім (Пакет Б: Комплексний)",
                "administrator": "Energy Efficiency Fund (Фонд енергоефективності)",
                "eligible_tracks": ["residential_hoa"],
                "eligible_legal_forms": ["OSBB"],
                "excluded_legal_forms": ["ZhBK", "unregistered_hoa"],
                "indicative_grant_share": 0.50,
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "source_ref": "Energy Efficiency Fund Energodim programme reference (dated 2026-09-01)",
                "limitations": (
                    "Requires registered ОСББ (OSBB / HOA) and certified energy audit (DSTU 9190:2022) plus envelope "
                    "compliance with DBN V.2.6-31:2021. Historical calls reached up to 70%; active wartime cap "
                    "requires Phase 2 dated confirmation."
                ),
                "limitations_uk": (
                    "Потрібні зареєстроване ОСББ і сертифікований енергоаудит (ДСТУ 9190:2022), а також відповідність огороджувальних конструкцій ДБН В.2.6-31:2021. Попередні конкурси сягали 70%; чинний ліміт воєнного часу потребує датованого підтвердження у Фазі 2."
                ),
            },
            {
                "programme_id": "rivne_municipal_cofinancing",
                "name_en": "Rivne Municipal Energy Efficiency Co-Financing Programme",
                "name_uk": "Муніципальна програма співфінансування енергоефективності Рівного",
                "administrator": "Rivne City Council / Energy Efficiency Office",
                "eligible_tracks": ["residential_hoa", "municipal_building"],
                "eligible_legal_forms": ["OSBB", "ZhBK", "municipal"],
                "excluded_legal_forms": [],
                "indicative_grant_share": 0.20,
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "source_ref": "Rivne municipal co-financing draft reference (dated 2026-09-01)",
                "limitations": (
                    "Annual municipal budget appropriation and ZhBK eligibility criteria must be confirmed against the "
                    "current Rivne City Council resolution."
                ),
                "limitations_uk": (
                    "Річні бюджетні асигнування та критерії участі ЖБК слід звірити з чинним рішенням Рівненської міської ради."
                ),
            },
            {
                "programme_id": "national_decarbonization_sme_support",
                "name_en": "Ukrainian Decarbonization & Energy-Resilience Preferential Financing",
                "name_uk": "Державна підтримка декарбонізації та енергостійкості (пільгове фінансування)",
                "administrator": "State Energy Efficiency & Decarbonization Framework (impartial, non-bank-specific)",
                "eligible_tracks": ["sme_premises", "residential_hoa", "municipal_building"],
                "eligible_legal_forms": ["SME", "OSBB", "municipal"],
                "excluded_legal_forms": [],
                "indicative_grant_share": 0.15,
                "effective_date": CATALOGUE_EFFECTIVE_DATE,
                "validation_status": VALIDATION_STATUS,
                "source_ref": "Ukrainian Decarbonization Fund / national preferential energy-resilience reference (dated 2026-09-01)",
                "limitations": (
                    "Expressed as an indicative 15% capital-equivalent support effect for preliminary modelling. "
                    "This municipal advisor does not recommend or rank commercial lenders or equipment suppliers."
                ),
                "limitations_uk": (
                    "Подано як орієнтовний ефект підтримки, еквівалентний 15% капітальних витрат, для попереднього моделювання. Цей муніципальний радник не рекомендує й не ранжує комерційних кредиторів чи постачальників обладнання."
                ),
            },
        ],
    }


def validate_sme_scope(
    track: str,
    include_industrial_process_audit: bool,
    process_audit_notes: str | None = None,
) -> None:
    if track != "sme_premises":
        return
    if include_industrial_process_audit or (
        process_audit_notes and _SME_PROCESS_AUDIT_RE.search(process_audit_notes)
    ):
        raise ValueError(
            "OUT_OF_SCOPE_SME_INDUSTRIAL_AUDIT: The Rivne SME premises track covers building envelope upgrades and "
            "critical-load backup sizing (kW) only. Industrial and production process audits (such as commercial "
            "oven thermal process optimization) are outside municipal advisory scope."
        )


# The district field is a coarse, shareable location. Street-level detail (street words, house or flat
# numbers, coordinates) is wartime OPSEC-sensitive, so it is refused rather than stored and redacted later.
_STREET_PII_RE = re.compile(
    r"""
    \b(?:street|str|st|avenue|ave|road|rd|lane|ln|blvd|boulevard|apt|apartment|flat|house|bldg|
         vul|vulytsia|vulytsya|prosp|prospekt|prov|provulok)\b\.?
    | (?<![^\W\d_])(?:вул|вулиця|вулиці|просп|проспект|пров|провулок|бульв|бульвар|пл|площа|буд|будинок|
         кв|квартира|корп|корпус|під'їзд|ул|улица|дом)(?![^\W\d_])
    | \b\d+\s*[/\\-]\s*\d+\b
    | -?\d{1,3}\.\d{3,}\s*[,;]\s*-?\d{1,3}\.\d{3,}
    """,
    re.IGNORECASE | re.VERBOSE,
)


def validate_no_street_pii(field: str, value: str | None) -> None:
    if value and _STREET_PII_RE.search(value):
        raise ValueError(
            f"STREET_PII_REJECTED: '{field}' accepts a district or neighbourhood name only. Street names, house or "
            "flat numbers and coordinates are never stored."
        )


_TRACK_REQUIRED_FIELDS: dict[str, list[str]] = {
    "residential_hoa": [
        "legal_form",
        "building_type",
        "construction_year",
        "floors",
        "floor_area_m2",
        "heating_system",
        "annual_heating_gcal",
        "has_building_itp",
    ],
    "sme_premises": [
        "building_type",
        "construction_year",
        "floors",
        "floor_area_m2",
        "heating_system",
        "critical_load_kw",
        "outage_hours_per_day",
        "diesel_generator_litres_per_month",
    ],
    "municipal_building": [
        "building_type",
        "construction_year",
        "floors",
        "floor_area_m2",
        "heating_system",
        "annual_heating_gcal",
        "has_building_itp",
    ],
}

_PROFILE_DATA_FIELDS = (
    "legal_form",
    "district",
    "optional_address",
    "building_type",
    "construction_year",
    "floors",
    "floor_area_m2",
    "apartments_count",
    "heating_system",
    "has_building_itp",
    "connected_to_municipal_ctp",
    "annual_heating_gcal",
    "annual_gas_m3",
    "annual_electricity_kwh",
    "heating_season_days_observed",
    "critical_load_kw",
    "outage_hours_per_day",
    "diesel_generator_litres_per_month",
)


def compute_completeness(track: str, fields: dict[str, dict[str, Any]]) -> tuple[int, list[str]]:
    required = _TRACK_REQUIRED_FIELDS.get(track, _TRACK_REQUIRED_FIELDS["residential_hoa"])
    missing: list[str] = []
    present = 0
    for key in required:
        rec = fields.get(key)
        val = rec.get("value") if rec else None
        prov = rec.get("provenance") if rec else None
        if key == "annual_heating_gcal" and val is None:
            # Gas or electricity bill counts as heating bill data when heating is non-district.
            alt_gas = (fields.get("annual_gas_m3") or {}).get("value")
            alt_elec = (fields.get("annual_electricity_kwh") or {}).get("value")
            if alt_gas is not None or alt_elec is not None:
                present += 1
                continue
        if val is not None and prov != "dated_reference_assumption":
            present += 1
        else:
            missing.append(key)
    score = round((present / max(1, len(required))) * 100)
    return score, missing


def build_initial_profile_fields(
    req: ProfileCreateRequest,
    *,
    allow_verified_municipal: bool,
    actor_name: str,
    now_iso: str,
) -> dict[str, dict[str, Any]]:
    fields: dict[str, dict[str, Any]] = {}
    for key in _PROFILE_DATA_FIELDS:
        val = getattr(req, key)
        if val is not None:
            fields[key] = ProfileFieldRecord(
                value=val,
                provenance="user_reported",
                user_reported_value=val,
            ).model_dump()

    if allow_verified_municipal and req.verified_municipal_fields:
        for key, val in req.verified_municipal_fields.items():
            if key not in _PROFILE_DATA_FIELDS or val is None:
                continue
            existing = fields.get(key)
            fields[key] = ProfileFieldRecord(
                value=val,
                provenance="verified_municipal_record",
                user_reported_value=existing["user_reported_value"] if existing else None,
                advisor_verified_value=val,
                advisor_note="Imported from verified municipal building registry record",
                verified_by=actor_name,
                verified_at=now_iso,
            ).model_dump()

    # Fill track-appropriate draft defaults explicitly labelled `dated_reference_assumption`
    # when critical calculation inputs are omitted so provenance remains 100% transparent.
    if "floor_area_m2" not in fields:
        default_area = 3600.0 if req.track == "residential_hoa" else (180.0 if req.track == "sme_premises" else 2200.0)
        fields["floor_area_m2"] = ProfileFieldRecord(
            value=default_area,
            provenance="dated_reference_assumption",
        ).model_dump()

    if "floors" not in fields:
        default_floors = 5 if req.track == "residential_hoa" else (1 if req.track == "sme_premises" else 3)
        fields["floors"] = ProfileFieldRecord(
            value=default_floors,
            provenance="dated_reference_assumption",
        ).model_dump()

    if "heating_system" not in fields:
        default_heat = "district_heating" if req.track != "sme_premises" else "electric"
        fields["heating_system"] = ProfileFieldRecord(
            value=default_heat,
            provenance="dated_reference_assumption",
        ).model_dump()

    if req.track == "sme_premises":
        if "critical_load_kw" not in fields:
            fields["critical_load_kw"] = ProfileFieldRecord(
                value=10.0,
                provenance="dated_reference_assumption",
            ).model_dump()
        if "outage_hours_per_day" not in fields:
            fields["outage_hours_per_day"] = ProfileFieldRecord(
                value=6.0,
                provenance="dated_reference_assumption",
            ).model_dump()

    return fields


def apply_profile_updates(
    fields: dict[str, dict[str, Any]],
    updates: dict[str, Any],
    *,
    is_advisor: bool,
    note: str | None,
    actor_name: str,
    now_iso: str,
) -> dict[str, dict[str, Any]]:
    """Apply validated field updates.

    Advisors append `advisor_verified` WITHOUT overwriting `user_reported_value`.
    When a public owner edits a previously advisor-verified field to a different value,
    the old advisor verification note is explicitly marked superseded so reports never
    display an advisor note next to an unverified owner value.
    """
    data_updates = {k: v for k, v in updates.items() if k in _PROFILE_DATA_FIELDS}
    if data_updates:
        try:
            validated = ProfileUpdatesModel.model_validate(data_updates).model_dump(exclude_unset=True)
        except ValidationError as exc:
            raise ValueError(str(exc)) from exc
    else:
        validated = {}

    updated = {k: dict(v) for k, v in fields.items()}
    for key, new_val in validated.items():
        existing = updated.get(key)
        if is_advisor:
            preserved_user_val = existing.get("user_reported_value") if existing else None
            updated[key] = ProfileFieldRecord(
                value=new_val,
                provenance="advisor_verified",
                user_reported_value=preserved_user_val,
                advisor_verified_value=new_val,
                advisor_note=note or "Verified during assisted municipal consultation",
                advisor_verification_superseded=False,
                verified_by=actor_name,
                verified_at=now_iso,
            ).model_dump()
        else:
            prev_verified = existing.get("advisor_verified_value") if existing else None
            changed_from_verified = prev_verified is not None and new_val != prev_verified
            updated[key] = ProfileFieldRecord(
                value=new_val,
                provenance="user_reported",
                user_reported_value=new_val,
                advisor_verified_value=prev_verified,
                advisor_note=None if changed_from_verified else (existing.get("advisor_note") if existing else None),
                advisor_verification_superseded=changed_from_verified,
                verified_by=None if changed_from_verified else (existing.get("verified_by") if existing else None),
                verified_at=None if changed_from_verified else (existing.get("verified_at") if existing else None),
            ).model_dump()
    return updated


def summarize_provenance(fields: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    buckets: dict[str, list[str]] = {
        "verified_municipal_record": [],
        "user_reported": [],
        "advisor_verified": [],
        "dated_reference_assumption": [],
    }
    for key, rec in sorted(fields.items()):
        tier = str(rec.get("provenance", "dated_reference_assumption"))
        buckets.setdefault(tier, []).append(key)
    return buckets


def _field_val(fields: dict[str, dict[str, Any]], key: str, default: Any = None) -> Any:
    rec = fields.get(key)
    if not rec or rec.get("value") is None:
        return default
    return rec["value"]


def _specific_heat_benchmark_kwh_m2(building_type: str | None, construction_year: int | None, track: str) -> float:
    if track == "sme_premises":
        return 130.0
    if construction_year and construction_year >= 2005:
        return 115.0
    if building_type and "brick" in building_type:
        return 145.0
    return 165.0


def _compute_inputs_hash(
    track: str,
    fields: dict[str, dict[str, Any]],
    catalogue_version: str,
    as_of: str,
    include_grant_cofinancing: bool,
    grant_share_override: float | None = None,
) -> str:
    canonical_values = {k: fields[k]["value"] for k in sorted(fields.keys())}
    payload = {
        "track": track,
        "fields": canonical_values,
        "catalogue_version": catalogue_version,
        "as_of": as_of,
        "include_grant_cofinancing": include_grant_cofinancing,
        "grant_share_override": grant_share_override,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _dbn_zone1_envelope_delta_kwh(
    *,
    area_m2: float,
    r_before: float,
    r_after: float,
    hdd: float = RIVNE_ZONE1_HDD_K_DAYS,
) -> float:
    """Transparent DBN V.2.6-31:2021 Zone I transmission heat-loss reduction: Area * (1/R0 - 1/R1) * HDD * 24 / 1000."""
    if area_m2 <= 0 or r_before <= 0 or r_after <= r_before:
        return 0.0
    return round(area_m2 * ((1.0 / r_before) - (1.0 / r_after)) * hdd * 24.0 / 1000.0, 2)


def _baseline_r_values(building_type: str | None, construction_year: int | None) -> dict[str, float]:
    if construction_year and construction_year >= 2005:
        return {"wall": 2.1, "roof": 3.2, "window": 0.62}
    if building_type and "brick" in building_type:
        return {"wall": 1.15, "roof": 1.75, "window": 0.44}
    return {"wall": 0.95, "roof": 1.60, "window": 0.42}


def run_deterministic_scenarios(
    profile: dict[str, Any],
    *,
    as_of: str | None = None,
    include_grant_cofinancing: bool = True,
    grant_share_override: float | None = None,
) -> dict[str, Any]:
    """100% deterministic DBN V.2.6-31 Zone I heat-balance & dual-payback calculation engine (zero LLM math)."""
    catalogue = build_catalogue(as_of=as_of)
    conv = catalogue["conversions_and_tariffs"]
    tariffs = conv["tariffs_uah"]
    emissions = conv["emission_factors"]
    measures_by_id = {m["measure_id"]: m for m in catalogue["measures"]}
    programmes_by_id = {p["programme_id"]: p for p in catalogue["financing_programmes"]}

    track: str = profile["track"]
    fields: dict[str, dict[str, Any]] = profile["fields"]
    legal_form = _field_val(fields, "legal_form")
    building_type = _field_val(fields, "building_type", "panel_multi_apartment")
    construction_year = _field_val(fields, "construction_year")
    floors = max(1, int(_field_val(fields, "floors", 5)))
    floor_area_m2 = float(_field_val(fields, "floor_area_m2", 3600.0))
    heating_system = str(_field_val(fields, "heating_system", "district_heating"))
    has_building_itp = _field_val(fields, "has_building_itp")
    needs_itp = (heating_system == "district_heating") and (has_building_itp is not True)
    observed_days = _field_val(fields, "heating_season_days_observed")
    connected_ctp = bool(_field_val(fields, "connected_to_municipal_ctp", False))

    # Baseline heating consumption (with explicit unit conversion & short-season normalization).
    raw_gcal = _field_val(fields, "annual_heating_gcal")
    raw_gas_m3 = _field_val(fields, "annual_gas_m3")
    raw_elec_kwh = _field_val(fields, "annual_electricity_kwh")

    baseline_provenance: ProvenanceTier = "dated_reference_assumption"
    if raw_gcal is not None and float(raw_gcal) > 0:
        norm_gcal, season_factor = normalize_heating_season(float(raw_gcal), observed_days)
        baseline_heat_kwh = gcal_to_kwh(norm_gcal)
        baseline_provenance = fields["annual_heating_gcal"]["provenance"]
        baseline_basis = (
            f"Reported {raw_gcal} Gcal/yr (normalized x{season_factor} = {norm_gcal} Gcal/yr "
            f"= {gcal_to_mwh(norm_gcal)} MWh/yr using 1 Gcal = {GCAL_TO_MWH} MWh)."
        )
        baseline_basis_uk = (
            f"Повідомлено {raw_gcal} Гкал/рік (нормалізовано ×{season_factor} = {norm_gcal} Гкал/рік "
            f"= {gcal_to_mwh(norm_gcal)} МВт·год/рік за 1 Гкал = {GCAL_TO_MWH} МВт·год)."
        )
    elif raw_gas_m3 is not None and float(raw_gas_m3) > 0:
        norm_m3, season_factor = normalize_heating_season(float(raw_gas_m3), observed_days)
        baseline_heat_kwh = gas_m3_to_kwh(norm_m3)
        baseline_provenance = fields["annual_gas_m3"]["provenance"]
        baseline_basis = (
            f"Reported {raw_gas_m3} m3/yr gas (normalized x{season_factor} = {norm_m3} m3/yr "
            f"= {baseline_heat_kwh:.0f} kWh/yr using {NATURAL_GAS_KWH_PER_M3} kWh/m3)."
        )
        baseline_basis_uk = (
            f"Повідомлено {raw_gas_m3} м³/рік газу (нормалізовано ×{season_factor} = {norm_m3} м³/рік "
            f"= {baseline_heat_kwh:.0f} кВт·год/рік за {NATURAL_GAS_KWH_PER_M3} кВт·год/м³)."
        )
    elif raw_elec_kwh is not None and float(raw_elec_kwh) > 0 and heating_system == "electric":
        norm_elec, season_factor = normalize_heating_season(float(raw_elec_kwh), observed_days)
        baseline_heat_kwh = round(norm_elec * 0.65, 2)
        baseline_provenance = fields["annual_electricity_kwh"]["provenance"]
        baseline_basis = (
            f"Estimated 65% space-heating share of {raw_elec_kwh} kWh/yr electricity "
            f"(normalized x{season_factor} = {baseline_heat_kwh:.0f} kWh/yr)."
        )
        baseline_basis_uk = (
            f"Оцінено 65% частки опалення в {raw_elec_kwh} кВт·год/рік електроенергії "
            f"(нормалізовано ×{season_factor} = {baseline_heat_kwh:.0f} кВт·год/рік)."
        )
    else:
        season_factor = 1.0
        bench = _specific_heat_benchmark_kwh_m2(building_type, construction_year, track)
        baseline_heat_kwh = round(floor_area_m2 * bench, 2)
        baseline_basis = (
            f"Dated reference assumption: {floor_area_m2:.0f} m2 x {bench:.0f} kWh/m2*yr benchmark "
            f"= {baseline_heat_kwh:.0f} kWh/yr ({baseline_heat_kwh / GCAL_TO_KWH:.1f} Gcal/yr)."
        )
        baseline_basis_uk = (
            f"Датоване припущення: {floor_area_m2:.0f} м² × {bench:.0f} кВт·год/м²·рік (еталон) "
            f"= {baseline_heat_kwh:.0f} кВт·год/рік ({baseline_heat_kwh / GCAL_TO_KWH:.1f} Гкал/рік)."
        )

    baseline_heat_gcal = round(baseline_heat_kwh / GCAL_TO_KWH, 2)

    # Owner vs Municipal heat unit prices (UAH per kWh thermal).
    if heating_system == "district_heating":
        owner_heat_uah_per_kwh = tariffs["district_heating_regulated_per_gcal"] / GCAL_TO_KWH
        municipal_heat_uah_per_kwh = tariffs["district_heating_actual_municipal_cost_per_gcal"] / GCAL_TO_KWH
        heat_co2_kg_per_kwh = emissions["co2_kg_per_kwh_district_heat"]
    elif heating_system == "individual_gas":
        gas_price = (
            tariffs["natural_gas_commercial_per_m3"]
            if track == "sme_premises"
            else tariffs["natural_gas_residential_per_m3"]
        )
        owner_heat_uah_per_kwh = gas_price / NATURAL_GAS_KWH_PER_M3
        municipal_heat_uah_per_kwh = tariffs["natural_gas_commercial_per_m3"] / NATURAL_GAS_KWH_PER_M3
        heat_co2_kg_per_kwh = emissions["co2_kg_per_kwh_gas"]
    else:
        owner_heat_uah_per_kwh = (
            tariffs["electricity_sme_per_kwh"]
            if track == "sme_premises"
            else tariffs["electricity_residential_per_kwh"]
        )
        municipal_heat_uah_per_kwh = tariffs["electricity_sme_per_kwh"]
        heat_co2_kg_per_kwh = emissions["co2_kg_per_kwh_grid_electricity"]

    # Geometry & DBN V.2.6-31:2021 Zone I envelope heat-balance delta calculations (transparent, deterministic).
    roof_area_m2 = round(floor_area_m2 / floors, 1)
    facade_area_m2 = round(floor_area_m2 * (0.48 if floors >= 5 else 0.72), 1)
    common_window_area_m2 = round(floor_area_m2 * (0.045 if track != "sme_premises" else 0.11), 1)

    r_before = _baseline_r_values(building_type, construction_year)
    wall_delta_kwh = _dbn_zone1_envelope_delta_kwh(
        area_m2=facade_area_m2, r_before=r_before["wall"], r_after=DBN_ZONE1_R_TARGETS["wall"]
    )
    roof_delta_kwh = _dbn_zone1_envelope_delta_kwh(
        area_m2=roof_area_m2, r_before=r_before["roof"], r_after=DBN_ZONE1_R_TARGETS["roof"]
    )
    win_delta_kwh = _dbn_zone1_envelope_delta_kwh(
        area_m2=common_window_area_m2, r_before=r_before["window"], r_after=DBN_ZONE1_R_TARGETS["window"]
    )
    specific_heat_before_kwh_m2 = round(baseline_heat_kwh / max(1.0, floor_area_m2), 1)

    # Diesel backup baseline (if reported).
    diesel_l_month = float(_field_val(fields, "diesel_generator_litres_per_month") or 0.0)
    diesel_l_year = round(diesel_l_month * 12.0, 1)
    diesel_kwh_year = diesel_litres_to_kwh(diesel_l_year)
    diesel_price = tariffs["diesel_per_litre"]

    def _triple(low: float, mid: float, high: float) -> RangeTriple:
        return RangeTriple(low=round(low, 2), mid=round(mid, 2), high=round(high, 2))

    def _band(mid_val: float, *, max_cap: float | None = None, spread: float = 0.16) -> RangeTriple:
        capped_mid = min(mid_val, max_cap) if max_cap is not None else mid_val
        low_v = max(0.0, capped_mid * (1.0 - spread))
        high_v = capped_mid * (1.0 + spread)
        if max_cap is not None:
            high_v = min(high_v, max_cap)
        return _triple(low_v, capped_mid, high_v)

    def _resolve_grant(default_share: float) -> float:
        if not include_grant_cofinancing:
            return 0.0
        if grant_share_override is not None:
            return round(float(grant_share_override), 4)
        return default_share

    def _grant_basis(prefix: str, grant_share: float) -> str:
        if grant_share <= 0:
            return f"{prefix} (no grant co-financing applied)"
        return f"{prefix} (after indicative {int(round(grant_share * 100))}% support)"

    def _measure_refs(measure_ids: list[str]) -> list[str]:
        return [
            f"{m}: {measures_by_id[m]['source_ref']} ({measures_by_id[m]['standard_ref']})"
            for m in measure_ids
            if m in measures_by_id
        ]

    scenarios: list[dict[str, Any]] = []

    if track == "sme_premises":
        critical_kw = float(_field_val(fields, "critical_load_kw") or 10.0)
        outage_h_day = float(_field_val(fields, "outage_hours_per_day") or 6.0)
        elec_tariff = tariffs["electricity_sme_per_kwh"]
        decarb_share = programmes_by_id["national_decarbonization_sme_support"]["indicative_grant_share"]

        # Scenario 1: SME Premises Envelope & Window Efficiency (DBN V.2.6-31 Zone I heat balance; excludes industrial process)
        wall_m = measures_by_id["wall_insulation_dbn_2021"]
        win_m = measures_by_id["windows_low_e"]
        s1_capex = _triple(
            facade_area_m2 * wall_m["unit_cost_uah"]["low"] + common_window_area_m2 * win_m["unit_cost_uah"]["low"],
            facade_area_m2 * wall_m["unit_cost_uah"]["mid"] + common_window_area_m2 * win_m["unit_cost_uah"]["mid"],
            facade_area_m2 * wall_m["unit_cost_uah"]["high"] + common_window_area_m2 * win_m["unit_cost_uah"]["high"],
        )
        s1_grant = _resolve_grant(decarb_share)
        s1_net = _triple(
            s1_capex.low * (1 - s1_grant),
            s1_capex.mid * (1 - s1_grant),
            s1_capex.high * (1 - s1_grant),
        )
        s1_mid_kwh = min(baseline_heat_kwh * 0.65, wall_delta_kwh + win_delta_kwh)
        s1_save_kwh = _band(s1_mid_kwh, max_cap=baseline_heat_kwh * 0.72)
        s1_save_owner_uah = _triple(
            s1_save_kwh.low * owner_heat_uah_per_kwh,
            s1_save_kwh.mid * owner_heat_uah_per_kwh,
            s1_save_kwh.high * owner_heat_uah_per_kwh,
        )
        s1_save_muni_uah = _triple(
            s1_save_kwh.low * municipal_heat_uah_per_kwh,
            s1_save_kwh.mid * municipal_heat_uah_per_kwh,
            s1_save_kwh.high * municipal_heat_uah_per_kwh,
        )
        scenarios.append(
            {
                "scenario_id": "sme_envelope_efficiency",
                "title_en": "Premises Envelope & Low-E Windows (DBN V.2.6-31:2021)",
                "title_uk": "Утеплення огороджувальних конструкцій приміщення та вікон (ДБН В.2.6-31:2021)",
                "measures": ["wall_insulation_dbn_2021", "windows_low_e"],
                "source_refs": _measure_refs(["wall_insulation_dbn_2021", "windows_low_e"]),
                "measure_lifetime_years": 25,
                "capex_uah": s1_capex.model_dump(),
                "net_capex_after_grant_uah": s1_net.model_dump(),
                "indicative_grant_share": s1_grant,
                "eligible_financing": ["national_decarbonization_sme_support"],
                "legal_form_eligibility_note": (
                    "SME premises track: eligible for state decarbonization/resilience preferential financing. "
                    "Covers premises envelope only; industrial production process equipment is excluded."
                ),
                "legal_form_eligibility_note_uk": (
                    "Трек приміщень МСП: доступне державне пільгове фінансування декарбонізації та енергостійкості. "
                    "Охоплює лише огороджувальні конструкції приміщення; виробниче обладнання поза межами аудиту."
                ),
                "heat_balance_breakdown": {
                    "method": "DBN V.2.6-31:2021 Zone I transmission heat balance (HDD=3650 K*days)",
                    "hdd_k_days": RIVNE_ZONE1_HDD_K_DAYS,
                    "r_before": r_before,
                    "r_target": DBN_ZONE1_R_TARGETS,
                    "wall_delta_kwh": wall_delta_kwh,
                    "windows_delta_kwh": win_delta_kwh,
                    "capped_savings_kwh": s1_save_kwh.mid,
                    "specific_heat_before_kwh_m2": specific_heat_before_kwh_m2,
                    "specific_heat_after_kwh_m2": round(max(0.0, (baseline_heat_kwh - s1_save_kwh.mid) / max(1.0, floor_area_m2)), 1),
                    "geometry_basis": "BUILT_SYNTHETIC floor-area ratios (draft pending Energy Efficiency Office validation)",
                },
                "annual_energy_savings_kwh": s1_save_kwh.model_dump(),
                "annual_heating_savings_gcal": _triple(
                    s1_save_kwh.low / GCAL_TO_KWH,
                    s1_save_kwh.mid / GCAL_TO_KWH,
                    s1_save_kwh.high / GCAL_TO_KWH,
                ).model_dump(),
                "annual_owner_savings_uah": s1_save_owner_uah.model_dump(),
                "annual_municipal_savings_uah": s1_save_muni_uah.model_dump(),
                "annual_co2_reduction_tonnes": _triple(
                    s1_save_kwh.low * heat_co2_kg_per_kwh / 1000.0,
                    s1_save_kwh.mid * heat_co2_kg_per_kwh / 1000.0,
                    s1_save_kwh.high * heat_co2_kg_per_kwh / 1000.0,
                ).model_dump(),
                "outage_autonomy_hours": None,
                "owner_payback_years": compute_payback_range(
                    s1_capex, s1_save_owner_uah, 25, "Owner commercial tariff (gross, before support)"
                ).model_dump(),
                "owner_payback_after_grant_years": compute_payback_range(
                    s1_net, s1_save_owner_uah, 25, _grant_basis("Owner commercial tariff", s1_grant)
                ).model_dump(),
                "municipal_fiscal_payback_years": compute_payback_range(
                    s1_capex, s1_save_muni_uah, 25, "Unsubsidized commercial/municipal energy cost basis"
                ).model_dump(),
            }
        )

        # Scenario 2: Hybrid Solar PV + LFP Battery Backup replacing Diesel Generator (Critical Load kW)
        pv_m = measures_by_id["solar_pv_lfp_resilience"]
        sized_kw = round(max(3.0, critical_kw * 1.25), 1)
        storage_kwh = round(sized_kw * 2.0, 1)
        s2_capex = _triple(
            sized_kw * pv_m["unit_cost_uah"]["low"],
            sized_kw * pv_m["unit_cost_uah"]["mid"],
            sized_kw * pv_m["unit_cost_uah"]["high"],
        )
        s2_grant = _resolve_grant(decarb_share)
        s2_net = _triple(
            s2_capex.low * (1 - s2_grant),
            s2_capex.mid * (1 - s2_grant),
            s2_capex.high * (1 - s2_grant),
        )
        pv_gen_kwh = _triple(sized_kw * 950.0, sized_kw * 1050.0, sized_kw * 1150.0)
        eff_diesel_l_yr = diesel_l_year if diesel_l_year > 0 else round(critical_kw * 0.55 * outage_h_day * 160 / DIESEL_GENERATOR_KWH_PER_LITRE, 1)
        displaced_diesel_l = _triple(eff_diesel_l_yr * 0.55, eff_diesel_l_yr * 0.72, eff_diesel_l_yr * 0.85)
        grid_offset_kwh = _triple(
            max(0.0, pv_gen_kwh.low - diesel_litres_to_kwh(displaced_diesel_l.low)),
            max(0.0, pv_gen_kwh.mid - diesel_litres_to_kwh(displaced_diesel_l.mid)),
            max(0.0, pv_gen_kwh.high - diesel_litres_to_kwh(displaced_diesel_l.high)),
        )
        s2_save_owner_uah = _triple(
            displaced_diesel_l.low * diesel_price["low"] + grid_offset_kwh.low * elec_tariff,
            displaced_diesel_l.mid * diesel_price["mid"] + grid_offset_kwh.mid * elec_tariff,
            displaced_diesel_l.high * diesel_price["high"] + grid_offset_kwh.high * elec_tariff,
        )
        autonomy_s2 = _triple(
            (storage_kwh * 0.85) / max(1.0, critical_kw * 0.85),
            (storage_kwh * 0.85 * 1.35) / max(1.0, critical_kw * 0.65),
            (storage_kwh * 0.85 * 1.85) / max(1.0, critical_kw * 0.50),
        )
        s2_co2 = _triple(
            (displaced_diesel_l.low * emissions["co2_kg_per_litre_diesel"] + grid_offset_kwh.low * emissions["co2_kg_per_kwh_grid_electricity"]) / 1000.0,
            (displaced_diesel_l.mid * emissions["co2_kg_per_litre_diesel"] + grid_offset_kwh.mid * emissions["co2_kg_per_kwh_grid_electricity"]) / 1000.0,
            (displaced_diesel_l.high * emissions["co2_kg_per_litre_diesel"] + grid_offset_kwh.high * emissions["co2_kg_per_kwh_grid_electricity"]) / 1000.0,
        )
        scenarios.append(
            {
                "scenario_id": "sme_hybrid_pv_lfp_backup",
                "title_en": f"Hybrid Solar PV + LFP Backup ({sized_kw} kW / {storage_kwh} kWh) Replacing Diesel",
                "title_uk": f"Гібридна СЕС + LFP резерв ({sized_kw} кВт / {storage_kwh} кВт·год) замість дизельного генератора",
                "measures": ["solar_pv_lfp_resilience"],
                "source_refs": _measure_refs(["solar_pv_lfp_resilience"]),
                "measure_lifetime_years": 15,
                "capex_uah": s2_capex.model_dump(),
                "net_capex_after_grant_uah": s2_net.model_dump(),
                "indicative_grant_share": s2_grant,
                "eligible_financing": ["national_decarbonization_sme_support"],
                "legal_form_eligibility_note": (
                    f"Sized to {critical_kw} kW premises critical load (displacing ~{displaced_diesel_l.mid:.0f} L/yr diesel "
                    f"at {DIESEL_GENERATOR_KWH_PER_LITRE} kWh/L). Excludes industrial oven process redesign."
                ),
                "legal_form_eligibility_note_uk": (
                    f"Розраховано на критичне навантаження приміщення {critical_kw} кВт (заміщує ~{displaced_diesel_l.mid:.0f} л/рік дизелю "
                    f"при {DIESEL_GENERATOR_KWH_PER_LITRE} кВт·год/л). Виробничі печі не включено."
                ),
                "annual_energy_savings_kwh": pv_gen_kwh.model_dump(),
                "annual_heating_savings_gcal": _triple(0.0, 0.0, 0.0).model_dump(),
                "annual_owner_savings_uah": s2_save_owner_uah.model_dump(),
                "annual_municipal_savings_uah": s2_save_owner_uah.model_dump(),
                "annual_co2_reduction_tonnes": s2_co2.model_dump(),
                "outage_autonomy_hours": autonomy_s2.model_dump(),
                "owner_payback_years": compute_payback_range(
                    s2_capex, s2_save_owner_uah, 15, "Displaced diesel fuel + commercial grid offset (gross)"
                ).model_dump(),
                "owner_payback_after_grant_years": compute_payback_range(
                    s2_net, s2_save_owner_uah, 15, _grant_basis("Displaced diesel fuel + grid offset", s2_grant)
                ).model_dump(),
                "municipal_fiscal_payback_years": compute_payback_range(
                    s2_capex, s2_save_owner_uah, 15, "Systemwide unsubsidized fuel & grid cost avoidance"
                ).model_dump(),
            }
        )

        # Scenario 3: LFP Battery-Only Outage Buffer (Grid-Charged)
        bat_m = measures_by_id["battery_backup_buffer"]
        buf_kwh = round(max(10.0, critical_kw * min(6.0, max(2.0, outage_h_day * 0.75))), 1)
        s3_capex = _triple(
            buf_kwh * bat_m["unit_cost_uah"]["low"],
            buf_kwh * bat_m["unit_cost_uah"]["mid"],
            buf_kwh * bat_m["unit_cost_uah"]["high"],
        )
        s3_grant = _resolve_grant(decarb_share)
        s3_net = _triple(
            s3_capex.low * (1 - s3_grant),
            s3_capex.mid * (1 - s3_grant),
            s3_capex.high * (1 - s3_grant),
        )
        buf_displaced_l = _triple(eff_diesel_l_yr * 0.40, eff_diesel_l_yr * 0.55, eff_diesel_l_yr * 0.70)
        buf_kwh_yr = _triple(
            diesel_litres_to_kwh(buf_displaced_l.low),
            diesel_litres_to_kwh(buf_displaced_l.mid),
            diesel_litres_to_kwh(buf_displaced_l.high),
        )
        s3_save_owner_uah = _triple(
            max(0.0, buf_displaced_l.low * diesel_price["low"] - (buf_kwh_yr.low / 0.88) * elec_tariff),
            max(0.0, buf_displaced_l.mid * diesel_price["mid"] - (buf_kwh_yr.mid / 0.88) * elec_tariff),
            max(0.0, buf_displaced_l.high * diesel_price["high"] - (buf_kwh_yr.high / 0.88) * elec_tariff),
        )
        autonomy_s3 = _triple(
            (buf_kwh * 0.85) / max(1.0, critical_kw * 0.90),
            (buf_kwh * 0.85) / max(1.0, critical_kw * 0.70),
            (buf_kwh * 0.85) / max(1.0, critical_kw * 0.55),
        )
        s3_co2 = _triple(
            max(0.0, (buf_displaced_l.low * emissions["co2_kg_per_litre_diesel"] - (buf_kwh_yr.low / 0.88) * emissions["co2_kg_per_kwh_grid_electricity"]) / 1000.0),
            max(0.0, (buf_displaced_l.mid * emissions["co2_kg_per_litre_diesel"] - (buf_kwh_yr.mid / 0.88) * emissions["co2_kg_per_kwh_grid_electricity"]) / 1000.0),
            max(0.0, (buf_displaced_l.high * emissions["co2_kg_per_litre_diesel"] - (buf_kwh_yr.high / 0.88) * emissions["co2_kg_per_kwh_grid_electricity"]) / 1000.0),
        )
        scenarios.append(
            {
                "scenario_id": "sme_battery_outage_buffer",
                "title_en": f"LFP Battery-Only Outage Buffer ({buf_kwh} kWh Grid-Charged)",
                "title_uk": f"Акумуляторний LFP-буфер ({buf_kwh} кВт·год, зарядка від мережі)",
                "measures": ["battery_backup_buffer"],
                "source_refs": _measure_refs(["battery_backup_buffer"]),
                "measure_lifetime_years": 10,
                "capex_uah": s3_capex.model_dump(),
                "net_capex_after_grant_uah": s3_net.model_dump(),
                "indicative_grant_share": s3_grant,
                "eligible_financing": ["national_decarbonization_sme_support"],
                "legal_form_eligibility_note": (
                    "Lower-capex resilience option when roof PV is unavailable; net fuel savings equal diesel cost "
                    "minus grid recharge cost."
                ),
                "legal_form_eligibility_note_uk": (
                    "Менш капіталомісткий варіант резервування без дахової СЕС; чиста економія дорівнює вартості "
                    "заміщеного дизельного пального мінус вартість зарядки від мережі."
                ),
                "annual_energy_savings_kwh": buf_kwh_yr.model_dump(),
                "annual_heating_savings_gcal": _triple(0.0, 0.0, 0.0).model_dump(),
                "annual_owner_savings_uah": s3_save_owner_uah.model_dump(),
                "annual_municipal_savings_uah": s3_save_owner_uah.model_dump(),
                "annual_co2_reduction_tonnes": s3_co2.model_dump(),
                "outage_autonomy_hours": autonomy_s3.model_dump(),
                "owner_payback_years": compute_payback_range(
                    s3_capex, s3_save_owner_uah, 10, "Net diesel-vs-grid fuel spread (gross)"
                ).model_dump(),
                "owner_payback_after_grant_years": compute_payback_range(
                    s3_net, s3_save_owner_uah, 10, _grant_basis("Net diesel-vs-grid fuel spread", s3_grant)
                ).model_dump(),
                "municipal_fiscal_payback_years": compute_payback_range(
                    s3_capex, s3_save_owner_uah, 10, "Unsubsidized fuel displacement basis"
                ).model_dump(),
            }
        )
    else:
        # Residential HOA (OSBB / ZhBK) and Municipal Building track
        itp_m = measures_by_id["itp_weather_compensation"]
        win_m = measures_by_id["windows_low_e"]
        wall_m = measures_by_id["wall_insulation_dbn_2021"]
        roof_m = measures_by_id["roof_attic_insulation"]
        bat_m = measures_by_id["battery_backup_buffer"]

        is_osbb = legal_form == "OSBB"
        is_zhbk = legal_form == "ZhBK"
        muni_share = programmes_by_id["rivne_municipal_cofinancing"]["indicative_grant_share"]
        pkg_a_grant_raw = programmes_by_id["energodim_package_a"]["indicative_grant_share"] if is_osbb else (muni_share if is_zhbk or track == "municipal_building" else 0.0)
        pkg_b_grant_raw = programmes_by_id["energodim_package_b"]["indicative_grant_share"] if is_osbb else (muni_share if is_zhbk or track == "municipal_building" else 0.0)

        itp_capex = (
            _triple(
                max(450000.0, floor_area_m2 * itp_m["unit_cost_uah"]["low"]),
                max(620000.0, floor_area_m2 * itp_m["unit_cost_uah"]["mid"]),
                max(820000.0, floor_area_m2 * itp_m["unit_cost_uah"]["high"]),
            )
            if needs_itp
            else _triple(0.0, 0.0, 0.0)
        )
        itp_status_note_en = (
            "Building-owned ІТП included (municipal ЦТП untouched)."
            if needs_itp
            else (
                "Existing building-owned ІТП reported (has_building_itp=true); duplicate ITP capex omitted."
                if has_building_itp is True
                else f"Heating system is '{heating_system}'; district-heating ITP omitted."
            )
        )
        itp_status_note_uk = (
            "Включено будинковий ІТП (муніципальний ЦТП не зачіпається)."
            if needs_itp
            else (
                "У будівлі вже встановлено будинковий ІТП; дублюючі витрати на ІТП виключено."
                if has_building_itp is True
                else f"Система опалення '{heating_system}'; будинковий ІТП централізованого опалення не застосовується."
            )
        )

        win_capex = _triple(
            common_window_area_m2 * win_m["unit_cost_uah"]["low"],
            common_window_area_m2 * win_m["unit_cost_uah"]["mid"],
            common_window_area_m2 * win_m["unit_cost_uah"]["high"],
        )
        wall_capex = _triple(
            facade_area_m2 * wall_m["unit_cost_uah"]["low"],
            facade_area_m2 * wall_m["unit_cost_uah"]["mid"],
            facade_area_m2 * wall_m["unit_cost_uah"]["high"],
        )
        roof_capex = _triple(
            roof_area_m2 * roof_m["unit_cost_uah"]["low"],
            roof_area_m2 * roof_m["unit_cost_uah"]["mid"],
            roof_area_m2 * roof_m["unit_cost_uah"]["high"],
        )

        # Scenario 1: Package A Quick Wins (Building-Owned ITP when needed + Common Windows; or Roof + Common Windows if ITP already present)
        if needs_itp:
            a_measures = ["itp_weather_compensation", "windows_low_e"]
            a_title_en = "Package A Quick Wins (Building-Owned ITP + Common Windows)"
            a_title_uk = "Пакет А: Швидкі заходи (будинковий ІТП + вікна у місцях загального користування)"
            a_capex = _triple(itp_capex.low + win_capex.low, itp_capex.mid + win_capex.mid, itp_capex.high + win_capex.high)
            a_itp_delta = round(max(0.0, baseline_heat_kwh - win_delta_kwh) * 0.16, 2)
            a_mid_kwh = win_delta_kwh + a_itp_delta
            a_save_kwh = _band(a_mid_kwh, max_cap=baseline_heat_kwh * 0.45)
            a_hb = {
                "method": "DBN V.2.6-31:2021 Zone I window heat balance + 16% ITP weather-compensation share",
                "hdd_k_days": RIVNE_ZONE1_HDD_K_DAYS,
                "r_before": r_before,
                "r_target": DBN_ZONE1_R_TARGETS,
                "windows_delta_kwh": win_delta_kwh,
                "itp_delta_kwh": a_itp_delta,
                "capped_savings_kwh": a_save_kwh.mid,
                "specific_heat_before_kwh_m2": specific_heat_before_kwh_m2,
                "specific_heat_after_kwh_m2": round(max(0.0, (baseline_heat_kwh - a_save_kwh.mid) / max(1.0, floor_area_m2)), 1),
                "geometry_basis": "BUILT_SYNTHETIC floor-area ratios (draft pending Energy Efficiency Office validation)",
            }
        else:
            a_measures = ["roof_attic_insulation", "windows_low_e"]
            a_title_en = "Package A Quick Wins (Roof Insulation + Common Windows; ITP Not Needed)"
            a_title_uk = "Пакет А: Швидкі заходи (утеплення даху + вікна; ІТП не потрібен)"
            a_capex = _triple(roof_capex.low + win_capex.low, roof_capex.mid + win_capex.mid, roof_capex.high + win_capex.high)
            a_mid_kwh = roof_delta_kwh + win_delta_kwh
            a_save_kwh = _band(a_mid_kwh, max_cap=baseline_heat_kwh * 0.45)
            a_hb = {
                "method": "DBN V.2.6-31:2021 Zone I roof + window heat balance (ITP omitted)",
                "hdd_k_days": RIVNE_ZONE1_HDD_K_DAYS,
                "r_before": r_before,
                "r_target": DBN_ZONE1_R_TARGETS,
                "roof_delta_kwh": roof_delta_kwh,
                "windows_delta_kwh": win_delta_kwh,
                "itp_delta_kwh": 0.0,
                "capped_savings_kwh": a_save_kwh.mid,
                "specific_heat_before_kwh_m2": specific_heat_before_kwh_m2,
                "specific_heat_after_kwh_m2": round(max(0.0, (baseline_heat_kwh - a_save_kwh.mid) / max(1.0, floor_area_m2)), 1),
                "geometry_basis": "BUILT_SYNTHETIC floor-area ratios (draft pending Energy Efficiency Office validation)",
            }

        a_grant = _resolve_grant(pkg_a_grant_raw)
        a_net = _triple(a_capex.low * (1 - a_grant), a_capex.mid * (1 - a_grant), a_capex.high * (1 - a_grant))
        a_owner_uah = _triple(
            a_save_kwh.low * owner_heat_uah_per_kwh,
            a_save_kwh.mid * owner_heat_uah_per_kwh,
            a_save_kwh.high * owner_heat_uah_per_kwh,
        )
        a_muni_uah = _triple(
            a_save_kwh.low * municipal_heat_uah_per_kwh,
            a_save_kwh.mid * municipal_heat_uah_per_kwh,
            a_save_kwh.high * municipal_heat_uah_per_kwh,
        )
        a_elig = ["energodim_package_a", "rivne_municipal_cofinancing"] if is_osbb else ["rivne_municipal_cofinancing"]
        a_elig_note = (
            f"Registered ОСББ (OSBB): eligible for Energodim Package A (indicative {int(round(a_grant * 100))}%; confirm active cap in Phase 2) "
            f"plus Rivne municipal co-financing. {itp_status_note_en}"
            if is_osbb
            else (
                f"{ZHBK_SCOPE_NOTICE} {itp_status_note_en}"
                if is_zhbk
                else f"Municipal/unregistered building: Energodim requires registered ОСББ; modelled with municipal co-financing. {itp_status_note_en}"
            )
        )
        a_elig_note_uk = (
            f"Зареєстроване ОСББ: має право на участь у програмі Енергодім (Пакет А, орієнтовно {int(round(a_grant * 100))}%) "
            f"та муніципальному співфінансуванні Рівного. {itp_status_note_uk}"
            if is_osbb
            else (
                f"ЖБК автоматично не підпадають під гранти Енергодім (потрібен статус ОСББ); перевірте умови муніципального співфінансування. {itp_status_note_uk}"
                if is_zhbk
                else f"Комунальна або незареєстрована будівля: фінансування через муніципальну програму співфінансування. {itp_status_note_uk}"
            )
        )
        scenarios.append(
            {
                "scenario_id": "package_a_quick_wins",
                "title_en": a_title_en,
                "title_uk": a_title_uk,
                "measures": a_measures,
                "source_refs": _measure_refs(a_measures),
                "measure_lifetime_years": 15,
                "capex_uah": a_capex.model_dump(),
                "net_capex_after_grant_uah": a_net.model_dump(),
                "indicative_grant_share": a_grant,
                "eligible_financing": a_elig,
                "legal_form_eligibility_note": a_elig_note,
                "legal_form_eligibility_note_uk": a_elig_note_uk,
                "heat_balance_breakdown": a_hb,
                "annual_energy_savings_kwh": a_save_kwh.model_dump(),
                "annual_heating_savings_gcal": _triple(
                    a_save_kwh.low / GCAL_TO_KWH,
                    a_save_kwh.mid / GCAL_TO_KWH,
                    a_save_kwh.high / GCAL_TO_KWH,
                ).model_dump(),
                "annual_owner_savings_uah": a_owner_uah.model_dump(),
                "annual_municipal_savings_uah": a_muni_uah.model_dump(),
                "annual_co2_reduction_tonnes": _triple(
                    a_save_kwh.low * heat_co2_kg_per_kwh / 1000.0,
                    a_save_kwh.mid * heat_co2_kg_per_kwh / 1000.0,
                    a_save_kwh.high * heat_co2_kg_per_kwh / 1000.0,
                ).model_dump(),
                "outage_autonomy_hours": None,
                "owner_payback_years": compute_payback_range(
                    a_capex, a_owner_uah, 15, "Owner regulated tariff (gross, before grant)"
                ).model_dump(),
                "owner_payback_after_grant_years": compute_payback_range(
                    a_net, a_owner_uah, 15, _grant_basis("Owner regulated tariff", a_grant)
                ).model_dump(),
                "municipal_fiscal_payback_years": compute_payback_range(
                    a_capex,
                    a_muni_uah,
                    15,
                    "Municipal fiscal payback at actual unsubsidized heat cost (3850 UAH/Gcal draft)",
                ).model_dump(),
            }
        )

        # Scenario 2: Package B Deep Thermal Retrofit (DBN V.2.6-31:2021 Wall + Roof + Windows + optional Building-Owned ITP)
        b_measures = ["wall_insulation_dbn_2021", "roof_attic_insulation", "windows_low_e"] + (
            ["itp_weather_compensation"] if needs_itp else []
        )
        b_capex = _triple(
            wall_capex.low + roof_capex.low + win_capex.low + itp_capex.low,
            wall_capex.mid + roof_capex.mid + win_capex.mid + itp_capex.mid,
            wall_capex.high + roof_capex.high + win_capex.high + itp_capex.high,
        )
        b_grant = _resolve_grant(pkg_b_grant_raw)
        b_net = _triple(b_capex.low * (1 - b_grant), b_capex.mid * (1 - b_grant), b_capex.high * (1 - b_grant))
        envelope_total_kwh = wall_delta_kwh + roof_delta_kwh + win_delta_kwh
        b_itp_delta = round(max(0.0, baseline_heat_kwh - envelope_total_kwh) * 0.16, 2) if needs_itp else 0.0
        b_mid_kwh = min(baseline_heat_kwh * 0.68, envelope_total_kwh + b_itp_delta)
        b_save_kwh = _band(b_mid_kwh, max_cap=baseline_heat_kwh * 0.72)
        b_owner_uah = _triple(
            b_save_kwh.low * owner_heat_uah_per_kwh,
            b_save_kwh.mid * owner_heat_uah_per_kwh,
            b_save_kwh.high * owner_heat_uah_per_kwh,
        )
        b_muni_uah = _triple(
            b_save_kwh.low * municipal_heat_uah_per_kwh,
            b_save_kwh.mid * municipal_heat_uah_per_kwh,
            b_save_kwh.high * municipal_heat_uah_per_kwh,
        )
        b_elig = ["energodim_package_b", "rivne_municipal_cofinancing"] if is_osbb else ["rivne_municipal_cofinancing"]
        b_elig_note = (
            f"Registered ОСББ (OSBB): eligible for Energodim Package B (indicative {int(round(b_grant * 100))}%, historically up to 70%; "
            f"confirm active wartime ceiling in Phase 2). {itp_status_note_en} Notice how municipal fiscal payback is substantially faster "
            "than subsidized residential tariff payback."
            if is_osbb
            else (
                f"{ZHBK_SCOPE_NOTICE} {itp_status_note_en}"
                if is_zhbk
                else f"Municipal building budget / co-financing route; preliminary DBN V.2.6-31:2021 Zone I envelope R-value screening (full compliance requires certified energy audit and detailed design). {itp_status_note_en}"
            )
        )
        b_elig_note_uk = (
            f"Зареєстроване ОСББ: має право на участь у програмі Енергодім (Пакет Б, орієнтовно {int(round(b_grant * 100))}%, історично до 70%). "
            f"{itp_status_note_uk} Муніципальна фіскальна окупність суттєво швидша за окупність при субсидованому тарифі."
            if is_osbb
            else (
                f"ЖБК потребує підтвердження муніципального співфінансування або перетворення на ОСББ. {itp_status_note_uk}"
                if is_zhbk
                else f"Фінансування з муніципального бюджету та співфінансування; попередня оцінка за цільовими значеннями R ДБН В.2.6-31:2021 (повна відповідність підтверджується сертифікованим енергоаудитом і проєктом). {itp_status_note_uk}"
            )
        )
        scenarios.append(
            {
                "scenario_id": "package_b_deep_retrofit",
                "title_en": (
                    "Package B Deep Thermal Retrofit (DBN V.2.6-31:2021 Envelope + Building-Owned ITP)"
                    if needs_itp
                    else "Package B Deep Thermal Retrofit (DBN V.2.6-31:2021 Envelope Targets; ITP Not Needed)"
                ),
                "title_uk": (
                    "Пакет Б: Комплексна термомодернізація (ДБН В.2.6-31:2021 + будинковий ІТП)"
                    if needs_itp
                    else "Пакет Б: Комплексна термомодернізація (ДБН В.2.6-31:2021; ІТП не потрібен)"
                ),
                "measures": b_measures,
                "source_refs": _measure_refs(b_measures),
                "measure_lifetime_years": 25,
                "capex_uah": b_capex.model_dump(),
                "net_capex_after_grant_uah": b_net.model_dump(),
                "indicative_grant_share": b_grant,
                "eligible_financing": b_elig,
                "legal_form_eligibility_note": b_elig_note,
                "legal_form_eligibility_note_uk": b_elig_note_uk,
                "heat_balance_breakdown": {
                    "method": "DBN V.2.6-31:2021 Zone I simplified degree-day envelope transmission delta (HDD=3650 K*days)",
                    "hdd_k_days": RIVNE_ZONE1_HDD_K_DAYS,
                    "r_before": r_before,
                    "r_target": DBN_ZONE1_R_TARGETS,
                    "wall_delta_kwh": wall_delta_kwh,
                    "roof_delta_kwh": roof_delta_kwh,
                    "windows_delta_kwh": win_delta_kwh,
                    "itp_delta_kwh": b_itp_delta,
                    "capped_savings_kwh": b_save_kwh.mid,
                    "specific_heat_before_kwh_m2": specific_heat_before_kwh_m2,
                    "specific_heat_after_kwh_m2": round(max(0.0, (baseline_heat_kwh - b_save_kwh.mid) / max(1.0, floor_area_m2)), 1),
                    "geometry_basis": "BUILT_SYNTHETIC floor-area ratios (draft pending Energy Efficiency Office validation)",
                },
                "annual_energy_savings_kwh": b_save_kwh.model_dump(),
                "annual_heating_savings_gcal": _triple(
                    b_save_kwh.low / GCAL_TO_KWH,
                    b_save_kwh.mid / GCAL_TO_KWH,
                    b_save_kwh.high / GCAL_TO_KWH,
                ).model_dump(),
                "annual_owner_savings_uah": b_owner_uah.model_dump(),
                "annual_municipal_savings_uah": b_muni_uah.model_dump(),
                "annual_co2_reduction_tonnes": _triple(
                    b_save_kwh.low * heat_co2_kg_per_kwh / 1000.0,
                    b_save_kwh.mid * heat_co2_kg_per_kwh / 1000.0,
                    b_save_kwh.high * heat_co2_kg_per_kwh / 1000.0,
                ).model_dump(),
                "outage_autonomy_hours": None,
                "owner_payback_years": compute_payback_range(
                    b_capex, b_owner_uah, 25, "Owner regulated tariff (gross, before grant)"
                ).model_dump(),
                "owner_payback_after_grant_years": compute_payback_range(
                    b_net, b_owner_uah, 25, _grant_basis("Owner regulated tariff", b_grant)
                ).model_dump(),
                "municipal_fiscal_payback_years": compute_payback_range(
                    b_capex,
                    b_muni_uah,
                    25,
                    "Municipal fiscal payback at actual unsubsidized heat cost (3850 UAH/Gcal draft)",
                ).model_dump(),
            }
        )

        # Scenario 3: Phased Resilience (Optional Building-Owned ITP + Attic Insulation + Essential-Load LFP Backup)
        essential_kwh = round(max(10.0, min(40.0, floor_area_m2 / 220.0)), 1)
        essential_load_kw = round(max(1.5, essential_kwh / 6.0), 1)
        bat_capex = _triple(
            essential_kwh * bat_m["unit_cost_uah"]["low"],
            essential_kwh * bat_m["unit_cost_uah"]["mid"],
            essential_kwh * bat_m["unit_cost_uah"]["high"],
        )
        c_measures = (["itp_weather_compensation"] if needs_itp else []) + ["roof_attic_insulation", "battery_backup_buffer"]
        c_capex = _triple(
            itp_capex.low + roof_capex.low + bat_capex.low,
            itp_capex.mid + roof_capex.mid + bat_capex.mid,
            itp_capex.high + roof_capex.high + bat_capex.high,
        )
        c_grant = _resolve_grant(0.30 if is_osbb else muni_share)
        c_net = _triple(c_capex.low * (1 - c_grant), c_capex.mid * (1 - c_grant), c_capex.high * (1 - c_grant))
        c_itp_delta = round(max(0.0, baseline_heat_kwh - roof_delta_kwh) * 0.16, 2) if needs_itp else 0.0
        c_mid_kwh = roof_delta_kwh + c_itp_delta
        c_save_kwh = _band(c_mid_kwh, max_cap=baseline_heat_kwh * 0.50)
        c_owner_uah = _triple(
            c_save_kwh.low * owner_heat_uah_per_kwh,
            c_save_kwh.mid * owner_heat_uah_per_kwh,
            c_save_kwh.high * owner_heat_uah_per_kwh,
        )
        c_muni_uah = _triple(
            c_save_kwh.low * municipal_heat_uah_per_kwh,
            c_save_kwh.mid * municipal_heat_uah_per_kwh,
            c_save_kwh.high * municipal_heat_uah_per_kwh,
        )
        c_autonomy = _triple(
            (essential_kwh * 0.85) / max(0.8, essential_load_kw * 1.15),
            (essential_kwh * 0.85) / max(0.8, essential_load_kw * 0.85),
            (essential_kwh * 0.85) / max(0.8, essential_load_kw * 0.65),
        )
        scenarios.append(
            {
                "scenario_id": "phased_resilience_itp_roof_lfp",
                "title_en": (
                    f"Phased Resilience (Building-Owned ITP + Roof Insulation + {essential_kwh} kWh LFP Backup)"
                    if needs_itp
                    else f"Phased Resilience (Roof Insulation + {essential_kwh} kWh LFP Backup; ITP Not Needed)"
                ),
                "title_uk": (
                    f"Поетапна стійкість (будинковий ІТП + утеплення даху + LFP резерв {essential_kwh} кВт·год)"
                    if needs_itp
                    else f"Поетапна стійкість (утеплення даху + LFP резерв {essential_kwh} кВт·год; ІТП не потрібен)"
                ),
                "measures": c_measures,
                "source_refs": _measure_refs(c_measures),
                "measure_lifetime_years": 15,
                "capex_uah": c_capex.model_dump(),
                "net_capex_after_grant_uah": c_net.model_dump(),
                "indicative_grant_share": c_grant,
                "eligible_financing": (
                    ["energodim_package_a", "rivne_municipal_cofinancing", "national_decarbonization_sme_support"]
                    if is_osbb
                    else ["rivne_municipal_cofinancing", "national_decarbonization_sme_support"]
                ),
                "legal_form_eligibility_note": (
                    f"Keeps building circulation pumps and essential lighting running during grid outages without touching municipal ЦТП. {itp_status_note_en}"
                ),
                "legal_form_eligibility_note_uk": (
                    f"Забезпечує роботу циркуляційних насосів та аварійного освітлення під час відключень без втручання в муніципальний ЦТП. {itp_status_note_uk}"
                ),
                "heat_balance_breakdown": {
                    "method": "DBN V.2.6-31:2021 Zone I roof heat balance + optional ITP control",
                    "hdd_k_days": RIVNE_ZONE1_HDD_K_DAYS,
                    "r_before": r_before,
                    "r_target": DBN_ZONE1_R_TARGETS,
                    "roof_delta_kwh": roof_delta_kwh,
                    "itp_delta_kwh": c_itp_delta,
                    "capped_savings_kwh": c_save_kwh.mid,
                    "specific_heat_before_kwh_m2": specific_heat_before_kwh_m2,
                    "specific_heat_after_kwh_m2": round(max(0.0, (baseline_heat_kwh - c_save_kwh.mid) / max(1.0, floor_area_m2)), 1),
                    "geometry_basis": "BUILT_SYNTHETIC floor-area ratios (draft pending Energy Efficiency Office validation)",
                },
                "annual_energy_savings_kwh": c_save_kwh.model_dump(),
                "annual_heating_savings_gcal": _triple(
                    c_save_kwh.low / GCAL_TO_KWH,
                    c_save_kwh.mid / GCAL_TO_KWH,
                    c_save_kwh.high / GCAL_TO_KWH,
                ).model_dump(),
                "annual_owner_savings_uah": c_owner_uah.model_dump(),
                "annual_municipal_savings_uah": c_muni_uah.model_dump(),
                "annual_co2_reduction_tonnes": _triple(
                    c_save_kwh.low * heat_co2_kg_per_kwh / 1000.0,
                    c_save_kwh.mid * heat_co2_kg_per_kwh / 1000.0,
                    c_save_kwh.high * heat_co2_kg_per_kwh / 1000.0,
                ).model_dump(),
                "outage_autonomy_hours": c_autonomy.model_dump(),
                "owner_payback_years": compute_payback_range(
                    c_capex, c_owner_uah, 15, "Owner regulated tariff (gross; excludes unpriced outage-continuity value)"
                ).model_dump(),
                "owner_payback_after_grant_years": compute_payback_range(
                    c_net, c_owner_uah, 15, _grant_basis("Owner regulated tariff", c_grant)
                ).model_dump(),
                "municipal_fiscal_payback_years": compute_payback_range(
                    c_capex,
                    c_muni_uah,
                    15,
                    "Municipal fiscal payback at actual unsubsidized heat cost (3850 UAH/Gcal draft)",
                ).model_dump(),
            }
        )

    inputs_hash = _compute_inputs_hash(
        track=track,
        fields=fields,
        catalogue_version=catalogue["catalogue_version"],
        as_of=catalogue["as_of"],
        include_grant_cofinancing=include_grant_cofinancing,
        grant_share_override=grant_share_override,
    )

    scope_notices: list[str] = []
    scope_notices_uk: list[str] = []
    if connected_ctp or heating_system == "district_heating":
        scope_notices.append(CTP_SCOPE_NOTICE)
        scope_notices_uk.append(CTP_SCOPE_NOTICE_UK)
    if legal_form == "ZhBK":
        scope_notices.append(ZHBK_SCOPE_NOTICE)
        scope_notices_uk.append(ZHBK_SCOPE_NOTICE_UK)

    data_quality_warnings: list[str] = []
    data_quality_warnings_uk: list[str] = []
    if specific_heat_before_kwh_m2 < 25.0:
        data_quality_warnings.append(
            f"Implausibly low baseline heating intensity ({specific_heat_before_kwh_m2} kWh/m2*yr < 25 kWh/m2*yr "
            "for Rivne Climate Zone I). Verify reported meter units or floor area with an Energy Efficiency Office advisor."
        )
        data_quality_warnings_uk.append(
            f"Неправдоподібно низька базова питома потреба в теплі ({specific_heat_before_kwh_m2} кВт·год/м²·рік "
            "< 25 кВт·год/м²·рік для кліматичної зони I). Перевірте одиниці лічильника або площу з радником Офісу "
            "з енергоефективності."
        )
    elif specific_heat_before_kwh_m2 > 600.0:
        data_quality_warnings.append(
            f"Implausibly high baseline heating intensity ({specific_heat_before_kwh_m2} kWh/m2*yr > 600 kWh/m2*yr "
            "for Rivne Climate Zone I). Verify reported Gcal/gas units or floor area before relying on estimates."
        )
        data_quality_warnings_uk.append(
            f"Неправдоподібно висока базова питома потреба в теплі ({specific_heat_before_kwh_m2} кВт·год/м²·рік "
            "> 600 кВт·год/м²·рік для кліматичної зони I). Перевірте одиниці Гкал / газу або площу, перш ніж "
            "покладатися на оцінки."
        )

    return {
        "profile_id": profile["profile_id"],
        "profile_version": profile["version"],
        "track": track,
        "inputs_hash": inputs_hash,
        "catalogue_version": catalogue["catalogue_version"],
        "catalogue_effective_date": catalogue["effective_date"],
        "as_of_date": catalogue["as_of"],
        "catalogue_stale_warning": catalogue["stale_warning"],
        "catalogue_staleness_notice": catalogue["staleness_notice"],
        "catalogue_staleness_notice_uk": catalogue["staleness_notice_uk"],
        "grant_share_override": grant_share_override,
        "preliminary_not_an_energy_audit": True,
        "disclaimer_en": PRELIMINARY_DISCLAIMER_EN,
        "disclaimer_uk": PRELIMINARY_DISCLAIMER_UK,
        "scope_notices": scope_notices,
        "scope_notices_uk": scope_notices_uk,
        "data_quality_warnings": data_quality_warnings,
        "data_quality_warnings_uk": data_quality_warnings_uk,
        "baseline_summary": {
            "floor_area_m2": floor_area_m2,
            "floors": floors,
            "estimated_facade_m2": facade_area_m2,
            "estimated_roof_m2": roof_area_m2,
            "estimated_common_windows_m2": common_window_area_m2,
            "heating_system": heating_system,
            "has_building_itp": has_building_itp,
            "needs_building_itp": needs_itp,
            "specific_heat_intensity_kwh_m2_yr": specific_heat_before_kwh_m2,
            "dbn_zone1_hdd_k_days": RIVNE_ZONE1_HDD_K_DAYS,
            "baseline_r_values_m2_k_per_w": r_before,
            "target_dbn_r_values_m2_k_per_w": DBN_ZONE1_R_TARGETS,
            "annual_heating_kwh": baseline_heat_kwh,
            "annual_heating_gcal": baseline_heat_gcal,
            "annual_heating_mwh": gcal_to_mwh(baseline_heat_gcal),
            "heating_season_normalization_factor": season_factor,
            "baseline_provenance": baseline_provenance,
            "baseline_basis": baseline_basis,
            "baseline_basis_uk": baseline_basis_uk,
            "diesel_generator_litres_per_year": diesel_l_year,
            "diesel_generator_kwh_per_year": diesel_kwh_year,
            "conversion_factors": {
                "gcal_to_mwh": GCAL_TO_MWH,
                "natural_gas_kwh_per_m3": NATURAL_GAS_KWH_PER_M3,
                "diesel_generator_kwh_per_litre": DIESEL_GENERATOR_KWH_PER_LITRE,
            },
        },
        "scenarios": scenarios,
        "profile_snapshot": {
            "version": profile["version"],
            "completeness_score": profile["completeness_score"],
            "missing_fields": list(profile["missing_fields"]),
            "comfort_concerns": list(profile.get("comfort_concerns", [])),
            "fields": {k: dict(v) for k, v in fields.items() if k != "optional_address"},
            "advisor_notes": list(profile.get("advisor_notes", [])),
        },
    }


# ---------------------------------------------------------------------------
# Unit-bound numeric traceability validator for GENIE.AI chat post_processor
# ---------------------------------------------------------------------------

_STANDARD_OR_DATE_RE = re.compile(
    r"(?:DBN|ДБН)\s*[A-ZА-Я]?\.\d+\.\d+-\d+(?::\d{4})?|"
    r"(?:DSTU|ДСТУ)\s*[A-ZА-Я0-9.\-]+(?::\d{4})?|"
    r"\b\d{4}-\d{2}-\d{2}\b|"
    r"\[\d+\]|"
    r"https?://\S+",
    re.IGNORECASE,
)

_NUM_TOKEN = r"(?:(?<!\d)[-−])?(?:\d{1,3}(?:[ ,\u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"

_PREFIX_CURRENCY_RE = re.compile(
    rf"(?<![\w])(?P<sign>[-−])?(?P<curr>UAH|грн|EUR|USD|€|\$)\s*({_NUM_TOKEN})(?:\s*/\s*(m2|m²|м²|Gcal|Гкал|kWh|кВт·год|kW|кВт|m3|м³|L|л))?",
    re.IGNORECASE,
)

_SCALE_MULTIPLIERS: dict[str, float] = {
    "billion": 1_000_000_000.0,
    "bln": 1_000_000_000.0,
    "млрд": 1_000_000_000.0,
    "мільярд": 1_000_000_000.0,
    "мільярди": 1_000_000_000.0,
    "мільярдів": 1_000_000_000.0,
    "million": 1_000_000.0,
    "mln": 1_000_000.0,
    "m": 1_000_000.0,
    "млн": 1_000_000.0,
    "мільйон": 1_000_000.0,
    "мільйони": 1_000_000.0,
    "мільйона": 1_000_000.0,
    "мільйонів": 1_000_000.0,
    "thousand": 1_000.0,
    "k": 1_000.0,
    "тис": 1_000.0,
    "тис.": 1_000.0,
    "тисяч": 1_000.0,
    "тисячі": 1_000.0,
    "тисяча": 1_000.0,
}

_SCALED_QUANT_RE = re.compile(
    rf"(?<![\w.,])({_NUM_TOKEN})(?:\s*(billion|bln|млрд\.?|мільярд\w*|million|mln|млн\.?|мільйон\w*|thousand|тис\.?|тисяч[іа]?)|(k))\s*"
    r"(UAH|hryvnias?|hryvnia|грн|гривень|гривні|EUR|USD|€|\$|євро|долар\w*|kWh|кВт·год|MWh|МВт·год|Gcal|Гкал)\b",
    re.IGNORECASE,
)

_FRACTION_SCALED_RE = re.compile(
    r"\b(півтора\s+мільйон\w*|пів\s*мільйон\w*|half\s+a\s+million)\s*"
    r"(UAH|hryvnias?|hryvnia|грн|гривень|гривні|EUR|USD|€|\$|євро|kWh|кВт·год)?",
    re.IGNORECASE,
)

_FRACTION_DURATION_RE = re.compile(
    r"\b(half\s+a\s+decade|a\s+decade|пів\s+десятиліття|десятиліття)\b",
    re.IGNORECASE,
)

_SUFFIX_QUANT_RE = re.compile(
    rf"(?<![\w.,])({_NUM_TOKEN})\s*"
    r"((?:UAH|грн)\s*/\s*(?:m2|m²|м²|Gcal|Гкал|kWh|кВт·год|kW|кВт|m3|м³|L|л)|"
    r"(?:kWh|кВт·год|кВт\.год|кВт\s+год)\s*/\s*(?:m2|m²|м2|м²)(?:\s*[*·/]\s*(?:yr|year|рік))?|"
    r"%|percent|pct|відсотк\w*|UAH|hryvnias?|hryvnia|грн|гривень|гривні|EUR|€|євро|USD|\$|долар\w*|"
    r"MWh|МВт·год|kWh|кВт·год|кВт\.год|кВт\s+год|Gcal|Гкал|kW|кВт|"
    r"m2|m²|м2|м²|m3|m³|м3|м³|куб\.м|"
    r"years|year|yrs|yr|років|роки|року|рік|"
    r"hours|hour|hrs|hr|год\b|годин\w*|h\b|"
    r"litres|liters|літр\w*|L\b|"
    r"tonnes|tons|тонн\w*|t\b)",
    re.IGNORECASE,
)

_WORD_NUMBERS: dict[str, float] = {
    "zero": 0.0, "one": 1.0, "two": 2.0, "three": 3.0, "four": 4.0, "five": 5.0,
    "six": 6.0, "seven": 7.0, "eight": 8.0, "nine": 9.0, "ten": 10.0,
    "eleven": 11.0, "twelve": 12.0, "thirteen": 13.0, "fourteen": 14.0, "fifteen": 15.0,
    "sixteen": 16.0, "seventeen": 17.0, "eighteen": 18.0, "nineteen": 19.0,
    "twenty": 20.0, "thirty": 30.0, "forty": 40.0, "fifty": 50.0,
    "sixty": 60.0, "seventy": 70.0, "eighty": 80.0, "ninety": 90.0, "hundred": 100.0,
    "один": 1.0, "два": 2.0, "три": 3.0, "чотири": 4.0, "п'ять": 5.0, "шість": 6.0,
    "сім": 7.0, "вісім": 8.0, "дев'ять": 9.0, "десять": 10.0, "п'ятнадцять": 15.0,
    "двадцять": 20.0, "тридцять": 30.0, "сорок": 40.0, "п'ятдесят": 50.0,
}

_WORD_QUANT_RE = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(w) for w in sorted(_WORD_NUMBERS, key=len, reverse=True)) + r")\s+"
    r"(%|percent|pct|відсотк\w*|UAH|грн|years|year|yrs|yr|років|роки|рік|hours|hour|год\w*|kWh|MWh|Gcal|Гкал)\b",
    re.IGNORECASE,
)


def _parse_locale_number(raw: str) -> float:
    s = raw.strip().replace("−", "-").replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        # European decimal comma (e.g. "3,7" or "1,16") vs thousands grouping ("9,999,999").
        s = s.replace(",", "") if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3) else s.replace(",", ".")
    return float(s)


def _normalize_rate_denom(denom: str) -> str:
    d = re.sub(r"\s+", "", denom).lower().split("_", 1)[0]
    if d in {"m2", "m²", "м2", "м²"}:
        return "uah_per_m2"
    if d in {"kwh", "квт·год", "квт.год", "квтгод"}:
        return "uah_per_kwh"
    if d in {"kw", "квт"}:
        return "uah_per_kw"
    if d in {"gcal", "гкал"}:
        return "uah_per_gcal"
    if d in {"m3", "m³", "м3", "м³", "куб.м"}:
        return "uah_per_m3"
    if d in {"l", "л", "litre", "liter", "litres", "liters"} or d.startswith("літр"):
        return "uah_per_litre"
    return f"uah_per_{d}" if d else "uah_per_unit"


def _normalize_unit_family(raw_unit: str) -> str:
    u = re.sub(r"\s+", "", raw_unit).lower()
    if "/" in u and (u.startswith("uah") or u.startswith("грн")):
        _, denom = u.split("/", 1)
        return _normalize_rate_denom(denom)
    if re.fullmatch(r"(?:kwh|квт·год|квт\.год|квтгод)/(?:m2|m²|м2|м²)(?:[*·/](?:yr|year|рік))?", u):
        return "kwh_m2_yr"
    if u in {"uah", "грн", "hryvnia", "hryvnias", "гривень", "гривні"}:
        return "uah"
    if u in {"eur", "€", "євро"}:
        return "eur"
    if u in {"usd", "$"} or u.startswith("долар"):
        return "usd"
    if u in {"%", "percent", "pct"} or u.startswith("відсотк"):
        return "percent"
    if u in {"mwh", "мвт·год"}:
        return "mwh"
    if u in {"kwh", "квт·год", "квт.год", "квтгод"}:
        return "kwh"
    if u in {"gcal", "гкал"}:
        return "gcal"
    if u in {"kw", "квт"}:
        return "kw"
    if u in {"m2", "m²", "м2", "м²"}:
        return "m2"
    if u in {"m3", "m³", "м3", "м³", "куб.м"}:
        return "m3"
    if u in {"years", "year", "yrs", "yr", "років", "роки", "року", "рік"}:
        return "years"
    if u in {"hours", "hour", "hrs", "hr", "h", "год"} or u.startswith("годин"):
        return "hours"
    if u in {"litres", "liters", "l"} or u.startswith("літр"):
        return "litres"
    if u in {"tonnes", "tons", "t"} or u.startswith("тонн"):
        return "tonnes"
    return u


def extract_quantitative_numbers(text: str) -> list[tuple[str, float, str]]:
    """Extract (display_label, numeric_value, normalized_unit_family) tuples from text."""
    cleaned = _STANDARD_OR_DATE_RE.sub(" ", text)
    found: list[tuple[str, float, str]] = []
    used_spans: list[tuple[int, int]] = []

    def _overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in used_spans)

    for m in _PREFIX_CURRENCY_RE.finditer(cleaned):
        prefix_sign = m.group("sign")
        curr = m.group("curr")
        raw_num = m.group(3)
        denom = m.group(4)
        try:
            val = _parse_locale_number(raw_num)
            if prefix_sign and val > 0:
                val = -val
        except ValueError:
            continue
        base_fam = _normalize_unit_family(curr)
        unit_family = _normalize_rate_denom(denom) if (denom and base_fam == "uah") else base_fam
        sign_lbl = "-" if (prefix_sign and not raw_num.lstrip().startswith(("-", "−"))) else ""
        curr_disp = curr.upper() if curr not in {"€", "$"} else curr
        label = f"{sign_lbl}{curr_disp}/{denom} {raw_num}" if denom else f"{sign_lbl}{curr_disp} {raw_num}"
        found.append((label, val, unit_family))
        used_spans.append(m.span())

    for m in _SCALED_QUANT_RE.finditer(cleaned):
        if _overlaps(*m.span()):
            continue
        raw_num = m.group(1)
        scale_tok = m.group(2) or m.group(3) or ""
        raw_scale = scale_tok.lower().rstrip(".")
        raw_unit = m.group(4)
        mult = _SCALE_MULTIPLIERS.get(raw_scale) or (
            1_000_000_000.0
            if raw_scale.startswith("мільярд")
            else (1_000_000.0 if raw_scale.startswith("мільйон") else 1_000.0)
        )
        try:
            val = _parse_locale_number(raw_num) * mult
        except ValueError:
            continue
        unit_family = _normalize_unit_family(raw_unit)
        found.append((f"{raw_num} {scale_tok} {raw_unit}".strip(), val, unit_family))
        used_spans.append(m.span())

    for m in _FRACTION_SCALED_RE.finditer(cleaned):
        if _overlaps(*m.span()):
            continue
        phrase = m.group(1).lower()
        raw_unit = m.group(2) or "UAH"
        val = 1_500_000.0 if "півтора" in phrase else 500_000.0
        unit_family = _normalize_unit_family(raw_unit)
        found.append((m.group(0).strip(), val, unit_family))
        used_spans.append(m.span())

    for m in _FRACTION_DURATION_RE.finditer(cleaned):
        if _overlaps(*m.span()):
            continue
        phrase = m.group(1).lower()
        val = 5.0 if ("half" in phrase or "пів" in phrase) else 10.0
        found.append((m.group(1), val, "years"))
        used_spans.append(m.span())

    for m in _SUFFIX_QUANT_RE.finditer(cleaned):
        if _overlaps(*m.span()):
            continue
        raw_num = m.group(1)
        raw_unit = m.group(2)
        try:
            val = _parse_locale_number(raw_num)
        except ValueError:
            continue
        unit_family = _normalize_unit_family(raw_unit)
        found.append((f"{raw_num} {raw_unit}".strip(), val, unit_family))
        used_spans.append(m.span())

    for m in _WORD_QUANT_RE.finditer(cleaned):
        if _overlaps(*m.span()):
            continue
        word = m.group(1).lower()
        raw_unit = m.group(2)
        if word in _WORD_NUMBERS:
            unit_family = _normalize_unit_family(raw_unit)
            found.append((f"{m.group(1)} {raw_unit}".strip(), _WORD_NUMBERS[word], unit_family))
            used_spans.append(m.span())

    return found


def _collect_allowed_quantities(
    *,
    catalogue: dict[str, Any],
    source_texts: list[str],
    scenario_runs: list[dict[str, Any]],
) -> dict[str, set[float]]:
    allowed: dict[str, set[float]] = {}

    def _add(unit: str, val: Any) -> None:
        if val is None or isinstance(val, bool):
            return
        if isinstance(val, (int, float)):
            allowed.setdefault(unit, set()).add(float(val))

    def _add_triple(unit: str, triple: dict[str, Any] | None) -> None:
        if not isinstance(triple, dict):
            return
        for k in ("low", "mid", "high"):
            _add(unit, triple.get(k))

    # 1. Explicit unit-bound constants from the dated Rivne catalogue (never cross-contaminating units).
    conv = catalogue.get("conversions_and_tariffs") or {}
    _add("mwh", conv.get("gcal_to_mwh"))
    _add("kwh", conv.get("gcal_to_kwh"))
    _add("kwh", conv.get("natural_gas_kwh_per_m3"))
    _add("kwh", conv.get("diesel_generator_kwh_per_litre"))
    for tk, tv in (conv.get("tariffs_uah") or {}).items():
        unit_fam = _normalize_rate_denom(tk.rsplit("_per_", 1)[1]) if "_per_" in tk else "uah_per_unit"
        if isinstance(tv, dict):
            _add_triple(unit_fam, tv)
        else:
            _add(unit_fam, tv)
    for m in catalogue.get("measures") or []:
        m_unit = _normalize_unit_family(str(m.get("units") or "UAH/unit"))
        _add_triple(m_unit, m.get("unit_cost_uah"))

    # 2. Explicit unit-bound numbers appearing verbatim in retrieved source chunks.
    for src in source_texts:
        for _lbl, val, unit_family in extract_quantitative_numbers(src):
            _add(unit_family, val)

    # 3. Exact unit-bound numbers from the caller's authorized scenario run(s) ONLY.
    for run in scenario_runs:
        base = run.get("baseline_summary") or {}
        _add("m2", base.get("floor_area_m2"))
        _add("m2", base.get("estimated_facade_m2"))
        _add("m2", base.get("estimated_roof_m2"))
        _add("m2", base.get("estimated_common_windows_m2"))
        _add("kwh", base.get("annual_heating_kwh"))
        _add("kwh_m2_yr", base.get("specific_heat_intensity_kwh_m2_yr"))
        _add("gcal", base.get("annual_heating_gcal"))
        _add("mwh", base.get("annual_heating_mwh"))
        _add("litres", base.get("diesel_generator_litres_per_year"))
        _add("kwh", base.get("diesel_generator_kwh_per_year"))
        for sc in run.get("scenarios") or []:
            hb = sc.get("heat_balance_breakdown") or {}
            _add("kwh_m2_yr", hb.get("specific_heat_before_kwh_m2"))
            _add("kwh_m2_yr", hb.get("specific_heat_after_kwh_m2"))
            _add("kwh", hb.get("wall_delta_kwh"))
            _add("kwh", hb.get("roof_delta_kwh"))
            _add("kwh", hb.get("windows_delta_kwh"))
            _add("kwh", hb.get("itp_delta_kwh"))
            _add("kwh", hb.get("capped_savings_kwh"))
            _add_triple("uah", sc.get("capex_uah"))
            _add_triple("uah", sc.get("net_capex_after_grant_uah"))
            _add_triple("kwh", sc.get("annual_energy_savings_kwh"))
            _add_triple("gcal", sc.get("annual_heating_savings_gcal"))
            _add_triple("uah", sc.get("annual_owner_savings_uah"))
            _add_triple("uah", sc.get("annual_municipal_savings_uah"))
            _add_triple("tonnes", sc.get("annual_co2_reduction_tonnes"))
            _add_triple("hours", sc.get("outage_autonomy_hours"))
            gshare = sc.get("indicative_grant_share")
            if isinstance(gshare, (int, float)):
                _add("percent", round(float(gshare) * 100.0, 4))
            for pb_key in (
                "owner_payback_years",
                "owner_payback_after_grant_years",
                "municipal_fiscal_payback_years",
            ):
                pb = sc.get(pb_key) or {}
                for k in ("low_years", "mid_years", "high_years"):
                    _add("years", pb.get(k))

    return allowed


def validate_numeric_traceability(
    text: str,
    allowed_by_unit: dict[str, set[float]],
    *,
    tolerance_rel: float = 0.02,
) -> tuple[bool, list[str]]:
    """Verify every quantitative figure in chat text matches an allowed figure of the SAME unit family."""
    extracted = extract_quantitative_numbers(text)
    unverified: list[str] = []
    for raw_label, val, unit_family in extracted:
        refs = allowed_by_unit.get(unit_family, set())
        matched = any(abs(val - ref) <= max(0.05, abs(ref) * tolerance_rel) for ref in refs)
        if not matched:
            unverified.append(raw_label)
    return (len(unverified) == 0), unverified


def enforce_numeric_traceability(
    answer_text: str,
    *,
    source_texts: list[str],
    catalogue: dict[str, Any],
    scenario_runs: list[dict[str, Any]],
) -> str:
    allowed_by_unit = _collect_allowed_quantities(
        catalogue=catalogue,
        source_texts=source_texts,
        scenario_runs=scenario_runs,
    )
    ok, unverified = validate_numeric_traceability(answer_text, allowed_by_unit)
    if ok:
        return answer_text
    flagged = ", ".join(dict.fromkeys(unverified))
    return (
        f"{answer_text}\n\n"
        f"[Numeric traceability check: unverified figure(s) ({flagged}) do not match the dated Rivne catalogue "
        f"({catalogue['catalogue_version']}), retrieved sources, or an authorized scenario run. Run a deterministic "
        "scenario calculation before relying on cost, savings, or payback figures.]"
    )


# ---------------------------------------------------------------------------
# Exportable Reports: Structured JSON, Markdown, and Cyrillic-safe PDF
# ---------------------------------------------------------------------------


def build_report_payload(
    run: dict[str, Any],
    current_profile_version: int,
    *,
    allow_stale: bool = False,
) -> dict[str, Any]:
    stale = current_profile_version != run["profile_version"]
    if stale and not allow_stale:
        raise PermissionError("STALE_SCENARIO_RUN")
    raw_snap = run["profile_snapshot"]
    redacted_fields = {k: dict(v) for k, v in (raw_snap.get("fields") or {}).items() if k != "optional_address"}
    redacted_snapshot = {**raw_snap, "fields": redacted_fields}
    return {
        "report_type": "rivne_preliminary_energy_advisory_report",
        "run_id": run["run_id"],
        "profile_id": run["profile_id"],
        "profile_version_at_run": run["profile_version"],
        "current_profile_version": current_profile_version,
        "stale": stale,
        "stale_warning": "STALE: PROFILE EDITED AFTER SCENARIO RUN" if stale else None,
        "stale_warning_uk": "ЗАСТАРІЛО: ПРОФІЛЬ ЗМІНЕНО ПІСЛЯ РОЗРАХУНКУ СЦЕНАРІЇВ" if stale else None,
        "inputs_hash": run["inputs_hash"],
        "catalogue_version": run["catalogue_version"],
        "catalogue_effective_date": run["catalogue_effective_date"],
        "as_of_date": run["as_of_date"],
        "catalogue_stale_warning": run["catalogue_stale_warning"],
        "catalogue_staleness_notice": run["catalogue_staleness_notice"],
        "catalogue_staleness_notice_uk": run.get("catalogue_staleness_notice_uk"),
        "preliminary_not_an_energy_audit": True,
        "disclaimer_uk": PRELIMINARY_DISCLAIMER_UK,
        "disclaimer_en": PRELIMINARY_DISCLAIMER_EN,
        "scope_notices": run.get("scope_notices", []),
        "scope_notices_uk": run.get("scope_notices_uk", []),
        "profile_snapshot": redacted_snapshot,
        "baseline_summary": run["baseline_summary"],
        "scenarios": run["scenarios"],
        "consultation_next_steps": [
            "Bring this preliminary report and 12 months of heating/gas/electricity bills to the Rivne Energy Efficiency Office.",
            "Confirm current active Energy Efficiency Fund (Energodim) reimbursement caps and municipal co-financing calls as of application date.",
            "Commission a certified energy auditor using DSTU 9190:2022 methodology before signing design or construction contracts.",
            "For multi-apartment blocks, verify registered ОСББ (OSBB) legal status and restrict heating work to building-owned ІТП (never municipal ЦТП).",
        ],
        "consultation_next_steps_uk": [
            "Принесіть цей попередній звіт та рахунки за тепло, газ і електроенергію за 12 місяців до Офісу з енергоефективності Рівного.",
            "Підтвердьте чинні ліміти відшкодування Фонду енергоефективності (Енергодім) та муніципального співфінансування на дату подачі заявки.",
            "Замовте сертифікований енергоаудит за методикою ДСТУ 9190:2022 до підписання договорів проєктування чи будівництва.",
            "Для багатоквартирних будинків перевірте реєстрацію ОСББ та плануйте модернізацію виключно будинкового ІТП (не муніципального ЦТП).",
        ],
    }


def render_report_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    if report["stale"]:
        lines.append(f"> **WARNING: {report['stale_warning']}**")
        lines.append("")
    lines.append("# Rivne Energy Advisory — Preliminary Building Report / Попередній звіт з енергомодернізації (Рівне)")
    lines.append("")
    lines.append(f"> **Disclaimer (UK):** {report['disclaimer_uk']}")
    lines.append(f"> **Disclaimer (EN):** {report['disclaimer_en']}")
    lines.append("")
    lines.append(f"- **Run ID:** `{report['run_id']}`")
    lines.append(f"- **Profile ID / Version:** `{report['profile_id']}` (v{report['profile_version_at_run']})")
    lines.append(f"- **Inputs SHA-256:** `{report['inputs_hash'][:16]}...`")
    lines.append(f"- **Catalogue:** `{report['catalogue_version']}` (effective {report['catalogue_effective_date']}, as of {report['as_of_date']})")
    if report.get("catalogue_staleness_notice"):
        lines.append(f"- **Catalogue Staleness Notice:** {report['catalogue_staleness_notice']}")
    lines.append("")

    snap = report["profile_snapshot"]
    lines.append("## 1. Building Profile & Provenance")
    lines.append(f"- Completeness score: **{snap['completeness_score']}%**")
    if snap["missing_fields"]:
        lines.append(f"- Missing fields (filled with dated reference assumptions where needed): `{', '.join(snap['missing_fields'])}`")
    if snap.get("comfort_concerns"):
        lines.append(f"- Reported comfort concerns: {', '.join(snap['comfort_concerns'])}")
    lines.append("")
    lines.append("| Field | Effective Value | Provenance Tier | Original User Value | Advisor Note |")
    lines.append("| --- | --- | --- | --- | --- |")
    for k, rec in sorted(snap["fields"].items()):
        if k == "optional_address":
            continue
        note_disp = (
            "Superseded by owner edit (re-verification required)"
            if rec.get("advisor_verification_superseded")
            else (rec.get("advisor_note") or "-")
        )
        lines.append(
            f"| `{k}` | {rec.get('value')} | `{rec.get('provenance')}` | "
            f"{rec.get('user_reported_value') if rec.get('user_reported_value') is not None else '-'} | "
            f"{note_disp} |"
        )
    lines.append("")

    base = report["baseline_summary"]
    lines.append("## 2. Deterministic Baseline & Unit Conversions")
    lines.append(f"- {base['baseline_basis']}")
    lines.append(
        f"- Conversion factors: `1 Gcal = {base['conversion_factors']['gcal_to_mwh']} MWh`, "
        f"gas `{base['conversion_factors']['natural_gas_kwh_per_m3']} kWh/m³`, "
        f"diesel generator `{base['conversion_factors']['diesel_generator_kwh_per_litre']} kWh/L`."
    )
    lines.append("")

    lines.append("## 3. Indicative Scenario Comparison (Low / Mid / High + Dual Payback)")
    lines.append("")
    lines.append(
        "| Scenario | Gross Capex (UAH) | Net Capex After Grant (UAH) | Annual Savings (kWh/yr) | "
        "CO2 Cut (t/yr) | Owner Payback (Gross) | Owner Payback (After Grant) | Municipal Fiscal Payback |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for sc in report["scenarios"]:
        c = sc["capex_uah"]
        nc = sc["net_capex_after_grant_uah"]
        sv = sc["annual_energy_savings_kwh"]
        co2 = sc["annual_co2_reduction_tonnes"]
        op = sc["owner_payback_years"]
        og = sc["owner_payback_after_grant_years"]
        mp = sc["municipal_fiscal_payback_years"]
        lines.append(
            f"| {sc['title_en']} | {c['low']:,.0f}–{c['mid']:,.0f}–{c['high']:,.0f} | "
            f"{nc['low']:,.0f}–{nc['mid']:,.0f}–{nc['high']:,.0f} | "
            f"{sv['low']:,.0f}–{sv['mid']:,.0f}–{sv['high']:,.0f} | "
            f"{co2['low']:.1f}–{co2['mid']:.1f}–{co2['high']:.1f} | "
            f"{op['display_low']} / {op['display_mid']} / {op['display_high']} | "
            f"{og['display_low']} / {og['display_mid']} / {og['display_high']} | "
            f"{mp['display_low']} / {mp['display_mid']} / {mp['display_high']} |"
        )
    lines.append("")

    lines.append("## 4. Financing Eligibility & Scope Notices")
    for sc in report["scenarios"]:
        lines.append(f"- **{sc['title_en']}**: {sc['legal_form_eligibility_note']}")
    for notice in report.get("scope_notices", []):
        lines.append(f"- **Scope / OPSEC Notice:** {notice}")
    lines.append("")

    lines.append("## 5. Consultation Next-Steps Checklist")
    for idx, step in enumerate(report["consultation_next_steps"], start=1):
        lines.append(f"{idx}. {step}")
    lines.append("")
    return "\n".join(lines)


def _fmt_uah_range(r: dict[str, float]) -> str:
    return f"{r['low']:,.0f} / {r['mid']:,.0f} / {r['high']:,.0f}"


def _fmt_pb(pb: dict[str, Any], *, lang: str = "en") -> str:
    def _loc(val: str) -> str:
        if lang == "uk":
            if val == NOT_RECOVERED_LABEL:
                return NOT_RECOVERED_LABEL_UK
            return val.replace(" yr", " р.")
        return val

    return f"{_loc(pb['display_low'])} / {_loc(pb['display_mid'])} / {_loc(pb['display_high'])}"


def render_report_pdf(report: dict[str, Any], *, lang: str = "uk") -> bytes:
    """Render XML-escaped, Cyrillic-safe downloadable PDF using ReportLab + Apache-2.0 Roboto TTF."""
    font_reg, font_bold = _ensure_roboto_fonts()
    is_uk = lang == "uk"
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Rivne Energy Advisory Preliminary Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RivneTitle", parent=styles["Heading1"], fontName=font_bold, fontSize=14, leading=18, textColor=colors.HexColor("#0B4F8C")
    )
    h2_style = ParagraphStyle(
        "RivneH2", parent=styles["Heading2"], fontName=font_bold, fontSize=11, leading=14, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#111827")
    )
    body_style = ParagraphStyle(
        "RivneBody", parent=styles["Normal"], fontName=font_reg, fontSize=8.5, leading=12, textColor=colors.HexColor("#111827")
    )
    cell_style = ParagraphStyle(
        "RivneCell", parent=styles["Normal"], fontName=font_reg, fontSize=7.5, leading=10, textColor=colors.HexColor("#111827")
    )
    cell_bold = ParagraphStyle(
        "RivneCellBold", parent=styles["Normal"], fontName=font_bold, fontSize=7.5, leading=10, textColor=colors.HexColor("#111827")
    )
    warn_style = ParagraphStyle(
        "RivneWarn", parent=styles["Normal"], fontName=font_bold, fontSize=9, leading=12, textColor=colors.HexColor("#A50E0E")
    )
    disc_style = ParagraphStyle(
        "RivneDisc", parent=styles["Normal"], fontName=font_bold, fontSize=8.5, leading=11.5, textColor=colors.HexColor("#8A5300")
    )

    story: list[Any] = []

    if report["stale"]:
        warn_msg = report.get("stale_warning_uk") if is_uk else report["stale_warning"]
        story.append(Paragraph(xml_escape(f"{'УВАГА' if is_uk else 'WARNING'}: {warn_msg}"), warn_style))
        story.append(Spacer(1, 4))

    header_text = (
        "Рівне — Попередній звіт з енергомодернізації будівлі (Rivne Energy Advisory)"
        if is_uk
        else "Rivne Energy Advisory — Preliminary Building Modernization Report (Рівне)"
    )
    story.append(Paragraph(xml_escape(header_text), title_style))
    story.append(Spacer(1, 4))

    disc_box = Table(
        [
            [Paragraph(xml_escape(report["disclaimer_uk"]), disc_style)],
            [Paragraph(xml_escape(report["disclaimer_en"]), body_style)],
        ],
        colWidths=[182 * mm],
    )
    disc_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF7E0")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#D97706")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(disc_box)
    story.append(Spacer(1, 6))

    meta_line = (
        f"{'Розрахунок' if is_uk else 'Run ID'}: {report['run_id']} | "
        f"{'Профіль' if is_uk else 'Profile'}: {report['profile_id']} (v{report['profile_version_at_run']}) | "
        f"{'Каталог' if is_uk else 'Catalogue'}: {report['catalogue_version']} ({report['as_of_date']}) | "
        f"SHA-256: {report['inputs_hash'][:16]}"
    )
    story.append(Paragraph(xml_escape(meta_line), body_style))
    if report.get("catalogue_staleness_notice"):
        stale_text = (report.get("catalogue_staleness_notice_uk") if is_uk else None) or report["catalogue_staleness_notice"]
        story.append(Paragraph(xml_escape(f"{'Застереження каталогу' if is_uk else 'Staleness notice'}: {stale_text}"), warn_style))

    # Section 1: Building Profile & Provenance
    snap = report["profile_snapshot"]
    story.append(
        Paragraph(
            xml_escape("1. Профіль будівлі та походження даних" if is_uk else "1. Building Profile & Provenance"),
            h2_style,
        )
    )
    missing_str = ", ".join(snap["missing_fields"]) if snap["missing_fields"] else ("Немає" if is_uk else "None")
    comfort_str = ", ".join(snap.get("comfort_concerns") or []) or ("Не вказано" if is_uk else "None reported")
    story.append(
        Paragraph(
            xml_escape(
                f"{'Повнота даних' if is_uk else 'Completeness'}: {snap['completeness_score']}% | "
                f"{'Відсутні поля' if is_uk else 'Missing fields'}: {missing_str} | "
                f"{'Скарги на комфорт' if is_uk else 'Comfort concerns'}: {comfort_str}"
            ),
            body_style,
        )
    )
    story.append(Spacer(1, 4))

    prof_rows = [
        [
            Paragraph(xml_escape("Поле" if is_uk else "Field"), cell_bold),
            Paragraph(xml_escape("Значення" if is_uk else "Value"), cell_bold),
            Paragraph(xml_escape("Джерело" if is_uk else "Provenance"), cell_bold),
            Paragraph(xml_escape("Вказано власником" if is_uk else "User Reported"), cell_bold),
            Paragraph(xml_escape("Примітка радника" if is_uk else "Advisor Note"), cell_bold),
        ]
    ]
    for k, rec in sorted(snap["fields"].items()):
        if k == "optional_address":
            continue
        uval = "-" if rec.get("user_reported_value") is None else str(rec.get("user_reported_value"))
        note_disp = (
            ("Змінено власником (потрібна повторна верифікація)" if is_uk else "Superseded by owner edit (re-verification required)")
            if rec.get("advisor_verification_superseded")
            else str(rec.get("advisor_note") or "-")
        )
        prof_rows.append(
            [
                Paragraph(xml_escape(str(k)), cell_style),
                Paragraph(xml_escape(str(rec.get("value"))), cell_style),
                Paragraph(xml_escape(str(rec.get("provenance"))), cell_style),
                Paragraph(xml_escape(uval), cell_style),
                Paragraph(xml_escape(note_disp), cell_style),
            ]
        )
    prof_tbl = Table(prof_rows, colWidths=[38 * mm, 26 * mm, 42 * mm, 26 * mm, 50 * mm])
    prof_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F6")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(prof_tbl)

    # Section 2: Deterministic Scenario Comparison
    story.append(
        Paragraph(
            xml_escape(
                "2. Порівняння сценаріїв (ДБН В.2.6-31:2021, Мін/Сер/Макс та подвійна окупність)"
                if is_uk
                else "2. Deterministic Scenario Comparison (DBN V.2.6-31:2021 Low/Mid/High & Dual Payback)"
            ),
            h2_style,
        )
    )
    base = report["baseline_summary"]
    base_line = (
        f"Базове споживання: {base['annual_heating_gcal']} Гкал/рік ({base['annual_heating_kwh']:,.0f} кВт·год/рік; "
        f"{base.get('specific_heat_intensity_kwh_m2_yr', 0)} кВт·год/м²·рік; ГСОП={base.get('dbn_zone1_hdd_k_days', RIVNE_ZONE1_HDD_K_DAYS):.0f})"
        if is_uk
        else f"Baseline: {base['baseline_basis']} ({base.get('specific_heat_intensity_kwh_m2_yr', 0)} kWh/m2*yr)"
    )
    story.append(Paragraph(xml_escape(base_line), body_style))
    story.append(Spacer(1, 4))

    sc_rows = [
        [
            Paragraph(xml_escape("Сценарій" if is_uk else "Scenario"), cell_bold),
            Paragraph(xml_escape("Capex грн (L/M/H)" if is_uk else "Capex UAH (L/M/H)"), cell_bold),
            Paragraph(xml_escape("Економія кВт·год/рік" if is_uk else "Savings kWh/yr"), cell_bold),
            Paragraph(xml_escape("Окупність власника (без/після гранту)" if is_uk else "Owner Payback (gross/net)"), cell_bold),
            Paragraph(xml_escape("Муніципальна окупність" if is_uk else "Municipal Fiscal Payback"), cell_bold),
        ]
    ]
    for sc in report["scenarios"]:
        title_cell = sc["title_uk"] if is_uk else sc["title_en"]
        if sc.get("outage_autonomy_hours"):
            ah = sc["outage_autonomy_hours"]
            title_cell += f" | {'Автономність' if is_uk else 'Autonomy'}: {ah['low']:.1f}-{ah['high']:.1f} {'год' if is_uk else 'h'}"
        pb_gross = xml_escape(_fmt_pb(sc["owner_payback_years"], lang=lang))
        pb_net = xml_escape(_fmt_pb(sc["owner_payback_after_grant_years"], lang=lang))
        pb_muni = xml_escape(_fmt_pb(sc["municipal_fiscal_payback_years"], lang=lang))
        owner_cell = (
            f"{'Без гранту' if is_uk else 'Gross'}: {pb_gross}<br/>"
            f"{'Після гранту' if is_uk else 'After grant'} ({int(round(sc['indicative_grant_share'] * 100))}%): {pb_net}"
        )
        cap_cell = (
            f"{'Брутто' if is_uk else 'Gross'}: {xml_escape(_fmt_uah_range(sc['capex_uah']))}<br/>"
            f"{'Нетто' if is_uk else 'Net'}: {xml_escape(_fmt_uah_range(sc['net_capex_after_grant_uah']))}"
        )
        sav_cell = (
            f"{xml_escape(_fmt_uah_range(sc['annual_energy_savings_kwh']))}<br/>"
            f"CO2: {sc['annual_co2_reduction_tonnes']['low']:.1f}-{sc['annual_co2_reduction_tonnes']['high']:.1f} {'т/рік' if is_uk else 't/yr'}"
        )
        sc_rows.append(
            [
                Paragraph(xml_escape(title_cell), cell_style),
                Paragraph(cap_cell, cell_style),
                Paragraph(sav_cell, cell_style),
                Paragraph(owner_cell, cell_style),
                Paragraph(pb_muni, cell_style),
            ]
        )
    sc_tbl = Table(sc_rows, colWidths=[46 * mm, 36 * mm, 32 * mm, 38 * mm, 30 * mm])
    sc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F6")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(sc_tbl)

    # Section 3: Financing & Scope Notes
    story.append(
        Paragraph(
            xml_escape(
                "3. Фінансування, межі компетенції та наступні кроки"
                if is_uk
                else "3. Financing Eligibility, Scope Notices & Next Steps"
            ),
            h2_style,
        )
    )
    for sc in report["scenarios"]:
        sc_title = sc["title_uk"] if is_uk else sc["title_en"]
        sc_note = sc.get("legal_form_eligibility_note_uk") if is_uk else sc["legal_form_eligibility_note"]
        story.append(Paragraph(xml_escape(f"- {sc_title}: {sc_note or sc['legal_form_eligibility_note']}"), body_style))
    for notice in (report.get("scope_notices_uk") if is_uk else None) or report.get("scope_notices", []):
        story.append(Paragraph(xml_escape(f"- {'Межі / OPSEC' if is_uk else 'OPSEC / Scope'}: {notice}"), body_style))
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            xml_escape(
                "Наступні кроки для консультації в Офісі з енергоефективності Рівного (ДБН В.2.6-31:2021, ДСТУ 9190:2022, Енергодім):"
                if is_uk
                else "Next steps for your Rivne Energy Efficiency Office consultation (DBN V.2.6-31:2021, DSTU 9190:2022, Energodim):"
            ),
            cell_bold,
        )
    )
    steps = report.get("consultation_next_steps_uk") if is_uk else report["consultation_next_steps"]
    for idx, step in enumerate(steps or report["consultation_next_steps"], start=1):
        story.append(Paragraph(xml_escape(f"{idx}. {step}"), body_style))

    doc.build(story)
    return buf.getvalue()
