# Pitch deck and 3-minute live demo script: Pristina, Kosovo¹

Ten-slide Phase 3 presentation outline plus a timed 3-minute live demo script running directly against the working Pristina backend, shared Bun BFF, and Vue 3 staff portal.

Claims tags follow the dossier standard: `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, and `PHASE4_PILOT`.

---

## 10-slide pitch deck

### Slide 1: Title and mission
- **Title:** Pristina, Kosovo¹ Transit Route Planning AI Assistant
- **Subtitle:** Sovereign, trilingual preparatory evidence for municipal mobility planners on GENIE.AI
- **Core promise:** Surface verifiable transit bottlenecks and underserved edge neighborhoods while keeping 100% of operational decisions with human planners.
- **Footnote:** ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 2: The Pristina mobility evidence gap
- Fast suburban growth in Veternik, Mati 2, and Kalabria outpaces legacy bus route reviews.
- Planners like Gent spend review cycles reconciling Trafiku Urban schedules, GPS feeds, IoT traffic digests, and Kuleta Digjitale feedback across Albanian, Serbian, and English.
- Indirect beneficiary: residents like Fatlume in new edge neighborhoods whose long walk to bus stops stays invisible without structured catchment evidence.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 3: Strict preparatory-only boundary (`PROVEN`)
- Staff-only portal (`access_mode: "staff_only"`): no unmoderated public resident chatbot in v1.
- Never recommends, authorizes, or executes route, schedule, or stop changes.
- Enforced at three layers: system prompt, Pydantic schema (`extra="forbid"` banning `proposed_action`), and a dual-pass English + Albanian + Serbian (Cyrillic and Latin) operational-directive validator.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 4: Built directly on ITU GENIE.AI + OPEA (`PROVEN`)
- Pinned to upstream GENIE.AI commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`.
- Closed a real upstream gap: upstream GENIE.AI `language-registry.json` has 41 languages and omits Albanian (`sq`) and Serbian (`sr`). Our overlay ships the Apache 2.0 registry extension.
- 100% OSI-permissive production target: ArangoDB `3.11.14`, `ibm-granite/granite-4.1-8b`, `BAAI/bge-large-en-v1.5`, `BAAI/bge-reranker-v2-m3`, Keycloak `26.1`, VictoriaMetrics + VictoriaTraces.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 5: Entity-preserving trilingual and dual-script retrieval (`PROVEN`)
- `EntityGlossary` runs before translation: exact token boundaries keep `linja 3` isolated from `3B` and `3C`.
- `Bregu i Diellit`, `Sunčani Breg`, `Сунчани Брег`, and `Suncani Breg` return the exact same top-k municipal document IDs.
- Dual names (`Arbëria` / `Dragodan`) are handled neutrally; bare `Mati` triggers clarification (`Mati 1`, `Mati 2`, `Matiqan`); `Fushë Kosovë` / `Kosovo Polje` injects a separate-municipality scope notice.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 6: Deterministic Route Review Flagging Engine (`PROVEN` / `BUILT_SYNTHETIC`)
- Identical `(snapshot_id, threshold_profile_version, engine_version)` inputs always produce identical flags.
- Editable placeholder thresholds explicitly badged `placeholder_not_municipal_policy` until municipal sign-off in Phase 2 (`PHASE2_DATA`).
- Five flag families: `headway_variance`, `peak_delay`, `complaint_surge`, `insufficient_evidence` (stale GPS >72h never declared clean), and `demand_mismatch` (edge neighborhoods >500m from nearest stop via `haversine_m`, no GIS layers needed in MVP).
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 7: Human-in-the-loop RBAC and reproducible PDF Evidence Briefs (`PROVEN`)
- Role separation: `mobility_analyst` gets HTTP 403 on disposition writes; `mobility_planner` records dispositions in an append-only audit log.
- One-click Markdown and PDF Route Review Evidence Briefs (`reportlab` + Apache 2.0 Roboto TTF rendering Albanian diacritics and Serbian Cyrillic cleanly).
- Every brief carries frozen metrics, linked source excerpts, underreporting caveat, audit trail, preparatory disclaimer, and UNSCR 1244 footnote.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 8: Responsible AI, privacy, and MVP honesty (`PROVEN` / `PHASE2_DATA`)
- Mapped to all 7 official IEEE, UNESCO, UNDP, and DPG frameworks.
- Optional Resident Feedback Dashboard clamps `k >= 5` small-count suppression server-side, displays an explicit digital-divide caveat, and badges social-media sentiment as synthetic requiring municipal export and DPIA.
- Optional cross-department permitting retrieval is an off-by-default chat scope toggle respecting initial MVP budget exclusions (no GIS layers, no unstructured planning archives, no passenger-counting hardware).
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 9: Phase 2 -> Phase 3 ($10K) -> Phase 4 ($30K) roadmap (`PHASE2_DATA` / `PHASE4_PILOT`)
- Phase 2 Sprint: replace synthetic fixtures with real Trafiku Urban / Prishtina Smart City schemas, ratify policy thresholds, complete municipal DPIA.
- Phase 3 ($10,000 non-profit grant): deploy containerized vLLM + ArangoDB 3.11 + Keycloak stack and run bilingual planner acceptance tests.
- Phase 4 (up to $30,000 through 31 December 2027): supervised Mobility Department pilot measuring real review effort, citation accuracy, and edge-neighborhood field checks against pre-pilot baselines.
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

