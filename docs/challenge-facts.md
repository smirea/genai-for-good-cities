# Challenge Ground Truth & Reference Digest

Verified facts extracted directly from the official IEEE HT × UNDP PDFs, Zindi public API, GENIE.AI GitLab repository (`international-telecommunications-union/genie-ai`), and HuggingFace API on 2026-12-04.

## 1. Official Rules & Eligibility Constraints
- **Deadline:** 13 December 2026, 23:59 EST (Zindi closes 2026-12-14T04:59:00Z).
- **One Use Case Per Team (Official Rules §7):** Each team may submit **ONLY ONE** application addressing **ONE** Use Case. Submitting multiple applications or joining multiple teams causes **immediate disqualification**. (This monorepo builds all 3 so the team can choose 1 to submit.)
- **Team Composition (§8 & Zindi rules):** Informal group of **2 to 4 individuals** (IEEE rule: ≥2, Zindi rule: max 4), all aged **18+** (or age of majority), non-OFAC-sanctioned jurisdictions. Corporate entities/organizations are ineligible. IEEE membership is NOT required.
- **Funding (§1 & §13):** Phase 3: **$10,000 USD** fixed prototype grant per Finalist (9 Finalists, 3 per city). Phase 4: up to **$30,000 USD** innovation award per Winner (3 Winners, 1 per city) for piloting through **31 December 2027**. Total up to $40,000/winning team. Not for profit; covers cloud/GPU, travel, data, tools.
- **Open-Source Licensing (§9):**
  - All Submission code produced during the challenge MUST be publicly released under **Apache 2.0** (standard boilerplate).
  - Any data used to fine-tune embedding, reranking, language, or AI models MUST be publicly released under **Apache 2.0**.
  - Third-party code, tools, and resources MUST use **Apache 2.0, MIT, or other non-exclusive, permissive, non-copyleft, OSI-approved licenses** (NO GPL, AGPL, LGPL).
  - Limited closed-source exceptions require proving non-dependency, no vendor lock-in, and clear necessity (e.g., local language TTS/STT with no open equivalent): our architecture avoids closed-source dependencies completely.
- **No PII in Submission (§16B):** Submission artifacts/code/data must not contain real personally identifying information about team members or third parties (team names/emails go only in the Funding Portal registration form).
- **Mandatory Footnote (Kosovo):** Every mention of Pristina/Kosovo must include the UN Security Council resolution 1244 (1999) reference footnote.

## 2. Evaluation Rubric (All Phases)
- **Technical Approach (35%):** Feasibility, innovative methodology, appropriate use of data/technology, concrete GENIE.AI integration.
- **Impact Potential (25%):** Expected value and real-world outcomes via responsible, inclusive, open-source design.
- **Use Case Alignment (20%):** Clear understanding of the city use case and how directly the solution addresses its key challenges.
- **Team Capability (20%):** Technical expertise, related experience, readiness to collaborate with the city use case owner (includes portfolio/GitHub link in Funding Portal).

## 3. Phase 1 Step 1: Zindi Technical Assessment Rules
- **Gate:** Top 100 provisional teams on Zindi advance to panel evaluation of their Narrative Proposal (48-hour code submission window for top 100 reproducibility verification).
- **Task:** Build a generative AI QA system answering municipal questions across transport, buildings/energy, and urban greenery using documents, tables, maps, spatial datasets, scans, and plans (`Train.csv`, `Test.csv`, `SourceMaterials.zip`, `SourceManifest.csv`, `AllowedDatasets.csv`, `SampleSubmission.md`, `StarterNotebook.ipynb`).
- **Hard Model & Compute Limits:**
  - Open-source languages & publicly available open-source packages ONLY (no custom packages in submission notebook, no paid/credit-card services, no AutoML).
  - **ONE generative model with ≤ 3,000,000,000 parameters** (quantization does NOT reduce parameter count).
  - **Maximum 15 model calls** and **12,000 generated tokens per question** (including thinking, retries, self-checks).
  - Non-generative tools (OCR, parsing, embeddings, reranking, GIS/spatial analysis, deterministic Python calculators) ARE permitted.
  - **Strict Train/Test Separation:** Test questions/sources/derivatives/generated answers are **inference-only** (never train, fine-tune, distill, self-train, or pseudo-label on Test).
