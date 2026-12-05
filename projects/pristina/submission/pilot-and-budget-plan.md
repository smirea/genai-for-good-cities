# Pilot and budget plan: Pristina, Kosovo¹ Transit Route Planning AI Assistant

This plan defines the progression from the Phase 2 Collaborative Sprint through the Phase 3 prototype grant ($10,000 USD) and Phase 4 municipal pilot award (up to $30,000 USD through 31 December 2027). All grant funds cover direct non-profit delivery expenses only per Official Rules Section 13. No third-party commercial cloud, bank, or contractor brand names are included per Official Rules Section 16(E).

Claims tags follow the dossier standard: `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, and `PHASE4_PILOT`.

---

## 1. Phase-by-phase execution roadmap (Official Slide 15 schedule)

![Pristina Delivery Roadmap & Zero-Profit Budget ($40K)](assets/roadmap-budget-chart.svg)

### Phase 2: Use Case Sprint with Municipality of Pristina (February – March 2027, `PHASE2_DATA`)

Objective: Replace all `BUILT_SYNTHETIC` fixtures in `projects/pristina/backend/seed.py` with verified municipal schemas, official review thresholds, and signed governance gates.

1. **Data schema onboarding:** Inspect actual Trafiku Urban timetable exports (GTFS or tabular schedules), vehicle GPS telemetry logs, Prishtina Smart City traffic monitoring feeds, and anonymized Kuleta Digjitale / municipal resident feedback exports. Confirm stop coordinates and exact Pristina versus Fushë Kosovë / Kosovo Polje jurisdictional stop tags.
2. **Policy threshold workshop with Mobility Planners:** Co-define official municipal thresholds with Gent's team to replace `placeholder_not_municipal_policy` defaults (headway variance %, peak delay minutes, GPS staleness ceiling, walking catchment radius in meters, complaint cluster floor).
3. **Entity glossary and terminology validation:** Have Albanian-speaking and Serbian-speaking municipal staff verify all neighborhood aliases, stop names, and directive-validator phrase lists across Albanian (`sq`) and Serbian Cyrillic and Latin (`sr`).
4. **DPIA and privacy sign-off:** Complete the municipal Data Protection Impact Assessment, validate GENIE.AI `pii-service` redaction on sample resident feedback records, and confirm whether optional cross-department permitting documents or approved social-media exports remain deferred beyond MVP.

### Phase 3: Functional Prototype (April – July 2027 · $10,000 USD fixed grant, `PHASE2_DATA` -> `PHASE4_PILOT` readiness)

Objective: Deploy the containerized GENIE.AI + OPEA stack (`infra/genie-ai/docker-compose.override.yaml`) on a sovereign GPU-capable server, ingest approved Pristina municipal datasets into ArangoDB `3.11.14`, and run structured planner acceptance testing.

Deliverables:
- Live Keycloak `26.8.2` OIDC authentication (with `city_scope` claim enforcement) for `mobility_planner` and `mobility_analyst` accounts.
- Automated `dataprep` ingestion pipelines for Trafiku Urban schedules, GPS snapshots, traffic digests, and PII-scrubbed feedback exports.
- Live vLLM inference and translation using Apache 2.0 `ibm-granite/granite-4.1-8b` evaluated on a trilingual (`sq`/`sr`/`en`) ground-truth test set with automated directive-guardrail verification and adversarial paraphrase red-teaming.
- Planner usability validation with Mobility Department staff on desktop and tablet form factors, producing signed Monday Committee Packets and Evidence Briefs for at least three priority corridors.

### Phase 4: Municipal Pilot & Solution Transfer (July – December 2027 · 6 months · up to $30,000 USD, `PHASE4_PILOT`)

Objective: Operate a supervised pilot inside the Pristina Mobility Department from Phase 3 selection through 31 December 2027, measure real operational outcomes against pre-pilot baselines, and hand over sustainable municipal operations.

Milestones from Phase 3 selection through 31 December 2027 (sized to the remaining calendar window after Phase 2 sprint and Phase 3 prototype judging):
- **Stage 4.1 (Launch and baseline capture, first 4 to 6 weeks):** Log pre-pilot baseline effort for route review preparation; onboard Mobility Department planners and analysts; establish weekly scheduled GPS and feedback snapshot ingestion.
- **Stage 4.2 (Mid-pilot audit and edge-coverage field checks):** Review all `demand_mismatch`, `coverage_concern_demand_unknown`, and `insufficient_evidence` flags with municipal planners; track field-verification outcomes (`needs_field_check` dispositions) in underserved edge neighborhoods (such as Veternik, Mati 2, and Kalabria); publish mid-pilot responsible AI audit covering bias, citation accuracy, directive red-teaming, and unified `k >= 5` suppression.
- **Stage 4.3 (Optional extensions if approved by municipality):** Evaluate enabling the optional cross-department urban permitting toggle (`categoryLabels: ["permitting"]`) and expanded trilingual review workflows only after core MVP metrics meet targets.
- **Stage 4.4 (Handover and open-source release by 31 December 2027):** Complete municipal IT handover runbooks, backup/restore drills for ArangoDB and disposition audit logs, upstream Apache 2.0 PRs to ITU GENIE.AI (`language_registry.json` + `EntityGlossary`), and final Phase 4 pilot evaluation report.

---

## 2. Non-profit budget breakdown

All figures below allocate 100% of grant funds to direct non-profit delivery expenses (sovereign compute, specialist validation stipends, municipal co-design travel/workshops, independent security/accessibility audits, and open-source handover), with $0 profit margin; core team engineering time beyond itemized direct expenses and stipends is contributed unpaid.

### Phase 3 Prototype Budget ($10,000 USD)

| Category | Allocation (USD) | Specific purpose |
| --- | ---: | --- |
| Self-hosted GPU & application server compute (4 months) | $3,200 | Single-GPU inference host for vLLM (`ibm-granite/granite-4.1-8b`), TEI embeddings/reranker, ArangoDB 3.11.14, Keycloak 26.8.2, and VictoriaMetrics/Traces |
| Data engineering, `dataprep` connectors & trilingual QA | $2,800 | Connectors for real Trafiku Urban / Prishtina Smart City formats, trilingual `sq`/`sr`/`en` evaluation corpus, and PII redaction testing |
| Municipal co-design & acceptance workshops in Pristina | $2,200 | Travel, local workshop facilitation, Albanian/Serbian terminology review, and planner usability sessions |
| Security hardening, accessibility audit & DPIA preparation | $1,200 | Independent WCAG 2.1 AA check, Keycloak PKCE review, and municipal DPIA documentation |
| Contingency and open-source packaging | $600 | Documentation, backup storage, and upstream GENIE.AI contribution testing |
| **Total Phase 3** | **$10,000** | **Zero profit** |

### Phase 4 Pilot Innovation Budget (up to $30,000 USD through 31 December 2027)

| Category | Allocation (USD) | Specific purpose |
| --- | ---: | --- |
| Sovereign production hosting & encrypted backups ($1,200/mo × 6 pilot months Jul–Dec 2027 = $7,200 prod GPU + $2,400 staging, failover & backups) | $9,600 | Dedicated GPU inference node, ArangoDB/SQLite backup storage, staging environment, and TLS/monitoring operations across the 6-month Phase 4 pilot window |
| Iterative engineering & municipal connector maintenance | $8,400 | Feed reliability updates, schema drift handling, `EntityGlossary` maintenance, and upstream GENIE.AI alignment |
| Field validation, equity outreach & planner training | $5,500 | Non-digital rider outreach sessions to counter digital-divide underreporting, field verification support, and staff training materials in `sq` and `sr` |
| Independent responsible AI, privacy & evaluation audit | $4,000 | Mid-pilot and end-of-pilot audits aligned with IEEE AIS Standards and NIST AI RMF covering citation faithfulness, directive-guardrail red-teaming, and DPIA compliance |
| Municipal IT handover & sustainability documentation | $2,500 | Operations runbooks, staff administration workshops, and Apache 2.0 public release artifacts |
| **Total Phase 4** | **$30,000** | **Zero profit** |

---

## 3. Pilot evaluation metrics (`PHASE4_PILOT` only)

No target outcome percentages are fabricated prior to live municipal baseline collection. Each KPI below will be measured by comparing pre-pilot baseline records against Phase 4 pilot logs:

| KPI | Measurement method | Verification source |
| --- | --- | --- |
| **Brief preparation effort** | Planner hours per corridor review packet before vs. during pilot | Municipal Mobility Department time logs (`PHASE4_PILOT`) |
| **Citation verification rate** | Percentage of brief claims traced to valid municipal records during planner review | `metadata.source_documents` + planner QA spot-checks (`PHASE4_PILOT`) |
| **Directive-guardrail compliance** | Count of operational directives emitted across `en`, `sq`, and `sr` logs (target: 0) | Automated post-processing audit + red-team logs (`PROVEN` test harness; `PHASE4_PILOT` live audit) |
| **Script & language retrieval parity** | Top-k overlap across paired Albanian, Serbian Cyrillic, Serbian Latin, and English queries | Monthly automated benchmark over live municipal corpus (`PROVEN` harness; `PHASE4_PILOT` live data) |
| **GPS telemetry blind-spot capture** | Share of stale-GPS routes flagged `insufficient_evidence` instead of cleared | Flag evaluation snapshots vs. Trafiku Urban telemetry logs (`PHASE4_PILOT`) |
| **Underserved edge-area review coverage** | Count of `demand_mismatch` and `coverage_concern_demand_unknown` clusters reviewed and dispositioned (`scheduled_for_review` / `needs_field_check`) by planners | Append-only `pristina_disposition_audit` log (`PHASE4_PILOT`) |

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
