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


def _client() -> TestClient:
    return TestClient(build_app(db_path=":memory:", auth_mode="dev"))


def test_staff_only_rejects_unauthenticated_chat_and_domain_routes() -> None:
    client = _client()
    r_chat = client.post("/v1/chatqna", json={"messages": "Green Cadastre rules", "language": "mk"})
    assert r_chat.status_code == 401
    r_prop = client.get("/api/domain/skopje/proposals")
    assert r_prop.status_code == 401


def test_ambiguous_kp_1234_1_without_ko_and_403_422_409_leave_cadastre_byte_identical() -> None:
    client = _client()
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
    client = _client()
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


def test_unreviewed_pending_document_is_excluded_from_chat_and_reranking_and_review_cannot_be_bypassed() -> None:
    client = _client()
    h_approver = _headers("cadastre_approver")
    h_gis = _headers("gis_planner")
    h_admin = _headers("dataprep_admin")

    # 4.1: Non-admin staff cannot ingest or retract via /v1/dataprep/* (403).
    assert (
        client.post(
            "/v1/dataprep/ingest_document",
            headers=h_gis,
            json={
                "document_id": "FAKE-PERMIT-1",
                "document_name": "Fake Permit",
                "content": "Fake approved content",
                "graph_name": "OKF_skopje_v1",
                "categoryLabels": ["review_status_approved"],
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v1/dataprep/retract_file",
            headers=h_gis,
            json={"file_id": "SKP-DOC-AERODROM-06"},
        ).status_code
        == 403
    )

    # Even dataprep_admin cannot directly forge the reserved review_status_approved label (403).
    assert (
        client.post(
            "/v1/dataprep/ingest_document",
            headers=h_admin,
            json={
                "document_id": "FAKE-PERMIT-2",
                "document_name": "Fake Permit 2",
                "content": "Fake approved content",
                "graph_name": "OKF_skopje_v1",
                "categoryLabels": ["review_status_approved"],
            },
        ).status_code
        == 403
    )

    # dataprep_admin can ingest unreviewed pending documents (audited), which stay hidden from chat, retrieval, AND reranking.
    ing = client.post(
        "/v1/dataprep/ingest_document",
        headers=h_admin,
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

    rerank = client.post(
        "/v1/reranking",
        headers=h_approver,
        json={"query": "SKP-SECRET-999 99 trees parcel 9999/9", "top_n": 5},
    ).json()
    assert not any(c["document_id"] == "SKP-UNREVIEWED-999" for c in rerank["selected"])

    audit_entries = client.get("/api/domain/skopje/audit", headers=h_approver).json()["entries"]
    assert any(e["action"] == "dataprep_ingest_document" and e["target_id"] == "SKP-UNREVIEWED-999" for e in audit_entries)


def test_low_confidence_ocr_blocks_approval_until_manually_verified() -> None:
    client = _client()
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
    client = _client()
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
    client = _client()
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
    client = _client()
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
    client = _client()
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


def test_fable_r3_regressions_multi_obligation_lifecycle_pii_dedup_typed_edits_and_files() -> None:
    client = _client()
    h_approver = _headers("cadastre_approver", "Elena Approver")
    h_reviewer = _headers("cadastre_reviewer", "Marko Reviewer")

    # 4.2: Multiple obligations in one permit keep distinct species, due dates, and unique IDs.
    multi_ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-MULTI-2026-01",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "text": (
                "Одобрение за сеча на 2 дрвја липа на КО Карпош 1, КП 1234/1. "
                "Заменско садење: 10 дрвја липа до 2027-06-30; "
                "Заменско садење: 5 дрвја платан до 2027-09-30."
            ),
        },
    ).json()
    assert len(multi_ext["compensatory_planting_obligations"]) == 2
    assert multi_ext["compensatory_planting_obligations"][0]["species_canonical"] == "Tilia spp."
    assert multi_ext["compensatory_planting_obligations"][0]["due_date"] == "2027-06-30"
    assert multi_ext["compensatory_planting_obligations"][1]["species_canonical"] == "Platanus spp."
    assert multi_ext["compensatory_planting_obligations"][1]["due_date"] == "2027-09-30"

    multi_prop = client.post(f"/api/domain/skopje/extractions/{multi_ext['extraction_id']}/match", headers=h_reviewer).json()
    r_app = client.post(
        f"/api/domain/skopje/proposals/{multi_prop['proposal_id']}/decision",
        headers=h_approver,
        json={"action": "approve", "expected_cadastre_version": multi_prop["cadastre_version"]},
    )
    assert r_app.status_code == 200
    multi_obls = [
        o for o in client.get("/api/domain/skopje/obligations", headers=h_approver).json()["obligations"]
        if o["permit_no"] == "SKP-MULTI-2026-01"
    ]
    assert len(multi_obls) == 2
    assert {o["required_trees"] for o in multi_obls} == {10, 5}
    assert len({o["obligation_id"] for o in multi_obls}) == 2

    # 4.3: Strict obligation lifecycle, bounded verified_trees, and clean Cadastre tree reversal.
    obl_id = multi_obls[0]["obligation_id"]
    req_n = multi_obls[0]["required_trees"]
    # Reviewer cannot set verified_trees (403).
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_reviewer,
            json={"status": "executed", "verified_trees": 9999},
        ).status_code
        == 403
    )
    # Approver cannot skip planned -> verified directly (422).
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_approver,
            json={"status": "verified", "verified_trees": req_n},
        ).status_code
        == 422
    )
    # Reviewer advances planned -> executed cleanly.
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_reviewer,
            json={"status": "executed"},
        ).status_code
        == 200
    )
    # Approver cannot verify > required_trees (422).
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_approver,
            json={"status": "verified", "verified_trees": req_n + 500},
        ).status_code
        == 422
    )
    active_before = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()["metadata"]["active_tree_count"]
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_approver,
            json={"status": "verified", "verified_trees": req_n},
        ).status_code
        == 200
    )
    active_verified = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()["metadata"]["active_tree_count"]
    assert active_verified == active_before + req_n
    # Reviewer cannot revert verified obligation (403).
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_reviewer,
            json={"status": "planned"},
        ).status_code
        == 403
    )
    # Approver reverting verified -> planned reverts exact linked trees from active Cadastre count!
    assert (
        client.post(
            f"/api/domain/skopje/obligations/{obl_id}/status",
            headers=h_approver,
            json={"status": "planned"},
        ).status_code
        == 200
    )
    active_reverted = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()["metadata"]["active_tree_count"]
    assert active_reverted == active_before

    # 4.4: Realistic PII variants redacted (titles, initials, Investitori, Сопственик, landlines, street addresses).
    pii_samples = [
        ("Инвеститор: д-р. Петар Петровски, ул. Партизанска 12. Сеча на 1 дрво липа на КО Центар 1, КП 1234/1.", ["Петар Петровски", "Партизанска"]),
        ("Investitori: Arben Krasniqi, tel. 02 3123 456. Leje për prerje të 1 pemë rrapi në KK Çair 1, PK 510/2.", ["Arben Krasniqi", "02 3123 456"]),
        ("Сопственик: Елена Стојановска. Сеча на 1 дрво липа на КО Аеродром, КП 882/3.", ["Елена Стојановска"]),
        ("Investor: Petar P. Petrovski. Removal of 1 tree linden at KO Karposh 1, KP 1234/1.", ["Petar P. Petrovski"]),
    ]
    for idx, (sample_txt, secrets) in enumerate(pii_samples):
        r = client.post(
            "/api/domain/skopje/documents/extract",
            headers=h_reviewer,
            json={"permit_no": f"SKP-PII-2026-{idx}", "issuing_authority": "City of Skopje", "text": sample_txt},
        )
        assert r.status_code == 200
        red = r.json()["redacted_text"]
        for s in secrets:
            assert s not in red, f"PII leaked ({s}) in: {red}"

    # 4.5: Script/authority variants deduplicate to ONE extraction & block double approval.
    v1 = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "UP1-08-123/2026",
            "issuing_authority": "City of Skopje",
            "text": "Сеча на 1 дрво липа на КО Аеродром, КП 882/3. Заменско садење: 3 дрвја до 2027-10-01.",
        },
    ).json()
    v2 = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "УП1-08-123/2026",
            "issuing_authority": "Град Скопје",
            "text": "Сеча на 1 дрво липа на КО Аеродром, КП 882/3. Заменско садење: 3 дрвја до 2027-10-01.",
        },
    ).json()
    assert v1["extraction_id"] == v2["extraction_id"]
    assert v2["duplicate_detected"] is True

    # 4.6: Typed edits return 422 on invalid types, negative trees, bad due_date, or unknown municipality_id.
    p_dup = client.post(f"/api/domain/skopje/extractions/{v1['extraction_id']}/match", headers=h_reviewer).json()
    for bad_edits in [
        {"compensatory_trees": "abc"},
        {"compensatory_trees": -40},
        {"due_date": "whenever"},
        {"coordinates": ["x", "y"]},
        {"municipality_id": "SKP-MUN-MARS"},
    ]:
        r_bad = client.post(
            f"/api/domain/skopje/proposals/{p_dup['proposal_id']}/decision",
            headers=h_reviewer,
            json={"action": "edit", "expected_cadastre_version": p_dup["cadastre_version"], "edits": bad_edits},
        )
        assert r_bad.status_code == 422, f"Expected 422 for {bad_edits}, got {r_bad.status_code}"

    # 4.7: Malformed PDF/DOCX/XLSX/DXF/GeoJSON uploads return 422 (never 500), and cp1251 DXF extracts Cyrillic cleanly.
    for fname, bad_bytes in [
        ("bad.pdf", b"not-a-pdf"),
        ("bad.docx", b"not-a-docx"),
        ("bad.xlsx", b"not-an-xlsx"),
        ("bad.dxf", b"not-a-dxf\x00\xff"),
        ("bad.geojson", b"{invalid-json"),
    ]:
        r_mal = client.post(
            "/api/domain/skopje/documents/extract",
            headers=h_reviewer,
            files={"file": (fname, bad_bytes, "application/octet-stream")},
        )
        assert r_mal.status_code == 422, f"Expected 422 for {fname}, got {r_mal.status_code}"

    dxf_doc = ezdxf.new("R2000")
    dxf_doc.modelspace().add_text("КО Аеродром КП 882/3 сеча на 1 дрво липа", dxfattribs={"layer": "TREES"})
    s_buf = io.StringIO()
    dxf_doc.write(s_buf)
    cp1251_dxf = s_buf.getvalue().replace("ANSI_1252", "ANSI_1251").encode("cp1251")
    r_cp1251 = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        data={"permit_no": "SKP-CP1251-2026-1", "issuing_authority": "City of Skopje"},
        files={"file": ("plan_cp1251.dxf", cp1251_dxf, "application/dxf")},
    )
    assert r_cp1251.status_code == 200
    assert "Аеродром" in r_cp1251.json()["redacted_text"]
    assert len(r_cp1251.json()["approved_removals"]) == 1

    # 4.4 fail-closed: unlabelled person name in body text raises pii_manual_review_required and blocks approval (422).
    body_pii = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-BODY-PII-2026-1",
            "issuing_authority": "City of Skopje",
            "text": "Дозволата ја достави Петар Петровски за сеча на 1 дрво липа на КО Аеродром, КП 882/3.",
        },
    ).json()
    assert "pii_manual_review_required" in body_pii["extraction_flags"]
    p_pii = client.post(f"/api/domain/skopje/extractions/{body_pii['extraction_id']}/match", headers=h_reviewer).json()
    assert (
        client.post(
            f"/api/domain/skopje/proposals/{p_pii['proposal_id']}/decision",
            headers=h_approver,
            json={"action": "approve", "expected_cadastre_version": p_pii["cadastre_version"]},
        ).status_code
        == 422
    )

    # Sol audit regressions: single-clause multi-obligation parsing + "Signed by <Name>" redaction.
    single_clause = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-SINGLE-CLAUSE-2026-1",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "text": (
                "Одобрение за сеча на 2 дрвја на КО Карпош 1, КП 1234/1. "
                "Задолжително заменско садење: 10 дрвја липа до 2027-06-30 и 5 дрвја платан до 2027-09-30. "
                "Signed by Drita Berisha."
            ),
        },
    ).json()
    assert len(single_clause["compensatory_planting_obligations"]) == 2
    assert single_clause["compensatory_planting_obligations"][0]["required_trees"] == 10
    assert single_clause["compensatory_planting_obligations"][0]["species_canonical"] == "Tilia spp."
    assert single_clause["compensatory_planting_obligations"][0]["due_date"] == "2027-06-30"
    assert single_clause["compensatory_planting_obligations"][1]["required_trees"] == 5
    assert single_clause["compensatory_planting_obligations"][1]["species_canonical"] == "Platanus spp."
    assert single_clause["compensatory_planting_obligations"][1]["due_date"] == "2027-09-30"
    assert "Drita Berisha" not in single_clause["redacted_text"]
    assert "[REDACTED_INVESTOR]" in single_clause["redacted_text"]

    # 4.7 empty/unstructured XLSX lowers confidence and flags manual review instead of 0.96 silent success.
    wb_empty = openpyxl.Workbook()
    ws_e = wb_empty.active
    ws_e.append(["Item", "Notes"])
    ws_e.append(["1", "General landscaping budget summary"])
    ebuf = io.BytesIO()
    wb_empty.save(ebuf)
    r_empty_xlsx = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        data={"permit_no": "SKP-EMPTY-XLSX-1", "issuing_authority": "City of Skopje"},
        files={"file": ("empty_boq.xlsx", ebuf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r_empty_xlsx.status_code == 200
    assert r_empty_xlsx.json()["base_confidence"] <= 0.55
    assert "no_structured_items_extracted_manual_review_required" in r_empty_xlsx.json()["extraction_flags"]

    # Council R1: Reviewer cannot spoof ocr_confidence_override >= 0.75 to bypass manual OCR review (422), and zero GPL pdftoppm exists.
    r_spoof = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-OCR-SPOOF-1",
            "text": "Одобрение за сеча на 1 дрво липа на КО Карпош 1, КП 1234/1.",
            "extraction_method_override": "ocr",
            "ocr_confidence_override": 0.99,
        },
    )
    assert r_spoof.status_code == 422
    from pathlib import Path

    assert "pdftoppm" not in Path(__file__).with_name("domain.py").read_text(encoding="utf-8")


