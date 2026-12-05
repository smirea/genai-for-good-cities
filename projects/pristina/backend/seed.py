# SPDX-License-Identifier: Apache-2.0
"""Idempotent synthetic municipal corpus and telemetry snapshots for Pristina, Kosovo¹ (BUILT_SYNTHETIC)."""
from __future__ import annotations

from typing import Any

from genie_overlay.store import SQLiteHybridStore

from projects.pristina.backend.domain import (
    BusStop,
    FeedbackRawCell,
    NeighborhoodCluster,
    RouteSnapshotMetrics,
    SocialSentimentItem,
)

ACTIVE_SNAPSHOT_ID = "2026-11-w4"

SNAPSHOT_METADATA: dict[str, dict[str, Any]] = {
    "2026-11-w4": {
        "snapshot_id": "2026-11-w4",
        "captured_at": "2026-11-28T08:00:00Z",
        "period_label": "2026-11-22 to 2026-11-28 (Synthetic Demo Fixture)",
        "data_sources": [
            "Trafiku Urban Synthetic Schedule & GPS Snapshot",
            "Prishtina Smart City IoT Traffic Monitoring Digest (Synthetic)",
            "Municipal Resident Feedback & Kuleta Digjitale Summary (Synthetic)",
        ],
        "synthetic_fixture": True,
    },
    "2026-10-w4": {
        "snapshot_id": "2026-10-w4",
        "captured_at": "2026-10-31T08:00:00Z",
        "period_label": "2026-10-25 to 2026-10-31 (Synthetic Comparison Fixture)",
        "data_sources": [
            "Trafiku Urban Synthetic Schedule & GPS Snapshot (October Baseline)",
            "Municipal Resident Feedback Summary (Synthetic)",
        ],
        "synthetic_fixture": True,
    },
}


def _build_stops() -> dict[str, BusStop]:
    return {
        "PR-STP-BREGU": BusStop(
            stop_id="PR-STP-BREGU",
            name_sq="Bregu i Diellit — Qendra Tregtare",
            name_sr_latn="Sunčani Breg — Tržni centar",
            name_sr_cyrl="Сунчани Брег — Тржни центар",
            name_en="Bregu i Diellit / Sunčani Breg Center",
            neighborhood_id="bregu_i_diellit",
            lon=21.1740,
            lat=42.6502,
        ),
        "PR-STP-ULPIANA": BusStop(
            stop_id="PR-STP-ULPIANA",
            name_sq="Ulpiana — Bulevardi Dëshmorët e Kombit",
            name_sr_latn="Ulpijana — Bulevar",
            name_sr_cyrl="Улпијана — Булевар",
            name_en="Ulpiana / Ulpijana Boulevard",
            neighborhood_id="ulpiana",
            lon=21.1640,
            lat=42.6512,
        ),
        "PR-STP-QENDRA": BusStop(
            stop_id="PR-STP-QENDRA",
            name_sq="Qendra — Katedralja / Grand",
            name_sr_latn="Centar — Katedrala / Grand",
            name_sr_cyrl="Центар — Катедрала / Гранд",
            name_en="Qendra / Centar Main Stop",
            neighborhood_id="qendra",
            lon=21.1653,
            lat=42.6626,
        ),
        "PR-STP-DARDANIA": BusStop(
            stop_id="PR-STP-DARDANIA",
            name_sq="Dardania — Kurrizi",
            name_sr_latn="Dardanija — Kurizi",
            name_sr_cyrl="Дарданија — Куризи",
            name_en="Dardania / Dardanija Kurrizi",
            neighborhood_id="dardania",
            lon=21.1532,
            lat=42.6550,
        ),
        "PR-STP-EMSHIR": BusStop(
            stop_id="PR-STP-EMSHIR",
            name_sq="Emshir — Stacioni i Autobusëve",
            name_sr_latn="Emšir — Autobuska stanica",
            name_sr_cyrl="Емшир — Аутобуска станица",
            name_en="Emshir Bus Station Junction",
            neighborhood_id="emshir",
            lon=21.1476,
            lat=42.6524,
        ),
        "PR-STP-KALABRIA-N": BusStop(
            stop_id="PR-STP-KALABRIA-N",
            name_sq="Kalabria — Hyrja Veriore",
            name_sr_latn="Kalabrija — Severni ulaz",
            name_sr_cyrl="Калабрија — Северни улаз",
            name_en="Kalabria North Entrance",
            neighborhood_id="kalabria_sw",
            lon=21.1448,
            lat=42.6462,
        ),
        "PR-STP-MATI-RRETHI": BusStop(
            stop_id="PR-STP-MATI-RRETHI",
            name_sq="Rrethi i Matit — Mati 1",
            name_sr_latn="Kružni tok Mati — Mati 1",
            name_sr_cyrl="Кружни ток Мати — Мати 1",
            name_en="Mati Roundabout / Mati 1",
            neighborhood_id="mati_1",
            lon=21.1818,
            lat=42.6486,
        ),
        "PR-STP-VETERNIK-RING": BusStop(
            stop_id="PR-STP-VETERNIK-RING",
            name_sq="Veternik — Rrethrrotullimi i Unazës",
            name_sr_latn="Veternik — Kružni tok obilaznice",
            name_sr_cyrl="Ветерник — Кружни ток обилазнице",
            name_en="Veternik Ring Road Junction",
            neighborhood_id="veternik_south",
            lon=21.1535,
            lat=42.6345,
        ),
        "PR-STP-ARBERIA": BusStop(
            stop_id="PR-STP-ARBERIA",
            name_sq="Arbëria / Dragodan — Shkallët",
            name_sr_latn="Dragodan / Arbëria — Stepenice",
            name_sr_cyrl="Драгодан / Арберија — Степенице",
            name_en="Arbëria / Dragodan Steps",
            neighborhood_id="arberia_dragodan",
            lon=21.1552,
            lat=42.6671,
        ),
        "PR-STP-GERMIA": BusStop(
            stop_id="PR-STP-GERMIA",
            name_sq="Gërmia — Hyrja e Parkut",
            name_sr_latn="Germija — Ulaz u park",
            name_sr_cyrl="Гермија — Улаз у парк",
            name_en="Gërmia / Germija Park Gate",
            neighborhood_id="germia",
            lon=21.1988,
            lat=42.6688,
        ),
        "PR-STP-MATIQAN": BusStop(
            stop_id="PR-STP-MATIQAN",
            name_sq="Matiqan — Rruga Muharrem Fejza Lindje",
            name_sr_latn="Matičane — Istočni prilaz",
            name_sr_cyrl="Матичане — Источни прилаз",
            name_en="Matiqan / Matičane East Approach",
            neighborhood_id="matiqan",
            lon=21.1895,
            lat=42.6468,
        ),
        "PR-STP-KODRA": BusStop(
            stop_id="PR-STP-KODRA",
            name_sq="Kodra e Trimave — Qendra",
            name_sr_latn="Vranjevac — Centar",
            name_sr_cyrl="Врањевац — Центар",
            name_en="Kodra e Trimave Hub",
            neighborhood_id="kodra_e_trimave",
            lon=21.1695,
            lat=42.6752,
        ),
        "PR-STP-FK-BORDER": BusStop(
            stop_id="PR-STP-FK-BORDER",
            name_sq="Kufiri Komunal Prishtinë — Zona Industriale",
            name_sr_latn="Opštinska granica Prištine — Industrijska zona",
            name_sr_cyrl="Општинска граница Приштине — Индустријска зона",
            name_en="Pristina Municipal Boundary (Industrial Zone)",
            neighborhood_id="industrial_west",
            lon=21.1240,
            lat=42.6455,
            inside_pristina_jurisdiction=True,
        ),
        "EXT-STP-FUSHEKOSOVE": BusStop(
            stop_id="EXT-STP-FUSHEKOSOVE",
            name_sq="Fushë Kosovë — Stacioni (Komunë e Veçantë)",
            name_sr_latn="Kosovo Polje — Stanica (Posebna opština)",
            name_sr_cyrl="Косово Поље — Станица (Посебна општина)",
            name_en="Fushë Kosovë / Kosovo Polje Terminus (Outside Pristina Jurisdiction)",
            neighborhood_id="fushe_kosove_ext",
            lon=21.0965,
            lat=42.6340,
            inside_pristina_jurisdiction=False,
        ),
        "EXT-STP-AIRPORT": BusStop(
            stop_id="EXT-STP-AIRPORT",
            name_sq="Aeroporti Ndërkombëtar i Prishtinës (Jashtë Komunës së Prishtinës)",
            name_sr_latn="Međunarodni aerodrom Priština (Van opštine Priština)",
            name_sr_cyrl="Међународни аеродром Приштина (Ван општине Приштина)",
            name_en="Pristina International Airport Terminal (Outside Pristina Municipal Boundary)",
            neighborhood_id="airport_ext",
            lon=21.0358,
            lat=42.5728,
            inside_pristina_jurisdiction=False,
        ),
    }


