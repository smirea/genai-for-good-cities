# Choosing One City Track to Submit (Official Rules §7 Guide)

> **Critical Rules Warning (Official Rules §7 & §16):**
> Your team may submit **ONLY ONE** application addressing **ONE** Use Case. Submitting to more than one city, or linking this 3-city monorepo in your Funding Portal application, risks immediate disqualification.
>
> **How to submit safely:**
> 1. Keep this 3-city monorepo private.
> 2. Pick ONE city below.
> 3. Run `bun scripts/export-city.ts <pristina|rivne|skopje> --out exports/<city>` to generate a clean, standalone Apache-2.0 repository containing ONLY that city and the shared GENIE.AI overlay (`packages/zindi-assessment` is omitted by default to respect Zindi private code-sharing rules).
> 4. Keep the exported single-city repository private until written organizer confirmation under Official Rules §16; fill every `[FILL_IN: ...]` placeholder in `projects/<city>/submission/` (putting personal names/emails only in private portal registration fields, not inside attachments).
> 5. Prioritize **Phase 1 Step 1 (Zindi)** FIRST: only the provisional top 100 teams on Zindi have their narrative proposals read by the expert panel.

---

## Side-by-Side Comparison Matrix

![GenAI for Good Cities Edition — 3-City Evaluation Matrix](assets/city-rubric-comparison.svg)

| Dimension | Track 1: Pristina, Kosovo¹ (Transit Route Planning) | Track 2: Rivne, Ukraine (Energy Advisory) | Track 3: Skopje, North Macedonia (Green Infrastructure) |
| --- | --- | --- | --- |
| **Core Problem** | Synthesizing bus schedules, traffic/GPS/IoT feeds, and resident complaints into preparatory route-review flags, immutable revisions, and Monday Committee Packets | Guiding HOAs (ОСББ), residents, and SMEs from guided/free-text building profiles to deterministic DBN V.2.6-31 Zone I heat-balance scenarios, financing notes, and PDF reports | Extracting structured tree/planting obligations from Macedonian/Albanian permits, matching to Green Cadastre GIS (`EPSG:32634`), and gating updates behind expert approval |
| **Target Users (v1)** | Internal municipal mobility planners (`staff_only`) | Public residents, HOA chairs, SMEs (anonymous + capability token) AND municipal advisors (`public_with_staff_mode`) | Internal PE Parks and Greenery / GIS / planning staff ONLY (`staff_only`, no public app in v1) |
| **Languages** | Albanian (`sq`), Serbian Latin + Cyrillic (`sr`), English (`en`) | Ukrainian (`uk`), English (`en`); strictly no `ru` | Macedonian (`mk`), Albanian (`sq`), English (`en`) |
| **Hardest Technical Challenge** | Trilingual dual-script entity resolution (`sq`/`sr-Latn`/`sr-Cyrl`), 6 deterministic flag families (including `demand_mismatch` and `coverage_concern_demand_unknown` under unified `k >= 5` suppression), straight-line Haversine stop schematic, dual-pass directive guard | Zero-LLM-math deterministic DBN V.2.6-31 Zone I heat-balance engine, dual payback (subsidized owner tariff vs. actual municipal heating cost), Cyrillic PDF generation, wartime OPSEC, post-translation numeric check | Scanned Macedonian PDF OCR (`pypdfium2` zero-GPL rasterizer + optional Tesseract) & experimental DXF, `(КО, КП)` parcel ambiguity + CRS alignment, separating planned obligations from official Cadastre trees (anti-greenwashing + transactional outbox) |
| **Data Dependency Risk in Phase 2** | Medium: depends on Prishtina Smart City / Trafiku Urban GPS & IoT API access + municipal threshold agreement | Medium-Low: building profile intake works immediately on day 1; needs Energy Efficiency Office validation of draft cost/geometry/tariff tables and current programme rules | High: depends on representative scanned Macedonian permits, real Green Cadastre CRS/schema, and testing whether CAD files are clean DXF vs. proprietary DWG |
| **Political / Legal / Safety Sensitivity** | UNSCR 1244 (1999) footnote mandatory everywhere; never call Kosovo a "country"; equal `sq`/`sr` parity (including SVG map labels); social-media scraping requires municipal export + DPIA | Wartime OPSEC (optional address redacted on advisor views & reports, no location-linked outage/generator aggregates, never propose changes to municipal `ЦТП`); paid DSTU texts cannot be redistributed; strict supplier/bank impartiality | Fail-closed private investor PII redaction in Macedonian & Albanian permits; no autonomous permitting or enforcement claims; approver role still TBD in brief |
| **Fit for a 2-Person Engineering Team** | **Strongest operational predictability:** bounded MVP scope (GIS & unstructured planning docs explicitly excluded from MVP) with crisp, verifiable non-recommendation & trilingual invariants | **Strongest immediate real-world utility:** public intake + hand-checkable DBN Zone I heat balance + Cyrillic PDF consultation report deliver tangible value to Olena, Andriy, and Iryna even before city data feeds integrate | **Strongest technical depth & novelty:** multimodal permit/DXF parsing + `EPSG:32634` polygon-edge spatial matching + 3 QGIS GeoJSON layers + anti-greenwashing obligations ledger stands out on Technical Approach (35%), with higher Phase 2 OCR/data variance |
| **Standalone Export Command** | `bun scripts/export-city.ts pristina --out exports/pristina` | `bun scripts/export-city.ts rivne --out exports/rivne` | `bun scripts/export-city.ts skopje --out exports/skopje` |

