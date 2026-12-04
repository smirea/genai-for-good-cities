# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Deterministic Serbian/Macedonian Cyrillic -> Latin transliteration for alias lookup.
_CYR_TO_LAT: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ђ": "dj", "ѓ": "gj",
    "е": "e", "ж": "z", "з": "z", "ѕ": "dz", "и": "i", "ј": "j", "к": "k",
    "л": "l", "љ": "lj", "м": "m", "н": "n", "њ": "nj", "о": "o", "п": "p",
    "р": "r", "с": "s", "т": "t", "ћ": "c", "ќ": "kj", "у": "u", "ф": "f",
    "х": "h", "ц": "c", "ч": "c", "џ": "dz", "ш": "s",
    # Ukrainian-specific letters
    "є": "ye", "і": "i", "ї": "yi", "ґ": "g", "й": "y", "щ": "shch",
    "ь": "", "ю": "yu", "я": "ya",
}


def fold_for_matching(text: str) -> str:
    """Fold diacritics (ë->e, ç->c, č/ć->c, š->s, ž->z, đ->dj) and transliterate Cyrillic."""
    lowered = text.lower().replace("đ", "dj").replace("ђ", "dj")
    out_chars: list[str] = []
    for ch in lowered:
        if ch in _CYR_TO_LAT:
            out_chars.append(_CYR_TO_LAT[ch])
        else:
            out_chars.append(ch)
    decomposed = unicodedata.normalize("NFKD", "".join(out_chars))
    stripped = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip()


@dataclass(frozen=True)
class EntityEntry:
    canonical_id: str
    entity_type: str
    canonical_name: str
    aliases: tuple[str, ...]
    municipality: str | None = None
    ambiguous_with: tuple[str, ...] = ()
    disambiguation_prompt: str | None = None
    scope_notice: str | None = None
    superseded_by: str | None = None


@dataclass
class ProtectedQuery:
    original_text: str
    protected_text: str
    placeholders: dict[str, str] = field(default_factory=dict)
    matched_entities: list[dict[str, str]] = field(default_factory=list)
    ambiguous_aliases: list[dict[str, object]] = field(default_factory=list)
    scope_notices: list[str] = field(default_factory=list)

    def restore(self, translated_text: str) -> str:
        out = translated_text
        for token, canonical in self.placeholders.items():
            out = out.replace(token, canonical)
        return out