def build_snapshot_routes() -> dict[str, list[RouteSnapshotMetrics]]:
    s = _build_stops()
    fk_scope_note = (
        "Fushë Kosovë / Kosovo Polje is a separate neighboring municipality; "
        "Pristina municipal transit statistics apply only to stops and segments inside Pristina jurisdiction."
    )

    nov_routes = [
        RouteSnapshotMetrics(
            route_id="1",
            route_name_sq="Bregu i Diellit — Qendra — Zona Industriale (drejt Fushë Kosovës)",
            route_name_sr_latn="Sunčani Breg — Centar — Industrijska zona (ka Kosovu Polju)",
            route_name_sr_cyrl="Сунчани Брег — Центар — Индустријска зона (ка Косову Пољу)",
            route_name_en="Bregu i Diellit / Sunčani Breg to Pristina West Boundary (Fushë Kosovë corridor)",
            corridor_summary="East-west spine linking Bregu i Diellit / Sunčani Breg, Ulpiana, Qendra, Dardania, and Emshir to the western municipal boundary.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=10.0,
            observed_headway_min=11.8,
            mean_peak_delay_min=5.4,
            gps_last_seen_at="2026-11-28T06:30:00Z",
            gps_age_hours=1.5,
            gps_coverage_pct=93.0,
            complaints_30d_total=11,
            complaints_by_neighborhood={"Bregu i Diellit / Sunčani Breg": 6, "Dardania / Dardanija": 5},
            stops=[
                s["PR-STP-BREGU"],
                s["PR-STP-ULPIANA"],
                s["PR-STP-QENDRA"],
                s["PR-STP-DARDANIA"],
                s["PR-STP-EMSHIR"],
                s["PR-STP-FK-BORDER"],
                s["EXT-STP-FUSHEKOSOVE"],
            ],
            evidence_doc_ids=[
                "pristina-line-1-corridor-2026",
                "pristina-bregu-i-diellit-digest-2026",
                "pristina-fushe-kosove-boundary-note-2026",
            ],
            jurisdiction_note=fk_scope_note,
        ),
        RouteSnapshotMetrics(
            route_id="1A",
            route_name_sq="Qendra — Stacioni i Autobusëve — Korridori i Aeroportit",
            route_name_sr_latn="Centar — Autobuska stanica — Aerodromski koridor",
            route_name_sr_cyrl="Центар — Аутобуска станица — Аеродромски коридор",
            route_name_en="Qendra / Centar to Airport Express Corridor",
            corridor_summary="Express shuttle serving Qendra and Emshir Bus Station before exiting Pristina jurisdiction toward the airport.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=30.0,
            observed_headway_min=32.4,
            mean_peak_delay_min=4.2,
            gps_last_seen_at="2026-11-28T06:00:00Z",
            gps_age_hours=2.0,
            gps_coverage_pct=96.0,
            complaints_30d_total=6,
            complaints_by_neighborhood={"Qendra / Centar": 4, "Emshir": 2},
            stops=[s["PR-STP-QENDRA"], s["PR-STP-EMSHIR"], s["EXT-STP-AIRPORT"]],
            evidence_doc_ids=["pristina-line-1a-profile-2026"],
            jurisdiction_note="Pristina municipal performance counts cover Qendra and Emshir stops inside Pristina jurisdiction.",
        ),
        RouteSnapshotMetrics(
            route_id="3",
            route_name_sq="Rrethi i Matit — Ulpiana — Qendra — Veternik",
            route_name_sr_latn="Kružni tok Mati — Ulpijana — Centar — Veternik",
            route_name_sr_cyrl="Кружни ток Мати — Улпијана — Центар — Ветерник",
            route_name_en="Mati Roundabout to Veternik Ring Corridor",
            corridor_summary="High-demand north-south corridor serving Mati 1, Ulpiana, Qendra, and Veternik Ring Road junction.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=10.0,
            observed_headway_min=14.2,
            mean_peak_delay_min=10.6,
            gps_last_seen_at="2026-11-28T06:48:00Z",
            gps_age_hours=1.2,
            gps_coverage_pct=91.5,
            complaints_30d_total=24,
            complaints_by_neighborhood={"Veternik": 14, "Ulpiana / Ulpijana": 6, "Mati 1": 4},
            stops=[
                s["PR-STP-MATI-RRETHI"],
                s["PR-STP-ULPIANA"],
                s["PR-STP-QENDRA"],
                s["PR-STP-VETERNIK-RING"],
            ],
            evidence_doc_ids=[
                "pristina-line-3-schedule-2026",
                "pristina-line-3-telemetry-2026-11",
                "pristina-line-3-feedback-2026-11",
            ],
        ),
        RouteSnapshotMetrics(
            route_id="3B",
            route_name_sq="Kodra e Trimave — Qendra — Dardania",
            route_name_sr_latn="Vranjevac — Centar — Dardanija",
            route_name_sr_cyrl="Врањевац — Центар — Дарданија",
            route_name_en="Kodra e Trimave to Dardania / Dardanija",
            corridor_summary="Northern residential feeder connecting Kodra e Trimave through Qendra into Dardania.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=12.0,
            observed_headway_min=13.5,
            mean_peak_delay_min=4.8,
            gps_last_seen_at="2026-11-28T04:54:00Z",
            gps_age_hours=3.1,
            gps_coverage_pct=89.0,
            complaints_30d_total=9,
            complaints_by_neighborhood={"Kodra e Trimave": 5, "Dardania / Dardanija": 4},
            stops=[s["PR-STP-KODRA"], s["PR-STP-QENDRA"], s["PR-STP-DARDANIA"]],
            evidence_doc_ids=["pristina-line-3b-profile-2026"],
        ),
        RouteSnapshotMetrics(
            route_id="3C",
            route_name_sq="Bregu i Diellit — Dardania — Kalabria",
            route_name_sr_latn="Sunčani Breg — Dardanija — Kalabrija",
            route_name_sr_cyrl="Сунчани Брег — Дарданија — Калабрија",
            route_name_en="Bregu i Diellit / Sunčani Breg to Kalabria North",
            corridor_summary="Cross-town link serving Bregu i Diellit, Dardania, and northern Kalabria.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=12.0,
            observed_headway_min=14.0,
            mean_peak_delay_min=6.2,
            gps_last_seen_at="2026-11-28T05:36:00Z",
            gps_age_hours=2.4,
            gps_coverage_pct=88.0,
            complaints_30d_total=18,
            complaints_by_neighborhood={"Kalabria": 11, "Bregu i Diellit / Sunčani Breg": 7},
            stops=[s["PR-STP-BREGU"], s["PR-STP-DARDANIA"], s["PR-STP-KALABRIA-N"]],
            evidence_doc_ids=["pristina-line-3c-profile-2026", "pristina-kalabria-access-2026"],
        ),
        RouteSnapshotMetrics(
            route_id="4",
            route_name_sq="Matiqan / Gërmia — Qendra — Arbëria / Dragodan",
            route_name_sr_latn="Matičane / Germija — Centar — Dragodan / Arbëria",
            route_name_sr_cyrl="Матичане / Гермија — Центар — Драгодан / Арберија",
            route_name_en="Matiqan / Gërmia to Arbëria / Dragodan",
            corridor_summary="Hillside corridor serving Matiqan, Gërmia Park Gate, Qendra, and Arbëria / Dragodan; GPS feed stale in active synthetic snapshot.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=12.0,
            observed_headway_min=None,
            mean_peak_delay_min=None,
            gps_last_seen_at="2026-11-24T04:00:00Z",
            gps_age_hours=100.0,
            gps_coverage_pct=18.0,
            complaints_30d_total=13,
            complaints_by_neighborhood={"Matiqan / Matičane": 8, "Arbëria / Dragodan": 5},
            stops=[s["PR-STP-MATIQAN"], s["PR-STP-GERMIA"], s["PR-STP-QENDRA"], s["PR-STP-ARBERIA"]],
            evidence_doc_ids=["pristina-line-4-stale-gps-2026", "pristina-arberia-dragodan-2026"],
        ),
        RouteSnapshotMetrics(
            route_id="7C",
            route_name_sq="Emshir — Dardania — Ulpiana — Qendra",
            route_name_sr_latn="Emšir — Dardanija — Ulpijana — Centar",
            route_name_sr_cyrl="Емшир — Дарданија — Улпијана — Центар",
            route_name_en="Emshir to Qendra Inner Loop",
            corridor_summary="Inner-city distributor linking Emshir, Dardania, Ulpiana, and Qendra with stable observed headways.",
            snapshot_id="2026-11-w4",
            snapshot_captured_at="2026-11-28T08:00:00Z",
            scheduled_headway_min=15.0,
            observed_headway_min=16.1,
            mean_peak_delay_min=3.6,
            gps_last_seen_at="2026-11-28T06:12:00Z",
            gps_age_hours=1.8,
            gps_coverage_pct=94.5,
            complaints_30d_total=7,
            complaints_by_neighborhood={"Emshir": 4, "Ulpiana / Ulpijana": 3},
            stops=[s["PR-STP-EMSHIR"], s["PR-STP-DARDANIA"], s["PR-STP-ULPIANA"], s["PR-STP-QENDRA"]],
            evidence_doc_ids=["pristina-line-7c-profile-2026"],
        ),
    ]

    # October baseline snapshot with lower Line 3 delay and fresh Line 4 GPS so planners can compare snapshots.
    oct_routes: list[RouteSnapshotMetrics] = []
    for route in nov_routes:
        if route.route_id == "3":
            oct_routes.append(
                route.model_copy(
                    update={
                        "snapshot_id": "2026-10-w4",
                        "snapshot_captured_at": "2026-10-31T08:00:00Z",
                        "observed_headway_min": 12.1,
                        "mean_peak_delay_min": 7.2,
                        "gps_last_seen_at": "2026-10-31T06:30:00Z",
                        "gps_age_hours": 1.5,
                        "complaints_30d_total": 14,
                    }
                )
            )
        elif route.route_id == "4":
            oct_routes.append(
                route.model_copy(
                    update={
                        "snapshot_id": "2026-10-w4",
                        "snapshot_captured_at": "2026-10-31T08:00:00Z",
                        "observed_headway_min": 13.4,
                        "mean_peak_delay_min": 5.5,
                        "gps_last_seen_at": "2026-10-31T05:30:00Z",
                        "gps_age_hours": 2.5,
                        "gps_coverage_pct": 87.0,
                    }
                )
            )
        else:
            oct_routes.append(
                route.model_copy(
                    update={
                        "snapshot_id": "2026-10-w4",
                        "snapshot_captured_at": "2026-10-31T08:00:00Z",
                        "gps_last_seen_at": "2026-10-31T06:00:00Z",
                    }
                )
            )

    return {"2026-11-w4": nov_routes, "2026-10-w4": oct_routes}


