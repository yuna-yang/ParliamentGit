"""The numbers in a text that call a note at the foot of the page ("Enabel8", "initiative;5").

A raised number touches the word before it in the stored text, so "Enabel8" in one version and "Enabel3" in another would
be a change of wording. The notes of a page say which numbers can be calls. In the paragraphs of a version a call is
written as printed, raised, behind a word joiner (CALL); the comparison passes over it. Nothing else is altered.
"""
from __future__ import annotations

import re

from .pdftext import FOOTNOTE

_JOINER = "\u2060"  # written nowhere else, so a raised figure of the text itself ("m²") is never taken for a call
_RAISED = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
CALL = re.compile(f"{_JOINER}[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_NUMBERED = re.compile(r"^\s*[(\[]?(\d{1,3})(?![\d.,/°%])", re.MULTILINE)  # what a line of a note opens with
_L = r"[^\W\d_]"
# What a call touches: a word of two letters or more that is no unit or formula ("UAV’s" is one), a year, a closing mark, or
# a stop behind a word or such a mark; a full stop only behind a longer word ("Art.5"). What follows must end the number.
_TOUCHED = (rf"(?:(?<={_L}{_L})(?<!\b[kcdmh]m)(?<!\b(?:CO|NO|SO|PM|CH))|(?<=[’']s)|(?<=(?<!\w)(?:19|20)\d\d)|(?<=\S[”»\"')\]])|(?<={_L}[;:,!?])|(?<={_L}{{4}}\.)|(?<=[”»\"')\]][;:,.]))")
_ENDS = r"(?![\w°%]|[.,/:]\d)"


def _call(number: str) -> re.Pattern:
    return re.compile(_TOUCHED + number + _ENDS)


def calls_of(blocks) -> dict[str, set[str]]:
    """{anchor: numbers that call a note there}, from the blocks of a whole document (text and footnotes). A number is a
    call when a note on its page has it and the text of one language touches a word with it once; with two such places
    ("NIS2" and a call 2) it cannot be told which is the call, and both are left as they are."""
    notes: dict[int, set[str]] = {}
    for b in blocks:
        if b.role == FOOTNOTE:
            notes.setdefault(b.page, set()).update(_NUMBERED.findall(b.text))
    places: dict[tuple, list[str]] = {}
    for b in blocks:
        if b.role != FOOTNOTE:
            for number in notes.get(b.page, ()):
                places.setdefault((b.page, b.language, number), []).extend([b.anchor] * len(_call(number).findall(b.text)))
    found: dict[str, set[str]] = {}
    for (_, _, number), anchors in places.items():
        if len(anchors) == 1:
            found.setdefault(anchors[0], set()).add(number)
    return found


def raise_calls(text: str, numbers: set[str]) -> str:
    for number in numbers:
        text = _call(number).sub(_JOINER + number.translate(_RAISED), text)
    return text


def without_calls(text: str) -> str:
    return CALL.sub("", text)
