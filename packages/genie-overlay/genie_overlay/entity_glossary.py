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
    scope_notice_i18n: tuple[tuple[str, str], ...] = ()
    disambiguation_prompt_i18n: tuple[tuple[str, str], ...] = ()

    def localized_scope_notice(self, language: str) -> str | None:
        if not self.scope_notice:
            return None
        return dict(self.scope_notice_i18n).get(language, self.scope_notice)


@dataclass
class ProtectedQuery:
    original_text: str
    protected_text: str
    placeholders: dict[str, str] = field(default_factory=dict)
    matched_entities: list[dict[str, str]] = field(default_factory=list)
    ambiguous_aliases: list[dict[str, object]] = field(default_factory=list)
    scope_notices: list[str] = field(default_factory=list)
    scope_entries: list[EntityEntry] = field(default_factory=list)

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
        """Locate exact token-boundary spans in `original` whose folded form matches `folded_term`.

        Uses Unicode word classes (`[^\\W_]`) so Serbian/Macedonian/Ukrainian/Albanian letters
        (including `ј ћ ђ ѓ ќ ѕ љ њ џ ї і є ґ ë ç`) never split, and keeps punctuation like `. : -`
        or numeric `/\\d+` only inside code tokens so sentence-final punctuation and `Line 3/3B`
        resolve cleanly.
        """
        # Skip already-protected placeholders (`__ENT_0__`, `__URL_0__`, `__CODE_0__`) and `[CANONICAL_ID]` brackets.
        # Keep `. : -` inside code tokens and `/\d+` only for numeric parcel fractions like `1234/1` (not `3/3B`).
        token_re = re.compile(
            r"__[A-Z]+_\d+__|\[[^\]]+\]|(?:[^\W_]|[²³])+(?:[._:-](?:[^\W_]|[²³])+|/\d+(?![^\W\d_]))*"
        )
        words = list(token_re.finditer(original))
        target_tokens = folded_term.split(" ")
        n_target = len(target_tokens)
        if n_target == 0 or len(words) < n_target:
            return []

        folded_words: list[str | None] = []
        for m in words:
            tok = m.group(0)
            if (tok.startswith("__") and tok.endswith("__")) or (tok.startswith("[") and tok.endswith("]")):
                folded_words.append(None)
            else:
                folded_words.append(fold_for_matching(tok))

        spans: list[tuple[int, int]] = []
        i = 0
        while i <= len(words) - n_target:
            window = folded_words[i : i + n_target]
            if any(w is None for w in window):
                i += 1
                continue
            if window == target_tokens:
                start = words[i].start()
                end = words[i + n_target - 1].end()
                # Skip spans already canonicalized as `Name [CANONICAL_ID]`.
                tail = original[end:]
                if re.match(r"^\s+\[[A-Za-z0-9_.:-]+\]", tail):
                    i += n_target
                    continue
                spans.append((start, end))
                i += n_target
            else:
                i += 1
        return spans

    def protect(self, text: str, *, preserve_surface: bool = False) -> ProtectedQuery:
        protected = text
        placeholders: dict[str, str] = {}
        matched: list[dict[str, str]] = []
        ambiguous: list[dict[str, object]] = []
        scope_notices: list[str] = []
        scope_entries: list[EntityEntry] = []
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

        # In outbound preserve_surface mode, protect cited document labels like `**[1] Name (loc)**` verbatim.
        if preserve_surface:
            cite_idx = 0

            def _replace_cite(match: re.Match[str]) -> str:
                nonlocal cite_idx
                token = f"__CITE_{cite_idx}__"
                placeholders[token] = match.group(0)
                cite_idx += 1
                return token

            protected = re.sub(r"\*\*\[\d+\][^*]+\*\*", _replace_cite, protected)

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
                            "prompt_i18n": dict(entry.disambiguation_prompt_i18n),
                        }
                    )
                    continue

            # Replace spans from right to left so character offsets remain valid.
            for start, end in reversed(spans):
                token = f"__ENT_{ent_idx}__"
                ent_idx += 1
                surface = protected[start:end]
                placeholders[token] = surface if preserve_surface else f"{entry.canonical_name} [{entry.canonical_id}]"
                protected = protected[:start] + token + protected[end:]

            if entry.scope_notice and entry.scope_notice not in scope_notices:
                scope_notices.append(entry.scope_notice)
                scope_entries.append(entry)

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
            scope_entries=scope_entries,
        )

    def mentions(self, text: str, entry: EntityEntry) -> bool:
        """True when `text` names `entry` by its canonical id, canonical name, or any alias."""
        return any(
            self._find_folded_spans(text, fold_for_matching(term))
            for term in (entry.canonical_id, entry.canonical_name, *entry.aliases)
            if fold_for_matching(term)
        )
