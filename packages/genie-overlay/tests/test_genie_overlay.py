# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from genie_overlay import (
    ChatCompletionRequest,
    ChatQnAOrchestrator,
    EntityEntry,
    EntityGlossary,
    SQLiteHybridStore,
    compute_rank_weighted_confidence,
    create_genie_app,
    decode_search_start,
    encode_search_start,
    haversine_m,
    load_language_registry,
    mint_dev_token,
    point_in_polygon,
    polygon_area_m2,
    rerank_chunks,
)


def test_label_contract_roundtrips_commas_colons_percents_and_all_four_segments() -> None:
    encoded = encode_search_start(
        base_mode="chunk",
        labels=["Births, Deaths and Marriages", "50% Discount", "Scope:Alpha"],
        graphs=["GRAPH", "OKF_metro_v1"],
        no_legacy=True,
        sticky=["OKF_metro_v1"],
    )
    decoded = decode_search_start(encoded)
    assert decoded.base_mode == "chunk"
    assert decoded.labels == ["Births, Deaths and Marriages", "50% Discount", "Scope:Alpha"]
    assert decoded.graphs == ["GRAPH", "OKF_metro_v1"]
    assert decoded.no_legacy is True
    assert decoded.sticky == ["OKF_metro_v1"]


def test_patched_language_registry_adds_all_four_pilot_languages() -> None:
    reg = load_language_registry()
    for code, nllb in [("sq", "als_Latn"), ("sr", "srp_Cyrl"), ("uk", "ukr_Cyrl"), ("mk", "mkd_Cyrl")]:
        assert code in reg["languages"]
        assert reg["modelCodes"]["nllb-200"][code] == nllb
        assert reg["modelCodes"]["gemma-3"][code] == code
        assert code in reg["modelCodes"]["vllm-apache"]


def test_entity_glossary_folds_scripts_enforces_token_boundaries_and_flags_ambiguity() -> None:
    glossary = EntityGlossary(
        [
            EntityEntry(
                canonical_id="PRN-ROUTE-3",
                entity_type="route",
                canonical_name="Line 3",
                aliases=("linja 3", "linija 3"),
            ),
            EntityEntry(
                canonical_id="PRN-ROUTE-3B",
                entity_type="route",
                canonical_name="Line 3B",
                aliases=("linja 3b", "3b"),
            ),
            EntityEntry(
                canonical_id="PRN-AREA-SUNNY-HILL",
                entity_type="neighborhood",
                canonical_name="Bregu i Diellit",
                aliases=("Sunčani Breg", "Сунчани Брег", "Suncani Breg", "Sunny Hill"),
            ),
            EntityEntry(
                canonical_id="PRN-AREA-MATI-AMBIG",
                entity_type="neighborhood",
                canonical_name="Mati",
                aliases=("mati",),
                ambiguous_with=("Mati 1", "Mati 2", "Matiqan"),
            ),
        ]
    )

    q_route3 = glossary.protect("Check delays on linja 3")
    assert [e["canonical_id"] for e in q_route3.matched_entities] == ["PRN-ROUTE-3"]

    q_3b = glossary.protect("Check delays on 3b")
    assert [e["canonical_id"] for e in q_3b.matched_entities] == ["PRN-ROUTE-3B"]

    ids_by_variant = {
        variant: [e["canonical_id"] for e in glossary.protect(f"Bus access in {variant}").matched_entities]
        for variant in ["Bregu i Diellit", "Sunčani Breg", "Сунчани Брег", "Suncani Breg"]
    }
    assert all(ids == ["PRN-AREA-SUNNY-HILL"] for ids in ids_by_variant.values())

    q_ambig = glossary.protect("Complaint trends in Mati")
    assert len(q_ambig.ambiguous_aliases) == 1
    assert q_ambig.matched_entities == []


def test_store_ingest_retrieve_cite_and_retract_obeys_no_legacy_and_labels() -> None:
    store = SQLiteHybridStore(":memory:")
    store.ingest_chunks(
        document_id="doc-legacy",
        document_name="Legacy Memo",
        url="/v1/documents/doc-legacy/source",
        graph_name="GRAPH",
        language="en",
        category_labels=["transit"],
        service_labels=[],
        units=[("page:1", "Bus route 4 connects Matiqan and Germia Park.", "orig", {})],
    )
    store.ingest_chunks(
        document_id="doc-okf",
        document_name="Approved Permit",
        url="/v1/documents/doc-okf/source",
        graph_name="OKF_cadastre_v1",
        language="mk",
        category_labels=["review_status_approved"],
        service_labels=[],
        units=[("page:2", "Approved removal of 3 Tilia trees on KP 1234/1.", "orig", {})],
    )

    ss = encode_search_start("chunk", labels=["review_status_approved"], graphs=["OKF_cadastre_v1"], no_legacy=True)
    hits = store.hybrid_search("Tilia trees KP 1234/1", search_start=ss)
    assert [h.document_id for h in hits] == ["doc-okf"]

    # Retraction removes the document from future retrieval immediately.
    retract_log = store.retract_document("doc-okf")
    assert retract_log.chunk_count == 1
    assert store.hybrid_search("Tilia trees KP 1234/1", search_start=ss) == []
    store.close()


