# Pilot Delivery Roadmap and Zero-Profit Budget Plan: Rivne

This plan covers the three challenge delivery stages after Phase 1 selection: the Phase 2 Co-Design Sprint with Rivne stakeholders, the Phase 3 Finalist Prototype ($10,000 USD fixed grant), and the Phase 4 City Pilot (up to $30,000 USD innovation award running through 31 December 2027). In accordance with Official Rules Section 13, all grant funds cover direct delivery costs (sovereign GPU compute, open data preparation, domain validation stipends, independent accessibility/security audits, and municipal collaboration travel) with zero profit margin; core team engineering time beyond itemized direct expenses and stipends is contributed unpaid.

## 1. Phase 2 Use Case Sprint (February – March 2027 · Pre-Prototype Validation, `PHASE2_DATA`)

![Rivne Delivery Roadmap & Zero-Profit Budget ($40K)](assets/roadmap-budget-chart.svg)

Objective: Replace every `draft_pending_energy_efficiency_office_validation` table in `projects/rivne/backend/domain.py` and `seed.py` with dated, office-signed municipal reference values before locking the Phase 3 prototype scope.

| Workstream | Rivne counterpart | Concrete deliverable |
| --- | --- | --- |
| 1. Reference catalogue & thermal geometry sign-off | Rivne Energy Efficiency Office and Office for Decarbonisation | Signed v1.0 dated table of wall, roof, window, building-owned `ІТП`, solar PV, and LFP battery unit cost ranges (`UAH`), floor-area geometry ratios and Climate Zone I baseline R-values, current regulated heating tariff, and actual unsubsidized municipal district heating cost (`PHASE2_DATA`). |
| 2. Financing rules calibration | Energy advisors (Olena's team) | Current active Energy Efficiency Fund `Energodim` Package A and B reimbursement percentages, per-project caps, `ОСББ` vs `ЖБК` rules, and current Rivne City Council co-financing criteria (`PHASE2_DATA`). |
| 3. Knowledge base curation | Municipal energy managers | Cleared anonymised summaries of historical Rivne building energy audits and municipal guidance PDFs translated to English SSOT and ingested into `OKF_rivne_v1` with zero copyrighted DSTU full-text reproduction (`PHASE2_DATA`). |
| 4. OPSEC and security sign-off | Rivne municipal IT and security officer | Formal verification of capability-token lifecycle, zero street-address persistence in advisor reads and exports, municipal `ЦТП` exclusion, and deferral of citywide aggregates until Phase 4 (`PHASE2_DATA`). |

## 2. Phase 3 Prototype Execution (April – July 2027 · $10,000 USD Fixed Grant)

Objective: Harden the working local stack (`PROVEN`) into a production-deployed GENIE.AI + OPEA prototype running with real Rivne office-validated tables (`PHASE2_DATA`), full vLLM Ukrainian/English inference (`ibm-granite/granite-4.1-8b`), ArangoDB `3.11.14`, and Keycloak `26.8.2` advisor authentication (with `city_scope` claim enforcement), validated with live user sessions across all three personas (Andriy, Iryna, Olena).

### Phase 3 itemized zero-profit budget ($10,000 USD)

| Category | Allocation (USD) | Scope and cost basis |
| --- | ---: | --- |
| Sovereign GPU cloud instance (inference, TEI, ArangoDB 3.11, Keycloak 26.8.2) | $2,800 | Single-GPU vLLM node (`ibm-granite/granite-4.1-8b` + `BAAI/bge-large-en-v1.5` + `BAAI/bge-reranker-v2-m3`) plus staging environment during prototype development and judging. |
| Engineering and Ukrainian localization hardening | $3,600 | ArangoDB 3.11 ingestion pipeline for cleared Rivne audit summaries, Ukrainian terminology tuning in `EntityGlossary`, WCAG 2.1 AA screen-reader audit, and PDF report print testing. |
| Certified energy-auditor table validation stipend | $1,600 | Independent review of `DBN V.2.6-31:2021` Climate Zone I heat-balance formulas, `DSTU 9190:2022` alignment, heating-season normalization edge cases, and SME diesel-to-LFP backup assumptions (`PHASE2_DATA`). |
| User testing with Rivne HOA chairs, SME owners, and advisors | $1,200 | Facilitated usability sessions with 10 to 15 Rivne participants (OSBB chairs, ZhBK reps, SME owners, and municipal advisors) and accessibility refinements. |
| Security, OPSEC penetration review, and OTel observability setup | $800 | Capability-token rate limiting, TLS/Keycloak hardening, VictoriaMetrics and VictoriaTraces dashboards, and CI regression harness. |
| **Total Phase 3 Prototype Grant** | **$10,000** | **Zero profit; 100% Apache-2.0 open-source deliverables.** |

## 3. Phase 4 City Pilot & Solution Transfer (July – December 2027 · 6 Months · Up to $30,000 USD, `PHASE4_PILOT`)

Objective: Operate a controlled production pilot with the Rivne Energy Efficiency Office and Office for Decarbonisation from Phase 3 selection through 31 December 2027, culminating in municipal handover and public Digital Public Good release.

### Phased pilot schedule (sized to the remaining calendar window through 31 December 2027)

1. **Stage 4.1: Assisted-Use Soft Launch (Weeks 1 to 4, `PHASE4_PILOT`).** Advisors (Olena and colleagues) run the assistant internally during walk-in and phone consultations for 4 weeks to establish baseline consultation timing, catch phrasing gaps, and verify that every exported PDF matches advisor hand checks.
2. **Stage 4.2: Public Beta for `OSBB` and SME Premises (Months 2 to 4, `PHASE4_PILOT`).** Open anonymous capability-token access on the Rivne municipal portal for residential `OSBB`/`ЖБК` chairs and SME premises owners. Enforce quarterly dated-catalogue updates so `age_days` stays below the 180-day wartime inflation threshold.
3. **Stage 4.3: Municipal Building Track and Optional Anonymised Overview (Months 5 to 6, `PHASE4_PILOT`).** Onboard `municipal_energy_manager` accounts for Rivne schools and kindergartens. Enable district-level anonymised retrofit aggregates ONLY if Rivne municipal security officers approve the `k >= 10` suppression schema with zero outage or generator data.
4. **Stage 4.4: Evaluation, Upstream PRs, and Municipal Handover (Final 2 months ending 31 December 2027, `PHASE4_PILOT`).** Publish anonymized pilot evaluation report, submit the Ukrainian `language-registry.json` patch (`0001-add-sq-sr-uk-mk-language-registry.patch`) and `EntityGlossary` hook upstream to ITU GENIE.AI, and complete municipal operations training.

### Phase 4 itemized zero-profit budget ($30,000 USD ceiling)

| Category | Allocation (USD) | Scope and cost basis |
| --- | ---: | --- |
| Production sovereign GPU and HA hosting ($1,200/mo × 6 pilot months Jul–Dec 2027 = $7,200 prod GPU + $2,400 staging, failover & HA backups) | $9,600 | Dedicated GPU inference host, ArangoDB 3.11 backups, Keycloak 26.8.2 HA, and VictoriaMetrics/VictoriaTraces storage in a European sovereign data center or Rivne municipal infrastructure across the 6-month Phase 4 pilot window. |
| Pilot operations, quarterly catalogue updates, and defect fixes | $8,400 | Quarterly tariff/cost/grant-cap catalogue releases, automated RAG evaluation sweeps, and bug fixes from advisor feedback. |
| Municipal staff training, SOPs, and Ukrainian documentation | $4,200 | Training workshops for Rivne Energy Efficiency Office advisors and IT operators, Ukrainian admin handbook, and catalogue-update runbooks. |
| On-site co-design, pilot workshops, and handover travel | $3,800 | Economy travel and local workshop logistics for team collaboration with Rivne municipal owners and IEEE/UNDP pilot reviews. |
| Independent accessibility, security, and OPSEC audit | $2,400 | External WCAG 2.1 AA audit and wartime OPSEC verification prior to public beta launch. |
| Upstream GENIE.AI open-source contribution and replication package | $1,600 | Packaging the Rivne overlay, Ukrainian registry patch, and single-city deployment templates for other Ukrainian municipalities. |
| **Total Phase 4 Innovation Award** | **$30,000** | **Zero profit; audited receipts submitted per IEEE/UNDP rules.** |

## 4. Pilot measurement plan (no fabricated projections)

All real-world outcomes will be measured empirically during Phase 4 (`PHASE4_PILOT`) rather than assumed upfront:

- **Intake readiness:** Percentage of completed public profiles reaching `completeness_score >= 70%` and generating an exported PDF prior to office consultation (`PHASE4_PILOT`).
- **Advisor effort:** Median advisor intake and verification minutes compared against the Stage 4.1 pre-tool baseline (`PHASE4_PILOT`).
- **Downstream action:** Count of `OSBB` and SME applicants who proceed from a preliminary report to a certified energy audit (using `DSTU 9190:2022` methodology) or financing submission (`PHASE4_PILOT`).
- **Safety and grounding:** Zero OPSEC disclosures, zero commercial endorsements, 100% HTTP 400 enforcement on unsupported locales, and numeric-traceability warning rate tracked weekly via VictoriaMetrics (`PHASE4_PILOT`).

## 5. Sustainability after 31 December 2027

Because the entire stack uses permissive Apache-2.0 and MIT components with zero per-token API fees and zero proprietary vendor lock-in, Rivne can continue running the system on a single modest GPU server (or a regional municipal shared server) while municipal advisors update unit costs and tariffs quarterly through a single JSON/Python catalogue version bump without external consultants.
