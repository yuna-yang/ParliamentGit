"""A second way to count what changed between two versions of a text.

The first way (legislation.diffing) reads both versions in order: it aligns the paragraphs as two sequences and pairs
what stands between identical stretches, in order. This way ignores the order: a paragraph is unchanged when the
other version holds the same paragraph (hyphens at line ends, the kind of quotation mark and spaces aside), wherever it stands; of the rest, a paragraph is
reworded when the other version holds an unpaired paragraph that shares at least half of its words (best pairs
first); the others are removed or added.

Leaving the order out can only find more pairs, never fewer, so this way gives the most paragraphs that can be
unchanged and the most that can be unchanged or reworded. A first count far below it means paragraphs that moved, or
an alignment that slipped. Both ways count the same paragraphs (the two versions as located and cut into paragraphs
by the site): what differs is how they are paired.

Pure: two lists of paragraph texts in, four counts out.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

PAIRER = "unordered-pairs-0.1"
ALIKE = 0.5  # share of words two paragraphs must have in common to be one paragraph reworded


_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "«": '"', "»": '"'})
_LINE_HYPHEN = re.compile(r"(?<=[^\W\d_])[-\u2010\u2011](?=[^\W\d_]|\s|$)")


def _same(text: str) -> str:
    """The form in which two paragraphs are the same paragraph, as the comparison page states it: a hyphen inside or
    at the end of a word (a word split at a line end), the kind of quotation mark and the spaces do not count;
    letters, their case, digits and punctuation do."""
    text = unicodedata.normalize("NFC", text).replace("\u00ad", "").translate(_QUOTES)
    return "".join(_LINE_HYPHEN.sub("", text).split())


def _bag(text: str) -> Counter:
    return Counter(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def _alike(a: Counter, b: Counter) -> float:
    size = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / size if size else 0.0


def count_unordered(left: list[str], right: list[str]) -> dict:
    """{unchanged, reworded, removed, added} for the earlier (left) and the later (right) version."""
    have, other = Counter(_same(t) for t in left), Counter(_same(t) for t in right)
    same = have & other
    unchanged = sum(same.values())
    spare_left, spare_right = Counter(same), Counter(same)
    rest_left, rest_right = [], []
    for texts, spare, rest in ((left, spare_left, rest_left), (right, spare_right, rest_right)):
        for text in texts:
            key = _same(text)
            if spare[key]:
                spare[key] -= 1
            else:
                rest.append(_bag(text))
    pairs = sorted(((score, i, j) for i, a in enumerate(rest_left) for j, b in enumerate(rest_right)
                    if (score := _alike(a, b)) >= ALIKE), key=lambda p: (-p[0], p[1], p[2]))
    used_left, used_right = set(), set()
    for _, i, j in pairs:
        if i not in used_left and j not in used_right:
            used_left.add(i)
            used_right.add(j)
    reworded = len(used_left)
    return {"unchanged": unchanged, "reworded": reworded, "removed": len(rest_left) - reworded, "added": len(rest_right) - reworded}
