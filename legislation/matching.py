"""Which tabled amendment proposes the words that appear in a later version?

This is a comparison of texts, nothing more: it finds amendments of the same dossier whose proposed text contains
the added words or equals the changed paragraph. It does not establish that the amendment was adopted or that it
caused the change; the page that shows a match says so. Deterministic, standard library only.
"""
from __future__ import annotations

import unicodedata
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

from .notecalls import without_calls

MATCHER_VERSION = "match-0.1"  # the rule is unchanged since 0.1; ProposedIndex only prepares it for many lookups
MIN_CONTAINED = 24  # letters and digits; shorter additions ("cinq", "de") occur by chance in any amendment
SAME_PARAGRAPH = 0.9
RUN = 4  # letters in a row, for the bound in ProposedIndex._same_paragraph


def _runs(key: str) -> Counter:
    """Every sequence of RUN letters in a row of a text, counted."""
    return Counter(key[i:i + RUN] for i in range(len(key) - RUN + 1))


def squeeze(text: str) -> str:
    """Letters and digits only, lower case: immune to line-end hyphens, spacing and quotation marks."""
    text = unicodedata.normalize("NFC", without_calls(text))
    return "".join(ch for ch in text if ch.isalnum()).casefold()


@dataclass
class Match:
    amendment: object
    part: object  # the AmendmentPart whose text matched
    kind: str  # "contains" (the added words stand in the proposed text) | "paragraph" (the paragraph equals it)
    similarity: float  # for "paragraph": 0..1; for "contains": 1.0


class ProposedIndex:
    """The wording proposed by a dossier's amendments in one language, prepared once so that many changes can be looked
    up: the comparison page asks for every changed paragraph, the change inspector for one change. One rule for both."""

    def __init__(self, amendments, language: str):
        """amendments: iterable of Amendment with parts prefetched. An amendment that was not read has no proposed
        part and so matches nothing."""
        self.entries = []  # (amendment, part, squeezed text, its letters counted, a matcher with that text as its second sequence)
        self.runs = []  # per entry: its sequences of RUN letters, counted
        for amendment in amendments:
            for part in amendment.parts.all():
                if part.role != "proposed" or part.language != language:
                    continue
                key = squeeze(part.text)
                if key:
                    self.entries.append((amendment, part, key, Counter(key), SequenceMatcher(None, "", key, autojunk=False)))
                    self.runs.append(_runs(key))
        self.all = "\x00".join(entry[2] for entry in self.entries)  # one text to ask whether any entry holds given words
        self.alphabet = sorted(set(self.all) - {"\x00"})
        self.letters = [tuple(entry[3][ch] for ch in self.alphabet) for entry in self.entries]  # per entry: how often each letter
        self.by_length = sorted(range(len(self.entries)), key=lambda i: len(self.entries[i][2]))
        self.lengths = [len(self.entries[i][2]) for i in self.by_length]
        self._alike: dict[str, dict[int, float]] = {}

    def __bool__(self) -> bool:
        return bool(self.entries)

    def _same_paragraph(self, para_key: str) -> dict[int, float]:
        """{entry: similarity} for the proposed paragraphs that are at least SAME_PARAGRAPH alike. The cheap bounds
        come first (lengths, letters in common, runs of letters in common): the full comparison, which takes
        milliseconds for a long paragraph, runs for the few that pass them. No bound changes a result:
        tests.test_amendment_pages sets the index against the plain rule around the threshold."""
        if para_key not in self._alike:
            found = {}
            size = len(para_key)
            if size >= MIN_CONTAINED:
                counted = Counter(para_key)
                letters = tuple(counted[ch] for ch in self.alphabet)  # a letter no entry holds is shared with none
                runs = None
                # Only texts of about the same length can be SAME_PARAGRAPH alike: those are looked up, a little
                # widely, and the exact test on lengths follows.
                first = bisect_left(self.lengths, int(size * SAME_PARAGRAPH / (2 - SAME_PARAGRAPH)) - 1)
                last = bisect_right(self.lengths, int(size * (2 - SAME_PARAGRAPH) / SAME_PARAGRAPH) + 2)
                for i in self.by_length[first:last]:
                    key, matcher = self.entries[i][2], self.entries[i][4]
                    total = size + len(key)
                    if 2 * min(size, len(key)) < SAME_PARAGRAPH * total:
                        continue
                    # What SequenceMatcher.quick_ratio computes (the letters two texts share, whatever their order),
                    # from counts made once per text.
                    if 2 * sum(map(min, letters, self.letters[i])) < SAME_PARAGRAPH * total:
                        continue
                    if para_key == key:
                        found[i] = 1.0
                        continue
                    # The comparison matches k stretches holding M letters in all, and its ratio is 2M / total. A
                    # stretch of n letters gives n - RUN + 1 runs that both texts hold, so they share at least
                    # M - (RUN - 1) k runs; between two stretches a letter of one of the texts is unmatched, so
                    # k - 1 <= total - 2M. Together: (2 RUN - 1) M <= shared + (RUN - 1) (total + 1). A ratio of
                    # SAME_PARAGRAPH therefore needs at least this many shared runs (one more is left as margin).
                    if runs is None:
                        runs = _runs(para_key)
                    needed = ((2 * RUN - 1) * SAME_PARAGRAPH / 2 - (RUN - 1)) * total - (RUN - 1)
                    if sum((runs & self.runs[i]).values()) < needed - 1:
                        continue
                    matcher.set_seq1(para_key)
                    ratio = matcher.ratio()
                    if ratio >= SAME_PARAGRAPH:
                        found[i] = ratio
            self._alike = {para_key: found}  # the changes of one paragraph come one after another: keep the last only
        return self._alike[para_key]

    def matches(self, added: str, paragraph: str) -> list[Match]:
        """added: the words added by one change; paragraph: the whole paragraph in the later version."""
        return self.for_paragraph([added], paragraph)

    def for_paragraph(self, added: list[str], paragraph: str) -> list[Match]:
        """The amendments that match any of the changes of one paragraph: the best match of each."""
        added_keys = [key for key in (squeeze(text) for text in added) if len(key) >= MIN_CONTAINED]
        added_keys = [key for key in added_keys if key in self.all]  # most added words stand in no amendment at all
        alike = self._same_paragraph(squeeze(paragraph))
        if not added_keys and not alike:
            return []
        best: dict[int, Match] = {}
        for i, (amendment, part, key, _, _) in enumerate(self.entries):
            if any(added_key in key for added_key in added_keys):
                candidate = Match(amendment, part, "contains", 1.0)
            elif i in alike:
                candidate = Match(amendment, part, "paragraph", alike[i])
            else:
                continue
            held = best.get(id(amendment))
            if held is None or candidate.similarity > held.similarity or (candidate.kind == "contains" and held.kind != "contains"):
                best[id(amendment)] = candidate
        return sorted(best.values(), key=lambda m: (m.kind != "contains", -m.similarity, m.amendment.document.number, m.amendment.number))


def find_matches(amendments, language: str, added: str, paragraph: str) -> list[Match]:
    """amendments: iterable of Amendment with parts prefetched. added: the words added by one change;
    paragraph: the whole paragraph in the later version."""
    return ProposedIndex(amendments, language).matches(added, paragraph)


def plain(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", without_calls(text)).split())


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
