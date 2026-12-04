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
    GenerationGateway,
    ModelPolicyError,
    RawModelOutput,
    TrainTestLeakageError,
    aggregate_domain_scores,
    run_zindi_pipeline,
    score_element,
    score_question,
    validate_submission_markdown,
)
from zindi_assessment.pipeline import QuestionRow, assert_inference_only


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
        assert report["budget_summary"]["max_calls_observed"] <= 15
        assert report["budget_summary"]["max_tokens_observed"] <= 12_000

        md = out_md.read_text(encoding="utf-8")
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
