# Narrative proposal: Skopje Green Infrastructure AI Assistant

**Use case:** Skopje, North Macedonia (Green Infrastructure AI Assistant)
**Primary municipal host:** PE Parks and Greenery (`ЈП Паркови и зеленило`) and City of Skopje (`Град Скопје`) GIS, urban planning, and permitting staff
**Submission license:** Apache License 2.0 (all code, templates, and permissive third-party dependencies)

## Claims honesty legend

Every factual claim in this dossier carries one explicit tag:

- `PROVEN`: Verified by a concrete file path, automated test, or live command output in this repository.
- `BUILT_SYNTHETIC`: Implemented and running end-to-end on synthetic municipal fixtures explicitly labelled as demonstration data.
- `PHASE2_DATA`: Depends on municipal data exports, file samples, CRS parameters, or governance role confirmation during the Phase 2 Co-Design Sprint.
- `PHASE4_PILOT`: Outcome or workload metric to be measured only during live piloting through 31 December 2027 (no fabricated baseline or percentage reduction claims appear here).

---

## 1. Use case alignment (20%)

### The operational problem in Skopje

Skopje sits in a valley basin subject to high summer urban heat and fragmented urban greenery governance across the City of Skopje (`Град Скопје`) and 10 constituent municipalities (`Центар`, `Карпош`, `Аеродром`, `Кисела Вода`, `Чаир`, `Гази Баба`, `Бутел`, `Ѓорче Петров`, `Сарај`, `Шуто Оризари`). Green Cadastre specialists such as Elena at PE Parks and Greenery receive construction permits, tree-removal approvals, landscaping plans, Detailed Urban Plans (`ДУП`), and Bills of Quantities (`предмер-пресметка`) as heterogeneous PDFs, scanned images, Word documents, Excel sheets, and CAD exports.

Four concrete failure modes break Green Cadastre accuracy today:

1. **Fragmented, multi-format records:** Tree counts, trunk circumferences, species names, and replacement planting commitments sit inside unstructured permit attachments rather than structured GIS tables.
2. **Parcel identifier collisions across municipalities:** Cadastral parcel numbers (`КП`) repeat across Cadastral Municipalities (`КО`). A permit referencing `КП 1234/1` without specifying `КО Карпош 1` or `КО Центар 1` can corrupt the wrong neighborhood in GIS if matched silently.
3. **Greenwashing via premature Cadastre writes:** If planned compensatory plantings from a permit are written directly into active Green Cadastre tree counts before saplings are actually planted and verified on site, municipal canopy reports overstate real shade in dense neighborhoods where residents such as Vesna live.
4. **Cross-language and taxonomic drift:** Staff work in Macedonian (`mk`, Cyrillic and Latin), Albanian (`sq`, co-official across municipalities such as `Чаир`/`Çair` and `Сарај`), and English technical terms (`en`). Naive translation corrupts municipality names or silently upgrades generic permit labels (`липа` to `Tilia tomentosa`, or `платан` to `Platanus orientalis`).

### Direct alignment with Skopje MVP and optional capabilities

Our system is strictly an internal staff tool (`access_mode: "staff_only"` in `projects/skopje/city.manifest.json`, `PROVEN`). Version 1 includes no public-facing portal, matching the Skopje challenge brief. Residents benefit indirectly through higher-integrity canopy inventories and visible tracking of overdue replacement plantings.

| Challenge requirement | Implemented component | Verification status |
| --- | --- | --- |
| Document extraction (PDF, DOCX, XLSX, scanned OCR hook, experimental DXF) | `POST /api/domain/skopje/documents/extract` in `projects/skopje/backend/app.py` and `domain.py` | `PROVEN` (automated DOCX/XLSX/DXF/DWG/OCR tests) |
| Location matching and proposed GIS updates with uncertainty flags | `POST /api/domain/skopje/extractions/{id}/match` with dynamic `pyproj` CRS reading and `(КО, КП)` collision detection | `PROVEN` + `BUILT_SYNTHETIC` |
| Expert review workflow with edit, reject, and role-gated approval | `POST /api/domain/skopje/proposals/{id}/decision` enforcing HTTP 403, 409, and 422 gates with byte-identical Cadastre on failure | `PROVEN` |
| Plain-language query over Green Cadastre and reviewed documents | Unchanged GENIE.AI `/api/chat` gated to `review_status_approved` plus deterministic `GET /api/domain/skopje/spatial/near` | `PROVEN` + `BUILT_SYNTHETIC` |
| Separate compensatory planting accountability | `GET /api/domain/skopje/obligations` and `POST /api/domain/skopje/obligations/{id}/status` (`planned -> executed -> verified`) | `PROVEN` + `BUILT_SYNTHETIC` |
| Optional 10-municipality cumulative impact and UHI view | `GET /api/domain/skopje/analytics/cumulative-impact` and Tab 4 SVG chart badged `synthetic_demo_layers` | `BUILT_SYNTHETIC` (`PHASE2_DATA` for real GIS layers) |

