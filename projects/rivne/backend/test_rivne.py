# SPDX-License-Identifier: Apache-2.0
"""Fast in-process decision-rule tests for Rivne Energy Advisory AI Assistant."""
from __future__ import annotations

import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from genie_overlay.auth import mint_dev_token
from pypdf import PdfReader

from projects.rivne.backend.app import build_app
from projects.rivne.backend.domain import (
    NOT_RECOVERED_LABEL,
    build_catalogue,
    compute_single_payback,
    diesel_litres_to_kwh,
    enforce_numeric_traceability,
    gas_m3_to_kwh,
    gcal_to_mwh,
    normalize_heating_season,
)


def _client() -> TestClient:
    return TestClient(build_app(db_path=":memory:", auth_mode="dev"))


def _advisor_headers(role: str = "energy_advisor", name: str = "Olena") -> dict[str, str]:
    tok = mint_dev_token(sub="olena-test", name=name, roles=[role], city_scope="rivne")
    return {"Authorization": f"Bearer {tok}"}


def test_dbn_homoglyph_and_superseded_edition_collision_invariant() -> None:
    """Cyrillic DBN V.2.6-31 and Latin-B homoglyph DBN B.2.6-31 resolve identically to :2021; :2016 emits superseded notice; ЦТП emits OPSEC scope notice."""
    client = _client()
    q_cyr = "Чи відповідає утеплення стін вимогам ДБН В.2.6-31?"
    q_homoglyph = "Чи відповідає утеплення стін вимогам DBN B.2.6-31?"
    q_old = "Чи відповідає утеплення стін вимогам ДБН В.2.6-31:2016?"

    r_cyr = client.post("/v1/chatqna", json={"messages": q_cyr, "language": "uk"})
    r_hom = client.post("/v1/chatqna", json={"messages": q_homoglyph, "language": "uk"})
    r_old = client.post("/v1/chatqna", json={"messages": q_old, "language": "uk"})

    assert r_cyr.status_code == 200
    assert r_hom.status_code == 200
    assert r_old.status_code == 200

    b_cyr = r_cyr.json()
    b_hom = r_hom.json()
    b_old = r_old.json()

    assert b_cyr["metadata"]["is_grounded"] is True
    assert b_hom["metadata"]["is_grounded"] is True
    assert [d["document_id"] for d in b_cyr["source_documents"]] == [
        d["document_id"] for d in b_hom["source_documents"]
    ]
    assert b_cyr["metadata"]["entity_resolution"]["matched_entities"][0]["canonical_id"] == "DBN-V.2.6-31:2021"
    assert b_hom["metadata"]["entity_resolution"]["matched_entities"][0]["canonical_id"] == "DBN-V.2.6-31:2021"
    assert "DBN V.2.6-31:2021" in b_cyr["text"]
    assert "DBN V.2.6-31:2021" in b_hom["text"]

    old_entities = b_old["metadata"]["entity_resolution"]["matched_entities"]
    assert any(
        e["canonical_id"] == "DBN-V.2.6-31:2016" and e.get("superseded_by") == "DBN V.2.6-31:2021"
        for e in old_entities
    )
    assert "DBN V.2.6-31:2021" in b_old["text"]

    r_ctp = client.post(
        "/v1/chatqna",
        json={"messages": "Чи можна модернізувати муніципальний ЦТП для нашого будинку?", "language": "uk"},
    )
    assert r_ctp.status_code == 200
    ctp_text = r_ctp.json()["text"]
    assert "ЦТП" in ctp_text and "OPSEC" in ctp_text


