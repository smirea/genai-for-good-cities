# SPDX-License-Identifier: Apache-2.0
"""OpenAI-compatible vLLM client + explicit local-grounded offline synthesizer."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import httpx

from genie_overlay.entity_glossary import fold_for_matching
from genie_overlay.local_copy import answer_copy
from genie_overlay.protocol import RetrievedChunk

_INTERNAL_MARKER_RE = re.compile(r"(\|<-MSG->\||^\s*(?:USER|ASSISTANT):)", re.MULTILINE)
_CONF_TAG_RE = re.compile(r"\[\[CONF:(\d{1,3})\]\]")
_PLACEHOLDER_TOKEN_RE = re.compile(r"__(?:ENT|CODE|URL)_\d+__")


def strip_internal_markers(text: str) -> tuple[str, float | None]:
    self_conf: float | None = None
    match = _CONF_TAG_RE.search(text)
    if match:
        self_conf = round(max(0.0, min(100.0, float(match.group(1)))) / 100.0, 4)
        text = _CONF_TAG_RE.sub("", text)
    cleaned = _INTERNAL_MARKER_RE.sub("", text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, self_conf


_PROVENANCE_WORDS = ("synthetic", "fixture", "draft", "sintet", "moster", "proyektn", "datovan", "demo", "placeholder")
_LEADING_BRACKET_RE = re.compile(r"^\s*\[([^\]]{0,240})\]\s*")
_LEADING_LABEL_RE = re.compile(r"^\s*([^:.\n]{0,90}):\s+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[\"«(\[]?[A-ZÀ-ÞА-ЯЁЇІЄҐЃЌЅЉЊЏЂЋ0-9])")
_STEM_TOKEN_RE = re.compile(r"[^\W_]{3,}")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "are", "with", "what", "does", "this", "that", "from", "into", "how", "can",
        "could", "should", "would", "which", "when", "where", "who", "why", "per", "its", "has", "have",
        "was", "were", "will", "about", "any", "all", "our", "your", "their", "there", "than", "then",
        "also", "only",
    }
)
LEAD_MAX_CHARS = 360
EXCERPT_MAX_CHARS = 240


def strip_provenance_prefix(text: str) -> str:
    """Drop fixture/draft banners such as `[SYNTHETIC / DRAFT ...]` or `Synthetic fixture:` from a passage."""
    out = " ".join(text.split())
    for pattern in (_LEADING_BRACKET_RE, _LEADING_LABEL_RE):
        match = pattern.match(out)
        if not match:
            continue
        label = match.group(1)
        is_banner = pattern is _LEADING_BRACKET_RE and label == label.upper() and any(ch.isalpha() for ch in label)
        if is_banner or any(word in fold_for_matching(label) for word in _PROVENANCE_WORDS):
            out = out[match.end() :]
    return out.strip()


def _stems(text: str) -> set[str]:
    folded = fold_for_matching(text)
    return {tok[:5] for tok in _STEM_TOKEN_RE.findall(folded) if tok not in _STOPWORDS}


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _display_passage(chunk: RetrievedChunk, language: str) -> tuple[str, str]:
    """Prefer the original-language record when it matches the reader's language; English SSOT otherwise."""
    original = (chunk.original_text or "").strip()
    if language != "en" and chunk.original_language == language and original and original != chunk.text.strip():
        return strip_provenance_prefix(original), language
    return strip_provenance_prefix(chunk.text), "en"


