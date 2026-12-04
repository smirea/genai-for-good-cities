# SPDX-License-Identifier: Apache-2.0
"""Reusable FastAPI app factory exposing GENIE.AI OPEA endpoints + city domain router."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from genie_overlay.auth import AuthenticatedActor, KeycloakTokenValidator
from genie_overlay.chatqna import ChatQnAOrchestrator, load_language_registry
from genie_overlay.dataprep import chunk_plain_text, extract_file_bytes
from genie_overlay.entity_glossary import EntityGlossary
from genie_overlay.llm import LLMClient
from genie_overlay.protocol import (
    ChatCompletionRequest,
    IngestDocumentRequest,
    RetractFileRequest,
    RetrievalRequestArangoDB,
    SourceDocument,
)
from genie_overlay.reranker import rerank_chunks
from genie_overlay.store import SQLiteHybridStore
from genie_overlay.tracing import TraceCollector


def create_genie_app(
    *,
    city_id: str,
    title: str,
    store: SQLiteHybridStore,
    glossary: EntityGlossary | None = None,
    domain_router: APIRouter | None = None,
    system_prompt: str | None = None,
    abstention_message: str | None = None,
    post_processor: Callable[[str, list[SourceDocument]], str] | None = None,
    post_translate_processor: Callable[[str, str, list[SourceDocument]], str] | None = None,
    allow_anonymous_chat: bool = False,
    allowed_chat_roles: set[str] | None = None,
    allowed_languages: set[str] | None = None,
    auth_mode: str | None = None,
    llm_client: LLMClient | None = None,
    traces: TraceCollector | None = None,
) -> FastAPI:
    trace_collector = traces or TraceCollector()
    validator = KeycloakTokenValidator(auth_mode=auth_mode, city_id=city_id)
    orchestrator = ChatQnAOrchestrator(
        store,
        glossary=glossary,
        llm_client=llm_client,
        traces=trace_collector,
        system_prompt=system_prompt,
        abstention_message=abstention_message,
        post_processor=post_processor,
        post_translate_processor=post_translate_processor,
        allowed_languages=allowed_languages,
    )

    app = FastAPI(title=title, version="0.1.0")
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
        if roles:
            validator.require_roles(actor, roles)
        return actor

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "city_id": city_id,
            "service": "genieai-chatqna",
            "documents_indexed": len(store.list_documents()),
            "runtime_mode": "vllm-openai" if orchestrator.llm.vllm_endpoint else "local-grounded",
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
    def get_traces(trace_id: str | None = None, limit: int = 50) -> dict[str, Any]:
        return {"spans": trace_collector.recent(trace_id=trace_id, limit=limit)}

    @app.post("/v1/chatqna")
    def chatqna(req: ChatCompletionRequest, request: Request) -> Any:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        if req.stream:
            return StreamingResponse(
                orchestrator.stream_sse(req, trace_id=trace_id, parent_span_id=parent_span_id),
                media_type="text/event-stream",
                headers={"x-trace-id": trace_id},
            )
        result = orchestrator.run(req, trace_id=trace_id, parent_span_id=parent_span_id)
        return JSONResponse(
            content=result.model_dump(exclude_none=True),
            headers={"x-trace-id": trace_id},
        )

    @app.post("/v1/retrieval")
    def retrieval(req: RetrievalRequestArangoDB, request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        with trace_collector.span("genieai-retriever", "retriever.hybrid_search", trace_id, parent_span_id):
            chunks = store.hybrid_search(
                req.text,
                search_start=req.search_start,
                k=req.k,
                score_threshold=req.score_threshold,
                enable_traversal=req.enable_traversal,
                traversal_max_returned=req.traversal_max_returned,
            )
        return {"trace_id": trace_id, "chunks": [c.model_dump() for c in chunks]}

    @app.post("/v1/reranking")
    def reranking(payload: dict[str, Any], request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        query = str(payload.get("query", ""))
        top_n = int(payload.get("top_n", 3))
        strategy = str(payload.get("reranking_strategy", "slice"))
        chunks = store.hybrid_search(query, k=max(10, top_n * 3))
        res = rerank_chunks(query, chunks, strategy=strategy, top_n=top_n)
        return {
            "strategy_used": res.strategy_used,
            "retrieval_confidence_score": res.retrieval_confidence_score,
            "is_grounded": res.is_grounded,
            "selected": [c.model_dump() for c in res.selected],
        }

    @app.post("/v1/dataprep/ingest_document")
    def ingest_document(req: IngestDocumentRequest, request: Request) -> dict[str, Any]:
        _auth(request)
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
        _auth(request)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        data = await file.read()
        with trace_collector.span(
            "genieai-dataprep",
            "dataprep.ingest",
            trace_id,
            parent_span_id,
            {"dataprep.file_id": document_id, "dataprep.file_size_bytes": len(data)},
        ):
            units = extract_file_bytes(file.filename or "upload.txt", data)
            paired = [(u.locator, u.text, u.text, u.metadata) for u in units]
            cats = [c.strip() for c in category_labels.split(",") if c.strip()]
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
        return {"trace_id": trace_id, "ingestion_log": entry.model_dump()}

    @app.post("/v1/dataprep/retract_file")
    def retract_file(req: RetractFileRequest, request: Request) -> dict[str, Any]:
        _auth(request)
        trace_id, parent_span_id = trace_collector.parse_traceparent(request.headers.get("traceparent"))
        with trace_collector.span(
            "genieai-dataprep",
            "dataprep.retract",
            trace_id,
            parent_span_id,
            {"dataprep.file_id": req.file_id},
        ):
            entry = store.retract_document(req.file_id)
        return {"trace_id": trace_id, "ingestion_log": entry.model_dump()}

    @app.get("/v1/dataprep/documents")
    def list_documents(request: Request) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        return {"documents": store.list_documents()}

    @app.get("/v1/documents/{document_id}/source")
    def get_document_source(document_id: str, request: Request, locator: str | None = None) -> dict[str, Any]:
        _auth(request, allow_anon=allow_anonymous_chat, roles=allowed_chat_roles)
        chunks = store.get_document_chunks(document_id)
        if not chunks:
            raise HTTPException(status_code=404, detail="DOCUMENT_NOT_FOUND")
        if locator:
            matched = [c for c in chunks if c["locator"] == locator]
            if matched:
                chunks = matched
        return {
            "document_id": document_id,
            "document_name": chunks[0]["document_name"],
            "graph_name": chunks[0]["graph_name"],
            "original_language": chunks[0]["original_language"],
            "chunks": chunks,
        }

    if domain_router is not None:
        app.include_router(domain_router, prefix=f"/api/domain/{city_id}")

    return app
