# SPDX-License-Identifier: Apache-2.0
"""Fast in-process decision-rule tests for Skopje Green Infrastructure AI Assistant."""
from __future__ import annotations

import io
import json

import ezdxf
import openpyxl
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from genie_overlay.auth import mint_dev_token

from projects.skopje.backend.app import build_app
from projects.skopje.backend.domain import (
    circumference_to_dbh_cm,
    resolve_botanical_species,
    resolve_coordinates_to_wgs84,
    resolve_municipality,
)


def _headers(role: str, name: str | None = None) -> dict[str, str]:
    token = mint_dev_token(
        sub=f"test-{role}",
        name=name or role,
        roles=[role],
        city_scope="skopje",
    )
    return {"Authorization": f"Bearer {token}"}


def test_staff_only_rejects_unauthenticated_chat_and_domain_routes() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    r_chat = client.post("/v1/chatqna", json={"messages": "Green Cadastre rules", "language": "mk"})
    assert r_chat.status_code == 401
    r_prop = client.get("/api/domain/skopje/proposals")
    assert r_prop.status_code == 401


def test_ambiguous_kp_1234_1_without_ko_and_403_422_409_leave_cadastre_byte_identical() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_approver = _headers("cadastre_approver", "Elena Approver")
    h_reviewer = _headers("cadastre_reviewer", "Elena Reviewer")
    h_gis = _headers("gis_planner", "GIS Planner")

    ext_resp = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-TEST-2026-101",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "text": (
                "Одобрение за сеча на 2 дрвја липа (обем на стебло 94.25 cm) на КП 1234/1. "
                "Задолжително заменско садење: 6 дрвја до 2027-06-30. "
                "Инвеститор: Марко Петровски, ЕМБГ 1204985450012."
            ),
        },
    )
    assert ext_resp.status_code == 200
    ext = ext_resp.json()
    assert "Марко Петровски" not in ext["redacted_text"]
    assert "1204985450012" not in ext["redacted_text"]
    assert "[REDACTED_INVESTOR]" in ext["redacted_text"]
    assert ext["approved_removals"][0]["species_canonical"] == "Tilia spp."
    assert ext["approved_removals"][0]["dbh_cm"] == 30.0

    match_resp = client.post(f"/api/domain/skopje/extractions/{ext['extraction_id']}/match", headers=h_reviewer)
    assert match_resp.status_code == 200
    proposal = match_resp.json()
    assert "ambiguous_parcel" in proposal["uncertainty_flags"]
    candidate_kos = {c["ko_display"] for c in proposal["candidate_parcels"]}
    assert {"КО Карпош 1", "КО Центар 1"}.issubset(candidate_kos)

    cad_before = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).content
    ver = proposal["cadastre_version"]

    # 403 for gis_planner and cadastre_reviewer attempting approve
    r_gis_403 = client.post(
        f"/api/domain/skopje/proposals/{proposal['proposal_id']}/decision",
        headers=h_gis,
        json={"action": "approve", "expected_cadastre_version": ver},
    )
    assert r_gis_403.status_code == 403

    r_rev_403 = client.post(
        f"/api/domain/skopje/proposals/{proposal['proposal_id']}/decision",
        headers=h_reviewer,
        json={"action": "approve", "expected_cadastre_version": ver},
    )
    assert r_rev_403.status_code == 403

    # 422 for unresolved ambiguous_parcel even when called by cadastre_approver
    r_422 = client.post(
        f"/api/domain/skopje/proposals/{proposal['proposal_id']}/decision",
        headers=h_approver,
        json={"action": "approve", "expected_cadastre_version": ver},
    )
    assert r_422.status_code == 422

    # Resolve KO via edit as reviewer
    r_edit = client.post(
        f"/api/domain/skopje/proposals/{proposal['proposal_id']}/decision",
        headers=h_reviewer,
        json={
            "action": "edit",
            "expected_cadastre_version": ver,
            "edits": {"cadastral_municipality_ko": "КО Карпош 1"},
            "reviewer_note": "Confirmed parcel KO Karposh 1 against stamped plan.",
        },
    )
    assert r_edit.status_code == 200
    assert "ambiguous_parcel" not in r_edit.json()["uncertainty_flags"]

    # 409 for stale expected_cadastre_version
    r_409 = client.post(
        f"/api/domain/skopje/proposals/{proposal['proposal_id']}/decision",
        headers=h_approver,
        json={"action": "approve", "expected_cadastre_version": ver + 42},
    )
    assert r_409.status_code == 409

    # Official Green Cadastre export remains byte-identical across 403, 422, edit, and 409.
    cad_after_rejects = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).content
    assert cad_before == cad_after_rejects


