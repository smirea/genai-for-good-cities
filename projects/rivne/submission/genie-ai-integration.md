# GENIE.AI and OPEA Technical Integration: Rivne

This document describes how the Rivne Energy Advisory AI Assistant integrates into the official ITU GENIE.AI and OPEA (Open Platform for Enterprise AI) microservices architecture while maintaining strict Apache-2.0 and permissive open-source compliance.

## 1. Upstream GENIE.AI baseline and license-clean overlay (`PROVEN`)

Our architecture layers directly on top of upstream ITU GENIE.AI (`gitlab.com/international-telecommunications-union/genie-ai`), pinned at commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`, via two reusable repository packages and one production Docker Compose override:

- `packages/genie-overlay` (Python 3.12 / FastAPI): Implements the exact GENIE.AI OPEA wire protocol (`/v1/chatqna` JSON and SSE streaming, `/v1/retrieval`, `/v1/reranking`, `/v1/dataprep/ingest_document`, `/v1/dataprep/ingest_file`, `/v1/dataprep/retract_file`, `/v1/dataprep/documents`, `/v1/documents/{id}/source`, `/v1/languages`, `/v1/traces`) and mounts Rivne's typed router at `/api/domain/rivne`.
- `packages/genie-bff` (TypeScript / Bun 1.4.5): Shared Backend-for-Frontend configured strictly by `projects/rivne/city.manifest.json`.
- `infra/genie-ai/docker-compose.override.yaml`: Production Compose overlay pinning OSI-permissive images only.

### License gaps resolved in our overlay (`PROVEN`)

Audit of upstream GENIE.AI images identified four non-permissive dependencies that would violate Challenge Official Rules Section 9. Our overlay resolves every one of them:

| Upstream component | Upstream license issue | Rivne overlay replacement | License |
| --- | --- | --- | --- |
| ArangoDB 3.12+ | Source-available license | Pinned `arangodb:3.11.14` Community (`infra/genie-ai/docker-compose.override.yaml`) + SQLite FTS5/vector/graph local dev store | Apache-2.0 |
| NLLB-200 / Gemma 3 translation | CC BY-NC 4.0 / custom terms | `vllm/vllm-openai:v0.7.3` serving `ibm-granite/granite-4.1-8b` for both grounded chat and entity-safe translation | Apache-2.0 |
| Grafana dashboards | AGPLv3 | Omitted from core bundle; metrics and traces export to `victoriametrics/victoria-metrics:v1.112.0` and `victoriametrics/victoria-traces:v0.2.0` via OpenTelemetry Collector | Apache-2.0 |
| PyMuPDF / fpdf2 PDF tools | AGPL / LGPL | `pypdf` (BSD-3-Clause) for extraction and `reportlab` (BSD-3-Clause) + bundled `Roboto-Regular.ttf` / `Roboto-Bold.ttf` (Apache-2.0) for Cyrillic PDF generation | BSD-3-Clause / Apache-2.0 |

## 2. Upstream contribution: Ukrainian (`uk`) language-registry patch (`PROVEN`)

Upstream GENIE.AI `components/gov-chat-backend/services/translation/language-maps/language-registry.json` ships 41 languages and omits Ukrainian (`uk`). Without patching this registry, Ukrainian queries fail language lookup before reaching translation or retrieval.

Our shared overlay (`packages/genie-overlay/genie_overlay/data/language_registry.json`) extends the registry with exact upstream schema fidelity:

- `languages.uk`: `{"name": "Ukrainian", "script": "Cyrl"}`
- `modelCodes["nllb-200"].uk`: `"ukr_Cyrl"`
- `modelCodes["gemma-3"].uk`: `"uk"`
- `modelCodes["translategemma"].uk`: `"uk"`
- `modelCodes["vllm-apache"].uk`: `"Ukrainian"`

While the shared registry carries the full multilingual set for upstream compatibility, Rivne's `city.manifest.json` restricts runtime locales to `["uk", "en"]`. The BFF rejects any unsupported locale (including `ru`) with HTTP 400 before the request reaches OPEA, and the Rivne OPEA app sets `allowed_languages={"uk", "en"}` as defense in depth.

## 3. End-to-end OPEA DAG and domain architecture

```
Vue 3 SPA (projects/rivne/frontend, port 5102)
    |  (uk / en, WCAG 2.1 AA, GenieChatPanel + 4 workflow tabs)
    v
