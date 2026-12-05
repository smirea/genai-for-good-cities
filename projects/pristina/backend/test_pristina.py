# SPDX-License-Identifier: Apache-2.0
"""Decision-rule invariants for Pristina, Kosovo¹ Transit Route Planning AI Assistant."""
from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from genie_overlay.auth import mint_dev_token
from genie_overlay.llm import GenerationResult, LLMClient
from pypdf import PdfReader

from projects.pristina.backend.app import build_app
from projects.pristina.backend.domain import (
    UNSCR_1244_FOOTNOTE,
    RouteReviewFlag,
    build_pristina_glossary,
    contains_operational_directive,
    enforce_preparatory_only_en,
    enforce_preparatory_only_localized,
)


def _auth_headers(role: str, sub: str = "staff-1", name: str = "Gent") -> dict[str, str]:
    token = mint_dev_token(sub=sub, name=name, roles=[role], city_scope="pristina")
    return {"Authorization": f"Bearer {token}"}


class _DirectiveStubLLM(LLMClient):
    """Test double that intentionally emits directives to verify Pass 1 (en) and Pass 2 (sq/sr) blocking."""

    def __init__(self, en_output: str, translated_outputs: dict[str, str]) -> None:
        super().__init__(vllm_endpoint="", vllm_api_key="", model_id="stub")
        self._en_output = en_output
        self._translated_outputs = translated_outputs

    def generate(self, **kwargs: object) -> GenerationResult:
        return GenerationResult(text=self._en_output, runtime_mode="local-grounded", model_id="stub")

    def translate(self, text: str, *, source_lang: str, target_lang: str) -> tuple[str, str]:
        if source_lang == "en" and target_lang in self._translated_outputs:
            return self._translated_outputs[target_lang], "ok"
        return text, "translated" if target_lang == "en" else "ok"


def _client(**kwargs: object) -> TestClient:
    return TestClient(build_app(":memory:", auth_mode="dev", **kwargs))  # type: ignore[arg-type]


def test_linja_3_resolves_exclusively_to_route_3_without_3b_or_3c_while_3b_resolves_to_3b() -> None:
    client = _client()
    headers = _auth_headers("mobility_planner")

    r3 = client.post(
        "/v1/chatqna",
        headers=headers,
        json={"messages": "linja 3", "language": "sq", "stream": False},
    )
    assert r3.status_code == 200
    body3 = r3.json()
    matched_ids_3 = [e["canonical_id"] for e in body3["metadata"]["entity_resolution"]["matched_entities"]]
    doc_ids_3 = [d["document_id"] for d in body3["source_documents"]]

    assert matched_ids_3 == ["PRLINE3"]
    assert doc_ids_3, "Expected grounded Line 3 documents"
    assert all("3b" not in did and "3c" not in did for did in doc_ids_3), f"Leaked sibling route docs: {doc_ids_3}"
    assert all("line-3-" in did for did in doc_ids_3), f"Unexpected non-Line-3 docs: {doc_ids_3}"

    r3b = client.post(
        "/v1/chatqna",
        headers=headers,
        json={"messages": "3b", "language": "sq", "stream": False},
    )
    assert r3b.status_code == 200
    body3b = r3b.json()
    matched_ids_3b = [e["canonical_id"] for e in body3b["metadata"]["entity_resolution"]["matched_entities"]]
    doc_ids_3b = [d["document_id"] for d in body3b["source_documents"]]

    assert matched_ids_3b == ["PRLINE3B"]
    assert "pristina-line-3b-profile-2026" in doc_ids_3b


