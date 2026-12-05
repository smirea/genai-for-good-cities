# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import nbformat
import openpyxl
import pytest
from zindi_assessment import (
    BudgetExceededError,
    CSVSchemaError,
    GenerationGateway,
    ModelPolicyError,
    RawModelOutput,
    TrainTestLeakageError,
    aggregate_domain_scores,
    count_points_within_metric_buffer,
    inspect_cityjson_building,
    parse_sample_submission_template,
    run_zindi_pipeline,
    score_element,
    score_question,
    select_metric_epsg_for_wgs84,
    strip_thinking_blocks,
    validate_submission_markdown,
)
from zindi_assessment.pipeline import QuestionRow, assert_inference_only, load_questions_csv, load_source_manifest


def test_gateway_rejects_over_3b_models_and_enforces_15_call_and_12k_token_limits() -> None:
    with pytest.raises(ModelPolicyError):
        GenerationGateway("Qwen/Qwen2.5-3B-Instruct")

    gw_calls = GenerationGateway("Qwen/Qwen3-1.7B", max_calls=2, max_generated_tokens=12_000)

    def ok_invoker(_prompt: str, _max_tok: int, _seed: int) -> RawModelOutput:
        return RawModelOutput(text="ok", generated_token_count=10, thinking_token_count=5)

    gw_calls.generate(question_id="Q1", prompt="a", max_new_tokens=50, invoke_fn=ok_invoker)
    gw_calls.generate(question_id="Q1", prompt="b", max_new_tokens=50, invoke_fn=ok_invoker)
    assert gw_calls.ledger("Q1").tokens_generated == 30
    with pytest.raises(BudgetExceededError):
        gw_calls.generate(question_id="Q1", prompt="c", max_new_tokens=50, invoke_fn=ok_invoker)

    # Unknown token usage must conservatively charge the entire pre-inference reservation.
    gw_tok = GenerationGateway("ibm-granite/granite-3.3-2b-instruct", max_calls=15, max_generated_tokens=100)

    def unknown_usage(_prompt: str, _max_tok: int, _seed: int) -> RawModelOutput:
        return RawModelOutput(text="answer", generated_token_count=None)

    gw_tok.generate(question_id="Q2", prompt="a", max_new_tokens=100, invoke_fn=unknown_usage)
    assert gw_tok.remaining_tokens("Q2") == 0
    with pytest.raises(BudgetExceededError):
        gw_tok.generate(question_id="Q2", prompt="b", max_new_tokens=10, invoke_fn=unknown_usage)


def test_train_test_separation_blocks_training_on_test_rows() -> None:
    row = QuestionRow(question_id="T1", domain="transport", question="q", context="c", source_ids=[], split="test")
    assert_inference_only(row, mode="inference")
    with pytest.raises(TrainTestLeakageError):
        assert_inference_only(row, mode="train")


def test_zindi_rubric_gives_zero_evidence_credit_when_correctness_is_zero() -> None:
    assert score_element(0.0, 1.0) == 0.0
    assert score_element(1.0, 0.0) == 0.8
    assert score_element(1.0, 1.0) == 1.0
    assert score_element(0.5, 1.0) == 0.5
    q = score_question([(1.0, 1.0), (0.5, 0.5)])
    assert q == 0.725
    agg = aggregate_domain_scores([("transport", 1.0), ("buildings", 0.5), ("greenery", 0.5)])
    assert agg["overall"] == round((1.0 + 0.5 + 0.5) / 3.0, 6)


