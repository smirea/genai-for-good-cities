# SPDX-License-Identifier: Apache-2.0
"""Idempotent synthetic Skopje Green Cadastre, Obligations, and GENIE.AI corpus seeder."""
from __future__ import annotations

import json
import math

from genie_overlay.dataprep import ExtractedUnit
from genie_overlay.geo import polygon_area_m2
from genie_overlay.store import SQLiteHybridStore

from projects.skopje.backend.domain import (
    OKF_GRAPH_NAME,
    REVIEW_APPROVED_LABEL,
    SYNTHETIC_TREE_ID_PREFIX,
    SkopjeDomainStore,
    normalize_ko,
    normalize_permit_key,
    parse_permit_units,
)

SEED_TIMESTAMP = "2026-12-01T09:00:00+00:00"

SYNTHETIC_PARCELS: list[dict[str, object]] = [
    # Explicit collision pair on KP 1234/1 across two distinct Cadastral Municipalities (KO).
    {
        "parcel_id": "PARCEL-KARPOS1-1234-1",
        "ko_display": "КО Карпош 1",
        "kp": "1234/1",
        "municipality_id": "SKP-MUN-KARPOS",
        "street_address": "Бул. Партизански Одреди бр. 64 (синтетичка локација)",
        "lon": 21.4092,
        "lat": 42.0021,
        "source_crs": "EPSG:6316",
    },
    {
        "parcel_id": "PARCEL-CENTAR1-1234-1",
        "ko_display": "КО Центар 1",
        "kp": "1234/1",
        "municipality_id": "SKP-MUN-CENTAR",
        "street_address": "Ул. Орце Николов бр. 42 (синтетичка локација)",
        "lon": 21.4318,
        "lat": 41.9968,
        "source_crs": "EPSG:6316",
    },
    {
        "parcel_id": "PARCEL-CAIR1-510-2",
        "ko_display": "КО Чаир 1",
        "kp": "510/2",
        "municipality_id": "SKP-MUN-CAIR",
        "street_address": "Ул. Цветан Димов / Rr. Cvetan Dimov (синтетичка локација)",
        "lon": 21.4414,
        "lat": 42.0157,
        "source_crs": "EPSG:6316",
    },
    {
        "parcel_id": "PARCEL-AERODROM-882-3",
        "ko_display": "КО Аеродром",
        "kp": "882/3",
        "municipality_id": "SKP-MUN-AERODROM",
        "street_address": "Бул. Јане Сандански бр. 31 (синтетичка локација)",
        "lon": 21.4664,
        "lat": 41.9860,
        "source_crs": "EPSG:32634",
    },
    {
        "parcel_id": "PARCEL-KISELAVODA-305-1",
        "ko_display": "КО Кисела Вода 1",
        "kp": "305/1",
        "municipality_id": "SKP-MUN-KISELA_VODA",
        "street_address": "Ул. Народни Херои бр. 18 (синтетичка локација)",
        "lon": 21.4425,
        "lat": 41.9768,
        "source_crs": "EPSG:4326",
    },
    {
        "parcel_id": "PARCEL-GAZIBABA-412-4",
        "ko_display": "КО Гази Баба",
        "kp": "412/4",
        "municipality_id": "SKP-MUN-GAZI_BABA",
        "street_address": "Бул. Александар Македонски бр. 12 (синтетичка локација)",
        "lon": 21.4682,
        "lat": 42.0124,
        "source_crs": "EPSG:6316",
    },
    {
        "parcel_id": "PARCEL-BUTEL-218-2",
        "ko_display": "КО Бутел",
        "kp": "218/2",
        "municipality_id": "SKP-MUN-BUTEL",
        "street_address": "Ул. Бутелска бр. 54 (синтетичка локација)",
        "lon": 21.4452,
        "lat": 42.0312,
        "source_crs": "EPSG:4326",
    },
    {
        "parcel_id": "PARCEL-GJORCE-611-1",
        "ko_display": "КО Ѓорче Петров",
        "kp": "611/1",
        "municipality_id": "SKP-MUN-GJORCE_PETROV",
        "street_address": "Ул. Ѓорче Петров бр. 27 (синтетичка локација)",
        "lon": 21.3534,
        "lat": 42.0073,
        "source_crs": "EPSG:4326",
    },
    {
        "parcel_id": "PARCEL-SARAJ-104-5",
        "ko_display": "КО Сарај",
        "kp": "104/5",
        "municipality_id": "SKP-MUN-SARAJ",
        "street_address": "Рекреативна зона Сарај (синтетичка локација)",
        "lon": 21.3254,
        "lat": 42.0002,
        "source_crs": "EPSG:4326",
    },
    {
        "parcel_id": "PARCEL-SUTO-77-1",
        "ko_display": "КО Шуто Оризари",
        "kp": "77/1",
        "municipality_id": "SKP-MUN-SUTO_ORIZARI",
        "street_address": "Ул. Индира Ганди бр. 14 (синтетичка локација)",
        "lon": 21.4253,
        "lat": 42.0402,
        "source_crs": "EPSG:4326",
    },
]

