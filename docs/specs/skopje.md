# Implementation & Submission Spec: Skopje, North Macedonia: Green Infrastructure AI Assistant

> **Historical initial design spec (pre-hardening).** For the authoritative implemented behavior, endpoints, test counts, and submission claims after Council Rounds 1 to 3, see `projects/skopje/README.md`, `projects/skopje/backend/`, and `projects/skopje/submission/`.

**Owner:** Dedicated `neon-skopje` worker (`projects/skopje/` ONLY)
**Ports:** OPEA `8103` | BFF `3103` | Frontend `5103`
**Access Mode:** `staff_only` (**NO public-facing app in v1!** Target users: PE Parks and Greenery, City of Skopje GIS, planning & permitting staff ONLY. Vesna is an indirect beneficiary.)
**Languages:** `mk` (Macedonian, primary default), `sq` (Albanian, co-official first-class!), `en` (English technical terms).
**Critical Anti-Greenwashing & Governance Invariants:**
1. **A planned tree is NOT a tree in the Green Cadastre:** Separate the **`obligations` register** (`planned -> executed -> verified`, with due date & permit ref) from official **`cadastre` records** (written ONLY for executed/verified facts!). Never commit `PLANT_COMPENSATORY` into active Cadastre trees until verified on the ground!
2. **Chat indexes ONLY reviewed & approved documents:** Manifest enforces `okf.required_chat_labels: ["review_status_approved"]`. Unreviewed extracted permits NEVER appear in `/api/chat` answers!
3. **No autonomous permitting or enforcement:** The review/decision endpoint commits Cadastre & Obligation registry updates ONLY and NEVER issues enforcement or permitting determinations against permit holders.
4. **Approver role configured via `city.manifest.json`** (`approver_roles: ["cadastre_approver"]`) because the official brief states the exact approving role is still to be confirmed in Phase 2.
5. **PII Redaction:** Permits name private individual investors; redact investor personal names/EMBG/addresses before indexing into GENIE.AI!
6. **DWG unsupported:** LibreDWG is GPL and ODA is proprietary; support **DXF** via MIT `ezdxf` explicitly flagged `experimental_cad_requires_representative_validation`.
7. **Dynamic CRS reading:** Read CRS from source GeoJSON/metadata (never hardcode a single CRS blindly); record CRS transformation pipeline & uncertainty meters in `uncertainty_reasons`!

## 1. Frozen Typed Domain Endpoints (`/api/domain/skopje/*`)
Plain-language questions go through unchanged GENIE.AI `/api/chat` (gated to `review_status_approved` docs!). Typed endpoints handle extraction, location matching, spatial radius queries, obligations tracking, gated approvals, and GeoJSON export:

1. `POST /api/domain/skopje/documents/extract`: accepts uploaded file (`multipart/form-data`: PDF via `pypdf`/`pdfplumber` + optional Apache-2.0 Tesseract OCR hook for scanned PDFs, DOCX via `python-docx`, XLSX BoQ via `openpyxl`, DXF via `ezdxf`) OR JSON text fixture.
   - **Permit Deduplication:** Keys on `(permit_no, issuing_authority)` so submitting both a scan and a DOCX of the same permit updates/flags a duplicate rather than double-counting tree removals!
   - **PII Redaction:** Strips investor personal names & national IDs before storing/indexing.
   - Extracts structured items (`existing_trees`, `approved_removals`, `compensatory_planting_obligations`, `species_raw`, `species_canonical`: respecting **genus vs species discipline**: `"липа"` -> *Tilia spp.*, NEVER upgraded to *T. tomentosa*; `"платан"` -> *Platanus spp.*, NEVER upgraded to *P. orientalis*!, `circumference_cm` -> `dbh_cm = C / pi`, `cadastral_municipality_ko`, `parcel_kp`, `municipality`, `due_date`) with **exact source locator** (`page`, `row`, `dxf_layer`), `extraction_method` (`text_layer|ocr|table|dxf`), and `field_confidence` (low OCR confidence forces mandatory manual verification!).