- **Verified HuggingFace Parameter Counts (checked 2026-12-04):**
  - DISQUALIFIED (>3B): `Qwen/Qwen2.5-3B-Instruct` (3,085,938,688, non-Apache), `HuggingFaceTB/SmolLM3-3B` (3,075,098,624), `meta-llama/Llama-3.2-3B-Instruct` (3,212,749,824, gated), `ibm-granite/granite-4.0-micro` (3,402,836,480), `microsoft/Phi-4-mini-instruct` (3,836,021,760).
  - COMPLIANT (≤3B, Apache 2.0, ungated):
    - **`Qwen/Qwen3-1.7B`**: 2,031,739,904 params, `text-generation`, Apache 2.0 (Profile A primary).
    - **`Qwen/Qwen3.5-2B`**: 2,274,069,824 params, `image-text-to-text`, Apache 2.0 (Profile B text-only candidate in `pipeline.py`; requires `transformers>=5.2.0`).
    - **`ibm-granite/granite-3.3-2b-instruct`**: 2,533,539,840 params, `text-generation`, Apache 2.0.
- **Scoring Formula (`llm_judge_proposal_evaluation_ieee`):**
  - Per required answer element: `0.8 * correctness + 0.2 * correctness * evidence_support` (each in `{0, 0.5, 1}`).
  - Citations earn zero credit if correctness is 0. Wrong unit or geographic scope = incorrect.
  - Submission format: `SampleSubmission.md` (every Test ID exactly once, natural English answer + explicit source IDs, pages, cells, records, features).

