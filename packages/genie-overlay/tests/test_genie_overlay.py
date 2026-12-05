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
                canonical_id="DEMO-ROUTE-3",
                entity_type="route",
                canonical_name="Line 3",
                aliases=("linja 3", "linija 3"),
            ),
            EntityEntry(
                canonical_id="DEMO-ROUTE-3B",
                entity_type="route",
                canonical_name="Line 3B",
                aliases=("linja 3b", "3b"),
            ),
            EntityEntry(
                canonical_id="DEMO-AREA-NORTH-HILL",
                entity_type="neighborhood",
                canonical_name="Kodra e Veriut",
                aliases=("Severni Breg", "Северни Брег", "North Hill"),
            ),
            EntityEntry(
                canonical_id="DEMO-AREA-RIVER-AMBIG",
                entity_type="neighborhood",
                canonical_name="Riverbank",
                aliases=("riverbank",),
                ambiguous_with=("Riverbank 1", "Riverbank 2", "Riverbank East"),
            ),
        ]
    )

    q_route3 = glossary.protect("Check delays on linja 3")
    assert [e["canonical_id"] for e in q_route3.matched_entities] == ["DEMO-ROUTE-3"]

    q_3b = glossary.protect("Check delays on 3b")
    assert [e["canonical_id"] for e in q_3b.matched_entities] == ["DEMO-ROUTE-3B"]

    ids_by_variant = {
        variant: [e["canonical_id"] for e in glossary.protect(f"Bus access in {variant}").matched_entities]
        for variant in ["Kodra e Veriut", "Severni Breg", "Северни Брег", "North Hill"]
    }
    assert all(ids == ["DEMO-AREA-NORTH-HILL"] for ids in ids_by_variant.values())

    q_ambig = glossary.protect("Complaint trends in Riverbank")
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
        units=[("page:1", "Bus route 4 connects East Sector and Central Park.", "orig", {})],
    )
    store.ingest_chunks(
        document_id="doc-okf",
        document_name="Approved Permit",
        url="/v1/documents/doc-okf/source",
        graph_name="OKF_demo_v1",
        language="mk",
        category_labels=["review_status_approved"],
        service_labels=[],
        units=[("page:2", "Approved removal of 3 Tilia trees on Parcel 1234/1.", "orig", {})],
    )

    ss = encode_search_start("chunk", labels=["review_status_approved"], graphs=["OKF_demo_v1"], no_legacy=True)
    hits = store.hybrid_search("Tilia trees Parcel 1234/1", search_start=ss)
    assert [h.document_id for h in hits] == ["doc-okf"]

    # Sticky graph names must never widen authorized graphs outside decoded.graphs.
    ss_sticky_escape = encode_search_start(
        "chunk",
        labels=["transit", "review_status_approved"],
        graphs=["OKF_demo_v1"],
        no_legacy=False,
        sticky=["GRAPH"],
    )
    escape_hits = store.hybrid_search("Bus route 4 East Sector", search_start=ss_sticky_escape)
    assert all(h.graph_name == "OKF_demo_v1" for h in escape_hits)

    # Retraction removes the document from future retrieval immediately.
    retract_log = store.retract_document("doc-okf")
    assert retract_log.chunk_count == 1
    assert store.hybrid_search("Tilia trees Parcel 1234/1", search_start=ss) == []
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
        units=[("section:1", "External wall thermal insulation under municipal building code 2021 saves heating energy.", "x", {})],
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
        ChatCompletionRequest(messages="wall insulation building code 2021"),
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
        allowed_languages={"uk", "en"},
    )
    client = TestClient(app)

    # Anonymous access rejected with 401 UNAUTHENTICATED.
    r_unauth = client.post("/v1/chatqna", json={"messages": "hello"})
    assert r_unauth.status_code == 401

    # Unsigned dev header forwarding is completely removed (401).
    r_header = client.post(
        "/v1/chatqna",
        headers={"x-genie-actor-sub": "spoof", "x-genie-actor-roles": "civic_planner"},
        json={"messages": "hello"},
    )
    assert r_header.status_code == 401

    # Token without explicit city_scope is rejected with 403 CITY_SCOPE_MISMATCH.
    no_scope_tok = mint_dev_token(sub="noscope", name="NoScope", roles=["civic_planner"])
    assert client.post("/v1/chatqna", headers={"Authorization": f"Bearer {no_scope_tok}"}, json={"messages": "hi"}).status_code == 403

    # Non-dataprep_admin staff role cannot ingest documents (403).
    planner_tok = mint_dev_token(sub="planner-1", name="Planner", roles=["civic_planner"], city_scope="metro_alpha")
    r_forbid_ingest = client.post(
        "/v1/dataprep/ingest_document",
        headers={"Authorization": f"Bearer {planner_tok}"},
        json={"document_id": "x", "document_name": "X", "content": "test"},
    )
    assert r_forbid_ingest.status_code == 403

    # Even dataprep_admin cannot forge a reserved label directly (403).
    admin_tok = mint_dev_token(
        sub="admin-1", name="Admin", roles=["civic_planner", "dataprep_admin"], city_scope="metro_alpha"
    )
    headers = {
        "Authorization": f"Bearer {admin_tok}",
        "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
    }
    # Disallowed source_language is rejected on /v1/translate/markdown (400).
    r_bad_src_tr = client.post(
        "/v1/translate/markdown",
        headers=headers,
        json={"text": "Привет", "source_language": "ru", "target_language": "en"},
    )
    assert r_bad_src_tr.status_code == 400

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
            "document_id": "metro-line4",
            "document_name": "Civic Transit Line 4 Schedule",
            "content": "Line 4 serves East Sector to North Park with 10-minute peak headway.",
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
    assert '"document_id": "metro-line4"' in body

    r_src = client.get("/v1/documents/metro-line4/source", headers=headers)
    assert r_src.status_code == 200
    assert r_src.json()["document_id"] == "metro-line4"

    r_traces = client.get("/v1/traces", headers=headers, params={"trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"})
    span_names = {s["name"] for s in r_traces.json()["spans"]}
    assert {"chatqna.orchestrate", "retriever.hybrid_search", "reranker.rerank"}.issubset(span_names)
    store.close()


