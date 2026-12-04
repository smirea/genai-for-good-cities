# Responsible AI and ethics framework: Pristina, Kosovo¹

This document maps concrete technical controls in the Pristina Transit Route Planning AI Assistant to all seven official IEEE, UNESCO, UNDP, and DPG responsible AI governance frameworks, followed by an operational risk register and DPIA readiness plan.

Claims tags follow the dossier standard: `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, and `PHASE4_PILOT`.

---

## 1. Alignment with the seven official responsible AI and ethics resources

| Governance resource | Core principle addressed | Concrete Pristina technical control | Status |
| --- | --- | --- | --- |
| **1. IEEE Ethically Aligned Design (EAD) and IEEE 7000-2021** | Value-based system design preserving human agency and institutional accountability | Strict preparatory-only architecture: `RouteReviewFlag` enforces `ConfigDict(extra="forbid")` with no `proposed_action` field; dual-pass validator blocks operational directives in English, Albanian, and Serbian; human planner disposition required for every review item. | `PROVEN` |
| **2. IEEE 7001-2021 (Transparency of Autonomous Systems)** | Verifiable explanation of system outputs and system boundaries for expert operators | Every chat answer returns clickable `source_documents` with locator, confidence score, runtime mode, and W3C `trace_id`; Source Evidence Drawer shows both English SSOT text and original `sq`/`sr` excerpt; every flag records `snapshot_id`, `threshold_profile_version`, `engine_version`, and `placeholder_not_municipal_policy` badge. | `PROVEN` |
| **3. IEEE 7003-2024 (Algorithmic Bias Considerations)** | Preventing demographic, geographic, and linguistic disparities in algorithmic outputs | `EntityGlossary` enforces identical top-k document retrieval across Albanian (`Bregu i Diellit`), Serbian Latin (`Sunčani Breg`), and Serbian Cyrillic (`Сунчани Брег`); neutral dual naming (`Arbëria` / `Dragodan`); persistent digital-divide and underreporting caveat prevents low digital complaint counts from masking underserved neighborhoods; `demand_mismatch` evaluates physical stop distance (`haversine_m`) alongside complaints. | `PROVEN` / `BUILT_SYNTHETIC` |
| **4. IEEE CertifAIEd AI Ethics Assessment** | Auditability across accountability, bias, privacy, and transparency | Staff-only RBAC (`mobility_planner` vs read-only `mobility_analyst` returning HTTP 403 on write attempts); append-only `pristina_disposition_audit` table recording `actor_sub`, `actor_name`, `actor_roles`, `status`, `note`, and UTC timestamp; deterministic Markdown and PDF briefs preserve the full audit trail. | `PROVEN` |
| **5. UNESCO Recommendation on the Ethics of AI (2021)** | Proportionality, do no harm, human oversight, and linguistic diversity | Upstream GENIE.AI `language_registry.json` patched to support Albanian (`sq`) and Serbian (`sr`); zero autonomous scheduling or routing actuation; stale GPS (>72h) triggers `insufficient_evidence` rather than false "clean" clearance; optional cross-department permitting retrieval is disabled by default. | `PROVEN` |
| **6. UNDP Digital Standards and Human Rights-Based Approach (LNOB)** | Leave No One Behind, participatory governance, and non-exclusion of digitally marginalized groups | Resident Feedback Dashboard applies `k >= 5` small-count suppression (clamped server-side even if callers pass `min_cell_count < 5`) to prevent re-identifying residents in small neighborhoods; mandatory caveat instructs planners to pair digital feedback with field surveys and non-digital outreach before acting. | `PROVEN` / `PHASE2_DATA` |
| **7. Digital Public Goods (DPG) Standard and GENIE.AI Sovereign AI** | Open licensing, data sovereignty, privacy by design, and zero vendor lock-in | 100% OSI-permissive stack (Apache 2.0, MIT, BSD-3-Clause); zero copyleft dependencies; zero third-party commercial cloud lock-in; self-hosted vLLM (`ibm-granite/granite-4.1-8b`), ArangoDB `3.11.14`, Keycloak `26.1`, and VictoriaMetrics/VictoriaTraces; synthetic social-media sentiment badged `synthetic_demo_only_requires_municipal_export_and_dpia` with scraping disabled. | `PROVEN` |

---

## 2. Political, jurisdictional, and linguistic safeguards

1. **UNSCR 1244 (1999) compliance (`PROVEN`):** Every Pristina artifact carries the required reference footnote: `city.manifest.json`, UI footer across `sq`/`sr`/`en`, Markdown and PDF briefs, `README.md`, and all six submission documents. No document or prompt refers to Kosovo as a country, and no national borders are rendered in charts or diagrams.
2. **Neutral dual toponymy (`PROVEN`):** Post-1999 dual neighborhood names such as `Arbëria` / `Dragodan` and `Bregu i Diellit` / `Sunčani Breg` map to unified canonical glossary entries without privileging one community's naming convention.
3. **Neighboring municipality boundary enforcement (`PROVEN`):** Queries referencing `Fushë Kosovë` / `Kosovo Polje` / `Косово Поље` trigger an automatic scope notice stating that Fushë Kosovë / Kosovo Polje is a separate neighboring municipality and that Pristina metrics cover only stops and segments inside Pristina jurisdiction. Stops outside Pristina carry `inside_pristina_jurisdiction: false` and are excluded from Pristina catchment calculations.
4. **Script parity (`PROVEN`):** Serbian Cyrillic and Serbian Latin inputs fold deterministically through `fold_for_matching` before lookup, and PDF briefs embed Apache 2.0 Roboto TTF fonts so Albanian (`ë`, `ç`) and Serbian Cyrillic (`Приштина`, `Сунчани Брег`, `Ветерник`, `Матичане`) render without missing glyphs.

---

## 3. Operational risk register

| Risk ID | Risk description | Severity | Technical and procedural mitigation | Verification hook |
| --- | --- | --- | --- | --- |
| **R-01** | LLM or translation layer outputs operational transit directives ("reroute Line 3", "ndryshoni linjën 3", "промените линију 3") | High | Dual-pass validator (`enforce_preparatory_only_en` before translation + `enforce_preparatory_only_localized` after translation) plus system prompt prohibition and schema-level ban on `proposed_action`. | `test_dual_pass_directive_validator_blocks_directives_in_en_sq_and_sr` (`PROVEN`) |
| **R-02** | Stale or missing GPS telemetry masks delays and causes a route to appear healthy | High | `RouteSnapshotMetrics.data_status()` marks GPS >72h or <50% coverage as `insufficient_evidence`; engine always emits an `insufficient_evidence` flag. | `test_stale_gps_feed_produces_insufficient_evidence_flag_and_never_clean` (`PROVEN`) |
| **R-03** | Substring route-ID or neighborhood collisions cite wrong routes (`Line 3` vs `3B`/`3C`) or guess ambiguous `Mati` | High | `EntityGlossary` token-boundary matching, isolated canonical route IDs, and ambiguity short-circuit requiring clarification among `Mati 1`, `Mati 2`, and `Matiqan`. | `test_linja_3_resolves_exclusively_to_route_3...` and `test_bare_mati_triggers_clarification...` (`PROVEN`) |
| **R-04** | Digital-divide bias causes planners to ignore low-income or older riders who do not use digital complaint portals | High | Persistent `underreporting_caveat` on every flag, route profile, dashboard, and PDF brief; `demand_mismatch` uses physical walking distance (`haversine_m`) in addition to complaint counts; Phase 2/4 planner training mandates field verification (`needs_field_check`). | `PROVEN` (caveats & distance logic); `PHASE4_PILOT` (field check workflow) |
| **R-05** | Small neighborhood-theme complaint cells enable re-identification of individual residents | Medium | Server-side `k >= 5` suppression clamped in `build_feedback_dashboard` (returns `count: null` and `<5 (suppressed)`). | `test_feedback_dashboard_enforces_k_ge_5_suppression_and_synthetic_dpia_badge` (`PROVEN`) |
| **R-06** | Unauthorized modification of review dispositions or public access to internal staff evidence | High | `access_mode: "staff_only"` rejects unauthenticated requests with HTTP 401; `POST /disposition` enforces `mobility_planner` role and returns HTTP 403 for `mobility_analyst`; append-only SQLite audit log. | `test_disposition_rbac_audit_log_and_pdf_brief_generation` (`PROVEN`) |
| **R-07** | Placeholder review thresholds mistaken for official municipal transit policy | Medium | Every threshold profile and brief carries `threshold_profile_status: "placeholder_not_municipal_policy"`; official policy thresholds are co-defined with Pristina Mobility Department during Phase 2. | `PROVEN` (badge); `PHASE2_DATA` (municipal sign-off) |
| **R-08** | Unlawful social-media scraping or personal data ingestion in Resident Feedback Dashboard | High | Scraping is disabled (`scraping_enabled: false`); demo items carry `synthetic_demo_only_requires_municipal_export_and_dpia`; live ingestion requires written municipal data export agreement, PII stripping via GENIE.AI `pii-service`, and completed DPIA. | `PROVEN` (badge & disabled scraping); `PHASE2_DATA` (DPIA) |

---

## 4. Privacy, data minimization, and DPIA plan (`PHASE2_DATA`)

1. **Zero PII in current repository (`PROVEN`):** No real resident names, phone numbers, email addresses, or vehicle driver identifiers appear anywhere in fixtures, tests, or documentation.
2. **Phase 2 DPIA gate (`PHASE2_DATA`):** Before ingesting live resident feedback from Kuleta Digjitale or municipal portals in Phase 2/3, the team and Pristina municipal data protection officers will complete a formal Data Protection Impact Assessment covering retention windows, GENIE.AI `pii-service` redaction validation for Albanian and Serbian personal names, role-based access logs, and explicit opt-out from live social-media scraping.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