def test_bregu_i_diellit_variants_return_identical_top_k_document_ids() -> None:
    client = _client()
    headers = _auth_headers("mobility_planner")

    variants = [
        ("Bregu i Diellit", "sq"),
        ("Sunčani Breg", "sr"),
        ("Сунчани Брег", "sr"),
        ("Suncani Breg", "en"),
    ]
    doc_sets: list[list[str]] = []
    for query, lang in variants:
        resp = client.post(
            "/v1/chatqna",
            headers=headers,
            json={"messages": query, "language": lang, "stream": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["metadata"]["is_grounded"] is True
        doc_ids = [d["document_id"] for d in data["source_documents"]]
        assert doc_ids, f"No documents retrieved for {query}"
        doc_sets.append(doc_ids)

    first = doc_sets[0]
    for idx, other in enumerate(doc_sets[1:], start=1):
        assert other == first, f"Variant {variants[idx]} returned {other} != {first}"


def test_bare_mati_triggers_clarification_instead_of_guessing() -> None:
    client = _client()
    headers = _auth_headers("mobility_planner")

    resp = client.post(
        "/v1/chatqna",
        headers=headers,
        json={"messages": "Transit access in Mati", "language": "en", "stream": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["metadata"]["is_grounded"] is False
    assert data["source_documents"] == []
    assert "Mati 1" in data["text"]
    assert "Mati 2" in data["text"]
    assert "Matiqan" in data["text"]
    assert data["metadata"]["entity_resolution"]["ambiguous_aliases"]


def test_fushe_kosove_query_leads_with_separate_municipality_scope_notice_in_reader_language() -> None:
    client = _client()
    headers = _auth_headers("mobility_planner")
    entry = next(e for e in build_pristina_glossary().entries if e.canonical_id == "EXTFUSHEKOSOVE")

    for lang in ("sq", "sr", "en"):
        resp = client.post(
            "/v1/chatqna",
            headers=headers,
            json={"messages": "Fushë Kosovë bus corridor", "language": lang, "stream": False},
        )
        assert resp.status_code == 200
        lead = resp.json()["text"].split("\n\n")[0]
        assert entry.localized_scope_notice(lang) in lead


def test_stale_gps_feed_produces_insufficient_evidence_flag_and_never_clean() -> None:
    client = _client()
    headers = _auth_headers("mobility_planner")

    profile = client.get("/api/domain/pristina/routes/4/profile", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["data_status"] == "insufficient_evidence"

    eval_resp = client.post("/api/domain/pristina/flags/evaluate", headers=headers, json={})
    assert eval_resp.status_code == 200
    flags = eval_resp.json()["flags"]
    line4_flags = [f for f in flags if f["location_type"] == "route" and f["location_id"] == "4"]
    assert any(f["flag_type"] == "insufficient_evidence" for f in line4_flags)
    assert all("proposed_action" not in f for f in flags)


def test_edge_neighborhood_without_nearby_stop_and_high_complaints_triggers_demand_mismatch() -> None:
    client = _client()
    headers = _auth_headers("mobility_planner")

    eval_resp = client.post("/api/domain/pristina/flags/evaluate", headers=headers, json={})
    assert eval_resp.status_code == 200
    body = eval_resp.json()
    assert body["threshold_profile_status"] == "placeholder_not_municipal_policy"

    mismatch = [f for f in body["flags"] if f["flag_type"] == "demand_mismatch"]
    loc_ids = {f["location_id"] for f in mismatch}
    assert {"veternik_south", "mati_2_east", "kalabria_sw"}.issubset(loc_ids)
    assert "bregu_i_diellit" not in loc_ids
    for flag in mismatch:
        assert flag["metrics"]["nearest_stop_distance_m"] > 500.0
        assert flag["metrics"]["complaints_30d"] >= 12


def test_dual_pass_directive_validator_blocks_directives_in_en_sq_and_sr() -> None:
    # Direct unit verification on Pass 1 (English) and Pass 2 (Albanian, Serbian Cyrillic & Latin).
    en_out = enforce_preparatory_only_en("We recommend changing Line 3 and reroute bus line 3B immediately.", [])
    assert not contains_operational_directive(en_out, "en")
    assert "operational decisions remain solely with Pristina Mobility Department planners" in en_out

    sq_out = enforce_preparatory_only_localized("Ndryshoni linjën 3 dhe shtoni linjë të re në Veternik.", "sq", [])
    assert not contains_operational_directive(sq_out, "sq")
    assert "ndryshoni" not in sq_out.lower()

    sr_cyrl_out = enforce_preparatory_only_localized("Промените линију 3 и укините станицу у Улпијани.", "sr", [])
    assert not contains_operational_directive(sr_cyrl_out, "sr")
    assert "промените" not in sr_cyrl_out.lower()

    sr_latn_out = enforce_preparatory_only_localized("Promenite liniju 3 i ukinite stanicu odmah.", "sr", [])
    assert not contains_operational_directive(sr_latn_out, "sr")
    assert "promenite" not in sr_latn_out.lower()

    # End-to-end verification through ChatQnAOrchestrator Pass 1 + Pass 2 hooks.
    stub = _DirectiveStubLLM(
        en_output="Observed delay is 10.6 minutes. We recommend changing Line 3 and cancel stop Veternik.",
        translated_outputs={
            "sq": "Ndryshoni linjën 3 menjëherë dhe anuloni stacionin.",
            "sr": "Промените линију 3 и уведите линију за Ветерник.",
        },
    )
    client = _client(llm_client=stub)
    headers = _auth_headers("mobility_planner")

    for lang in ("en", "sq", "sr"):
        resp = client.post(
            "/v1/chatqna",
            headers=headers,
            json={"messages": "Line 3 peak delay", "language": lang, "stream": False},
        )
        assert resp.status_code == 200
        answer = resp.json()["text"]
        assert not contains_operational_directive(answer, "any"), f"Directive leaked in {lang}: {answer}"


def test_disposition_rbac_audit_log_and_pdf_brief_generation() -> None:
    client = _client()
    planner_headers = _auth_headers("mobility_planner", sub="gent-1", name="Gent")
    analyst_headers = _auth_headers("mobility_analyst", sub="analyst-1", name="Analyst")

    # Staff-only enforcement: anonymous requests rejected with 401.
    assert client.get("/api/domain/pristina/routes").status_code == 401

    eval_1 = client.post("/api/domain/pristina/flags/evaluate", headers=planner_headers, json={})
    assert eval_1.status_code == 200
    flags_1 = eval_1.json()["flags"]
    assert flags_1
    flag_id = flags_1[0]["flag_id"]
    flag_rev = flags_1[0]["revision_id"]

    # Deterministic re-evaluation returns identical flag IDs.
    eval_2 = client.post("/api/domain/pristina/flags/evaluate", headers=planner_headers, json={})
    assert [f["flag_id"] for f in eval_2.json()["flags"]] == [f["flag_id"] for f in flags_1]

    # mobility_analyst gets 403 on disposition write.
    r403 = client.post(
        f"/api/domain/pristina/flags/{flag_id}/disposition",
        headers=analyst_headers,
        json={"status": "acknowledged", "note": "Should be forbidden", "expected_revision_id": flag_rev},
    )
    assert r403.status_code == 403

    # Omitting expected_revision_id is rejected (422) so stale callers cannot sign an unseen revision.
    r422_missing_rev = client.post(
        f"/api/domain/pristina/flags/{flag_id}/disposition",
        headers=planner_headers,
        json={"status": "acknowledged", "note": "Missing expected revision"},
    )
    assert r422_missing_rev.status_code == 422

    # mobility_planner gets 200 and append-only audit log grows across updates.
    r200_a = client.post(
        f"/api/domain/pristina/flags/{flag_id}/disposition",
        headers=planner_headers,
        json={"status": "acknowledged", "note": "Initial planner review", "expected_revision_id": flag_rev},
    )
    assert r200_a.status_code == 200
    assert r200_a.json()["audit_entries_total"] == 1

    r200_b = client.post(
        f"/api/domain/pristina/flags/{flag_id}/disposition",
        headers=planner_headers,
        json={
            "status": "scheduled_for_review",
            "note": "Added to Q1 corridor committee agenda",
            "expected_revision_id": flag_rev,
        },
    )
    assert r200_b.status_code == 200
    assert r200_b.json()["audit_entries_total"] == 2
    assert r200_b.json()["current_disposition"]["actor_sub"] == "gent-1"

    # Markdown and PDF briefs both render cleanly with preparatory notice, UNSCR 1244 footnote, and Cyrillic/Albanian glyphs.
    md_resp = client.get(f"/api/domain/pristina/flags/{flag_id}/brief?format=md", headers=planner_headers)
    assert md_resp.status_code == 200
    assert UNSCR_1244_FOOTNOTE in md_resp.text
    assert "Preparatory evidence only" in md_resp.text

    pdf_resp = client.get(f"/api/domain/pristina/flags/{flag_id}/brief?format=pdf", headers=planner_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:5] == b"%PDF-"
    reader = PdfReader(io.BytesIO(pdf_resp.content))
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert flag_id in extracted
    assert "1244" in extracted
    assert "Preparatory evidence only" in extracted
    assert "Приштина" in extracted


def test_route_review_flag_schema_forbids_proposed_action_field() -> None:
    try:
        RouteReviewFlag(
            flag_id="flg-test",
            flag_type="peak_delay",
            location_type="route",
            location_id="3",
            location_label="Line 3",
            snapshot_id="2026-11-w4",
            threshold_profile_version="placeholder-v1.0",
            triggered_rule="Test rule",
            metrics={"mean_peak_delay_min": 10.0},
            evidence_doc_ids=[],
            proposed_action="Reroute Line 3",  # type: ignore[call-arg]
        )
    except Exception:
        return
    raise AssertionError("RouteReviewFlag must reject proposed_action")


def test_feedback_dashboard_enforces_k_ge_5_suppression_and_synthetic_dpia_badge() -> None:
    client = _client()
    headers = _auth_headers("mobility_analyst")

    # Even if caller passes min_cell_count=2, backend clamps k >= 5.
    resp = client.get("/api/domain/pristina/feedback/dashboard?min_cell_count=2", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["suppression_k"] == 5
    assert data["suppressed_cell_count"] >= 3
    assert data["secondary_suppressed_count"] >= 1
    for cell in data["cells"]:
        if cell["suppressed"]:
            assert cell["count"] is None
            if cell["suppression_reason"] == "primary_below_k":
                assert "<5" in cell["display_value"]
            else:
                assert cell["suppression_reason"] == "secondary_complement"
                assert "complement" in cell["display_value"]
        else:
            assert cell["count"] >= 5
    assert data["social_media_sentiment"]["data_origin"] == "synthetic_demo_only_requires_municipal_export_and_dpia"
    assert data["social_media_sentiment"]["requires_dpia"] is True
    assert "1244" in data["footnote"]


def test_fable_r3_regressions_directives_analyst_isolation_dispositions_and_small_count_suppression() -> None:
    # 2.1: Passive, comparative, nominalized directives in en/sq/sr blocked; quoted/attributed resident evidence preserved.
    bypass_samples = [
        ("Line 4 should be extended to Kolovica.", "en"),
        ("The best option is to scrap Line 7C.", "en"),
        ("Linja 4 duhet zgjatur deri në Kolovicë.", "sq"),
        ("Линију 4 треба продужити до Коловице.", "sr"),
        ("Predlažemo ukidanje linije 7C.", "sr"),
    ]
    for sample, lang in bypass_samples:
        cleaned = enforce_preparatory_only_localized(sample, lang, [])
        assert cleaned != sample, f"Directive bypassed guardrail ({lang}): {sample}"
        assert not contains_operational_directive(cleaned, "any")

    evidence_sentence = "Residents asked the municipality to add a stop near Veternik South."
    assert enforce_preparatory_only_en(evidence_sentence, []) == evidence_sentence
    assert enforce_preparatory_only_localized(evidence_sentence, "en", []) == evidence_sentence

    client = _client()
    planner_h = _auth_headers("mobility_planner", sub="gent-1", name="Gent")
    analyst_h = _auth_headers("mobility_analyst", sub="ana-1", name="Ana")

    # 1.4/1.5: Serbian Cyrillic with ј/ћ/ђ and Albanian inflected aliases resolve cleanly.
    for query, lang, expected_id in [
        ("Улпијана.", "sr", "PRNBHULPIANA"),
        ("Колики је интервал на линији 3?", "sr", "PRLINE3"),
        ("Vonesat e linjës 3.", "sq", "PRLINE3"),
    ]:
        r = client.post("/v1/chatqna", headers=planner_h, json={"messages": query, "language": lang, "stream": False})
        assert r.status_code == 200
        ids = [e["canonical_id"] for e in r.json()["metadata"]["entity_resolution"]["matched_entities"]]
        assert expected_id in ids, f"Query '{query}' missed {expected_id}: got {ids}"

    # 2.2: mobility_analyst cannot mutate shared flags (403), can preview without persisting, and relabel keeps dispositions.
    eval_init = client.post("/api/domain/pristina/flags/evaluate", headers=planner_h, json={})
    assert eval_init.status_code == 200
    orig_flags = eval_init.json()["flags"]
    target_flag_id = orig_flags[0]["flag_id"]

    assert (
        client.post(
            "/api/domain/pristina/flags/evaluate",
            headers=analyst_h,
            json={"thresholds": {"max_headway_variance_pct": 200.0}},
        ).status_code
        == 403
    )
    prev = client.post(
        "/api/domain/pristina/flags/preview",
        headers=analyst_h,
        json={"thresholds": {"max_headway_variance_pct": 200.0}},
    )
    assert prev.status_code == 200
    assert prev.json()["persisted"] is False
    assert len(client.get("/api/domain/pristina/flags", headers=planner_h).json()["flags"]) == len(orig_flags)

    disp = client.post(
        f"/api/domain/pristina/flags/{target_flag_id}/disposition",
        headers=planner_h,
        json={
            "status": "scheduled_for_review",
            "note": "Keep across same revision, isolate across new revision",
            "expected_revision_id": orig_flags[0]["revision_id"],
        },
    )
    assert disp.status_code == 200
    same_rev = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={},
    )
    assert same_rev.status_code == 200
    same_refetched = next(f for f in same_rev.json()["flags"] if f["flag_id"] == target_flag_id)
    assert same_refetched["disposition"] is not None
    assert same_refetched["disposition"]["status"] == "scheduled_for_review"

    relabel = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={"thresholds": {"threshold_profile_version": "placeholder-v1.1"}},
    )
    assert relabel.status_code == 200
    refetched = next(f for f in relabel.json()["flags"] if f["flag_id"] == target_flag_id)
    # New revision never silently inherits a prior revision's sign-off, while preserving full audit history.
    assert refetched["disposition"] is None
    assert refetched["disposition_history"][-1]["status"] == "scheduled_for_review"

    # 2.3: Route profiles and complaint_surge metrics never leak raw counts < 5.
    for rid in ("1A", "3", "3B", "7C"):
        prof = client.get(f"/api/domain/pristina/routes/{rid}/profile", headers=planner_h).json()
        for val in prof["complaints_by_neighborhood"].values():
            if isinstance(val, int):
                assert val >= 5, f"Route {rid} profile leaked count < 5: {prof['complaints_by_neighborhood']}"
    for flg in relabel.json()["flags"]:
        if flg["flag_type"] == "complaint_surge":
            for val in flg["metrics"]["complaints_by_neighborhood"].values():
                if isinstance(val, int):
                    assert val >= 5, f"complaint_surge leaked count < 5: {flg['metrics']}"

    # Sol audit regressions: modal operational headway prescription neutralized + demand_mismatch k>=5 suppression.
    assert "should run every 5 minutes" not in enforce_preparatory_only_en(
        "Line 4 should run every 5 minutes.", []
    )
    from projects.pristina.backend.domain import (
        FlagThresholdProfile,
        NeighborhoodCluster,
        evaluate_route_review_flags,
    )
    from projects.pristina.backend.seed import build_snapshot_routes

    low_cluster = NeighborhoodCluster(
        neighborhood_id="test_low_cluster",
        name_sq="Lagjja Test",
        name_sr_latn="Naselje Test",
        name_sr_cyrl="Насеље Тест",
        name_en="Test Edge Area",
        lon=21.210,
        lat=42.620,
        complaints_30d=3,
        growth_note="Synthetic low-count edge cluster.",
        evidence_doc_ids=["PR-TEST-1"],
    )
    dm_flags = evaluate_route_review_flags(
        snapshot_id="2026-11-w4",
        routes=build_snapshot_routes()["2026-11-w4"],
        neighborhoods=[low_cluster],
        thresholds=FlagThresholdProfile(min_edge_complaints_30d=1),
    )
    # Unified k>=5 disclosure floor: sub-k counts NEVER branch into demand_mismatch regardless of caller threshold.
    assert not any(f.flag_type == "demand_mismatch" and f.location_id == "test_low_cluster" for f in dm_flags)
    dm = next(
        f for f in dm_flags if f.flag_type == "coverage_concern_demand_unknown" and f.location_id == "test_low_cluster"
    )
    assert dm.metrics["complaints_30d"] == "<5 (suppressed)"
    assert dm.metrics["suppressed_under_k"] is True
    assert " 3 " not in dm.triggered_rule


def test_immutable_flag_revisions_readonly_get_trilingual_packet_and_directive_bullet_hardening() -> None:
    # Arbitrary `- **[fake]` bullet must NEVER bypass directive neutralization.
    fake_bullet = "- **[fake] Line 4 should be rerouted to Kolovica."
    cleaned = enforce_preparatory_only_en(fake_bullet, [])
    assert "rerouted" not in cleaned.lower()

    client = _client()
    planner_h = _auth_headers("mobility_planner", sub="gent-1", name="Gent")
    analyst_h = _auth_headers("mobility_analyst", sub="ana-1", name="Ana")

    # GET /flags on unevaluated historical snapshot must be strictly read-only (persisted=False).
    oct_get = client.get("/api/domain/pristina/flags?snapshot_id=2026-10-w4", headers=analyst_h)
    assert oct_get.status_code == 200
    assert oct_get.json()["persisted"] is False

    # Re-evaluation with different thresholds creates a new immutable revision without overwriting the prior revision.
    ev1 = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={"thresholds": {"threshold_profile_version": "placeholder-v1.0", "max_peak_delay_min": 8.0}},
    ).json()
    f1 = next(f for f in ev1["flags"] if f["location_id"] == "3" and f["flag_type"] == "peak_delay")
    rev1 = f1["revision_id"]
    assert rev1.startswith("rev-")

    disp = client.post(
        f"/api/domain/pristina/flags/{f1['flag_id']}/disposition",
        headers=planner_h,
        json={"status": "acknowledged", "note": "Signed against v1.0", "expected_revision_id": rev1},
    )
    assert disp.status_code == 200
    assert disp.json()["revision_id"] == rev1

    ev2 = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={"thresholds": {"threshold_profile_version": "placeholder-v2.0", "max_peak_delay_min": 5.0}},
    ).json()
    f2 = next(f for f in ev2["flags"] if f["flag_id"] == f1["flag_id"])
    assert f2["revision_id"] != rev1

    # Historical revision brief remains verbatim at placeholder-v1.0!
    old_brief = client.get(
        f"/api/domain/pristina/flags/{f1['flag_id']}/brief?format=md&lang=sq&revision_id={rev1}",
        headers=planner_h,
    )
    assert old_brief.status_code == 200
    assert "placeholder-v1.0" in old_brief.text
    assert "Vetëm prova përgatitore" in old_brief.text

    # Consolidated trilingual Monday Committee Packet for Line 3 renders in PDF & MD.
    pkt_sr = client.get("/api/domain/pristina/routes/3/brief?format=pdf&lang=sr", headers=planner_h)
    assert pkt_sr.status_code == 200
    assert pkt_sr.content[:5] == b"%PDF-"
    extracted = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pkt_sr.content)).pages)
    assert "Само припремни докази" in extracted
    assert "1244" in extracted

    # Snapshot diff returns telemetry delta between Oct and Nov snapshots.
    diff = client.get("/api/domain/pristina/snapshots/diff?from_snapshot=2026-10-w4&to_snapshot=2026-11-w4", headers=analyst_h)
    assert diff.status_code == 200
    assert any(d["route_id"] == "3" and (d["delta_peak_delay_min"] or 0) > 0 for d in diff.json()["route_deltas"])

    # Round 2 invariants: hardened directives blocked without blanking neutral GPS observation,
    # stale expected_revision_id -> 409, revision-scoped audit history, packet PDF stops, and persisted empty evaluation.
    for adv, lang in [
        ("Add two buses to Line 3.", "en"),
        ("Line 4 has to be cancelled.", "en"),
        ('"Reroute Line 4 to Kolovica."', "en"),
        ("Требало би укинути линију 4.", "sr"),
    ]:
        out = enforce_preparatory_only_localized(adv, lang, [])
        assert out != adv, f"Adversarial directive passed ({lang}): {adv}"
    neutral_obs = "GPS data suggests elevated peak delay on Line 3."
    assert enforce_preparatory_only_en(neutral_obs, []) == neutral_obs

    # Stale expected_revision_id is rejected with 409 Conflict; valid new revision records separate audit entry.
    stale_disp = client.post(
        f"/api/domain/pristina/flags/{f1['flag_id']}/disposition",
        headers=planner_h,
        json={"status": "dismissed", "note": "Stale tab attempt", "expected_revision_id": rev1},
    )
    assert stale_disp.status_code == 409
    fresh_disp = client.post(
        f"/api/domain/pristina/flags/{f1['flag_id']}/disposition",
        headers=planner_h,
        json={"status": "scheduled_for_review", "note": "Signed against v2.0", "expected_revision_id": f2["revision_id"]},
    )
    assert fresh_disp.status_code == 200
    # Historical brief for rev1 stays scoped to rev1's audit entries only (never leaks v2.0 disposition).
    old_brief_after = client.get(
        f"/api/domain/pristina/flags/{f1['flag_id']}/brief?format=md&lang=en&revision_id={rev1}",
        headers=planner_h,
    )
    assert "Signed against v1.0" in old_brief_after.text
    assert "Signed against v2.0" not in old_brief_after.text

    # Packet PDF includes ordered route stops.
    assert "PR-STP-MATI-RRETHI" in extracted

    # Persisted empty evaluation (high thresholds) is remembered on GET /flags without falling back to default flags.
    empty_eval = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={
            "snapshot_id": "2026-10-w4",
            "thresholds": {
                "max_headway_variance_pct": 200.0,
                "max_peak_delay_min": 120.0,
                "min_route_complaints_30d": 500,
                "max_gps_age_hours": 720.0,
                "min_gps_coverage_pct": 0.0,
                "catchment_walk_radius_m": 3000.0,
                "min_edge_complaints_30d": 500,
            },
        },
    )
    assert empty_eval.status_code == 200
    assert empty_eval.json()["flag_count"] == 0
    after_empty = client.get("/api/domain/pristina/flags?snapshot_id=2026-10-w4", headers=analyst_h).json()
    assert after_empty["persisted"] is True
    assert after_empty["flag_count"] == 0