def test_reranker_rank_decay_confidence_and_abstention_on_unrelated_query() -> None:
    assert compute_rank_weighted_confidence([0.9, 0.2], decay=0.5) > compute_rank_weighted_confidence(
        [0.2, 0.9], decay=0.5
    )

    store = SQLiteHybridStore(":memory:")
    store.ingest_chunks(
        document_id="doc-1",
        document_name="Municipal Energy Note",
        url="/v1/documents/doc-1/source",
        graph_name="GRAPH",
        language="en",
        category_labels=["energy"],
        service_labels=[],
        units=[("section:1", "External wall thermal insulation under DBN V.2.6-31:2021 saves heating energy.", "x", {})],
    )
    orch = ChatQnAOrchestrator(store)
    res_unrelated = orch.run(
        ChatCompletionRequest(messages="quantum superconducting magnets on Mars"),
        trace_id="0" * 32,
    )
    assert res_unrelated.metadata.is_grounded is False
    assert res_unrelated.source_documents == []
    assert "Insufficient verified evidence" in res_unrelated.text

    res_hit = orch.run(
        ChatCompletionRequest(messages="wall insulation DBN V.2.6-31:2021"),
        trace_id="1" * 32,
    )
    assert res_hit.metadata.is_grounded is True
    assert res_hit.source_documents[0].document_id == "doc-1"
    assert res_hit.source_documents[0].context_text is None

    # Verify reranker strategy honors top_n cap.
    cands = store.hybrid_search("wall insulation", k=5)
    rr = rerank_chunks("wall insulation", cands, strategy="slice", top_n=1)
    assert len(rr.selected) == 1
    store.close()