def test_deterministic_conversions_dual_payback_and_lifetime_cap() -> None:
    """Unit conversions, short-season normalization, low/mid/high ranges, dual payback, and lifetime cap hold deterministically."""
    assert gcal_to_mwh(1.0) == 1.163
    assert gas_m3_to_kwh(100.0) == 1055.0
    assert diesel_litres_to_kwh(100.0) == 280.0
    norm_val, factor = normalize_heating_season(150.0, observed_days=150)
    assert factor == 1.2
    assert norm_val == 180.0

    yrs, disp, exceeded = compute_single_payback(capex_uah=5_000_000, annual_savings_uah=100_000, lifetime_years=25)
    assert yrs is None
    assert disp == NOT_RECOVERED_LABEL
    assert exceeded is True

    stale_cat = build_catalogue(as_of="2027-06-01")
    assert stale_cat["stale_warning"] is True
    assert stale_cat["staleness_notice"] is not None

    fresh_cat = build_catalogue(as_of="2026-10-01")
    assert fresh_cat["stale_warning"] is False

    # Verify numeric traceability validator flags fabricated numbers and passes catalogue numbers.
    grounded_text = "Draft wall insulation costs 3300 UAH/m2 with 1.163 MWh per Gcal."
    assert "[Numeric traceability check" not in enforce_numeric_traceability(
        grounded_text, source_texts=[], catalogue=fresh_cat, scenario_runs=[]
    )
    fabricated_text = "Guaranteed cost is 999999 UAH and saves 87% energy in 2.3 years."
    checked = enforce_numeric_traceability(
        fabricated_text, source_texts=[], catalogue=fresh_cat, scenario_runs=[]
    )
    assert "[Numeric traceability check" in checked
    assert "87 %" in checked or "999999 UAH" in checked

    # End-to-end HOA scenario run produces low<=mid<=high ranges and dual payback perspectives.
    client = _client()
    created = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 9,
            "floor_area_m2": 4200,
            "heating_system": "district_heating",
            "annual_heating_gcal": 540,
        },
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}
    run = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()

    assert run["preliminary_not_an_energy_audit"] is True
    assert len(run["scenarios"]) == 3
    pkg_b = next(s for s in run["scenarios"] if s["scenario_id"] == "package_b_deep_retrofit")
    assert pkg_b["capex_uah"]["low"] < pkg_b["capex_uah"]["mid"] < pkg_b["capex_uah"]["high"]
    assert pkg_b["annual_energy_savings_kwh"]["low"] < pkg_b["annual_energy_savings_kwh"]["high"]
    # Gross subsidized owner payback exceeds 25y lifetime while municipal fiscal payback recovers within lifetime.
    assert pkg_b["owner_payback_years"]["display_high"] == NOT_RECOVERED_LABEL
    assert pkg_b["municipal_fiscal_payback_years"]["mid_years"] is not None
    assert pkg_b["municipal_fiscal_payback_years"]["mid_years"] < 25.0


def test_sme_industrial_process_audit_rejected_422_while_critical_load_backup_succeeds() -> None:
    """SME industrial process audits return HTTP 422 while premises critical-load kW backup sizing succeeds."""
    client = _client()
    rejected = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "sme_premises",
            "building_type": "bakery_premises",
            "floor_area_m2": 180,
            "construction_year": 1988,
            "floors": 1,
            "heating_system": "electric",
            "include_industrial_process_audit": True,
        },
    )
    assert rejected.status_code == 422
    assert "OUT_OF_SCOPE_SME_INDUSTRIAL_AUDIT" in rejected.json()["detail"]

    rejected_notes = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "sme_premises",
            "building_type": "bakery_premises",
            "floor_area_m2": 180,
            "process_audit_notes": "Need baking oven thermal process optimization for industrial line",
        },
    )
    assert rejected_notes.status_code == 422

    ok = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "sme_premises",
            "legal_form": "SME",
            "building_type": "bakery_premises",
            "construction_year": 1988,
            "floors": 1,
            "floor_area_m2": 180,
            "heating_system": "electric",
            "critical_load_kw": 12.0,
            "outage_hours_per_day": 6.0,
            "diesel_generator_litres_per_month": 420.0,
        },
    )
    assert ok.status_code == 200
    body = ok.json()
    pid = body["profile"]["profile_id"]
    h_cap = {"x-capability-token": body["capability_token"]}
    run = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()
    hybrid = next(s for s in run["scenarios"] if s["scenario_id"] == "sme_hybrid_pv_lfp_backup")
    assert hybrid["outage_autonomy_hours"]["low"] > 0
    assert hybrid["outage_autonomy_hours"]["high"] > hybrid["outage_autonomy_hours"]["low"]