def test_reverted_trees_excluded_partial_unfulfilled_verified_chat_index_polygon_edge_and_no_wrong_species_fallback() -> None:
    client = _client()
    h_approver = _headers("cadastre_approver", "Elena Approver")
    h_reviewer = _headers("cadastre_reviewer", "Marko Reviewer")

    # 1. Partial verification (3 of 5) keeps shortfall (2) in unfulfilled_obligation_trees, indexes verified planting into chat,
    #    and reverting hides reverted trees completely from BOTH /cadastre/export.geojson AND /spatial/near!
    verify_3 = client.post(
        "/api/domain/skopje/obligations/OBL-SEED-CENT-003/status",
        headers=h_approver,
        json={"status": "verified", "verified_trees": 3, "note": "3 of 5 planted on site"},
    )
    assert verify_3.status_code == 200
    assert verify_3.json()["unfulfilled_trees"] == 2
    assert verify_3.json()["chat_index_status"] == "indexed"

    # Verified planting is immediately retrievable via /v1/chatqna!
    chat_ver = client.post(
        "/v1/chatqna",
        headers=h_approver,
        json={"messages": "OBL-SEED-CENT-003 verified planting", "language": "en"},
    ).json()
    assert any(d["document_id"] == "SKP-VERIFIED-OBL-SEED-CENT-003" for d in chat_ver["source_documents"])

    # Centar cumulative impact includes the 2 unfulfilled trees from partial verification.
    centar_after_3 = next(
        m for m in client.get("/api/domain/skopje/analytics/cumulative-impact", headers=h_approver).json()["municipalities"]
        if m["municipality_id"] == "SKP-MUN-CENTAR"
    )
    assert centar_after_3["unfulfilled_obligation_trees"] >= 2

    # Revert verified -> planned: zero reverted phantom trees in GeoJSON OR spatial_near, AND verified doc retracted from chat.
    rev = client.post(
        "/api/domain/skopje/obligations/OBL-SEED-CENT-003/status",
        headers=h_approver,
        json={"status": "planned", "note": "Reverting test verification"},
    )
    assert rev.status_code == 200
    assert rev.json()["chat_index_status"] == "retracted"

    fc = client.get("/api/domain/skopje/cadastre/export.geojson", headers=h_approver).json()
    assert all(f["properties"].get("status") != "reverted" for f in fc["features"])
    near_cent = client.get("/api/domain/skopje/spatial/near?lon=21.4317&lat=41.9967&r=1000", headers=h_approver).json()
    assert all(t["status"] != "reverted" for t in near_cent["cadastre_trees"])

    # 2. Polygon-edge metric distance catches point ~60 m east of Gradski Park (SKP-ZONE-01 east edge is lon=21.4250, centroid ~21.42075 > 400m away).
    near_edge = client.get("/api/domain/skopje/spatial/near?lon=21.4257&lat=42.0068&r=150", headers=h_approver).json()
    park = next((z for z in near_edge["green_zones"] if z["zone_id"] == "SKP-ZONE-01"), None)
    assert park is not None
    assert park["distance_method"] == "EPSG:32634_polygon_edge"
    assert park["distance_m"] < 100.0

    # 3. Wrong-species removal on parcel without matching genus flags species_mismatch_requires_review and blocks 422.
    bad_sp = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-WRONG-SP-2026-1",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "text": "Одобрение за сеча на 3 дрвја платан на КО Аеродром, КП 882/3. Заменско садење: 6 дрвја до 2027-08-01.",
        },
    ).json()
    bad_prop = client.post(f"/api/domain/skopje/extractions/{bad_sp['extraction_id']}/match", headers=h_reviewer).json()
    assert "species_mismatch_requires_review" in bad_prop["uncertainty_flags"]
    assert (
        client.post(
            f"/api/domain/skopje/proposals/{bad_prop['proposal_id']}/decision",
            headers=h_approver,
            json={"action": "approve", "expected_cadastre_version": bad_prop["cadastre_version"]},
        ).status_code
        == 422
    )

    # 4. Separate Obligations GeoJSON and Priority Greening GeoJSON layers export cleanly.
    obl_geo = client.get("/api/domain/skopje/obligations/export.geojson", headers=h_approver)
    assert obl_geo.status_code == 200
    assert obl_geo.json()["metadata"]["layer_role"] == "compensatory_obligations_register_separate_from_cadastre"
    prio_geo = client.get("/api/domain/skopje/analytics/priority-greening.geojson", headers=h_approver)
    assert prio_geo.status_code == 200
    assert len(prio_geo.json()["features"]) == 10


