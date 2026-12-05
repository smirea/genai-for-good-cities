# SPDX-License-Identifier: Apache-2.0
"""GENIE.AI ChatQnA DAG orchestrator with entity-safe English SSOT and SSE streaming."""
from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from genie_overlay.entity_glossary import EntityGlossary
from genie_overlay.label_contract import build_filter_labels, encode_search_start
from genie_overlay.llm import LLMClient
from genie_overlay.local_copy import answer_copy
from genie_overlay.protocol import (
    ChatCompletionRequest,
    ChatQnAResponse,
    ChatResponseMetadata,
    EntityResolutionInfo,
    RequestContext,
    RetrievedChunk,
    SourceDocument,
)
from genie_overlay.reranker import TEIRerankerClient, rerank_chunks
from genie_overlay.store import KnowledgeStore
from genie_overlay.tracing import TraceCollector

_DATA_DIR = Path(__file__).parent / "data"

DEFAULT_SYSTEM_PROMPT = (
    "You are a sovereign municipal AI assistant built on the GENIE.AI framework. "
    "Answer ONLY from the provided retrieved municipal evidence. Never invent facts, "
    "statistics, or policy rules. Cite source names and locators. If the evidence does "
    "not answer the question, explicitly abstain."
)


def load_language_registry() -> dict[str, Any]:
    override_path = os.getenv("GENIE_LANGUAGE_REGISTRY_PATH", "").strip()
    if override_path:
        p = Path(override_path)
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return json.loads((_DATA_DIR / "language_registry.json").read_text(encoding="utf-8"))


def detect_simple_language(text: str) -> str:
    lower = text.lower()
    if any(ch in lower for ch in "їєґі"):
        return "uk"
    if any(ch in lower for ch in "ѓќѕ"):
        return "mk"
    if any(ch in lower for ch in "ђћ"):
        return "sr"
    if any(ch in lower for ch in "ёыэъ"):
        return "ru"
    if any(ch in lower for ch in "ëç"):
        return "sq"
    if any("\u0400" <= ch <= "\u04ff" for ch in text):
        return "cyrl_ambiguous"
    return "en"