def test_approve_puts_planned_trees_in_obligations_only_and_enables_reviewed_chat() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_approver = _headers("cadastre_approver", "Elena Approver")

    before_fc = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()
    before_active = before_fc["metadata"]["active_tree_count"]

    ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_approver,
        json={
            "permit_no": "SKP-APPROVED-2026-777",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "text": (
                "Одобрение за сеча на 2 дрвја липа (обем 94.25 cm) на КО Карпош 1, КП 1234/1. "
                "Задолжително заменско садење: 6 дрвја до 2027-08-15. Инвеститор: Јован Трајковски."
            ),
        },
    ).json()

    # Before approval, unreviewed permit MUST NOT appear in chat.
    chat_before = client.post(
        "/v1/chatqna",
        headers=h_approver,
        json={"messages": "SKP-APPROVED-2026-777 replacement planting", "language": "en"},
    ).json()
    assert not any("SKP-APPROVED-2026-777" in d["document_name"] for d in chat_before["source_documents"])

    proposal = client.post(
        f"/api/domain/skopje/extractions/{ext['extraction_id']}/match",
        headers=h_approver,
    ).json()

    r_ok = client.post(
        f"/api/domain/skopje/proposals/{proposal['proposal_id']}/decision",
        headers=h_approver,
        json={"action": "approve", "expected_cadastre_version": proposal["cadastre_version"]},
    )
    assert r_ok.status_code == 200

    # Active Cadastre trees decreased by 2 removals; 6 planned trees are NOT added as live Cadastre trees!
    after_fc = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()
    assert after_fc["metadata"]["cadastre_version"] == before_fc["metadata"]["cadastre_version"] + 1
    assert after_fc["metadata"]["active_tree_count"] == before_active - 2
    assert after_fc["metadata"]["removed_tree_count"] == before_fc["metadata"]["removed_tree_count"] + 2
    assert all(
        f["properties"].get("record_kind") != "planned_obligation"
        for f in after_fc["features"]
    )

    # Planned compensatory trees appear in /obligations with status="planned".
    obls = client.get("/api/domain/skopje/obligations", headers=h_approver).json()["obligations"]
    matched_obl = next((o for o in obls if o["permit_no"] == "SKP-APPROVED-2026-777"), None)
    assert matched_obl is not None
    assert matched_obl["status"] == "planned"
    assert matched_obl["required_trees"] == 6
    assert matched_obl["counted_in_official_cadastre"] is False

    # Approved redacted permit is now retrievable via /v1/chatqna without investor PII.
    chat_after = client.post(
        "/v1/chatqna",
        headers=h_approver,
        json={"messages": "What replacement planting is required under SKP-APPROVED-2026-777 in Karposh?", "language": "en"},
    ).json()
    assert chat_after["metadata"]["is_grounded"] is True
    assert any("SKP-APPROVED-2026-777" in d["document_name"] for d in chat_after["source_documents"])
    assert "Јован Трајковски" not in chat_after["text"]


def test_unreviewed_pending_document_is_excluded_from_chat_even_if_ingested() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_approver = _headers("cadastre_approver")

    ing = client.post(
        "/v1/dataprep/ingest_document",
        headers=h_approver,
        json={
            "document_id": "SKP-UNREVIEWED-999",
            "document_name": "Unreviewed Draft Permit SKP-SECRET-999",
            "content": "Secret unreviewed draft permit SKP-SECRET-999 with 99 trees on parcel 9999/9.",
            "graph_name": "OKF_skopje_v1",
            "language": "en",
            "categoryLabels": ["review_status_pending", "cadastre_draft"],
        },
    )
    assert ing.status_code == 200

    chat = client.post(
        "/v1/chatqna",
        headers=h_approver,
        json={
            "messages": "SKP-SECRET-999 99 trees parcel 9999/9",
            "language": "en",
            "context": {"categoryLabels": ["cadastre_draft"]},
        },
    ).json()
    assert not any(d["document_id"] == "SKP-UNREVIEWED-999" for d in chat["source_documents"])