SYNTHETIC_TREES: list[tuple[str, str, str, str, str, str, str, float, str, float, float, str | None]] = [
    # (tree_id, parcel_id, ko, kp, mun_id, species, rank, dbh_cm, status, lon, lat, permit_ref)
    (f"{SYNTHETIC_TREE_ID_PREFIX}0001", "PARCEL-KARPOS1-1234-1", "КО Карпош 1", "1234/1", "SKP-MUN-KARPOS", "Tilia spp.", "genus", 30.0, "active", 21.4091, 42.0020, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0002", "PARCEL-KARPOS1-1234-1", "КО Карпош 1", "1234/1", "SKP-MUN-KARPOS", "Tilia spp.", "genus", 28.5, "active", 21.4093, 42.0021, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0003", "PARCEL-KARPOS1-1234-1", "КО Карпош 1", "1234/1", "SKP-MUN-KARPOS", "Platanus spp.", "genus", 41.2, "active", 21.4095, 42.0022, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0004", "PARCEL-KARPOS1-1234-1", "КО Карпош 1", "1234/1", "SKP-MUN-KARPOS", "Aesculus spp.", "genus", 34.0, "active", 21.4088, 42.0019, "SKP-2025-0118"),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0005", "PARCEL-CENTAR1-1234-1", "КО Центар 1", "1234/1", "SKP-MUN-CENTAR", "Platanus orientalis", "species", 64.0, "active", 21.4317, 41.9967, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0006", "PARCEL-CENTAR1-1234-1", "КО Центар 1", "1234/1", "SKP-MUN-CENTAR", "Tilia spp.", "genus", 29.4, "active", 21.4319, 41.9969, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0007", "PARCEL-CENTAR1-1234-1", "КО Центар 1", "1234/1", "SKP-MUN-CENTAR", "Tilia tomentosa", "species", 33.1, "active", 21.4321, 41.9966, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0008", "PARCEL-CAIR1-510-2", "КО Чаир 1", "510/2", "SKP-MUN-CAIR", "Platanus spp.", "genus", 38.0, "active", 21.4413, 42.0156, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0009", "PARCEL-CAIR1-510-2", "КО Чаир 1", "510/2", "SKP-MUN-CAIR", "Tilia spp.", "genus", 26.2, "active", 21.4415, 42.0158, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0010", "PARCEL-CAIR1-510-2", "КО Чаир 1", "510/2", "SKP-MUN-CAIR", "Acer spp.", "genus", 22.0, "removed", 21.4416, 42.0155, "SKP-2025-0089"),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0011", "PARCEL-AERODROM-882-3", "КО Аеродром", "882/3", "SKP-MUN-AERODROM", "Tilia spp.", "genus", 24.5, "active", 21.4663, 41.9859, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0012", "PARCEL-AERODROM-882-3", "КО Аеродром", "882/3", "SKP-MUN-AERODROM", "Betula spp.", "genus", 19.0, "removed", 21.4665, 41.9861, "SKP-2026-0041"),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0013", "PARCEL-KISELAVODA-305-1", "КО Кисела Вода 1", "305/1", "SKP-MUN-KISELA_VODA", "Aesculus spp.", "genus", 31.8, "active", 21.4424, 41.9767, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0014", "PARCEL-KISELAVODA-305-1", "КО Кисела Вода 1", "305/1", "SKP-MUN-KISELA_VODA", "Tilia spp.", "genus", 27.0, "active", 21.4426, 41.9769, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0015", "PARCEL-GAZIBABA-412-4", "КО Гази Баба", "412/4", "SKP-MUN-GAZI_BABA", "Pinus spp.", "genus", 35.5, "active", 21.4681, 42.0123, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0016", "PARCEL-GAZIBABA-412-4", "КО Гази Баба", "412/4", "SKP-MUN-GAZI_BABA", "Quercus spp.", "genus", 44.0, "active", 21.4684, 42.0125, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0017", "PARCEL-BUTEL-218-2", "КО Бутел", "218/2", "SKP-MUN-BUTEL", "Acer spp.", "genus", 25.0, "active", 21.4451, 42.0311, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0018", "PARCEL-BUTEL-218-2", "КО Бутел", "218/2", "SKP-MUN-BUTEL", "Fraxinus spp.", "genus", 28.0, "active", 21.4454, 42.0313, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0019", "PARCEL-GJORCE-611-1", "КО Ѓорче Петров", "611/1", "SKP-MUN-GJORCE_PETROV", "Platanus spp.", "genus", 39.2, "active", 21.3533, 42.0072, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0020", "PARCEL-GJORCE-611-1", "КО Ѓорче Петров", "611/1", "SKP-MUN-GJORCE_PETROV", "Tilia spp.", "genus", 23.8, "active", 21.3536, 42.0074, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0021", "PARCEL-SARAJ-104-5", "КО Сарај", "104/5", "SKP-MUN-SARAJ", "Platanus orientalis", "species", 71.0, "active", 21.3253, 42.0001, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0022", "PARCEL-SARAJ-104-5", "КО Сарај", "104/5", "SKP-MUN-SARAJ", "Quercus spp.", "genus", 48.5, "active", 21.3256, 42.0003, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0023", "PARCEL-SUTO-77-1", "КО Шуто Оризари", "77/1", "SKP-MUN-SUTO_ORIZARI", "Acer spp.", "genus", 18.4, "active", 21.4252, 42.0401, None),
    (f"{SYNTHETIC_TREE_ID_PREFIX}0024", "PARCEL-SUTO-77-1", "КО Шуто Оризари", "77/1", "SKP-MUN-SUTO_ORIZARI", "Tilia spp.", "genus", 21.0, "active", 21.4255, 42.0403, None),
]