Shared Bun BFF (packages/genie-bff, port 3102, manifest: projects/rivne/city.manifest.json)
    |-- Locale gate: uk | en only (HTTP 400 on ru)
    |-- Auth gate: public_with_staff_mode (anonymous + X-Capability-Token OR Keycloak OIDC JWT)
    |-- OKF carrier: hybrid mode -> authorized_graph_names=["GRAPH", "OKF_rivne_v1"]
    |-- W3C traceparent injection and forwarding
    v
GENIE.AI OPEA Overlay + Rivne Domain Router (projects/rivne/backend/app.py, port 8102)
    |-- [A] Natural-Language RAG Path (/v1/chatqna)
    |     1. EntityGlossary.protect(): resolves ДБН В.2.6-31 / DBN B.2.6-31 -> DBN-V.2.6-31:2021,
    |        flags superseded :2016 and DSTU B A.2.2-12:2015, emits ЦТП OPSEC and ЖБК notices
    |     2. Translation edge (uk -> en SSOT) with placeholders preserving standard codes byte-for-byte
    |     3. Hybrid Retriever: dense (BAAI/bge-large-en-v1.5 MIT) + BM25 (text_en) + RRF + graph
    |        encoded via GENIE.AI search_start ("chunk::graphs:GRAPH,OKF_rivne_v1")
    |     4. Cross-Encoder Reranker (BAAI/bge-reranker-v2-m3 Apache-2.0) + calibrated confidence
    |     5. Abstention check (CHATQNA_ENFORCE_ABSTENTION=true) or LLM synthesis (granite-4.1-8b)
    |     6. Numeric Traceability post_processor: verifies figures against retrieved chunks,
    |        dated catalogue, and active scenario runs
    |     7. Translation edge (en -> uk) restoring protected canonical codes verbatim
    |
    `-- [B] Deterministic Domain Path (/api/domain/rivne/*)
          - GET  /catalogue?as_of=YYYY-MM-DD (versioned, 180-day inflation staleness guard)
          - POST /profiles (3 tracks, 4-tier provenance, capability_token, HTTP 422 SME guardrail)
          - GET  /profiles/{id} & PATCH /profiles/{id} (advisor_verified preserves user_reported)
          - POST /profiles/{id}/scenarios (100% pure-Python low/mid/high + dual payback engine)
          - GET  /scenario-runs/{run_id}/report?format=pdf|md|json (HTTP 409 stale guard, Roboto PDF)
```

## 4. Wire-protocol fidelity with upstream GENIE.AI (`PROVEN`)

- **Flat source document metadata.** `metadata.source_documents` emits `{ document_id, document_name, url, categoryLabels, serviceLabels, score, locator }` matching upstream `gov-chat-frontend` chip rendering, with `context_text` populated only when `include_contexts: true`.
- **OKF graph encoding.** `packages/genie-overlay/genie_overlay/label_contract.py` encodes graph fan-out and label filters inside OPEA's `search_start` field (`chunk::labels:...::graphs:GRAPH,OKF_rivne_v1`) identically to upstream `retriever`.
- **Dual authentication posture.** Production Keycloak (`infra/keycloak/realm-cities-template.json`, realm `genie-cities`, PKCE S256 client `gov-chat-frontend`) validates RS256 JWKS signatures, `iss`, and `exp` with `verify_aud=False` to match upstream `keycloak_token_validator.py`, while enforcing Rivne city scope and explicit roles (`energy_advisor`, `municipal_energy_manager`) on advisor routes. Public residents and SMEs bypass Keycloak via anonymous capability tokens (`X-Capability-Token`).
- **Observability.** Every request propagates W3C `traceparent` across BFF and OPEA spans (`chatqna.orchestrate`, `retriever.hybrid_search`, `reranker.rerank`, `dataprep.ingest`), exported to `otel-collector` (`infra/observability/otel-collector-config.yaml`) and queryable locally at `/api/traces`.

## 5. Production deployment profile (`PHASE2_DATA`, `PHASE4_PILOT`)

In local development and CI (`GENIE_RUNTIME_MODE=local`), Rivne runs with zero GPUs using SQLite FTS5, deterministic dense hashing, and explicit `local-grounded` synthesis (`PROVEN`). For Phase 3 and Phase 4 deployment in Rivne, the same container stack switches via environment variables (`GENIE_RUNTIME_MODE=opea`, `GENIE_AUTH_MODE=keycloak`, `VLLM_LLM_ENDPOINT=http://vllm:8000`) onto either a municipal on-premises GPU server or a sovereign European GPU cloud instance running ArangoDB 3.11.14, TEI, vLLM (`ibm-granite/granite-4.1-8b`), Keycloak 26.1, and VictoriaMetrics/VictoriaTraces (`PHASE4_PILOT`).
