# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import os
import secrets
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx

_SENSITIVE_ATTR_KEYS = frozenset({"prompt", "authorization", "token", "cookie", "password", "secret", "body"})


@dataclass
class SpanRecord:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    service_name: str
    name: str
    start_ms: float
    duration_ms: float = 0.0
    attributes: dict[str, Any] = field(default_factory=dict)


def _sanitize_attributes(attrs: dict[str, Any]) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for k, v in attrs.items():
        if any(bad in k.lower() for bad in _SENSITIVE_ATTR_KEYS):
            continue
        if isinstance(v, (str, int, float, bool)):
            clean[k] = v
        else:
            clean[k] = str(v)[:160]
    return clean


def _to_otlp_payload(rec: SpanRecord) -> dict[str, Any]:
    start_ns = int(rec.start_ms * 1_000_000)
    end_ns = start_ns + max(1, int(rec.duration_ms * 1_000_000))
    otlp_attrs = []
    for k, v in _sanitize_attributes(rec.attributes).items():
        if isinstance(v, bool):
            val: dict[str, Any] = {"boolValue": v}
        elif isinstance(v, int):
            val = {"intValue": str(v)}
        elif isinstance(v, float):
            val = {"doubleValue": v}
        else:
            val = {"stringValue": str(v)}
        otlp_attrs.append({"key": k, "value": val})
    span_obj: dict[str, Any] = {
        "traceId": rec.trace_id,
        "spanId": rec.span_id,
        "name": rec.name,
        "kind": 1,
        "startTimeUnixNano": str(start_ns),
        "endTimeUnixNano": str(end_ns),
        "attributes": otlp_attrs,
    }
    if rec.parent_span_id:
        span_obj["parentSpanId"] = rec.parent_span_id
    return {
        "resourceSpans": [
            {
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": rec.service_name}}]},
                "scopeSpans": [{"scope": {"name": "genie_overlay"}, "spans": [span_obj]}],
            }
        ]
    }


class TraceCollector:
    """W3C traceparent collector with in-process ring buffer + optional privacy-safe OTLP/HTTP export."""

    def __init__(
        self,
        max_spans: int = 500,
        *,
        otlp_endpoint: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._spans: deque[SpanRecord] = deque(maxlen=max_spans)
        self.otlp_endpoint = (
            otlp_endpoint if otlp_endpoint is not None else os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
        ).rstrip("/")
        self._client = http_client
        self.otlp_exported_count: int = 0
        self.otlp_error_count: int = 0

    @property
    def otlp_enabled(self) -> bool:
        return bool(self.otlp_endpoint)

    @staticmethod
    def parse_traceparent(header: str | None) -> tuple[str, str | None]:
        if header:
            parts = header.strip().split("-")
            if len(parts) == 4 and len(parts[1]) == 32 and len(parts[2]) == 16:
                return parts[1], parts[2]
        return secrets.token_hex(16), None

    @staticmethod
    def format_traceparent(trace_id: str, span_id: str) -> str:
        return f"00-{trace_id}-{span_id}-01"

    def _export_otlp(self, rec: SpanRecord) -> None:
        if not self.otlp_endpoint:
            return
        url = self.otlp_endpoint if self.otlp_endpoint.endswith("/v1/traces") else f"{self.otlp_endpoint}/v1/traces"
        payload = _to_otlp_payload(rec)
        try:
            if self._client is not None:
                resp = self._client.post(url, json=payload, timeout=2.0)
            else:
                resp = httpx.post(url, json=payload, timeout=2.0)
            if 200 <= resp.status_code < 300:
                self.otlp_exported_count += 1
            else:
                self.otlp_error_count += 1
        except Exception:
            self.otlp_error_count += 1

    @contextmanager
    def span(
        self,
        service_name: str,
        name: str,
        trace_id: str,
        parent_span_id: str | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> Iterator[SpanRecord]:
        rec = SpanRecord(
            trace_id=trace_id,
            span_id=secrets.token_hex(8),
            parent_span_id=parent_span_id,
            service_name=service_name,
            name=name,
            start_ms=time.time() * 1000.0,
            attributes=_sanitize_attributes(dict(attributes or {})),
        )
        t0 = time.perf_counter()
        try:
            yield rec
        finally:
            rec.duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            rec.attributes = _sanitize_attributes(rec.attributes)
            self._spans.append(rec)
            self._export_otlp(rec)

    def recent(self, trace_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        items = list(self._spans)
        if trace_id:
            items = [s for s in items if s.trace_id == trace_id]
        return [
            {
                "trace_id": s.trace_id,
                "span_id": s.span_id,
                "parent_span_id": s.parent_span_id,
                "service_name": s.service_name,
                "name": s.name,
                "duration_ms": s.duration_ms,
                "attributes": s.attributes,
            }
            for s in items[-limit:]
        ]
