# Upstream ITU GENIE.AI Pin & Permissive License Profile

- **Upstream Repository:** `https://gitlab.com/international-telecommunications-union/genie-ai`
- **Pinned Commit SHA:** `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`main`, 2026-12-04)
- **Upstream License:** Apache License 2.0

## How This Overlay Extends Upstream GENIE.AI

Rather than forking GENIE.AI, each city deployment layers three additive extensions on top of the upstream GENIE.AI Docker Compose stack:

1. **Multilingual Registry Extension (`language_registry.json`):** Adds the four missing pilot languages (`sq` Albanian, `sr` Serbian, `uk` Ukrainian, `mk` Macedonian) to upstream's 41-language registry (`components/gov-chat-backend/services/translation/language-maps/language-registry.json` and `genie-ai-overlay/chatqna/language-registry.json`).
2. **Entity-Safe English SSOT (`EntityGlossary`):** Runs city-scoped canonical entity & identifier protection before query translation so street/neighborhood aliases, transit line numbers, Ukrainian standards (`DBN V.2.6-31:2021`), and Skopje cadastral parcel keys (`КО`, `КП`) are never mangled by MT, while preserving upstream's `RETRIEVER_HYBRID_BM25_ANALYZER=text_en` invariant.
3. **Typed City Domain Router (`/api/domain/<city>/*`) + Manifest-Driven BFF:** Attaches deterministic municipal engines (route flagging, DBN energy calculation & PDF report export, permit extraction & Green Cadastre approval workflow) alongside unchanged `/v1/chatqna` and `/v1/dataprep/*` OPEA endpoints.

## OSI-Permissive Default Profile (Challenge Official Rules §9)

Our `docker-compose.override.yaml` intentionally resolves upstream third-party license risks so every component in the default runtime profile uses an OSI-approved permissive license:

| Component | Upstream GENIE.AI Default | Our OSI-Permissive Override | Why |
| --- | --- | --- | --- |
| Graph + Vector DB | ArangoDB 3.12+ (source-available) | `arangodb:3.11.14` (Apache-2.0) / SQLite (Public Domain) in local dev | ArangoDB 3.11 was the final Apache-2.0 Community release |
| Main Inference LLM | `ibm-granite/granite-4.1-8b` (Apache-2.0) | `ibm-granite/granite-4.1-8b` (Apache-2.0) | Validated upstream for guided JSON labeling + RAG |
| Translation LLM | `google/gemma-3-4b-it` (Gemma Terms) / `nllb-200` (CC BY-NC) | `ibm-granite/granite-4.1-8b` or `Qwen/Qwen2.5-7B-Instruct` (Apache-2.0) | Eliminates non-OSI custom terms and CC BY-NC weights |
| Embeddings & Reranker | `BAAI/bge-large-en-v1.5` (MIT) & `BAAI/bge-reranker-v2-m3` (Apache-2.0) | Unchanged (MIT & Apache-2.0) | Already permissive |
| PDF Extraction | `pypdf` (BSD-3-Clause, upstream issue #2241) | `pypdf` (BSD-3-Clause) + `pdfplumber` (MIT) + optional Tesseract (Apache-2.0) | Zero AGPL/LGPL extractors |
| Observability | VictoriaMetrics + VictoriaTraces (Apache-2.0) + Grafana (AGPL-3.0) | VictoriaMetrics + VictoriaTraces + OTel Collector (Apache-2.0); Grafana marked optional external UI | Avoids bundling AGPL-3.0 inside the submission stack |

> **Honest verification note:** Full GPU vLLM + ArangoDB Compose orchestration requires a Linux GPU host and was not booted on this local macOS machine without Docker daemon / NVIDIA GPU. Local zero-GPU development mode (`GENIE_RUNTIME_MODE=local`) implements the exact same OPEA wire contracts, SSE stream, JWKS/JWT auth, and W3C `traceparent` spans and is verified end-to-end on this machine.
