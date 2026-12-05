# Upstream ITU GENIE.AI Pin & Permissive License Profile

- **Upstream Repository:** `https://gitlab.com/international-telecommunications-union/genie-ai`
- **Pinned Commit SHA:** `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`main`, 2026-12-04)
- **Upstream License:** Apache License 2.0

## How This Overlay Extends Upstream GENIE.AI

`packages/genie-overlay` is a wire-compatible standalone/overlay profile that matches upstream ITU GENIE.AI's OPEA endpoints (`/v1/chatqna`, `/v1/dataprep/*`, `/v1/retrieval`, `/v1/reranking`, `/v1/translate/markdown`) while layering three additive extensions on top of the upstream Compose stack:

1. **Multilingual Registry Patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`):** Adds the four missing pilot languages (`sq` Albanian, `sr` Serbian, `uk` Ukrainian, `mk` Macedonian) to upstream's 41-language registry (`components/gov-chat-backend/services/translation/language-maps/language-registry.json` and `genie-ai-overlay/chatqna/language-registry.json`). Verified clean against pinned commit `0908ca9c` with `git apply --check`.
2. **Entity-Safe English SSOT (`EntityGlossary`):** Runs city-scoped canonical entity & identifier protection before query translation so local neighborhood aliases, transit line IDs, building codes, and cadastral parcel keys are never mangled by MT, while preserving upstream's `RETRIEVER_HYBRID_BM25_ANALYZER=text_en` invariant.
3. **Typed City Domain Router (`/api/domain/<city>/*`) + Manifest-Driven BFF:** Attaches deterministic municipal domain endpoints alongside unchanged `/v1/chatqna` and `/v1/dataprep/*` OPEA endpoints, backed by a persistent SQLite volume (`city_domain_data:/var/lib/genie-cities`) configured via `GENIE_DOMAIN_DB_PATH`.

## OSI-Permissive Default Profile (Challenge Official Rules §9)

`infra/genie-ai/docker-compose.override.yaml` uses upstream's exact service names (`arango-vector-db`, `tei`, `tei_reranker`, `vllm`, `keycloak`, `otel-collector`, `victoriametrics`, `victoriatraces`) so `docker compose -f <upstream>/docker-compose.yaml -f infra/genie-ai/docker-compose.override.yaml config` overrides `arango-vector-db` cleanly without port collisions or image downgrades:

| Component | Upstream GENIE.AI Default (`0908ca9c`) | Our OSI-Permissive Override | Why |
| --- | --- | --- | --- |
| Graph + Vector DB (`arango-vector-db`) | `arangodb:3.12.14` (source-available) | `arangodb:3.11.14` (Apache-2.0) / SQLite (Public Domain) in local dev | ArangoDB 3.11 was the final Apache-2.0 Community release. Because 3.11 lacks native vector indexes (introduced in 3.12+), `ArangoHybridStore` runs bounded cosine scoring over TEI embeddings (up to 5,000 label-filtered chunks per graph) combined with pre-filtered `text_en` BM25 and 1-hop `{safe}_EDGES` traversal. |
| Main Inference LLM (`vllm`) | `vllm/vllm-openai:v0.29.0` + `ibm-granite/granite-4.1-8b` (Apache-2.0) | Same image & model (`ibm-granite/granite-4.1-8b`, Apache-2.0) with GPU device reservation (`--profile gpu`) | Validated upstream for guided JSON labeling + grounded RAG |
| Translation LLM | `google/gemma-3-4b-it` (Gemma Terms) / `nllb-200` (CC BY-NC) | `ibm-granite/granite-4.1-8b` or `Qwen/Qwen2.5-7B-Instruct` (Apache-2.0) | Eliminates non-OSI custom terms and CC BY-NC weights |
| Embeddings & Reranker (`tei`, `tei_reranker`) | `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9.3` (`BAAI/bge-large-en-v1.5` MIT & `BAAI/bge-reranker-v2-m3` Apache-2.0) | Unchanged (MIT & Apache-2.0) | Already permissive |
| Identity (`keycloak`) | `quay.io/keycloak/keycloak:26.8.2` (Apache-2.0) | Same image + `realm-cities-template.json` adding `city_scope` claim mapper & city RBAC roles | Enforces strict city-scoped JWT verification in production |
| PDF Extraction & OCR | `pypdf` (BSD-3-Clause, upstream issue #2241) | `pypdf` (BSD-3-Clause) + `pdfplumber` (MIT) + `pypdfium2` (Apache-2.0/BSD-3-Clause) + optional Tesseract (Apache-2.0) | Zero AGPL/LGPL extractors |
| Observability | `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, `victoriametrics/victoria-traces:v0.9.2` (Apache-2.0) + Grafana (AGPL-3.0) | Same Apache-2.0 OTel + VictoriaMetrics + VictoriaTraces images; Grafana omitted from default submission bundle | Avoids bundling AGPL-3.0 inside the submission stack |
| Non-Permissive Upstream Auxiliaries (`clamav`, `*-init` `busybox`) | `clamav/clamav:stable-debian` (GPLv2) enabled by default; `busybox` (GPLv2) init containers | `clamav` pushed to `profiles: ["excluded-non-permissive"]`; `arango-vector-db` and `otel-collector` clear `depends_on` init hooks; layered deployment targets only the OSI-permissive service set | Eliminates GPLv2 containers from layered deployments (Official Rules §9) |

> **Honest verification note:** Upstream Compose layering (`docker compose -f .audit/sources/genie-docker-compose.yaml -f infra/genie-ai/docker-compose.override.yaml config --images`) and the 45-language upstream patch (`git apply --check`) are verified (`PROVEN`), with `clamav` excluded from active services and TEI health checks overridden to ports `8081`/`8082`. Full live GPU vLLM + ArangoDB 3.11 + Keycloak Compose cluster boot requires a Linux GPU host and has NOT been executed locally (planned for Phase 3 prototype / `PHASE4_PILOT`). Local zero-GPU development mode (`GENIE_RUNTIME_MODE=local`) implements the exact same OPEA wire contracts, SSE stream, JWKS/JWT auth, and W3C `traceparent` spans and is verified end-to-end locally.
