# GENIE.AI Integration Architecture: Skopje

**Pinned upstream ITU/UNICC GENIE.AI commit:** `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`gitlab.com/international-telecommunications-union/genie-ai`, Apache 2.0)
**Deployment model:** Non-forking overlay (`packages/genie-overlay` + `packages/genie-bff` + `infra/genie-ai/docker-compose.override.yaml` + `projects/skopje/`)

## 1. Upstream gap fixed: `language_registry.json` patch (`PROVEN`)

Inspecting upstream GENIE.AI revealed that its 41-language registry (`components/gov-chat-backend/services/translation/language-maps/language-registry.json`) omits both Macedonian (`mk`) and Albanian (`sq`), as well as Serbian (`sr`) and Ukrainian (`uk`).

Our shared overlay ships the patched 45-language registry at `packages/genie-overlay/genie_overlay/data/language_registry.json` (mounted read-only into the OPEA container at `/etc/genie-ai/language-registry.json` in `infra/genie-ai/docker-compose.override.yaml`):

| Code | Language | Script | `vllm-apache` target | `nllb-200` code | `gemma-3` / `translategemma` code |
| --- | --- | --- | --- | --- | --- |
| `mk` | Macedonian | `Cyrl` | `Macedonian` | `mkd_Cyrl` | `mk` |
| `sq` | Albanian | `Latn` | `Albanian` | `als_Latn` | `sq` |

This additive JSON patch is ready to submit back upstream to ITU GENIE.AI under Apache 2.0.

## 2. OPEA ChatQnA DAG and Skopje domain sidecar (`PROVEN`)

Plain-language staff questions flow through the standard GENIE.AI OPEA pipeline, while structured permit extraction, parcel matching, review approvals, spatial radius queries, and GeoJSON exports run through typed FastAPI endpoints mounted on `/api/domain/skopje/*`:

```text
Vue 3 Staff Portal (port 5103, mk/sq/en)
        |
        v  (Bearer JWT + W3C traceparent)
Shared Bun BFF (port 3103, city.manifest.json: access_mode=staff_only)
  - Validates Keycloak OIDC JWKS (prod) or HS256 dev token (local)
  - Rejects unsupported locales (400)
  - Injects OKF carrier:
      authorized_graph_names = ["OKF_skopje_v1"]
      exclude_legacy = true
      categoryLabels += ["review_status_approved"]
        |
        +---> POST /v1/chatqna (OPEA ChatQnA Orchestrator, port 8103)
        |       1. EntityGlossary.protect(): folds mk-Cyrl / mk-Latn / sq aliases
        |          (10 municipalities, KP/KO codes, DUP/GUP, Tilia spp./Platanus spp.)
        |       2. Query translation -> English SSOT (preserving __ENT_* / __CODE_* tokens)
        |       3. Hybrid Retriever (ArangoDB 3.11 BM25 text_en + dense vector + RRF;
        |          SQLite FTS5 + dense + graph locally with filter_strategy="AND")
        |       4. Cross-Encoder Reranker (BAAI/bge-reranker-v2-m3, rank-weighted confidence)
        |       5. Grounded Generation (ibm-granite/granite-4.1-8b on vLLM; local-grounded offline)
        |          with strict abstention when retrieval is ungrounded
        |       6. Entity-protected output translation back to mk / sq / en
        |       7. SSE stream emitting metadata.source_documents + trace_id + [DONE]
        |
        +---> /api/domain/skopje/* (Typed Green Cadastre Engine)
                - POST /documents/extract      (pypdf, pdfplumber, python-docx, openpyxl, ezdxf, OCR hook)
                - POST /extractions/{id}/match (dynamic pyproj CRS + (KO, KP) collision detection)
                - GET  /proposals[/{id}]       (review queue + redacted source snippets + diffs)
                - POST /proposals/{id}/decision (403 RBAC / 422 blockers / 409 version -> atomic commit)
                    `-> on 200 approve: updates Cadastre (executed facts only),
                        writes planned plantings to Obligations Register,
                        ingests redacted reviewed permit into OKF_skopje_v1
                        with categoryLabels=["review_status_approved"]
                - GET  /obligations & POST /obligations/{id}/status
                - GET  /spatial/near?lon&lat&r (Haversine metric lookup -> feeds approved doc IDs to chat)
                - GET  /cadastre/export.geojson (deterministic RFC 7946 FeatureCollection)
                - GET  /analytics/cumulative-impact (10-municipality UHI + biotope summary)
```

## 3. Protocol and label contract precision (`PROVEN`)

1. **Exact wire schema:** `metadata.source_documents` emits flat `{ document_id, document_name, url, categoryLabels, serviceLabels, score, locator }` records matching upstream GENIE.AI (`packages/genie-overlay/genie_overlay/protocol.py`), with `context_text` omitted unless `include_contexts: true` is requested.
2. **OKF `search_start` carrier:** The BFF and OPEA orchestrator encode graph isolation and mandatory review labels into OPEA's `search_start` string (`chunk::labels:review_status_approved::graphs:OKF_skopje_v1::no_legacy:true`).
3. **`AND` label semantics:** `projects/skopje/backend/app.py` initializes `SQLiteHybridStore(..., filter_strategy="AND")` and enforces `review_status_approved` on direct `/v1/chatqna` calls as defense-in-depth. Passing an extra category filter such as `cadastre_draft` can never OR-bypass `review_status_approved`.
4. **English SSOT + bilingual display:** Every seeded corpus document and every approved permit stores an English SSOT projection alongside original Macedonian or Albanian text. Clicking any citation chip in `GenieChatPanel.vue` calls `GET /api/documents/{id}/source` and shows both English SSOT and original-language text side by side.

## 4. OSI-permissive production profile (`PROVEN` config, `PHASE2_DATA` GPU boot)

`infra/genie-ai/docker-compose.override.yaml` layers over upstream GENIE.AI Docker Compose to resolve every third-party license risk under Challenge Official Rules Section 9:

| Layer | Upstream GENIE.AI default | Skopje permissive override | License |
| --- | --- | --- | --- |
| Knowledge & vector store | ArangoDB 3.12+ (source-available) | `arangodb:3.11.14` (prod) / SQLite FTS5 (local) | Apache 2.0 / Public Domain |
| Inference & translation LLM | `ibm-granite/granite-4.1-8b` + Gemma 3 / NLLB-200 | `ibm-granite/granite-4.1-8b` via `vllm/vllm-openai:v0.7.3` for both chat and translation | Apache 2.0 |
| Embeddings | `BAAI/bge-large-en-v1.5` via TEI | Unchanged (`ghcr.io/huggingface/text-embeddings-inference:cpu-1.6`) | MIT / Apache 2.0 |
| Reranker | `BAAI/bge-reranker-v2-m3` via TEI | Unchanged | Apache 2.0 |
| Authentication | Keycloak OIDC (`verify_aud: False`, no `azp`) | `quay.io/keycloak/keycloak:26.1` + BFF `city_scope` & `approver_roles` checks (`infra/keycloak/realm-cities-template.json`) | Apache 2.0 |
| Observability | VictoriaMetrics + VictoriaTraces + Grafana (AGPL) | `otel-collector-contrib` + `victoriametrics` + `victoriatraces` (Grafana external/optional only) | Apache 2.0 |
| Document & GIS parsers | `pypdf` | `pypdf` (BSD-3), `pdfplumber` (MIT), `python-docx` (MIT), `openpyxl` (MIT), `ezdxf` (MIT), `pyproj` (MIT), pure-Python `genie_overlay.geo` (zero LGPL `shapely`) | Permissive OSI |

**Verification honesty note:** Local zero-GPU execution (`GENIE_RUNTIME_MODE=local`) implements the exact OPEA REST/SSE wire contracts, JWT auth, label carrier, and W3C `traceparent` spans and is verified end-to-end on a local developer workstation (`PROVEN`). Full GPU vLLM + ArangoDB 3.11 container orchestration requires a Linux GPU host and was not booted locally (`PHASE2_DATA` / Phase 3 target).

## 5. Authentication, RBAC, and telemetry (`PROVEN`)

- **Keycloak realm roles (`infra/keycloak/realm-cities-template.json`):** `cadastre_reviewer`, `cadastre_approver`, `gis_planner`, and `dataprep_admin` (for ingestion service accounts).
- **Defense-in-depth enforcement:** Upstream `keycloak_token_validator.py` sets `verify_aud: False` and skips `azp` so web and service clients share one resource server. Our BFF and FastAPI overlay enforce `city_scope == "skopje"`, reject unauthenticated access with HTTP 401 (`staff_only`), and enforce `manifest.approver_roles` on Cadastre commits and obligation field verifications.
- **OpenTelemetry tracing:** The BFF generates or propagates W3C `traceparent` headers across every request; `TraceCollector` records `chatqna.orchestrate`, `retriever.hybrid_search`, `reranker.rerank`, and `dataprep.ingest` spans queryable at `/api/traces` and exportable to `otel-collector-contrib` -> `victoriatraces` in Docker Compose.