### Slide 10: Team readiness and open-source handover
- `[FILL_IN: 2 to 4 team members and core roles, without personal emails or PII in repository copy]`
- Every line of code, font, container pin, and default model is Apache 2.0, MIT, or BSD-3-Clause.
- Live demonstration ready now on ports `8101` (OPEA), `3101` (BFF), and `5101` (Vue 3 staff portal).
- ¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).

---

## 3-minute live demo script

Pre-demo startup (run before taking the stage):

```bash
uv run uvicorn projects.pristina.backend.app:app --host 127.0.0.1 --port 8101
bun packages/genie-bff/src/cli.ts --manifest projects/pristina/city.manifest.json
bun run --cwd projects/pristina/frontend dev
```

1. **0:00 - 0:30 | Staff-only posture, language switcher, and preparatory banner**
   - Open `http://127.0.0.1:5101`. Point out the `Municipal Staff Only` and `BUILT_SYNTHETIC` badges, the persistent preparatory-only banner, and the UNSCR 1244 (1999) footer.
   - Switch UI language across **Shqip (sq)**, **Српски (sr)**, and **English (en)**.

2. **0:30 - 1:15 | Tab 1 (Evidence Chat): collision safety, script parity, and scope guardrails**
   - Keep the optional `permitting` toggle **OFF** (showing MVP transit-only scope).
   - Click or type `linja 3` -> show all three returned source chips belong exclusively to Line 3 (zero 3B/3C leakage). Click a source chip to open the Source Evidence Drawer showing both English SSOT and Albanian/Serbian original text.
   - Query `Сунчани Брег` -> show identical grounded documents to `Bregu i Diellit`.
   - Query `Bus coverage in Mati` -> show the explicit clarification prompt (`Mati 1`, `Mati 2`, `Matiqan`) instead of a silent guess.
   - Query `Fushë Kosovë` -> show the neighboring-municipality scope notice.

3. **1:15 - 2:10 | Tab 2 (Route Review Flags) & Tab 3 (Route Profiles): deterministic flags and RBAC**
   - Open **Route Profiles** -> select **Line 4** -> show stale GPS (100h, 18% coverage) marked `Insufficient Evidence`, never "clean".
   - Open **Route Review Flags** -> show `placeholder_not_municipal_policy` editable thresholds and click **Run Deterministic Evaluation**.
   - Highlight `demand_mismatch` on **Veternik South** (approx. 980 m from nearest stop via `haversine_m`, 28 complaints) and `insufficient_evidence` on **Line 4**, noting zero `proposed_action` field.
   - Switch role dropdown to **Mobility Analyst (Read-only)** and attempt to save a disposition -> demonstrate HTTP 403 enforcement.
   - Switch back to **Mobility Planner (Gent)** -> record `scheduled_for_review` with a rationale note -> click **Download Brief (PDF)** and open the generated PDF showing Albanian diacritics, Serbian Cyrillic, frozen metrics, audit trail, preparatory disclaimer, and UNSCR 1244 footnote.

4. **2:10 - 3:00 | Tab 4 (Optional Resident Feedback Dashboard) and close**
   - Open **Resident Feedback (Optional)** -> highlight `k >= 5` suppressed cells (`<5 (suppressed)`), the digital-divide underreporting caveat, and the red `synthetic_demo_only_requires_municipal_export_and_dpia` badge on social-media sentiment.
   - Close by restating readiness for Phase 2 municipal data onboarding and Phase 4 piloting through 31 December 2027.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