def test_advisor_patch_preserves_user_reported_and_triggers_409_stale_report() -> None:
    """Advisor PATCH appends advisor_verified without overwriting user_reported and stale report returns 409."""
    client = _client()
    created = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 9,
            "floor_area_m2": 4200,
            "heating_system": "district_heating",
            "annual_heating_gcal": 540,
        },
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}

    # Unauthenticated read rejected with 401.
    assert client.get(f"/api/domain/rivne/profiles/{pid}").status_code == 401
    assert client.get(f"/api/domain/rivne/profiles/{pid}", headers=h_cap).status_code == 200

    run = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()
    run_id = run["run_id"]
    assert client.get(f"/api/domain/rivne/scenario-runs/{run_id}/report?format=json", headers=h_cap).status_code == 200

    # Advisor PATCH overlays advisor_verified without clobbering user_reported.
    patched = client.patch(
        f"/api/domain/rivne/profiles/{pid}",
        headers=_advisor_headers(),
        json={"updates": {"annual_heating_gcal": 560}, "note": "Verified from district heating utility bill"},
    )
    assert patched.status_code == 200
    p_body = patched.json()
    assert p_body["version"] == 2
    gcal_rec = p_body["fields"]["annual_heating_gcal"]
    assert gcal_rec["value"] == 560
    assert gcal_rec["advisor_verified_value"] == 560
    assert gcal_rec["user_reported_value"] == 540.0
    assert gcal_rec["provenance"] == "advisor_verified"

    # Stale scenario run report returns HTTP 409 unless ?allow_stale=true.
    stale_resp = client.get(f"/api/domain/rivne/scenario-runs/{run_id}/report?format=json", headers=h_cap)
    assert stale_resp.status_code == 409

    allowed_stale = client.get(
        f"/api/domain/rivne/scenario-runs/{run_id}/report?format=json&allow_stale=true",
        headers=h_cap,
    )
    assert allowed_stale.status_code == 200
    assert allowed_stale.json()["stale"] is True
    assert "STALE: PROFILE EDITED AFTER SCENARIO RUN" in allowed_stale.json()["stale_warning"]