def test_genie_fastapi_enforces_auth_propagates_traceparent_and_streams_sse() -> None:
    store = SQLiteHybridStore(":memory:")
    app = create_genie_app(
        city_id="metro_alpha",
        title="Test Genie",
        store=store,
        allow_anonymous_chat=False,
        auth_mode="dev",
        reserved_labels={"review_status_approved"},
    )
    client = TestClient(app)

    # Anonymous access rejected with 401 UNAUTHENTICATED.
    r_unauth = client.post("/v1/chatqna", json={"messages": "hello"})
    assert r_unauth.status_code == 401

    # Unsigned dev header forwarding is completely removed (401).
    r_header = client.post(
        "/v1/chatqna",
        headers={"x-genie-actor-sub": "spoof", "x-genie-actor-roles": "mobility_planner"},
        json={"messages": "hello"},
    )
    assert r_header.status_code == 401

    # Token without explicit city_scope is rejected with 403 CITY_SCOPE_MISMATCH.
    no_scope_tok = mint_dev_token(sub="noscope", name="NoScope", roles=["mobility_planner"])
    assert client.post("/v1/chatqna", headers={"Authorization": f"Bearer {no_scope_tok}"}, json={"messages": "hi"}).status_code == 403

    # Non-dataprep_admin staff role cannot ingest documents (403).
    planner_tok = mint_dev_token(sub="planner-1", name="Planner", roles=["mobility_planner"], city_scope="metro_alpha")
    r_forbid_ingest = client.post(
        "/v1/dataprep/ingest_document",
        headers={"Authorization": f"Bearer {planner_tok}"},
        json={"document_id": "x", "document_name": "X", "content": "test"},
    )
    assert r_forbid_ingest.status_code == 403

    # Even dataprep_admin cannot forge a reserved label directly (403).
    admin_tok = mint_dev_token(
        sub="admin-1", name="Admin", roles=["mobility_planner", "dataprep_admin"], city_scope="metro_alpha"
    )
    headers = {
        "Authorization": f"Bearer {admin_tok}",
        "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
    }
    r_reserved = client.post(
        "/v1/dataprep/ingest_document",
        headers=headers,
        json={
            "document_id": "forged",
            "document_name": "Forged",
            "content": "forged",
            "categoryLabels": ["review_status_approved"],
        },
    )
    assert r_reserved.status_code == 403

    r_ingest = client.post(
        "/v1/dataprep/ingest_document",
        headers=headers,
        json={
            "document_id": "tu-line4",
            "document_name": "Trafiku Urban Line 4 Schedule",
            "content": "Line 4 serves Matiqan to Germia Park with 10-minute peak headway.",
            "categoryLabels": ["routes"],
        },
    )
    assert r_ingest.status_code == 200

    r_sse = client.post(
        "/v1/chatqna",
        headers=headers,
        json={"messages": "What is Line 4 peak headway?", "stream": True},
    )
    assert r_sse.status_code == 200
    assert r_sse.headers["x-trace-id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
    body = r_sse.text
    assert "data: [DONE]" in body
    assert '"is_grounded": true' in body
    assert '"document_id": "tu-line4"' in body

    r_src = client.get("/v1/documents/tu-line4/source", headers=headers)
    assert r_src.status_code == 200
    assert r_src.json()["document_id"] == "tu-line4"

    r_traces = client.get("/v1/traces", headers=headers, params={"trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"})
    span_names = {s["name"] for s in r_traces.json()["spans"]}
    assert {"chatqna.orchestrate", "retriever.hybrid_search", "reranker.rerank"}.issubset(span_names)
    store.close()


def test_glossary_handles_punctuation_serbian_macedonian_letters_and_no_double_protect() -> None:
    glossary = EntityGlossary(
        [
            EntityEntry(canonical_id="PRLINE3", entity_type="route", canonical_name="Line 3", aliases=("linja 3", "линија 3")),
            EntityEntry(canonical_id="PRLINE3B", entity_type="route", canonical_name="Line 3B", aliases=("3b", "3б")),
            EntityEntry(canonical_id="PRNBHULPIANA", entity_type="neighborhood", canonical_name="Ulpiana", aliases=("Улпијана",)),
            EntityEntry(canonical_id="SKP-MUN-SARAJ", entity_type="municipality", canonical_name="Saraj", aliases=("Сарај",)),
            EntityEntry(canonical_id="INFRA-CTP", entity_type="heating", canonical_name="CTP", aliases=("ЦТП",), scope_notice="Municipal CTP notice"),
        ]
    )

    # Trailing periods, slashes, and Cyrillic ј/ћ/ђ all resolve cleanly.
    assert [e["canonical_id"] for e in glossary.protect("Tell me about Line 3.").matched_entities] == ["PRLINE3"]
    assert {e["canonical_id"] for e in glossary.protect("Line 3/3B headway").matched_entities} == {"PRLINE3", "PRLINE3B"}
    assert [e["canonical_id"] for e in glossary.protect("Улпијана.").matched_entities] == ["PRNBHULPIANA"]
    assert [e["canonical_id"] for e in glossary.protect("Сарај.").matched_entities] == ["SKP-MUN-SARAJ"]
    assert [e["canonical_id"] for e in glossary.protect("Линија 3.").matched_entities] == ["PRLINE3"]
    ctp = glossary.protect("ЦТП.")
    assert [e["canonical_id"] for e in ctp.matched_entities] == ["INFRA-CTP"]
    assert ctp.scope_notices == ["Municipal CTP notice"]

    # Outbound preserve_surface protection never duplicates canonical IDs or mutates citations.
    sample = "Based on **[1] Line 3 Schedule (page:1)**: Line 3 [PRLINE3] serves Ulpiana."
    out_p = glossary.protect(sample, preserve_surface=True)
    restored = out_p.restore(out_p.protected_text)
    assert restored == sample


def test_offline_translation_reports_offline_passthrough_instead_of_ok() -> None:
    store = SQLiteHybridStore(":memory:")
    store.ingest_chunks(
        document_id="doc-1",
        document_name="Line 3 Schedule",
        url="/v1/documents/doc-1/source",
        graph_name="GRAPH",
        language="en",
        category_labels=["routes"],
        service_labels=[],
        units=[("page:1", "Line 3 operates every 10 minutes between Matiqan and Bardhosh.", "orig", {})],
    )
    orch = ChatQnAOrchestrator(store, allowed_languages={"sq", "sr", "en"})
    res = orch.run(
        ChatCompletionRequest(messages="Line 3 headway", language="sq"),
        trace_id="2" * 32,
    )
    assert res.metadata.query_translation_status == "offline_passthrough"
    assert res.metadata.translation_status == "offline_passthrough"
    assert "Offline grounded mode" in res.text
    store.close()


def test_pure_python_geo_helpers_compute_metric_distance_containment_and_area() -> None:
    # Central Square (~21.4314, 41.9959) to City Park (~21.4200, 42.0050) is ~1.38 km.
    d = haversine_m(21.4314, 41.9959, 21.4200, 42.0050)
    assert 1250.0 < d < 1550.0

    poly = [[[21.42, 41.99], [21.44, 41.99], [21.44, 42.01], [21.42, 42.01], [21.42, 41.99]]]
    assert point_in_polygon(21.43, 42.00, poly) is True
    assert point_in_polygon(21.50, 42.00, poly) is False
    area = polygon_area_m2(poly, utm_epsg="EPSG:32634")
    # ~1.65 km x 2.22 km ~= 3.68 km^2
    assert 3_400_000 < area < 4_000_000


def test_bundled_roboto_fonts_are_valid_ttf_with_apache_license() -> None:
    fonts_dir = Path(__file__).resolve().parents[1] / "genie_overlay" / "data" / "fonts"
    assert (fonts_dir / "Roboto-Regular.ttf").read_bytes()[:4] == b"\x00\x01\x00\x00"
    assert (fonts_dir / "Roboto-Bold.ttf").read_bytes()[:4] == b"\x00\x01\x00\x00"
    lic = (fonts_dir / "ROBOTO_LICENSE.txt").read_text(encoding="utf-8")
    assert "Apache License" in lic and "Version 2.0" in lic
    # Also ensure language_registry.patch.json is valid JSON.
    patch = json.loads((fonts_dir.parent / "language_registry.patch.json").read_text(encoding="utf-8"))
    assert set(patch["languages"].keys()) == {"mk", "sq", "sr", "uk"}