2. `POST /api/domain/skopje/extractions/{extraction_id}/match`: **Location Matching & Proposed GIS Updates**:
   - Matches extracted `(KO, KP)` parcel + coordinates + municipality against Skopje's synthetic Green Cadastre GeoJSON (using pure-Python + MIT `pyproj` from `genie_overlay.geo`).
   - If a permit gives `KP 1234/1` WITHOUT `KO` (cadastral municipality) and `1234/1` exists in both `КО Карпош 1` and `КО Центар 1`, creates a proposal with explicit `uncertainty_flags: ["ambiguous_parcel"]` and candidate list!
   - Separates Cadastre actions (`REMOVE_EXISTING_TREE`, `VERIFY_EXECUTED_PLANTING`, `UPDATE_GREEN_ZONE`) from Obligation actions (`REGISTER_PLANTING_OBLIGATION`, `MARK_OBLIGATION_EXECUTED`, `VERIFY_OBLIGATION`).
   - Attaches current `cadastre_version` for optimistic concurrency control.
3. `GET /api/domain/skopje/proposals` & `GET /api/domain/skopje/proposals/{proposal_id}`: lists pending/approved/rejected proposals with side-by-side source snippets and proposed GeoJSON diffs.
4. `POST /api/domain/skopje/proposals/{proposal_id}/decision`: unified **Expert Review Workflow** (`{ action: "edit" | "approve" | "reject", expected_cadastre_version: int, edits?: {...}, reviewer_note?: str }`):
   - `edit` / `reject`: allowed for `cadastre_reviewer` or `cadastre_approver` (`403` for `gis_planner` on approve!).
   - `approve`:
     - Returns **HTTP 403** if caller lacks role in `manifest.approver_roles` (`gis_planner` or `cadastre_reviewer` rejected!).
     - Returns **HTTP 422** if proposal still has unresolved `ambiguous_parcel` or unverified low-confidence OCR fields!
     - Returns **HTTP 409** if `expected_cadastre_version != current_cadastre_version`!
     - On all three failure codes (403, 409, 422), the Green Cadastre and Obligations register remain **byte-identical**!
     - On success (`200`): increments `cadastre_version`, writes ONLY executed/verified tree facts to Cadastre, writes planned compensatory plantings to the `obligations` register (`status="planned"`), ingests the redacted reviewed permit into GENIE.AI with `categoryLabels=["review_status_approved"]`, and appends an audit log entry!
5. `GET /api/domain/skopje/obligations`: lists compensatory planting obligations (`planned`, `executed`, `verified`, `overdue`) with permit reference, municipality, required tree count, due date, and verification status!
6. `GET /api/domain/skopje/spatial/near?lon=<f>&lat=<f>&r=<meters>`: deterministic radius query using `haversine_m` returning nearby Cadastre trees, green polygons, and planting obligations + their `document_id`s (which the UI passes into `/api/chat` to answer *"what replacement planting is planned near this site?"* accurately!).
7. `GET /api/domain/skopje/cadastre/export.geojson`: exports valid RFC 7946 GeoJSON `FeatureCollection` of official Cadastre records + `cadastre_version` metadata + separate summary of obligations (never mixing unexecuted obligations as live trees!).
8. `GET /api/domain/skopje/analytics/cumulative-impact` (optional feature tab): joins synthetic Cadastre + Urban Heat Island (`uhi_delta_c`) + Biotope layers across all **10 Skopje municipalities** (`Центар`, `Карпош`, `Аеродром`, `Кисела Вода`, `Чаир`, `Гази Баба`, `Бутел`, `Ѓорче Петров`, `Сарај`, `Шуто Оризари`), explicitly badged `synthetic_demo_layers`, flagging canopy loss vs unfulfilled obligations in high-UHI neighborhoods!