def _create_synthetic_case_pack(root: Path) -> tuple[Path, Path, Path]:
    sources = root / "sources"
    sources.mkdir(parents=True, exist_ok=True)

    # 1. Transport stop_times CSV (inclusive 07:00-09:00 window)
    with (sources / "stop_times.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["route_id", "stop_id", "service_id", "departure_time"])
        for t in ["06:45", "07:00", "07:15", "07:30", "08:00", "09:00", "09:15"]:
            w.writerow(["R4", "S10", "WEEKDAY", t])

    # 2. Transport stops GeoJSON (WGS84 -> metric buffer test)
    (sources / "stops.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {"type": "Feature", "id": "STOP_A", "properties": {}, "geometry": {"type": "Point", "coordinates": [21.1650, 42.6620]}},
                    {"type": "Feature", "id": "STOP_B", "properties": {}, "geometry": {"type": "Point", "coordinates": [21.1680, 42.6620]}},
                    {"type": "Feature", "id": "STOP_FAR", "properties": {}, "geometry": {"type": "Point", "coordinates": [21.2500, 42.7000]}},
                ],
            }
        ),
        encoding="utf-8",
    )

    # 3. Ridership coverage JSON (tests abstention on missing year 2026)
    (sources / "ridership.json").write_text(
        json.dumps({"years_covered": [2022, 2023, 2024], "annual_boardings": {"2024": 12400000}}),
        encoding="utf-8",
    )

    # 4. 3D BAG-style CityJSON in EPSG:28992 (10m x 20m = 200 m2 footprint, height 12.5m)
    (sources / "3dbag_sample.json").write_text(
        json.dumps(
            {
                "type": "CityJSON",
                "version": "1.1",
                "metadata": {"referenceSystem": "EPSG:28992"},
                "transform": {"scale": [0.01, 0.01, 0.01], "translate": [121000.0, 487000.0, 0.0]},
                "vertices": [
                    [0, 0, 0],
                    [1000, 0, 0],
                    [1000, 2000, 0],
                    [0, 2000, 0],
                    [0, 0, 1250],
                    [1000, 0, 1250],
                    [1000, 2000, 1250],
                    [0, 2000, 1250],
                ],
                "CityObjects": {
                    "NL.IMBAG.Pand.0363100012061164": {
                        "type": "Building",
                        "attributes": {"b3_h_maaiveld": 0.0, "b3_h_dak_max": 12.5},
                        "geometry": [
                            {
                                "type": "MultiSurface",
                                "lod": "2.2",
                                "boundaries": [[[0, 1, 2, 3]], [[4, 5, 6, 7]]],
                            }
                        ],
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    # 5. Buildings gas savings XLSX (m3 -> kWh + VAT payback)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Measures"
    ws.append(["measure_id", "gas_m3_saved", "tariff_eur_per_kwh_ex_vat", "capex_eur"])
    ws.append(["WALL_INS", 2000, 0.10, 12660])
    wb.save(sources / "energy_calc.xlsx")
    wb.close()

    # 6. Greenery trees CSV (circumference -> DBH C/pi + Tilia genus filter)
    with (sources / "trees.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tree_id", "species", "circumference_cm"])
        w.writerow(["T1", "Tilia cordata", "100.5"])  # DBH ~ 31.99 cm -> match
        w.writerow(["T2", "Tilia tomentosa", "80.0"])  # DBH ~ 25.46 cm -> below 30
        w.writerow(["T3", "Platanus x acerifolia", "140.0"])  # wrong genus

    # 7. Greenery conflicting snapshots JSON (m2 -> ha)
    (sources / "green_snapshots.json").write_text(
        json.dumps(
            {
                "snapshots": {
                    "2024-06": {"district_green_area_m2": 185000},
                    "2025-06": {"district_green_area_m2": 172500},
                }
            }
        ),
        encoding="utf-8",
    )

    manifest_csv = root / "SourceManifest.csv"
    with manifest_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["source_id", "filename", "licence"])
        for sid, fname in [
            ("SRC_STOPS_CSV", "stop_times.csv"),
            ("SRC_STOPS_GEO", "stops.geojson"),
            ("SRC_RIDER", "ridership.json"),
            ("SRC_3DBAG", "3dbag_sample.json"),
            ("SRC_ENERGY", "energy_calc.xlsx"),
            ("SRC_TREES", "trees.csv"),
            ("SRC_GREEN", "green_snapshots.json"),
        ]:
            w.writerow([sid, fname, "CC-BY-4.0"])

    test_csv = root / "Test.csv"
    with test_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ID", "domain", "question", "context", "source_ids"])
        w.writerow(["Q_TR_1", "transport", "What is the mean weekday headway for route R4 at stop S10 from 07:00 to 09:00?", "Window is inclusive of 09:00.", "SRC_STOPS_CSV"])
        w.writerow(["Q_TR_2", "transport", "How many stops are within 400 m of the target polygon?", "polygon=[[21.164,42.661],[21.166,42.661],[21.166,42.663],[21.164,42.663],[21.164,42.661]]", "SRC_STOPS_GEO"])
        w.writerow(["Q_TR_3", "transport", "What was annual bus ridership in 2026?", "Abstain if year is not covered.", "SRC_RIDER"])
        w.writerow(["Q_EN_1", "buildings", "What are the height and footprint area of building NL.IMBAG.Pand.0363100012061164?", "Use EPSG:28992 metric CRS.", "SRC_3DBAG"])
        w.writerow(["Q_EN_2", "buildings", "Convert gas m3 savings to kWh and compute simple payback.", "calorific_kwh_per_m3=10.55; vat_rate=0.20", "SRC_ENERGY"])
        w.writerow(["Q_GR_1", "greenery", "How many Tilia trees have DBH >= 30 cm?", "Source gives circumference; DBH=C/pi.", "SRC_TREES"])
        w.writerow(["Q_GR_2", "greenery", "What is the district green area in hectares under the active inventory?", "snapshot=2025-06", "SRC_GREEN"])

    return test_csv, manifest_csv, sources


def test_end_to_end_synthetic_multi_domain_case_pack_and_standalone_notebook() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        test_csv, manifest_csv, sources = _create_synthetic_case_pack(root)
        out_md = root / "Submission.md"
        gw = GenerationGateway("Qwen/Qwen3-1.7B", seed=42)

        report = run_zindi_pipeline(
            questions_csv=test_csv,
            manifest_csv=manifest_csv,
            sources_dir=sources,
            output_md=out_md,
            gateway=gw,
            split="test",
        )
        assert report["questions_answered"] == 7
        assert report["offline_smoke_redirect"] is True
        smoke_md = Path(report["output_path"])
        assert smoke_md.name == "Submission.offline_smoke.md"
        assert not out_md.exists()
        assert report["budget_summary"]["max_calls_observed"] <= 15
        assert report["budget_summary"]["max_tokens_observed"] <= 12_000

        md = smoke_md.read_text(encoding="utf-8")
        assert validate_submission_markdown(md, ["Q_TR_1", "Q_TR_2", "Q_TR_3", "Q_EN_1", "Q_EN_2", "Q_GR_1", "Q_GR_2"]) == []
        assert "30.0 minutes" in md  # 07:00, 07:15, 07:30, 08:00, 09:00 -> gaps [15,15,30,60] -> mean 30.0
        assert "2 stops lie within 400 m" in md
        assert "Insufficient evidence" in md
        assert "height of 12.5 m" in md and "200.0 m²" in md
        assert "21100.0 kWh" in md and "5.0 years" in md
        assert "1 Tilia-genus trees" in md
        assert "17.2500 ha" in md

        # Execute the compiled zero-custom-packages notebook from an EMPTY directory.
        nb_path = Path(__file__).resolve().parents[1] / "notebooks" / "ZindiSubmission.ipynb"
        assert nb_path.exists(), "Run build_notebook.py first"
        nb = nbformat.read(str(nb_path), as_version=4)
        code = "\n\n".join(c.source for c in nb.cells if c.cell_type == "code")
        assert "zindi_assessment" not in code
        assert "genie_overlay" not in code

        empty_run_dir = root / "empty_kernel_cwd"
        empty_run_dir.mkdir()
        script_file = empty_run_dir / "run_nb.py"
        script_file.write_text(code, encoding="utf-8")
        out_nb_md = empty_run_dir / "nb_submission.md"
        proc = subprocess.run(
            [sys.executable, str(script_file)],
            cwd=str(empty_run_dir),
            env={
                "PATH": "",
                "ZINDI_DATA_DIR": str(root),
                "ZINDI_OUTPUT_MD": str(out_nb_md),
                "ZINDI_USE_LIVE_MODEL": "0",
            },
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"Notebook failed in empty cwd:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        assert out_nb_md.exists()
        assert validate_submission_markdown(
            out_nb_md.read_text(encoding="utf-8"),
            ["Q_TR_1", "Q_TR_2", "Q_TR_3", "Q_EN_1", "Q_EN_2", "Q_GR_1", "Q_GR_2"],
        ) == []
        # Verify compiled notebook explicitly passes enable_thinking to apply_chat_template (Fable 5.2).
        assert "enable_thinking=enable_thinking" in code
        assert "strip_thinking_blocks" in code


def test_general_pdf_and_text_excerpts_reach_model_and_strip_think_blocks() -> None:
    """Regression for Fable 5.1 & 5.2: general PDF/text questions pass SOURCE_EXCERPTS and strip <think>."""
    from reportlab.pdfgen import canvas as rl_canvas

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sources = root / "sources"
        sources.mkdir()
        (sources / "policy.txt").write_text("Monthly municipal pass fee is 38 EUR for adults.", encoding="utf-8")

        pdf_path = sources / "grant_rules.pdf"
        c = rl_canvas.Canvas(str(pdf_path))
        c.drawString(72, 720, "District subsidy cap is 450 EUR per household under Scheme B.")
        c.save()

        manifest = root / "SourceManifest.csv"
        with manifest.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["source_id", "filename"])
            w.writerow(["SRC_TXT", "policy.txt"])
            w.writerow(["SRC_PDF", "grant_rules.pdf"])

        qcsv = root / "Test.csv"
        with qcsv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "domain", "question", "context", "source_ids"])
            w.writerow(["Q_TXT", "transport", "What is the monthly municipal pass fee?", "", "SRC_TXT"])
            w.writerow(["Q_PDF", "buildings", "What is the district subsidy cap per household?", "", "SRC_PDF"])

        captured_prompts: dict[str, str] = {}

        def spy_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (max_new_tokens, seed)
            if "Q_TXT" in prompt:
                captured_prompts["Q_TXT"] = prompt
                return RawModelOutput(
                    text="<think>Checking fee in excerpt: 38 EUR.</think>The monthly municipal pass fee is 38 EUR.",
                    generated_token_count=12,
                    thinking_token_count=8,
                )
            captured_prompts["Q_PDF"] = prompt
            return RawModelOutput(
                text="<think>Reading PDF page 1...</think>The district subsidy cap is 450 EUR per household.",
                generated_token_count=14,
                thinking_token_count=6,
            )

        out_md = root / "Submission.md"
        gw = GenerationGateway("Qwen/Qwen3-1.7B", seed=42)
        run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=gw,
            model_invoke_fn=spy_invoker,
        )

        assert "SOURCE_EXCERPTS:" in captured_prompts["Q_TXT"]
        assert "38 EUR" in captured_prompts["Q_TXT"]
        assert "TOOL_RESULT: Insufficient evidence" not in captured_prompts["Q_TXT"]
        assert "SOURCE_EXCERPTS:" in captured_prompts["Q_PDF"]
        assert "450 EUR per household" in captured_prompts["Q_PDF"]

        md = out_md.read_text(encoding="utf-8")
        assert "<think>" not in md
        assert "38 EUR" in md
        assert "450 EUR per household" in md
        assert "page 1" in md

        # Sol audit regression: long boilerplate page 1 (>4000 chars) must NOT drop answer on page 2 or mis-cite pages.
        mp_pdf = sources / "long_tariff.pdf"
        c2 = rl_canvas.Canvas(str(mp_pdf))
        y = 780
        for line_i in range(65):
            c2.drawString(40, y, f"Boilerplate municipal governance preamble clause {line_i:02d} " + ("alpha beta gamma " * 4))
            y -= 11
            if y < 60:
                break
        c2.showPage()
        c2.drawString(72, 720, "Municipal ferry commuter pass fee is 24 EUR per month.")
        c2.save()

        mp_manifest = root / "mp_manifest.csv"
        mp_manifest.write_text("source_id,filename\nSRC_FERRY,long_tariff.pdf\n", encoding="utf-8")
        mp_qcsv = root / "mp_test.csv"
        mp_qcsv.write_text(
            "ID,domain,question,context,source_ids\nQ_FERRY,transport,What is the municipal ferry commuter pass fee?,,SRC_FERRY\n",
            encoding="utf-8",
        )
        ferry_prompts: list[str] = []

        def ferry_spy(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (max_new_tokens, seed)
            ferry_prompts.append(prompt)
            return RawModelOutput(text="The municipal ferry commuter pass fee is 24 EUR per month.", generated_token_count=12)

        mp_out = root / "mp_submission.md"
        run_zindi_pipeline(
            questions_csv=mp_qcsv,
            manifest_csv=mp_manifest,
            sources_dir=sources,
            output_md=mp_out,
            gateway=GenerationGateway("Qwen/Qwen3-1.7B", seed=42),
            model_invoke_fn=ferry_spy,
        )
        assert "24 EUR per month" in ferry_prompts[0]
        assert "[Page 2]" in ferry_prompts[0]
        mp_md = mp_out.read_text(encoding="utf-8")
        assert "page 2" in mp_md or "pages 1-2" in mp_md
        if "[Page 1]" not in ferry_prompts[0]:
            assert "pages 1-2" not in mp_md and "page 2" in mp_md

        clean, thought = strip_thinking_blocks("<think>unclosed reasoning")
        assert clean == "" and thought == "unclosed reasoning"


def test_csv_header_validation_and_sample_submission_template() -> None:
    """Regression for Fable 5.3: bad CSV headers fail fast and SampleSubmission.md governs output structure."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        bad_id_csv = root / "bad_id.csv"
        bad_id_csv.write_text("Id,domain,question,context,source_ids\nQ1,transport,Hi,,SRC1\n", encoding="utf-8")
        with pytest.raises(CSVSchemaError, match="ID/question_id"):
            load_questions_csv(bad_id_csv, split="test")

        bad_src_csv = root / "bad_src.csv"
        bad_src_csv.write_text("ID,domain,question,context,SourceIDs\nQ1,transport,Hi,,SRC1\n", encoding="utf-8")
        with pytest.raises(CSVSchemaError, match="source_ids/sources"):
            load_questions_csv(bad_src_csv, split="test")

        bad_manifest = root / "bad_manifest.csv"
        bad_manifest.write_text("src,path_name\nS1,a.txt\n", encoding="utf-8")
        with pytest.raises(CSVSchemaError, match="source_id/ID"):
            load_source_manifest(bad_manifest)

        # SampleSubmission.md template controls order & headings.
        sources = root / "sources"
        sources.mkdir()
        (sources / "a.txt").write_text("Alpha fact 10 m", encoding="utf-8")
        manifest = root / "SourceManifest.csv"
        manifest.write_text("source_id,filename\nS1,a.txt\n", encoding="utf-8")
        qcsv = root / "Test.csv"
        qcsv.write_text(
            "ID,domain,question,context,source_ids\nQ_A,transport,Q A,,S1\nQ_B,buildings,Q B,,S1\n",
            encoding="utf-8",
        )
        sample_md = root / "SampleSubmission.md"
        sample_md.write_text(
            "## Q_B\n\n### Final Answer\n...\n\n### Supporting Evidence\n- ...\n\n"
            "## Q_A\n\n### Final Answer\n...\n\n### Supporting Evidence\n- ...\n",
            encoding="utf-8",
        )
        tpl = parse_sample_submission_template(sample_md.read_text(encoding="utf-8"))
        assert tpl.question_ids == ["Q_B", "Q_A"]
        assert tpl.answer_heading == "### Final Answer"
        assert tpl.evidence_heading == "### Supporting Evidence"

        out_md = root / "Submission.md"
        gw = GenerationGateway("Qwen/Qwen3-1.7B", seed=42)
        run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=gw,
            sample_submission_md=sample_md,
            allow_offline_test_output=True,
        )
        rendered = out_md.read_text(encoding="utf-8")
        assert rendered.index("## Q_B") < rendered.index("## Q_A")
        assert "### Final Answer" in rendered
        assert "### Supporting Evidence" in rendered


def test_location_aware_metric_buffer_accuracy_for_amsterdam_and_balkans() -> None:
    """Regression for Fable 5.4: Amsterdam points at 495m and 499m pass 500m buffer via EPSG:28992."""
    from pyproj import Transformer

    assert select_metric_epsg_for_wgs84(4.895, 52.370) == "EPSG:28992"
    assert select_metric_epsg_for_wgs84(21.165, 42.662) == "EPSG:32634"

    to_wgs = Transformer.from_crs("EPSG:28992", "EPSG:4326", always_xy=True)
    # Build a 10m x 10m polygon in Amsterdam RD New, then place points at exact 495m, 499m, and 505m east.
    x0, y0 = 121000.0, 487000.0
    poly_rd = [(x0, y0), (x0 + 10.0, y0), (x0 + 10.0, y0 + 10.0), (x0, y0 + 10.0), (x0, y0)]
    poly_wgs = [list(to_wgs.transform(x, y)) for x, y in poly_rd]

    p495 = list(to_wgs.transform(x0 + 10.0 + 495.0, y0 + 5.0))
    p499 = list(to_wgs.transform(x0 + 10.0 + 499.0, y0 + 5.0))
    p505 = list(to_wgs.transform(x0 + 10.0 + 505.0, y0 + 5.0))
    geo = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "id": "P_495", "properties": {}, "geometry": {"type": "Point", "coordinates": p495}},
            {"type": "Feature", "id": "P_499", "properties": {}, "geometry": {"type": "Point", "coordinates": p499}},
            {"type": "Feature", "id": "P_505", "properties": {}, "geometry": {"type": "Point", "coordinates": p505}},
        ],
    }
    res = count_points_within_metric_buffer(geo, poly_wgs, buffer_m=500.0)
    assert res["metric_crs"] == "EPSG:28992"
    assert res["feature_ids"] == ["P_495", "P_499"]
    assert 494.5 <= res["distances_m"]["P_495"] <= 495.5
    assert 498.5 <= res["distances_m"]["P_499"] <= 499.5


def test_streaming_cityjson_and_cityjsonseq_without_full_json_load(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression for Fable 5.5: CityJSON .json and .jsonl stream target objects and vertices cleanly."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        # 1. CityJSON with 200 dummy buildings before target + thousands of dummy vertices.
        dummy_verts = [[i, i, 0] for i in range(1500)]
        base = len(dummy_verts)
        target_verts = [
            [0, 0, 0],
            [1500, 0, 0],
            [1500, 1000, 0],
            [0, 1000, 0],
            [0, 0, 900],
            [1500, 0, 900],
            [1500, 1000, 900],
            [0, 1000, 900],
        ]
        objs: dict[str, object] = {
            f"NL.IMBAG.Pand.DUMMY_{i:04d}": {"type": "Building", "attributes": {"b3_h_maaiveld": 0.0}}
            for i in range(200)
        }
        objs["NL.IMBAG.Pand.TARGET_999"] = {
            "type": "Building",
            "attributes": {"b3_h_maaiveld": 1.0, "b3_h_dak_max": 10.0},
            "geometry": [
                {
                    "type": "MultiSurface",
                    "lod": "2.2",
                    "boundaries": [
                        [[base, base + 1, base + 2, base + 3]],
                        [[base + 4, base + 5, base + 6, base + 7]],
                    ],
                }
            ],
        }
        cj_path = root / "3dbag_large.json"
        cj_path.write_text(
            json.dumps(
                {
                    "type": "CityJSON",
                    "version": "1.1",
                    "metadata": {"referenceSystem": "EPSG:28992"},
                    "transform": {"scale": [0.01, 0.01, 0.01], "translate": [121000.0, 487000.0, 0.0]},
                    "CityObjects": objs,
                    "vertices": dummy_verts + target_verts,
                }
            ),
            encoding="utf-8",
        )

        # Ensure json.loads is NEVER called on the whole .json file.
        def _forbid_full_loads(*_args: object, **_kwargs: object) -> object:
            raise AssertionError("inspect_cityjson_building must stream .json files instead of calling json.loads")

        monkeypatch.setattr(json, "loads", _forbid_full_loads)
        info = inspect_cityjson_building(cj_path, "NL.IMBAG.Pand.TARGET_999")
        assert info["crs"] == "EPSG:28992"
        assert info["height_m"] == 9.0
        assert info["footprint_area_m2"] == 150.0
        monkeypatch.undo()

        # 2. CityJSONSeq (.jsonl) streaming line-by-line.
        jsonl_path = root / "3dbag_seq.jsonl"
        lines = [
            json.dumps(
                {
                    "type": "CityJSON",
                    "version": "2.0",
                    "metadata": {"referenceSystem": "EPSG:28992"},
                    "transform": {"scale": [0.01, 0.01, 0.01], "translate": [121000.0, 487000.0, 0.0]},
                }
            ),
            json.dumps(
                {
                    "type": "CityJSONFeature",
                    "id": "NL.IMBAG.Pand.SEQ_1",
                    "CityObjects": {
                        "NL.IMBAG.Pand.SEQ_1": {
                            "type": "Building",
                            "attributes": {"b3_h_maaiveld": 0.0, "b3_h_dak_max": 14.0},
                            "geometry": [
                                {"type": "MultiSurface", "lod": "2.2", "boundaries": [[[0, 1, 2, 3]]]}
                            ],
                        }
                    },
                    "vertices": [[0, 0, 0], [2000, 0, 0], [2000, 1000, 0], [0, 1000, 0]],
                }
            ),
        ]
        jsonl_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        info_seq = inspect_cityjson_building(jsonl_path, "NL.IMBAG.Pand.SEQ_1")
        assert info_seq["height_m"] == 14.0
        assert info_seq["footprint_area_m2"] == 200.0


def test_gateway_clamps_budget_above_official_zindi_limits() -> None:
    with pytest.raises(ModelPolicyError):
        GenerationGateway("Qwen/Qwen3-1.7B", max_calls=16)
    with pytest.raises(ModelPolicyError):
        GenerationGateway("Qwen/Qwen3-1.7B", max_generated_tokens=12_001)
    with pytest.raises(ModelPolicyError):
        GenerationGateway("Qwen/Qwen3-1.7B", max_calls=0)


def test_cityjson_prefers_ground_surface_over_larger_overhanging_roof() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # GroundSurface is 10m x 10m = 100 m2 at z=0; RoofSurface overhangs to 15m x 15m = 225 m2 at z=10.
        cj = root / "tile_42.city.json"
        cj.write_text(
            json.dumps(
                {
                    "type": "CityJSON",
                    "version": "1.1",
                    "metadata": {"referenceSystem": "EPSG:28992"},
                    "transform": {"scale": [1.0, 1.0, 1.0], "translate": [121000.0, 487000.0, 0.0]},
                    "vertices": [
                        [0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0],
                        [0, 0, 10], [15, 0, 10], [15, 15, 10], [0, 15, 10],
                    ],
                    "CityObjects": {
                        "NL.IMBAG.Pand.ROOF_TRAP": {
                            "type": "Building",
                            "attributes": {"b3_h_maaiveld": 0.0, "b3_h_dak_max": 10.0},
                            "geometry": [
                                {
                                    "type": "MultiSurface",
                                    "lod": "2.2",
                                    "boundaries": [[[0, 1, 2, 3]], [[4, 5, 6, 7]]],
                                    "semantics": {
                                        "surfaces": [{"type": "GroundSurface"}, {"type": "RoofSurface"}],
                                        "values": [0, 1],
                                    },
                                }
                            ],
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        info = inspect_cityjson_building(cj, "NL.IMBAG.Pand.ROOF_TRAP")
        assert info["footprint_source"] == "GroundSurface"
        assert info["footprint_area_m2"] == 100.0
        assert info["height_m"] == 10.0


def test_pipeline_generalizes_to_missing_source_ids_sql_sheet2_docx_image_geojson_and_error_isolation() -> None:
    import docx
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sources = root / "sources"
        (sources / "nested").mkdir(parents=True)

        # 1. 600-row CSV where the 50 matching rows live at rows 551-600 (past any naive row truncation).
        with (sources / "nested" / "permits.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["permit_id", "district", "status"])
            for i in range(1, 551):
                w.writerow([f"P{i:04d}", "South", "closed"])
            for i in range(551, 601):
                w.writerow([f"P{i:04d}", "North", "approved"])

        # 2. Multi-sheet XLSX where the answer lives on Sheet 2 ("Tariffs"), NOT Sheet 1 ("Intro").
        wb = openpyxl.Workbook()
        ws1 = wb.active
        ws1.title = "Intro"
        ws1.append(["Note"])
        ws1.append(["Cover page only"])
        ws2 = wb.create_sheet("Tariffs")
        ws2.append(["zone", "heating_tariff_uah_per_gcal"])
        ws2.append(["ZoneA", 1985])
        wb.save(sources / "tariffs.xlsx")
        wb.close()

        # 3. DOCX specification document.
        doc = docx.Document()
        doc.add_paragraph("Municipal park irrigation budget for District 7 is 42000 EUR.")
        doc.save(sources / "park_policy.docx")

        # 4. Scanned PNG image (must never leak raw PNG binary bytes into prompt).
        img = Image.new("RGB", (120, 40), color=(255, 255, 255))
        img.save(sources / "scan.png")

        # 5. GeoJSON LineString route (1 km east along EPSG:28992).
        from pyproj import Transformer

        to_wgs = Transformer.from_crs("EPSG:28992", "EPSG:4326", always_xy=True)
        p0 = list(to_wgs.transform(121000.0, 487000.0))
        p1 = list(to_wgs.transform(122000.0, 487000.0))
        (sources / "corridor.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {"type": "Feature", "id": "LINE_9", "properties": {"route": "9"}, "geometry": {"type": "LineString", "coordinates": [p0, p1]}}
                    ],
                }
            ),
            encoding="utf-8",
        )

        # 6. Malformed headway CSV missing `departure_time` (must NOT crash the run with KeyError).
        (sources / "bad_headway.csv").write_text("route_id,stop_id,notes\nR4,S10,no_times\n", encoding="utf-8")

        manifest = root / "SourceManifest.csv"
        with manifest.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["source_id", "filename"])
            w.writerow(["S_PERMITS", "nested/permits.csv"])
            w.writerow(["S_TARIFF", "tariffs.xlsx"])
            w.writerow(["S_DOCX", "park_policy.docx"])
            w.writerow(["S_IMG", "scan.png"])
            w.writerow(["S_ROUTE", "corridor.geojson"])
            w.writerow(["S_BAD_HW", "bad_headway.csv"])

        # Deliberately OMIT `source_ids` column from Test.csv!
        qcsv = root / "Test.csv"
        with qcsv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "domain", "question", "context"])
            w.writerow(["Q_SQL", "greenery", "How many approved permits are in district North?", ""])
            w.writerow(["Q_XLSX", "buildings", "What is the heating tariff in ZoneA?", ""])
            w.writerow(["Q_DOCX", "greenery", "What is the park irrigation budget for District 7?", ""])
            w.writerow(["Q_IMG", "buildings", "What does scan.png say?", ""])
            w.writerow(["Q_GEO", "transport", "What is the total length in km of corridor LINE_9?", ""])
            w.writerow(["Q_HW", "transport", "What is the headway for route R4 at stop S10 from 07:00 to 09:00?", ""])
            w.writerow(["Q_CRASH", "transport", "Trigger simulated model failure on this question", ""])

        prompts_seen: dict[str, list[str]] = {}

        def smart_mock_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (max_new_tokens, seed)
            m_id = re.search(r"Question ID:\s*(\S+)", prompt)
            qid = m_id.group(1) if m_id else "UNKNOWN"
            prompts_seen.setdefault(qid, []).append(prompt)

            if qid == "Q_CRASH":
                raise RuntimeError("Simulated per-question failure")
            if qid == "Q_SQL":
                if "TOOL_OBSERVATION[SQL_QUERY]:" not in prompt:
                    return RawModelOutput(
                        text="TOOL_CALL: SQL_QUERY SELECT COUNT(*) AS cnt FROM permits WHERE district = 'North' AND status = 'approved'",
                        generated_token_count=20,
                    )
                assert '"cnt": 50' in prompt
                return RawModelOutput(text="FINAL_ANSWER: There are 50 approved permits in district North.", generated_token_count=12)
            if qid == "Q_XLSX":
                assert "1985" in prompt
                return RawModelOutput(text="The ZoneA heating tariff is 1985 UAH/Gcal.", generated_token_count=10)
            if qid == "Q_DOCX":
                assert "42000 EUR" in prompt
                return RawModelOutput(text="The District 7 park irrigation budget is 42000 EUR.", generated_token_count=12)
            if qid == "Q_IMG":
                assert "\x89PNG" not in prompt
                return RawModelOutput(text="Insufficient evidence in the provided source files.", generated_token_count=8)
            if qid == "Q_GEO":
                assert "1000.0 m" in prompt or "1.0 km" in prompt
                return RawModelOutput(text="Total route length is 1.0 km (1000.0 m).", generated_token_count=10)
            return RawModelOutput(text="Insufficient evidence in the provided source files.", generated_token_count=8)

        import re

        out_md = root / "Submission.md"
        gw = GenerationGateway("Qwen/Qwen3-1.7B", seed=42)
        report = run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=gw,
            split="test",
            model_invoke_fn=smart_mock_invoker,
        )
        assert report["questions_answered"] == 7
        assert report["offline_smoke_redirect"] is False
        assert "Q_CRASH" in report["question_errors"]
        assert out_md.exists()
        md = out_md.read_text(encoding="utf-8")
        assert validate_submission_markdown(md, ["Q_SQL", "Q_XLSX", "Q_DOCX", "Q_IMG", "Q_GEO", "Q_HW", "Q_CRASH"]) == []
        assert "50 approved permits" in md
        assert "1985 UAH/Gcal" in md
        assert "42000 EUR" in md
        assert "1.0 km" in md
        assert gw.ledger("Q_SQL").calls_used == 2


def test_zindi_unicode_bm25_sql_typing_recursive_cte_fingerprinted_checkpoints_and_tool_call_guard() -> None:
    import re

    from zindi_assessment.ab_eval import run_ab_comparison
    from zindi_assessment.tools import ManifestBM25Index, TabularSQLWorkspace

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sources = root / "sources"
        sources.mkdir()

        # 1. Unicode BM25 matches Cyrillic and Albanian/accented Latin tokens.
        uni_txt = sources / "regional_note.txt"
        uni_txt.write_text("Община Пловдив: насадени 14 липи во центарот. Prishtinë corridor 7C.", encoding="utf-8")
        bm25 = ManifestBM25Index.build_from_files([("S_UNI", uni_txt)])
        assert [c.source_id for _, c in bm25.search("липи центарот", top_k=2)] == ["S_UNI"]
        assert [c.source_id for _, c in bm25.search("Prishtine", top_k=2)] == ["S_UNI"]

        # 2. SQL workspace preserves leading-zero GTFS IDs, keeps stop_sequence/route_ridership numeric,
        # scans past row 200 for types, allows bounded WITH RECURSIVE, and aborts infinite CTEs.
        gtfs_csv = sources / "stops.csv"
        with gtfs_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["stop_id", "zone_code", "stop_sequence", "route_ridership", "fare_val"])
            for i in range(1, 210):
                w.writerow([f"00{i:03d}", f"0{i % 9}", str(i), str(i * 10), str(i)])
            w.writerow(["00999", "09", "999", "9990", "FREE_PASS"])
        ws = TabularSQLWorkspace()
        ws.load_file("S_GTFS", gtfs_csv)
        try:
            r_id = ws.execute_readonly_sql("SELECT stop_id, stop_sequence, route_ridership, fare_val FROM stops WHERE stop_id = '00999'")
            assert r_id["rows"] == [{"stop_id": "00999", "stop_sequence": 999, "route_ridership": 9990, "fare_val": "FREE_PASS"}]
            r_max = ws.execute_readonly_sql("SELECT MAX(stop_sequence) AS mx, SUM(route_ridership) AS tot FROM stops WHERE stop_sequence >= 209")
            assert r_max["rows"] == [{"mx": 999, "tot": 2090 + 9990}]
            r_rec = ws.execute_readonly_sql(
                "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM cnt WHERE x < 3) SELECT SUM(x) AS s FROM cnt"
            )
            assert r_rec["rows"] == [{"s": 6}]
            with pytest.raises(TimeoutError):
                ws.execute_readonly_sql(
                    "WITH RECURSIVE inf(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM inf) SELECT COUNT(*) FROM inf",
                    timeout_seconds=0.05,
                )
        finally:
            ws.close()

        # 3. Fingerprinted checkpointing retries errors, rejects cross-model reuse, and guards trailing TOOL_CALL leaks.
        manifest = root / "SourceManifest.csv"
        with manifest.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["source_id", "filename"])
            w.writerow(["S_UNI", "regional_note.txt"])
            w.writerow(["S_GTFS", "stops.csv"])

        qcsv = root / "Test.csv"
        with qcsv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "domain", "question", "context", "source_ids"])
            w.writerow(["Q1", "transport", "What does regional_note say?", "", "S_UNI"])
            w.writerow(["Q2", "transport", "Count stops in stops.csv", "", "S_GTFS"])

        attempt = {"q1_calls": 0}

        def flaky_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (max_new_tokens, seed)
            m = re.search(r"Question ID:\s*(\S+)", prompt)
            qid = m.group(1) if m else ""
            if qid == "Q1":
                attempt["q1_calls"] += 1
                if attempt["q1_calls"] == 1:
                    raise RuntimeError("Transient Q1 failure")
                return RawModelOutput(text="14 linden trees planted in center.", generated_token_count=8)
            # Always emit a backtick-wrapped TOOL_CALL even on final step -> must NEVER leak into Submission.md.
            return RawModelOutput(text="Let me check: `TOOL_CALL: SQL_QUERY SELECT COUNT(*) FROM stops`", generated_token_count=10)

        pinned_sha = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
        out_md = root / "Submission.md"
        rep1 = run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=GenerationGateway("Qwen/Qwen3-1.7B", seed=42),
            split="test",
            model_invoke_fn=flaky_invoker,
            max_tool_steps=1,
            resume_from_checkpoint=False,
            model_revision=pinned_sha,
        )
        assert rep1["upload_ready"] is False
        assert "Q1" in rep1["question_errors"]
        assert "TOOL_CALL" not in out_md.read_text(encoding="utf-8")

        # Mutable "main" revision can never be marked upload_ready even when all rows succeed.
        rep_unpinned = run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=root / "UnpinnedSubmission.md",
            gateway=GenerationGateway("Qwen/Qwen3-1.7B", seed=42),
            split="test",
            model_invoke_fn=flaky_invoker,
            max_tool_steps=1,
            resume_from_checkpoint=False,
            model_revision="main",
        )
        assert rep_unpinned["revision_pinned"] is False
        assert rep_unpinned["upload_ready"] is False

        # Resume with SAME pinned SHA retries Q1 (status=="error"), restores Q2 budget, and marks upload_ready=True.
        rep2 = run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=GenerationGateway("Qwen/Qwen3-1.7B", seed=42),
            split="test",
            model_invoke_fn=flaky_invoker,
            max_tool_steps=1,
            resume_from_checkpoint=True,
            model_revision=pinned_sha,
        )
        assert rep2["revision_pinned"] is True
        assert rep2["upload_ready"] is True
        assert rep2["question_errors"] == {}
        assert rep2["budget_summary"]["questions_processed"] == 2
        assert "14 linden trees" in out_md.read_text(encoding="utf-8")

        # Switching model or editing a source file invalidates checkpoint fingerprint -> Q1 is NOT reused!
        calls_other_model: list[str] = []

        def other_model_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (max_new_tokens, seed)
            m = re.search(r"Question ID:\s*(\S+)", prompt)
            if m:
                calls_other_model.append(m.group(1))
            return RawModelOutput(text="Fresh granite model answer.", generated_token_count=6)

        run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=GenerationGateway("ibm-granite/granite-3.3-2b-instruct", seed=42),
            split="test",
            model_invoke_fn=other_model_invoker,
            max_tool_steps=1,
            resume_from_checkpoint=True,
            model_revision=pinned_sha,
        )
        assert "Q1" in calls_other_model and "Q2" in calls_other_model

        # Mutating a source file invalidates the same-model checkpoint fingerprint.
        uni_txt.write_text("Updated regional note: 18 linden trees planted.", encoding="utf-8")
        calls_after_edit: list[str] = []

        def edit_spy_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (max_new_tokens, seed)
            m = re.search(r"Question ID:\s*(\S+)", prompt)
            if m:
                calls_after_edit.append(m.group(1))
            return RawModelOutput(text="18 linden trees planted.", generated_token_count=6)

        run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=out_md,
            gateway=GenerationGateway("Qwen/Qwen3-1.7B", seed=42),
            split="test",
            model_invoke_fn=edit_spy_invoker,
            max_tool_steps=1,
            resume_from_checkpoint=True,
            model_revision=pinned_sha,
        )
        assert "Q1" in calls_after_edit and "Q2" in calls_after_edit

        # Deterministic-tool synthesis branch also scrubs raw TOOL_CALL leaks before marking upload_ready.
        det_md = root / "DetToolLeak.md"

        def leaky_det_invoker(prompt: str, max_new_tokens: int, seed: int) -> RawModelOutput:
            _ = (prompt, max_new_tokens, seed)
            return RawModelOutput(text="Answer prefix\nTOOL_CALL: CALC 1+1", generated_token_count=8)

        det_rep = run_zindi_pipeline(
            questions_csv=qcsv,
            manifest_csv=manifest,
            sources_dir=sources,
            output_md=det_md,
            gateway=GenerationGateway("Qwen/Qwen3-1.7B", seed=42),
            split="test",
            model_invoke_fn=leaky_det_invoker,
            max_tool_steps=1,
            resume_from_checkpoint=False,
            model_revision=pinned_sha,
        )
        assert "TOOL_CALL" not in det_md.read_text(encoding="utf-8")
        assert det_rep["validation_errors"] == []

        # 4. A/B runner never promotes Profile B without two verified live invokers or on a 0.0 == 0.0 tie.
        from zindi_assessment.ab_eval import decide_promotion

        zero_tie = decide_promotion({"overall": 0.0}, {"overall": 0.0})
        assert zero_tie.promote_b is False
        train_csv = root / "Train.csv"
        with train_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "domain", "question", "context", "source_ids", "answer"])
            w.writerow(["TR1", "transport", "Note check", "", "S_UNI", "14 linden trees"])
        ab = run_ab_comparison(
            train_csv=train_csv,
            manifest_csv=manifest,
            sources_dir=sources,
            work_dir=root / "ab_offline",
        )
        assert ab["live_verified"] is False
        assert ab["promote_b"] is False