def test_skopje_non_slavic_pii_albanian_removals_botany_partial_overdue_and_outbox_retraction_mask() -> None:
    from projects.skopje.backend.domain import normalize_ko, redact_investor_pii, resolve_botanical_species

    app = build_app(auth_mode="dev")
    client = TestClient(app)
    h_reviewer = _headers("cadastre_reviewer")
    h_approver = _headers("cadastre_approver")

    # 1. Non-Slavic, Albanian, and definite-form Macedonian applicant PII are redacted and never reach chat.
    for sample, leaked_name in [
        ("Kërkuesi Arben Hoxha, Leje për prerjen e 2 drurëve bli në KK Qendër 1, KP 1234/1.", "Arben Hoxha"),
        ("Барателот Мехмет Демири, сеча на 1 дрво липа на КО Центар 1, КП 1234/1.", "Мехмет Демири"),
        ("Странката Бурхан Јашари, сеча на 1 дрво липа на КО Центар 1, КП 1234/1.", "Бурхан Јашари"),
    ]:
        red, _ = redact_investor_pii(sample)
        assert leaked_name not in red, f"PII leaked after redaction: {red}"

    # Unlabeled non-Slavic capitalized name pair also fails closed with pii_manual_review_required (blocks 422).
    unlabeled_ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-PII-NONSLAV-1",
            "issuing_authority": "City of Skopje",
            "language": "sq",
            "text": "Leje për prerjen e 2 drurëve bli në KK Qendër 1, KP 1234/1. Arben Hoxha.",
        },
    ).json()
    assert "pii_manual_review_required" in unlabeled_ext["extraction_flags"]
    assert unlabeled_ext["approved_removals"] and unlabeled_ext["approved_removals"][0]["count"] == 2
    assert unlabeled_ext["approved_removals"][0]["species_canonical"] == "Tilia spp."

    # 2. Removal permit with zero extracted removals blocks approval with 422.
    zero_rem = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-ZERO-REM-1",
            "issuing_authority": "City of Skopje",
            "language": "sq",
            "text": "Leje për prerjen e pemëve në KK Qendër 1, KP 1234/1. Mbjellje kompensuese: 3 pemë bli deri më 2027-06-01.",
        },
    ).json()
    assert "removal_permit_zero_removals_extracted" in zero_rem["extraction_flags"]

    # 3. Botanical precision + Roman numeral KO normalization + DBH upper bound.
    assert resolve_botanical_species("Tilia cordata") == ("Tilia cordata", "species", False)
    assert resolve_botanical_species("топола") == ("Populus spp.", "genus", True)
    assert "Ambiguous chestnut" in resolve_botanical_species("костен")[0]
    assert normalize_ko("КО Карпош I") == "karpos 1"
    bad_dbh = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-DBH-999",
            "issuing_authority": "City of Skopje",
            "language": "mk",
            "text": "Сеча на 1 дрво липа DBH: 900 cm на КО Центар 1, КП 1234/1.",
        },
    ).json()
    assert "implausible_dbh_requires_review" in bad_dbh["extraction_flags"]

    # 4. Partially verified past-due obligation counts shortfall in overdue_obligation_trees.
    overdue_obl = next(
        o for o in client.get("/api/domain/skopje/obligations", headers=h_approver).json()["obligations"]
        if o["due_date"] and o["due_date"] < "2026-12-04" and o["required_trees"] >= 4
    )
    if overdue_obl["status"] in {"planned", "overdue"}:
        client.post(
            f"/api/domain/skopje/obligations/{overdue_obl['obligation_id']}/status",
            headers=h_reviewer,
            json={"status": "executed", "note": "Partial batch planted"},
        )
    part_ver = client.post(
        f"/api/domain/skopje/obligations/{overdue_obl['obligation_id']}/status",
        headers=h_approver,
        json={"status": "verified", "verified_trees": 2, "note": "2 planted, remainder overdue"},
    ).json()
    assert part_ver["effective_status"] == "overdue"
    assert part_ver["is_past_due"] is True
    assert part_ver["unfulfilled_trees"] == overdue_obl["required_trees"] - 2
    analytics = client.get("/api/domain/skopje/analytics/cumulative-impact", headers=h_approver).json()
    mun_row = next(m for m in analytics["municipalities"] if m["municipality_id"] == overdue_obl["municipality_id"])
    assert mun_row["overdue_obligation_trees"] >= part_ver["unfulfilled_trees"]

    # 5. Durable outbox masks stale retracted planting from chat even when store retraction temporarily raises!
    orig_retract = app.state.store.retract_document

    def failing_retract(_doc_id: str) -> None:
        raise RuntimeError("Simulated Arango network outage")

    app.state.store.retract_document = failing_retract
    try:
        rev_res = client.post(
            f"/api/domain/skopje/obligations/{overdue_obl['obligation_id']}/status",
            headers=h_approver,
            json={"status": "executed", "note": "Revert during simulated index outage"},
        ).json()
        assert rev_res["chat_index_status"] == "pending_retry"
        chat_during_outage = client.post(
            "/v1/chatqna",
            headers=h_approver,
            json={"messages": f"Field-verified compensatory planting record for {overdue_obl['obligation_id']}", "language": "en"},
        ).json()
        assert not any(
            d["document_id"] == f"SKP-VERIFIED-{overdue_obl['obligation_id']}"
            for d in chat_during_outage["source_documents"]
        )
    finally:
        app.state.store.retract_document = orig_retract

    rec = client.post("/api/domain/skopje/admin/reconcile-outbox", headers=h_approver).json()
    assert rec["processed"] >= 1
    assert rec["pending_remaining"] == 0

    # 6. spatial_near stamps exact distance_method ('inside_polygon' inside Gradski Park).
    inside = client.get("/api/domain/skopje/spatial/near?lon=21.4210&lat=42.0068&r=200", headers=h_approver).json()
    park_in = next(z for z in inside["green_zones"] if z["zone_id"] == "SKP-ZONE-01")
    assert park_in["inside_zone"] is True
    assert park_in["distance_method"] == "inside_polygon"