## 2. Mandatory Guardrails & EntityGlossary Collision Invariants
- **Reviewed `EntityGlossary` (`backend/domain.py`):**
  - ALL 10 municipalities of the City of Skopje in `mk-Cyrl` / `mk-Latn` / `sq`:
    `Центар`/`Centar`/`Qendër`, `Карпош`/`Karpoš`/`Karposh`, `Аеродром`/`Aerodrom`, `Кисела Вода`/`Kisela Voda`/`Kisella Vodë`, `Чаир`/`Čair`/`Çair`, `Гази Баба`/`Gazi Baba`/`Gazi Babë`, `Бутел`/`Butel`, `Ѓорче Петров`/`Gjorče Petrov`/`Gjorçe Petrov`, `Сарај`/`Saraj`, `Шуто Оризари`/`Šuto Orizari`/`Shuto Orizarë`.
  - Institutional & plan terms: `Град Скопје` (City of Skopje: scope distinct from individual municipality!), `ЈП Паркови и зеленило` (PE Parks and Greenery), `Зелен катастар` (Green Cadastre), `ДУП` (Detailed Urban Plan) vs `ГУП` (General Urban Plan), `предмер` / `предмер-пресметка` (Bill of Quantities), `КП` / `KP` (parcel) & `КО` / `KO` (cadastral municipality).
  - Botanical genus discipline: `липа` -> `Tilia spp.`, `платан` -> `Platanus spp.`, `чинар` -> `Platanus orientalis`, `костен` -> `Aesculus spp.`.
  - Note: Tree ID prefix is configurable (`SKP-TREE-*`, explicitly marked synthetic until real Green Cadastre export format is confirmed in Phase 2!).
- **Mandatory Collision & Gate Tests (`backend/test_skopje.py`):**
  1. Permit with `"КП 1234/1"` and no `КО` produces `ambiguous_parcel` (matches both `КО Карпош 1` and `КО Центар 1`).
  2. Approving unresolved `ambiguous_parcel` -> **422**; stale `expected_cadastre_version` -> **409**; `gis_planner` attempting approval -> **403**; Cadastre GeoJSON export is **byte-identical** after all 3 rejected attempts!
  3. After reviewer resolves `КО` and `cadastre_approver` approves -> **200**, planned compensatory trees land ONLY in `/obligations` (`status="planned"`), NOT as live trees in `/cadastre/export.geojson`, AND reviewed permit becomes retrievable in `/api/chat`!
  4. Unreviewed permit does NOT appear in `/api/chat` (`review_status_approved` gate)!
  5. Duplicate permit `(permit_no, issuing_authority)` submitted as both PDF and DOCX does NOT double-count tree removals!
  6. Albanian `"Çair"` resolves to the same canonical municipality as Macedonian `"Чаир"`; `"липа"` stays *Tilia spp.* (not *T. tomentosa*); circumference 94.25 cm converts to DBH ~ 30.0 cm!
  7. `GET /spatial/near` returns obligations near coordinates and valid RFC 7946 GeoJSON downloads from `/cadastre/export.geojson`!

## 3. Vue 3 Frontend (`projects/skopje/frontend/`)
- Internal staff-only portal for Elena (PE Parks and Greenery) with trilingual switcher (`mk` / `sq` / `en`), role switcher in dev mode (`cadastre_approver`, `cadastre_reviewer`, `gis_planner`), and prominent "Internal Municipal Staff Portal Only (No Public App in v1)" header:
  - Tab 1 (MVP): **Permit Extraction & Expert Review Queue** (upload PDF/DOCX/XLSX/DXF or load synthetic Macedonian/Albanian sample permit, inspect extracted fields + source snippets + ambiguity flags, edit `KO` to resolve ambiguity, click Approve/Reject showing live 403/409/422 protection + GeoJSON export button).
  - Tab 2 (MVP): **Plain-Language Cadastre Query + Radius Lookup** (enter/pick coordinates + radius to run `/spatial/near`, then ask GENIE.AI `/api/chat` over approved Cadastre + reviewed permits with clickable citations).
  - Tab 3 (MVP): **Compensatory Planting Obligations Register** (tracks `planned -> executed -> verified` obligations separately from existing Cadastre trees so commitments cannot be greenwashed!).
  - Tab 4 (Optional): **Cumulative Impact & Heat-Island View** (10-municipality synthetic table + SVG/canvas canopy-vs-UHI chart clearly badged `synthetic_demo_layers`).

## 4. Submission Dossier (`projects/skopje/submission/`)
All 6 docs (`narrative-proposal.md`, `responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md`, `pitch-deck.md`, `submission-checklist.md`): unslopped, claims-honest (`PROVEN`/`BUILT_SYNTHETIC`/`PHASE2_DATA`/`PHASE4_PILOT`), MVP-first (explicitly stating no public-facing app in v1, experimental CAD/DXF pending representative city files, DWG unsupported due to GPL LibreDWG), zero third-party brand names, `[FILL_IN]` slots for team capability, and exact `export-city.ts skopje` instruction!