class EntityGlossary:
    """City-scoped canonical entity & identifier resolver run BEFORE query translation.

    Folds diacritics and Cyrillic/Latin scripts deterministically, enforces exact token
    boundaries (so 'Line 3' never matches '3B'/'3C'), protects standard codes and parcel
    IDs byte-for-byte across translation, and flags ambiguous aliases or scope boundaries.
    """

    def __init__(self, entries: list[EntityEntry] | None = None) -> None:
        self.entries: list[EntityEntry] = list(entries or [])
        self._folded_map: dict[str, list[EntityEntry]] = {}
        self._raw_patterns: list[tuple[str, str, list[EntityEntry]]] = []

        for entry in self.entries:
            all_terms = [entry.canonical_id, entry.canonical_name, *entry.aliases]
            for term in all_terms:
                folded = fold_for_matching(term)
                if not folded:
                    continue
                bucket = self._folded_map.setdefault(folded, [])
                if entry not in bucket:
                    bucket.append(entry)

        self._sorted_folded = sorted(self._folded_map.keys(), key=len, reverse=True)

    @staticmethod
    def _find_folded_spans(original: str, folded_term: str) -> list[tuple[int, int]]:
        """Locate exact token-boundary spans in `original` whose folded form matches `folded_term`."""
        words = list(re.finditer(r"[0-9A-Za-zÀ-žА-яЁёЇїІіЄєҐґЃѓЌќЅѕЉљЊњЏџ._:/-]+", original))
        target_tokens = folded_term.split(" ")
        n_target = len(target_tokens)
        if n_target == 0 or len(words) < n_target:
            return []

        folded_words = [fold_for_matching(m.group(0)) for m in words]
        spans: list[tuple[int, int]] = []
        i = 0
        while i <= len(words) - n_target:
            if folded_words[i : i + n_target] == target_tokens:
                spans.append((words[i].start(), words[i + n_target - 1].end()))
                i += n_target
            else:
                i += 1
        return spans

    def protect(self, text: str) -> ProtectedQuery:
        protected = text
        placeholders: dict[str, str] = {}
        matched: list[dict[str, str]] = []
        ambiguous: list[dict[str, object]] = []
        scope_notices: list[str] = []
        seen_ids: set[str] = set()
        seen_ambiguous: set[str] = set()

        # Protect URLs first so citation/reference links never enter translation.
        url_idx = 0

        def _replace_url(match: re.Match[str]) -> str:
            nonlocal url_idx
            token = f"__URL_{url_idx}__"
            placeholders[token] = match.group(0)
            url_idx += 1
            return token

        protected = re.sub(r"https?://\S+", _replace_url, protected)

        ent_idx = 0
        for folded_term in self._sorted_folded:
            spans = self._find_folded_spans(protected, folded_term)
            if not spans:
                continue

            candidates = self._folded_map[folded_term]
            if len(candidates) > 1:
                if folded_term not in seen_ambiguous:
                    seen_ambiguous.add(folded_term)
                    ambiguous.append(
                        {
                            "alias": folded_term,
                            "candidates": [
                                {
                                    "canonical_id": c.canonical_id,
                                    "canonical_name": c.canonical_name,
                                    "municipality": c.municipality,
                                    "entity_type": c.entity_type,
                                }
                                for c in candidates
                            ],
                        }
                    )
                continue

            entry = candidates[0]
            if entry.ambiguous_with:
                specific_present = any(
                    bool(self._find_folded_spans(text, fold_for_matching(sib)))
                    for sib in entry.ambiguous_with
                )
                if not specific_present and entry.canonical_id not in seen_ambiguous:
                    seen_ambiguous.add(entry.canonical_id)
                    ambiguous.append(
                        {
                            "alias": folded_term,
                            "canonical_id": entry.canonical_id,
                            "candidates": list(entry.ambiguous_with),
                            "prompt": entry.disambiguation_prompt
                            or f"Multiple matches exist for '{folded_term}': {', '.join(entry.ambiguous_with)}.",
                        }
                    )
                    continue

            token = f"__ENT_{ent_idx}__"
            ent_idx += 1
            replacement = f"{entry.canonical_name} [{entry.canonical_id}]"
            placeholders[token] = replacement

            # Replace spans from right to left so character offsets remain valid.
            for start, end in reversed(spans):
                protected = protected[:start] + token + protected[end:]

            if entry.scope_notice and entry.scope_notice not in scope_notices:
                scope_notices.append(entry.scope_notice)

            if entry.canonical_id not in seen_ids:
                seen_ids.add(entry.canonical_id)
                info: dict[str, str] = {
                    "canonical_id": entry.canonical_id,
                    "canonical_name": entry.canonical_name,
                    "entity_type": entry.entity_type,
                    "matched_alias": folded_term,
                }
                if entry.superseded_by:
                    info["superseded_by"] = entry.superseded_by
                matched.append(info)

        # Preserve explicit structured codes byte-for-byte across translation.
        code_pattern = re.compile(
            r"(?<!\w)(?:KP\s*\d+(?:/\d+)?|КП\s*\d+(?:/\d+)?|"
            r"DBN\s+[A-Z]\.\d+\.\d+-\d+(?::\d{4})?|ДБН\s+[А-Я]\.\d+\.\d+-\d+(?::\d{4})?|"
            r"DSTU\s+[A-ZА-Я0-9.\-]+(?::\d{4})?|ДСТУ\s+[А-ЯA-Z0-9.\-]+(?::\d{4})?)(?!\w)"
        )

        def _replace_code(match: re.Match[str]) -> str:
            nonlocal ent_idx
            token = f"__CODE_{ent_idx}__"
            ent_idx += 1
            placeholders[token] = match.group(0)
            return token

        protected = code_pattern.sub(_replace_code, protected)

        return ProtectedQuery(
            original_text=text,
            protected_text=protected,
            placeholders=placeholders,
            matched_entities=matched,
            ambiguous_aliases=ambiguous,
            scope_notices=scope_notices,
        )
