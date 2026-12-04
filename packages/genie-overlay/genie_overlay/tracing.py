# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import secrets
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any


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


class TraceCollector:
    """In-process W3C traceparent span collector mirroring GENIE.AI OTel span taxonomy."""

    def __init__(self, max_spans: int = 500) -> None:
        self._spans: deque[SpanRecord] = deque(maxlen=max_spans)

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
            attributes=dict(attributes or {}),
        )
        t0 = time.perf_counter()
        try:
            yield rec
        finally:
            rec.duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self._spans.append(rec)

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
