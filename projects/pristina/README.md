# Pristina, Kosovo¹ Transit Route Planning AI Assistant

Preparatory evidence workspace for Pristina Mobility Department planners, built on a wire-compatible Apache 2.0 ITU/UNICC GENIE.AI and OPEA overlay profile.

> **Preparatory evidence only.** This application never recommends, authorizes, or executes bus route, schedule, or stop changes. All operational transit decisions remain solely with Pristina Mobility Department planners.

## Scope and personas

- **Primary user (staff only):** Gent, Mobility Planner at the Municipality of Pristina (`mobility_planner`), alongside read-only Mobility Analysts (`mobility_analyst`). Access mode is `staff_only`; there is no public resident application in v1.
- **Indirect beneficiary:** Fatlume, a resident in a fast-growing edge neighborhood such as Veternik, Mati 2, or Kalabria whose walking distance to the nearest bus stop exceeds typical municipal catchment limits.
- **Languages:** English (`en`, default), Albanian (`sq`), and Serbian (`sr`, both Cyrillic and Latin scripts).
- **MVP scope:** Grounded natural-language evidence retrieval over approved transit sources, clickable English single-source-of-truth and original-language source inspection, deterministic Route Review Flagging across 6 flag families (`headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence`, `demand_mismatch`, and `coverage_concern_demand_unknown`), immutable flag revisions with HTTP 409 optimistic concurrency, role-gated human dispositions with an append-only audit log, zero-border stop-catchment schematic, and reproducible Markdown/PDF Route Review Evidence Briefs and Monday Committee Packets.
- **Out of initial MVP scope:** Full municipal GIS polygon layers, walking-network routing graphs, unstructured urban planning document archives, and automated passenger-counting hardware. Optional cross-department permitting retrieval is gated behind an off-by-default chat scope toggle, and unified `k >= 5` small-count suppression applies across the Resident Feedback Dashboard, route complaint totals, snapshot diffs, and edge-neighborhood flags.

## Visual overview

![Pristina Sovereign GENIE.AI + OPEA Architecture](submission/assets/architecture-genie-dag.svg)

![Pristina Live Corridor Diagnostics & Stale-GPS Abstention](submission/assets/route-diagnostics-chart.svg)

## Architecture and ports

| Component | Path | Default local port |
| --- | --- | --- |
| GENIE.AI OPEA overlay and domain API | `projects/pristina/backend/app.py` | `8101` |
| Shared Bun BFF (`staff_only`, OKF hybrid) | `packages/genie-bff/src/cli.ts` | `3101` |
| Vue 3 staff portal (`sq`, `sr`, `en`) | `projects/pristina/frontend/` | `5101` |

## Key implemented capabilities

