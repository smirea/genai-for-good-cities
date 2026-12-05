# Phase 3 Pitch Deck and Live Demo Script: Skopje

**Use case:** Skopje, North Macedonia (Green Infrastructure AI Assistant)
**Presentation assets:** **[Interactive 12-Slide 16:9 HTML Deck](presentation.html)** (`←`/`→`, `N` speaker notes, `G` slide overview, Print PDF) · **[Pure-Vector 16:9 PDF Deck](presentation.pdf)** (Apache-2.0 Roboto TTF with full Macedonian Cyrillic & Albanian).

![Skopje 10-Municipality Urban Heat Island & Biotope Canopy Priority](assets/uhi-priority-ranking-chart.svg)

---

## 10-slide pitch deck

### Slide 1. Title and mission
- **Title:** Skopje Green Infrastructure AI Assistant
- **Subtitle:** Auditable permit extraction, anti-greenwashing obligations tracking, and trilingual Green Cadastre search on ITU GENIE.AI
- **Target users:** Strictly internal portal for PE Parks and Greenery (`ЈП Паркови и зеленило`) and City of Skopje (`Град Скопје`) GIS and planning staff (`staff_only`, no public app in v1)
- **License:** 100% Apache 2.0 and OSI-permissive stack (`PROVEN`)

### Slide 2. The operational gap in Skopje
- Skopje spans `Град Скопје` plus 10 constituent municipalities (`Центар`, `Карпош`, `Аеродром`, `Кисела Вода`, `Чаир`, `Гази Баба`, `Бутел`, `Ѓорче Петров`, `Сарај`, `Шуто Оризари`).
- Specialists such as Elena manually reconcile tree-removal approvals, `ДУП` plans, and `предмер-пресметка` tables across PDFs, scans, Word, Excel, and CAD files.
- Three concrete risks threaten canopy integrity: missing `КО` parcel collisions (`КП 1234/1`), paper-tree greenwashing when planned or partially planted replacements inflate live tree totals, and unredacted private investor PII in Macedonian and Albanian permit files.

### Slide 3. Design rule 1: A planned tree is not a Cadastre tree
- Official Green Cadastre (`cadastre_trees`, `cadastre_zones`) stores executed and field-verified facts only (`PROVEN`).
- Compensatory planting commitments live in a separate Obligations Register (`planned -> executed -> verified / overdue`) (`PROVEN`).
- Partial field verification (`3 of 5 verified, 2 still owed`) keeps past-due obligations `overdue` and tracks the exact shortfall; trees enter `/cadastre/export.geojson` only as verified saplings.

### Slide 4. Design rule 2: Strict human governance, outbox consistency, and zero silent mutations
- `city.manifest.json` configures `approver_roles: ["cadastre_approver"]` (adaptable in Phase 2 without code changes, `PHASE2_DATA`).
- Three hard approval gates leave Green Cadastre GeoJSON byte-identical on rejection (`PROVEN`):
  - HTTP 403 when `gis_planner` or `cadastre_reviewer` attempts `approve`
  - HTTP 422 when `ambiguous_parcel`, `low_confidence_ocr`, `removal_permit_zero_removals_extracted`, or undeclared CRS remains unresolved
  - HTTP 409 when `expected_cadastre_version` is stale
- Transactional `skopje_index_outbox` + `masked_document_ids_provider` ensures rejected or reverted records are immediately masked from chat even during transient store failures (`PROVEN`).