SYNTHETIC_ZONES: list[dict[str, object]] = [
    {
        "zone_id": "SKP-ZONE-01",
        "name": "Градски парк / Parku i Qytetit (Synthetic Boundary Segment)",
        "municipality_id": "SKP-MUN-CENTAR",
        "zone_type": "urban_park",
        "related_document_id": "SKP-DOC-CADASTRE-01",
        "coordinates": [[[21.4165, 42.0040], [21.4250, 42.0040], [21.4250, 42.0095], [21.4165, 42.0095], [21.4165, 42.0040]]],
    },
    {
        "zone_id": "SKP-ZONE-02",
        "name": "Зелен појас Карпош 1 / Brezi i Gjelbër Karposh 1 (Synthetic)",
        "municipality_id": "SKP-MUN-KARPOS",
        "zone_type": "boulevard_corridor",
        "related_document_id": "SKP-DOC-KARPOS-03",
        "coordinates": [[[21.4060, 42.0005], [21.4125, 42.0005], [21.4125, 42.0038], [21.4060, 42.0038], [21.4060, 42.0005]]],
    },
    {
        "zone_id": "SKP-ZONE-03",
        "name": "Парк Чаир / Parku i Çairit (Synthetic)",
        "municipality_id": "SKP-MUN-CAIR",
        "zone_type": "neighborhood_park",
        "related_document_id": "SKP-DOC-CAIR-04",
        "coordinates": [[[21.4385, 42.0138], [21.4440, 42.0138], [21.4440, 42.0175], [21.4385, 42.0175], [21.4385, 42.0138]]],
    },
    {
        "zone_id": "SKP-ZONE-04",
        "name": "Парк Јане Сандански Аеродром (Synthetic)",
        "municipality_id": "SKP-MUN-AERODROM",
        "zone_type": "neighborhood_park",
        "related_document_id": "SKP-DOC-AERODROM-06",
        "coordinates": [[[21.4630, 41.9840], [21.4695, 41.9840], [21.4695, 41.9880], [21.4630, 41.9880], [21.4630, 41.9840]]],
    },
    {
        "zone_id": "SKP-ZONE-05",
        "name": "Парк-шума Гази Баба / Park-Pylli Gazi Babë (Synthetic Edge)",
        "municipality_id": "SKP-MUN-GAZI_BABA",
        "zone_type": "forest_park",
        "related_document_id": "SKP-DOC-CADASTRE-01",
        "coordinates": [[[21.4620, 42.0090], [21.4740, 42.0090], [21.4740, 42.0160], [21.4620, 42.0160], [21.4620, 42.0090]]],
    },
    {
        "zone_id": "SKP-ZONE-06",
        "name": "Парк Кисела Вода (Synthetic)",
        "municipality_id": "SKP-MUN-KISELA_VODA",
        "zone_type": "neighborhood_park",
        "related_document_id": "SKP-DOC-AERODROM-06",
        "coordinates": [[[21.4395, 41.9745], [21.4455, 41.9745], [21.4455, 41.9790], [21.4395, 41.9790], [21.4395, 41.9745]]],
    },
]

