# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import dataclass

_LABEL_SEPARATOR = "::labels:"
_GRAPH_SEPARATOR = "::graphs:"
_NO_LEGACY_SEPARATOR = "::no_legacy:"
_STICKY_SEPARATOR = "::sticky:"
_SEGMENTS = (_LABEL_SEPARATOR, _GRAPH_SEPARATOR, _NO_LEGACY_SEPARATOR, _STICKY_SEPARATOR)


def _escape_label(label: str) -> str:
    return label.replace("%", "%25").replace(":", "%3A").replace(",", "%2C")


def _unescape_label(label: str) -> str:
    return label.replace("%2C", ",").replace("%3A", ":").replace("%25", "%")


@dataclass(frozen=True)
class DecodedSearchStart:
    base_mode: str
    labels: list[str]
    graphs: list[str]
    no_legacy: bool
    sticky: list[str]


def encode_search_start(
    base_mode: str = "chunk",
    labels: list[str] | None = None,
    graphs: list[str] | None = None,
    no_legacy: bool = False,
    sticky: list[str] | None = None,
) -> str:
    parts = [base_mode]
    if labels:
        parts.append(_LABEL_SEPARATOR + ",".join(_escape_label(lbl) for lbl in labels))
    if graphs:
        parts.append(_GRAPH_SEPARATOR + ",".join(graphs))
    if no_legacy:
        parts.append(_NO_LEGACY_SEPARATOR + "true")
    if sticky:
        parts.append(_STICKY_SEPARATOR + ",".join(sticky))
    return "".join(parts)


def decode_search_start(search_start: str | None) -> DecodedSearchStart:
    if not search_start:
        return DecodedSearchStart(
            base_mode="chunk", labels=[], graphs=[], no_legacy=False, sticky=[]
        )

    positions: list[tuple[int, str]] = []
    for sep in _SEGMENTS:
        idx = search_start.find(sep)
        if idx != -1:
            positions.append((idx, sep))
    positions.sort(key=lambda pair: pair[0])

    if not positions:
        return DecodedSearchStart(
            base_mode=search_start, labels=[], graphs=[], no_legacy=False, sticky=[]
        )

    base_mode = search_start[: positions[0][0]] or "chunk"
    labels: list[str] = []
    graphs: list[str] = []
    no_legacy = False
    sticky: list[str] = []

    for i, (start_idx, sep) in enumerate(positions):
        val_start = start_idx + len(sep)
        val_end = positions[i + 1][0] if i + 1 < len(positions) else len(search_start)
        raw = search_start[val_start:val_end]
        if sep == _LABEL_SEPARATOR:
            labels = [_unescape_label(item) for item in raw.split(",") if item]
        elif sep == _GRAPH_SEPARATOR:
            graphs = [item for item in raw.split(",") if item]
        elif sep == _NO_LEGACY_SEPARATOR:
            no_legacy = raw.strip().lower() == "true"
        elif sep == _STICKY_SEPARATOR:
            sticky = [item for item in raw.split(",") if item]

    return DecodedSearchStart(
        base_mode=base_mode,
        labels=labels,
        graphs=graphs,
        no_legacy=no_legacy,
        sticky=sticky,
    )


def build_filter_labels(
    category_label: str | None = None,
    category_labels: list[str] | None = None,
    service_labels: list[str] | None = None,
) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for item in [*(category_labels or []), *([category_label] if category_label else []), *(service_labels or [])]:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            merged.append(cleaned)
    return merged