def test_pdf_report_embeds_ukrainian_cyrillic_and_preliminary_disclaimer() -> None:
    """Generated PDF report begins with %PDF- and extracts readable Ukrainian Cyrillic text and disclaimer via pypdf."""
    client = _client()
    created = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 9,
            "floor_area_m2": 4200,
            "heating_system": "district_heating",
            "annual_heating_gcal": 540,
        },
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}
    run = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()

    pdf_resp = client.get(
        f"/api/domain/rivne/scenario-runs/{run['run_id']}/report?format=pdf&lang=uk",
        headers=h_cap,
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")

    reader = PdfReader(io.BytesIO(pdf_resp.content))
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Рівне" in extracted
    assert "Попередня орієнтовна оцінка" in extracted
    assert "Preliminary Indicative Estimate" in extracted
    assert "ДБН В.2.6-31:2021" in extracted
    # Confirm Ukrainian-specific letters (ї, є, і) survive TrueType glyph extraction cleanly.
    assert "ї" in extracted and "є" in extracted and "і" in extracted


def test_ru_locale_strictly_disabled_in_manifest_chat_and_report() -> None:
    """Russian locale ('ru') is excluded from Rivne manifest, refused in chat, and rejected with 400 on reports."""
    manifest_path = Path(__file__).resolve().parent.parent / "city.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert set(manifest["supported_languages"]) == {"uk", "en"}
    assert "ru" not in manifest["supported_languages"]

    client = _client()
    chat_ru = client.post("/v1/chatqna", json={"messages": "ДБН В.2.6-31", "language": "ru"})
    assert chat_ru.status_code == 200
    assert chat_ru.json()["metadata"]["translation_status"] == "refused"

    created = client.post(
        "/api/domain/rivne/profiles",
        json={"track": "residential_hoa", "floor_area_m2": 2000, "floors": 5},
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}
    run = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()

    bad_report_lang = client.get(
        f"/api/domain/rivne/scenario-runs/{run['run_id']}/report?format=pdf&lang=ru",
        headers=h_cap,
    )
    assert bad_report_lang.status_code == 400


def test_fable_r3_regressions_patch_validation_unit_bound_traceability_sme_grant_label_and_superseded_note() -> None:
    client = _client()
    created = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "sme_premises",
            "legal_form": "SME",
            "building_type": "bakery_premises",
            "construction_year": 1988,
            "floors": 1,
            "floor_area_m2": 180,
            "heating_system": "electric",
            "critical_load_kw": 12.0,
            "outage_hours_per_day": 6.0,
            "diesel_generator_litres_per_month": 420.0,
        },
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}

    # 3.1: Invalid PATCH payloads are rejected with 422 (never accepted into profile).
    for bad_updates in [
        {"floor_area_m2": -5400},
        {"floor_area_m2": "abc"},
        {"floor_area_m2": 1e12},
        {"floors": 0},
        {"heating_system": "nuclear"},
        {"unknown_field": 123},
    ]:
        resp = client.patch(f"/api/domain/rivne/profiles/{pid}", headers=h_cap, json={"updates": bad_updates})
        assert resp.status_code == 422, f"Expected 422 for {bad_updates}, got {resp.status_code}"

    # 3.3: When include_grant_cofinancing=false, SME basis labels do NOT claim "15% support".
    no_grant_run = client.post(
        f"/api/domain/rivne/profiles/{pid}/scenarios",
        headers=h_cap,
        json={"include_grant_cofinancing": False},
    ).json()
    for sc in no_grant_run["scenarios"]:
        assert sc["indicative_grant_share"] == 0.0
        assert "15%" not in sc["owner_payback_after_grant_years"]["basis"]
        assert "no grant" in sc["owner_payback_after_grant_years"]["basis"].lower()

    # 3.4: Owner edit after advisor verification clears/supersedes the advisor note in exported reports.
    adv_patch = client.patch(
        f"/api/domain/rivne/profiles/{pid}",
        headers=_advisor_headers(),
        json={"updates": {"floor_area_m2": 200.0}, "note": "checked cadastral blueprint"},
    )
    assert adv_patch.status_code == 200
    owner_patch = client.patch(
        f"/api/domain/rivne/profiles/{pid}",
        headers=h_cap,
        json={"updates": {"floor_area_m2": 240.0}},
    )
    assert owner_patch.status_code == 200
    area_rec = owner_patch.json()["fields"]["floor_area_m2"]
    assert area_rec["provenance"] == "user_reported"
    assert area_rec["advisor_verification_superseded"] is True
    assert area_rec["advisor_note"] is None

    run_after = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()
    md_report = client.get(
        f"/api/domain/rivne/scenario-runs/{run_after['run_id']}/report?format=md",
        headers=h_cap,
    ).text
    assert "checked cadastral blueprint" not in md_report
    assert "Superseded by owner edit" in md_report

    # 3.2: Unit-bound numeric traceability catches fabricated numbers, cross-unit tricks, prefix UAH, commas, and word numbers.
    fresh_cat = build_catalogue(as_of="2026-10-01")
    for fabricated in [
        "This retrofit pays back in 10 years and cuts heating by 40 %.",
        "Total cost is 4200 UAH and saves 3850 kWh every winter.",
        "Cost is UAH 9,999,999 with payback in seven years and 85 percent reduction.",
        "Окупність становить 3,7 років.",
    ]:
        checked = enforce_numeric_traceability(
            fabricated, source_texts=[], catalogue=fresh_cat, scenario_runs=[]
        )
        assert "[Numeric traceability check" in checked, f"Fabricated figure escaped validator: {fabricated}"
    assert "3,7 років" in enforce_numeric_traceability(
        "Окупність становить 3,7 років.", source_texts=[], catalogue=fresh_cat, scenario_runs=[]
    )

    # Sol audit regressions: sign-flipped -4200 UAH rejected when only +4200 UAH is allowed, and UAH/kWh != UAH/m2.
    neg_checked = enforce_numeric_traceability(
        "Expected savings are -4200 UAH per year.",
        source_texts=["Documented rebate is 4200 UAH."],
        catalogue=fresh_cat,
        scenario_runs=[],
    )
    assert "[Numeric traceability check" in neg_checked
    wrong_denom = enforce_numeric_traceability(
        "Electricity tariff is 1913 UAH/kWh and insulation costs 4.32 UAH/m².",
        source_texts=[],
        catalogue=fresh_cat,
        scenario_runs=[],
    )
    assert "[Numeric traceability check" in wrong_denom
    assert "1913 UAH/kWh" in wrong_denom
    assert "4.32 UAH/m²" in wrong_denom

    # Council R1: language="auto" with Russian query explicitly refuses instead of falling back silently.
    ru_auto = client.post("/v1/chatqna", json={"messages": "Какова стоимость утепления стен и объёмы?", "language": "auto", "stream": False})
    assert ru_auto.status_code == 200
    assert ru_auto.json()["metadata"]["translation_status"] == "refused"
    assert ru_auto.json()["metadata"]["is_grounded"] is False


