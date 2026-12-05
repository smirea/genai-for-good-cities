# GENIE.AI and OPEA integration architecture: Pristina, Kosovo¹

This document details how the Pristina Transit Route Planning AI Assistant integrates with ITU/UNICC GENIE.AI (pinned upstream commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`, Apache 2.0) and the Open Platform for Enterprise AI (OPEA) microservice stack. `packages/genie-overlay` is a wire-compatible standalone/overlay profile paired with a verified upstream language-registry patch and verified upstream Docker Compose override.

Claims tags follow the dossier standard: `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, and `PHASE4_PILOT`.

---

## 1. End-to-end OPEA microservice DAG

![Pristina Sovereign GENIE.AI + OPEA Architecture](assets/architecture-genie-dag.svg)

Natural-language evidence retrieval runs through the standard GENIE.AI `/api/chat` to `/v1/chatqna` path without altering the upstream retrieval contract (`PROVEN`). Deterministic route metrics, 6-family review flagging, immutable revisions, RBAC dispositions, zero-border spatial corridors, snapshot diffs, and PDF/Markdown Briefs & Monday Committee Packets run beside it under `/api/domain/pristina/*`.

```text
[Vue 3 Staff Portal (sq / sr / en, port 5101)]
      |  Bearer JWT + W3C traceparent
      v
[Shared Bun BFF (packages/genie-bff, port 3101)]
  - Fails closed if GENIE_AUTH_MODE is unset; enforces city_scope claim
  - Enforces access_mode="staff_only" (HTTP 401 on anonymous)
  - Validates language in ["sq", "sr", "en"] on /api/chat & /api/translate/markdown
  - Injects OKF hybrid carrier: graphs=["GRAPH", "OKF_pristina_v1"]
  - Forwards optional categoryLabels=["transit"] or ["transit","permitting"]
      |
      +--> POST /v1/chatqna (GENIE.AI OPEA Overlay, port 8101)
      |      1. EntityGlossary.protect() [PRE-TRANSLATION]
      |         - Diacritic fold + Cyrillic->Latin transliteration
      |         - Exact token boundaries (Line 3 != 3B/3C)
      |         - Ambiguity gate ("Mati" -> clarify Mati 1 / Mati 2 / Matiqan)
      |         - Scope notice ("Fushë Kosovë / Kosovo Polje")
      |      2. Query translation -> English SSOT (via Apache-2.0 vLLM)
      |      3. Hybrid Retriever (ArangoDB 3.11.14 BM25 text_en + bounded cosine
      |         scan over TEI embeddings + 1-hop EDGES traversal + RRF;
      |         local SQLite FTS5 + dense + graph in zero-GPU CI/dev)
      |      4. Reranker (live TEI BAAI/bge-reranker-v2-m3 when configured;
      |         rank-decay retrieval quality band high>=0.72 / moderate>=0.45)
      |      5. Abstention gate (CHATQNA_ENFORCE_ABSTENTION=true)
      |      6. Grounded generation (ibm-granite/granite-4.1-8b via vLLM;
      |         explicitly badged local-grounded mode offline)
      |      7. Pass 1 Guardrail: enforce_preparatory_only_en() [PRE-TRANSLATION]
      |      8. Output translation -> sq / sr / en (EntityGlossary-protected)
      |      9. Pass 2 Guardrail: enforce_preparatory_only_localized() [POST-TRANSLATION]
      |     10. SSE stream + flat metadata.source_documents + trace_id
      |
      +--> /api/domain/pristina/* (Typed Domain Router, port 8101)
             - GET  /routes & GET /routes/{route_id}/profile?snapshot=<id>
             - GET  /routes/{route_id}/brief?format=md|pdf (Monday Committee Packet)
             - GET  /spatial/corridors & GET /snapshots/diff
             - GET  /documents/{doc_id}/chunks (Evidence Drawer)
             - POST /flags/evaluate (mobility_planner) & POST /flags/preview (analyst read-only)
             - GET  /flags & GET /flags/{flag_id}/revisions (immutable revision history)
             - POST /flags/{flag_id}/disposition (mobility_planner only, 409 CAS on revision_id)
             - GET  /flags/{flag_id}/brief?format=md|pdf&revision_id=<id> (reportlab + Roboto TTF)
             - GET  /feedback/dashboard (unified k >= 5 suppression + DPIA badge)
```

---

## 2. Upstream GENIE.AI language-registry gap and patch (`PROVEN`)

Inspecting upstream ITU GENIE.AI (`components/gov-chat-backend/services/translation/language-maps/language-registry.json` at commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`) revealed 41 configured languages and zero entries for Albanian (`sq`) or Serbian (`sr`).

Our repository ships both the unified upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`, verified clean against pinned commit `0908ca9c` with `git apply --check`) and the runtime registry at `packages/genie-overlay/genie_overlay/data/language_registry.json` (mounted read-only to `/etc/genie-ai/language-registry.json` via `GENIE_LANGUAGE_REGISTRY_PATH` in `infra/genie-ai/docker-compose.override.yaml`):

| ISO 639-1 | Name | Script | `nllb-200` code | `gemma-3` / `translategemma` | `vllm-apache` (default) |
| --- | --- | --- | --- | --- | --- |
| `sq` | Albanian | `Latn` | `als_Latn` | `sq` | `Albanian` |
| `sr` | Serbian | `Cyrl` | `srp_Cyrl` | `sr` | `Serbian` |

Both Serbian Cyrillic (`Сунчани Брег`, `Улпијана`, `Драгодан`) and Serbian Latin (`Sunčani Breg`, `Ulpijana`, `Dragodan`) are first-class inputs because `EntityGlossary` folds diacritics and transliterates Cyrillic deterministically before lookup (`PROVEN`). Default production translation routes through Apache 2.0 `ibm-granite/granite-4.1-8b` on vLLM rather than CC BY-NC 4.0 NLLB-200 or custom-terms Gemma 3 so the deployment obeys Official Rules Section 9 without licensing exceptions.

---

## 3. Protocol and OKF fidelity (`PROVEN`)

1. **Wire-compatible citations:** `metadata.source_documents` emits flat objects (`document_id`, `document_name`, `url`, `categoryLabels`, `serviceLabels`, `score`, `locator`) matching upstream `gov-chat-frontend` source chips. Clicking any chip fetches `/api/documents/{document_id}/source` and renders both the English SSOT text and the original Albanian or Serbian text (`packages/genie-ui/src/GenieChatPanel.vue`).
2. **OKF `search_start` carrier:** `packages/genie-overlay/genie_overlay/label_contract.py` encodes category labels and multi-graph fan-out into upstream's exact `search_start` format: `chunk::labels:transit::graphs:GRAPH,OKF_pristina_v1`. Toggling optional cross-department permitting in the UI changes the carrier to `labels:transit,permitting` without modifying backend endpoints.
3. **English SSOT BM25 alignment:** Production configuration sets `DOCUMENT_INGESTION_LANGUAGE=en` and `RETRIEVER_HYBRID_BM25_ANALYZER=text_en` on ArangoDB `<GRAPH>_BM25_VIEW`, matching upstream `ArangoHybridStore.query_bm25_view`, with automatic `bootstrap_graphs()` initialization on startup.

---

## 4. ArangoDB 3.11.14, Keycloak 26.8.2, and OpenTelemetry (`PROVEN` Compose layering; Phase 3 / `PHASE4_PILOT` live cluster)

`infra/genie-ai/docker-compose.override.yaml` matches upstream's exact service names (`arango-vector-db`, `tei`, `tei_reranker`, `vllm`, `keycloak`, `otel-collector`, `victoriametrics`, `victoriatraces`), attaches city services to `genieai_network`, and was verified with `docker compose -f <upstream>/docker-compose.yaml -f infra/genie-ai/docker-compose.override.yaml config --images` (`PROVEN`):

| Service | Image / Model | License | Purpose |
| --- | --- | --- | --- |
| Graph + BM25 + Vector DB (`arango-vector-db`) | `arangodb:3.11.14` | Apache 2.0 | Final Apache 2.0 Community release (replaces upstream `3.12.14` source-available image). Because 3.11 predates native vector indexes, `ArangoHybridStore` runs bounded cosine scoring (5,000-chunk scan cap) over TEI embeddings + `text_en` BM25 + 1-hop `{safe}_EDGES` traversal. |
| Embeddings (`tei`) | `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9.3` + `BAAI/bge-large-en-v1.5` | Apache 2.0 / MIT | 1024-dim English SSOT embeddings |
| Reranker (`tei_reranker`) | `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9.3` + `BAAI/bge-reranker-v2-m3` | Apache 2.0 | Cross-encoder reranking with rank-decay retrieval quality band |
| LLM & Translation (`vllm`, `--profile gpu`) | `vllm/vllm-openai:v0.29.0` + `ibm-granite/granite-4.1-8b` | Apache 2.0 | Grounded synthesis + `sq`/`sr`/`en` translation |
| Identity Provider (`keycloak`) | `quay.io/keycloak/keycloak:26.8.2` | Apache 2.0 | OIDC PKCE (`gov-chat-frontend`) + `city_scope` claim mapper + JWKS validation |
| Telemetry Collector (`otel-collector`) | `otel/opentelemetry-collector-contrib:0.152.0` | Apache 2.0 | W3C `traceparent` ingest across BFF and OPEA |
| Metrics & Traces (`victoriametrics`, `victoriatraces`) | `victoriametrics/victoria-metrics:v1.138.0` + `victoriametrics/victoria-traces:v0.9.2` | Apache 2.0 | Sovereign observability without bundling AGPL dashboards |

> **Honest verification disclosure:** Compose configuration rendering (`docker compose config`) and upstream patch application (`git apply --check`) are `PROVEN`. Live GPU vLLM + ArangoDB 3.11 + Keycloak Compose cluster execution requires a GPU server and has NOT been booted locally (planned for Phase 3 and `PHASE4_PILOT`). Persistent city domain state mounts `city_domain_data:/var/lib/genie-cities` via `GENIE_DOMAIN_DB_PATH`.

### Authentication and RBAC boundary

Upstream GENIE.AI `keycloak_token_validator.py` validates JWT signatures via Keycloak JWKS, `iss`, and `exp` while setting `verify_aud: False` and skipping `azp` so multiple municipal clients share one resource server. We preserve that exact resource-server behavior and add defense-in-depth checks at both the BFF (`packages/genie-bff/src/server.ts`) and Pristina domain endpoints (`projects/pristina/backend/app.py`):

- Unauthenticated requests to `/api/chat`, `/api/documents`, and `/api/domain/pristina/*` return HTTP 401 (`staff_only`).
- `city_scope` mismatches return HTTP 403 (`infra/keycloak/realm-cities-template.json` maps `city_scope` directly into access tokens via a hardcoded/user-attribute protocol mapper).
- `POST /api/domain/pristina/flags/evaluate` and `POST /flags/{flag_id}/disposition` enforce `mobility_planner` and return HTTP 403 for `mobility_analyst` (which uses read-only `/flags/preview`).
- `infra/keycloak/realm-cities-template.json` pre-defines `mobility_planner`, `mobility_analyst`, and `dataprep_admin` realm roles plus PKCE client settings for `http://localhost:5101/*`.

---

## 5. Planned upstream contributions (`PHASE2_DATA` / `PHASE4_PILOT`)

1. Submit `infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch` (`sq` and `sr` entries in `language_registry.json`) upstream to ITU's `genie-ai` repository under Apache 2.0.
2. Publish the generic `EntityGlossary` pre-translation token-protection module (`packages/genie-overlay/genie_overlay/entity_glossary.py`) as an optional GENIE.AI preprocessing hook for municipalities with multi-script toponyms and alphanumeric transit identifiers.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
