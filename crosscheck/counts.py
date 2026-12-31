"""A second way to count what changed between two versions of a text, from the stored lines of both.

It answers the question the first way (legislation.diffing) answers, by the same definitions and with none of its code:
how a block is cut into paragraphs, how a heading and its note are read, how alike two paragraphs are and which are
paired are all worked out here again, by other procedures. The definitions:

- two paragraphs are the same when they hold the same letters with their accents, digits and punctuation in the same
  order; spaces, capitals, the kind of quotation mark, and a hyphen between two letters or at the end of a word are left out;
- the number of a division belongs to the title under it, and the division is judged by that title;
- the note "(vroeger art. 3)" names the partner of its article; "(nieuw)" says that it has none in a text without notes;
- the others are paired in order: the most identical pairs, then the most pairs at least half alike (twice the longest
  sequence of words both hold, by the words of both), then the highest similarity;
- of what is left, as many as possible of those at least four fifths alike are paired in any order: they have moved.

Both ways start from the same two versions, as located by the site. Pure: two lists of blocks in, five counts out.
"""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from itertools import accumulate
from typing import NamedTuple

PAIRER = "second-count-0.2"
ALIKE, ELSEWHERE = 500, 800  # thousandths two paragraphs must be alike to be one paragraph, in order and out of it

_PLAIN = {ord(a): b for a, b in zip("’‘“”«»", "''\"\"\"\"")} | {0xAD: None, 0x2010: "-", 0x2011: "-"}


def _letters(text: str) -> str:
    """The text without the hyphens that do not count: one that follows a letter and stands before a letter, a space or the end."""
    out = []
    for n, char in enumerate(text):
        if char == "-" and n and text[n - 1].isalpha() and (n + 1 == len(text) or text[n + 1].isalpha() or text[n + 1].isspace()):
            continue
        out.append(char)
    return "".join(out)


def same(text: str) -> str:
    """The form in which two paragraphs are the same paragraph."""
    return "".join(_letters(unicodedata.normalize("NFC", text).translate(_PLAIN)).casefold().split())


def words(text: str) -> list[str]:
    text = _letters(unicodedata.normalize("NFKC", text).translate(_PLAIN)).casefold()
    return "".join(char if char.isalnum() else " " for char in text).split()


# Headings, read from left to right without a pattern.
_KIND = {"art": "article", "artikel": "article", "article": "article", "hoofdstuk": "chapter", "chapitre": "chapter", "titel": "title", "titre": "title", "boek": "book",
         "livre": "book", "afdeling": "section", "section": "section", "onderafdeling": "subsection", "sous-section": "subsection"}
_SEVERAL = {"artikelen": "article", "articles": "article"}  # in a note: "(anciens articles 7 et 8)", the first one named
_FORMER = ("vroeger", "vroegere", "ancien", "ancienne", "anciens", "anciennes")
_ORDINAL, _SUFFIX = ("er", "re", "ère"), ("bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies")
_VALUE = dict(i=1, v=5, x=10, l=50, c=100)
NEW = ("new", "")


class Heading(NamedTuple):
    name: tuple[str, str]
    former: tuple[str, str] | None  # the name the note gives, NEW for "(nieuw)"
    rest: str


def _numbered(text: str, kinds: dict[str, str] = _KIND) -> tuple[tuple[str, str], str] | None:
    """(kind, number) at the start of a text and what follows it: "Hoofdstuk IIbis (nieuw)" gives ("chapter", "2bis"), " (nieuw)"."""
    end = next((n for n, char in enumerate(text) if not (char.isalpha() or char == "-")), len(text))
    kind = kinds.get(text[:end].casefold())
    left = text[end:].removeprefix(".").lstrip()
    if kind is None or not left:
        return None
    end = next((n for n, char in enumerate(left) if not char.isalnum()), len(left))
    run, left = left[:end].casefold(), left[end:]
    size = next((n for n, char in enumerate(run) if not char.isdecimal()), len(run))
    if size:
        number, tail = run[:size], run[size:]
        if tail and tail not in _ORDINAL + _SUFFIX and not (len(tail) == 1 and tail.isascii()):
            return None
    else:
        tail = next((s for s in ("", *_ORDINAL, *_SUFFIX) if run.endswith(s) and run != s and set(run[:len(run) - len(s)]) <= set(_VALUE)), None)
        if tail is None:
            return None
        values = [_VALUE[char] for char in run[:len(run) - len(tail)]]
        number = str(sum(v if n + 1 == len(values) or v >= values[n + 1] else -v for n, v in enumerate(values)))
    if not tail:  # "Art. 3 bis"
        after = left.lstrip()
        tail = next((s for s in _ORDINAL + _SUFFIX if after[:len(s)].casefold() == s and not after[len(s):len(s) + 1].isalnum()), "")
        if tail:
            left = after[len(tail):]
    number += "" if tail in _ORDINAL else tail
    while left[:1] in tuple("./:") and left[1:2].isdecimal():
        end = next((n for n in range(1, len(left)) if not left[n].isalnum()), len(left))
        number, left = number + left[:end].casefold(), left[end:]
    return (kind, number), left