def test_itp_omission_xml_safe_uk_pdf_json_address_redaction_cas_409_and_intake_parser() -> None:
    client = _client()

    # 1. Free-text Ukrainian intake extracts structured fields deterministically.
    intake = client.post(
        "/api/domain/rivne/profiles/parse-intake",
        json={"text": "9-поверховий панельний будинок ОСББ 1978 року, 4200 м2, централізоване опалення, 540 Гкал, є ІТП"},
    )
    assert intake.status_code == 200
    parsed = intake.json()["parsed_fields"]
    assert parsed["legal_form"] == "OSBB"
    assert parsed["floors"] == 9
    assert parsed["floor_area_m2"] == 4200.0
    assert parsed["annual_heating_gcal"] == 540.0
    assert parsed["has_building_itp"] is True

    # 2. Building that already has ITP (plus XML-hostile `&` / `<` chars and optional_address).
    created = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "district": "Басів Кут & Північний <Сектор 1>",
            "optional_address": "вул. Соборна 99 (PRIVATE)",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 9,
            "floor_area_m2": 4200,
            "heating_system": "district_heating",
            "has_building_itp": True,
            "annual_heating_gcal": 540,
            "comfort_concerns": ["<17C in corner rooms & stairwell draft"],
        },
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}

    # Compare-and-set PATCH rejects wrong expected_version with 409.
    conflict = client.patch(
        f"/api/domain/rivne/profiles/{pid}",
        headers=h_cap,
        json={"updates": {"floors": 9}, "expected_version": 99},
    )
    assert conflict.status_code == 409
    assert "VERSION_CONFLICT" in conflict.json()["detail"]

    run_default = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()
    assert run_default["baseline_summary"]["needs_building_itp"] is False
    for sc in run_default["scenarios"]:
        assert "itp_weather_compensation" not in sc["measures"]
        assert sc["source_refs"]

    # Grant sensitivity override (70%) changes net capex and inputs_hash deterministically.
    run_70 = client.post(
        f"/api/domain/rivne/profiles/{pid}/scenarios",
        headers=h_cap,
        json={"grant_share_override": 0.70},
    ).json()
    assert run_70["inputs_hash"] != run_default["inputs_hash"]
    pkg_b_70 = next(s for s in run_70["scenarios"] if s["scenario_id"] == "package_b_deep_retrofit")
    assert pkg_b_70["indicative_grant_share"] == 0.7

    # JSON report MUST strip optional_address just like PDF and MD.
    json_rep = client.get(
        f"/api/domain/rivne/scenario-runs/{run_default['run_id']}/report?format=json",
        headers=h_cap,
    )
    assert json_rep.status_code == 200
    assert "optional_address" not in json_rep.json()["profile_snapshot"]["fields"]
    assert "Соборна 99" not in json_rep.text

    # PDF with `&` and `<` renders without HTTP 500 and localizes Ukrainian next steps.
    pdf_resp = client.get(
        f"/api/domain/rivne/scenario-runs/{run_default['run_id']}/report?format=pdf&lang=uk",
        headers=h_cap,
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")
    extracted = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_resp.content)).pages)
    assert "Принесіть цей попередній звіт" in extracted
    assert "Соборна 99" not in extracted