def synthesize_local_answer(query: str, chunks: list[RetrievedChunk], *, language: str = "en") -> tuple[str, str]:
    """Deterministic extractive answer: the best-matching source sentence(s) first, then cited excerpts.

    Returns (markdown text, language of the lead sentence). Every sentence is quoted from a retrieved chunk.
    """
    copy = answer_copy(language)
    passages = [_display_passage(c, language) for c in chunks]
    sentences = [_SENTENCE_SPLIT_RE.split(text) if text else [] for text, _ in passages]
    query_stems = _stems(query)

    overlaps = [max((len(query_stems & _stems(x)) for x in sents), default=0) for sents in sentences]
    native_hits = [
        i for i in range(min(3, len(chunks))) if language != "en" and passages[i][1] == language and overlaps[i] > 0
    ]
    best: tuple[float, int] | None = None
    if native_hits:
        best = (float(overlaps[native_hits[0]]), native_hits[0])
    else:
        for idx in range(min(2, len(chunks))):
            if not sentences[idx]:
                continue
            score = overlaps[idx] * (1.0 if idx == 0 else 0.8)
            if best is None or score > best[0]:
                best = (score, idx)

    lead_lines: list[str] = []
    used: dict[int, set[int]] = {}
    lead_language = "en"
    if best is not None:
        idx = best[1]
        sents = sentences[idx]
        ranked = sorted(range(len(sents)), key=lambda i: (-len(query_stems & _stems(sents[i])), i))
        picked: list[int] = []
        for i in ranked[:2]:
            if picked and (len(query_stems & _stems(sents[i])) == 0 or sum(len(sents[j]) for j in picked) + len(sents[i]) > LEAD_MAX_CHARS):
                continue
            picked.append(i)
        picked.sort()
        used[idx] = set(picked)
        lead = " ".join(sents[i] for i in picked)
        lead_lines.append(f"{_clip(lead, LEAD_MAX_CHARS + 120)} [{idx + 1}]")
        lead_language = passages[idx][1]

    lines = list(lead_lines)
    if chunks:
        lines.extend(["", f"**{copy['evidence']}**"])
    for idx, chunk in enumerate(chunks):
        rest = [s for i, s in enumerate(sentences[idx]) if i not in used.get(idx, set())]
        excerpt = _clip(" ".join(rest), EXCERPT_MAX_CHARS) if rest else ""
        head = f"- **[{idx + 1}] {chunk.document_name} ({chunk.locator})**"
        lines.append(f"{head}: {excerpt}" if excerpt else head)

    if language != "en" and lead_language == language and any(lang == "en" for _, lang in passages) and copy["mixed_note"]:
        lines.extend(["", copy["mixed_note"]])
    return "\n".join(lines), lead_language


@dataclass(frozen=True)
class GenerationResult:
    text: str
    runtime_mode: str
    self_confidence: float | None = None
    model_id: str = "local-grounded"
    language: str = "en"


