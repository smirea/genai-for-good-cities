# SPDX-License-Identifier: Apache-2.0
"""Reusable FastAPI app factory exposing GENIE.AI OPEA endpoints + city domain router."""
from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from genie_overlay.auth import AuthenticatedActor, KeycloakTokenValidator
from genie_overlay.chatqna import ChatQnAOrchestrator, load_language_registry
from genie_overlay.dataprep import MalformedDocumentError, chunk_plain_text, extract_file_bytes
from genie_overlay.entity_glossary import EntityGlossary
from genie_overlay.label_contract import decode_search_start, encode_search_start
from genie_overlay.llm import LLMClient
from genie_overlay.protocol import (
    ChatCompletionRequest,
    IngestDocumentRequest,
    RequestContext,
    RetractFileRequest,
    RetrievalRequestArangoDB,
    RetrievedChunk,
    SourceDocument,
)
from genie_overlay.reranker import rerank_chunks
from genie_overlay.store import KnowledgeStore
from genie_overlay.tracing import TraceCollector


def create_genie_app(
    *,
    city_id: str,
    title: str,
    store: KnowledgeStore,
    glossary: EntityGlossary | None = None,
    domain_router: APIRouter | None = None,
    system_prompt: str | None = None,
    abstention_message: str | None = None,
    localized_abstention: dict[str, str] | None = None,
    post_processor: Callable[[str, list[SourceDocument]], str] | None = None,
    context_post_processor: Callable[
        [str, list[SourceDocument], RequestContext | None, dict[str, str]], str
    ]
    | None = None,
    post_translate_processor: Callable[[str, str, list[SourceDocument]], str] | None = None,
    post_translate_context_processor: Callable[
        [str, str, list[SourceDocument], RequestContext | None, dict[str, str]], str
    ]
    | None = None,
    extra_chunks_provider: Callable[[str, RequestContext | None, dict[str, str]], list[RetrievedChunk]] | None = None,
    masked_document_ids_provider: Callable[[], set[str]] | None = None,
    source_resolver: Callable[[str, str | None, dict[str, str]], dict[str, Any] | None] | None = None,
    allow_anonymous_chat: bool = False,
    allowed_chat_roles: set[str] | None = None,
    dataprep_write_roles: set[str] | None = None,
    reserved_labels: set[str] | None = None,
    required_read_labels: list[str] | None = None,
    required_graphs: list[str] | None = None,
    exclude_legacy: bool = False,
    dataprep_audit_hook: Callable[[AuthenticatedActor, str, dict[str, Any]], None] | None = None,
    allowed_languages: set[str] | None = None,
    auth_mode: str | None = None,
    llm_client: LLMClient | None = None,
    traces: TraceCollector | None = None,
) -> FastAPI:
    trace_collector = traces or TraceCollector()
    validator = KeycloakTokenValidator(auth_mode=auth_mode, city_id=city_id)
    write_roles = set(dataprep_write_roles) if dataprep_write_roles is not None else {"dataprep_admin"}
    blocked_labels = set(reserved_labels or set())
    enforced_labels = list(required_read_labels or [])
    enforced_graphs = list(required_graphs or [])

    orchestrator = ChatQnAOrchestrator(
        store,
        glossary=glossary,
        llm_client=llm_client,
        traces=trace_collector,
        system_prompt=system_prompt,
        abstention_message=abstention_message,
        localized_abstention=localized_abstention,
        post_processor=post_processor,
        context_post_processor=context_post_processor,
        post_translate_processor=post_translate_processor,
        post_translate_context_processor=post_translate_context_processor,
        extra_chunks_provider=extra_chunks_provider,
        masked_document_ids_provider=masked_document_ids_provider,
        allowed_languages=allowed_languages,
        required_labels=enforced_labels,
        required_graphs=enforced_graphs,
        exclude_legacy=exclude_legacy,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        validator.validate_startup()
        if os.getenv("GENIE_RUNTIME_MODE", "local").strip().lower() == "opea":
            store.health_check()
            bootstrap = getattr(store, "bootstrap_graphs", None)
            if callable(bootstrap):
                bootstrap(enforced_graphs or ["GRAPH"])
        yield

    app = FastAPI(title=title, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.city_id = city_id
    app.state.store = store
    app.state.validator = validator
    app.state.orchestrator = orchestrator
    app.state.traces = trace_collector

    def _auth(request: Request, *, allow_anon: bool = False, roles: set[str] | None = None) -> AuthenticatedActor:
        actor = validator.authenticate_request(request, allow_anonymous=allow_anon)
        if roles is not None:
            validator.require_roles(actor, roles)
        return actor

    def _enforce_search_start(raw_search_start: str) -> str:
        decoded = decode_search_start(raw_search_start)
        labels = list(decoded.labels)
        for req_lbl in enforced_labels:
            if req_lbl not in labels:
                labels.append(req_lbl)
        graphs = list(decoded.graphs)
        if enforced_graphs:
            if graphs:
                graphs = [g for g in graphs if g in enforced_graphs] or list(enforced_graphs)
            else:
                graphs = list(enforced_graphs)
        no_legacy = exclude_legacy or decoded.no_legacy
        sticky = list(decoded.sticky)
        if graphs:
            sticky = [g for g in sticky if g in graphs]
        if no_legacy:
            sticky = [g for g in sticky if g != "GRAPH"]
        return encode_search_start(
            base_mode=decoded.base_mode,
            labels=labels or None,
            graphs=graphs or None,
            no_legacy=no_legacy,
            sticky=sticky or None,
        )

    def _masked_ids() -> set[str]:
        if masked_document_ids_provider is None:
            return set()
        return set(masked_document_ids_provider())

    def _check_reserved_labels(category_labels: list[str], service_labels: list[str]) -> None:
        if not blocked_labels:
            return
        attempted = (set(category_labels) | set(service_labels)) & blocked_labels
        if attempted:
            raise HTTPException(
                status_code=403,
                detail=f"RESERVED_LABEL_FORBIDDEN: {sorted(attempted)} may only be assigned via the domain approval workflow.",
            )

    def _doc_visible(category_labels: list[str], graph_name: str) -> bool:
        if enforced_labels and not set(enforced_labels).issubset(set(category_labels)):
            return False
        if exclude_legacy and graph_name == "GRAPH":
            return False
        return not (enforced_graphs and graph_name not in enforced_graphs)

    @app.get("/health")
    def health() -> dict[str, Any]:
        store_backend = getattr(store, "backend_name", "sqlite-fts5")
        embedding_backend = getattr(store, "embedding_backend", "local-hash-256d")
        reranker_backend = "tei-cross-encoder" if orchestrator.tei_reranker.enabled else "local-overlap"
        if store_backend == "arangodb-3.11" and orchestrator.llm.vllm_endpoint:
            runtime_mode = "opea"
        elif orchestrator.llm.vllm_endpoint:
            runtime_mode = "vllm-openai"
        else:
            runtime_mode = "local-grounded"
        return {
            "status": "ok",
            "city_id": city_id,
            "service": "genieai-chatqna",
            "documents_indexed": len(store.list_documents()),
            "runtime_mode": runtime_mode,
            "store_backend": store_backend,
            "embedding_backend": embedding_backend,
            "reranker_backend": reranker_backend,
            "otlp_export_enabled": trace_collector.otlp_enabled,
        }

    @app.post("/v1/translate/markdown")
    def translate_markdown(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        text = str(payload.get("text") or "")
        src_lang = str(payload.get("source_language") or "en").lower().strip()
        tgt_lang = str(payload.get("target_language") or "en").lower().strip()
        permitted = orchestrator.allowed_languages | {"en"}
        if src_lang not in permitted:
            raise HTTPException(status_code=400, detail=f"UNSUPPORTED_LANGUAGE: '{src_lang}'")
        if tgt_lang not in permitted:
            raise HTTPException(status_code=400, detail=f"UNSUPPORTED_LANGUAGE: '{tgt_lang}'")
        protected = orchestrator.glossary.protect(text, preserve_surface=True)
        translated, status = orchestrator.llm.translate(
            protected.protected_text, source_lang=src_lang, target_lang=tgt_lang
        )
        restored = protected.restore(translated)
        return {
            "text": restored,
            "source_language": src_lang,
            "target_language": tgt_lang,
            "translation_status": status,
        }

    @app.get("/v1/languages")
    def get_languages() -> dict[str, Any]:
        reg = load_language_registry()
        return {
            "total_languages": len(reg["languages"]),
            "city_allowed_languages": sorted(orchestrator.allowed_languages),
            "registry": reg,
        }

    @app.get("/v1/traces")
    def get_traces(request: Request, trace_id: str | None = None, limit: int = 50) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        return {"spans": trace_collector.recent(trace_id=trace_id, limit=limit)}

    @app.post("/v1/chatqna")
    def chatqna(req: ChatCompletionRequest, request: Request) -> Any:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        req_headers = dict(request.headers.items())
        if req.stream:
            return StreamingResponse(
                orchestrator.stream_sse(
                    req,
                    trace_id=trace_id,
                    parent_span_id=parent_span_id,
                    request_headers=req_headers,
                ),
                media_type="text/event-stream",
                headers={"x-trace-id": trace_id},
            )
        result = orchestrator.run(
            req,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            request_headers=req_headers,
        )
        return JSONResponse(
            content=result.model_dump(exclude_none=True),
            headers={"x-trace-id": trace_id},
        )

    @app.post("/v1/retrieval")
    def retrieval(req: RetrievalRequestArangoDB, request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        enforced_ss = _enforce_search_start(req.search_start)
        masked = _masked_ids()
        with trace_collector.span("genieai-retriever", "retriever.hybrid_search", trace_id, parent_span_id):
            chunks = store.hybrid_search(
                req.text,
                search_start=enforced_ss,
                k=req.k + min(len(masked), 200),
                score_threshold=req.score_threshold,
                enable_traversal=req.enable_traversal,
                traversal_max_returned=req.traversal_max_returned,
            )
            if masked:
                chunks = [c for c in chunks if c.document_id not in masked]
            primary = [c for c in chunks if not (c.metadata.get("graph_traversed") or c.metadata.get("via_traversal"))]
            traversed = [c for c in chunks if c.metadata.get("graph_traversed") or c.metadata.get("via_traversal")]
            chunks = primary[: req.k] + traversed[: req.traversal_max_returned]
        return {"trace_id": trace_id, "chunks": [c.model_dump() for c in chunks]}

    @app.post("/v1/reranking")
    def reranking(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        query = str(payload.get("query", ""))
        top_n = int(payload.get("top_n", 3))
        strategy = str(payload.get("reranking_strategy", "slice"))
        raw_ss = str(payload.get("search_start", "chunk"))
        enforced_ss = _enforce_search_start(raw_ss)
        masked = _masked_ids()
        k_base = max(10, top_n * 3)
        chunks = store.hybrid_search(query, search_start=enforced_ss, k=k_base + min(len(masked), 200))
        if masked:
            chunks = [c for c in chunks if c.document_id not in masked]
        chunks = chunks[:k_base]
        res = rerank_chunks(query, chunks, strategy=strategy, top_n=top_n, tei_reranker=orchestrator.tei_reranker)
        return {
            "strategy_used": res.strategy_used,
            "retrieval_confidence_score": res.retrieval_confidence_score,
            "is_grounded": res.is_grounded,
            "selected": [c.model_dump() for c in res.selected],
        }

    @app.post("/v1/dataprep/ingest_document")
    def ingest_document(req: IngestDocumentRequest, request: Request) -> dict[str, Any]:
        actor = _auth(request, allow_anon=False, roles=write_roles)
        _check_reserved_labels(req.categoryLabels, req.serviceLabels)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        with trace_collector.span(
            "genieai-dataprep",
            "dataprep.ingest",
            trace_id,
            parent_span_id,
            {"dataprep.file_id": req.document_id},
        ):
            en_text = req.english_projection or req.content
            en_units = chunk_plain_text(en_text, locator_prefix=req.locator_prefix)
            orig_units = chunk_plain_text(req.content, locator_prefix=req.locator_prefix)
            paired = []
            for idx, eu in enumerate(en_units):
                orig = orig_units[idx].text if idx < len(orig_units) else req.content
                paired.append((eu.locator, eu.text, orig, {**req.metadata, **eu.metadata}))
            url = req.url or f"/v1/documents/{req.document_id}/source"
            entry = store.ingest_chunks(
                document_id=req.document_id,
                document_name=req.document_name,
                url=url,
                graph_name=req.graph_name,
                language=req.language,
                category_labels=req.categoryLabels,
                service_labels=req.serviceLabels,
                units=paired,
                entities=req.entities,
            )
            if dataprep_audit_hook is not None:
                dataprep_audit_hook(
                    actor,
                    "dataprep_ingest_document",
                    {
                        "document_id": req.document_id,
                        "document_name": req.document_name,
                        "graph_name": req.graph_name,
                        "category_labels": req.categoryLabels,
                        "chunk_count": entry.chunk_count,
                    },
                )
        return {"trace_id": trace_id, "ingestion_log": entry.model_dump()}

    @app.post("/v1/dataprep/ingest_file")
    async def ingest_file(
        request: Request,
        file: UploadFile = File(...),
        document_id: str = Form(...),
        graph_name: str = Form("GRAPH"),
        language: str = Form("en"),
        category_labels: str = Form(""),
    ) -> dict[str, Any]:
        actor = _auth(request, allow_anon=False, roles=write_roles)
        cats = [c.strip() for c in category_labels.split(",") if c.strip()]
        _check_reserved_labels(cats, [])
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        data = await file.read()
        with trace_collector.span(
            "genieai-dataprep",
            "dataprep.ingest",
            trace_id,
            parent_span_id,
            {"dataprep.file_id": document_id, "dataprep.file_size_bytes": len(data)},
        ):
            try:
                units = extract_file_bytes(file.filename or "upload.txt", data)
            except MalformedDocumentError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            paired = [(u.locator, u.text, u.text, u.metadata) for u in units]
            entry = store.ingest_chunks(
                document_id=document_id,
                document_name=file.filename or document_id,
                url=f"/v1/documents/{document_id}/source",
                graph_name=graph_name,
                language=language,
                category_labels=cats,
                service_labels=[],
                units=paired,
            )
            if dataprep_audit_hook is not None:
                dataprep_audit_hook(
                    actor,
                    "dataprep_ingest_file",
                    {
                        "document_id": document_id,
                        "filename": file.filename,
                        "graph_name": graph_name,
                        "category_labels": cats,
                        "chunk_count": entry.chunk_count,
                    },
                )
        return {"trace_id": trace_id, "ingestion_log": entry.model_dump()}

    @app.post("/v1/dataprep/retract_file")
    def retract_file(req: RetractFileRequest, request: Request) -> dict[str, Any]:
        actor = _auth(request, allow_anon=False, roles=write_roles)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        with trace_collector.span(
            "genieai-dataprep",
            "dataprep.retract",
            trace_id,
            parent_span_id,
            {"dataprep.file_id": req.file_id},
        ):
            entry = store.retract_document(req.file_id)
            if dataprep_audit_hook is not None:
                dataprep_audit_hook(
                    actor,
                    "dataprep_retract_file",
                    {"file_id": req.file_id, "chunk_count": entry.chunk_count},
                )
        return {"trace_id": trace_id, "ingestion_log": entry.model_dump()}

    @app.get("/v1/dataprep/documents")
    def list_documents(request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        masked = _masked_ids()
        docs = [
            d
            for d in store.list_documents()
            if str(d.get("document_id", "")) not in masked
            and _doc_visible(list(d.get("categoryLabels", [])), str(d.get("graph_name", "GRAPH")))
        ]
        return {"documents": docs}

    @app.get("/v1/documents/{document_id}/source")
    def get_document_source(document_id: str, request: Request, locator: str | None = None) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        if document_id in _masked_ids():
            raise HTTPException(status_code=404, detail="DOCUMENT_NOT_FOUND")
        chunks = store.get_document_chunks(document_id)
        if not chunks:
            if source_resolver is not None:
                resolved = source_resolver(document_id, locator, {k.lower(): v for k, v in request.headers.items()})
                if resolved is not None:
                    return resolved
            raise HTTPException(status_code=404, detail="DOCUMENT_NOT_FOUND")
        doc_cats = list(chunks[0].get("categoryLabels", []))
        doc_graph = str(chunks[0].get("graph_name", "GRAPH"))
        if not _doc_visible(doc_cats, doc_graph):
            raise HTTPException(status_code=404, detail="DOCUMENT_NOT_FOUND")
        if locator:
            matched = [c for c in chunks if c["locator"] == locator]
            if matched:
                chunks = matched
        return {
            "document_id": document_id,
            "document_name": chunks[0]["document_name"],
            "graph_name": doc_graph,
            "original_language": chunks[0].get("original_language") or chunks[0].get("language") or "en",
            "chunks": chunks,
        }

    if domain_router is not None:
        app.include_router(domain_router, prefix=f"/api/domain/{city_id}")

    return app
