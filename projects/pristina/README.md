# Pristina, Kosovo¹ Transit Route Planning AI Assistant

Preparatory evidence workspace for Pristina Mobility Department planners, built on the Apache 2.0 ITU/UNICC GENIE.AI and OPEA stack.

> **Preparatory evidence only.** This application never recommends, authorizes, or executes bus route, schedule, or stop changes. All operational transit decisions remain solely with Pristina Mobility Department planners.

## Scope and personas

- **Primary user (staff only):** Gent, Mobility Planner at the Municipality of Pristina (`mobility_planner`), alongside read-only Mobility Analysts (`mobility_analyst`). Access mode is `staff_only`; there is no public resident application in v1.
- **Indirect beneficiary:** Fatlume, a resident in a fast-growing edge neighborhood such as Veternik, Mati 2, or Kalabria whose walking distance to the nearest bus stop exceeds typical municipal catchment limits.
- **Languages:** Albanian (`sq`, default), Serbian (`sr`, both Cyrillic and Latin scripts), and English (`en`).
- **MVP scope:** Grounded natural-language evidence retrieval over approved transit sources, clickable English single-source-of-truth and original-language source inspection, deterministic Route Review Flagging (`headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence`, and edge-neighborhood `demand_mismatch`), role-gated human dispositions with an append-only audit log, and reproducible Markdown and PDF Route Review Evidence Briefs.
- **Out of initial MVP scope:** Full municipal GIS polygon layers, unstructured urban planning document archives, and automated passenger-counting hardware. Optional cross-department permitting retrieval is gated behind an off-by-default chat scope toggle, and the optional Resident Feedback Dashboard enforces `k >= 5` small-count suppression.

## Architecture and ports

| Component | Path | Default local port |
| --- | --- | --- |
| GENIE.AI OPEA overlay and domain API | `projects/pristina/backend/app.py` | `8101` |
| Shared Bun BFF (`staff_only`, OKF hybrid) | `packages/genie-bff/src/cli.ts` | `3101` |
| Vue 3 staff portal (`sq`, `sr`, `en`) | `projects/pristina/frontend/` | `5101` |

## Key implemented capabilities

- **Reviewed `EntityGlossary` (`projects/pristina/backend/domain.py`):** Exact token-boundary line matching for Trafiku Urban routes `1`, `1A`, `3`, `3B`, `3C`, `4`, and `7C` so `linja 3` resolves exclusively to Line 3 without leaking `3B` or `3C`. Neutral trilingual and dual-script aliases for `Bregu i Diellit` / `Sunčani Breg` / `Сунчани Брег`, `Arbëria` / `Dragodan`, `Ulpiana`, `Dardania`, `Matiqan`, `Mati 1`, `Mati 2`, `Veternik`, `Kalabria`, `Emshir`, `Gërmia`, and `Qendra`. Explicit clarification prompt on bare `Mati` (`Mati 1`, `Mati 2`, `Matiqan`). Explicit neighboring-municipality scope notice on `Fushë Kosovë` / `Kosovo Polje`.
- **Dual-pass directive validator (`enforce_preparatory_only_en` and `enforce_preparatory_only_localized`):** Blocks operational directives in English before translation and again in Albanian and Serbian (Cyrillic and Latin) after translation.
- **Deterministic Route Review Flagging Engine (`POST /api/domain/pristina/flags/evaluate`):** Evaluates editable `placeholder_not_municipal_policy` thresholds with `snapshot_id`, `threshold_profile_version`, and `engine_version`. Computes walking catchment distances via `haversine_m` on stop coordinates (no GIS layers required) to emit `demand_mismatch` flags for underserved edge neighborhoods and emits `insufficient_evidence` whenever GPS telemetry is stale (>72 hours) or incomplete (<50% coverage). The `RouteReviewFlag` schema forbids any `proposed_action` field.
- **RBAC human dispositions and PDF Evidence Briefs:** `POST /api/domain/pristina/flags/{flag_id}/disposition` permits `mobility_planner` and returns HTTP 403 for `mobility_analyst`, writing to an append-only SQLite audit log. `GET /api/domain/pristina/flags/{flag_id}/brief?format=md|pdf` renders Markdown or a real PDF using BSD-3-Clause `reportlab` and bundled Apache 2.0 Roboto TTF fonts supporting Albanian diacritics and Serbian Cyrillic.

## Local quickstart

Start the three local processes in separate terminals from the repository root:

```bash
GENIE_AUTH_MODE=dev uv run uvicorn projects.pristina.backend.app:app --host 127.0.0.1 --port 8101
GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/pristina/city.manifest.json
bun run --cwd projects/pristina/frontend dev
```

Open `http://127.0.0.1:5101` in a browser. Local dev mode provides a role switcher (`mobility_planner` and `mobility_analyst`) backed by signed HS256 dev tokens (`POST /api/dev/token`); production deployment switches `GENIE_AUTH_MODE=keycloak` against Keycloak 26.1 OIDC JWKS.

## Verification commands

```bash
uv run ruff check projects/pristina
uv run pytest projects/pristina/backend/test_pristina.py -v
bun run --cwd projects/pristina/frontend build
bunx oxlint projects/pristina/frontend/src
```

## Standalone single-city export (Official Rules Section 7)

If submitting Pristina to the IEEE HT and UNDP GenAI for Good Challenge, export a clean single-city Apache 2.0 repository before publishing or linking any repository URL:

```bash
bun scripts/export-city.ts pristina
```

## Submission dossier

- [Narrative proposal](submission/narrative-proposal.md)
- [Responsible AI and ethics framework](submission/responsible-ai-ethics.md)
- [GENIE.AI and OPEA integration architecture](submission/genie-ai-integration.md)
- [Pilot and budget plan](submission/pilot-and-budget-plan.md)
- [Phase 3 pitch deck and 3-minute live demo script](submission/pitch-deck.md)
- [Submission checklist and Rules Section 7 compliance guide](submission/submission-checklist.md)

## Legal and political notice

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
