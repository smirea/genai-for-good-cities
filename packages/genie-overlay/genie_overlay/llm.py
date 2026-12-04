# SPDX-License-Identifier: Apache-2.0
"""OpenAI-compatible vLLM client + explicit local-grounded offline synthesizer."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import httpx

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


@dataclass(frozen=True)
class GenerationResult:
    text: str
    runtime_mode: str
    self_confidence: float | None = None
    model_id: str = "local-grounded"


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

        # Explicit, deterministic grounded synthesis for zero-GPU local demos and CI.
        lines = ["Based on the approved municipal sources retrieved via GENIE.AI:"]
        for idx, chunk in enumerate(chunks, start=1):
            snippet = " ".join(chunk.text.split())
            if len(snippet) > 360:
                snippet = snippet[:357].rsplit(" ", 1)[0] + "..."
            lines.append(f"- **[{idx}] {chunk.document_name} ({chunk.locator})**: {snippet}")
        cleaned, self_conf = strip_internal_markers("\n".join(lines))
        return GenerationResult(
            text=cleaned,
            runtime_mode="local-grounded",
            self_confidence=self_conf,
            model_id="local-grounded",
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
