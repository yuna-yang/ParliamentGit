"""Which tabled amendment proposes the words that appear in a later version?

This is a comparison of texts, nothing more: it finds amendments of the same dossier whose proposed text contains
the added words or equals the changed paragraph. It does not establish that the amendment was adopted or that it
caused the change; the page that shows a match says so. Deterministic, standard library only.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

MATCHER_VERSION = "match-0.1"
MIN_CONTAINED = 24  # letters and digits; shorter additions ("cinq", "de") occur by chance in any amendment
SAME_PARAGRAPH = 0.9


def squeeze(text: str) -> str:
    """Letters and digits only, lower case: immune to line-end hyphens, spacing and quotation marks."""
    text = unicodedata.normalize("NFC", text)
    return "".join(ch for ch in text if ch.isalnum()).casefold()


@dataclass
class Match:
    amendment: object
    part: object  # the AmendmentPart whose text matched
    kind: str  # "contains" (the added words stand in the proposed text) | "paragraph" (the paragraph equals it)
    similarity: float  # for "paragraph": 0..1; for "contains": 1.0


def find_matches(amendments, language: str, added: str, paragraph: str) -> list[Match]:
    """amendments: iterable of Amendment with parts prefetched. added: the words added by one change;
    paragraph: the whole paragraph in the later version."""
    added_key, para_key = squeeze(added), squeeze(paragraph)
    found: list[Match] = []
    for amendment in amendments:
        best: Match | None = None
        for part in amendment.parts.all():
            if part.role != "proposed" or part.language != language:
                continue
            key = squeeze(part.text)
            if not key:
                continue
            if len(added_key) >= MIN_CONTAINED and added_key in key:
                candidate = Match(amendment, part, "contains", 1.0)
            elif len(para_key) >= MIN_CONTAINED:
                matcher = SequenceMatcher(None, para_key, key, autojunk=False)
                if matcher.quick_ratio() < SAME_PARAGRAPH:
                    continue
                ratio = matcher.ratio()
                if ratio < SAME_PARAGRAPH:
                    continue
                candidate = Match(amendment, part, "paragraph", ratio)
            else:
                continue
            if best is None or candidate.similarity > best.similarity or (candidate.kind == "contains" and best.kind != "contains"):
                best = candidate
        if best is not None:
            found.append(best)
    found.sort(key=lambda m: (m.kind != "contains", -m.similarity, m.amendment.document.number, m.amendment.number))
    return found


def plain(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def trace(stages, language: str, text: str, paragraphs_of, known: dict | None = None) -> list[dict]:
    """The same paragraph in every version: for each stage the most similar paragraph, if any is at least half alike.
    paragraphs_of(stage, language) -> [(anchor, text)] already normalised for comparison.
    known: {stage key: (anchor, text)} for the two versions being compared, taken from the comparison itself so this
    list can never contradict it ("" text = the comparison found no such paragraph there)."""
    key = squeeze(text)
    known = known or {}
    out = []
    for stage in stages:
        if stage.key in known:
            anchor, para = known[stage.key]
            if not para:
                out.append({"stage": stage, "state": "absent"})
            else:
                state = "same" if plain(para) == plain(text) else "punctuation" if squeeze(para) == key else "other-wording"
                out.append({"stage": stage, "state": state, "anchor": anchor, "text": para, "document": stage.source().document})
            continue
        if language not in stage.languages():
            out.append({"stage": stage, "state": "no-language"})
            continue
        best, best_ratio = None, 0.0
        for anchor, para in paragraphs_of(stage, language):
            pk = squeeze(para)
            if pk == key:
                best, best_ratio = (anchor, para), 1.0
                break
            matcher = SequenceMatcher(None, key, pk, autojunk=False)
            if matcher.quick_ratio() <= best_ratio:
                continue
            ratio = matcher.ratio()
            if ratio > best_ratio:
                best, best_ratio = (anchor, para), ratio
        if best is None or best_ratio < 0.5:
            out.append({"stage": stage, "state": "absent"})
        else:
            state = "same" if plain(best[1]) == plain(text) else "punctuation" if best_ratio == 1.0 else "differs"
            out.append({"stage": stage, "state": state, "anchor": best[0], "text": best[1],
                        "document": stage.source().document})
    return out
