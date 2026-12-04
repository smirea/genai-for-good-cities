# SPDX-License-Identifier: Apache-2.0
"""Idempotent synthetic municipal & Ukrainian standards reference corpus for Rivne."""
from __future__ import annotations

from typing import Any

from genie_overlay.store import SQLiteHybridStore

RIVNE_GRAPH = "OKF_rivne_v1"


def seed_rivne_corpus(store: SQLiteHybridStore) -> int:
    """Populate the Rivne GENIE.AI hybrid store with clearly labelled synthetic/draft documents."""
    documents: list[dict[str, Any]] = [
        {
            "document_id": "rivne-dbn-v26-31-2021-ref",
            "document_name": "DBN V.2.6-31:2021 Thermal Insulation Clause Reference (Rivne Draft)",
            "language": "uk",
            "category_labels": ["standards", "thermal_envelope", "draft_pending_validation"],
            "service_labels": ["energy_advisory", "residential_hoa", "sme_premises"],
            "entities": [
                "dbn-v.2.6-31:2021",
                "dbn v.2.6-31:2021",
                "dbn-v.2.6-31:2016",
                "wall insulation",
                "roof insulation",
                "windows",
            ],
            "units": [
                (
                    "clause-ref-zone-1",
                    (
                        "[SYNTHETIC / DRAFT CLAUSE REFERENCE — draft_pending_energy_efficiency_office_validation] "
                        "DBN V.2.6-31:2021 Thermal Insulation and Energy Efficiency of Buildings is the active "
                        "Ukrainian state building code, superseding DBN V.2.6-31:2016. Rivne Oblast lies in "
                        "Temperature Zone I. Draft reference minimum thermal resistance targets for residential "
                        "external wall thermal insulation are R_q_min = 4.0 m2*K/W, attic or flat roof insulation "
                        "R_q_min = 6.0 m2*K/W, and common-area low-E windows R_q_min = 0.90 m2*K/W. Draft indicative "
                        "wall insulation unit costs are 2600 to 4200 UAH/m2 (mid 3300 UAH/m2) with 22% to 38% "
                        "heating demand reduction over a 25-year lifetime. No copyrighted standard text is redistributed; "
                        "certified energy audit design verification is required before procurement."
                    ),
                    (
                        "[ПРОЄКТНЕ ПОСИЛАННЯ НА НОРМУ — draft_pending_energy_efficiency_office_validation] "
                        "ДБН В.2.6-31:2021 «Теплова ізоляція та енергоефективність будівель» є чинною нормою, "
                        "яка замінила ДБН В.2.6-31:2016. Рівненська область належить до температурної зони I. "
                        "Орієнтовні мінімальні вимоги опору теплопередачі для утеплення стін житлових будівель: "
                        "зовнішні стіни R_q_min = 4.0 м²·К/Вт, дах/горище 6.0 м²·К/Вт, вікна 0.90 м²·К/Вт. "
                        "Орієнтовна вартість утеплення стін 2600–4200 грн/м² (середня 3300 грн/м²), економія "
                        "тепла 22–38%, строк служби 25 років. Повний текст стандарту не відтворюється; перед "
                        "тендером обов'язковий сертифікований енергоаудит."
                    ),
                    {
                        "source_type": "clause_reference",
                        "validation_status": "draft_pending_energy_efficiency_office_validation",
                        "effective_date": "2026-09-01",
                    },
                ),
            ],
        },
        {
            "document_id": "rivne-dstu-9190-2022-ref",
            "document_name": "DSTU 9190:2022 Energy Performance Certification Scope (Rivne Draft)",
            "language": "uk",
            "category_labels": ["standards", "energy_audit", "draft_pending_validation"],
            "service_labels": ["energy_advisory", "residential_hoa", "municipal_building"],
            "entities": [
                "dstu-9190:2022",
                "dstu 9190:2022",
                "dstu-b-a.2.2-12:2015",
                "energy audit",
            ],
            "units": [
                (
                    "clause-ref-certification",
                    (
                        "[SYNTHETIC / DRAFT CLAUSE REFERENCE — draft_pending_energy_efficiency_office_validation] "
                        "DSTU 9190:2022 defines the calculation methodology for building energy performance and "
                        "energy certification in Ukraine, superseding DSTU B A.2.2-12:2015. Calculations produced "
                        "by the Rivne Energy Advisory AI Assistant are strictly preliminary indicative estimates "
                        "using 1 Gcal = 1.163 MWh (1163 kWh), natural gas 10.55 kWh/m3, and standard 180-day "
                        "heating-season normalization. They are NOT a substitute for a certified energy audit or "
                        "official energy certificate issued by a certified Ukrainian energy auditor."
                    ),
                    (
                        "[ПРОЄКТНЕ ПОСИЛАННЯ НА НОРМУ — draft_pending_energy_efficiency_office_validation] "
                        "ДСТУ 9190:2022 визначає методику розрахунку енергетичної ефективності будівель і замінює "
                        "ДСТУ Б А.2.2-12:2015. Розрахунки асистента є лише попередньою орієнтовною оцінкою "
                        "(1 Гкал = 1.163 МВт·год, газ 10.55 кВт·год/м³, нормалізація до 180 діб опалювального "
                        "сезону) і не замінюють сертифікований енергоаудит або енергетичний сертифікат."
                    ),
                    {
                        "source_type": "clause_reference",
                        "validation_status": "draft_pending_energy_efficiency_office_validation",
                        "effective_date": "2026-09-01",
                    },
                ),
            ],
        },
        {
            "document_id": "rivne-energodim-financing-ref",
            "document_name": "Energy Efficiency Fund Energodim & Rivne Co-Financing Notes (Dated 2026-09-01)",
            "language": "uk",
            "category_labels": ["financing", "energodim", "draft_pending_validation"],
            "service_labels": ["energy_advisory", "residential_hoa", "sme_premises"],
            "entities": [
                "prog-energodim",
                "energodim",
                "org-eef",
                "legal-osbb",
                "legal-zhbk",
                "osbb",
                "zhbk",
            ],
            "units": [
                (
                    "energodim-packages",
                    (
                        "[DATED DRAFT REFERENCE 2026-09-01 — draft_pending_energy_efficiency_office_validation] "
                        "The Energy Efficiency Fund (Fond Enerhoefektyvnosti) administers the Energodim programme "
                        "for registered homeowners associations (OSBB / HOA). Package A (Light) covers building-owned "
                        "ITP weather-compensated substations, pipe insulation, hydraulic balancing, and common-area "
                        "windows (indicative draft grant share 40%). Package B (Comprehensive) adds full thermal "
                        "envelope insulation (walls, roof, basement) complying with DBN V.2.6-31:2021 (indicative "
                        "draft grant share 50%, historically up to 70% on earlier calls; current reimbursement caps "
                        "require Phase 2 confirmation with the Rivne Energy Efficiency Office). Housing cooperatives "
                        "(ZhBK) do not automatically qualify for Energodim and must check conversion to OSBB or "
                        "Rivne municipal co-financing (indicative 20%). This impartial municipal guide does not name "
                        "or rank commercial banks or contractors."
                    ),
                    (
                        "[ДАТОВАНА ПРОЄКТНА ДОВІДКА 2026-09-01 — draft_pending_energy_efficiency_office_validation] "
                        "Фонд енергоефективності реалізує програму «Енергодім» для зареєстрованих ОСББ. Пакет А "
                        "(Легкий) охоплює будинковий ІТП з погодним регулюванням, балансування та заміну вікон у "
                        "місцях загального користування (орієнтовний грант 40%). Пакет Б (Комплексний) додає "
                        "утеплення стін і даху за ДБН В.2.6-31:2021 (орієнтовно 50%, історично до 70%; чинні "
                        "ліміти потребують підтвердження в Офісі з енергоефективності Рівного). ЖБК не отримують "
                        "автоматичного доступу до «Енергодім» без перетворення в ОСББ, але можуть уточнити умови "
                        "муніципального співфінансування (орієнтовно 20%). Порадник є неупередженим і не "
                        "рекомендує комерційні банки чи підрядників."
                    ),
                    {
                        "source_type": "financing_reference",
                        "validation_status": "draft_pending_energy_efficiency_office_validation",
                        "effective_date": "2026-09-01",
                    },
                ),
            ],
        },
        {
            "document_id": "rivne-itp-ctp-scope-policy",
            "document_name": "Rivne Heating Infrastructure Boundary: Building-Owned ITP vs Municipal CTP",
            "language": "uk",
            "category_labels": ["infrastructure_scope", "opsec", "heating"],
            "service_labels": ["energy_advisory", "residential_hoa", "municipal_building"],
            "entities": ["infra-itp", "infra-ctp", "itp", "ctp"],
            "units": [
                (
                    "itp-vs-ctp-boundary",
                    (
                        "[MUNICIPAL SCOPE & WARTIME OPSEC POLICY] Rivne multi-apartment buildings may modernize "
                        "a building-owned Individual Heating Substation (ITP) inside the building boundary with "
                        "weather-compensated control, achieving 12% to 24% indicative heating savings (mid 18%, "
                        "draft cost 190 to 330 UAH/m2, 15-year lifetime). Modifications to municipal Central "
                        "Heating Substations (CTP) are strictly out of scope because CTP assets belong to the "
                        "municipal district heating utility and are protected under wartime critical-infrastructure "
                        "OPSEC rules. Street address is optional in building profiles, and outage or generator "
                        "details are never aggregated into public location maps."
                    ),
                    (
                        "[ПОЛІТИКА МЕЖ КОМПЕТЕНЦІЇ ТА ВОЄННОГО OPSEC] Багатоквартирні будинки Рівного можуть "
                        "встановлювати або модернізувати будинковий індивідуальний тепловий пункт (ІТП) із "
                        "погодним регулюванням (орієнтовна економія тепла 12–24%, середня 18%, вартість "
                        "190–330 грн/м², строк служби 15 років). Будь-які зміни до муніципальних центральних "
                        "теплових пунктів (ЦТП) суворо виключені з рекомендацій через межі власності та "
                        "вимоги безпеки критичної інфраструктури (OPSEC). Адреса будинку є необов'язковою."
                    ),
                    {
                        "source_type": "municipal_policy",
                        "effective_date": "2026-09-01",
                    },
                ),
            ],
        },
        {
            "document_id": "rivne-sme-outage-resilience-ref",
            "document_name": "Rivne SME Premises Efficiency & Critical-Load Outage Backup Guide (Draft)",
            "language": "uk",
            "category_labels": ["sme_premises", "outage_resilience", "draft_pending_validation"],
            "service_labels": ["energy_advisory", "sme_premises"],
            "entities": ["sme_premises", "diesel generator", "solar pv", "lfp battery"],
            "units": [
                (
                    "sme-scope-and-backup",
                    (
                        "[SYNTHETIC / DRAFT SME REFERENCE 2026-09-01] The SME premises track assists small "
                        "businesses in Rivne (such as bakeries, retail premises, and small offices) with "
                        "building-envelope insulation and critical-load electrical backup sizing in kW during "
                        "wartime power outages. Small diesel generators deliver roughly 2.8 kWh per litre of fuel "
                        "(draft diesel cost 54 to 64 UAH/L, commercial electricity 8.60 UAH/kWh). Hybrid Solar PV "
                        "plus LFP battery kits (46000 to 70000 UAH/kW, 15-year life) or grid-charged LFP battery "
                        "buffers (18000 to 29000 UAH/kWh, 10-year life) cut generator fuel spend and emissions. "
                        "Industrial and production process audits (such as optimizing commercial baking ovens or "
                        "manufacturing lines) are explicitly outside municipal advisory scope."
                    ),
                    (
                        "[ПРОЄКТНИЙ ДОВІДНИК ДЛЯ МСБ 2026-09-01] Напрям для приміщень малого бізнесу Рівного "
                        "(пекарні, крамниці, офіси) охоплює утеплення приміщення та підбір резервного живлення "
                        "для критичного навантаження (кВт) під час відключень. Малий дизельний генератор дає "
                        "приблизно 2.8 кВт·год з 1 літра пального (орієнтовна ціна 54–64 грн/л, комерційна "
                        "електроенергія 8.60 грн/кВт·год). Гібридна СЕС + LFP (46000–70000 грн/кВт, 15 років) "
                        "або LFP-буфер (18000–29000 грн/кВт·год, 10 років) зменшують витрати на пальне. Аудит "
                        "промислових чи виробничих процесів (наприклад, пекарських печей) не входить до обсягу."
                    ),
                    {
                        "source_type": "sme_reference",
                        "validation_status": "draft_pending_energy_efficiency_office_validation",
                        "effective_date": "2026-09-01",
                    },
                ),
            ],
        },
        {
            "document_id": "rivne-synthetic-hoa-audit-summary",
            "document_name": "Synthetic Rivne 9-Storey Panel OSBB Reference Case (Fictional Pivnichnyi Fixture)",
            "language": "uk",
            "category_labels": ["synthetic_case", "residential_hoa", "dual_payback"],
            "service_labels": ["energy_advisory", "residential_hoa"],
            "entities": ["legal-osbb", "dbn-v.2.6-31:2021", "infra-itp", "prog-energodim"],
            "units": [
                (
                    "synthetic-dual-payback",
                    (
                        "[SYNTHETIC DEMO FIXTURE — FICTIONAL BUILDING] A fictional 1978 9-storey panel OSBB "
                        "multi-apartment block in Pivnichnyi District (4200 m2 heated area, district heating "
                        "540 Gcal/yr = 628.02 MWh/yr at 1.163 MWh/Gcal) illustrates why Rivne tracks dual payback "
                        "perspectives. Under the regulated residential district heating tariff (1913 UAH/Gcal "
                        "draft), unsubsidized Package B wall and roof insulation may show payback exceeding the "
                        "25-year lifetime ('not recovered within lifetime'). Evaluated with Energodim grant "
                        "co-financing or from the municipal fiscal perspective (actual unsubsidized heat production "
                        "cost 3850 UAH/Gcal draft), retrofit savings recover well within the 25-year measure life."
                    ),
                    (
                        "[СИНТЕТИЧНИЙ ДЕМОНСТРАЦІЙНИЙ ПРИКЛАД — ВИГАДАНИЙ БУДИНОК] Вигаданий 9-поверховий "
                        "панельний будинок ОСББ 1978 року в мікрорайоні Північний (4200 м², централізоване "
                        "опалення 540 Гкал/рік = 628.02 МВт·год/рік при 1.163 МВт·год/Гкал) показує важливість "
                        "подвійної окупності. За регульованим тарифом для населення (1913 грн/Гкал) повне "
                        "утеплення без гранту може перевищувати 25 років («не окуповується за строк служби»), "
                        "тоді як із грантом «Енергодім» або за фактичною муніципальною собівартістю тепла "
                        "(3850 грн/Гкал) інвестиція окуповується значно швидше."
                    ),
                    {
                        "source_type": "synthetic_case",
                        "synthetic": True,
                        "effective_date": "2026-09-01",
                    },
                ),
            ],
        },
    ]

    for doc in documents:
        store.ingest_chunks(
            document_id=doc["document_id"],
            document_name=doc["document_name"],
            url=f"/v1/documents/{doc['document_id']}/source",
            graph_name=RIVNE_GRAPH,
            language=doc["language"],
            category_labels=doc["category_labels"],
            service_labels=doc["service_labels"],
            units=doc["units"],
            entities=doc["entities"],
        )

    return len(documents)