SYNTHETIC_OBLIGATIONS: list[dict[str, object]] = [
    {
        "obligation_id": "OBL-SEED-CAIR-001",
        "permit_no": "SKP-2025-0089",
        "issuing_authority": "City of Skopje",
        "municipality_id": "SKP-MUN-CAIR",
        "ko_display": "КО Чаир 1",
        "kp": "510/2",
        "required_trees": 8,
        "verified_trees": 0,
        "species_canonical": "Tilia spp.",
        "due_date": "2026-06-30",
        "status": "overdue",
        "lon": 21.4414,
        "lat": 42.0157,
        "related_document_id": "SKP-DOC-CAIR-04",
    },
    {
        "obligation_id": "OBL-SEED-AERO-002",
        "permit_no": "SKP-2026-0041",
        "issuing_authority": "City of Skopje",
        "municipality_id": "SKP-MUN-AERODROM",
        "ko_display": "КО Аеродром",
        "kp": "882/3",
        "required_trees": 12,
        "verified_trees": 0,
        "species_canonical": "Acer spp.",
        "due_date": "2027-04-30",
        "status": "planned",
        "lon": 21.4664,
        "lat": 41.9860,
        "related_document_id": "SKP-DOC-AERODROM-06",
    },
    {
        "obligation_id": "OBL-SEED-CENT-003",
        "permit_no": "SKP-2025-0204",
        "issuing_authority": "City of Skopje",
        "municipality_id": "SKP-MUN-CENTAR",
        "ko_display": "КО Центар 1",
        "kp": "1234/1",
        "required_trees": 5,
        "verified_trees": 0,
        "species_canonical": "Tilia spp.",
        "due_date": "2026-11-30",
        "status": "executed",
        "lon": 21.4318,
        "lat": 41.9968,
        "related_document_id": "SKP-DOC-COMPENSATORY-02",
    },
    {
        "obligation_id": "OBL-SEED-KARP-004",
        "permit_no": "SKP-2025-0118",
        "issuing_authority": "City of Skopje",
        "municipality_id": "SKP-MUN-KARPOS",
        "ko_display": "КО Карпош 1",
        "kp": "1234/1",
        "required_trees": 4,
        "verified_trees": 4,
        "species_canonical": "Aesculus spp.",
        "due_date": "2026-05-15",
        "status": "verified",
        "lon": 21.4092,
        "lat": 42.0021,
        "related_document_id": "SKP-DOC-KARPOS-03",
    },
]