def test_glossary_handles_punctuation_serbian_macedonian_letters_and_no_double_protect() -> None:
    glossary = EntityGlossary(
        [
            EntityEntry(canonical_id="DEMO-LINE3", entity_type="route", canonical_name="Line 3", aliases=("linja 3", "линија 3")),
            EntityEntry(canonical_id="DEMO-LINE3B", entity_type="route", canonical_name="Line 3B", aliases=("3b", "3б")),
            EntityEntry(canonical_id="DEMO-NBH-EAST", entity_type="neighborhood", canonical_name="East Quarter", aliases=("Источни Кварт",)),
            EntityEntry(canonical_id="DEMO-MUN-WEST", entity_type="municipality", canonical_name="West District", aliases=("Западен Реон",)),
            EntityEntry(canonical_id="INFRA-CTP", entity_type="heating", canonical_name="CTP", aliases=("ЦТП",), scope_notice="Municipal CTP notice"),
        ]
    )

    # Trailing periods, slashes, and Cyrillic ј/ћ/ђ all resolve cleanly.
    assert [e["canonical_id"] for e in glossary.protect("Tell me about Line 3.").matched_entities] == ["DEMO-LINE3"]
    assert {e["canonical_id"] for e in glossary.protect("Line 3/3B headway").matched_entities} == {"DEMO-LINE3", "DEMO-LINE3B"}
    assert [e["canonical_id"] for e in glossary.protect("Источни Кварт.").matched_entities] == ["DEMO-NBH-EAST"]
    assert [e["canonical_id"] for e in glossary.protect("Западен Реон.").matched_entities] == ["DEMO-MUN-WEST"]
    assert [e["canonical_id"] for e in glossary.protect("Линија 3.").matched_entities] == ["DEMO-LINE3"]
    ctp = glossary.protect("ЦТП.")
    assert [e["canonical_id"] for e in ctp.matched_entities] == ["INFRA-CTP"]
    assert ctp.scope_notices == ["Municipal CTP notice"]

    # Outbound preserve_surface protection never duplicates canonical IDs or mutates citations.
    sample = "Based on **[1] Line 3 Schedule (page:1)**: Line 3 [DEMO-LINE3] serves East Quarter."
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
        units=[("page:1", "Line 3 operates every 10 minutes between East Sector and North Terminal.", "orig", {})],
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


