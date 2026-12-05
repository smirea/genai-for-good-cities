# Implementation & Submission Spec: Pristina, Kosovo¹: Transit Route Planning AI Assistant

> **Historical initial design spec (pre-hardening).** For the authoritative implemented behavior, endpoints, test counts, and submission claims after Council Rounds 1 to 3, see `projects/pristina/README.md`, `projects/pristina/backend/`, and `projects/pristina/submission/`.

**Owner:** Dedicated `neon-pristina` worker (`projects/pristina/` ONLY)
**Ports:** OPEA `8101` | BFF `3101` | Frontend `5101`
**Access Mode:** `staff_only` (target users: municipal mobility planners & authorized staff: **NO public resident UI!** Fatlume is an indirect beneficiary, not a direct app user.)
**Languages:** `sq` (Albanian, default), `sr` (Serbian: BOTH Latin and Cyrillic scripts first-class!), `en` (English)
**Mandatory Legal/Political Footnote on EVERY surface (UI footer, manifest, every submission doc, pitch slides):**
> `¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).`
- NEVER call Kosovo a "country". Use "Pristina", "Kosovo¹", or "municipality".
- NEVER render national borders on any chart/diagram; municipal corridors/neighborhoods only.
- Treat post-1999 dual neighborhood names (`Arbëria` / `Dragodan`, `Bregu i Diellit` / `Sunčani Breg`) completely neutrally.

## 1. Frozen Typed Domain Endpoints (`/api/domain/pristina/*`)
Everything natural-language (including explaining a route flag) goes through the unchanged GENIE.AI `/api/chat` with `::labels:` / `::sticky:` scoping. Typed endpoints handle ONLY deterministic metrics, gated writes, and reproducible brief exports:

