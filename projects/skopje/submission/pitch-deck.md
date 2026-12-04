# Phase 3 Pitch Deck and Live Demo Script: Skopje

**Use case:** Skopje, North Macedonia (Green Infrastructure AI Assistant)
**Format:** 10-slide presentation + 3-minute live demo running on the real GENIE.AI + OPEA stack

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
- Three concrete risks threaten canopy integrity: missing `КО` parcel collisions (`КП 1234/1`), paper-tree greenwashing when planned replacements inflate live tree totals, and unredacted private investor PII in permit files.

### Slide 3. Design rule 1: A planned tree is not a Cadastre tree
- Official Green Cadastre (`cadastre_trees`, `cadastre_zones`) stores executed and field-verified facts only (`PROVEN`).
- Compensatory planting commitments live in a separate Obligations Register (`planned -> executed -> verified / overdue`) (`PROVEN`).
- Planned trees enter `/api/domain/skopje/cadastre/export.geojson` only after an authorized approver confirms field verification.

### Slide 4. Design rule 2: Strict human governance and zero silent mutations
- `city.manifest.json` configures `approver_roles: ["cadastre_approver"]` (adaptable in Phase 2 without code changes, `PHASE2_DATA`).
- Three hard approval gates leave Green Cadastre GeoJSON byte-identical on rejection (`PROVEN`):
  - HTTP 403 when `gis_planner` or `cadastre_reviewer` attempts `approve`
  - HTTP 422 when `ambiguous_parcel`, `low_confidence_ocr`, or undeclared CRS remains unresolved
  - HTTP 409 when `expected_cadastre_version` is stale
- Approval commits Cadastre and Obligation updates only; the system never issues permitting or enforcement orders.

### Slide 5. Architecture on ITU GENIE.AI and OPEA
- Non-forking overlay over pinned upstream GENIE.AI commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`PROVEN`).
- Upstream contribution: patched `language_registry.json` adding Macedonian (`mk`), Albanian (`sq`), Serbian (`sr`), and Ukrainian (`uk`) (`PROVEN`).
- Enforces `okf.mode: "okf_only"`, `authorized_graphs: ["OKF_skopje_v1"]`, `required_chat_labels: ["review_status_approved"]`, and `AND` label filtering so unreviewed permits never appear in `/api/chat` (`PROVEN`).
- Permissive production Compose (`infra/genie-ai/docker-compose.override.yaml`): `arangodb:3.11.14`, `ibm-granite/granite-4.1-8b`, `bge-large-en-v1.5`, `bge-reranker-v2-m3`, Keycloak 26.1, VictoriaMetrics, VictoriaTraces.

### Slide 6. Macedonian and Albanian domain precision (`EntityGlossary`)
- Trilingual UI and `EntityGlossary` (`mk`, `sq`, `en`) fold diacritics and scripts so Albanian `Çair`, Latin `Čair`, and Cyrillic `Чаир` resolve to `SKP-MUN-CAIR` (`PROVEN`).
- Strict botanical genus discipline: `липа` stays `Tilia spp.`, `платан`/`rrapi` stays `Platanus spp.`, while `чинар` resolves to `Platanus orientalis` (`PROVEN`).
- Deterministic forestry math: trunk circumference `94.25 cm` converts to `30.0 cm` DBH (`C / pi`) (`PROVEN`).
- Dynamic CRS transforms (`EPSG:6316`, `EPSG:32634`, `EPSG:4326`) via MIT `pyproj` with zero LGPL `shapely` (`PROVEN`).

### Slide 7. Privacy, deduplication, and CAD licensing honesty
- Investor personal names and 13-digit EMBG IDs are redacted prior to storage and GENIE.AI indexing (`PROVEN`).
- Submitting a scanned PDF and a DOCX of the same `(permit_no, issuing_authority)` merges artifacts instead of double-counting removals (`PROVEN`).
- Proprietary `.dwg` files return HTTP 415 (no GPL LibreDWG or proprietary ODA); `.dxf` extraction via MIT `ezdxf` is explicitly flagged `experimental_cad_requires_representative_validation` (`PROVEN`).