### Slide 5. Wire-compatible architecture on ITU GENIE.AI and OPEA (`PROVEN` overlay & config; Phase 3 GPU cluster)
- Wire-compatible overlay targeting pinned upstream GENIE.AI commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`PROVEN`).
- Upstream contribution: verified `0001-add-sq-sr-uk-mk-language-registry.patch` (`git apply --check` clean) adding Macedonian (`mk`), Albanian (`sq`), Serbian (`sr`), and Ukrainian (`uk`) (`PROVEN`).
- Enforces `okf.mode: "okf_only"`, `authorized_graphs: ["OKF_skopje_v1"]`, `required_chat_labels: ["review_status_approved"]`, and `AND` label filtering so unreviewed permits never appear in `/api/chat` (`PROVEN`).
- Permissive production Compose (`docker compose config` verified; live GPU cluster is a Phase 3 milestone): `arangodb:3.11.14`, `vllm/vllm-openai:v0.29.0` (`ibm-granite/granite-4.1-8b`), `BAAI/bge-large-en-v1.5`, `BAAI/bge-reranker-v2-m3`, `quay.io/keycloak/keycloak:26.8.2`, `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, `victoriametrics/victoria-traces:v0.9.2`.

### Slide 6. Macedonian and Albanian domain precision (`EntityGlossary`)
- Trilingual UI and `EntityGlossary` (`mk`, `sq`, `en`) fold diacritics, scripts, and Roman-numeral `КО` (`Карпош I` -> `karpos 1`) so Albanian `Çair`, Latin `Čair`, and Cyrillic `Чаир` resolve to `SKP-MUN-CAIR` (`PROVEN`).
- Strict botanical discipline: `липа` -> `Tilia spp.`, `платан`/`rrapi` -> `Platanus spp.`, `топола` -> `Populus spp.`, explicit Latin binomials preserved (`Tilia cordata`), `чинар` -> `Platanus orientalis`, ambiguous bare `костен` flagged (`PROVEN`).
- Deterministic forestry math: trunk circumference `94.25 cm` converts to `30.0 cm` DBH (`C / pi`) with `> 350 cm` sanity checks (`PROVEN`).
- Dynamic CRS transforms (`EPSG:6316`, `EPSG:32634`, `EPSG:4326`) via MIT `pyproj` with zero LGPL `shapely` (`PROVEN`).

### Slide 7. Fail-closed privacy, refusal guard, deduplication, and zero-GPL OCR/CAD honesty
- Fail-closed PII redaction strips Macedonian (`Барателот`, `Странката`), Albanian (`Kërkuesi`, `Pala`), ALL-CAPS, extended Latin, and unlabeled personal names plus spaced/unspaced 13-digit EMBG IDs and private addresses, refusing `verify_pii_redacted`, approval (`422 RESIDUAL_PII_STILL_PRESENT`), or field notes (`422 PII_IN_FIELD_NOTE`) if PII remains (`PROVEN`).
- Refused permits (`Не се одобрува`, `refuzohet`, `denied`) flag `refused_permit_no_cadastre_removal` with zero removals; submitting a scanned PDF and a DOCX of the same `(permit_no, issuing_authority)` merges artifacts instead of double-counting (`PROVEN`).
- Zero-GPL OCR uses `pypdfium2` + optional Apache 2.0 Tesseract (`PHASE2_DATA` real-scan benchmark). Proprietary `.dwg` returns HTTP 415; `.dxf` via MIT `ezdxf` flags `experimental_cad_requires_representative_validation` (`PROVEN`).

### Slide 8. `EPSG:32634` polygon-edge lookup, 3 QGIS GeoJSON layers, and UHI overview
- `GET /api/domain/skopje/spatial/near?lon&lat&r` computes projected `EPSG:32634` polygon-edge distances (including interior hole rings), paired with an interactive SVG spatial map and a site-prompt shortcut into `review_status_approved` GENIE.AI chat (`PROVEN` + `BUILT_SYNTHETIC`).
- Three separate RFC 7946 GeoJSON downloads feed QGIS directly: Official Cadastre, Compensatory Obligations, and Priority Greening (`PROVEN`).
- Optional Tab 4 ranks all 10 municipalities by synthetic UHI + low canopy + overdue obligations, explicitly badged `synthetic_demo_layers` pending Phase 2 municipal GIS exports (`BUILT_SYNTHETIC` / `PHASE2_DATA`).

### Slide 9. Live demo summary (3 minutes)
- Trilingual UI (`mk`/`sq`/`en`) + 3 separate QGIS GeoJSON downloads + Append-Only Audit Log drawer.
- Ambiguous `КП 1234/1` Macedonian permit extracted with fail-closed PII redaction, `Tilia spp.` genus, `30.0 cm` DBH, plus live `Demo DXF` and `Test DWG -> 415 GPL Block`.
- Live 403 (`gis_planner`), 422 (missing `КО`), edit to `КО Карпош 1`, 200 approval writing planned trees strictly to Obligations Register (`chat_index_status: indexed`), and partial verification (`3 of 5 verified, 2 still owed`) on seeded executed obligation `OBL-SEED-CENT-003` (`SKP-2025-0204`).

### Slide 10. Phase 2 to Phase 4 pilot plan ($10K + $30K, zero profit)
- Running code today: **25 standalone pytest tests** (14 Skopje domain + 11 shared GENIE.AI overlay) plus **3 Bun BFF contract tests**, built Vue 3 SPA, and local OPEA + BFF HTTP smoke verification passed (`PROVEN`).
- Phase 2 Co-Design Sprint: confirm approving role in `city.manifest.json`, replace synthetic `SKP-TREE-*` and UHI fixtures with live municipal exports, validate OCR and DXF on real City of Skopje files (`PHASE2_DATA`).
- Phase 3 ($10,000 USD): deploy sovereign GPU GENIE.AI stack (`arangodb:3.11.14`, `keycloak:26.8.2`), calibrate `mk`/`sq` translation and 3-layer QGIS export.
- Phase 4 (up to $30,000 USD through 31 December 2027): 10-municipality staff rollout, measurable KPI evaluation (`PHASE4_PILOT`), and full municipal IT handover.

---

## 3-minute live demo script

Pre-demo startup (one command from repository root; sets `GENIE_AUTH_MODE=dev` and automatically opens `http://127.0.0.1:5103` once ready; pass `--no-open` to skip opening the browser):