def test_rivne_consistent_heat_balance_advisor_address_redaction_intake_validation_and_profile_chat_evidence() -> None:
    app = build_app(auth_mode="dev")
    client = TestClient(app)

    # 1. Free-text intake parser handles thousands commas, rejects invalid 0 floors, and aligns <select> building_type.
    parsed = client.post(
        "/api/domain/rivne/profiles/parse-intake",
        json={"text": "Дитячий садок, 3,600 m2, 0 поверхів, 1982, центральне опалення, 320 Гкал"},
    ).json()
    assert parsed["parsed_fields"]["building_type"] == "kindergarten"
    assert parsed["parsed_fields"]["floor_area_m2"] == 3600.0
    assert "floors" not in parsed["parsed_fields"]
    assert "floors" in parsed["rejected_fields"]

    # 2. Low-consumption building NEVER produces post_kwh_m2 > pre_kwh_m2 and emits data_quality_warnings.
    low_prof = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "residential_hoa",
            "legal_form": "OSBB",
            "optional_address": "вул. Секретна 12",
            "building_type": "panel_multi_apartment",
            "construction_year": 1978,
            "floors": 5,
            "floor_area_m2": 3600,
            "heating_system": "district_heating",
            "has_building_itp": False,
            "annual_heating_gcal": 27.2,  # ~8.8 kWh/m2*yr
        },
    ).json()
    pid = low_prof["profile"]["profile_id"]
    h_cap = {"x-capability-token": low_prof["capability_token"]}
    run = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={}).json()
    assert run["data_quality_warnings"]
    for sc in run["scenarios"]:
        hb = sc.get("heat_balance_breakdown")
        if hb:
            assert hb["specific_heat_after_kwh_m2"] <= hb["specific_heat_before_kwh_m2"]

    # 3. Advisor GET /profiles/{id} strips optional_address (matching list redaction and Risk R6).
    adv_tok = mint_dev_token(sub="adv-olena", name="Olena", roles=["energy_advisor"], city_scope="rivne")
    adv_get = client.get(f"/api/domain/rivne/profiles/{pid}", headers={"Authorization": f"Bearer {adv_tok}"})
    assert adv_get.status_code == 200
    assert "optional_address" not in adv_get.json()["fields"]
    assert "Секретна" not in adv_get.text

    # 4. Authorized profile-scoped chat injects redacted scenario evidence chunk for THAT profile only.
    chat_res = client.post(
        "/v1/chatqna",
        headers=h_cap,
        json={
            "messages": "What is my Package A CapEx and payback?",
            "language": "en",
            "context": {"profile_id": pid},
        },
    )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert any(d["document_id"] == f"profile-run:{run['run_id']}" for d in body["source_documents"])
    assert "Секретна" not in body["text"]

    # 5. Scaled Ukrainian/English currency & fraction duration expressions are caught by numeric traceability.
    from projects.rivne.backend.domain import validate_numeric_traceability

    ok_mln, unv_mln = validate_numeric_traceability("Вартість 1,25 млн грн та 1.25 million hryvnias за half a decade.", {})
    assert ok_mln is False
    assert len(unv_mln) == 3