1. `GET /api/domain/pristina/routes`: lists synthetic Trafiku Urban routes (`1`, `1A`, `3`, `3B`, `3C`, `4`, `7C`: explicitly marked `synthetic_fixture: true` until real municipal feeds arrive in Phase 2) and active snapshot metadata.
2. `GET /api/domain/pristina/routes/{route_id}/profile?snapshot=<id>`: returns deterministic metrics only (scheduled vs observed headway, mean peak delay, GPS freshness status, complaint count by neighborhood, stop list with coordinates, evidence document IDs). If GPS feed is stale (>72h or missing), sets `data_status: "insufficient_evidence"` (NEVER "clean"!).
3. `POST /api/domain/pristina/flags/evaluate`: deterministic **Route Review Flagging Engine** evaluating versioned, planner-editable thresholds (shipped explicitly marked `threshold_profile_status: "placeholder_not_municipal_policy"`):
   - **Existing-route flag families (`headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence`):** evaluates observed route metrics per `snapshot_id`, `threshold_profile_version`, `engine_version` (identical inputs -> identical deterministic flags!).
   - **Coverage-gap flag family (`demand_mismatch`):** detects neighborhoods (e.g. Fatlume's fast-growing edge neighborhood Veternik / Kalabria / Mati 2) with high complaint/service-request clusters AND no bus stop within configurable walking catchment (default 500 m, computed via `haversine_m` on stop coordinates: stop coordinates are route data, keeping GIS layers outside MVP scope!).
   - Every flag is a **strictly structured object** (`flag_id`, `flag_type` enum, `location_type`, `location_id`, `snapshot_id`, `threshold_profile_version`, `engine_version`, `metrics`, `evidence_doc_ids`, `underreporting_caveat`, `disposition`) with **NO `proposed_action` or recommendation field!**
4. `GET /api/domain/pristina/flags`: lists evaluated flags with current human disposition.
5. `POST /api/domain/pristina/flags/{flag_id}/disposition`: gated to `mobility_planner` role (`403` for `mobility_analyst`!): records human-in-the-loop disposition (`acknowledged`, `scheduled_for_review`, `needs_field_check`, `dismissed`) + planner rationale + timestamp + actor `sub` in an append-only audit log.
6. `GET /api/domain/pristina/flags/{flag_id}/brief?format=md|pdf`: generates Gent's route-review-ready **Evidence Brief** (frozen deterministic metrics table + linked source citations + mandatory preparatory-only disclaimer + UNSCR 1244 footnote; real PDF generated with `reportlab` + bundled Apache-2.0 `Roboto-Regular.ttf` / `Roboto-Bold.ttf` supporting Albanian `ë`/`ç` and Serbian Cyrillic!).
7. `GET /api/domain/pristina/feedback/dashboard` (optional feature tab): neighborhood complaint themes with **small-count suppression (`k >= 5` per neighborhood-theme cell)**, synthetic social-media sentiment explicitly badged `synthetic_demo_only_requires_municipal_export_and_dpia`, and explicit digital-divide / underreporting caveat.
   - Note: Cross-department urban development/permitting retrieval is NOT a separate endpoint: it is a manifest/UI chat scope toggle adding `categoryLabels: ["permitting"]` (off by default to respect MVP budget exclusions!).

## 2. Mandatory Guardrails & EntityGlossary Collision Invariants
- **Dual-Pass Directive Validator (`enforce_preparatory_only`):**
  - Pass 1 (`post_processor` on English SSOT BEFORE translation): detects & neutralizes operational directives ("reroute", "add a bus route", "cancel stop", "increase frequency to", "should redirect", "we recommend changing") into preparatory evidence framing ("Evidence indicates review criteria were met; operational decisions remain solely with Pristina Mobility Department planners.").
  - Pass 2 (`post_translate_processor` on localized `sq`/`sr` output AFTER translation): scans Albanian imperatives (`ndryshoni linjën`, `shtoni linjë`, `anuloni stacionin`, `devijoni`) and Serbian imperatives (`промените линију`, `укините станицу`, `уведите линију`, `promenite liniju`, `ukinite stanicu`) so translation can NEVER sneak in directives!
- **Reviewed `EntityGlossary` (`backend/domain.py`):**
  - Exact token-boundary Line IDs: `1`, `1A`, `3`, `3B`, `3C`, `4`, `7C` (with `linja X` / `linija X` / `line X` aliases).
  - Trilingual neutral neighborhood aliases (`sq` / `sr-Latn` / `sr-Cyrl` / `en`):
    - `Bregu i Diellit` / `Sunčani Breg` / `Сунчани Брег` / `Sunny Hill`
    - `Ulpiana` / `Ulpijana` / `Улпијана`
    - `Dardania` / `Dardanija` / `Дарданија`
    - `Arbëria` / `Dragodan` / `Драгодан` (mapped neutrally!)
    - `Matiqan` / `Matičane` / `Матичане`, `Mati 1`, `Mati 2` (and bare `"Mati"` flagged `ambiguous_with=("Mati 1", "Mati 2", "Matiqan")`)
    - `Veternik` / `Ветерник`, `Kalabria`, `Emshir`, `Gërmia` / `Germija` / `Гермија`, `Qendra` / `Centar` / `Центар`
    - `Fushë Kosovë` / `Kosovo Polje` / `Косово Поље` with `scope_notice="Fushë Kosovë / Kosovo Polje is a separate neighboring municipality; Pristina municipal transit statistics apply only to stops and segments inside Pristina jurisdiction."`
- **Mandatory Collision Tests (`backend/test_pristina.py`):**
  1. `"linja 3"` resolves ONLY to route `3` (neither `3B` nor `3C` appears in matched/cited doc IDs), while `"3b"` resolves to `3B`.
  2. `Bregu i Diellit`, `Sunčani Breg`, `Сунчани Брег`, and `Suncani Breg` return the **identical** top-k `document_id` set!
  3. Bare `"Mati"` triggers a clarification question (`Mati 1` / `Mati 2` / `Matiqan`), NOT a guess!
  4. `"Fushë Kosovë"` includes the municipal scope notice!
  5. Stale GPS feed produces `insufficient_evidence` flag, NOT clean!
  6. Edge neighborhood with complaints and no nearby stop triggers `demand_mismatch` flag!
  7. Dual-pass directive validator catches seeded directives in `en`, `sq`, and `sr`!
  8. `mobility_analyst` gets `403` on `/disposition`; `mobility_planner` gets `200` and audit log records the entry; `/brief?format=pdf` returns valid `%PDF` bytes!

## 3. Vue 3 Frontend (`projects/pristina/frontend/`)
- Staff portal for Gent (Mobility Planner) with trilingual UI switcher (`sq` / `sr` / `en`), role switcher in dev mode (`mobility_planner` vs `mobility_analyst`), persistent preparatory-only banner, and UNSCR 1244 footer on every view:
  - Tab 1 (MVP): **Evidence Chat** (`GenieChatPanel` with clickable source inspection, optional toggle to include `permitting` cross-department docs, clearly off by default).
  - Tab 2 (MVP): **Route Review Flags & Dispositions** (run deterministic evaluation with editable `placeholder_not_municipal_policy` thresholds, inspect `demand_mismatch` & `insufficient_evidence` & route flags, submit human disposition, download Markdown/PDF Route Review Brief!).
  - Tab 3 (MVP): **Route Profiles** (select Trafiku Urban synthetic route, inspect deterministic headway/delay/GPS freshness/stop catchment metrics).
  - Tab 4 (Optional): **Resident Feedback Dashboard** (neighborhood complaint themes with `k >= 5` suppression + explicit underreporting caveat & synthetic social-sentiment banner).

## 4. Submission Dossier (`projects/pristina/submission/`)
All 6 docs (`narrative-proposal.md`, `responsible-ai-ethics.md`, `genie-ai-integration.md`, `pilot-and-budget-plan.md`, `pitch-deck.md`, `submission-checklist.md`): unslopped, claims-honest (`PROVEN`/`BUILT_SYNTHETIC`/`PHASE2_DATA`/`PHASE4_PILOT`), MVP-first (explicitly noting GIS layers, unstructured planning docs, and passenger counts are excluded from initial MVP scope), UNSCR 1244 footnote on every doc, zero third-party brand names, `[FILL_IN]` slots for team capability, and exact `export-city.ts pristina` instruction!