SYNTHETIC_DEMO_ADVISOR_PROFILES: list[dict[str, Any]] = [
    {
        "profile_id": "demo-andriy-osbb-pivnichnyi",
        "label": "Synthetic Fixture: Andriy — 1978 Panel OSBB (Pivnichnyi District, Fictional)",
        "payload": {
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "district": "Pivnichnyi (synthetic fixture)",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 9,
            "floor_area_m2": 4200.0,
            "apartments_count": 72,
            "heating_system": "district_heating",
            "has_building_itp": False,
            "connected_to_municipal_ctp": True,
            "annual_heating_gcal": 540.0,
            "comfort_concerns": ["low_indoor_temperature", "wall_dampness", "window_drafts"],
        },
    },
    {
        "profile_id": "demo-iryna-bakery-sme",
        "label": "Synthetic Fixture: Iryna — Small Bakery Premises (Yuvileinyi District, Fictional)",
        "payload": {
            "track": "sme_premises",
            "legal_form": "SME",
            "district": "Yuvileinyi (synthetic fixture)",
            "building_type": "bakery_premises",
            "construction_year": 1988,
            "floors": 1,
            "floor_area_m2": 180.0,
            "heating_system": "electric",
            "annual_electricity_kwh": 38000.0,
            "critical_load_kw": 12.0,
            "outage_hours_per_day": 6.0,
            "diesel_generator_litres_per_month": 420.0,
            "comfort_concerns": ["power_outages", "window_drafts"],
        },
    },
]
