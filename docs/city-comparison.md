# Choosing One City Track to Submit (Official Rules §7 Guide)

> **Critical Rules Warning (Official Rules §7 & §16):**
> Your team may submit **ONLY ONE** application addressing **ONE** Use Case. Submitting to more than one city, or linking this 3-city monorepo in your Funding Portal application, risks immediate disqualification.
>
> **How to submit safely:**
> 1. Keep this 3-city monorepo private.
> 2. Pick ONE city below.
> 3. Run `bun scripts/export-city.ts <pristina|rivne|skopje>` to generate a clean, standalone Apache-2.0 repository containing ONLY that city + shared GENIE.AI overlay + shared Zindi notebook.
> 4. Fill every `[FILL_IN: ...]` placeholder in `projects/<city>/submission/` (team names, bios, portfolio link pointing ONLY to the exported single-city repo or separate prior work).
> 5. Prioritize **Phase 1 Step 1 (Zindi)** FIRST — only the provisional top 100 teams on Zindi have their narrative proposals read by the expert panel!

---

## Side-by-Side Comparison Matrix

| Dimension | Track 1: Pristina, Kosovo¹ (Transit Route Planning) | Track 2: Rivne, Ukraine (Energy Advisory) | Track 3: Skopje, North Macedonia (Green Infrastructure) |
| --- | --- | --- | --- |
| **Core Problem** | Synthesizing bus schedules, traffic/GPS/IoT feeds, and resident complaints into preparatory route-review flags & briefs | Guiding HOAs (ОСББ), residents, and SMEs from building profiles to deterministic DBN V.2.6-31 energy scenarios, financing notes, and PDF reports | Extracting structured tree/planting obligations from Macedonian/Albanian permits, matching to Green Cadastre GIS, and gating updates behind expert approval |
| **Target Users (v1)** | Internal municipal mobility planners (`staff_only`) | Public residents, HOA chairs, SMEs (anonymous + capability token) AND municipal advisors (`public_with_staff_mode`) | Internal PE Parks and Greenery / GIS / planning staff ONLY (`staff_only`, no public app in v1) |
| **Languages** | Albanian (`sq`), Serbian Latin + Cyrillic (`sr`), English (`en`) | Ukrainian (`uk`), English (`en`) — strictly no `ru` | Macedonian (`mk`), Albanian (`sq`), English (`en`) |
| **Hardest Technical Challenge** | Trilingual dual-script entity resolution (`sq`/`sr-Latn`/`sr-Cyrl`), coverage-gap `demand_mismatch` detection without GIS layers, dual-pass non-recommendation enforcement | Zero-LLM-math deterministic DBN V.2.6-31 engine, dual payback (subsidized owner tariff vs. actual municipal heating cost), Cyrillic PDF generation, wartime OPSEC | Scanned Macedonian PDF OCR + experimental CAD/DXF, `(КО, КП)` parcel ambiguity + CRS alignment, separating planned obligations from official Cadastre trees (anti-greenwashing) |
| **Data Dependency Risk in Phase 2** | Medium: depends on Prishtina Smart City / Trafiku Urban GPS & IoT API access + municipal threshold agreement | Medium-Low: building profile intake works immediately on day 1; needs Energy Efficiency Office validation of draft cost/formula tables and current programme rules | High: depends on representative scanned Macedonian permits, real Green Cadastre CRS/schema, and testing whether CAD files are clean DXF vs. proprietary DWG |
| **Political / Legal / Safety Sensitivity** | UNSCR 1244 (1999) footnote mandatory everywhere; never call Kosovo a "country"; equal `sq`/`sr` parity; social-media scraping requires municipal export + DPIA | Wartime OPSEC (optional address, no location-linked outage/generator aggregates, never propose changes to municipal `ЦТП`); paid DSTU texts cannot be redistributed; strict supplier/bank impartiality | Private investor PII redaction in permits; no autonomous permitting or enforcement claims; approver role still TBD in brief |
| **Fit for a 2-Person Engineering Team** | **Strongest operational predictability** — bounded MVP scope (GIS & unstructured planning docs explicitly excluded from MVP) with crisp, verifiable non-recommendation & multilingual invariants | **Strongest immediate real-world utility** — public intake + deterministic calculation + Cyrillic PDF consultation report deliver tangible value to Olena, Andriy, and Iryna even before city data feeds integrate | **Strongest technical depth & novelty** — multimodal permit/DXF parsing + GIS location matching + anti-greenwashing obligations register stands out on Technical Approach (35%), with higher Phase 2 OCR/data variance |
| **Standalone Export Command** | `bun scripts/export-city.ts pristina` | `bun scripts/export-city.ts rivne` | `bun scripts/export-city.ts skopje` |

---

## Decision Heuristic for Two Co-Applicants

- **Pick Rivne** if you want the clearest deterministic engineering story (zero-hallucination DBN calculation engine + dual owner/municipal fiscal payback + instant Cyrillic PDF consultation report) with the lowest Phase 2 municipal API integration bottleneck.
- **Pick Pristina** if you want the tightest, best-bounded MVP scope (explicit exclusions in the brief keep engineering risk low) and a strong responsible-AI story around human-in-the-loop preparatory flagging and trilingual (`sq`/`sr`/`en`) equity.
- **Pick Skopje** if your team enjoys document extraction + geospatial/GIS pipelines + formal state-machine approval workflows (`403`/`409`/`422` gates + anti-greenwashing obligations ledger) and you are comfortable tackling messy scanned Macedonian permits and Cadastre CRS alignment in Phase 2.

---

## Immediate Pre-Submission Timeline (Before 13 December 2026, 23:59 EST)

1. **Today (Priority #1 — Zindi Gate):** Create your 2-person team on Zindi, download `Train.csv`, `Test.csv`, `SourceManifest.csv`, `AllowedDatasets.csv`, `SampleSubmission.md`, and `SourceMaterials.zip` into `packages/zindi-assessment/data/raw/`, and run `packages/zindi-assessment/notebooks/ZindiSubmission.ipynb` (`Qwen/Qwen3-1.7B` baseline first, then optional A/B check against `Qwen/Qwen3.5-2B` spending at most 2 of your daily submissions). Remember: Zindi allows **1 submission/day** and **no new team members in the final 5 days**!
2. **Pick 1 City & Export:** Review the 3 prototypes locally (`README.md` quickstart) and run `bun scripts/export-city.ts <chosen-city>`.
3. **Personalize & Submit Narrative:** Fill every `[FILL_IN: ...]` section in `projects/<chosen-city>/submission/narrative-proposal.md` with your real team details, publish ONLY the exported single-city repo (check the inquiry form first if unsure whether a public repo before deadline triggers Official Rules §16), and paste the narrative into the IEEE Funding Portal (`grantinterface.com`).

<sub>¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).</sub>
