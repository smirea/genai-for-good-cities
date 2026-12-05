# SPDX-License-Identifier: Apache-2.0
"""Fixed answer chrome for the zero-GPU local-grounded synthesizer, per supported UI language.

Only scaffolding lives here (headings and notices). Every substantive sentence in a local answer is
quoted from a retrieved source, so nothing here may state a municipal fact.
"""
from __future__ import annotations

ANSWER_COPY: dict[str, dict[str, str]] = {
    "en": {
        "clarify": "Clarification needed before retrieving municipal evidence — ambiguous reference detected:",
        "evidence": "Supporting evidence",
        "scope": "Scope boundary",
        "disambiguation": "Disambiguation",
        "edition": "Edition notice",
        "superseded": "{name} ({id}) is superseded; the current edition is {current}.",
        "language_note": "",
        "mixed_note": "",
    },
    "uk": {
        "clarify": "Перш ніж шукати муніципальні джерела, уточніть запит — виявлено неоднозначне посилання:",
        "evidence": "Джерела",
        "scope": "Межі консультації",
        "disambiguation": "Потрібне уточнення",
        "edition": "Чинна редакція",
        "superseded": "{name} ({id}) втратив чинність; чинна редакція — {current}.",
        "language_note": "Відповідь наведено англійською мовою з першоджерела: для автоматичного перекладу потрібна підключена мовна модель.",
        "mixed_note": "Частину джерел наведено англійською мовою (SSOT).",
    },
    "sq": {
        "clarify": "Kërkohet sqarim para kërkimit të provave komunale — u gjet një referencë e paqartë:",
        "evidence": "Prova mbështetëse",
        "scope": "Kufiri i fushës",
        "disambiguation": "Kërkohet sqarim",
        "edition": "Botimi në fuqi",
        "superseded": "{name} ({id}) është zëvendësuar; botimi në fuqi është {current}.",
        "language_note": "Përgjigjja shfaqet në anglisht nga burimi SSOT: përkthimi automatik kërkon një model gjuhësor të lidhur.",
        "mixed_note": "Disa burime shfaqen në anglisht (SSOT).",
    },
    "sr": {
        "clarify": "Потребно је појашњење пре претраге општинских доказа — пронађена је двосмислена референца:",
        "evidence": "Пратећи докази",
        "scope": "Граница обима",
        "disambiguation": "Потребно појашњење",
        "edition": "Важеће издање",
        "superseded": "{name} ({id}) је замењен; важеће издање је {current}.",
        "language_note": "Одговор је приказан на енглеском из SSOT извора: аутоматски превод захтева повезан језички модел.",
        "mixed_note": "Део извора је приказан на енглеском (SSOT).",
    },
    "mk": {
        "clarify": "Потребно е појаснување пред пребарување на општинските докази — пронајдена е двосмислена референца:",
        "evidence": "Поткрепувачки докази",
        "scope": "Граница на опфатот",
        "disambiguation": "Потребно е појаснување",
        "edition": "Важечко издание",
        "superseded": "{name} ({id}) е заменет; важечкото издание е {current}.",
        "language_note": "Одговорот е прикажан на англиски од SSOT изворот: автоматскиот превод бара поврзан јазичен модел.",
        "mixed_note": "Дел од изворите се прикажани на англиски (SSOT).",
    },
}


def answer_copy(language: str) -> dict[str, str]:
    return ANSWER_COPY.get(language, ANSWER_COPY["en"])


_LANGUAGE_NOTES = {copy["language_note"] for copy in ANSWER_COPY.values() if copy["language_note"]} | {
    copy["mixed_note"] for copy in ANSWER_COPY.values() if copy["mixed_note"]
}


def is_language_note(line: str) -> bool:
    """True for the fixed language-fallback notice lines, which carry no municipal content."""
    return line.strip().strip("_").strip() in _LANGUAGE_NOTES