def heading(text: str) -> Heading | None:
    """The heading a paragraph opens with. A number the sentence goes on from is a reference:
    "Artikel 12 van de wet", "Hoofdstuk 4, afdeling 2, en"."""
    text = " ".join(text.split())
    found = _numbered(text) if text[:1].isupper() else None
    if found is None:
        return None
    (name, rest), former = found, None
    inside = rest.strip()[1:] if rest.strip().startswith(".") else rest.strip()
    inside = inside.lstrip()
    if inside.startswith("(") and ")" in inside:
        note, _, after = inside[1:].partition(")")
        first, _, named = note.strip().partition(" ")
        if note.strip().casefold() in ("nieuw", "nouveau", "nouvelle"):
            former, rest = NEW, after
        elif first.casefold() in _FORMER and (known := _numbered(named.strip(), _KIND | _SEVERAL)):
            former, rest = known[0], after
    rest = rest.strip(" .")
    refers = rest[:1].islower() if name[0] == "article" else rest.lstrip("–—- ")[:1].islower() or rest[:1] in (",", ";")
    return None if refers else Heading(name, former, rest)


def _bare(text: str) -> str:
    """The kind of a heading that stands alone, "" for any other text."""
    found = heading(text)
    return found.name[0] if found and not found.rest else ""


def _line(rows: list[str]) -> str:
    text = ""
    for row in rows:
        text += row if not text or text.endswith("-") else " " + row
    return text


def paragraphs(blocks: list[tuple]) -> list[str]:
    """The paragraphs of a version from its blocks (the last field of each: its text with the stored line ends). A line
    that holds only the number of an article opens a paragraph and one with only the number of a division stands alone,
    unless the line before ends in a comma or a hyphen or the line after goes on in lower case. A paragraph that goes on
    in lower case after one without closing punctuation is one with it; so is a number with what it heads."""
    pieces: list[str] = []
    for block in blocks:
        rows = [row.strip() for row in block[-1].split("\n") if row.strip()]
        piece: list[str] = []
        for n, row in enumerate(rows):
            kind = _bare(row)
            if kind and (n and rows[n - 1][-1] in ",-\u00ad\u2010\u2011" or n + 1 < len(rows) and rows[n + 1][0].islower()):
                kind = ""
            if kind and piece:
                pieces.append(_line(piece))
                piece = []
            piece.append(row)
            if kind and kind != "article":
                pieces.append(row)
                piece = []
        if piece:
            pieces.append(_line(piece))
    whole: list[str] = []
    for piece in pieces:
        if whole and piece[0].islower() and whole[-1][-1] not in ".;:!?”\"»)…":
            whole[-1] = _line([whole[-1], piece])
        else:
            whole.append(piece)
    out: list[str] = []
    waiting = ""  # the kind of the number that waits for what it heads
    for text in whole:
        if waiting == "article" or waiting and heading(text) is None and not text.casefold().startswith(("enig artikel", "article unique")):
            out[-1] += " " + text
            waiting = ""
        else:
            out.append(text)
            waiting = _bare(text)
    return out


def common(first: list[str], second: list[str]) -> int:
    """The length of the longest sequence of words both hold in order, by way of the longest rising row of places (Hunt and Szymanski)."""
    places: dict[str, list[int]] = {}
    for n in range(len(second) - 1, -1, -1):
        places.setdefault(second[n], []).append(n)
    ends: list[int] = []  # the lowest place at which a row of this length can end
    for word in first:
        for n in places.get(word, ()):
            at = bisect_left(ends, n)
            ends[at:at + 1] = [n]
    return len(ends)


def _alike(left: list[list[str]], right: list[list[str]]) -> dict[tuple[int, int], int]:
    """{(earlier, later): thousandths} for all pairs at least half alike. A paragraph is first a set of numbered words ("de" the
    first time, "de" the second time), kept as the bits of a number: what two sets share is at least their common sequence."""
    known: dict[tuple[str, int], int] = {}
    seen: dict[tuple, int | None] = {}

    def bits(own: list[str]) -> int:
        times: dict[str, int] = {}
        total = 0
        for word in own:
            times[word] = times.get(word, 0) + 1
            total |= 1 << known.setdefault((word, times[word]), len(known))
        return total

    later = [(j, own, bits(own), tuple(own)) for j, own in enumerate(right)]
    out = {}
    for i, own in enumerate(left):
        mine, key = bits(own), tuple(own)
        for j, other, theirs, other_key in later:
            size = len(own) + len(other)
            if not size or 4 * (mine & theirs).bit_count() < size:
                continue
            if (key, other_key) not in seen:
                shared = common(own, other)
                seen[key, other_key] = round(2000 * shared / size) if 4 * shared >= size else None
            if seen[key, other_key] is not None:
                out[i, j] = seen[key, other_key]
    return out


