"""The numbers in a text that call a note at the foot of the page ("Enabel8", "initiative;5").

A raised number touches the word before it in the stored text, so "Enabel8" in one version and "Enabel3" in another would
be a change of wording. The notes of a page say which numbers can be calls. In the paragraphs of a version a call is
written as printed, raised, behind a word joiner (CALL); the comparison passes over it. Nothing else is altered.
"""
from __future__ import annotations

import re
from collections import Counter

from .pdftext import FOOTNOTE

_JOINER = "\u2060"  # written nowhere else, so a raised figure of the text itself ("m²") is never taken for a call
_RAISED = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
CALL = re.compile(f"{_JOINER}[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_NUMBERED = re.compile(r"^\s*[(\[]?(\d{1,3})(?![\d.,/°%])", re.MULTILINE)  # what a line of a note opens with
_LETTER = r"[^\W\d_\u00b2\u00b3\u00b9\u2070-\u209f]"
_HOST = re.compile(_LETTER + r"+$")
_UNIT = re.compile(r"[kcdmh]?m|[^\W\d_]*[a-z]?(?<![A-Z])(?:CO|NO|SO|PM|CH|NH|SF)")
_ENDS = r"(?![\w°%]|[.,/:]\d)"
_MONTH = re.compile(r"\b(?:januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|janvier|février|mars|avril|mai|juin|juillet|août"
                    r"|septembre|octobre|novembre|décembre)\s+(?:19|20)\d\d$", re.IGNORECASE)
# A number glued to one of these is the number of the thing ("artikel5", a space lost in print), or cannot be told from it.
_NUMBERED_THINGS = frozenset("""artikel artikelen article articles art hoofdstuk chapitre titel titre boek livre afdeling section onderafdeling bijlage bijlagen annexe annexes
    punt punten point points lid alinéa alinéas paragraaf paragraphe deel partie tabel tableau nr no euro""".split())
_GLUED = re.compile(rf"(?<!\w){_LETTER}+\d{{1,3}}(?!\w)")


class _Document:
    """What a document says about its own words: which of them it prints with a number where no note has that number."""

    def __init__(self, blocks):
        self.notes: dict[int, set[str]] = {}
        for b in blocks:
            if b.role == FOOTNOTE:
                self.notes.setdefault(b.page, set()).update(_NUMBERED.findall(b.text))
        text = [b for b in blocks if b.role != FOOTNOTE] if self.notes else []
        self.names = {found for b in text for found in _GLUED.findall(b.text) if re.search(r"\d+$", found)[0] not in self.notes.get(b.page, ())}
        self._text = "\n".join(b.text for b in text)
        self._printed = Counter((b.page, b.language, found) for b in text for found in re.findall(r"\d+", b.text))

    def calls(self, b, before: str, number: str) -> bool:
        """Whether a number behind this text is set as a call is: against a word, a closing mark, a date, or a stop behind a
        word or such a mark. Not against a unit or formula, a word that is numbered itself ("artikel5"), a word the
        document prints with this number where no such note stands ("NIS2"), or an abbreviation it never prints without,
        unless the number stands nowhere else on that page: then the note is called here."""
        last = before[-1:]
        if last in tuple(";:,!?."):
            host = _HOST.search(before[:-1])
            return before[-2:-1] in tuple("”»\"')]") or host is not None and (last != "." or len(host[0]) > 3)
        if last in tuple("”»\"')]"):
            return bool(before[-2:-1].strip())
        if last.isdigit():
            return bool(_MONTH.search(before))
        host = _HOST.search(before)
        if host is None:
            return False
        if host[0] == "s" and before[-2:-1] in tuple("’'"):
            return True
        if len(host[0]) < 2 or _UNIT.fullmatch(host[0]) or host[0].casefold() in _NUMBERED_THINGS or host[0] + number in self.names:
            return False
        return not host[0][-1].isupper() or self._printed[b.page, b.language, number] == 1 or re.search(rf"(?<!\w){host[0]}(?!\w)", self._text) is not None


def calls_of(blocks) -> dict[str, set[tuple[str, str]]]:
    """{anchor: (what the call touches, its number)}, from the blocks of a whole document (text and footnotes). A number is a
    call when a note on its page has it and the text of one language is set against it in one place; with two such
    places it cannot be told which is the call, and both are left as they are."""
    document = _Document(blocks)
    places: dict[tuple, list[tuple]] = {}
    for b in blocks:
        for number in document.notes.get(b.page, ()) if b.role != FOOTNOTE else ():
            for at in re.finditer(r"(?<=\S)" + number + _ENDS, b.text):
                if document.calls(b, b.text[:at.start()], number):
                    places.setdefault((b.page, b.language, number), []).append((b.anchor, re.search(r"\S{1,12}$", b.text[:at.start()])[0]))
    found: dict[str, set[tuple[str, str]]] = {}
    for (_, _, number), there in places.items():
        if len(there) == 1:
            found.setdefault(there[0][0], set()).add((there[0][1], number))
    return found


def raise_calls(text: str, calls) -> str:
    for touched, number in calls:
        text = re.sub(re.escape(touched + number) + _ENDS, lambda _: touched + _JOINER + number.translate(_RAISED), text)
    return text


def without_calls(text: str) -> str:
    return CALL.sub("", text)