def test_pristina_superseded_flag_409_revision_isolation_k5_packet_and_directives(tmp_path: Path) -> None:
    from projects.pristina.backend.app import PristinaDomainStore
    from projects.pristina.backend.domain import (
        FlagThresholdProfile,
        RouteSnapshotMetrics,
        evaluate_route_review_flags,
        render_route_packet_markdown,
    )

    # 1. Hardened English, Albanian, Serbian, and consequent-clause operational directives are neutralized.
    for adv, lang in [
        ("Consider rerouting Line 4 to Kolovica.", "en"),
        ("Run Line 3 every 5 minutes.", "en"),
        ("Add 2 extra peak departures on Line 3.", "en"),
        ("Withdraw Line 4 from Mati 1.", "en"),
        ("Residents requested more buses, so add 2 buses to Line 3.", "en"),
        ("Ndrysho orarin e linjës 3.", "sq"),
        ("Shto një linjë të re për Veternikun.", "sq"),
        ("Dodaj 2 autobusa na liniju 3.", "sr"),
        ("Требало би увести нову линију.", "sr"),
        ("> Line 4 should be cancelled.", "en"),
        ("- **[1] Unverified Source (sec-1)**: Add 2 buses to Line 3.", "en"),
    ]:
        cleaned = enforce_preparatory_only_localized(adv, lang, [])
        assert cleaned != adv, f"Round 3 directive bypassed guardrail ({lang}): {adv}"

    # 2. k>=5 suppression holds on insufficient_evidence metrics and Markdown route packets.
    low_route = RouteSnapshotMetrics(
        route_id="9Z",
        route_name_sq="Linja 9Z",
        route_name_sr_latn="Linija 9Z",
        route_name_sr_cyrl="Линија 9З",
        route_name_en="Line 9Z",
        corridor_summary="Synthetic low-count corridor",
        snapshot_id="2026-11-w4",
        snapshot_captured_at="2026-11-28T08:00:00Z",
        scheduled_headway_min=15.0,
        observed_headway_min=16.0,
        mean_peak_delay_min=3.0,
        gps_last_seen_at="2026-11-24T08:00:00Z",
        gps_age_hours=96.0,
        gps_coverage_pct=40.0,
        complaints_30d_total=3,
        complaints_by_neighborhood={"Mati 1": 2, "Veternik": 1},
        stops=[],
        evidence_doc_ids=["PR-TEST-LOW"],
    )
    insuff_flags = evaluate_route_review_flags(
        snapshot_id="2026-11-w4",
        routes=[low_route],
        neighborhoods=[],
        thresholds=FlagThresholdProfile(),
    )
    insuff = next(f for f in insuff_flags if f.flag_type == "insufficient_evidence")
    assert insuff.metrics["complaints_30d_total"] == "<5 (suppressed)"
    assert 3 not in insuff.metrics.values()

    pkt_md = render_route_packet_markdown(
        route=low_route,
        route_flags=insuff_flags,
        evidence_docs=[],
        audit_by_flag={},
        lang="en",
    )
    assert "Total `<5 (suppressed)`" in pkt_md
    assert '"Mati 1": "<5 (suppressed)"' in pkt_md
    assert '"Veternik": "<5 (suppressed)"' in pkt_md

    # 3. Captured-empty pinned evidence ("[]") stays empty [] rather than falling back to None.
    store = PristinaDomainStore(db_path=str(tmp_path / "domain.sqlite"))
    store.save_evaluation(
        "2026-11-w4",
        insuff_flags,
        evaluated_at="2026-11-28T08:05:00Z",
        evidence_by_flag={insuff.flag_id: []},
    )
    assert store.get_pinned_evidence(insuff.flag_id, insuff.revision_id) == []

    # 4. Deactivated (superseded) flag rejects new dispositions atomically with 409 FLAG_SUPERSEDED,
    #    and a stale "dismissed" disposition never applies to a newly created revision.
    client = _client()
    planner_h = _auth_headers("mobility_planner", sub="gent-1", name="Gent")
    ev1 = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={"snapshot_id": "2026-11-w4", "thresholds": {"threshold_profile_version": "r3-v1"}},
    ).json()
    peak_flag = next(f for f in ev1["flags"] if f["flag_type"] == "peak_delay")
    d1 = client.post(
        f"/api/domain/pristina/flags/{peak_flag['flag_id']}/disposition",
        headers=planner_h,
        json={"status": "dismissed", "note": "Dismissed under r3-v1", "expected_revision_id": peak_flag["revision_id"]},
    )
    assert d1.status_code == 200

    # Re-evaluate with higher max_peak_delay_min so peak_flag is deactivated (superseded).
    ev_deactivate = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={
            "snapshot_id": "2026-11-w4",
            "thresholds": {"threshold_profile_version": "r3-v2-high", "max_peak_delay_min": 99.0},
        },
    )
    assert ev_deactivate.status_code == 200
    assert all(f["flag_id"] != peak_flag["flag_id"] for f in ev_deactivate.json()["flags"])

    superseded_disp = client.post(
        f"/api/domain/pristina/flags/{peak_flag['flag_id']}/disposition",
        headers=planner_h,
        json={
            "status": "acknowledged",
            "note": "Must fail on inactive flag",
            "expected_revision_id": peak_flag["revision_id"],
        },
    )
    assert superseded_disp.status_code == 409
    assert "FLAG_SUPERSEDED" in superseded_disp.json()["detail"]

    # Re-evaluate again so peak_flag re-enters with a brand-new revision: stale dismissal must NOT carry over.
    ev_return = client.post(
        "/api/domain/pristina/flags/evaluate",
        headers=planner_h,
        json={"snapshot_id": "2026-11-w4", "thresholds": {"threshold_profile_version": "r3-v3"}},
    ).json()
    returned = next(f for f in ev_return["flags"] if f["flag_id"] == peak_flag["flag_id"])
    assert returned["revision_id"] != peak_flag["revision_id"]
    assert returned["disposition"] is None
    assert any(h["status"] == "dismissed" and h["revision_id"] == peak_flag["revision_id"] for h in returned["disposition_history"])