def test_rivne_address_stripping_profile_chat_source_resolver_traceability_variants_and_honest_dbn_copy() -> None:
    from projects.rivne.backend.domain import validate_numeric_traceability

    app = build_app(auth_mode="dev")
    client = TestClient(app)

    # 1. Free-text intake handles 'без ЦТП' negation and does not misread '12 кв. м' as 12 apartments.
    neg_intake = client.post(
        "/api/domain/rivne/profiles/parse-intake",
        json={"text": "Офіс 12 кв. м, без ЦТП, індивідуальний газовий котел"},
    ).json()["parsed_fields"]
    assert neg_intake["floor_area_m2"] == 12.0
    assert "apartments_count" not in neg_intake
    assert neg_intake["connected_to_municipal_ctp"] is False
    assert neg_intake["heating_system"] == "individual_gas"

    # 2. optional_address is stripped from advisor PATCH, POST /scenarios, and GET /scenario-runs; high intensity warns; no false "full DBN compliance".
    created = client.post(
        "/api/domain/rivne/profiles",
        json={
            "track": "municipal_building",
            "legal_form": "municipal",
            "optional_address": "вул. Таємна 77",
            "building_type": "kindergarten",
            "construction_year": 1978,
            "floors": 2,
            "floor_area_m2": 1000,
            "heating_system": "district_heating",
            "annual_heating_gcal": 600,  # ~697.8 kWh/m2*yr -> high-intensity warning
        },
    ).json()
    pid = created["profile"]["profile_id"]
    h_cap = {"x-capability-token": created["capability_token"]}
    adv_hdrs = _advisor_headers()

    adv_patch = client.patch(
        f"/api/domain/rivne/profiles/{pid}",
        headers=adv_hdrs,
        json={"updates": {"floors": 2}, "note": "Verified storeys"},
    )
    assert adv_patch.status_code == 200
    assert "optional_address" not in adv_patch.json()["fields"]
    assert "Таємна" not in adv_patch.text

    run_resp = client.post(f"/api/domain/rivne/profiles/{pid}/scenarios", headers=h_cap, json={})
    assert run_resp.status_code == 200
    assert "Таємна" not in run_resp.text
    run = run_resp.json()
    assert any("> 600 kWh/m2*yr" in w for w in run["data_quality_warnings"])
    pkg_b = next(s for s in run["scenarios"] if s["scenario_id"] == "package_b_deep_retrofit")
    assert "full dbn v.2.6-31:2021 envelope compliance" not in pkg_b["legal_form_eligibility_note"].lower()
    assert "повна відповідність дбн" not in pkg_b["legal_form_eligibility_note_uk"].lower()

    runs_list = client.get(f"/api/domain/rivne/profiles/{pid}/scenario-runs", headers=h_cap)
    assert runs_list.status_code == 200
    assert "Таємна" not in runs_list.text

    # 3. Profile-scoped chat does NOT self-flag its own specific_heat_intensity_kwh_m2_yr, and source chip resolves 200 (404 unauth).
    chat = client.post(
        "/v1/chatqna",
        headers=h_cap,
        json={"messages": "What is my baseline heating and Package B CapEx?", "language": "en", "context": {"profile_id": pid}},
    ).json()
    assert "[Numeric traceability check:" not in chat["text"]
    doc_id = f"profile-run:{run['run_id']}"
    assert client.get(f"/v1/documents/{doc_id}/source").status_code == 404
    src_ok = client.get(f"/v1/documents/{doc_id}/source", headers=h_cap)
    assert src_ok.status_code == 200
    assert src_ok.json()["document_id"] == doc_id

    # 4. Extended numeric traceability catches NBSP thousands, млрд, 12k, тисячі, року, €, $, півтора мільйона,
    #    and keeps energy intensity (kWh/m2*yr) strictly separate from total energy (kWh).
    for sample in [
        "Кошторис 1\u00a0200\u00a0000 грн.",
        "Бюджет 2 млрд грн.",
        "Економія 12k kWh.",
        "Сума 5 тисячі грн за 4 року.",
        "Grant cap is €500 or $1000.",
        "Вартість півтора мільйона грн.",
    ]:
        ok, unv = validate_numeric_traceability(sample, {})
        assert ok is False and len(unv) >= 1, f"Missed fabricated quantity in: {sample}"
    ok_int, unv_int = validate_numeric_traceability("Intensity is 149.5 kWh/m2*yr.", {"kwh_m2_yr": {149.5}})
    assert ok_int is True and unv_int == []
    ok_cross, unv_cross = validate_numeric_traceability("Total savings are 149.5 kWh.", {"kwh_m2_yr": {149.5}})
    assert ok_cross is False and len(unv_cross) == 1



def test_district_with_street_level_detail_is_rejected_with_422_and_never_stored() -> None:
    client = _client()
    base = {"track": "residential_hoa", "legal_form": "OSBB", "heating_system": "district_heating"}
    for district in ["вул. Соборна 12", "Soborna St 12", "буд. 5, кв. 17", "Pivnichnyi 12/4", "50.6199, 26.2516"]:
        resp = client.post("/api/domain/rivne/profiles", json={**base, "district": district})
        assert resp.status_code == 422, district
        assert resp.json()["detail"].startswith("STREET_PII_REJECTED")
    stored = client.get("/api/domain/rivne/advisor/profiles", headers=_advisor_headers()).json()["profiles"]
    assert all(p["is_synthetic_demo"] for p in stored)

    created = client.post("/api/domain/rivne/profiles", json={**base, "district": "Північний"})
    assert created.status_code == 200
    pid = created.json()["profile"]["profile_id"]
    patch = client.patch(
        f"/api/domain/rivne/profiles/{pid}",
        headers={"x-capability-token": created.json()["capability_token"]},
        json={"updates": {"district": "вулиця Київська 7"}},
    )
    assert patch.status_code == 422
    assert patch.json()["detail"].startswith("STREET_PII_REJECTED")