def test_skopje_pii_fail_closed_refused_permits_meter_dbh_and_outbox_permissions() -> None:
    from projects.skopje.backend.domain import normalize_ko, redact_investor_pii, resolve_botanical_species

    app = build_app(auth_mode="dev")
    client = TestClient(app)
    h_reviewer = _headers("cadastre_reviewer")
    h_approver = _headers("cadastre_approver")
    h_gis = _headers("gis_planner")

    # 1. ALL-CAPS, extended Slavic/Turkish Latin, initials, family, spaced EMBG, ID card, and substring-trap surnames fail closed.
    for idx, sample in enumerate(
        [
            "Одобрение за сеча на 1 дрво липа на КО Центар 1, КП 1234/1. МАРКО ПЕТРОВСКИ.",
            "Removal of 1 tree linden at KO Centar 1, KP 1234/1. Saša Đorđević.",
            "Removal of 1 tree linden at KO Centar 1, KP 1234/1. Gülşen Yılmaz.",
            "Сеча на 1 дрво липа на КО Центар 1, КП 1234/1. Г. Петровски.",
            "Сеча на 1 дрво липа на КО Центар 1, КП 1234/1. Марко Сарајлиев.",
            "Сеча на 1 дрво липа на КО Центар 1, КП 1234/1. Ранко Карпошев.",
        ]
    ):
        ext = client.post(
            "/api/domain/skopje/documents/extract",
            headers=h_reviewer,
            json={"permit_no": f"SKP-PII-FC-{idx}", "issuing_authority": "City of Skopje", "text": sample},
        ).json()
        assert "pii_manual_review_required" in ext["extraction_flags"], f"Missed residual PII in: {sample}"

    # Spaced EMBG, ID card, family name, and residential street address are actively redacted.
    red_doc, _ = redact_investor_pii(
        "Семејство Петровски, ЕМБГ 0101 990 450 001, лична карта A1234567, со адреса Партизански Одреди бр. 15/3-4, Rruga Xhon Kenedi 25."
    )
    for secret in ("Петровски", "0101 990 450 001", "A1234567", "15/3-4", "Xhon Kenedi 25"):
        assert secret not in red_doc, f"Leaked '{secret}' in: {red_doc}"

    # Public institution names are NOT falsely flagged as investor PII.
    pub_ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-PUB-INST-1",
            "issuing_authority": "City of Skopje",
            "text": "Инвеститор: Град Скопје, Сектор за заштита на животната средина. Сеча на 1 дрво липа на КО Аеродром, КП 882/3.",
        },
    ).json()
    assert "pii_manual_review_required" not in pub_ext["extraction_flags"]

    # 2. verify_pii_redacted=True FAILS CLOSED (422) until private names are actually removed from redacted_text!
    ext_trap = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-PII-VERIFY-GATE",
            "issuing_authority": "City of Skopje",
            "text": "Сеча на 1 дрво липа на КО Аеродром, КП 882/3. Поднесено од МАРКО ПЕТРОВСКИ.",
        },
    ).json()
    # Explicitly test unlabelled residual name path:
    ext_unlab = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-PII-VERIFY-GATE-2",
            "issuing_authority": "City of Skopje",
            "text": "Сеча на 1 дрво липа на КО Аеродром, КП 882/3. МАРКО ПЕТРОВСКИ.",
        },
    ).json()
    # Flagged residual PII is scrubbed BEFORE persistence and API return, while still requiring manual review.
    assert "МАРКО ПЕТРОВСКИ" not in ext_unlab["redacted_text"]
    assert "[REDACTED_POTENTIAL_PII]" in ext_unlab["redacted_text"]
    assert "pii_manual_review_required" in ext_unlab["extraction_flags"]
    prop_unlab = client.post(f"/api/domain/skopje/extractions/{ext_unlab['extraction_id']}/match", headers=h_reviewer).json()
    # Approval stays blocked until reviewer explicitly confirms redaction; re-introducing raw PII fails with 422.
    assert (
        client.post(
            f"/api/domain/skopje/proposals/{prop_unlab['proposal_id']}/decision",
            headers=h_approver,
            json={"action": "approve", "expected_cadastre_version": prop_unlab["cadastre_version"]},
        ).status_code
        == 422
    )
    r_bypass = client.post(
        f"/api/domain/skopje/proposals/{prop_unlab['proposal_id']}/decision",
        headers=h_reviewer,
        json={
            "action": "edit",
            "expected_cadastre_version": prop_unlab["cadastre_version"],
            "edits": {
                "redacted_text": "Сеча на 1 дрво липа на КО Аеродром, КП 882/3. МАРКО ПЕТРОВСКИ.",
                "verify_pii_redacted": True,
            },
        },
    )
    assert r_bypass.status_code == 422

    # Replacing private name in redacted_text clears pii_manual_review_required cleanly.
    r_clean = client.post(
        f"/api/domain/skopje/proposals/{prop_unlab['proposal_id']}/decision",
        headers=h_reviewer,
        json={
            "action": "edit",
            "expected_cadastre_version": prop_unlab["cadastre_version"],
            "edits": {
                "redacted_text": "Сеча на 1 дрво липа на КО Аеродром, КП 882/3. [REDACTED_INVESTOR].",
                "verify_pii_redacted": True,
            },
        },
    )
    assert r_clean.status_code == 200
    assert "pii_manual_review_required" not in r_clean.json()["uncertainty_flags"]
    _ = ext_trap

    # 3. Field note containing personal data fails closed with 422 before mutating Cadastre or indexing into chat.
    r_note_pii = client.post(
        "/api/domain/skopje/obligations/OBL-SEED-CENT-003/status",
        headers=h_approver,
        json={"status": "verified", "verified_trees": 2, "note": "Verified with МАРКО ПЕТРОВСКИ on site"},
    )
    assert r_note_pii.status_code == 422

    # 4. Refused permit extracts ZERO removals, flags refused_permit_no_cadastre_removal, and blocks approval (422).
    ref_ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-REFUSED-2026-1",
            "issuing_authority": "City of Skopje",
            "text": "Не се одобрува сеча на 2 дрвја липа на КО Центар 1, КП 1234/1.",
        },
    ).json()
    assert ref_ext["approved_removals"] == []
    assert "refused_permit_no_cadastre_removal" in ref_ext["extraction_flags"]
    ref_prop = client.post(f"/api/domain/skopje/extractions/{ref_ext['extraction_id']}/match", headers=h_reviewer).json()
    assert (
        client.post(
            f"/api/domain/skopje/proposals/{ref_prop['proposal_id']}/decision",
            headers=h_approver,
            json={"action": "approve", "expected_cadastre_version": ref_prop["cadastre_version"]},
        ).status_code
        == 422
    )

    # 5. Non-tree area removal skipped, meter circumference converts to cm, >1099 cm flags review, Latin 'Tilia and' stays genus, KO 'центар1' normalizes.
    asph_ext = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-UNITS-2026-1",
            "issuing_authority": "City of Skopje",
            "text": "Remove 12 m2 of asphalt. Fell 1 tree Tilia and other shrubs (circumference 3.2 m) at KO Centar 1, KP 1234/1.",
        },
    ).json()
    assert len(asph_ext["approved_removals"]) == 1
    assert asph_ext["approved_removals"][0]["species_canonical"] == "Tilia spp."
    assert asph_ext["approved_removals"][0]["circumference_cm"] == 320.0
    assert abs(asph_ext["approved_removals"][0]["dbh_cm"] - 101.86) < 0.1

    huge_circ = client.post(
        "/api/domain/skopje/documents/extract",
        headers=h_reviewer,
        json={
            "permit_no": "SKP-HUGE-CIRC-1",
            "issuing_authority": "City of Skopje",
            "text": "Сеча на 1 дрво липа (обем 1500 cm) на КО Центар 1, КП 1234/1.",
        },
    )
    assert huge_circ.status_code == 200
    assert "implausible_dbh_requires_review" in huge_circ.json()["extraction_flags"]
    assert resolve_botanical_species("Tilia and")[0] == "Tilia spp."
    assert normalize_ko("ко центар1") == "centar 1"

    # 6. gis_planner cannot invoke admin outbox reconciliation (403).
    assert client.post("/api/domain/skopje/admin/reconcile-outbox", headers=h_gis).status_code == 403

