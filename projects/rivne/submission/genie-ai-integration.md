# GENIE.AI and OPEA Technical Integration: Rivne

This document describes how the Rivne Energy Advisory AI Assistant integrates with ITU GENIE.AI (pinned upstream commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`) and the Open Platform for Enterprise AI (OPEA) microservices architecture while maintaining strict Apache-2.0 and permissive open-source compliance. `packages/genie-overlay` is a wire-compatible standalone/overlay profile paired with a verified upstream language-registry patch and verified upstream Docker Compose override.

## 1. Upstream GENIE.AI baseline and license-clean overlay (`PROVEN`)

Our architecture pairs three reusable components with additive patches targeting upstream ITU GENIE.AI (`gitlab.com/international-telecommunications-union/genie-ai`, pinned at commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`):

- `packages/genie-overlay` (Python 3.12 / FastAPI): Implements the wire-compatible GENIE.AI OPEA endpoints (`/v1/chatqna` JSON and SSE streaming, `/v1/retrieval`, `/v1/reranking`, `/v1/dataprep/ingest_document`, `/v1/dataprep/ingest_file`, `/v1/dataprep/retract_file`, `/v1/dataprep/documents`, `/v1/documents/{id}/source`, `/v1/translate/markdown`, `/v1/languages`, `/v1/traces`) and mounts Rivne's typed router at `/api/domain/rivne`.
- `packages/genie-bff` (TypeScript / Bun 1.4.5): Shared Backend-for-Frontend configured strictly by `projects/rivne/city.manifest.json`.
- `infra/genie-ai/docker-compose.override.yaml` & `infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`: Verified upstream Compose override (`docker compose config --images` clean with zero port collisions or downgrades) and verified upstream language-registry patch (`git apply --check` clean).

### Upstream license gaps resolved in our overlay (`PROVEN`)

Audit of upstream GENIE.AI images identified three non-permissive container/model defaults that would conflict with Challenge Official Rules Section 9. Our overlay resolves every one of them:

| Upstream component (`0908ca9c`) | Upstream license issue | Rivne overlay replacement | License |
| --- | --- | --- | --- |
| `arango-vector-db` (`arangodb:3.12.14`) | Source-available license | Pinned `arangodb:3.11.14` Community in `docker-compose.override.yaml` + SQLite FTS5/vector/graph local dev store. Because 3.11 predates native vector indexes, `ArangoHybridStore` runs bounded cosine scan over TEI embeddings + `text_en` BM25 + 1-hop `{safe}_EDGES` traversal. | Apache-2.0 |
| NLLB-200 / Gemma 3 translation | CC BY-NC 4.0 / custom terms | `vllm/vllm-openai:v0.29.0` serving `ibm-granite/granite-4.1-8b` for both grounded chat and entity-safe translation | Apache-2.0 |
| Grafana dashboards | AGPLv3 | Omitted from core bundle; metrics and traces export to `victoriametrics/victoria-metrics:v1.138.0` and `victoriametrics/victoria-traces:v0.9.2` via `otel/opentelemetry-collector-contrib:0.152.0` | Apache-2.0 |

For Rivne's own PDF report generation (which upstream GENIE.AI does not include), we use BSD-3-Clause `reportlab` + bundled Apache-2.0 `Roboto-Regular.ttf` / `Roboto-Bold.ttf` fonts alongside BSD-3-Clause `pypdf` for verification, keeping zero LGPL/AGPL PDF tools in the closure.

## 2. Upstream contribution: Ukrainian (`uk`) language-registry patch (`PROVEN`)

Upstream GENIE.AI `components/gov-chat-backend/services/translation/language-maps/language-registry.json` ships 41 languages and omits Ukrainian (`uk`). Without patching this registry, Ukrainian queries fail language lookup before reaching translation or retrieval.

Our repository ships both the unified upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`) and runtime registry (`packages/genie-overlay/genie_overlay/data/language_registry.json`, mounted via `GENIE_LANGUAGE_REGISTRY_PATH`):

- `languages.uk`: `{"name": "Ukrainian", "script": "Cyrl"}`
- `modelCodes["nllb-200"].uk`: `"ukr_Cyrl"`
- `modelCodes["gemma-3"].uk`: `"uk"`
- `modelCodes["translategemma"].uk`: `"uk"`
- `modelCodes["vllm-apache"].uk`: `"Ukrainian"`

While the shared registry carries the full multilingual set for upstream compatibility, Rivne's `city.manifest.json` restricts runtime locales to `["uk", "en"]`. Both the BFF and OPEA reject `ru` with HTTP 400 across `/api/chat`, `/api/translate/markdown` (both `source_language` and `target_language`), and `/report`.

## 3. End-to-end OPEA DAG and domain architecture

![Rivne Sovereign GENIE.AI + OPEA Architecture](assets/architecture-genie-dag.svg)

```text
Vue 3 SPA (projects/rivne/frontend, port 5102)
    |  (uk / en, WCAG 2.1 AA target, GenieChatPanel + 4 workflow tabs)
    v
Shared Bun BFF (packages/genie-bff, port 3102, manifest: projects/rivne/city.manifest.json)
    |-- Fail-closed GENIE_AUTH_MODE + city_scope check on JWTs
    |-- Locale gate: uk | en only (HTTP 400 on ru for chat and translate)
    |-- Auth gate: public_with_staff_mode (anonymous + X-Capability-Token OR Keycloak OIDC JWT)
    |-- OKF carrier: hybrid mode -> authorized_graph_names=["GRAPH", "OKF_rivne_v1"]
    |-- W3C traceparent injection and forwarding
    v