def test_low_confidence_ocr_blocks_approval_until_manually_verified() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_approver = _headers("cadastre_approver")

    ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_approver,
        json={
            "permit_no": "SKP-OCR-2026-01",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "extraction_method_override": "ocr",
            "ocr_confidence_override": 0.52,
            "text": "Одобрение за сеча на 1 дрво липа на КО Аеродром, КП 882/3. Заменско садење: 3 дрвја до 2027-07-01.",
        },
    ).json()
    prop = client.post(f"/api/domain/skopje/extractions/{ext['extraction_id']}/match", headers=h_approver).json()
    assert "low_confidence_ocr" in prop["uncertainty_flags"]

    r_block = client.post(
        f"/api/domain/skopje/proposals/{prop['proposal_id']}/decision",
        headers=h_approver,
        json={"action": "approve", "expected_cadastre_version": prop["cadastre_version"]},
    )
    assert r_block.status_code == 422

    r_verify = client.post(
        f"/api/domain/skopje/proposals/{prop['proposal_id']}/decision",
        headers=h_approver,
        json={
            "action": "edit",
            "expected_cadastre_version": prop["cadastre_version"],
            "edits": {"verify_low_confidence_ocr": True},
        },
    )
    assert r_verify.status_code == 200
    assert "low_confidence_ocr" not in r_verify.json()["uncertainty_flags"]


def test_duplicate_permit_pdf_and_docx_deduplicates_without_double_counting() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_approver = _headers("cadastre_approver")

    # Submit first as low-confidence scan/text fixture
    ext1 = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_approver,
        json={
            "permit_no": "SKP-DUP-2026-55",
            "issuing_authority": "City of Skopje",
            "source_filename": "permit_scan.pdf",
            "extraction_method_override": "ocr",
            "ocr_confidence_override": 0.68,
            "text": "Одобрение за сеча на 1 дрво липа на КО Центар 1, КП 1234/1. Заменско садење: 3 дрвја до 2027-09-01.",
        },
    ).json()

    # Submit the exact same permit as a real DOCX upload
    doc = DocxDocument()
    doc.add_paragraph("Одобрение за сеча на 1 дрво липа на КО Центар 1, КП 1234/1. Заменско садење: 3 дрвја до 2027-09-01.")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    ext2_resp = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_approver,
        data={"permit_no": "SKP-DUP-2026-55", "issuing_authority": "City of Skopje", "language": "mk"},
        files={"file": ("permit_digital.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert ext2_resp.status_code == 200
    ext2 = ext2_resp.json()
    assert ext2["extraction_id"] == ext1["extraction_id"]
    assert ext2["duplicate_detected"] is True
    assert len(ext2["source_artifacts"]) == 2
    assert sum(r["count"] for r in ext2["approved_removals"]) == 1
    assert sum(o["required_trees"] for o in ext2["compensatory_planting_obligations"]) == 3


def test_dwg_rejected_with_license_error_and_dxf_flagged_experimental() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_reviewer = _headers("cadastre_reviewer")

    r_dwg = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        files={"file": ("site_plan.dwg", b"AC1032", "application/acad")},
    )
    assert r_dwg.status_code == 415
    assert "GPL" in json.dumps(r_dwg.json())

    dxf_doc = ezdxf.new("R2010")
    msp = dxf_doc.modelspace()
    msp.add_text("КО Аеродром КП 882/3 сеча на 1 дрво липа заменско садење: 3 дрвја", dxfattribs={"layer": "TREES"}).set_placement((21.4664, 41.9860))
    s_buf = io.StringIO()
    dxf_doc.write(s_buf)

    r_dxf = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        data={"permit_no": "SKP-DXF-2026-01", "issuing_authority": "City of Skopje"},
        files={"file": ("landscape.dxf", s_buf.getvalue().encode("utf-8"), "application/dxf")},
    )
    assert r_dxf.status_code == 200
    dxf_ext = r_dxf.json()
    assert dxf_ext["extraction_method"] == "dxf"
    assert "experimental_cad_requires_representative_validation" in dxf_ext["extraction_flags"]


def test_municipality_folding_botanical_genus_dbh_and_dynamic_crs() -> None:
    mun_sq = resolve_municipality("Çair")
    mun_mk = resolve_municipality("Чаир")
    assert mun_sq is not None and mun_mk is not None
    assert mun_sq.municipality_id == mun_mk.municipality_id == "SKP-MUN-CAIR"

    sp_lipa, rank_lipa, _ = resolve_botanical_species("липа")
    assert sp_lipa == "Tilia spp." and rank_lipa == "genus"
    sp_platan, rank_platan, _ = resolve_botanical_species("платан")
    assert sp_platan == "Platanus spp." and rank_platan == "genus"
    sp_chinar, rank_chinar, _ = resolve_botanical_species("чинар")
    assert sp_chinar == "Platanus orientalis" and rank_chinar == "species"

    assert abs(circumference_to_dbh_cm(94.25) - 30.0) < 0.05

    # Dynamic CRS transformation from UTM 34N (EPSG:32634) around Skopje
    lon, lat, crs_info, crs_flags, crs_reasons = resolve_coordinates_to_wgs84(534000.0, 4650000.0, "EPSG:32634")
    assert not crs_flags
    assert lon is not None and lat is not None
    assert 21.0 < lon < 22.0 and 41.5 < lat < 42.5
    assert "EPSG:32634" in crs_info["crs_pipeline"]
    assert any("pyproj" in r for r in crs_reasons)


