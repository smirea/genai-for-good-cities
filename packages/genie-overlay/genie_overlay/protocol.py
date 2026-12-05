# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, NonNegativeFloat, PositiveInt


class ServiceType(StrEnum):
    EMBEDDING = "EMBEDDING"
    RETRIEVER = "RETRIEVER"
    RERANK = "RERANK"
    LLM = "LLM"
    DATAPREP = "DATAPREP"
    TRANSLATOR = "TRANSLATOR"


class RequestContext(BaseModel):
    categoryLabel: str | None = None
    categoryLabels: list[str] | None = None
    serviceLabels: list[str] | None = None
    language: str | None = None
    authorized_graph_names: list[str] | None = None
    mode: str | None = None
    exclude_legacy: bool | None = None
    sticky_graph_names: list[str] | None = None
    profile_id: str | None = None


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatCompletionRequest(BaseModel):
    messages: str | list[ChatMessage]
    model: str | None = None
    max_tokens: PositiveInt | None = None
    temperature: NonNegativeFloat | None = 0.01
    stream: bool = False
    user: str | None = None
    context: RequestContext | None = None
    language: str = "auto"
    include_contexts: bool = False

    # GENIE.AI top-level per-request overrides (no wrapper block)
    top_n: PositiveInt | None = None
    reranking_strategy: Literal["slice", "threshold", "slice_threshold", "knee_threshold", "adaptive"] | None = None
    reranking_threshold: float | None = None
    traversal_max_depth: int | None = None
    traversal_max_returned: int | None = None
    traversal_score_threshold: float | None = None
    distance_threshold: float | None = None
    lambda_mult: float | None = None
    score_threshold: float | None = None


class SourceDocument(BaseModel):
    """Exact GENIE.AI wire shape for metadata.source_documents.

    `context_text` is populated only when ChatCompletionRequest.include_contexts is True
    (upstream Story 8-6 benchmark opt-in).
    """

    document_id: str
    document_name: str
    url: str
    categoryLabels: list[str] = Field(default_factory=list)
    serviceLabels: list[str] = Field(default_factory=list)
    score: float
    locator: str | None = None
    context_text: str | None = None


class EntityResolutionInfo(BaseModel):
    matched_entities: list[dict[str, Any]] = Field(default_factory=list)
    ambiguous_aliases: list[dict[str, Any]] = Field(default_factory=list)


class ChatResponseMetadata(BaseModel):
    retrieval_confidence_score: float
    confidence_score: float
    retrieval_quality_band: Literal["high", "moderate", "low", "none"] | None = None
    is_grounded: bool
    query_translation_status: Literal[
        "translated",
        "passthrough_english",
        "passthrough_unknown_language",
        "offline_passthrough",
        "offline_entity_canonical",
        "fallback_timeout",
        "fallback_error",
    ]
    translation_status: Literal["ok", "native_source", "offline_passthrough", "refused", "failed"] | None = None
    self_confidence: float | None = None
    runtime_mode: Literal["local-grounded", "vllm-openai", "opea"]
    store_backend: str | None = None
    reranker_backend: str | None = None
    trace_id: str
    source_documents: list[SourceDocument] = Field(default_factory=list)
    entity_resolution: EntityResolutionInfo = Field(default_factory=EntityResolutionInfo)


class ChatQnAResponse(BaseModel):
    text: str
    source_documents: list[SourceDocument]
    metadata: ChatResponseMetadata


class RetrievalRequestArangoDB(BaseModel):
    text: str
    k: PositiveInt = 10
    fetch_k: PositiveInt = 20
    graph_name: str = "GRAPH"
    search_start: str = "chunk"
    search_mode: Literal["vector", "hybrid"] = "hybrid"
    score_threshold: float = 0.0
    enable_traversal: bool = False
    traversal_max_depth: int = 1
    traversal_max_returned: int = 5
    traversal_score_threshold: float = 0.2


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    url: str
    text: str
    original_text: str
    original_language: str
    locator: str
    graph_name: str
    categoryLabels: list[str] = Field(default_factory=list)
    serviceLabels: list[str] = Field(default_factory=list)
    dense_score: float = 0.0
    lexical_score: float = 0.0
    score: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestDocumentRequest(BaseModel):
    document_id: str
    document_name: str
    content: str
    english_projection: str | None = None
    language: str = "en"
    graph_name: str = "GRAPH"
    url: str | None = None
    categoryLabels: list[str] = Field(default_factory=list)
    serviceLabels: list[str] = Field(default_factory=list)
    locator_prefix: str = "section"
    metadata: dict[str, Any] = Field(default_factory=dict)
    entities: list[str] = Field(default_factory=list)


class RetractFileRequest(BaseModel):
    file_id: str
    graph_name: str | None = None


class IngestionLogEntry(BaseModel):
    timestamp: str
    action: Literal["ingest", "retract"]
    file_id: str
    document_name: str
    graph_name: str
    chunk_count: int
    language: str
    status: Literal["ok", "rejected_language", "error"]
    detail: str = ""