SYNTHETIC_GENIE_DOCS: list[dict[str, object]] = [
    {
        "document_id": "SKP-DOC-CADASTRE-01",
        "document_name": "Skopje Green Cadastre Inventory Protocol (Synthetic Demo)",
        "language": "mk",
        "category_labels": [REVIEW_APPROVED_LABEL, "cadastre_protocol"],
        "service_labels": ["green_cadastre"],
        "entities": ["Green Cadastre", "Зелен катастар", "PE Parks and Greenery", "City of Skopje", "Tilia spp.", "Platanus spp."],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] PE Parks and Greenery (ЈП Паркови и зеленило) maintains the City of Skopje "
            "Green Cadastre (Зелен катастар / Kadastra e Gjelbër). Tree records use synthetic placeholder prefix "
            "SKP-TREE-* until the live municipal schema is confirmed in Phase 2. Trunk circumference measured at 1.3 m "
            "(обем на стебло) converts deterministically to diameter at breast height using DBH = circumference / pi "
            "(for example, 94.25 cm circumference equals 30.0 cm DBH). Vernacular genus names stay at genus rank: "
            "липа maps to Tilia spp. (never Tilia tomentosa without field verification) and платан maps to Platanus spp. "
            "(never Platanus orientalis unless explicitly recorded as чинар)."
        ),
        "original_text": (
            "[СИНТЕТИЧКИ ДЕМО ДОКУМЕНТ] ЈП Паркови и зеленило го одржува Зелениот катастар на Град Скопје. "
            "Обемот на стебло се пресметува во дијаметар на градна висина преку DBH = обем / pi. "
            "Видот липа се евидентира како Tilia spp., а платан како Platanus spp. до теренска ботаничка верификација."
        ),
    },
    {
        "document_id": "SKP-DOC-COMPENSATORY-02",
        "document_name": "Compensatory Planting & Anti-Greenwashing Governance Rule (Synthetic Demo)",
        "language": "mk",
        "category_labels": [REVIEW_APPROVED_LABEL, "compensatory_policy"],
        "service_labels": ["green_cadastre", "compensatory_obligations"],
        "entities": ["Green Cadastre", "City of Skopje", "Centar", "КО Центар 1", "SKP-2025-0204"],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] A planned compensatory tree is not counted as an active tree in the official "
            "Green Cadastre. Approved tree-removal permits register replacement planting commitments in the separate "
            "Compensatory Planting Obligations Register with lifecycle states planned, executed, verified, and overdue. "
            "For example, permit SKP-2025-0204 at KO Centar 1 / KP 1234/1 records 5 Tilia spp. replacement trees currently "
            "marked executed and awaiting field verification by an authorized Green Cadastre approver before entry into "
            "official Cadastre GeoJSON exports. The assistant never issues permitting or enforcement decisions."
        ),
        "original_text": (
            "[СИНТЕТИЧКИ ДЕМО ДОКУМЕНТ] Планираното заменско садење не се запишува како постојно дрво во официјалниот "
            "Зелен катастар додека не се потврди на терен (planned -> executed -> verified). За одобрение SKP-2025-0204 "
            "во КО Центар 1 / КП 1234/1 се евидентирани 5 садници Tilia spp. во статус извршено, пред теренска верификација."
        ),
    },
    {
        "document_id": "SKP-DOC-KARPOS-03",
        "document_name": "Karposh 1 & Partizanski Odredi Canopy & Replacement Summary (Synthetic Demo)",
        "language": "mk",
        "category_labels": [REVIEW_APPROVED_LABEL, "municipality:SKP-MUN-KARPOS"],
        "service_labels": ["green_cadastre", "compensatory_obligations"],
        "entities": ["Karpoš", "Карпош", "Karposh", "КО Карпош 1", "KP 1234/1", "SKP-2025-0118", "SKP-ZONE-02"],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] In municipality Karposh (Карпош / Karpoš, SKP-MUN-KARPOS), cadastral parcel "
            "KO Karposh 1 / KP 1234/1 along Partizanski Odredi Boulevard holds active official Cadastre trees including "
            "SKP-TREE-0001 (Tilia spp., 30.0 cm DBH), SKP-TREE-0002 (Tilia spp., 28.5 cm DBH), SKP-TREE-0003 (Platanus spp., "
            "41.2 cm DBH), and verified compensatory replacement planting from reviewed permit SKP-2025-0118 (4 Aesculus spp. "
            "verified on site). Always specify Cadastral Municipality KO Karposh 1 because KP 1234/1 also exists in KO Centar 1."
        ),
        "original_text": (
            "[СИНТЕТИЧКИ ДЕМО ДОКУМЕНТ] Во општина Карпош, на КО Карпош 1 / КП 1234/1 покрај Бул. Партизански Одреди, "
            "во Зелениот катастар се евидентирани активни дрвја Tilia spp. и Platanus spp., како и 4 верификувани заменски "
            "садници Aesculus spp. по одобрение SKP-2025-0118. Секогаш наведете КО Карпош 1 поради дуплирање на КП 1234/1 со КО Центар 1."
        ),
    },
    {
        "document_id": "SKP-DOC-CAIR-04",
        "document_name": "Chair / Cair Heat-Island & Overdue Replacement Planting Brief (Synthetic Demo)",
        "language": "sq",
        "category_labels": [REVIEW_APPROVED_LABEL, "municipality:SKP-MUN-CAIR"],
        "service_labels": ["green_cadastre", "compensatory_obligations"],
        "entities": ["Čair", "Чаир", "Çair", "КО Чаир 1", "KP 510/2", "SKP-2025-0089", "SKP-ZONE-03"],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] In municipality Chair (Чаир / Čair / Çair, SKP-MUN-CAIR), synthetic demonstration "
            "Urban Heat Island and Biotope layers indicate elevated summer heat delta (+4.2 C) and low canopy cover (11.6%). "
            "Reviewed permit SKP-2025-0089 at KO Cair 1 / KP 510/2 recorded the removal of tree SKP-TREE-0010 (Acer spp.) "
            "and an overdue compensatory replacement planting obligation of 8 Tilia spp. trees due 2026-06-30. "
            "These 8 trees remain unverified in the Obligations Register and are excluded from official Green Cadastre totals."
        ),
        "original_text": (
            "[DOKUMENT SINTETIK DEMO] Në Komunën e Çairit (Чаир / Çair, KK Çair 1, PK 510/2), shtresat sintetike të "
            "ishullit të nxehtësisë urbane tregojnë +4.2 C dhe mbulim të ulët të kurorave (11.6%). Leja e rishikuar "
            "SKP-2025-0089 ka një detyrim të vonuar për mbjellje kompensuese prej 8 pemësh Tilia spp. me afat 2026-06-30, "
            "të cilat nuk numërohen në Kadastrën e Gjelbër deri në verifikim në terren."
        ),
    },
    {
        "document_id": "SKP-DOC-PERMIT-PROC-05",
        "document_name": "Permit, DUP vs GUP, BoQ & CRS Extraction Standard (Synthetic Demo)",
        "language": "mk",
        "category_labels": [REVIEW_APPROVED_LABEL, "extraction_standard"],
        "service_labels": ["green_cadastre"],
        "entities": ["ДУП", "ГУП", "предмер-пресметка", "EPSG:6316", "EPSG:32634", "EPSG:4326"],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] Construction permits, Detailed Urban Plans (ДУП / DUP), General Urban Plans (ГУП / GUP), "
            "and Bills of Quantities (предмер-пресметка / paramasë) enter the extraction queue with exact page, table, or DXF "
            "layer citations. Private individual investor names and 13-digit EMBG IDs are redacted before storage and indexing. "
            "Coordinate reference systems (EPSG:6316 Macedonia State CRS, EPSG:32634 UTM 34N, EPSG:4326 WGS84) are read "
            "dynamically from input metadata with datum transformation uncertainty logged. Proprietary DWG files are rejected "
            "under Apache 2.0 / non-copyleft rules; DXF extraction via MIT ezdxf is flagged experimental pending Phase 2 city files."
        ),
        "original_text": (
            "[СИНТЕТИЧКИ ДЕМО ДОКУМЕНТ] Одобренијата за градење, ДУП, ГУП и предмер-пресметките се обработуваат со прецизен "
            "локатор (страница, табела или DXF слој). Личните податоци и ЕМБГ на приватните инвеститори се анонимизираат "
            "пред индексирање. Координатните системи (EPSG:6316, EPSG:32634, EPSG:4326) се читаат динамички."
        ),
    },
    {
        "document_id": "SKP-DOC-AERODROM-06",
        "document_name": "Aerodrom & Kisela Voda Planned Replacement Planting Register Extract (Synthetic Demo)",
        "language": "mk",
        "category_labels": [REVIEW_APPROVED_LABEL, "municipality:SKP-MUN-AERODROM", "municipality:SKP-MUN-KISELA_VODA"],
        "service_labels": ["compensatory_obligations"],
        "entities": ["Aerodrom", "Аеродром", "Kisela Voda", "Кисела Вода", "SKP-2026-0041", "SKP-ZONE-04"],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] Reviewed permit SKP-2026-0041 in Aerodrom (КО Аеродром / КП 882/3, Jane Sandanski "
            "corridor) recorded removal of 1 Betula spp. tree (SKP-TREE-0012) and registered a planned compensatory planting "
            "obligation for 12 Acer spp. trees due 2027-04-30 in the Obligations Register. Nearby Jane Sandanski Park "
            "(SKP-ZONE-04) and Kisela Voda Park (SKP-ZONE-06) remain official Green Cadastre green zones."
        ),
        "original_text": (
            "[СИНТЕТИЧКИ ДЕМО ДОКУМЕНТ] Одобрението SKP-2026-0041 во Аеродром (КО Аеродром / КП 882/3) евидентира сеча на "
            "1 бреза (SKP-TREE-0012) и 12 планирани заменски садници Acer spp. со рок до 2027-04-30 во Регистарот на обврски."
        ),
    },
    {
        "document_id": "SKP-DOC-ORIENTAL-PLANE-07",
        "document_name": "Heritage Platanus orientalis (Chinar) Inventory Note (Synthetic Demo)",
        "language": "mk",
        "category_labels": [REVIEW_APPROVED_LABEL, "botanical_guidance"],
        "service_labels": ["green_cadastre"],
        "entities": ["Platanus orientalis", "Platanus spp.", "Centar", "Saraj"],
        "english_text": (
            "[SYNTHETIC DEMO DOCUMENT] Mature Platanus orientalis (чинар / çinar) specimens such as SKP-TREE-0005 in "
            "KO Centar 1 / KP 1234/1 (DBH 64.0 cm) and SKP-TREE-0021 in KO Saraj / KP 104/5 (DBH 71.0 cm) are tracked "
            "explicitly at species rank when documented as чинар. Generic permit mentions of платан or rrapi must remain "
            "at genus rank Platanus spp. so unverified trees are not misclassified as heritage Platanus orientalis."
        ),
        "original_text": (
            "[СИНТЕТИЧКИ ДЕМО ДОКУМЕНТ] Старите примероци на чинар (Platanus orientalis) во Центар и Сарај се водат на "
            "ниво на вид само кога се изрично потврдени. Општиот назив платан останува на ниво на род (Platanus spp.)."
        ),
    },
]