def test_spatial_near_geojson_export_and_10_municipality_cumulative_impact() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_gis = _headers("gis_planner")

    near_resp = client.get("/api/domain/skopje/spatial/near?lon=21.4414&lat=42.0157&r=1000", headers=h_gis)
    assert near_resp.status_code == 200
    near = near_resp.json()
    assert len(near["obligations"]) >= 1
    assert any(o["permit_no"] == "SKP-2025-0089" for o in near["obligations"])
    assert len(near["cadastre_trees"]) >= 1
    assert len(near["related_document_ids"]) >= 1

    geo_resp = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_gis)
    assert geo_resp.status_code == 200
    fc = geo_resp.json()
    assert fc["type"] == "FeatureCollection"
    assert fc["metadata"]["rfc7946_compliant"] is True
    assert len(fc["features"]) >= 24

    analytics_resp = client.get("/api/domain/skopje/analytics/cumulative-impact", headers=h_gis)
    assert analytics_resp.status_code == 200
    analytics = analytics_resp.json()
    assert analytics["data_layer_badge"] == "synthetic_demo_layers"
    assert analytics["municipality_count"] == 10
    assert len(analytics["municipalities"]) == 10


def test_albanian_permit_and_xlsx_boq_extract_cleanly_and_only_verified_obligation_enters_cadastre() -> None:
    client = TestClient(build_app(db_path=":memory:"))
    h_approver = _headers("cadastre_approver")
    h_reviewer = _headers("cadastre_reviewer")

    # Albanian permit extraction + PII redaction + Platanus spp. genus discipline
    alb_ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-SQ-2026-09",
            "issuing_authority": "City of Skopje",
            "language": "sq",
            "text": (
                "Leje për prerje të 1 pemëve rrapi (perimetri 125.66 cm) në KK Çair 1, PK 510/2. "
                "Mbjellje kompensuese e detyrueshme: 3 pemë deri 2027-09-15. Investitor: Arben Krasniqi."
            ),
        },
    ).json()
    assert "Arben Krasniqi" not in alb_ext["redacted_text"]
    assert alb_ext["municipality_id"] == "SKP-MUN-CAIR"
    assert alb_ext["approved_removals"][0]["species_canonical"] == "Platanus spp."
    assert abs(alb_ext["approved_removals"][0]["dbh_cm"] - 40.0) < 0.05

    # XLSX Bill of Quantities upload
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Predmer"
    ws.append(["Parcel", "Description", "Circumference_cm", "Compensatory"])
    ws.append(["КО Аеродром КП 882/3", "Сеча на 1 дрво липа", "94.25", "Заменско садење: 4 дрвја до 2027-11-15"])
    xbuf = io.BytesIO()
    wb.save(xbuf)
    xbuf.seek(0)
    xlsx_resp = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        data={"permit_no": "SKP-XLSX-2026-12", "issuing_authority": "City of Skopje"},
        files={"file": ("predmer.xlsx", xbuf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.json()["extraction_method"] == "table"
    assert xlsx_resp.json()["compensatory_planting_obligations"][0]["required_trees"] == 4

    # Only cadastre_approver can verify an executed obligation into official Cadastre trees
    before_active = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()["metadata"]["active_tree_count"]
    r_rev_verify = client.post(
        "/api/domain/skopje/obligations/OBL-SEED-CENT-003/status",
        headers=h_reviewer,
        json={"status": "verified"},
    )
    assert r_rev_verify.status_code == 403

    r_app_verify = client.post(
        "/api/domain/skopje/obligations/OBL-SEED-CENT-003/status",
        headers=h_approver,
        json={"status": "verified", "note": "Field-verified 5 saplings planted."},
    )
    assert r_app_verify.status_code == 200
    assert r_app_verify.json()["counted_in_official_cadastre"] is True
    after_active = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()["metadata"]["active_tree_count"]
    assert after_active == before_active + 5

