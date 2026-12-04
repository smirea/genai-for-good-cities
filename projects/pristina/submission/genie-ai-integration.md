# GENIE.AI and OPEA integration architecture: Pristina, Kosovo¹

This document details how the Pristina Transit Route Planning AI Assistant integrates with ITU/UNICC GENIE.AI (pinned upstream commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`, Apache 2.0) and the Open Platform for Enterprise AI (OPEA) microservice stack.

Claims tags follow the dossier standard: `PROVEN`, `BUILT_SYNTHETIC`, `PHASE2_DATA`, and `PHASE4_PILOT`.

---

## 1. End-to-end OPEA microservice DAG

Natural-language evidence retrieval runs through the standard GENIE.AI `/api/chat` to `/v1/chatqna` path without forking the upstream retrieval contract (`PROVEN`). Deterministic route metrics, review flagging, RBAC dispositions, and PDF/Markdown Evidence Briefs run beside it under `/api/domain/pristina/*`.

```text
[Vue 3 Staff Portal (sq / sr / en, port 5101)]
      |  Bearer JWT + W3C traceparent
      v
[Shared Bun BFF (packages/genie-bff, port 3101)]
  - Enforces access_mode="staff_only" (HTTP 401 on anonymous)
  - Validates language in ["sq", "sr", "en"] (HTTP 400 otherwise)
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
      |      3. Hybrid Retriever (ArangoDB 3.11.14 BM25 text_en + dense vector + RRF;
      |         local SQLite FTS5 + dense + graph in zero-GPU CI/dev)
      |      4. Cross-Encoder Reranker (BAAI/bge-reranker-v2-m3, calibrated confidence)
      |      5. Abstention gate (CHATQNA_ENFORCE_ABSTENTION=true)
      |      6. Grounded generation (ibm-granite/granite-4.1-8b via vLLM;
      |         explicitly badged local-grounded mode offline)
      |      7. Pass 1 Guardrail: enforce_preparatory_only_en() [PRE-TRANSLATION]
      |      8. Output translation -> sq / sr / en (EntityGlossary-protected)
      |      9. Pass 2 Guardrail: enforce_preparatory_only_localized() [POST-TRANSLATION]
      |     10. SSE stream + flat metadata.source_documents + trace_id
      |
      +--> /api/domain/pristina/* (Typed Domain Router, port 8101)
             - GET  /routes
             - GET  /routes/{route_id}/profile?snapshot=<id>
             - POST /flags/evaluate  (deterministic, haversine_m, no proposed_action)
             - GET  /flags
             - POST /flags/{flag_id}/disposition  (mobility_planner only -> 403 analyst)
             - GET  /flags/{flag_id}/brief?format=md|pdf (reportlab + Roboto TTF)
             - GET  /feedback/dashboard  (k >= 5 suppression + DPIA badge)
```

---

## 2. Upstream GENIE.AI language-registry gap and patch (`PROVEN`)

Inspecting upstream ITU GENIE.AI (`components/gov-chat-backend/services/translation/language-maps/language-registry.json` at commit `0908ca9cba375af3abb3bc7c796a6dbad463bf92`) revealed 41 configured languages and zero entries for Albanian (`sq`) or Serbian (`sr`).

Our repository ships the upstream-compatible registry extension at `packages/genie-overlay/genie_overlay/data/language_registry.json` (mounted read-only to `/etc/genie-ai/language-registry.json` in `infra/genie-ai/docker-compose.override.yaml`):

| ISO 639-1 | Name | Script | `nllb-200` code | `gemma-3` / `translategemma` | `vllm-apache` (default) |
| --- | --- | --- | --- | --- | --- |
| `sq` | Albanian | `Latn` | `als_Latn` | `sq` | `Albanian` |
| `sr` | Serbian | `Cyrl` | `srp_Cyrl` | `sr` | `Serbian` |

Both Serbian Cyrillic (`Сунчани Брег`, `Улпијана`, `Драгодан`) and Serbian Latin (`Sunčani Breg`, `Ulpijana`, `Dragodan`) are first-class inputs because `EntityGlossary` folds diacritics and transliterates Cyrillic deterministically before lookup (`PROVEN`). Default production translation routes through Apache 2.0 `ibm-granite/granite-4.1-8b` on vLLM rather than CC BY-NC 4.0 NLLB-200 or custom-terms Gemma 3 so the deployment obeys Official Rules Section 9 without licensing exceptions.

---

## 3. Protocol and OKF fidelity (`PROVEN`)

1. **Wire-compatible citations:** `metadata.source_documents` emits flat objects (`document_id`, `document_name`, `url`, `categoryLabels`, `serviceLabels`, `score`, `locator`) matching upstream `gov-chat-frontend` source chips. Clicking any chip fetches `/api/documents/{document_id}/source` and renders both the English SSOT text and the original Albanian or Serbian text (`packages/genie-ui/src/GenieChatPanel.vue`).
2. **OKF `search_start` carrier:** `packages/genie-overlay/genie_overlay/label_contract.py` encodes category labels and multi-graph fan-out into upstream's exact `search_start` format: `chunk::labels:transit::graphs:GRAPH,OKF_pristina_v1`. Toggling optional cross-department permitting in the UI changes the carrier to `labels:transit,permitting` without modifying backend endpoints.
3. **English SSOT BM25 alignment:** Production configuration sets `DOCUMENT_INGESTION_LANGUAGE=en` and `RETRIEVER_HYBRID_BM25_ANALYZER=text_en` on ArangoDB `<GRAPH>_BM25_VIEW`, matching upstream `ArangoHybridStore.query_bm25_view`.

---

## 4. ArangoDB 3.11.14, Keycloak 26.1, and OpenTelemetry (`PROVEN` config, `PHASE2_DATA` / `PHASE4_PILOT` hosting)

`infra/genie-ai/docker-compose.override.yaml` layers cleanly on top of upstream GENIE.AI Docker Compose with strict OSI-permissive pins:

| Service | Image / Model | License | Purpose |
| --- | --- | --- | --- |
| Graph + BM25 + Vector DB | `arangodb:3.11.14` | Apache 2.0 | Final Apache 2.0 Community release (avoids 3.12+ source-available terms) |
| Embeddings (TEI) | `BAAI/bge-large-en-v1.5` | MIT | 1024-dim English SSOT embeddings |
| Reranker (TEI) | `BAAI/bge-reranker-v2-m3` | Apache 2.0 | Cross-encoder reranking with rank-weighted confidence |
| LLM & Translation (vLLM) | `ibm-granite/granite-4.1-8b` | Apache 2.0 | Grounded synthesis + `sq`/`sr`/`en` translation |
| Identity Provider | `quay.io/keycloak/keycloak:26.1` | Apache 2.0 | OIDC PKCE (`gov-chat-frontend`) + JWKS validation |
| Telemetry Collector | `otel/opentelemetry-collector-contrib:0.120.0` | Apache 2.0 | W3C `traceparent` ingest across BFF and OPEA |
| Metrics & Traces | `victoriametrics` `v1.112.0` + `victoria-traces` `v0.2.0` | Apache 2.0 | Sovereign observability without bundling AGPL dashboards |

### Authentication and RBAC boundary

Upstream GENIE.AI `keycloak_token_validator.py` validates JWT signatures via Keycloak JWKS, `iss`, and `exp` while setting `verify_aud: False` and skipping `azp` so multiple municipal clients share one resource server. We preserve that exact resource-server behavior and add defense-in-depth checks at both the BFF (`packages/genie-bff/src/server.ts`) and Pristina domain endpoints (`projects/pristina/backend/app.py`):

- Unauthenticated requests to `/api/chat`, `/api/documents`, and `/api/domain/pristina/*` return HTTP 401 (`staff_only`).
- `city_scope` mismatches return HTTP 403.
- `POST /api/domain/pristina/flags/{flag_id}/disposition` enforces `mobility_planner` and returns HTTP 403 for `mobility_analyst`.
- `infra/keycloak/realm-cities-template.json` pre-defines `mobility_planner`, `mobility_analyst`, and `dataprep_admin` realm roles plus PKCE client settings for `http://localhost:5101/*`.

---

## 5. Planned upstream contributions (`PHASE2_DATA` / `PHASE4_PILOT`)

1. Submit the `sq` and `sr` entries in `language_registry.json` upstream to ITU's `genie-ai` repository under Apache 2.0.
2. Publish the generic `EntityGlossary` pre-translation token-protection module (`packages/genie-overlay/genie_overlay/entity_glossary.py`) as an optional GENIE.AI preprocessing hook for municipalities with multi-script toponyms and alphanumeric transit identifiers.

---

¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).