class LLMClient:
    """Connects to an Apache-2.0 vLLM endpoint when configured; falls back cleanly offline."""

    def __init__(
        self,
        *,
        vllm_endpoint: str | None = None,
        vllm_api_key: str | None = None,
        model_id: str | None = None,
        translation_endpoint: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.vllm_endpoint = (vllm_endpoint if vllm_endpoint is not None else os.getenv("VLLM_LLM_ENDPOINT", "")).rstrip("/")
        self.translation_endpoint = (
            translation_endpoint if translation_endpoint is not None else os.getenv("VLLM_TRANSLATION_ENDPOINT", "")
        ).rstrip("/")
        self.vllm_api_key = vllm_api_key or os.getenv("VLLM_API_KEY", "")
        self.model_id = model_id or os.getenv("VLLM_LLM_MODEL_ID", "")
        self._client = http_client

    def _discover_model(self) -> str:
        if self.model_id:
            return self.model_id
        headers = {"Authorization": f"Bearer {self.vllm_api_key}"} if self.vllm_api_key else {}
        if self._client is not None:
            resp = self._client.get(f"{self.vllm_endpoint}/v1/models", headers=headers, timeout=5.0)
        else:
            resp = httpx.get(f"{self.vllm_endpoint}/v1/models", headers=headers, timeout=5.0)
        resp.raise_for_status()
        data = resp.json().get("data", [])
        if not data:
            raise RuntimeError("No models returned by VLLM_LLM_ENDPOINT /v1/models")
        return str(data[0]["id"])

    def generate(
        self,
        *,
        system_prompt: str,
        user_query: str,
        chunks: list[RetrievedChunk],
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.01,
        max_tokens: int | None = None,
        language: str = "en",
        original_query: str = "",
    ) -> GenerationResult:
        if self.vllm_endpoint:
            model = self._discover_model()
            context_block = "\n\n".join(
                f"[{idx}] {c.document_name} ({c.locator}):\n{c.text}" for idx, c in enumerate(chunks, start=1)
            )
            messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
            if history:
                messages.extend(history[-4:])
            messages.append(
                {
                    "role": "user",
                    "content": f"Retrieved Evidence:\n{context_block}\n\nQuestion:\n{user_query}",
                }
            )
            payload: dict[str, object] = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
            }
            if max_tokens is not None:
                payload["max_tokens"] = max_tokens
            headers = {"Authorization": f"Bearer {self.vllm_api_key}"} if self.vllm_api_key else {}
            if self._client is not None:
                resp = self._client.post(
                    f"{self.vllm_endpoint}/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=30.0,
                )
            else:
                resp = httpx.post(
                    f"{self.vllm_endpoint}/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=30.0,
                )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
            cleaned, self_conf = strip_internal_markers(raw)
            return GenerationResult(
                text=cleaned,
                runtime_mode="vllm-openai",
                self_confidence=self_conf,
                model_id=model,
            )

        text, out_language = synthesize_local_answer(f"{user_query} {original_query}", chunks, language=language)
        cleaned, self_conf = strip_internal_markers(text)
        return GenerationResult(
            text=cleaned,
            runtime_mode="local-grounded",
            self_confidence=self_conf,
            model_id="local-grounded",
            language=out_language,
        )

    def translate(self, text: str, *, source_lang: str, target_lang: str) -> tuple[str, str]:
        """Translate via configured Apache-2.0 vLLM translation endpoint with failover & placeholder verification."""
        if source_lang == target_lang:
            return text, "passthrough_english" if target_lang == "en" else "ok"

        expected_placeholders = set(_PLACEHOLDER_TOKEN_RE.findall(text))
        candidates: list[tuple[str, str]] = []
        primary = (self.translation_endpoint or os.getenv("VLLM_TRANSLATION_ENDPOINT", "")).rstrip("/")
        secondary = self.vllm_endpoint
        if primary:
            candidates.append((primary, os.getenv("VLLM_TRANSLATION_MODEL_ID", self.model_id or "ibm-granite/granite-4.1-8b")))
        if secondary and secondary != primary:
            candidates.append((secondary, self.model_id or "ibm-granite/granite-4.1-8b"))

        if not candidates:
            return text, "offline_passthrough"

        headers = {"Authorization": f"Bearer {self.vllm_api_key}"} if self.vllm_api_key else {}
        last_status = "fallback_error"
        for endpoint, model in candidates:
            try:
                payload = {
                    "model": model,
                    "temperature": 0.0,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                f"Translate accurately from {source_lang} to {target_lang}. "
                                "Preserve all placeholder tokens (__ENT_*, __URL_*, __CODE_*), "
                                "numbers, units, and markdown formatting verbatim."
                            ),
                        },
                        {"role": "user", "content": text},
                    ],
                }
                if self._client is not None:
                    resp = self._client.post(f"{endpoint}/v1/chat/completions", headers=headers, json=payload, timeout=15.0)
                else:
                    resp = httpx.post(f"{endpoint}/v1/chat/completions", headers=headers, json=payload, timeout=15.0)
                resp.raise_for_status()
                out = resp.json()["choices"][0]["message"]["content"].strip()
                if expected_placeholders and not expected_placeholders.issubset(set(_PLACEHOLDER_TOKEN_RE.findall(out))):
                    last_status = "fallback_error"
                    continue
                return out, "translated" if target_lang == "en" else "ok"
            except httpx.TimeoutException:
                last_status = "fallback_timeout"
            except Exception:
                last_status = "fallback_error"
        return text, last_status
