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
3. **Greenwashing via premature Cadastre writes:** If planned compensatory plantings from a permit are written directly into active Green Cadastre tree counts before saplings are actually planted and verified on site (or if a partial planting of 3 out of 5 past-due trees clears an overdue obligation), municipal canopy reports overstate real shade in dense neighborhoods where residents such as Vesna live.
4. **Cross-language and taxonomic drift:** Staff work in Macedonian (`mk`, Cyrillic and Latin), Albanian (`sq`, co-official across municipalities such as `Чаир`/`Çair` and `Сарај`), and English technical terms (`en`). Naive translation corrupts municipality names or silently upgrades generic permit labels (`липа` to `Tilia tomentosa`, or `платан` to `Platanus orientalis`).

### Direct alignment with Skopje MVP and optional capabilities

Our system is strictly an internal staff tool (`access_mode: "staff_only"` in `projects/skopje/city.manifest.json`, `PROVEN`). Version 1 includes no public-facing portal, matching the Skopje challenge brief. Residents benefit indirectly through higher-integrity canopy inventories and visible tracking of overdue replacement plantings.

| Challenge requirement | Implemented component | Verification status |
| --- | --- | --- |
| Document extraction (PDF, DOCX, XLSX, `pypdfium2` + optional Tesseract OCR, experimental DXF) | `POST /api/domain/skopje/documents/extract` in `projects/skopje/backend/app.py` and `domain.py` | `PROVEN` (DOCX/XLSX/DXF/DWG/PII tests; OCR gate tested via confidence fixture; real scanned benchmarks are `PHASE2_DATA`) |
| Location matching and proposed GIS updates with uncertainty flags | `POST /api/domain/skopje/extractions/{id}/match` with dynamic `pyproj` CRS reading, Roman-numeral KO normalization, and `(КО, КП)` collision detection | `PROVEN` + `BUILT_SYNTHETIC` |
| Expert review workflow with edit, reject, and role-gated approval | `POST /api/domain/skopje/proposals/{id}/decision` enforcing HTTP 403, 409, and 422 gates with byte-identical Cadastre on failure + transactional chat-index outbox | `PROVEN` |
| Plain-language query over Green Cadastre and reviewed documents | Unchanged GENIE.AI `/api/chat` gated to `review_status_approved` + `masked_document_ids_provider`, paired with deterministic `EPSG:32634` polygon-edge `GET /spatial/near` | `PROVEN` + `BUILT_SYNTHETIC` |
| Separate compensatory planting accountability | `GET /api/domain/skopje/obligations` and `POST /obligations/{id}/status` (`planned -> executed -> verified`, partial-overdue shortfall tracking) + `/obligations/export.geojson` | `PROVEN` + `BUILT_SYNTHETIC` |
| Optional 10-municipality cumulative impact and UHI view | `GET /analytics/cumulative-impact`, `/analytics/priority-greening.geojson`, and Tab 4 SVG chart badged `synthetic_demo_layers` | `BUILT_SYNTHETIC` (`PHASE2_DATA` for real GIS layers) |

### UNDP Strategic Objectives & UN SDG alignment (Official Slide 7)

This solution directly advances the IEEE HT x UNDP GenAI for Good Strategic Framework:
- **UN SDGs:** **SDG 11.7** (universal access to safe, inclusive urban green spaces prioritized where heat stress is worst, e.g., `Чаир`/`Çair` at `+4.2°C`, `11.6%` canopy) and **SDG 15 / 16.6** (transparent urban forestry governance with anti-greenwashing accountability).
- **UNDP Strategic Objectives & Accelerators:** *Healthy planet* (field-verified canopy expansion), *Effective governance* (3-role Keycloak RBAC + fail-closed PII + immutable audit log), and the *Digital & AI transformation* accelerator (100% Apache-2.0 sovereign GIS & GENIE.AI stack).

![Skopje 10-Municipality Urban Heat Island & Biotope Canopy Priority](assets/uhi-priority-ranking-chart.svg)

![Skopje Spatial CRS, Botanical Normalization & CAD Guardrails](assets/spatial-crs-botany-card.svg)

---

## 2. Impact potential (25%)

### Tangible value for municipal staff and indirect value for residents