def seed_skopje_data(domain_store: SkopjeDomainStore, genie_store: SQLiteHybridStore) -> dict[str, int]:
    """Idempotently populate synthetic Skopje Green Cadastre, Obligations, 1 demo proposal, and GENIE.AI corpus."""
    conn = domain_store._conn
    cur = conn.cursor()

    existing_parcels = cur.execute("SELECT COUNT(*) AS c FROM parcels").fetchone()["c"]
    if existing_parcels == 0:
        for p in SYNTHETIC_PARCELS:
            cur.execute(
                """
                INSERT INTO parcels
                    (parcel_id, ko_display, ko_norm, kp, municipality_id, street_address, lon, lat, source_crs)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["parcel_id"],
                    p["ko_display"],
                    normalize_ko(str(p["ko_display"])),
                    p["kp"],
                    p["municipality_id"],
                    p["street_address"],
                    p["lon"],
                    p["lat"],
                    p["source_crs"],
                ),
            )

    existing_trees = cur.execute("SELECT COUNT(*) AS c FROM cadastre_trees").fetchone()["c"]
    if existing_trees == 0:
        for t in SYNTHETIC_TREES:
            tree_id, parcel_id, ko, kp, mun_id, species, rank, dbh_cm, status, lon, lat, permit_ref = t
            cur.execute(
                """
                INSERT INTO cadastre_trees
                    (tree_id, parcel_id, ko_display, kp, municipality_id, species_canonical, taxonomic_rank,
                     dbh_cm, circumference_cm, status, lon, lat, source_crs, permit_ref, verified_by, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EPSG:4326', ?, 'Synthetic Seed Baseline', ?)
                """,
                (
                    tree_id,
                    parcel_id,
                    ko,
                    kp,
                    mun_id,
                    species,
                    rank,
                    dbh_cm,
                    round(dbh_cm * math.pi, 2),
                    status,
                    lon,
                    lat,
                    permit_ref,
                    SEED_TIMESTAMP,
                ),
            )

    existing_zones = cur.execute("SELECT COUNT(*) AS c FROM cadastre_zones").fetchone()["c"]
    if existing_zones == 0:
        for z in SYNTHETIC_ZONES:
            coords = z["coordinates"]
            area = round(polygon_area_m2(coords, utm_epsg="EPSG:32634"), 1)  # type: ignore[arg-type]
            geom = {"type": "Polygon", "coordinates": coords}
            cur.execute(
                """
                INSERT INTO cadastre_zones
                    (zone_id, name, municipality_id, zone_type, area_m2, geometry_json, source_crs, related_document_id)
                VALUES (?, ?, ?, ?, ?, ?, 'EPSG:4326', ?)
                """,
                (
                    z["zone_id"],
                    z["name"],
                    z["municipality_id"],
                    z["zone_type"],
                    area,
                    json.dumps(geom),
                    z["related_document_id"],
                ),
            )

    existing_obls = cur.execute("SELECT COUNT(*) AS c FROM obligations").fetchone()["c"]
    if existing_obls == 0:
        for o in SYNTHETIC_OBLIGATIONS:
            cur.execute(
                """
                INSERT INTO obligations
                    (obligation_id, dedup_key, permit_no, issuing_authority, proposal_id, municipality_id,
                     ko_display, kp, required_trees, verified_trees, species_canonical, due_date, status,
                     lon, lat, related_document_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    o["obligation_id"],
                    normalize_permit_key(str(o["permit_no"]), str(o["issuing_authority"])),
                    o["permit_no"],
                    o["issuing_authority"],
                    o["municipality_id"],
                    o["ko_display"],
                    o["kp"],
                    o["required_trees"],
                    o["verified_trees"],
                    o["species_canonical"],
                    o["due_date"],
                    o["status"],
                    o["lon"],
                    o["lat"],
                    o["related_document_id"],
                    SEED_TIMESTAMP,
                    SEED_TIMESTAMP,
                ),
            )

    # Seed one ready-to-review synthetic bilingual permit proposal in Chair so UI opens with live queue data.
    existing_props = cur.execute("SELECT COUNT(*) AS c FROM proposals").fetchone()["c"]
    if existing_props == 0:
        demo_text = (
            "Leje / Одобрение Бр. SKP-2026-DEMO-07: сеча на 1 дрво платан (обем на стебло 119.38 cm) "
            "на КО Чаир 1, КП 510/2 (KK Çair 1, PK 510/2). Задолжително заменско садење / Mbjellje kompensuese: "
            "4 дрвја до 2027-05-31. Инвеститор: Приватно лице Демо, ЕМБГ 0101980450001."
        )
        parsed = parse_permit_units(
            units=[ExtractedUnit(locator="page:1", text=demo_text, metadata={"page": 1})],
            extraction_method="text_layer",
            base_confidence=0.93,
            base_flags=[],
            permit_no="SKP-2026-DEMO-07",
            issuing_authority="City of Skopje",
            language="mk",
        )
        ext = domain_store.upsert_extraction(
            parsed=parsed,
            source_filename="synthetic_demo_cair_permit.pdf",
            actor_sub="seed-system",
            actor_name="Synthetic Seed Loader",
            actor_roles={"cadastre_reviewer"},
        )
        domain_store.create_or_refresh_proposal(
            extraction_id=ext["extraction_id"],
            actor_sub="seed-system",
            actor_name="Synthetic Seed Loader",
            actor_roles={"cadastre_reviewer"},
        )

    conn.commit()

    existing_docs = {d["document_id"] for d in genie_store.list_documents()}
    ingested_docs = 0
    for doc in SYNTHETIC_GENIE_DOCS:
        doc_id = str(doc["document_id"])
        if doc_id in existing_docs:
            continue
        genie_store.ingest_chunks(
            document_id=doc_id,
            document_name=str(doc["document_name"]),
            url=f"/v1/documents/{doc_id}/source",
            graph_name=OKF_GRAPH_NAME,
            language=str(doc["language"]),
            category_labels=list(doc["category_labels"]),  # type: ignore[arg-type]
            service_labels=list(doc["service_labels"]),  # type: ignore[arg-type]
            units=[
                (
                    "section:1",
                    str(doc["english_text"]),
                    str(doc["original_text"]),
                    {"synthetic_demo_data": True, "review_status": "approved"},
                )
            ],
            entities=list(doc["entities"]),  # type: ignore[arg-type]
        )
        ingested_docs += 1

    return {
        "parcels": len(SYNTHETIC_PARCELS),
        "trees": len(SYNTHETIC_TREES),
        "zones": len(SYNTHETIC_ZONES),
        "obligations": len(SYNTHETIC_OBLIGATIONS),
        "genie_docs_ingested": ingested_docs,
    }
