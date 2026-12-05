# SPDX-License-Identifier: Apache-2.0
"""Deterministic CLI generator for all 16 SVGs, 3 interactive HTML pitch decks, and 3 vector PDF decks."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.visuals.city_charts import (  # noqa: E402
    build_city_rubric_comparison_svg,
    build_pristina_svgs,
    build_rivne_svgs,
    build_skopje_svgs,
    collect_live_metrics,
)
from scripts.visuals.pdf_decks import generate_city_pdf_deck  # noqa: E402
from scripts.visuals.presentations import build_city_deck_configs, render_html_deck  # noqa: E402


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main() -> None:
    metrics = collect_live_metrics()

    # 1. Shared monorepo comparison SVG
    shared_svg = build_city_rubric_comparison_svg()
    write_text(ROOT / "docs" / "assets" / "city-rubric-comparison.svg", shared_svg)

    # 2. City SVGs (5 per city = 15)
    city_svgs = {
        "pristina": build_pristina_svgs(metrics),
        "rivne": build_rivne_svgs(metrics),
        "skopje": build_skopje_svgs(metrics),
    }
    svg_count = 1
    for city, mapping in city_svgs.items():
        assets_dir = ROOT / "projects" / city / "submission" / "assets"
        for filename, svg_content in mapping.items():
            write_text(assets_dir / filename, svg_content)
            svg_count += 1

    # 3. Self-contained 12-slide 16:9 interactive HTML presentations + pure-vector PDF decks
    deck_configs = build_city_deck_configs(
        city_svgs["pristina"],
        city_svgs["rivne"],
        city_svgs["skopje"],
    )
    for city, cfg in deck_configs.items():
        sub_dir = ROOT / "projects" / city / "submission"
        write_text(sub_dir / "presentation.html", render_html_deck(cfg))
        generate_city_pdf_deck(city, sub_dir / "presentation.pdf", metrics, ROOT)

    print(
        f"Generated {svg_count} live-engine-backed SVGs, 3 interactive 12-slide HTML decks, "
        "and 3 pure-vector 16:9 PDF decks."
    )


if __name__ == "__main__":
    main()