def build_neighborhood_clusters() -> list[NeighborhoodCluster]:
    return [
        NeighborhoodCluster(
            neighborhood_id="veternik_south",
            name_sq="Veternik — Zona e Re Jugore",
            name_sr_latn="Veternik — Južna stambena zona",
            name_sr_cyrl="Ветерник — Јужна стамбена зона",
            name_en="Veternik South Residential Extension",
            lon=21.1485,
            lat=42.6265,
            complaints_30d=28,
            evidence_doc_ids=["pristina-veternik-access-2026", "pristina-permitting-veternik-2026"],
            growth_note="Fast-growing southern residential cluster beyond 500 m walking distance from the nearest Line 3 stop.",
        ),
        NeighborhoodCluster(
            neighborhood_id="mati_2_east",
            name_sq="Mati 2 — Zgjerimi Lindor",
            name_sr_latn="Mati 2 — Istočno širenje",
            name_sr_cyrl="Мати 2 — Источно ширење",
            name_en="Mati 2 East Expansion",
            lon=21.1960,
            lat=42.6395,
            complaints_30d=19,
            evidence_doc_ids=["pristina-mati-2-access-2026", "pristina-permitting-mati2-2026"],
            growth_note="Rapid multi-story residential infill south-east of Matiqan with long walk to existing stops.",
        ),
        NeighborhoodCluster(
            neighborhood_id="kalabria_sw",
            name_sq="Kalabria — Zona Jugperëndimore",
            name_sr_latn="Kalabrija — Jugozapadna zona",
            name_sr_cyrl="Калабрија — Југозападна зона",
            name_en="Kalabria Southwest Housing Cluster",
            lon=21.1390,
            lat=42.6410,
            complaints_30d=14,
            evidence_doc_ids=["pristina-kalabria-access-2026"],
            growth_note="Expanding southwestern housing area with walk distance above 500 m to Kalabria North stop.",
        ),
        NeighborhoodCluster(
            neighborhood_id="bregu_i_diellit",
            name_sq="Bregu i Diellit",
            name_sr_latn="Sunčani Breg",
            name_sr_cyrl="Сунчани Брег",
            name_en="Bregu i Diellit / Sunčani Breg",
            lon=21.1745,
            lat=42.6505,
            complaints_30d=13,
            evidence_doc_ids=["pristina-bregu-i-diellit-digest-2026"],
            growth_note="Established high-density neighborhood served directly by Line 1 and Line 3C stops.",
        ),
        NeighborhoodCluster(
            neighborhood_id="arberia_dragodan",
            name_sq="Arbëria",
            name_sr_latn="Dragodan",
            name_sr_cyrl="Драгодан",
            name_en="Arbëria / Dragodan",
            lon=21.1548,
            lat=42.6675,
            complaints_30d=8,
            evidence_doc_ids=["pristina-arberia-dragodan-2026"],
            growth_note="Hillside residential neighborhood served by Line 4 within 200 m catchment.",
        ),
        NeighborhoodCluster(
            neighborhood_id="ulpiana",
            name_sq="Ulpiana",
            name_sr_latn="Ulpijana",
            name_sr_cyrl="Улпијана",
            name_en="Ulpiana / Ulpijana",
            lon=21.1642,
            lat=42.6510,
            complaints_30d=10,
            evidence_doc_ids=["pristina-line-3-feedback-2026-11"],
            growth_note="Central neighborhood with dense stop coverage along Line 1, Line 3, and Line 7C.",
        ),
        NeighborhoodCluster(
            neighborhood_id="dardania",
            name_sq="Dardania",
            name_sr_latn="Dardanija",
            name_sr_cyrl="Дарданија",
            name_en="Dardania / Dardanija",
            lon=21.1530,
            lat=42.6552,
            complaints_30d=9,
            evidence_doc_ids=["pristina-line-3b-profile-2026"],
            growth_note="Established neighborhood within 150 m of Line 1, Line 3B, Line 3C, and Line 7C stops.",
        ),
    ]