### Slide 8. Spatial radius lookup and 10-municipality UHI overview
- `GET /api/domain/skopje/spatial/near?lon&lat&r` computes exact metric distances (`haversine_m`) and links nearby obligations and approved `document_id`s directly into GENIE.AI chat (`PROVEN` + `BUILT_SYNTHETIC`).
- Optional Tab 4 joins live Cadastre and Obligations with 10-municipality Urban Heat Island (`+C`) and Biotope canopy layers, explicitly badged `synthetic_demo_layers` pending Phase 2 municipal GIS exports (`BUILT_SYNTHETIC` / `PHASE2_DATA`).

### Slide 9. Live demo summary (3 minutes)
- Unauthenticated request blocked with HTTP 401 (`staff_only`).
- Ambiguous `КП 1234/1` Macedonian permit extracted with investor PII redacted, `Tilia spp.` genus preserved, and `30.0 cm` DBH computed.
- Live 403 (`gis_planner`), 422 (missing `КО`), edit to `КО Карпош 1`, 409 (stale version), and 200 approval writing planned trees strictly to Obligations Register while making the reviewed permit citable in `/api/chat`.

### Slide 10. Phase 2 to Phase 4 pilot plan ($10K + $30K, zero profit)
- Phase 2 Co-Design Sprint: confirm approving role in `city.manifest.json`, replace synthetic `SKP-TREE-*` and UHI fixtures with live municipal exports, validate OCR and DXF on real City of Skopje files (`PHASE2_DATA`).
- Phase 3 ($10,000 USD): deploy sovereign GPU GENIE.AI stack, calibrate `mk`/`sq` translation and QGIS export.
- Phase 4 (up to $30,000 USD through 31 December 2027): 10-municipality staff rollout, measurable KPI evaluation (`PHASE4_PILOT`), and full municipal IT handover.

---

## 3-minute live demo script

Run locally on ports `8103` (OPEA), `3103` (BFF), and `5103` (Vue 3 staff portal):

1. **0:00 to 0:30: Staff-only posture and trilingual switch (`Tab 1`).**
   - Show the header badge `Internal Municipal Staff Portal Only (No Public App in v1)` and switch interface language between `Македонски (mk)`, `Shqip (sq)`, and `English (en)`.
   - Point out Cadastre version `v1` and click **Download GeoJSON (RFC 7946)** to show official baseline trees.
2. **0:30 to 1:15: Extraction, PII redaction, and parcel collision (`Tab 1`).**
   - Click **Sample: Ambiguous KP 1234/1 (Missing KO)** and click **Extract & Match Against Cadastre**.
   - Show three deterministic outputs on screen: private investor name and EMBG replaced by `[REDACTED_INVESTOR]` / `[REDACTED_EMBG]`, `липа` normalized to `Tilia spp.` with `94.25 cm -> 30.0 cm DBH`, and red `ambiguous_parcel` banner listing both `КО Карпош 1` and `КО Центар 1`.
3. **1:15 to 2:00: Hard governance gates (403, 422) and anti-greenwashing commit (`Tab 1` + `Tab 3`).**
   - Switch role dropdown to `gis_planner` and click **Approve & Commit** -> live **HTTP 403** error; Cadastre stays `v1`.
   - Switch back to `cadastre_approver` and click **Approve & Commit** -> live **HTTP 422** error (`ambiguous_parcel` unresolved); Cadastre stays `v1`.
   - Click candidate chip `КО Карпош 1 / KP 1234/1`, click **Save Edit & Re-Match** (`ambiguous_parcel` clears), then click **Approve & Commit** -> **HTTP 200**, Cadastre increments to `v2`.
   - Switch to **Tab 3 (Planting Obligations Register)** to show the 6 replacement trees recorded under status `planned` with tag `Excluded from Official Cadastre`.
4. **2:00 to 2:40: Spatial radius lookup and reviewed GENIE.AI chat (`Tab 2`).**
   - Click preset **Karpoš 1 (KP 1234/1)** -> radius query displays nearby active trees and the newly approved 6-tree obligation.
   - Click **Ask GENIE.AI About This Site** -> chat streams a grounded answer citing the newly approved redacted permit (`review_status_approved`) with clickable citation drawer showing both English SSOT and Macedonian text.
5. **2:40 to 3:00: Optional 10-municipality UHI overview (`Tab 4`).**
   - Open **Tab 4** showing all 10 Skopje municipalities ranked by synthetic UHI + low canopy + overdue obligations (`Чаир`/`Çair` and `Центар`/`Qendër` at top), pointing out the explicit `synthetic_demo_layers` badge pending Phase 2 municipal GIS data.
