# SPDX-License-Identifier: Apache-2.0
from genie_overlay.app import create_genie_app
from genie_overlay.auth import AuthenticatedActor, KeycloakTokenValidator, mint_dev_token
from genie_overlay.chatqna import ChatQnAOrchestrator, load_language_registry
from genie_overlay.dataprep import ExtractedUnit, MalformedDocumentError, chunk_plain_text, extract_file_bytes
from genie_overlay.entity_glossary import EntityEntry, EntityGlossary, ProtectedQuery
from genie_overlay.geo import geometry_centroid, haversine_m, point_in_polygon, polygon_area_m2, transform_point
from genie_overlay.label_contract import build_filter_labels, decode_search_start, encode_search_start
from genie_overlay.llm import LLMClient
from genie_overlay.protocol import (
    ChatCompletionRequest,
    ChatQnAResponse,
    IngestDocumentRequest,
    RequestContext,
    RetractFileRequest,
    RetrievedChunk,
    ServiceType,
    SourceDocument,
)
from genie_overlay.reranker import TEIRerankerClient, compute_rank_weighted_confidence, rerank_chunks
from genie_overlay.store import (
    ArangoHybridStore,
    KnowledgeStore,
    SQLiteHybridStore,
    TEIEmbeddingClient,
    build_knowledge_store,
)
from genie_overlay.tracing import TraceCollector

__all__ = [
    "ArangoHybridStore",
    "AuthenticatedActor",
    "ChatCompletionRequest",
    "ChatQnAOrchestrator",
    "ChatQnAResponse",
    "EntityEntry",
    "EntityGlossary",
    "ExtractedUnit",
    "IngestDocumentRequest",
    "KeycloakTokenValidator",
    "KnowledgeStore",
    "LLMClient",
    "MalformedDocumentError",
    "ProtectedQuery",
    "RequestContext",
    "RetractFileRequest",
    "RetrievedChunk",
    "SQLiteHybridStore",
    "ServiceType",
    "SourceDocument",
    "TEIEmbeddingClient",
    "TEIRerankerClient",
    "TraceCollector",
    "build_filter_labels",
    "build_knowledge_store",
    "chunk_plain_text",
    "compute_rank_weighted_confidence",
    "create_genie_app",
    "decode_search_start",
    "encode_search_start",
    "extract_file_bytes",
    "geometry_centroid",
    "haversine_m",
    "load_language_registry",
    "mint_dev_token",
    "point_in_polygon",
    "polygon_area_m2",
    "rerank_chunks",
    "transform_point",
]