---

## Decision Heuristic for Two Co-Applicants

- **Pick Rivne** if you want the clearest deterministic engineering story (zero-hallucination DBN Zone I heat-balance engine + dual owner/municipal fiscal payback + instant Cyrillic PDF consultation report) with the lowest Phase 2 municipal API integration bottleneck.
- **Pick Pristina** if you want the tightest, best-bounded MVP scope (explicit exclusions in the brief keep engineering risk low) and a strong responsible-AI story around human-in-the-loop preparatory flagging, immutable revisions, and trilingual (`sq`/`sr`/`en`) equity.
- **Pick Skopje** if your team enjoys document extraction + geospatial/GIS pipelines + formal state-machine approval workflows (`403`/`409`/`422` gates + anti-greenwashing obligations ledger + transactional chat-index outbox) and you are comfortable tackling messy scanned Macedonian permits and Cadastre CRS alignment in Phase 2.

---

## Immediate Pre-Submission Timeline (Before 13 December 2026, 23:59 EST)

1. **Today (Priority #1, Zindi Gate):** Create your 2-person team on Zindi, download `Train.csv`, `Test.csv`, `SourceManifest.csv`, `AllowedDatasets.csv`, `SampleSubmission.md`, and `SourceMaterials.zip` into `packages/zindi-assessment/data/raw/`, and run `packages/zindi-assessment/notebooks/ZindiSubmission.ipynb` (`Qwen/Qwen3-1.7B` baseline first, then optional live A/B check against `Qwen/Qwen3.5-2B` spending at most 2 of your daily submissions). Upload ONLY generated `Submission.md` (never `SampleSubmission.md`). Remember: Zindi allows **1 submission/day** and **no new team members in the final 5 days**.
2. **Pick 1 City & Export:** Review the 3 prototypes locally (`bun scripts/start-city.ts <city>`) and run `bun scripts/export-city.ts <chosen-city> --out exports/<chosen-city>`. Keep `exports/<chosen-city>` private until organizer confirmation under Official Rules §16.
3. **Personalize & Submit Narrative:** Fill every `[FILL_IN: ...]` section in `projects/<chosen-city>/submission/narrative-proposal.md` (placing personal names/emails only in the portal's private registration form), run `bun scripts/audit-submissions.ts --strict-final`, and paste the narrative into the IEEE Funding Portal (`grantinterface.com`).

<sub>¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).</sub>