- **Preventing silent GIS corruption (`PROVEN`):** Every extracted permit passes through deterministic parcel validation, fail-closed Macedonian and Albanian PII redaction, permit deduplication on `(permit_no, issuing_authority)`, and optimistic concurrency control (`expected_cadastre_version`). Rejections on HTTP 403, 409, or 422 leave `/api/domain/skopje/cadastre/export.geojson` byte-identical.
- **Eliminating paper-tree greenwashing (`PROVEN`):** Approved tree removals immediately update active tree status in the official Green Cadastre, whereas compensatory planting obligations enter the separate Obligations Register with status `planned` and due dates. Trees join the official Green Cadastre only after field verification (`status: "verified"`) by an authorized approver; partially verified past-due obligations (`3 of 5 verified, 2 still owed`) remain `effective_status: "overdue"` and count the shortfall in `overdue_obligation_trees`.
- **Trilingual operational parity (`PROVEN`):** Because Macedonian (`mk`) and Albanian (`sq`) are missing from upstream ITU GENIE.AI `language-registry.json`, our repository ships the verified upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`) and a fully localized trilingual Vue 3 UI (`projects/skopje/frontend/src/locales.ts`) plus `EntityGlossary` folding across Macedonian Cyrillic, Macedonian Latin, and Albanian.
- **Open-source reuse across Western Balkan municipalities (`PROVEN`):** Every dependency is Apache 2.0, MIT, BSD, or PSF-2.0. Any municipality maintaining a Green Cadastre in QGIS or PostGIS can adopt the 3 separate RFC 7946 GeoJSON exports (Cadastre, Obligations, Priority Greening), the `EntityGlossary` pattern, and the upstream GENIE.AI language patch.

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
- **Portfolio and proof of execution (`PROVEN`):** The standalone Apache 2.0 Skopje repository delivers working Python OPEA/FastAPI code, the shared Bun BFF, a built Vue 3 staff SPA, **25 standalone pytest tests** (14 Skopje domain + 11 shared GENIE.AI overlay) plus **3 Bun BFF contract tests**, and a verified local live OPEA + BFF HTTP smoke run.
- **Readiness for Phase 2 Co-Design Sprint (`PHASE2_DATA`):** The team is ready to work directly with PE Parks and Greenery and City of Skopje GIS staff to validate real permit scans, confirm the exact Green Cadastre schema and tree ID format, verify the approving role in `city.manifest.json`, and calibrate CRS transforms against real municipal shapefiles or GeoJSON exports.

---

## 4. Technical approach (35%)

### Architecture built on wire-compatible ITU GENIE.AI and OPEA

The application pairs a wire-compatible GENIE.AI overlay (`packages/genie-overlay`, `packages/genie-bff`, `packages/genie-ui`) with verified additive artifacts targeting pinned upstream ITU GENIE.AI commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`PROVEN`):

1. **GENIE.AI OPEA Overlay (`packages/genie-overlay` + `projects/skopje/backend/`):**
   - Exposes wire-compatible `/v1/chatqna` (JSON and SSE streaming), `/v1/dataprep/*`, `/v1/retrieval`, `/v1/reranking`, `/v1/translate/markdown`, `/v1/languages`, and `/v1/traces`.
   - Enforces English Single Source of Truth (`RETRIEVER_HYBRID_BM25_ANALYZER=text_en`) preceded by Skopje `EntityGlossary.protect()` so parcel keys (`КП 1234/1`), municipality names (`Чаир`/`Çair`), plan types (`ДУП` vs `ГУП`), and botanical names (`Tilia spp.`, `Tilia cordata`, `Platanus orientalis`, `Populus spp.`) survive translation verbatim.
   - Configures `SQLiteHybridStore(..., filter_strategy="AND")` locally and ArangoDB `3.11.14` (Apache 2.0) in production Compose (`infra/genie-ai/docker-compose.override.yaml`) with `OKF_skopje_v1`, mandatory `review_status_approved` filtering, and `masked_document_ids_provider` backed by a transactional `skopje_index_outbox` so retracted documents stay hidden from chat even during store outages.
2. **Manifest-Driven Shared Bun BFF (`packages/genie-bff`):**
   - Loads `projects/skopje/city.manifest.json`, enforces fail-closed `GENIE_AUTH_MODE`, `city_scope` claim matching, and `staff_only` authentication (Keycloak `26.8.2` OIDC JWKS in production, HS256 dev JWT locally), rejects unsupported locales with HTTP 400 on chat and translation, injects `authorized_graph_names: ["OKF_skopje_v1"]`, `exclude_legacy: true`, and `required_chat_labels: ["review_status_approved"]`, and forwards W3C `traceparent` headers.
3. **Skopje Domain Engine (`projects/skopje/backend/domain.py` & `app.py`) and Vue 3 Staff Portal (`projects/skopje/frontend/`):**
   - **Document extraction (`POST /api/domain/skopje/documents/extract`):** Uses BSD-3-Clause `pypdf`, MIT `pdfplumber`, MIT `python-docx`, MIT `openpyxl`, MIT `ezdxf` (experimental DXF), and `pypdfium2` (Apache-2.0/BSD-3-Clause) zero-GPL PDF rasterization paired with optional Apache 2.0 Tesseract (`mkd+sqi+eng`). Rejects `.dwg` with HTTP 415. Fail-closed PII redaction strips private investor/applicant names (Macedonian definite forms, ALL-CAPS, extended Latin, Albanian `Kërkuesi`/`Pala`, `семејство`, initials, and unlabeled personal name pairs guarded by a word-boundary public-institution/street/botanical allowlist), spaced/unspaced 13-digit EMBG IDs, ID card numbers, emails, phones, and private residential addresses before persistence and refuses `verify_pii_redacted` or approval (HTTP 422 `RESIDUAL_PII_STILL_PRESENT`) until residual PII is scrubbed; obligation verification notes also reject PII with HTTP 422 `PII_IN_FIELD_NOTE` before mutating SQLite. Refused permits (`Не се одобрува`, `refuzohet`, `denied`) flag `refused_permit_no_cadastre_removal` with zero removals; deduplication merges `(permit_no, issuing_authority)` artifacts without double-counting; and removal permits with zero extracted removals raise blocking `removal_permit_zero_removals_extracted`.
   - **Spatial matching and CRS handling (`POST /api/domain/skopje/extractions/{id}/match`):** Reads CRS dynamically (`EPSG:6316`, `EPSG:32634`, `EPSG:4326`) via MIT `pyproj` without LGPL `shapely`/`libgeos`. Normalizes Roman-numeral and compact `КО` designations (`Карпош I` -> `karpos 1`, `ко центар1` -> `centar 1`), converts meter or centimeter trunk circumferences locally per removal (`DBH = C / pi`, flagging `> 350 cm` and `> 1099 cm` implausible measurements), blocks projected coordinates lacking a declared CRS (`undeclared_crs_requires_verification`), and flags missing-`КО` collisions (`ambiguous_parcel`).
   - **Gated Expert Review & Transactional Outbox (`POST /api/domain/skopje/proposals/{id}/decision`):** Rejects unauthorized roles (`gis_planner`, `cadastre_reviewer`) on `approve` with HTTP 403, rejects unresolved `ambiguous_parcel`, `pii_manual_review_required`, `refused_permit_no_cadastre_removal`, `removal_permit_zero_removals_extracted`, or unverified low-confidence OCR (`< 0.75`) with HTTP 422, and rejects stale `expected_cadastre_version` with HTTP 409. On HTTP 200 approval, commits executed/verified facts to the Cadastre, writes planned compensatory planting exclusively to the Obligations Register, increments `cadastre_version`, appends an immutable audit entry, and enqueues transactional indexing into `OKF_skopje_v1` with `categoryLabels: ["review_status_approved"]` (`POST /admin/reconcile-outbox`, restricted to reviewer/approver/admin roles, retries any `pending_retry` items).
   - **Deterministic `EPSG:32634` Spatial Lookup and 3 QGIS RFC 7946 GeoJSON Layers:** `GET /api/domain/skopje/spatial/near?lon&lat&r` computes projected `EPSG:32634` polygon-edge distances (handling interior polygon holes, reporting exact `distance_method`: `inside_polygon`, `EPSG:32634_polygon_edge`, or `centroid_fallback`) and exposes nearby trees, green zones, obligations, and approved `related_document_ids`. Clicking "Ask GENIE.AI About This Site" sends a natural-language site query mentioning nearby permit IDs and coordinates through `/api/chat` (gated by `review_status_approved` and `OKF_skopje_v1`, rather than hard-scoping retrieval to a document-ID allowlist). Three separate RFC 7946 GeoJSON endpoints export official Cadastre (`/cadastre/export.geojson`), Compensatory Obligations (`/obligations/export.geojson`), and Priority Greening (`/analytics/priority-greening.geojson`) for direct QGIS layering.

### Honest engineering trade-offs and Phase 2 validation needs

- **CAD/DXF scope (`PHASE2_DATA`):** Real municipal CAD drawings vary widely in layer naming and block attribute conventions. Our MIT `ezdxf` parser handles `TEXT`, `MTEXT`, and `INSERT` block attributes and stamps every output `experimental_cad_requires_representative_validation` until tested on representative City of Skopje files in Phase 2.
- **Scanned Macedonian/Albanian OCR (`PHASE2_DATA`):** The codebase integrates `pypdfium2` zero-GPL rasterization plus optional Apache 2.0 Tesseract (`mkd+sqi+eng`) and forces mandatory human verification whenever OCR confidence falls below 0.75 (`PROVEN` gate tested via confidence fixture override). Real scanned permit OCR accuracy requires municipal samples in Phase 2.
- **GPU serving & ArangoDB 3.11 validation (`PROVEN` Compose layering; Phase 3 / `PHASE4_PILOT` live GPU boot):** `infra/genie-ai/docker-compose.override.yaml` layers cleanly over upstream Compose (`docker compose config --images` verified, joining city services to `genieai_network`), pinning `arango-vector-db` to `arangodb:3.11.14` (with a 5,000-chunk bounded dense scan cap) alongside `ibm-granite/granite-4.1-8b` (`vllm/vllm-openai:v0.29.0`), `BAAI/bge-large-en-v1.5`, `BAAI/bge-reranker-v2-m3`, `quay.io/keycloak/keycloak:26.8.2`, `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, and `victoriametrics/victoria-traces:v0.9.2`. Full GPU container booting has NOT been executed locally and will be benchmarked on a Linux GPU host in Phase 3.