---

## 2. Impact potential (25%)

### Tangible value for municipal staff and indirect value for residents

- **Preventing silent GIS corruption (`PROVEN`):** Every extracted permit passes through deterministic parcel validation, PII redaction, permit deduplication on `(permit_no, issuing_authority)`, and optimistic concurrency control (`expected_cadastre_version`). Rejections on HTTP 403, 409, or 422 leave `/api/domain/skopje/cadastre/export.geojson` byte-identical.
- **Eliminating paper-tree greenwashing (`PROVEN`):** Approved tree removals immediately update active tree status in the official Green Cadastre, whereas compensatory planting obligations enter the separate Obligations Register with status `planned` and due dates. Trees join the official Green Cadastre only after field verification (`status: "verified"`) by an authorized approver.
- **Trilingual operational parity (`PROVEN`):** Because Macedonian (`mk`) and Albanian (`sq`) are missing from upstream ITU GENIE.AI `language-registry.json`, our overlay ships the upstream-compatible language registry patch (`packages/genie-overlay/genie_overlay/data/language_registry.json`) and a trilingual Vue 3 UI (`projects/skopje/frontend/src/locales.ts`) plus `EntityGlossary` folding across Macedonian Cyrillic, Macedonian Latin, and Albanian.
- **Open-source reuse across Western Balkan municipalities (`PROVEN`):** Every dependency is Apache 2.0, MIT, BSD, or PSF-2.0. Any municipality maintaining a Green Cadastre in QGIS or PostGIS can adopt the RFC 7946 GeoJSON export, the `EntityGlossary` pattern, and the upstream GENIE.AI language patch.

### Honest pilot outcome metrics (`PHASE4_PILOT`)

We do not claim fabricated time savings prior to municipal deployment. During Phase 4 piloting with PE Parks and Greenery and City of Skopje staff, we will measure:

1. Median staff minutes from permit receipt to reviewed Green Cadastre proposal (`PHASE4_PILOT`).
2. Share of incoming tree-removal permits matched to verified `(КО, КП)` parcels and entered into the Obligations Register within 10 working days (`PHASE4_PILOT`).
3. Reviewer override rate per extracted field (species, DBH, removal count, due date, parcel) stratified by document type (`PDF text`, `scanned OCR`, `DOCX`, `XLSX`, `DXF`) (`PHASE4_PILOT`).
4. Share of overdue compensatory planting obligations surfaced during quarterly planning reviews in high-heat municipalities (`PHASE4_PILOT`).

---

## 3. Team capability (20%)

> Note per Official Rules Section 16(B): This repository and dossier contain no personal identifying information. Complete the `[FILL_IN]` slots below in the private IEEE Funding Portal application form only.

- **Team size and eligibility:** `[FILL_IN: 2 to 4 individuals aged 18+, confirming no corporate entity membership and single-city participation under Official Rules Sections 7 and 8]`
- **Core technical roles:**
  - **Lead AI & GENIE.AI Systems Engineer:** `[FILL_IN: relevant experience with FastAPI, OPEA/RAG pipelines, ArangoDB or hybrid search, and open-source LLM serving]`
  - **GIS & Geospatial Data Engineer:** `[FILL_IN: relevant experience with QGIS, EPSG:6316 / EPSG:32634 coordinate transforms, GeoJSON, cadastral data modeling, and DXF validation]`
  - **Frontend & Accessibility Engineer:** `[FILL_IN: relevant experience with Vue 3, TypeScript, WCAG 2.1 AA internal staff tools, and multilingual UX]`
  - **Municipal Domain & Ethics Lead (optional 4th member):** `[FILL_IN: experience with Western Balkan municipal workflows, Macedonian/Albanian terminology, or public-sector data governance]`
- **Portfolio and proof of execution (`PROVEN`):** The standalone exported Skopje repository (`bun scripts/export-city.ts skopje`) delivers working Python OPEA/FastAPI code, the shared Bun BFF, a built Vue 3 staff SPA, 10 passing automated decision-rule tests, and a verified live smoke run.
- **Readiness for Phase 2 Co-Design Sprint (`PHASE2_DATA`):** The team is ready to work directly with PE Parks and Greenery and City of Skopje GIS staff to validate real permit scans, confirm the exact Green Cadastre schema and tree ID format, verify the approving role in `city.manifest.json`, and calibrate CRS transforms against real municipal shapefiles or GeoJSON exports.

---

## 4. Technical approach (35%)

### Architecture built on ITU GENIE.AI and OPEA

The application layers three additive, non-forking components on top of pinned upstream ITU GENIE.AI commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`PROVEN`):

