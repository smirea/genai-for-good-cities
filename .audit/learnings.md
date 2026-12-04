# Shared Learnings Log (Coordinator ↔ Dedicated Project Neon Workers)

Updated continuously by the coordinator throughout implementation and shared across all three `neon` project workers (`pristina`, `rivne`, `skopje`).

## Baseline Grounding Learnings (2026-12-04)
1. **Upstream GENIE.AI Missing All 4 Pilot Languages:** `components/gov-chat-backend/services/translation/language-maps/language-registry.json` in ITU's `genie-ai` repo has 41 languages and omits `sq` (Albanian), `sr` (Serbian), `uk` (Ukrainian), and `mk` (Macedonian). Every city project inherits our patched registry (`packages/genie-overlay/genie_overlay/data/language_registry.json`) and documents this exact upstream contribution in `submission/genie-ai-integration.md`.
2. **Non-Copyleft PDF Parsing Only:** Upstream GENIE.AI replaced `PyMuPDF` (AGPL) with `pypdf` (BSD-3-Clause) in issue #2241. Challenge Official Rules §9 strictly forbid copyleft (GPL/AGPL/LGPL). Never add `pymupdf`/`fitz`, `chardet` (LGPL), `fpdf2` (LGPL — use `reportlab` BSD-3-Clause!), or GPL geospatial packages.
3. **Zindi ≤ 3B Parameter Count Trap:** Many "3B" models exceed 3,000,000,000 parameters (`Qwen2.5-3B-Instruct` = 3.086B, `Llama-3.2-3B` = 3.213B, `SmolLM3-3B` = 3.075B, `granite-4.0-micro` = 3.403B). Verified strictly compliant Apache 2.0 models: `Qwen/Qwen3.5-2B` (2.274B, native multimodal!), `ibm-granite/granite-3.3-2b-instruct` (2.534B), `Qwen/Qwen3-1.7B` (2.032B).
4. **GENIE.AI Wire Protocol Precision:**
   - `metadata.source_documents` uses flat `{ document_id, document_name, url, categoryLabels, serviceLabels, score }` — NO `rag_chunks`, NO `text` field on the wire.
   - `search_start` encodes label filters and multi-graph fan-out via `chunk::labels:A,B::graphs:G1,G2::no_legacy:1`.
   - `keycloak_token_validator.py` intentionally skips `azp` validation and sets `verify_aud: False` (validates `signature` via JWKS, `iss`, and `exp`).
   - English SSOT requires `RETRIEVER_HYBRID_BM25_ANALYZER=text_en` when corpus is translated offline to English; changing the analyzer alone breaks BM25.
5. **Kosovo UNSCR 1244 Footnote:** Every Pristina artifact (UI footer, API disclaimer, README, proposal, pitch) must carry the standard footnote: *"References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999)."*