- **Reviewed `EntityGlossary` (`projects/pristina/backend/domain.py`):** Exact token-boundary line matching for Trafiku Urban routes `1`, `1A`, `3`, `3B`, `3C`, `4`, and `7C` so `linja 3` resolves exclusively to Line 3 without leaking `3B` or `3C`. Neutral trilingual and dual-script aliases for `Bregu i Diellit` / `Sunčani Breg` / `Сунчани Брег`, `Arbëria` / `Dragodan`, `Ulpiana`, `Dardania`, `Matiqan`, `Mati 1`, `Mati 2`, `Veternik`, `Kalabria`, `Emshir`, `Gërmia`, and `Qendra`. Explicit clarification prompt on bare `Mati` (`Mati 1`, `Mati 2`, `Matiqan`). Explicit neighboring-municipality scope notice on `Fushë Kosovë` / `Kosovo Polje`.
- **Dual-pass pattern-based directive guardrail (`enforce_preparatory_only_en` and `enforce_preparatory_only_localized`):** Defence-in-depth post-processing checks English responses before translation and localized Albanian and Serbian (Cyrillic and Latin) output after translation to neutralize directive phrasings into preparatory evidence framing.
- **Deterministic Route Review Flagging Engine (`POST /api/domain/pristina/flags/evaluate` & read-only `POST /flags/preview`):** Evaluates editable `placeholder_not_municipal_policy` thresholds with `snapshot_id`, `threshold_profile_version`, and `engine_version`. Computes straight-line walking catchment distances via `haversine_m` on stop coordinates (no GIS layers required) to emit `demand_mismatch` (when complaints `>= 5`) or `coverage_concern_demand_unknown` (when sub-`k` complaints `< 5` are suppressed), and emits `insufficient_evidence` whenever GPS telemetry is stale (>72 hours) or incomplete (<50% coverage). The `RouteReviewFlag` schema forbids any `proposed_action` field.
- **Immutable revisions, RBAC dispositions, and PDF Briefs / Committee Packets:** Re-evaluating flags records immutable revisions (`GET /flags/{flag_id}/revisions`) with pinned evidence snapshots; `POST /flags/{flag_id}/disposition` requires `mobility_planner` (HTTP 403 for `mobility_analyst`), checks `expected_revision_id` (HTTP 409 on stale revision), and appends to `pristina_disposition_audit`. Both single-flag briefs (`GET /flags/{flag_id}/brief?format=md|pdf&revision_id=...`) and consolidated Monday Committee Packets (`GET /routes/{route_id}/brief?format=md|pdf`) render with BSD-3-Clause `reportlab` and bundled Apache 2.0 Roboto TTF fonts supporting Albanian diacritics and Serbian Cyrillic.

## Local quickstart

Start all three local processes with one command from the repository root (`bun run pristina` sets `GENIE_AUTH_MODE=dev` and automatically opens `http://127.0.0.1:5101` once ready; pass `--no-open` to skip opening the browser):

```bash
bun run pristina            # Auto-opens http://127.0.0.1:5101 (EN default | SQ | SR)
bun run pristina --no-open  # Start stack without opening a browser tab
```

Or run each process explicitly in separate terminals:

```bash
GENIE_AUTH_MODE=dev uv run uvicorn projects.pristina.backend.app:app --host 127.0.0.1 --port 8101
GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/pristina/city.manifest.json
bun run --cwd projects/pristina/frontend dev
```

Open `http://127.0.0.1:5101` in a browser. Local dev mode provides a role switcher (`mobility_planner` and `mobility_analyst`) backed by signed HS256 dev tokens (`POST /api/dev/token`); production deployment switches `GENIE_AUTH_MODE=keycloak` against Keycloak `26.8.2` OIDC JWKS with `city_scope` claim enforcement.

## Verification commands

```bash
uv run ruff check projects/pristina
GENIE_AUTH_MODE=dev uv run pytest projects/pristina/backend/test_pristina.py -v
bun run --cwd projects/pristina/frontend build
bunx oxlint projects/pristina/frontend/src
```

## Standalone single-city export (Official Rules Section 7)

If submitting Pristina to the IEEE HT and UNDP GenAI for Good Challenge, export a clean single-city Apache 2.0 repository (which omits `packages/zindi-assessment` by default to respect Zindi code-sharing rules) and keep it private until written organizer confirmation under Official Rules §16:

```bash
bun scripts/export-city.ts pristina --out exports/pristina
```

## Submission dossier & pitch deck

- **12-Slide Presentation:** [Interactive HTML Deck](submission/presentation.html) · [Pure-Vector 16:9 PDF](submission/presentation.pdf)
- [Narrative proposal](submission/narrative-proposal.md)
- [Responsible AI and ethics framework](submission/responsible-ai-ethics.md)
- [GENIE.AI and OPEA integration architecture](submission/genie-ai-integration.md)
- [Pilot and budget plan](submission/pilot-and-budget-plan.md)
- [Phase 3 pitch deck and 3-minute live demo script](submission/pitch-deck.md)
- [Submission checklist and Rules Section 7 compliance guide](submission/submission-checklist.md)

## Legal and political notice

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
