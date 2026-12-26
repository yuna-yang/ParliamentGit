"""A second reading of the votes of a plenary report, written apart from proceedings.votereader.

The first way parses the file into paragraphs with an HTML parser and walks them with a state machine. Here the file
is one string: block tags become line ends, every other tag is dropped, and regular expressions find the vote markers
of the body, the headings of the lists in the annex, and the figures printed after the labels. The two ways share
the stored file and nothing else: not the parser, not the paragraphs, not a line of code.

Pure: bytes in, numbers out. No name is returned, only how many are printed under each answer.
"""
from __future__ import annotations

import html
import re

COUNTER = "vote-count-0.1"

_DROP = re.compile(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->")
_BLOCK = re.compile(r"(?i)</?(?:p|h[1-6]|td|th|tr|table|div|br|li|body)\b[^>]*>")
_TAG = re.compile(r"<[^>]*>")
_MARK = re.compile(r"^\(Stemming/vote (\d+)\)$", re.I)
_LIST = re.compile(r"^(?:Vote nominatif - Naamstemming|Naamstemming - Vote nominatif): ?(\d+)$", re.I)
_TALLY = re.compile(r"^Elektronische telling [–\-] comptage [ée]lectronique: ?(\d+)$", re.I)
_TOLD = re.compile(r"^(?:Uitslag van de telling: (\d+) leden hebben JA geantwoord|R[ée]sultat du comptage: (\d+) membres ont r[ée]pondu OUI)\.?$", re.I)
_PAIRS = (("yes", {"ja", "oui"}), ("no", {"nee", "non"}), ("abstain", {"onthoudingen", "abstentions"}))
_EVERY_LABEL = {"ja", "oui", "nee", "non", "onthoudingen", "abstentions", "totaal", "total"}


class SecondReadError(ValueError):
    """The file gives no text to count in."""


def lines(raw: bytes, encoding: str) -> list[str]:
    """The text of the file as lines, one per block of the page."""
    try:
        text = raw.decode(encoding)
    except (LookupError, UnicodeDecodeError) as exc:
        raise SecondReadError(f"cannot decode the file as {encoding!r}: {exc}") from exc
    start = re.search(r"(?i)<body\b", text)
    text = _DROP.sub(" ", text[start.start():] if start else text)
    text = _TAG.sub("", _BLOCK.sub("\x00", text.replace("\r", " ").replace("\n", " ")))
    out = [" ".join(html.unescape(part).replace("\xa0", " ").replace("\xad", "").split()) for part in text.split("\x00")]
    out = [line for line in out if line]
    if len(out) < 10:
        raise SecondReadError("the file holds almost no text")
    return out


def _figure(rows: list[str], at: int, labels: set) -> tuple[list[int] | None, int]:
    """The numbers printed between the two labels of one answer from line `at` ("Ja", "84", "138", "54", "Oui"):
    (numbers or None, lines used)."""
    if at >= len(rows) or rows[at].lower() not in labels:
        return None, 0
    numbers, pos = [], at + 1
    while pos < len(rows) and rows[pos].isascii() and rows[pos].isdigit():
        numbers.append(int(rows[pos]))
        pos += 1
    if not numbers or pos >= len(rows) or rows[pos].lower() not in labels:
        return None, 0
    return numbers, pos + 1 - at


def count(raw: bytes, encoding: str) -> dict:
    """{"markers": distinct vote numbers marked in the body, in order of first appearance,
        "lists": vote numbers headed in the annex, in printed order,
        "at_vote": {number: [yes, no, abstain]} printed after a marker (an electronic count gives [yes, None, None]),
        "in_annex": {number: [yes, no, abstain]} printed with the lists (an electronic count gives [yes, None, None]),
        "names": {number: [names under yes, under no, under abstain]} counted between the labels}."""
    rows = lines(raw, encoding)
    first_list = next((i for i, row in enumerate(rows) if _LIST.match(row) or _TALLY.match(row)), len(rows))
    out = {"markers": [], "lists": [], "at_vote": {}, "in_annex": {}, "names": {}}
    for i, row in enumerate(rows[:first_list]):
        m = _MARK.match(row)
        if m is None:
            continue
        number = int(m.group(1))
        if number not in out["markers"]:
            out["markers"].append(number)
        pos = i + 1
        if rows[pos : pos + 3] == ["N", "Tot.", "F"]:  # counts per language group: the middle column is everyone
            pos += 3
        triple = []
        for _, labels in _PAIRS:
            numbers, used = _figure(rows, pos, labels)
            if numbers is None or len(numbers) not in (1, 3):
                break
            triple.append(numbers[len(numbers) // 2])
            pos += used
        told = _TOLD.match(rows[i + 1]) if i + 1 < len(rows) else None
        if len(triple) == 3:
            out["at_vote"].setdefault(number, triple)
        elif told:
            out["at_vote"].setdefault(number, [int(told.group(1) or told.group(2)), None, None])
    i = first_list
    while i < len(rows):
        named, tally = _LIST.match(rows[i]), _TALLY.match(rows[i])
        i += 1
        if not (named or tally):
            continue
        number = int((named or tally).group(1))
        out["lists"].append(number)
        if tally:
            numbers, _ = _figure(rows, i, _PAIRS[0][1])
            out["in_annex"].setdefault(number, [numbers[0] if numbers and len(numbers) == 1 else None, None, None])
            continue
        printed, counted, pos = [], [], i
        for _, labels in _PAIRS:
            numbers, used = _figure(rows, pos, labels)
            if numbers is None or len(numbers) != 1:
                break
            printed.append(numbers[0])
            pos += used
            listed = 0
            while pos < len(rows) and rows[pos].lower() not in _EVERY_LABEL and not _LIST.match(rows[pos]) and not _TALLY.match(rows[pos]):
                listed += sum(1 for name in rows[pos].split(",") if name.strip())
                pos += 1
            counted.append(listed)
        if len(printed) == 3:
            out["in_annex"].setdefault(number, printed)
            out["names"].setdefault(number, counted)
    return out