def build_feedback_raw_cells() -> list[FeedbackRawCell]:
    return [
        FeedbackRawCell(
            neighborhood_id="veternik_south",
            neighborhood_label="Veternik (South Extension)",
            theme_id="stop_distance",
            theme_label_en="Long walking distance to nearest bus stop",
            theme_label_sq="Distancë e gjatë në këmbë deri te stacioni më i afërt",
            theme_label_sr="Велика пешачка удаљеност до најближег стајалишта",
            raw_count=19,
        ),
        FeedbackRawCell(
            neighborhood_id="veternik_south",
            neighborhood_label="Veternik (South Extension)",
            theme_id="peak_crowding",
            theme_label_en="Morning peak crowding at transfer stop",
            theme_label_sq="Mbingarkesë në orët e pikut të mëngjesit",
            theme_label_sr="Гужва у јутарњем шпицу на стајалишту",
            raw_count=9,
        ),
        FeedbackRawCell(
            neighborhood_id="mati_2_east",
            neighborhood_label="Mati 2 (East Expansion)",
            theme_id="stop_distance",
            theme_label_en="Long walking distance to nearest bus stop",
            theme_label_sq="Distancë e gjatë në këmbë deri te stacioni më i afërt",
            theme_label_sr="Велика пешачка удаљеност до најближег стајалишта",
            raw_count=13,
        ),
        FeedbackRawCell(
            neighborhood_id="mati_2_east",
            neighborhood_label="Mati 2 (East Expansion)",
            theme_id="schedule_reliability",
            theme_label_en="Irregular morning headway / bunching",
            theme_label_sq="Intervale të parregullta të mëngjesit",
            theme_label_sr="Неправилни интервали у јутарњим часовима",
            raw_count=6,
        ),
        FeedbackRawCell(
            neighborhood_id="kalabria_sw",
            neighborhood_label="Kalabria (Southwest)",
            theme_id="stop_distance",
            theme_label_en="Long walking distance to nearest bus stop",
            theme_label_sq="Distancë e gjatë në këmbë deri te stacioni më i afërt",
            theme_label_sr="Велика пешачка удаљеност до најближег стајалишта",
            raw_count=10,
        ),
        FeedbackRawCell(
            neighborhood_id="bregu_i_diellit",
            neighborhood_label="Bregu i Diellit / Sunčani Breg",
            theme_id="peak_crowding",
            theme_label_en="Morning peak crowding on outbound corridor",
            theme_label_sq="Mbingarkesë në pikut të mëngjesit në korridor",
            theme_label_sr="Гужва у јутарњем шпицу на коридору",
            raw_count=9,
        ),
        FeedbackRawCell(
            neighborhood_id="ulpiana",
            neighborhood_label="Ulpiana / Ulpijana",
            theme_id="schedule_reliability",
            theme_label_en="Peak headway variability on arterial stops",
            theme_label_sq="Luhatje e intervaleve në pikut e trafikut",
            theme_label_sr="Одступања интервала у саобраћајном шпицу",
            raw_count=8,
        ),
        FeedbackRawCell(
            neighborhood_id="dardania",
            neighborhood_label="Dardania / Dardanija",
            theme_id="evening_service",
            theme_label_en="Late evening wait times after 21:00",
            theme_label_sq="Pritje të gjata në mbrëmje pas orës 21:00",
            theme_label_sr="Дуже чекање увече после 21:00",
            raw_count=6,
        ),
        # Cells below k = 5: MUST be suppressed in dashboard output!
        FeedbackRawCell(
            neighborhood_id="arberia_dragodan",
            neighborhood_label="Arbëria / Dragodan",
            theme_id="accessibility",
            theme_label_en="Step-free boarding and stop shelter lighting",
            theme_label_sq="Qasja pa shkallë dhe ndriçimi i stacionit",
            theme_label_sr="Приступачност без степеница и осветљење стајалишта",
            raw_count=3,
        ),
        FeedbackRawCell(
            neighborhood_id="emshir",
            neighborhood_label="Emshir",
            theme_id="evening_service",
            theme_label_en="Late evening transfer wait times",
            theme_label_sq="Pritje në ndërrimin e linjave në mbrëmje",
            theme_label_sr="Чекање на преседање у вечерњим сатима",
            raw_count=2,
        ),
        FeedbackRawCell(
            neighborhood_id="germia",
            neighborhood_label="Gërmia / Germija",
            theme_id="peak_crowding",
            theme_label_en="Weekend park visitor crowding",
            theme_label_sq="Mbingarkesë e vizitorëve në fundjavë",
            theme_label_sr="Гужва посетилаца парка викендом",
            raw_count=4,
        ),
    ]


