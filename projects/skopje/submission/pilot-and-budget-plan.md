# Pilot Roadmap and Non-Profit Budget Plan: Skopje

**Use case:** Skopje, North Macedonia (Green Infrastructure AI Assistant)
**Funding framework (Official Rules Sections 1 and 13):**
- Phase 3 Prototype Grant (Finalists): **$10,000 USD** fixed grant
- Phase 4 Innovation Award (Winner): up to **$30,000 USD** for live piloting through **31 December 2027**
- Total ceiling for a winning team: **$40,000 USD**, strictly non-profit, covering cloud/GPU compute, travel for co-design and training, data preparation, evaluation, and open-source operational tools.

---

## 1. Phased delivery roadmap (Official Slide 15 schedule: Phase 2 through 31 December 2027)

![Skopje Delivery Roadmap & Zero-Profit Budget ($40K)](assets/roadmap-budget-chart.svg)

### Phase 2: Use Case Sprint with PE Parks and Greenery and City of Skopje (February – March 2027, `PHASE2_DATA`)

No grant disbursement occurs in Phase 2. The sprint resolves five open technical and governance inputs needed before live municipal data enters the system:

1. **Confirm approving authority:** Validate whether final Green Cadastre approval sits with PE Parks and Greenery, City of Skopje GIS/Planning, or joint sign-off, and update `approver_roles` in `projects/skopje/city.manifest.json` plus Keycloak realm bindings (`PHASE2_DATA`).
2. **Validate official Green Cadastre schema and CRS:** Replace synthetic `SKP-TREE-*` placeholders and parcel fixtures with the real municipal export schema, tree ID format, and exact CRS transformation parameters (confirming `EPSG:6316` vs `EPSG:32634` datum shift accuracy on real reference control points) (`PHASE2_DATA`).
3. **Collect representative permit and CAD corpus:** Gather anonymized sample sets of searchable PDFs, scanned Macedonian/Albanian permits, DOCX decisions, XLSX Bills of Quantities (`предмер-пресметка`), and DXF CAD plans to benchmark `pypdfium2` + Tesseract OCR accuracy and validate or scope out experimental `ezdxf` layer parsing (`PHASE2_DATA`).
4. **Verify UHI and Biotope layer licensing:** Confirm municipal data-sharing terms for real Urban Heat Island and Biotope layers replacing `synthetic_demo_layers` in Tab 4 (`PHASE2_DATA`).
5. **Validate trilingual terminology & PII allowlist:** Review the 10-municipality `EntityGlossary`, `ДУП`/`ГУП` scope notices, PII redaction allowlist, and botanical taxon table (`Tilia spp.`, `Platanus spp.`, `Platanus orientalis`, `Populus spp.`, `Aesculus` vs `Castanea`) with PE Parks and Greenery arborists (`PHASE2_DATA`).

### Phase 3: Production-grade prototype (April – July 2027 · $10,000 USD fixed grant)

Deliverables within the Phase 3 window:

