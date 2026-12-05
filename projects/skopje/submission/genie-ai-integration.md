# GENIE.AI Integration Architecture: Skopje

**Pinned upstream ITU/UNICC GENIE.AI commit:** `0908ca9cba375af3abb3bc7c796a6dbad463bf92` (`gitlab.com/international-telecommunications-union/genie-ai`, Apache 2.0)
**Deployment model:** Wire-compatible standalone/overlay profile (`packages/genie-overlay` + `packages/genie-bff` + `packages/genie-ui` + `projects/skopje/`) paired with a verified upstream language-registry patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`) and verified upstream Compose override (`infra/genie-ai/docker-compose.override.yaml`).

## 1. Upstream gap fixed: `language_registry.json` patch (`PROVEN`)

Inspecting upstream GENIE.AI revealed that its 41-language registry (`components/gov-chat-backend/services/translation/language-maps/language-registry.json`) omits both Macedonian (`mk`) and Albanian (`sq`), as well as Serbian (`sr`) and Ukrainian (`uk`).

Our repository ships both the unified upstream patch (`infra/genie-ai/patches/0001-add-sq-sr-uk-mk-language-registry.patch`, verified clean against pinned commit `0908ca9c` with `git apply --check`) and the 45-language runtime registry at `packages/genie-overlay/genie_overlay/data/language_registry.json` (mounted read-only into the OPEA container via `GENIE_LANGUAGE_REGISTRY_PATH` in `infra/genie-ai/docker-compose.override.yaml`):

| Code | Language | Script | `vllm-apache` target | `nllb-200` code | `gemma-3` / `translategemma` code |
| --- | --- | --- | --- | --- | --- |
| `mk` | Macedonian | `Cyrl` | `Macedonian` | `mkd_Cyrl` | `mk` |
| `sq` | Albanian | `Latn` | `Albanian` | `als_Latn` | `sq` |

This additive patch is ready to submit back upstream to ITU GENIE.AI under Apache 2.0.

## 2. OPEA ChatQnA DAG and Skopje domain sidecar (`PROVEN`)

![Skopje Sovereign GENIE.AI + OPEA Architecture](assets/architecture-genie-dag.svg)

Plain-language staff questions flow through the wire-compatible GENIE.AI OPEA pipeline, while structured permit extraction, parcel matching, review approvals, transactional chat-index outbox reconciliation, `EPSG:32634` spatial radius queries, and 3 QGIS GeoJSON exports run through typed FastAPI endpoints mounted on `/api/domain/skopje/*`:

```text
Vue 3 Staff Portal (port 5103, mk/sq/en)
        |
        v  (Bearer JWT + W3C traceparent)
Shared Bun BFF (port 3103, city.manifest.json: access_mode=staff_only)
  - Fails closed if GENIE_AUTH_MODE is unset; enforces city_scope == "skopje"
  - Validates Keycloak 26.8.2 OIDC JWKS (prod) or HS256 dev token (local)
  - Rejects unsupported locales (400) on /api/chat and /api/translate/markdown
  - Injects OKF carrier:
      authorized_graph_names = ["OKF_skopje_v1"]
      exclude_legacy = true
      categoryLabels += ["review_status_approved"]
        |
        +---> POST /v1/chatqna (OPEA ChatQnA Orchestrator, port 8103)
        |       1. EntityGlossary.protect(): folds mk-Cyrl / mk-Latn / sq aliases
        |          (10 municipalities, KP/KO codes, DUP/GUP, Tilia spp./Tilia cordata/Platanus orientalis)
        |       2. Query translation -> English SSOT (preserving __ENT_* / __CODE_* tokens)
        |       3. Hybrid Retriever (ArangoDB 3.11.14 BM25 text_en + bounded cosine scan
        |          over TEI embeddings + 1-hop EDGES traversal + RRF; SQLite FTS5 + dense
        |          + graph locally with filter_strategy="AND" + masked_document_ids_provider)
        |       4. Reranker (live TEI BAAI/bge-reranker-v2-m3 when configured;
        |          rank-decay retrieval quality band high>=0.72 / moderate>=0.45)
        |       5. Grounded Generation (ibm-granite/granite-4.1-8b on vLLM; local-grounded offline)
        |          with strict abstention when retrieval is ungrounded
        |       6. Entity-protected output translation back to mk / sq / en
        |       7. SSE stream emitting metadata.source_documents + trace_id + [DONE]
        |
        +---> /api/domain/skopje/* (Typed Green Cadastre Engine)
                - POST /documents/extract      (pypdf, pdfplumber, pypdfium2+Tesseract OCR, docx, xlsx, ezdxf, fail-closed PII redaction)
                - POST /extractions/{id}/match (dynamic pyproj CRS + Roman KO normalization + (KO, KP) collision detection)
                - GET  /proposals[/{id}]       (review queue + redacted source snippets + diffs + chat_index_status)
                - POST /proposals/{id}/decision (403 RBAC / 422 blockers / 409 version -> atomic commit)
                    `-> on 200 approve: updates Cadastre (executed facts only),
                        writes planned plantings to Obligations Register,
                        enqueues transactional skopje_index_outbox op into OKF_skopje_v1
                        with categoryLabels=["review_status_approved"]
                - POST /admin/reconcile-outbox (reconciles pending_retry index/retract ops)
                - GET  /obligations & POST /obligations/{id}/status (partial-overdue tracking)
                - GET  /spatial/near?lon&lat&r (EPSG:32634 polygon-edge lookup with hole rings)
                - GET  /cadastre/export.geojson, /obligations/export.geojson, /analytics/priority-greening.geojson
                - GET  /analytics/cumulative-impact (10-municipality UHI + biotope summary)
```

## 3. Protocol and label contract precision (`PROVEN`)

1. **Exact wire schema:** `metadata.source_documents` emits flat `{ document_id, document_name, url, categoryLabels, serviceLabels, score, locator }` records matching upstream GENIE.AI (`packages/genie-overlay/genie_overlay/protocol.py`), with `context_text` omitted unless `include_contexts: true` is requested.
2. **OKF `search_start` carrier:** The BFF and OPEA orchestrator encode graph isolation and mandatory review labels into OPEA's `search_start` string (`chunk::labels:review_status_approved::graphs:OKF_skopje_v1::no_legacy:true`).
3. **`AND` label semantics & transactional outbox masking:** `projects/skopje/backend/app.py` initializes `SQLiteHybridStore(..., filter_strategy="AND")`, enforces `review_status_approved` on direct `/v1/chatqna` calls, and wires `masked_document_ids_provider` to `skopje_index_outbox` so rejected/reverted records stay masked from chat even if an index retraction fails transiently.
4. **English SSOT + bilingual display:** Every seeded corpus document and every approved permit stores an English SSOT projection alongside original Macedonian or Albanian text. Clicking any citation chip in `GenieChatPanel.vue` calls `GET /api/documents/{id}/source` and shows both English SSOT and original-language text side by side. Note that the "Ask GENIE.AI About This Site" button sends a site-scoped natural-language prompt referencing nearby permits and coordinates through `/api/chat` (governed by `review_status_approved` and `OKF_skopje_v1`).

## 4. OSI-permissive production profile (`PROVEN` Compose layering; Phase 3 / `PHASE4_PILOT` live GPU boot)

`infra/genie-ai/docker-compose.override.yaml` matches upstream's exact service names (`arango-vector-db`, `tei`, `tei_reranker`, `vllm`, `keycloak`, `otel-collector`, `victoriametrics`, `victoriatraces`), attaches city services to `genieai_network`, and was verified cleanly with `docker compose -f <upstream>/docker-compose.yaml -f infra/genie-ai/docker-compose.override.yaml config --images` (`PROVEN`):

| Layer | Upstream GENIE.AI default (`0908ca9c`) | Skopje permissive override | License |
| --- | --- | --- | --- |
| Knowledge & vector store (`arango-vector-db`) | `arangodb:3.12.14` (source-available) | `arangodb:3.11.14` (prod) / SQLite FTS5 (local). Because 3.11 lacks native vector indexes, `ArangoHybridStore` runs bounded cosine scan (5,000-chunk scan cap) over TEI embeddings + `text_en` BM25 + 1-hop `{safe}_EDGES` traversal. | Apache 2.0 / Public Domain |
| Inference & translation LLM (`vllm`, `--profile gpu`) | `vllm/vllm-openai:v0.29.0` (`ibm-granite/granite-4.1-8b`) + Gemma 3 / NLLB-200 | `vllm/vllm-openai:v0.29.0` serving `ibm-granite/granite-4.1-8b` for both chat and translation | Apache 2.0 |
| Embeddings (`tei`) | `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9.3` (`BAAI/bge-large-en-v1.5`) | Unchanged | Apache 2.0 / MIT |
| Reranker (`tei_reranker`) | `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9.3` (`BAAI/bge-reranker-v2-m3`) | Unchanged | Apache 2.0 |
| Authentication (`keycloak`) | `quay.io/keycloak/keycloak:26.8.2` (`verify_aud: False`, no `azp`) | Same image + `realm-cities-template.json` adding `city_scope` claim mapper & `approver_roles` checks | Apache 2.0 |
| Observability | `otel/opentelemetry-collector-contrib:0.152.0`, `victoriametrics/victoria-metrics:v1.138.0`, `victoriametrics/victoria-traces:v0.9.2` + Grafana (AGPL) | Same Apache 2.0 OTel + VictoriaMetrics + VictoriaTraces images (Grafana omitted from core bundle) | Apache 2.0 |
| Document, OCR & GIS parsers | `pypdf` | `pypdf` (BSD-3), `pdfplumber` (MIT), `pypdfium2` (Apache-2.0/BSD-3), optional Tesseract (Apache-2.0), `python-docx` (MIT), `openpyxl` (MIT), `ezdxf` (MIT), `pyproj` (MIT), pure-Python `genie_overlay.geo` (zero LGPL `shapely`) | Permissive OSI |

**Verification honesty note:** Local zero-GPU execution (`GENIE_RUNTIME_MODE=local`), upstream 45-language patch application (`git apply --check`), and Compose override rendering (`docker compose config`) are verified (`PROVEN`). Full GPU vLLM + ArangoDB `3.11.14` + Keycloak `26.8.2` container cluster boot requires a Linux GPU host and has NOT been executed locally (planned for Phase 3 and `PHASE4_PILOT`). Persistent domain state mounts `city_domain_data:/var/lib/genie-cities` via `GENIE_DOMAIN_DB_PATH`.

## 5. Authentication, RBAC, and telemetry (`PROVEN`)

- **Keycloak realm roles (`infra/keycloak/realm-cities-template.json`):** `cadastre_reviewer`, `cadastre_approver`, `gis_planner`, and `dataprep_admin` (for ingestion service accounts), with `city_scope` mapped into JWT access tokens.
- **Defense-in-depth enforcement:** Upstream `keycloak_token_validator.py` sets `verify_aud: False` and skips `azp` so web and service clients share one resource server. Our BFF and FastAPI overlay enforce `city_scope == "skopje"`, reject unauthenticated access with HTTP 401 (`staff_only`), and enforce `manifest.approver_roles` on Cadastre commits and obligation field verifications.
- **OpenTelemetry tracing:** The BFF generates or propagates W3C `traceparent` headers across every request; `TraceCollector` records `chatqna.orchestrate`, `retriever.hybrid_search`, `reranker.rerank`, and `dataprep.ingest` spans queryable at `/api/traces` and exportable to `otel-collector-contrib` -> `victoriatraces` in Docker Compose.