def _in_order(weights: dict[int, dict[int, int]], rows: int, columns: int) -> dict[int, int]:
    """The heaviest set of pairs that do not cross: the plain table, a row for each paragraph of the earlier version."""
    table = [[0] * (columns + 1)]
    for i in range(rows):
        row = table[-1]
        if i in weights:
            row = row.copy()
            for j, weight in weights[i].items():
                row[j + 1] = max(row[j + 1], table[-1][j] + weight)
            row = list(accumulate(row, max))
        table.append(row)
    pairs, j = {}, columns
    for i in range(rows - 1, -1, -1):
        while j and table[i + 1][j] == table[i + 1][j - 1]:
            j -= 1
        if table[i + 1][j] != table[i][j]:
            j -= 1
            pairs[i] = j
    return pairs


def most(choices: dict[int, list[int]]) -> int:
    """How many can be paired at most when each has these choices and none is taken twice (depth first, each taken place asked to give way)."""
    holder: dict[int, int] = {}
    for start in choices:
        seen: set[int] = set()
        path = [(start, iter(choices[start]))]
        chosen: list[int] = []
        while path:
            place = next((p for p in path[-1][1] if p not in seen), None)
            if place is None:
                path.pop()
                if chosen:
                    chosen.pop()
                continue
            seen.add(place)
            chosen.append(place)
            if place in holder:
                path.append((holder[place], iter(choices[holder[place]])))
                continue
            for (who, _), taken in zip(path, chosen):
                holder[taken] = who
            break
    return len(holder)


def _noted(left: list[Heading | None], right: list[Heading | None]) -> tuple[dict[int, int], set[int]]:
    """{earlier: later} for the notes that name one paragraph, and the later paragraphs marked as new."""
    notes_before = any(h.former for h in left if h)
    pairs, new = {}, set()
    for j, own in enumerate(right):
        if own is None or own.former is None:
            continue
        if own.former == NEW:
            new |= set() if notes_before else {j}
            continue
        named = [i for i, h in enumerate(left) if h and own.former == (h.former or h.name)]
        if len(named) == 1:
            pairs.setdefault(named[0], j)
    return pairs, new


def count(left: list[str], right: list[str]) -> dict[str, int]:
    """{unchanged, reworded, moved, removed, added} for the paragraphs of the earlier (left) and the later (right) version."""
    forms, heads = [[same(t) for t in side] for side in (left, right)], [[heading(t) for t in side] for side in (left, right)]
    named = [[(words(h.rest) if h and h.name[0] != "article" else []) or words(t) for t, h in zip(side, own)] for side, own in zip((left, right), heads)]
    noted, new = _noted(*heads)
    out_left, out_right = set(noted), set(noted.values()) | new
    alike = _alike(*named)
    places: dict[str, list[int]] = {}
    for j, own in enumerate(forms[1]):
        places.setdefault(own, []).append(j)
    alike |= {(i, j): 1000 for i, own in enumerate(forms[0]) for j in places.get(own, ())}
    alike = {(i, j): value for (i, j), value in alike.items() if i not in out_left and j not in out_right}
    pair = 1000 * (min(len(left), len(right)) + 1)  # more than all similarities together
    identical = pair * (min(len(left), len(right)) + 2)  # more than all pairs together
    weights: dict[int, dict[int, int]] = {}
    for (i, j), value in alike.items():
        weights.setdefault(i, {})[j] = value + pair + (identical if forms[0][i] == forms[1][j] else 0)
    order = _in_order(weights, len(left), len(right))
    taken = set(order.values())
    choices: dict[int, list[int]] = {}
    for (i, j), value in alike.items():
        if value >= ELSEWHERE and i not in order and j not in taken:
            choices.setdefault(i, []).append(j)
    moved = most(choices)
    paired = [*order.items(), *noted.items()]
    unchanged = sum(1 for i, j in paired if forms[0][i] == forms[1][j])
    return {"unchanged": unchanged, "reworded": len(paired) - unchanged, "moved": moved, "removed": len(left) - len(paired) - moved, "added": len(right) - len(paired) - moved}