class ChatQnAOrchestrator:
    def __init__(
        self,
        store: KnowledgeStore,
        *,
        glossary: EntityGlossary | None = None,
        llm_client: LLMClient | None = None,
        tei_reranker: TEIRerankerClient | None = None,
        traces: TraceCollector | None = None,
        system_prompt: str | None = None,
        enforce_abstention: bool = True,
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
        allowed_languages: set[str] | None = None,
        required_labels: list[str] | None = None,
        required_graphs: list[str] | None = None,
        exclude_legacy: bool = False,
    ) -> None:
        self.store = store
        self.glossary = glossary or EntityGlossary()
        self.llm = llm_client or LLMClient()
        self.tei_reranker = tei_reranker or TEIRerankerClient()
        self.traces = traces or TraceCollector()
        self.system_prompt = os.getenv("CHATQNA_SYSTEM_PROMPT") or system_prompt or DEFAULT_SYSTEM_PROMPT
        self.enforce_abstention = enforce_abstention
        self.abstention_message = (
            os.getenv("CHATQNA_ABSTENTION_INSTRUCTIONS")
            or abstention_message
            or "Insufficient verified evidence in the approved municipal knowledge base to answer this request."
        )
        self.localized_abstention = dict(localized_abstention or {})
        self.post_processor = post_processor
        self.context_post_processor = context_post_processor
        self.post_translate_processor = post_translate_processor
        self.post_translate_context_processor = post_translate_context_processor
        self.extra_chunks_provider = extra_chunks_provider
        self.masked_document_ids_provider = masked_document_ids_provider
        self.registry = load_language_registry()
        self.allowed_languages = allowed_languages or set(self.registry["languages"].keys())
        self.required_labels = list(required_labels or [])
        self.required_graphs = list(required_graphs or [])
        self.exclude_legacy = bool(exclude_legacy)

    def _extract_query_and_history(self, req: ChatCompletionRequest) -> tuple[str, list[dict[str, str]]]:
        if isinstance(req.messages, str):
            return req.messages.strip(), []
        history = [{"role": m.role, "content": m.content} for m in req.messages]
        for msg in reversed(history):
            if msg["role"] == "user":
                return msg["content"].strip(), history[:-1]
        return "", history

    def _resolve_language(self, req: ChatCompletionRequest, query_text: str) -> tuple[str, bool]:
        requested = (req.context.language if req.context and req.context.language else None) or req.language
        if requested and requested != "auto":
            code = requested.lower().strip()
            if code in self.allowed_languages:
                return code, False
            return "en", True
        detected = detect_simple_language(query_text)
        if detected == "cyrl_ambiguous":
            for cand in ("uk", "sr", "mk"):
                if cand in self.allowed_languages:
                    return cand, False
            return "en", False
        if detected in self.allowed_languages:
            return detected, False
        if detected == "ru":
            return "en", True
        return "en", False

    def run(
        self,
        req: ChatCompletionRequest,
        *,
        trace_id: str,
        parent_span_id: str | None = None,
        request_headers: dict[str, str] | None = None,
    ) -> ChatQnAResponse:
        headers_map = {k.lower(): v for k, v in (request_headers or {}).items()}
        query_text, history = self._extract_query_and_history(req)
        with self.traces.span(
            "genieai-chatqna",
            "chatqna.orchestrate",
            trace_id,
            parent_span_id,
            {"rag.query_chars": len(query_text)},
        ) as root_span:
            resolved_lang, lang_refused = self._resolve_language(req, query_text)
            if lang_refused:
                allowed_list = ", ".join(sorted(self.allowed_languages))
                return ChatQnAResponse(
                    text=(
                        f"Language not enabled for this municipal assistant. "
                        f"Please ask in one of the supported languages: {allowed_list}."
                    ),
                    source_documents=[],
                    metadata=ChatResponseMetadata(
                        retrieval_confidence_score=0.0,
                        confidence_score=0.0,
                        is_grounded=False,
                        query_translation_status="passthrough_unknown_language",
                        translation_status="refused",
                        runtime_mode="vllm-openai" if self.llm.vllm_endpoint else "local-grounded",
                        trace_id=trace_id,
                        source_documents=[],
                    ),
                )
            protected = self.glossary.protect(query_text)
            can_translate = bool(self.llm.translation_endpoint or self.llm.vllm_endpoint)
            chrome_lang = "en" if can_translate else resolved_lang
            copy = answer_copy(chrome_lang)

            # Ambiguous municipal alias -> ask for clarification rather than silently returning wrong entity.
            if protected.ambiguous_aliases and not protected.matched_entities:
                clarify_lines = [copy["clarify"]]
                for amb in protected.ambiguous_aliases:
                    if "prompt" in amb:
                        prompt_i18n = amb.get("prompt_i18n") or {}
                        clarify_lines.append(f"- {prompt_i18n.get(chrome_lang, amb['prompt'])}")
                    else:
                        cands = ", ".join(
                            f"{c['canonical_name']} ({c.get('municipality') or c['canonical_id']})"
                            for c in amb.get("candidates", [])
                        )
                        clarify_lines.append(f"- '{amb['alias']}' matches multiple entities: {cands}.")
                return ChatQnAResponse(
                    text="\n".join(clarify_lines),
                    source_documents=[],
                    metadata=ChatResponseMetadata(
                        retrieval_confidence_score=0.0,
                        confidence_score=0.0,
                        is_grounded=False,
                        query_translation_status=(
                            "passthrough_english"
                            if resolved_lang == "en"
                            else ("translated" if self.llm.vllm_endpoint else "offline_passthrough")
                        ),
                        translation_status="refused" if lang_refused else None,
                        runtime_mode="vllm-openai" if self.llm.vllm_endpoint else "local-grounded",
                        trace_id=trace_id,
                        source_documents=[],
                        entity_resolution=EntityResolutionInfo(
                            matched_entities=protected.matched_entities,
                            ambiguous_aliases=protected.ambiguous_aliases,
                        ),
                    ),
                )

            if resolved_lang == "en":
                en_query = protected.restore(protected.protected_text)
                q_trans_status = "passthrough_english"
            else:
                translated_protected, status = self.llm.translate(
                    protected.protected_text, source_lang=resolved_lang, target_lang="en"
                )
                en_query = protected.restore(translated_protected)
                if status == "offline_passthrough" and protected.matched_entities:
                    # Enrich offline query with canonical English entity names so English SSOT retrieval succeeds without MT.
                    canonical_terms = " ".join(
                        f"{m['canonical_name']} {m['canonical_id']}" for m in protected.matched_entities
                    )
                    en_query = f"{en_query} {canonical_terms}".strip()
                    q_trans_status = "offline_entity_canonical"
                else:
                    q_trans_status = status if status in {
                        "translated",
                        "passthrough_english",
                        "passthrough_unknown_language",
                        "offline_passthrough",
                        "offline_entity_canonical",
                        "fallback_timeout",
                        "fallback_error",
                    } else "offline_passthrough"
            root_span.attributes["rag.translation.query_status"] = q_trans_status

            ctx = req.context
            labels = build_filter_labels(
                ctx.categoryLabel if ctx else None,
                ctx.categoryLabels if ctx else None,
                ctx.serviceLabels if ctx else None,
            )
            for req_lbl in self.required_labels:
                if req_lbl not in labels:
                    labels.append(req_lbl)
            graphs = list(ctx.authorized_graph_names) if ctx and ctx.authorized_graph_names else []
            if self.required_graphs:
                if graphs:
                    graphs = [g for g in graphs if g in self.required_graphs] or list(self.required_graphs)
                else:
                    graphs = list(self.required_graphs)
            no_legacy = self.exclude_legacy or (
                bool(ctx.exclude_legacy) if ctx and ctx.exclude_legacy is not None else False
            )
            sticky_raw = list(ctx.sticky_graph_names) if ctx and ctx.sticky_graph_names else []
            if graphs:
                sticky_raw = [g for g in sticky_raw if g in graphs]
            if no_legacy:
                sticky_raw = [g for g in sticky_raw if g != "GRAPH"]
            search_start = encode_search_start(
                base_mode="chunk",
                labels=labels or None,
                graphs=graphs or None,
                no_legacy=no_legacy,
                sticky=sticky_raw or None,
            )

            with self.traces.span(
                "genieai-retriever",
                "retriever.hybrid_search",
                trace_id,
                root_span.span_id,
                {"retriever.search_start": search_start},
            ):
                masked_ids = (
                    self.masked_document_ids_provider() if self.masked_document_ids_provider is not None else set()
                )
                k_base = max(10, (req.top_n or 3) * 3)
                k_fetch = k_base + min(len(masked_ids), 200)
                candidates = self.store.hybrid_search(
                    en_query,
                    search_start=search_start,
                    k=k_fetch,
                    score_threshold=req.score_threshold or 0.0,
                    enable_traversal=bool(req.traversal_max_depth and req.traversal_max_depth > 0),
                    traversal_max_returned=req.traversal_max_returned or 3,
                )
                if masked_ids:
                    candidates = [c for c in candidates if c.document_id not in masked_ids]
                primary_cands = [
                    c for c in candidates if not (c.metadata.get("graph_traversed") or c.metadata.get("via_traversal"))
                ]
                traversed_cands = [
                    c for c in candidates if c.metadata.get("graph_traversed") or c.metadata.get("via_traversal")
                ]
                candidates = primary_cands[:k_base] + traversed_cands[: (req.traversal_max_returned or 3)]
                if self.extra_chunks_provider is not None:
                    extra_chunks = self.extra_chunks_provider(en_query, req.context, headers_map)
                    if extra_chunks:
                        candidates = list(extra_chunks) + list(candidates)

            with self.traces.span(
                "genieai-reranker",
                "reranker.rerank",
                trace_id,
                root_span.span_id,
                {"reranker.candidate_count": len(candidates)},
            ):
                reranked = rerank_chunks(
                    en_query,
                    candidates,
                    strategy=req.reranking_strategy or os.getenv("RERANKING_STRATEGY", "slice"),
                    top_n=req.top_n or int(os.getenv("RERANKER_TOP_N", "3")),
                    threshold=req.reranking_threshold
                    if req.reranking_threshold is not None
                    else float(os.getenv("RERANKING_THRESHOLD", "0.35")),
                    tei_reranker=self.tei_reranker,
                )

            source_docs = [
                SourceDocument(
                    document_id=c.document_id,
                    document_name=c.document_name,
                    url=c.url,
                    categoryLabels=c.categoryLabels,
                    serviceLabels=c.serviceLabels,
                    score=c.score,
                    locator=c.locator,
                    context_text=c.text if req.include_contexts else None,
                )
                for c in reranked.selected
            ]

            if not reranked.is_grounded and self.enforce_abstention:
                localized = self.localized_abstention.get(chrome_lang) if chrome_lang != "en" else None
                answer_text = localized or self.abstention_message
                answer_language = chrome_lang if localized else "en"
                runtime_mode = "vllm-openai" if self.llm.vllm_endpoint else "local-grounded"
                self_conf = None
            else:
                gen = self.llm.generate(
                    system_prompt=self.system_prompt,
                    user_query=en_query,
                    chunks=reranked.selected,
                    history=history,
                    temperature=req.temperature if req.temperature is not None else 0.01,
                    max_tokens=req.max_tokens,
                    language=chrome_lang,
                    original_query=query_text,
                )
                answer_text = gen.text
                answer_language = gen.language
                runtime_mode = gen.runtime_mode
                self_conf = gen.self_confidence

            # Answer-first: a scope boundary is the decision the user needs, so it leads, with its citation.
            lead_parts: list[str] = []
            for entry in protected.scope_entries:
                notice = entry.localized_scope_notice(chrome_lang) or entry.scope_notice
                cite_idx = next(
                    (
                        i
                        for i, c in enumerate(reranked.selected, start=1)
                        if self.glossary.mentions(c.text, entry) or self.glossary.mentions(c.original_text or "", entry)
                    ),
                    None,
                )
                lead_parts.append(f"**{copy['scope']}:** {notice}" + (f" [{cite_idx}]" if cite_idx else ""))
            tail_parts: list[str] = []
            if protected.ambiguous_aliases:
                notes = [
                    (amb.get("prompt_i18n") or {}).get(chrome_lang)
                    or amb.get("prompt")
                    or f"'{amb['alias']}' can refer to multiple municipal entities; confirm exact scope."
                    for amb in protected.ambiguous_aliases
                ]
                tail_parts.append(f"**{copy['disambiguation']}**\n" + "\n".join(f"- {n}" for n in notes))
            superseded = [m for m in protected.matched_entities if m.get("superseded_by")]
            if superseded:
                notes = [
                    copy["superseded"].format(name=m["canonical_name"], id=m["canonical_id"], current=m["superseded_by"])
                    for m in superseded
                ]
                tail_parts.append(f"**{copy['edition']}**\n" + "\n".join(f"- {n}" for n in notes))
            scope_block = "\n".join(lead_parts)
            answer_text = "\n\n".join([scope_block] * bool(lead_parts) + [answer_text, *tail_parts])

            def with_language_note(text: str) -> str:
                note = answer_copy(resolved_lang)["language_note"]
                if not note:
                    return text
                if scope_block and text.startswith(scope_block):
                    return f"{scope_block}\n\n{note}\n\n{text[len(scope_block):].lstrip()}"
                return f"{note}\n\n{text}"

            if self.post_processor:
                answer_text = self.post_processor(answer_text, source_docs)
            if self.context_post_processor:
                answer_text = self.context_post_processor(answer_text, source_docs, req.context, headers_map)

            translation_status: str | None = None
            if lang_refused:
                translation_status = "refused"
            elif resolved_lang != "en" and answer_language == resolved_lang:
                translation_status = "native_source"
            elif resolved_lang != "en":
                out_protected = self.glossary.protect(answer_text, preserve_surface=True)
                translated, status = self.llm.translate(
                    out_protected.protected_text, source_lang="en", target_lang=resolved_lang
                )
                if status == "offline_passthrough":
                    translation_status = "offline_passthrough"
                    answer_text = with_language_note(out_protected.restore(translated))
                elif status in {"fallback_timeout", "fallback_error"}:
                    translation_status = "failed"
                    answer_text = with_language_note(answer_text)
                else:
                    translation_status = "ok"
                    answer_text = out_protected.restore(translated)

            if self.post_translate_processor:
                answer_text = self.post_translate_processor(answer_text, resolved_lang, source_docs)
            if self.post_translate_context_processor:
                answer_text = self.post_translate_context_processor(
                    answer_text, resolved_lang, source_docs, req.context, headers_map
                )

            confidence = self_conf if self_conf is not None else reranked.retrieval_confidence_score
            resolved_runtime_mode = (
                "opea"
                if (getattr(self.store, "backend_name", "") == "arangodb-3.11" and self.llm.vllm_endpoint)
                else runtime_mode
            )
            metadata = ChatResponseMetadata(
                retrieval_confidence_score=reranked.retrieval_confidence_score,
                confidence_score=confidence,
                retrieval_quality_band=reranked.retrieval_quality_band,
                is_grounded=reranked.is_grounded,
                query_translation_status=q_trans_status,  # type: ignore[arg-type]
                translation_status=translation_status,  # type: ignore[arg-type]
                self_confidence=self_conf,
                runtime_mode=resolved_runtime_mode,  # type: ignore[arg-type]
                store_backend=getattr(self.store, "backend_name", "sqlite-fts5"),
                reranker_backend=reranked.reranker_backend,
                trace_id=trace_id,
                source_documents=source_docs,
                entity_resolution=EntityResolutionInfo(
                    matched_entities=protected.matched_entities,
                    ambiguous_aliases=protected.ambiguous_aliases,
                ),
            )
            return ChatQnAResponse(text=answer_text, source_documents=source_docs, metadata=metadata)

    def stream_sse(
        self,
        req: ChatCompletionRequest,
        *,
        trace_id: str,
        parent_span_id: str | None = None,
        request_headers: dict[str, str] | None = None,
    ) -> Iterator[str]:
        result = self.run(
            req,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            request_headers=request_headers,
        )
        streaming_translation = os.getenv("STREAMING_TRANSLATION_ENABLED", "0") == "1"
        words = result.text.split(" ")
        chunk_size = 8
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i : i + chunk_size])
            if i + chunk_size < len(words):
                piece += " "
            if streaming_translation:
                yield f"data: {json.dumps({'type': 'chunk', 'content': piece}, ensure_ascii=False)}\n\n"
            else:
                yield f"data: {json.dumps({'text': piece}, ensure_ascii=False)}\n\n"

        meta_payload = {
            "type": "metadata",
            "metadata": result.metadata.model_dump(exclude_none=True),
            "source_documents": [d.model_dump(exclude_none=True) for d in result.source_documents],
        }
        yield f"data: {json.dumps(meta_payload, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"