def build_social_sentiment_items() -> list[SocialSentimentItem]:
    return [
        SocialSentimentItem(
            corridor_or_area="Veternik South Residential Extension",
            topic="Walkable bus stop access for new residential blocks",
            mention_band="High (synthetic demo cluster)",
            tone_summary="Recurring commuter concern over 15-minute uphill walks to Veternik Ring Junction.",
        ),
        SocialSentimentItem(
            corridor_or_area="Line 3 (Mati 1 — Ulpiana — Veternik)",
            topic="Morning peak bunching and travel-time unpredictability",
            mention_band="Medium-High (synthetic demo cluster)",
            tone_summary="Frequent commuter reports of uneven spacing between 07:30 and 09:00.",
        ),
        SocialSentimentItem(
            corridor_or_area="Bregu i Diellit / Sunčani Breg",
            topic="Peak-hour crowding on Line 1 and Line 3C departures",
            mention_band="Medium (synthetic demo cluster)",
            tone_summary="Commuters note full buses during university morning peaks.",
        ),
    ]


def seed_pristina_corpus(store: SQLiteHybridStore) -> int:
    """Idempotently ingest Pristina synthetic municipal corpus into SQLiteHybridStore."""
    graph = "OKF_pristina_v1"

    docs: list[dict[str, Any]] = [
        # --- Line 3 (3 distinct docs with PRLINE3 so top_n=3 never leaks 3B or 3C!) ---
        {
            "document_id": "pristina-line-3-schedule-2026",
            "document_name": "Trafiku Urban Line 3 Timetable & Stop Register (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "routes"],
            "service_labels": ["trafiku_urban"],
            "entities": ["prline3", "line 3", "veternik", "ulpiana", "mati 1"],
            "units": [
                (
                    "sec-schedule-line3",
                    (
                        "Synthetic fixture: Trafiku Urban Line 3 connects Rrethi i Matit "
                        "(Mati 1), Ulpiana / Ulpijana, Qendra / Centar, and Veternik Ring Road Junction. "
                        "Scheduled weekday peak headway for Line 3 is 10.0 minutes from 07:00 to 09:30 "
                        "and 15:30 to 18:00. All stops listed on Line 3 lie inside Pristina municipal jurisdiction."
                    ),
                    (
                        "Mostër sintetike: Linja 3 e Trafikut Urban lidh Rrethin e Matit (Mati 1), "
                        "Ulpianën, Qendrën dhe Rrethrrotullimin e Veternikut. Intervali i planifikuar i pikut "
                        "për Linjën 3 është 10.0 minuta (07:00-09:30 dhe 15:30-18:00)."
                    ),
                    {"route_id": "3", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-line-3-telemetry-2026-11",
            "document_name": "Prishtina Smart City Line 3 GPS & Traffic Telemetry Digest (Synthetic Nov 2026)",
            "language": "en",
            "category_labels": ["transit", "telemetry"],
            "service_labels": ["smart_city_iot"],
            "entities": ["prline3", "line 3", "ulpiana", "veternik"],
            "units": [
                (
                    "sec-telemetry-line3",
                    (
                        "Synthetic fixture (snapshot 2026-11-w4): GPS vehicle tracking for Line 3 "
                        "recorded 91.5% active fleet telemetry coverage with fresh updates (1.2 hours old). "
                        "Observed weekday peak headway on Line 3 reached 14.2 minutes against the "
                        "10.0-minute schedule (42.0% headway variance). Mean peak delay measured 10.6 minutes "
                        "with recurring arterial queuing through Ulpiana / Ulpijana and Veternik approaches."
                    ),
                    (
                        "Synthetic fixture (snapshot 2026-11-w4): GPS vehicle tracking for Line 3 "
                        "recorded 91.5% active fleet telemetry coverage with fresh updates (1.2 hours old). "
                        "Observed weekday peak headway on Line 3 reached 14.2 minutes against the "
                        "10.0-minute schedule (42.0% headway variance). Mean peak delay measured 10.6 minutes "
                        "with recurring arterial queuing through Ulpiana / Ulpijana and Veternik approaches."
                    ),
                    {"route_id": "3", "snapshot_id": "2026-11-w4", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-line-3-feedback-2026-11",
            "document_name": "Pristina Resident Feedback Summary — Line 3 Corridor (Synthetic Nov 2026)",
            "language": "sr",
            "category_labels": ["transit", "feedback"],
            "service_labels": ["resident_feedback"],
            "entities": ["prline3", "line 3", "veternik", "ulpiana", "mati 1"],
            "units": [
                (
                    "sec-feedback-line3",
                    (
                        "Synthetic fixture: Over 30 days, Pristina resident feedback portals logged 24 service "
                        "reports referencing Line 3: 14 from Veternik, while smaller neighborhood breakdowns "
                        "(Ulpiana / Ulpijana and Mati 1) are suppressed under Pristina's k>=5 primary and "
                        "complementary disclosure floor. Reports describe morning headway bunching and crowded "
                        "departures on Line 3. Digital feedback underrepresents riders without smartphone access."
                    ),
                    (
                        "Синтетички подаци: За 30 дана забележене су 24 пријаве грађана за Линију 3: "
                        "14 из Ветерника, док су мање вредности по насељима (Улпијана и Мати 1) потиснуте "
                        "ради заштите приватности (k>=5 примарно и комплементарно потискивање). Пријаве наводе "
                        "неравномерне јутарње интервале и гужве на Линији 3. Дигитални канали не обухватају равномерно све путнике."
                    ),
                    {"route_id": "3", "synthetic_fixture": True},
                )
            ],
        },
        # --- Line 3B (strictly isolated tokens, no standalone '3') ---
        {
            "document_id": "pristina-line-3b-profile-2026",
            "document_name": "Trafiku Urban Line 3B Operational Digest (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "routes", "telemetry"],
            "service_labels": ["trafiku_urban"],
            "entities": ["prline3b", "line 3b", "dardania", "kodra e trimave"],
            "units": [
                (
                    "sec-line3b-summary",
                    (
                        "Synthetic fixture: Trafiku Urban Line 3B operates between Kodra e Trimave, "
                        "Qendra / Centar, and Dardania / Dardanija. Scheduled headway is 12.0 minutes and observed "
                        "peak headway is 13.5 minutes (12.5% variance), with mean peak delay of 4.8 minutes, "
                        "89.0% GPS coverage, and 9 logged resident feedback items in November 2026."
                    ),
                    (
                        "Mostër sintetike: Linja 3B e Trafikut Urban qarkullon mes Kodrës së Trimave, "
                        "Qendrës dhe Dardanisë. Intervali i planifikuar është 12.0 minuta, intervali i vëzhguar "
                        "13.5 minuta (varianca 12.5%), vonesa mesatare 4.8 minuta dhe 9 ankesa në nëntor 2026."
                    ),
                    {"route_id": "3B", "synthetic_fixture": True},
                )
            ],
        },
        # --- Line 3C (strictly isolated tokens, no standalone '3') ---
        {
            "document_id": "pristina-line-3c-profile-2026",
            "document_name": "Trafiku Urban Line 3C Operational Digest (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "routes", "telemetry"],
            "service_labels": ["trafiku_urban"],
            "entities": ["prline3c", "line 3c", "bregu i diellit", "kalabria", "dardania"],
            "units": [
                (
                    "sec-line3c-summary",
                    (
                        "Synthetic fixture: Trafiku Urban Line 3C links Bregu i Diellit / Sunčani Breg, "
                        "Dardania / Dardanija, and Kalabria North Entrance. Scheduled headway is 12.0 minutes with "
                        "observed headway of 14.0 minutes (16.7% variance), mean peak delay of 6.2 minutes, and "
                        "18 logged complaints concentrated in Kalabria."
                    ),
                    (
                        "Mostër sintetike: Linja 3C lidh Bregun e Diellit, Dardaninë dhe hyrjen veriore "
                        "të Kalabrisë. Intervali i planifikuar është 12.0 minuta, i vëzhguar 14.0 minuta dhe 18 "
                        "ankesa të regjistruara kryesisht në Kalabri."
                    ),
                    {"route_id": "3C", "synthetic_fixture": True},
                )
            ],
        },
        # --- Line 1 & Bregu i Diellit / Sunčani Breg + Fushë Kosovë / Kosovo Polje ---
        {
            "document_id": "pristina-line-1-corridor-2026",
            "document_name": "Trafiku Urban Line 1 Corridor Profile (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "routes", "telemetry"],
            "service_labels": ["trafiku_urban"],
            "entities": ["prline1", "line 1", "prnbhbregu", "bregu i diellit", "ulpiana", "dardania"],
            "units": [
                (
                    "sec-line1-corridor",
                    (
                        "Synthetic fixture: Trafiku Urban Line 1 serves the east-west corridor from "
                        "Bregu i Diellit / Sunčani Breg through Ulpiana / Ulpijana, Qendra / Centar, Dardania / Dardanija, "
                        "and Emshir to the western Pristina municipal boundary towards Fushë Kosovë / Kosovo Polje. "
                        "Inside Pristina jurisdiction, Line 1 maintains 10.0-minute scheduled headway, 11.8-minute "
                        "observed headway (18.0% variance), 5.4-minute mean peak delay, and 93.0% fresh GPS telemetry."
                    ),
                    (
                        "Mostër sintetike: Linja 1 shërben korridorin lindje-perëndim nga Bregu i Diellit "
                        "përmes Ulpianës, Qendrës, Dardanisë dhe Emshirit deri te kufiri perëndimor i Prishtinës drejt "
                        "Fushë Kosovës. Brenda komunës së Prishtinës, vonesa mesatare e pikut është 5.4 minuta."
                    ),
                    {"route_id": "1", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-bregu-i-diellit-digest-2026",
            "document_name": "Bregu i Diellit / Sunčani Breg Transit Evidence Summary (Synthetic 2026)",
            "language": "sr",
            "category_labels": ["transit", "feedback", "routes"],
            "service_labels": ["resident_feedback"],
            "entities": ["prnbhbregu", "bregu i diellit", "suncani breg", "prline1", "prline3c"],
            "units": [
                (
                    "sec-bregu-digest",
                    (
                        "Synthetic fixture: Bregu i Diellit / Sunčani Breg has direct bus stop coverage "
                        "within 150 meters via Line 1 and Line 3C. Resident feedback over the last 30 days recorded "
                        "13 reports from Bregu i Diellit / Sunčani Breg, primarily noting morning university-peak "
                        "crowding (9 reports) on westbound departures."
                    ),
                    (
                        "Синтетички подаци: Сунчани Брег / Bregu i Diellit има директну покривеност стајалиштима "
                        "унутар 150 метара на линијама 1 и 3C. За 30 дана евидентирано је 13 пријава грађана, "
                        "углавном у вези са јутарњим гужвама према центру."
                    ),
                    {"neighborhood_id": "bregu_i_diellit", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-fushe-kosove-boundary-note-2026",
            "document_name": "Pristina Municipal Boundary & Fushë Kosovë / Kosovo Polje Jurisdiction Note (Synthetic 2026)",
            "language": "en",
            "category_labels": ["transit", "routes"],
            "service_labels": ["mobility_governance"],
            "entities": ["extfushekosove", "fushe kosove", "kosovo polje", "prline1"],
            "units": [
                (
                    "sec-fk-jurisdiction",
                    (
                        "Synthetic municipal governance reference: Fushë Kosovë / Kosovo Polje is a separate neighboring "
                        "municipality outside Pristina municipal jurisdiction. Although Line 1 continues across the "
                        "western boundary into Fushë Kosovë / Kosovo Polje, Pristina Mobility Department performance "
                        "tables, stop catchment metrics, and review flags strictly count stops and segments inside "
                        "Pristina municipal boundaries."
                    ),
                    (
                        "Synthetic municipal governance reference: Fushë Kosovë / Kosovo Polje is a separate neighboring "
                        "municipality outside Pristina municipal jurisdiction. Although Line 1 continues across the "
                        "western boundary into Fushë Kosovë / Kosovo Polje, Pristina Mobility Department performance "
                        "tables, stop catchment metrics, and review flags strictly count stops and segments inside "
                        "Pristina municipal boundaries."
                    ),
                    {"scope": "jurisdiction_boundary", "synthetic_fixture": True},
                )
            ],
        },
        # --- Line 1A ---
        {
            "document_id": "pristina-line-1a-profile-2026",
            "document_name": "Trafiku Urban Line 1A Airport Shuttle Digest (Synthetic 2026)",
            "language": "en",
            "category_labels": ["transit", "routes", "telemetry"],
            "service_labels": ["trafiku_urban"],
            "entities": ["prline1a", "line 1a", "qendra", "emshir"],
            "units": [
                (
                    "sec-line1a-summary",
                    (
                        "Synthetic fixture: Trafiku Urban Line 1A runs an express shuttle between "
                        "Qendra / Centar, Emshir Bus Station, and Pristina International Airport. Scheduled headway "
                        "is 30.0 minutes, observed headway 32.4 minutes (8.0% variance), mean peak delay 4.2 minutes, "
                        "and GPS coverage 96.0%."
                    ),
                    (
                        "Synthetic fixture: Trafiku Urban Line 1A runs an express shuttle between "
                        "Qendra / Centar, Emshir Bus Station, and Pristina International Airport. Scheduled headway "
                        "is 30.0 minutes, observed headway 32.4 minutes (8.0% variance), mean peak delay 4.2 minutes, "
                        "and GPS coverage 96.0%."
                    ),
                    {"route_id": "1A", "synthetic_fixture": True},
                )
            ],
        },
        # --- Line 4 (Stale GPS -> insufficient_evidence) + Arbëria / Dragodan ---
        {
            "document_id": "pristina-line-4-stale-gps-2026",
            "document_name": "Trafiku Urban Line 4 Telemetry Outage Notice (Synthetic Nov 2026)",
            "language": "sq",
            "category_labels": ["transit", "telemetry", "routes"],
            "service_labels": ["smart_city_iot"],
            "entities": ["prline4", "line 4", "matiqan", "germia", "arberia"],
            "units": [
                (
                    "sec-line4-gps-stale",
                    (
                        "Synthetic fixture (snapshot 2026-11-w4): GPS feed for Line 4 (Matiqan / Gërmia "
                        "to Arbëria / Dragodan) has been stale for 100.0 hours (last packet 2026-11-24T04:00:00Z, "
                        "18.0% fleet coverage). Because telemetry exceeds the 72-hour freshness limit, Line 4 carries "
                        "data_status insufficient_evidence and cannot be evaluated as clean."
                    ),
                    (
                        "Mostër sintetike: Sinjali GPS për Linjën 4 (Matiqan / Gërmia - Arbëria) është i vjetëruar "
                        "prej 100.0 orësh (mbulim 18.0%). Për shkak të mungesës së të dhënave të freskëta, statusi "
                        "shënohet si prova të pamjaftueshme (insufficient_evidence)."
                    ),
                    {"route_id": "4", "data_status": "insufficient_evidence", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-arberia-dragodan-2026",
            "document_name": "Arbëria / Dragodan Transit Access & Feedback Note (Synthetic 2026)",
            "language": "sr",
            "category_labels": ["transit", "feedback"],
            "service_labels": ["resident_feedback"],
            "entities": ["prnbharberia", "arberia", "dragodan", "prline4"],
            "units": [
                (
                    "sec-arberia-dragodan",
                    (
                        "Synthetic fixture: Arbëria / Dragodan is served by Line 4 within 160 meters of the primary "
                        "staircase stop. Over 30 days, 8 feedback entries referenced steep terrain lighting and "
                        "hillside bus stop shelters; small sub-theme counts under 5 are suppressed in summary dashboards."
                    ),
                    (
                        "Синтетички подаци: Драгодан / Arbëria има приступ Линији 4 унутар 160 метара од главног "
                        "стајалишта. У последњих 30 дана забележено је 8 пријава у вези са осветљењем стајалишта; "
                        "категорије са мање од 5 пријава су сакривене ради заштите приватности."
                    ),
                    {"neighborhood_id": "arberia_dragodan", "synthetic_fixture": True},
                )
            ],
        },
        # --- Line 7C ---
        {
            "document_id": "pristina-line-7c-profile-2026",
            "document_name": "Trafiku Urban Line 7C Inner Loop Digest (Synthetic 2026)",
            "language": "en",
            "category_labels": ["transit", "routes", "telemetry"],
            "service_labels": ["trafiku_urban"],
            "entities": ["prline7c", "line 7c", "emshir", "dardania", "ulpiana"],
            "units": [
                (
                    "sec-line7c-summary",
                    (
                        "Synthetic fixture: Trafiku Urban Line 7C serves Emshir, Dardania / Dardanija, "
                        "Ulpiana / Ulpijana, and Qendra / Centar. Scheduled headway is 15.0 minutes, observed headway "
                        "16.1 minutes (7.3% variance), mean peak delay 3.6 minutes, GPS coverage 94.5%, and 7 complaints."
                    ),
                    (
                        "Synthetic fixture: Trafiku Urban Line 7C serves Emshir, Dardania / Dardanija, "
                        "Ulpiana / Ulpijana, and Qendra / Centar. Scheduled headway is 15.0 minutes, observed headway "
                        "16.1 minutes (7.3% variance), mean peak delay 3.6 minutes, GPS coverage 94.5%, and 7 complaints."
                    ),
                    {"route_id": "7C", "synthetic_fixture": True},
                )
            ],
        },
        # --- Underserved edge neighborhoods (Veternik, Mati 2, Kalabria) ---
        {
            "document_id": "pristina-veternik-access-2026",
            "document_name": "Veternik South Residential Transit Catchment & Feedback Digest (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "feedback"],
            "service_labels": ["resident_feedback"],
            "entities": ["prnbhveternik", "veternik", "prline3"],
            "units": [
                (
                    "sec-veternik-edge",
                    (
                        "Synthetic fixture: Veternik South Residential Extension recorded 28 resident access reports "
                        "in 30 days (19 citing long walking distance to the nearest bus stop, 9 citing peak crowding). "
                        "The cluster centroid lies roughly 980 meters from Veternik Ring Road Junction (Line 3), "
                        "exceeding the placeholder 500-meter walking catchment threshold."
                    ),
                    (
                        "Mostër sintetike: Zona e re jugore e Veternikut ka regjistruar 28 raportime nga banorët "
                        "në 30 ditë (19 për distancë të gjatë në këmbë deri te stacioni i Linjës 3 te rrethrrotullimi, "
                        "rreth 980 metra larg). Këto të dhëna shërbejnë vetëm për shqyrtim paraprak."
                    ),
                    {"neighborhood_id": "veternik_south", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-mati-2-access-2026",
            "document_name": "Mati 2 East Expansion Access & Kuleta Digjitale Feedback Digest (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "feedback"],
            "service_labels": ["resident_feedback"],
            "entities": ["prnbhmati2", "mati 2", "matiqan"],
            "units": [
                (
                    "sec-mati2-edge",
                    (
                        "Synthetic fixture: Mati 2 East Expansion logged 19 resident access and headway complaints "
                        "in 30 days via Kuleta Digjitale and municipal feedback channels. The Mati 2 residential "
                        "cluster sits roughly 970 meters from Matiqan East Approach (Line 4) and over 1,400 meters "
                        "from Mati 1 Roundabout (Line 3)."
                    ),
                    (
                        "Mostër sintetike: Zgjerimi lindor i Mati 2 ka regjistruar 19 ankesa të banorëve në 30 ditë "
                        "përmes Kuletës Digjitale dhe portalit komunal. Distanca deri te stacioni më i afërt në "
                        "Matiqan është rreth 970 metra."
                    ),
                    {"neighborhood_id": "mati_2_east", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-kalabria-access-2026",
            "document_name": "Kalabria Southwest Residential Access Digest (Synthetic 2026)",
            "language": "sq",
            "category_labels": ["transit", "feedback"],
            "service_labels": ["resident_feedback"],
            "entities": ["prnbhkalabria", "kalabria", "prline3c"],
            "units": [
                (
                    "sec-kalabria-edge",
                    (
                        "Synthetic fixture: Kalabria Southwest Housing Cluster logged 14 access complaints in 30 days. "
                        "The nearest active bus stop is Kalabria North Entrance on Line 3C, approximately 750 meters "
                        "north of the southwestern residential blocks."
                    ),
                    (
                        "Mostër sintetike: Zona jugperëndimore e Kalabrisë ka regjistruar 14 ankesa në 30 ditë. "
                        "Stacioni më i afërt i Linjës 3C në hyrjen veriore të Kalabrisë ndodhet rreth 750 metra larg."
                    ),
                    {"neighborhood_id": "kalabria_sw", "synthetic_fixture": True},
                )
            ],
        },
        # --- Cross-department urban development / permitting docs (EXCLUDED by default unless permitting toggle ON!) ---
        {
            "document_id": "pristina-permitting-veternik-2026",
            "document_name": "Urban Planning & Permitting Register — Veternik South Parcels (Optional Cross-Dept Synthetic)",
            "language": "sq",
            "category_labels": ["permitting"],
            "service_labels": ["urban_development"],
            "entities": ["prnbhveternik", "veternik"],
            "units": [
                (
                    "sec-permit-veternik",
                    (
                        "Optional cross-department permitting fixture (outside initial MVP transit-only scope): "
                        "Urbanism permitting records show 420 newly occupied residential units along Veternik South "
                        "collector road completed in 2025-2026, with 260 additional apartments permitted for 2027 occupancy."
                    ),
                    (
                        "Mostër opsionale ndër-departamentale e lejeve ndërtimore: Drejtoria e Urbanizmit ka "
                        "regjistruar 420 njësi të reja banimi në Veternikun Jugor (2025-2026) dhe 260 banesa të "
                        "lejuara për vitin 2027."
                    ),
                    {"department": "urban_development", "optional_scope": "permitting", "synthetic_fixture": True},
                )
            ],
        },
        {
            "document_id": "pristina-permitting-mati2-2026",
            "document_name": "Urban Planning & Permitting Register — Mati 2 Multi-Story Blocks (Optional Cross-Dept Synthetic)",
            "language": "sq",
            "category_labels": ["permitting"],
            "service_labels": ["urban_development"],
            "entities": ["prnbhmati2", "mati 2"],
            "units": [
                (
                    "sec-permit-mati2",
                    (
                        "Optional cross-department permitting fixture (outside initial MVP transit-only scope): "
                        "Building permits issued for Mati 2 East Expansion cover 310 new apartment units and one "
                        "primary school annex scheduled to open in autumn 2027."
                    ),
                    (
                        "Mostër opsionale ndër-departamentale e lejeve ndërtimore: Lejet për zgjerimin lindor të "
                        "Mati 2 përfshijnë 310 banesa të reja dhe një aneks shkolle fillore për vjeshtën 2027."
                    ),
                    {"department": "urban_development", "optional_scope": "permitting", "synthetic_fixture": True},
                )
            ],
        },
    ]

    for doc in docs:
        store.ingest_chunks(
            document_id=doc["document_id"],
            document_name=doc["document_name"],
            url=f"/v1/documents/{doc['document_id']}/source",
            graph_name=graph,
            language=doc["language"],
            category_labels=doc["category_labels"],
            service_labels=doc["service_labels"],
            units=doc["units"],
            entities=doc["entities"],
        )

    return len(docs)