GENIE.AI OPEA Overlay + Rivne Domain Router (projects/rivne/backend/app.py, port 8102)
    |-- [A] Natural-Language RAG Path (/v1/chatqna)
    |     1. EntityGlossary.protect(): resolves ДБН В.2.6-31 / DBN B.2.6-31 -> DBN-V.2.6-31:2021,
    |        flags superseded :2016 and DSTU B A.2.2-12:2015, emits ЦТП OPSEC and ЖБК notices
    |     2. Translation edge (uk -> en SSOT) with placeholders preserving standard codes byte-for-byte
    |     3. Hybrid Retriever: dense (BAAI/bge-large-en-v1.5 MIT) + BM25 (text_en) + 1-hop EDGES + RRF
    |        encoded via GENIE.AI search_start ("chunk::graphs:GRAPH,OKF_rivne_v1")
    |        + extra_chunks_provider injecting ephemeral redacted active-profile scenario summary
    |     4. Reranker (live TEI BAAI/bge-reranker-v2-m3 Apache-2.0 when configured;
    |        rank-decay retrieval quality band high>=0.72 / moderate>=0.45)
    |     5. Abstention check (CHATQNA_ENFORCE_ABSTENTION=true) or LLM synthesis (granite-4.1-8b)
    |     6. Pass 1 Numeric Traceability warning check (post_processor, EN)
    |     7. Translation edge (en -> uk) restoring protected canonical codes verbatim
    |     8. Pass 2 Numeric Traceability warning check (post_translate_context_processor, UK/EN)
    |
    `-- [B] Deterministic Domain Path (/api/domain/rivne/*)
          - GET  /catalogue?as_of=YYYY-MM-DD (versioned, 180-day inflation staleness guard)
          - POST /profiles/parse-intake (deterministic UK/EN free-text parser with bounds checks)
          - POST /profiles (3 tracks, 4-tier provenance, capability_token, HTTP 422 SME guardrail)
          - GET  /profiles/{id} & PATCH /profiles/{id} (optional_address stripped, 409 CAS, preserves user_reported)
          - POST /profiles/{id}/scenarios (100% pure-Python DBN Zone I heat balance + low/mid/high + dual payback)
          - GET  /scenario-runs/{run_id}/report?format=pdf|md|json (HTTP 409 stale guard, Roboto PDF)
```

## 4. Wire-protocol fidelity with upstream GENIE.AI (`PROVEN`)

- **Flat source document metadata.** `metadata.source_documents` emits `{ document_id, document_name, url, categoryLabels, serviceLabels, score, locator }` matching upstream `gov-chat-frontend` chip rendering, with `context_text` populated only when `include_contexts: true`.
- **OKF graph encoding.** `packages/genie-overlay/genie_overlay/label_contract.py` encodes graph fan-out and label filters inside OPEA's `search_start` field (`chunk::labels:...::graphs:GRAPH,OKF_rivne_v1`) identically to upstream `retriever`.
- **Dual authentication posture.** Production Keycloak (`quay.io/keycloak/keycloak:26.8.2`, `infra/keycloak/realm-cities-template.json`, realm `genie-cities`, PKCE S256 client `gov-chat-frontend`, `city_scope` mapper) validates RS256 JWKS signatures, `iss`, and `exp` with `verify_aud=False` to match upstream `keycloak_token_validator.py`, while enforcing Rivne city scope and explicit roles (`energy_advisor`, `municipal_energy_manager`) on advisor routes. Public residents and SMEs bypass Keycloak via anonymous capability tokens (`X-Capability-Token`).
- **Observability.** Every request propagates W3C `traceparent` across BFF and OPEA spans (`chatqna.orchestrate`, `retriever.hybrid_search`, `reranker.rerank`, `dataprep.ingest`), exported to `otel-collector` (`infra/observability/otel-collector-config.yaml`) and queryable locally at `/api/traces`.

## 5. Production deployment profile (Phase 3 / `PHASE4_PILOT`)

In local development and CI (`GENIE_RUNTIME_MODE=local`), Rivne runs with zero GPUs using SQLite FTS5, deterministic dense hashing, and explicitly badged `local-grounded` synthesis (`PROVEN`). Compose layering (`docker compose config`, attaching city services to `genieai_network` and capping ArangoDB `3.11.14` dense scans at 5,000 chunks) and the 45-language upstream patch (`git apply --check`) are verified (`PROVEN`); live GPU vLLM + ArangoDB `3.11.14` + Keycloak `26.8.2` Compose cluster boot requires a GPU host and has NOT been executed locally (planned for Phase 3 and `PHASE4_PILOT`). For Phase 3 and Phase 4 deployment in Rivne, the container stack mounts persistent city state at `city_domain_data:/var/lib/genie-cities` (`GENIE_DOMAIN_DB_PATH`) and switches via environment variables (`GENIE_RUNTIME_MODE=opea`, `GENIE_AUTH_MODE=keycloak`, `VLLM_LLM_ENDPOINT=http://vllm:8000`) onto either a municipal on-premises GPU server or a sovereign European GPU cloud instance.