```bash
bun run skopje
```

> **Zero-GPU local demo note:** In local zero-GPU mode, chat responses transparently badge `Mode: local-grounded` and `Translation: offline_passthrough` so judges see exact `review_status_approved` gating, citations, and Macedonian/Albanian `EntityGlossary` resolution without GPU hosting; live vLLM (`ibm-granite/granite-4.1-8b`) activates in Phase 3.

`bun run skopje` automatically opens `http://127.0.0.1:5103` in English (`en`, default):

1. **0:00 to 0:30: Staff-only posture, trilingual parity, and 3 QGIS GeoJSON layers (`Tab 1`).**
   - Show the header badge `Internal Municipal Staff Portal Only (No Public App in v1)`, live Cadastre Integrity KPI strip, and click header language pills across **EN**, **MK** (`Македонски`), and **SQ** (`Shqip`).
   - Point out Cadastre version `v1`, the three separate QGIS RFC 7946 GeoJSON buttons (**Cadastre GeoJSON**, **Obligations GeoJSON**, **Priority GeoJSON**), and click **Audit Log** to show the append-only audit drawer.
2. **0:30 to 1:15: Extraction, fail-closed PII redaction, parcel collision, and CAD license boundary (`Tab 1`).**
   - Click **Test DWG -> 415 GPL Block** to show immediate HTTP 415 rejection of GPL/proprietary DWG, and **Demo DXF (MIT ezdxf)** to show experimental DXF extraction.
   - Click **Sample: Ambiguous KP 1234/1 (Missing KO)** and click **Extract & Match Against Cadastre**.
   - Show three deterministic outputs on screen: private investor name and EMBG replaced by `[REDACTED_INVESTOR]` / `[REDACTED_EMBG]`, `липа` normalized to `Tilia spp.` with `94.25 cm -> 30.0 cm DBH`, and red `ambiguous_parcel` banner listing both `КО Карпош 1` and `КО Центар 1`.
3. **1:15 to 2:05: Hard governance gates (403, 422), outbox badge, and partial verification (`Tab 1` + `Tab 3`).**
   - Switch role dropdown to `gis_planner` and click **Approve & Commit** -> live **HTTP 403** error; Cadastre stays `v1`.
   - Switch back to `cadastre_approver` and click **Approve & Commit** -> live **HTTP 422** error (`ambiguous_parcel` unresolved); Cadastre stays `v1`.
   - Click candidate chip `КО Карпош 1 / KP 1234/1`, click **Save Edit & Re-Match** (`ambiguous_parcel` clears), then click **Approve & Commit** -> **HTTP 200**, Cadastre increments to `v2`, and proposal header displays `Chat index: indexed`.
   - Switch to **Tab 3 (Planting Obligations Register)** to show the newly approved 6 replacement trees under status `planned` with `Excluded from Official Cadastre`. Then locate the seeded `executed` 5-tree past-due obligation **`OBL-SEED-CENT-003`** (permit **`SKP-2025-0204`**) and submit partial field verification (`3 of 5 verified, 2 remaining`) so it remains **`overdue`** and never hides a planting shortfall.
4. **2:05 to 2:40: `EPSG:32634` spatial map and reviewed GENIE.AI chat (`Tab 2`).**
   - Click preset **Karpoš 1 (KP 1234/1)** or click a marker on the interactive SVG map -> radius query displays nearby active trees and the newly approved 6-tree obligation.
   - Click **Ask GENIE.AI About This Site** -> chat streams a grounded answer (`Mode: local-grounded`) citing approved redacted records (`review_status_approved`) with clickable citation drawer showing both English SSOT and Macedonian text.
5. **2:40 to 3:00: Optional 10-municipality UHI overview (`Tab 4`).**
   - Open **Tab 4** showing all 10 Skopje municipalities ranked by synthetic UHI + low canopy + overdue obligations (`Чаир`/`Çair` and `Центар`/`Qendër` at top), pointing out the explicit `synthetic_demo_layers` badge pending Phase 2 municipal GIS data.