## 4. GENIE.AI Official Architecture & Stack (`gitlab.com/international-telecommunications-union/genie-ai`)
- **License:** Apache 2.0.
- **Core Pattern:** Sovereign, DPG-compliant multilingual RAG built on **OPEA (Open Platform for Enterprise AI)** microservices:
  - `chatqna` (Python 3.11+ / FastAPI, port 8888): DAG orchestrator (`embedding -> retriever -> rerank -> llm`), SSE streaming (`data: {"text":"..."}` / `data: {"type":"chunk","content":"..."}` + terminal metadata + `data: [DONE]`), GENIE.AI protocol extensions (`source_documents`, `retrieval_confidence_score`, `confidence_score`, `is_grounded`, `query_translation_status`, `self_confidence`, `CHATQNA_ENFORCE_ABSTENTION`, per-request top-level overrides `top_n`, `reranking_strategy`, `reranking_threshold`, `traversal_max_depth`, etc.).
  - `dataprep` (Python / FastAPI): Docling + `pypdf` (BSD-3-Clause, explicitly replaced PyMuPDF/AGPL in upstream issue #2241) -> dynamic chunking -> optional contextual retrieval prefix -> guided-JSON LLM labeling -> TEI embedding -> ArangoDB write (`<GRAPH>_SOURCE`, `<GRAPH>_BM25_VIEW`).
  - `retriever` (Python / ArangoDB, port 7000): Hybrid dense + BM25 + RRF (`RETRIEVER_HYBRID_RETRIEVAL_ENABLED=true`, `RETRIEVER_HYBRID_BM25_ANALYZER=text_en`) + optional graph traversal. Encodes category labels and multi-graph fan-out inside OPEA's `search_start` string (`chunk::labels:A,B::graphs:G1,G2::no_legacy:1`).
  - `reranker` (Python / TEI cross-encoder, port 8000): `BAAI/bge-reranker-v2-m3` (Apache 2.0), strategies: `slice` (default `top_n=3`), `threshold`, `slice_threshold`, `knee_threshold`, `adaptive`, rank-weighted exponential-decay `retrieval_confidence_score`.
  - `embedding` (TEI): `BAAI/bge-large-en-v1.5` (MIT, 1024-dim).
  - `textgen` (vLLM): `ibm-granite/granite-4.1-8b` (Apache 2.0, validated for guided JSON) or `Qwen/Qwen2.5-7B-Instruct` (Apache 2.0).
  - `translation`: `google/gemma-3-4b-it` via `vllm-translation-guardrail` (GPU) or `Xenova/nllb-200-distilled-600M` (CPU fallback in BFF).
  - `gov-chat-backend` (BFF): Auth (Keycloak OIDC JWKS, `verify_aud: False`, NO `azp` check), rate limit, chat history, `/api/me/context`, `/api/okf/retrieval-config`, `/api/okf/authz/graphs`, `/api/translate/markdown`, W3C `traceparent` forwarding.
  - `gov-chat-frontend`: **Vue 3 SPA** with `vue-i18n`, Source chips (`metadata.source_documents`), confidence badges, sidebar, admin dashboard.
  - `pii-service`, `ragas-service`, `okf-server`, Keycloak, VictoriaMetrics + VictoriaTraces + Grafana (OTel).
- **English Single Source of Truth (SSOT) Invariant:**
  - Corpus stored & indexed in English (`DOCUMENT_INGESTION_LANGUAGE=en`, `RETRIEVER_HYBRID_BM25_ANALYZER=text_en`), via offline `document-translation` operator tool (`genieai_pdf_translator.py`).
  - Non-English queries translated to English before embedding/retrieval (`HISTORY_TRANSLATION_TARGET="en"`).
  - English answers translated back to user's locale at rendering edge (`STREAMING_TRANSLATION_ENABLED=1` or post-stream).
- **CRITICAL UPSTREAM GAP WE DISCOVERED:** Upstream GENIE.AI `language-registry.json` has 41 languages but is **MISSING** all four required pilot languages:
  - `sq` (Albanian, Latn: NLLB `als_Latn`, Gemma-3 `sq`): Pristina & Skopje
  - `sr` (Serbian, Cyrl: NLLB `srp_Cyrl`, Gemma-3 `sr`): Pristina
  - `uk` (Ukrainian, Cyrl: NLLB `ukr_Cyrl`, Gemma-3 `uk`): Rivne
  - `mk` (Macedonian, Cyrl: NLLB `mkd_Cyrl`, Gemma-3 `mk`): Skopje
  Our common overlay ships the exact upstream-compatible `language-registry.json` extension!

## 5. Summary of the 3 City Use Cases
1. **Pristina, Kosovo¹: Transit Route Planning AI Assistant**
   - Personas: Gent (57, Mobility Planner) & Fatlume (29, resident in new suburban neighborhood).
   - Languages: Albanian (`sq`), Serbian (`sr`), English (`en`).
   - MVP: Natural-language evidence retrieval over approved municipal sources (bus routes/schedules, traffic monitoring, GPS tracking, IoT Hub, resident feedback: GIS layers & unstructured planning docs explicitly outside initial MVP budget); Evidence summaries with clickable source attribution; **Route Review Flagging** (flags candidate routes needing review WITHOUT recommending or making route changes); Human-in-the-Loop preparatory evidence only.
   - Optional: Multilingual expansion, Resident Feedback Dashboard (neighborhood themes + social media sentiment), Cross-Department Query Support (urban development/permitting).
   - Real local context: Trafiku Urban lines (Line 1 Bregu i Diellit-Fushë Kosovë, 1A Airport, 3 Rrethi i Matit-Veternik, 3B, 3C, 4 Matiqan-Gërmia, 7C), Prishtina Smart City (`prishtinasmartcity.com`), Kuleta Digjitale.
2. **Rivne, Ukraine: Energy Advisory AI Assistant**
   - Personas: Olena (57, 22-year advisor at Energy Efficiency Office / Office for Decarbonisation), Andriy (52, HOA/OSBB chair), Iryna (41, small bakery owner running fuel generator during wartime outages).
   - Languages: Ukrainian (`uk`), English (`en`).
   - MVP: Guided Building Profile questionnaire (type, age, floors, heating, bills, comfort concerns, missing-data flags); Measure Comparison based on Ukrainian state standards (**DBN V.2.6-31**, DSTU) & past energy audits; **Deterministic Indicative Cost, Effect & Payback Engine** (strict separation: verified records vs. user-reported vs. dated reference assumptions vs. calculated results; clearly labelled preliminary, NOT a substitute for an energy audit); **Exportable Structured Report (PDF + Markdown/JSON)** ready for consultations/contractors/banks.
   - Optional: Assisted-Use Mode (authorized municipal advisors), Financing Options Explainer (Energy Efficiency Fund / Energodim up to 70% reimbursement, Ukrainian Decarbonization Fund, municipal co-financing, bank loans), SME/Business Building Track (premises only, explicitly excluding industrial/production process audits), Municipal Building Track + anonymised Citywide Energy Overview.
3. **Skopje, North Macedonia: Green Infrastructure AI Assistant**
   - Personas: Elena (44, PE Parks and Greenery Green Cadastre specialist) & Vesna (61, resident in dense low-canopy central neighborhood).
   - Languages: Macedonian (`mk`, primary), Albanian (`sq`), English (`en` technical terms).
   - Target users: Internal municipal / PE Parks and Greenery / GIS / planning staff ONLY (**no public-facing app in v1**).
   - MVP: Document Extraction from construction permits, tree-removal approvals, landscaping plans, Bills of Quantities (searchable/scanned PDFs, DOCX, XLSX + experimental CAD/DXF testing flagged for representative file validation) -> structured existing trees, removals, planned/compensatory planting obligations; Location Matching & Proposed GIS Updates to Green Cadastre with explicit uncertainty flags; Plain-Language Query across Green Cadastre + reviewed docs with source links; **Expert Review Workflow** (source snippet + edit/correct + mandatory authorized staff approval before Cadastre commit; NO autonomous permitting/enforcement decisions).
   - Optional: Cumulative Impact Summaries (combining Green Cadastre + Urban Heat Island + Biotope layers to flag concentrated canopy loss / insufficient compensatory planting), Priority Greening Map, Cross-Municipality View (Centar, Karpoš, Aerodrom, Kisela Voda, Čair, Gazi Baba).

---

<sub>¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).</sub>