1. Deploy the full Apache 2.0 Docker Compose overlay (`infra/genie-ai/docker-compose.override.yaml`) on a sovereign European single-GPU Linux instance running `arangodb:3.11.14`, `vllm/vllm-openai:v0.29.0` (`ibm-granite/granite-4.1-8b`), TEI (`bge-large-en-v1.5` + `bge-reranker-v2-m3`), `quay.io/keycloak/keycloak:26.8.2` (with `city_scope` mapper), `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, and `victoriametrics/victoria-traces:v0.9.2`.
2. Benchmark Macedonian (`mk`) and Albanian (`sq`) query translation and extraction precision on real municipal sample permits gathered in Phase 2 (`PHASE2_DATA`).
3. Calibrate `pypdfium2` + Apache 2.0 Tesseract OCR (`mkd+sqi+eng`) confidence thresholds against real scanned permits and refine field-level reviewer correction UI.
4. Validate QGIS round-trip import of all 3 RFC 7946 GeoJSON layers (`/cadastre/export.geojson`, `/obligations/export.geojson`, `/analytics/priority-greening.geojson`) with PE Parks and Greenery GIS staff.
5. Prepare live Phase 3 pitch demo and submit `infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch` upstream to ITU GENIE.AI.

### Phase 4: Controlled municipal pilot & Solution Transfer (July – December 2027 · 6 months · up to $30,000 USD)

Phased to fit the remaining calendar window from Phase 3 selection through 31 December 2027:

1. **Stage 4.1 (Weeks 1 to 6: Pilot onboarding and parallel run):** Deploy strictly internal `staff_only` instance for PE Parks and Greenery and City of Skopje GIS staff in 2 to 3 initial priority municipalities (for example `Карпош`, `Центар`, `Чаир`). Run parallel verification comparing assistant-prepared proposals against existing manual Cadastre entry.
2. **Stage 4.2 (Mid-pilot: Citywide 10-municipality expansion):** Expand permit extraction, review queue, and Obligations Register tracking across all 10 constituent municipalities of the City of Skopje. Integrate real UHI and Biotope layers into Tab 4 once validated in Phase 2.
3. **Stage 4.3 (Final 2 months ending 31 December 2027: Operational handover and sustainability):** Deliver Macedonian, Albanian, and English operator runbooks, Keycloak administration guide, backup/restore procedures for ArangoDB 3.11 and SQLite domain tables (`city_domain_data`), and train municipal IT administrators to operate the open-source stack independently after 31 December 2027.

---

## 2. Transparent non-profit budget tables

All figures are non-profit direct cost estimates in USD with zero profit margin; core team engineering time beyond itemized direct expenses and specialist stipends is contributed unpaid. No commercial cloud vendor or contractor brands are locked in; compute runs on any European sovereign GPU cloud instance or on-premises municipal server.

### Phase 3 budget ($10,000 USD fixed grant)

| Line item | Cost (USD) | Scope and basis |
| --- | ---: | --- |
| Sovereign GPU cloud instance (1x 24 to 48 GB VRAM GPU + CPU/RAM for ArangoDB 3.11, TEI, Keycloak 26.8.2, VictoriaMetrics) | $2,600 | 3 to 4 months staging, load testing, and Macedonian/Albanian translation evaluation |
| OCR and document-extraction benchmark dataset preparation | $1,400 | Anonymization, ground-truth annotation of Phase 2 municipal permit samples (`PDF`, `DOCX`, `XLSX`, `DXF`), and Apache 2.0 test fixtures |
| GIS & CRS validation tooling and test hardware | $1,000 | Control-point verification for `EPSG:6316` / `EPSG:32634` transforms and 3-layer QGIS interoperability validation |
| On-site Skopje co-design workshop & staff usability sessions | $3,200 | Economy travel, local lodging, workshop materials, and bilingual facilitation with PE Parks and Greenery and City of Skopje staff |
| Security, Keycloak OIDC hardening, and accessibility audit | $1,200 | Independent WCAG 2.1 AA review across `mk`/`sq`/`en` and penetration check on `staff_only` RBAC boundaries |
| Contingency and open-source release packaging | $600 | Documentation translation (`mk`/`sq`/`en`) and upstream GENIE.AI PR maintenance |
| **Total Phase 3** | **$10,000** | **Zero profit; 100% direct prototype expenses** |

### Phase 4 budget (up to $30,000 USD through 31 December 2027)

| Line item | Cost (USD) | Scope and basis |
| --- | ---: | --- |
| Sovereign GPU & staging/production infrastructure ($1,400/mo × 6 pilot months Jul–Dec 2027 = $8,400 prod GPU + $3,000 failover staging & GIS mirror backups) | $11,400 | Dedicated European GPU host (`vllm/vllm-openai:v0.29.0` + `arangodb:3.11.14` + `quay.io/keycloak/keycloak:26.8.2` + `otel/opentelemetry-collector-contrib:0.152.0` + `victoriametrics/victoria-metrics:v1.138.0` + `victoriametrics/victoria-traces:v0.9.2`), encrypted backups, and GIS failover staging across the 6-month Phase 4 pilot window |
| Municipal IT integration, GIS sync & handover engineering | $6,800 | Connectors between Green Cadastre GeoJSON/PostGIS exports, municipal OIDC directory, and automated backup scripts |
| Bilingual staff training and field-verification workshops (10 municipalities) | $5,400 | On-site training in Skopje for PE Parks and Greenery specialists, GIS planners, and approving authorities; printed/digital `mk` and `sq` manuals |
| Pilot evaluation, RAGAS / citation quality audits & OCR error review | $3,400 | Quarterly accuracy audits measuring reviewer override rates, abstention rates, and multilingual parity across `mk` and `sq` |
| Security monitoring, legal/LPDP privacy review & accessibility maintenance | $1,800 | Data protection impact assessment (DPIA) review under North Macedonia LPDP for investor PII redaction pipeline |
| Operational reserve (strictly audited project expenses) | $1,200 | Unexpected GPU spike capacity or additional translation QA during 10-municipality rollout |
| **Total Phase 4** | **$30,000** | **Zero profit; 100% direct pilot and handover expenses** |

---

## 3. Measurable pilot evaluation framework (`PHASE4_PILOT`)

All outcome targets below will be measured empirically against real municipal baselines collected in Month 1 of Phase 4 rather than assumed beforehand:

1. **Extraction field accuracy (`PHASE4_PILOT`):** Exact-match rate before human edit for `parcel_kp`, `cadastral_municipality_ko`, `species_canonical`, `dbh_cm`, removal count, and compensatory due date across searchable PDF, scanned OCR, DOCX, and XLSX permits.
2. **Governance integrity (`PROVEN` in tests, continuously audited in `PHASE4_PILOT`):** Zero unapproved writes to official Cadastre, zero planned compensatory trees counted in official Cadastre exports prior to `verified` status, zero unreviewed or retracted permits returned in `/api/chat`, and zero unredacted investor PII tokens indexed in `OKF_skopje_v1`.
3. **Workflow turnaround (`PHASE4_PILOT`):** Median calendar days and staff minutes from permit receipt to approved Cadastre and Obligations Register update, compared against Month 1 baseline logs.
4. **Multilingual parity (`PHASE4_PILOT`):** Retrieval groundedness and citation accuracy across Macedonian (`mk`) and Albanian (`sq`) queries measured via VictoriaTraces spans and periodic reviewer spot checks.
5. **Canopy accountability visibility (`PHASE4_PILOT`):** Count and share of overdue and partially fulfilled compensatory planting obligations flagged and reviewed by PE Parks and Greenery across all 10 Skopje municipalities, especially high-UHI districts (`Чаир`/`Çair`, `Центар`/`Qendër`, `Аеродром`, `Шуто Оризари`).