1. **GENIE.AI OPEA Overlay (`packages/genie-overlay` + `projects/skopje/backend/`):**
   - Exposes upstream-compatible `/v1/chatqna` (JSON and SSE streaming), `/v1/dataprep/*`, `/v1/retrieval`, `/v1/reranking`, `/v1/languages`, and `/v1/traces`.
   - Enforces English Single Source of Truth (`RETRIEVER_HYBRID_BM25_ANALYZER=text_en`) preceded by Skopje `EntityGlossary.protect()` so parcel keys (`КП 1234/1`), municipality names (`Чаир`/`Çair`), plan types (`ДУП` vs `ГУП`), and botanical names (`Tilia spp.`, `Platanus orientalis`) survive translation verbatim.
   - Configures `SQLiteHybridStore(..., filter_strategy="AND")` locally and ArangoDB 3.11 (Apache 2.0) in production Compose (`infra/genie-ai/docker-compose.override.yaml`) with `OKF_skopje_v1` and mandatory `review_status_approved` filtering.
2. **Manifest-Driven Shared Bun BFF (`packages/genie-bff`):**
   - Loads `projects/skopje/city.manifest.json`, enforces `staff_only` authentication (Keycloak OIDC JWKS in production, HS256 dev JWT locally), rejects unsupported locales with HTTP 400, injects `authorized_graph_names: ["OKF_skopje_v1"]`, `exclude_legacy: true`, and `required_chat_labels: ["review_status_approved"]`, and forwards W3C `traceparent` headers.
3. **Skopje Domain Engine (`projects/skopje/backend/domain.py` & `app.py`) and Vue 3 Staff Portal (`projects/skopje/frontend/`):**
   - **Document extraction (`POST /api/domain/skopje/documents/extract`):** Uses BSD-3-Clause `pypdf`, MIT `pdfplumber`, MIT `python-docx`, MIT `openpyxl`, MIT `ezdxf` (experimental DXF), and an optional Apache 2.0 Tesseract OCR subprocess hook. Rejects `.dwg` with HTTP 415. Redacts investor personal names and 13-digit EMBG IDs before persistence. Deduplicates permits by `(permit_no, issuing_authority)` so submitting a scanned PDF and a DOCX of the same permit merges artifacts without double-counting removals.
   - **Spatial matching and CRS handling (`POST /api/domain/skopje/extractions/{id}/match`):** Reads CRS dynamically (`EPSG:6316`, `EPSG:32634`, `EPSG:4326`) via MIT `pyproj` without LGPL `shapely`/`libgeos`. Blocks projected coordinates lacking a declared CRS (`undeclared_crs_requires_verification`) and flags missing-`КО` collisions (`ambiguous_parcel`).
   - **Gated Expert Review (`POST /api/domain/skopje/proposals/{id}/decision`):** Rejects unauthorized roles (`gis_planner`, `cadastre_reviewer`) on `approve` with HTTP 403, rejects unresolved `ambiguous_parcel` or unverified low-confidence OCR (`< 0.75`) with HTTP 422, and rejects stale `expected_cadastre_version` with HTTP 409. On HTTP 200 approval, commits executed/verified facts to the Cadastre, writes planned compensatory planting exclusively to the Obligations Register, increments `cadastre_version`, appends an immutable audit entry, and ingests the redacted reviewed permit into `OKF_skopje_v1` with `categoryLabels: ["review_status_approved"]`.
   - **Deterministic Spatial Radius Query and RFC 7946 Export:** `GET /api/domain/skopje/spatial/near?lon&lat&r` computes exact metric distances using pure-Python `haversine_m` and `point_in_polygon`, returning nearby trees, green zones, obligations, and approved `related_document_ids` for grounded chat follow-up. `GET /api/domain/skopje/cadastre/export.geojson` emits deterministic RFC 7946 GeoJSON compatible with QGIS.

### Honest engineering trade-offs and Phase 2 validation needs

- **CAD/DXF scope (`PHASE2_DATA`):** Real municipal CAD drawings vary widely in layer naming and block attribute conventions. Our MIT `ezdxf` parser handles `TEXT`, `MTEXT`, and `INSERT` block attributes and stamps every output `experimental_cad_requires_representative_validation` until tested on representative City of Skopje files in Phase 2.
- **Scanned Macedonian/Albanian OCR (`PHASE2_DATA`):** The codebase integrates an optional Apache 2.0 Tesseract hook (`mkd+sqi+eng`) and forces mandatory human verification whenever OCR confidence falls below 0.75 (`PROVEN`). Real scanned permit benchmarks require municipal samples in Phase 2.
- **GPU serving validation (`PHASE2_DATA`):** Production Compose (`infra/genie-ai/docker-compose.override.yaml`) targets Apache 2.0 `ibm-granite/granite-4.1-8b` on vLLM, MIT `BAAI/bge-large-en-v1.5`, Apache 2.0 `BAAI/bge-reranker-v2-m3`, and Apache 2.0 `arangodb:3.11.14`. Full GPU container booting was not executed on this local developer workstation and will be benchmarked on a Linux GPU host in Phase 3.
