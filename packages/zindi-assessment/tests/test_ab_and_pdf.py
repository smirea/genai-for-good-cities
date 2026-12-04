# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import tempfile
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table
from zindi_assessment.ab_eval import decide_promotion
from zindi_assessment.tools import extract_pdf_tables_and_text


def test_ab_promotion_rule_rejects_domain_regression_over_two_points() -> None:
    score_a = {"transport": 0.80, "buildings": 0.78, "greenery": 0.82, "overall": 0.80}
    score_b_regress = {"transport": 0.88, "buildings": 0.75, "greenery": 0.83, "overall": 0.82}
    dec_reject = decide_promotion(score_a, score_b_regress, max_domain_regression=0.02)
    assert dec_reject.promote_b is False
    assert "buildings" in dec_reject.reason

    score_b_win = {"transport": 0.85, "buildings": 0.77, "greenery": 0.84, "overall": 0.82}
    dec_accept = decide_promotion(score_a, score_b_win, max_domain_regression=0.02)
    assert dec_accept.promote_b is True


def test_pdf_table_and_footnote_extraction_preserves_exclusion_clause() -> None:
    with tempfile.TemporaryDirectory() as td:
        pdf_path = Path(td) / "retrofit_rules.pdf"
        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
        table = Table(
            [
                ["Building Class", "Grant Cap (%)", "Notes"],
                ["Multi-apartment OSBB", "70%", "See footnote*"],
                ["Municipal School", "80%", "Priority"],
            ]
        )
        footnote = Paragraph("*Excluding listed cultural heritage monuments.", styles["Normal"])
        doc.build([table, footnote])

        pages = extract_pdf_tables_and_text(pdf_path)
        assert len(pages) == 1
        assert "Excluding listed cultural heritage monuments" in pages[0]["text"]
        assert len(pages[0]["tables"]) >= 1
        flat = " ".join(str(cell) for row in pages[0]["tables"][0] for cell in row if cell)
        assert "Multi-apartment OSBB" in flat and "70%" in flat


def test_ab_comparison_uses_distinct_invokers_and_case_macro_train_scoring() -> None:
    import csv

    from zindi_assessment.ab_eval import run_ab_comparison
    from zindi_assessment.budget import RawModelOutput

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sources = root / "sources"
        sources.mkdir()
        (sources / "facts.txt").write_text("Subsidy cap is 70% for OSBB and route length is 12.5 km.", encoding="utf-8")

        manifest = root / "SourceManifest.csv"
        manifest.write_text("source_id,filename\nS1,facts.txt\n", encoding="utf-8")
        train_csv = root / "Train.csv"
        with train_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "domain", "case_id", "question", "context", "source_ids", "answer"])
            w.writerow(["T1", "buildings", "C1", "What is the OSBB subsidy cap?", "", "S1", "70%"])
            w.writerow(["T2", "transport", "C2", "What is the route length?", "", "S1", "12.5 km"])

        def weak_a(_p: str, _m: int, _s: int) -> RawModelOutput:
            return RawModelOutput(text="Unknown value.", generated_token_count=4)

        def strong_b(prompt: str, _m: int, _s: int) -> RawModelOutput:
            if "T1" in prompt:
                return RawModelOutput(text="The OSBB subsidy cap is 70%.", generated_token_count=8)
            return RawModelOutput(text="The route length is 12.5 km.", generated_token_count=8)

        res = run_ab_comparison(
            train_csv=train_csv,
            manifest_csv=manifest,
            sources_dir=sources,
            work_dir=root / "ab_out",
            invoker_a=weak_a,
            invoker_b=strong_b,
        )
        assert res["profile_a"]["scores"]["overall"] == 0.0
        assert res["profile_b"]["scores"]["overall"] == 1.0
        assert res["promote_b"] is True