def test_opea_adapters_arango_tei_otlp_translation_failover_and_upstream_patch() -> None:
    """Prove real OPEA adapter wire contracts (Arango 3.11 HTTP/AQL, TEI embed/rerank, OTLP, failover)."""
    import httpx
    import pytest
    from genie_overlay import (
        ArangoHybridStore,
        LLMClient,
        TEIEmbeddingClient,
        TEIRerankerClient,
        TraceCollector,
        build_knowledge_store,
    )

    # 1. GENIE_RUNTIME_MODE=opea fails fast when ARANGO_URL is missing (never silently falls back to SQLite).
    with pytest.raises(RuntimeError, match="ARANGO_URL"):
        build_knowledge_store(runtime_mode="opea")

    # 2. Mocked TEI embedding (1024-d) + ArangoDB 3.11 HTTP/AQL store end-to-end ingest -> hybrid_search -> source -> traversal -> retract.
    arango_docs: list[dict[str, object]] = []
    arango_edges: list[dict[str, object]] = []
    tei_embed_calls: list[list[str]] = []

    def tei_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        if req.url.path == "/embed":
            inputs = list(body["inputs"])
            tei_embed_calls.append(inputs)
            vecs = [[1.0 if "wall" in t.lower() else 0.1, 0.2, 0.3, 0.4] for t in inputs]
            return httpx.Response(200, json=vecs)
        if req.url.path == "/rerank":
            texts = list(body["texts"])
            scored = [{"index": i, "score": 0.92 if "wall" in t.lower() else 0.15} for i, t in enumerate(texts)]
            return httpx.Response(200, json=scored)
        return httpx.Response(404)

    def arango_handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/_api/version":
            return httpx.Response(200, json={"server": "arango", "version": "3.11.14"})
        if req.url.path.endswith("/_api/collection") or req.url.path.endswith("/_api/view"):
            return httpx.Response(201, json={"ok": True})
        if "/_api/document/" in req.url.path:
            payload = json.loads(req.content.decode("utf-8"))
            if req.url.path.endswith("_SOURCE"):
                arango_docs.extend(payload)
            elif req.url.path.endswith("_EDGES"):
                arango_edges.extend(payload)
            return httpx.Response(201, json={"created": len(payload)})
        if req.url.path.endswith("/_api/cursor"):
            body = json.loads(req.content.decode("utf-8"))
            q = body["query"]
            bv = body.get("bindVars", {})
            if "REMOVE doc IN" in q:
                doc_id = bv.get("doc_id")
                removed = [d for d in arango_docs if d.get("document_id") == doc_id]
                arango_docs[:] = [d for d in arango_docs if d.get("document_id") != doc_id]
                return httpx.Response(200, json={"result": [d["_key"] for d in removed]})
            if "REMOVE e IN" in q:
                doc_id = bv.get("doc_id")
                arango_edges[:] = [e for e in arango_edges if e.get("document_id") != doc_id]
                return httpx.Response(200, json={"result": []})
            if "FILTER doc.document_id == @doc_id" in q:
                doc_id = bv.get("doc_id")
                matched = [
                    {
                        "chunk_id": d["chunk_id"],
                        "document_id": d["document_id"],
                        "document_name": d["document_name"],
                        "url": d["url"],
                        "graph_name": d["graph_name"],
                        "original_language": d["language"],
                        "language": d["language"],
                        "locator": d["locator"],
                        "text": d["text"],
                        "original_text": d["original_text"],
                        "categoryLabels": d["category_labels"],
                        "serviceLabels": d["service_labels"],
                        "metadata": d["metadata"],
                    }
                    for d in arango_docs
                    if d.get("document_id") == doc_id
                ]
                return httpx.Response(200, json={"result": matched})
            if "LET ents = UNIQUE" in q:
                seeds = set(bv.get("seeds") or [])
                ents = {e["entity"] for e in arango_edges if e["source_chunk_id"] in seeds}
                n_ids = {e["source_chunk_id"] for e in arango_edges if e["entity"] in ents and e["source_chunk_id"] not in seeds}
                return httpx.Response(200, json={"result": [d for d in arango_docs if d["chunk_id"] in n_ids]})
            if "BM25_VIEW" in q:
                q_low = str(bv.get("q", "")).lower()
                hits = [{**d, "bm25_score": 2.4} for d in arango_docs if any(w in str(d["text"]).lower() for w in q_low.split())]
                return httpx.Response(200, json={"result": hits})
            return httpx.Response(200, json={"result": list(arango_docs)})
        return httpx.Response(404)

    tei_client = TEIEmbeddingClient("http://tei-embed.test", http_client=httpx.Client(transport=httpx.MockTransport(tei_handler)))
    arango = ArangoHybridStore(
        url="http://arango.test:8529",
        graph_name="OKF_demo_v1",
        filter_strategy="AND",
        tei_client=tei_client,
        http_client=httpx.Client(transport=httpx.MockTransport(arango_handler)),
    )
    assert arango.health_check()["arango_version"] == "3.11.14"
    ing = arango.ingest_chunks(
        document_id="doc-arango-1",
        document_name="Thermal Envelope Guide",
        url="/v1/documents/doc-arango-1/source",
        graph_name="OKF_demo_v1",
        language="uk",
        category_labels=["review_status_approved"],
        service_labels=["EnvelopeSvc"],
        units=[("page:1", "Wall thermal insulation reduces heating demand.", "Wall thermal insulation.", {})],
        entities=["building-envelope"],
    )
    assert ing.chunk_count == 1
    assert len(tei_embed_calls) == 1
    arango.ingest_chunks(
        document_id="doc-arango-neighbor",
        document_name="Envelope Grant Annex",
        url="/v1/documents/doc-arango-neighbor/source",
        graph_name="OKF_demo_v1",
        language="en",
        category_labels=["review_status_approved"],
        service_labels=["EnvelopeSvc"],
        units=[("page:2", "Annex on municipal grant eligibility criteria.", "Annex.", {})],
        entities=["building-envelope"],
    )

    # Masked document IDs stay hidden across /v1/retrieval, /v1/reranking, /v1/dataprep/documents, and /v1/documents/{id}/source.
    masked_set: set[str] = {"doc-arango-1"}
    arango_app = create_genie_app(
        city_id="metro_arango",
        title="Arango Test",
        store=arango,
        allow_anonymous_chat=True,
        auth_mode="dev",
        required_read_labels=["review_status_approved"],
        required_graphs=["OKF_demo_v1"],
        masked_document_ids_provider=lambda: set(masked_set),
    )
    arango_client = TestClient(arango_app)
    assert arango_client.get("/v1/documents/doc-arango-1/source").status_code == 404
    r_ret_masked = arango_client.post("/v1/retrieval", json={"text": "wall insulation", "k": 5})
    assert r_ret_masked.status_code == 200
    assert all(c["document_id"] != "doc-arango-1" for c in r_ret_masked.json()["chunks"])
    r_rr_masked = arango_client.post("/v1/reranking", json={"query": "wall insulation", "top_n": 3})
    assert r_rr_masked.status_code == 200
    assert all(c["document_id"] != "doc-arango-1" for c in r_rr_masked.json()["selected"])
    masked_set.clear()

    # Verify /v1/documents/{id}/source returns 200 with original_language (no KeyError 500).
    r_arango_src = arango_client.get("/v1/documents/doc-arango-1/source")
    assert r_arango_src.status_code == 200
    assert r_arango_src.json()["original_language"] == "uk"

    # Case-insensitive service_labels + 1-hop entity graph traversal work end-to-end.
    ss = encode_search_start(
        "chunk",
        labels=["review_status_approved", "envelopesvc"],
        graphs=["OKF_demo_v1"],
        no_legacy=True,
        sticky=["OKF_demo_v1"],
    )
    hits = arango.hybrid_search("wall insulation", search_start=ss, k=1, enable_traversal=True, traversal_max_returned=2)
    assert [h.document_id for h in hits] == ["doc-arango-1", "doc-arango-neighbor"]
    assert hits[1].metadata.get("via_traversal") is True
    # /v1/retrieval preserves graph traversal chunks even after masking budget over-fetch + primary k slicing.
    r_ret_trav = arango_client.post(
        "/v1/retrieval",
        json={"text": "wall insulation", "k": 1, "enable_traversal": True, "traversal_max_returned": 2},
    )
    assert r_ret_trav.status_code == 200
    assert [c["document_id"] for c in r_ret_trav.json()["chunks"]] == ["doc-arango-1", "doc-arango-neighbor"]
    assert arango.hybrid_search("wall insulation", search_start=encode_search_start("chunk", labels=["other_label"], graphs=["OKF_demo_v1"], no_legacy=True)) == []

    # Retraction fails closed (retryable) if Arango collection discovery fails instead of silently succeeding.
    failing_arango = ArangoHybridStore(
        url="http://arango.test:8529",
        graph_name="OKF_demo_v1",
        http_client=httpx.Client(transport=httpx.MockTransport(lambda _req: httpx.Response(503))),
    )
    with pytest.raises(httpx.HTTPStatusError):
        failing_arango.retract_document("doc-arango-1")

    # 3. TEI cross-encoder reranker client scores candidates via /rerank.
    tei_rr = TEIRerankerClient("http://tei-rerank.test", http_client=httpx.Client(transport=httpx.MockTransport(tei_handler)))
    rr = rerank_chunks("wall insulation", [hits[0]], tei_reranker=tei_rr)
    assert rr.reranker_backend == "tei-cross-encoder"
    assert rr.retrieval_quality_band == "high"
    assert rr.selected[0].score == 0.92

    # Retract removes from ArangoDB.
    ret = arango.retract_document("doc-arango-1")
    assert ret.chunk_count == 1
    arango.retract_document("doc-arango-neighbor")
    assert arango.hybrid_search("wall insulation", search_start=ss) == []

    # 4. OTLP/HTTP span exporter strips sensitive attributes and posts valid OTLP payload.
    otlp_received: list[dict[str, object]] = []

    def otlp_handler(req: httpx.Request) -> httpx.Response:
        otlp_received.append(json.loads(req.content.decode("utf-8")))
        return httpx.Response(200, json={})

    tc = TraceCollector(otlp_endpoint="http://otel.test:4318", http_client=httpx.Client(transport=httpx.MockTransport(otlp_handler)))
    with tc.span("genieai-chatqna", "chatqna.test", "a" * 32, attributes={"rag.k": 3, "authorization": "Bearer SECRET"}):
        pass
    assert tc.otlp_exported_count == 1
    span_attrs = otlp_received[0]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"]
    assert not any(a["key"] == "authorization" for a in span_attrs)

    # 5. Translation failover + placeholder integrity + injected http_client on generate()/_discover_model().
    def mt_handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "granite-test-8b"}]})
        if "primary-mt" in str(req.url):
            # Primary mangles placeholder -> must failover to secondary.
            return httpx.Response(200, json={"choices": [{"message": {"content": "Translated without placeholder"}}]})
        body = json.loads(req.content.decode("utf-8"))
        if "Retrieved Evidence:" in body["messages"][-1]["content"]:
            return httpx.Response(200, json={"choices": [{"message": {"content": "Grounded answer [[CONF:88]]"}}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "Translated __ENT_0__ cleanly"}}]})

    llm = LLMClient(
        vllm_endpoint="http://secondary-llm.test",
        translation_endpoint="http://primary-mt.test",
        http_client=httpx.Client(transport=httpx.MockTransport(mt_handler)),
    )
    out_mt, st_mt = llm.translate("Original __ENT_0__ text", source_lang="uk", target_lang="en")
    assert st_mt == "translated"
    assert "__ENT_0__" in out_mt
    gen_res = llm.generate(system_prompt="sys", user_query="wall?", chunks=[hits[0]])
    assert gen_res.model_id == "granite-test-8b"
    assert gen_res.self_confidence == 0.88

    # 6. Verify upstream unified diff patch file exists and targets upstream language-registry.json.
    repo_root = Path(__file__).resolve().parents[3]
    patch_file = repo_root / "infra" / "genie-ai" / "patches" / "0001-add-sq-sr-uk-mk-language-registry.patch"
    assert patch_file.exists()
    patch_txt = patch_file.read_text(encoding="utf-8")
    assert "language-registry.json" in patch_txt and '"sq"' in patch_txt and '"uk"' in patch_txt and '"mk"' in patch_txt
