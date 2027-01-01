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
_HOST = re.compile(_LETTER + r"+\Z")
_UNIT = re.compile(r"[kcdmh]?m|[^\W\d_]*[a-z]?(?<![A-Z])(?:CO|NO|SO|PM|CH|NH|SF)")
_ENDS = r"(?![\w°%]|[.,/:]\d)"
_MONTH = re.compile(r"\b(?:januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|janvier|février|mars|avril|mai|juin|juillet|août"
                    r"|septembre|octobre|novembre|décembre)\s+(?:19|20)\d\d\Z", re.IGNORECASE)
# A number glued to one of these is the number of the thing ("artikel5", a space lost in print), or cannot be told from it.
_NUMBERED_THINGS = frozenset("""artikel artikelen article articles art hoofdstuk chapitre titel titre boek livre afdeling section onderafdeling bijlage bijlagen annexe annexes
    punt punten point points lid alinéa alinéas paragraaf paragraphe deel partie tabel tableau nr no euro""".split())
_ACT = re.compile(r"(?<!\d)(?<!\d/)(?:(?:19|20)\d\d/\d{3,4}|\d{1,4}/(?:19|20)\d\d)\Z")  # "2016/679", "575/2013", the number of an act of the Union
_ELIDED = re.compile(r"(?:(?<![^\W\d_])[^\W\d_]|qu|aujourd)\Z", re.IGNORECASE)  # "d'1 million", "qu’1 an": no closing mark
_MINUTES = re.compile(r"°\s?\d+\Z")  # "51°35’12”"
_GOES_ON = re.compile(r"\s*(?:[,;§]|[a-zà-öø-ÿœ])")  # "bedoeld in artikel.2, § 1": no sentence ended at that stop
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

    @staticmethod
    def _closed(before: str) -> bool:
        """Whether the text ends in a closing mark with something in front of it; French sets a space before "»"."""
        last, rest = before[-1:], before[:-1]
        if last in ("'", '"') and rest[-1:] in tuple("([{«“„‘"):
            return False
        if last in ("’", "'"):
            return bool(rest[-1:].strip()) and not _ELIDED.search(rest) and not _MINUTES.search(rest)
        return last == "»" and bool(rest.strip()) or last in tuple("”\")]") and bool(rest[-1:].strip())

    def calls(self, b, before: str, number: str, after: str) -> bool | None:
        """Whether a number behind this text is set as a call is: against a word, a closing mark, a date, an act the document
        prints without it ("2016/679"), or a stop behind a word, a date or such a mark. Not against a unit or formula, a word
        that is numbered itself ("artikel5"), a word the document prints with this number where no such note stands
        ("NIS2"), or an abbreviation it never prints without, unless the number stands nowhere else on that page: then the
        note is called here. None where it may be one and nothing tells: a figure too many in the number of an act, a word and a full
        stop before a sentence that goes on. after: what follows."""
        last = before[-1:]
        if last in tuple(";:,!?."):
            rest = before[:-1]
            host = _HOST.search(rest)
            if host is None:
                return self._closed(rest) or bool(_MONTH.search(rest))
            if rest[:host.start()][-1:].isdecimal():  # "1er,2"
                return False
            if last != ".":
                return True
            if len(host[0]) <= 3 or host[0][-1].isupper():  # "INSP.3"
                return False
            return None if _GOES_ON.match(after) else True
        if self._closed(before):
            return True
        if last.isdigit():
            if _MONTH.search(before):
                return True
            act = _ACT.search(before)
            if act is None:
                return False
            if re.search(rf"(?<!\d)(?<!\d/){act[0]}(?!/?\d)", self._text):
                return True
            return False if re.search(r"/\d{3}\Z", act[0]) else None  # "2016/6791" is an act as often as 2016/679 with a call
        host = _HOST.search(before)
        if host is None:
            return False
        if host[0] == "s" and before[-2:-1] in tuple("’'"):
            return True
        if len(host[0]) < 2 or _UNIT.fullmatch(host[0]) or host[0].casefold() in _NUMBERED_THINGS or host[0] + number in self.names:
            return False
        return not host[0][-1].isupper() or self._printed[b.page, b.language, number] == 1 or re.search(rf"(?<!\w){host[0]}(?!\w)", self._text) is not None


def calls_of(blocks) -> dict[str, set[tuple[str, str, int]]]:
    """{anchor: (what the call touches, its number, how many times that stands before it in the block)}, from the blocks of a whole document (text and footnotes). A number is a
    call when a note on its page has it and the text of one language is set against it in one place; with two such
    places it cannot be told which is the call, and both are left as they are. A block without a language stands in both."""
    document = _Document(blocks)
    places: dict[tuple, list[tuple]] = {}
    for b in blocks:
        for number in document.notes.get(b.page, ()) if b.role != FOOTNOTE else ():
            for at in re.finditer(r"(?<=\S)" + number + _ENDS, b.text):
                before = b.text[:at.start()]
                called = document.calls(b, before, number, b.text[at.end():])
                if called is not False:
                    places.setdefault((b.page, number), []).append((b.language, called, b.anchor, _touched(before), before))
    found: dict[str, set[tuple[str, str]]] = {}
    for (_, number), there in places.items():
        for language, called, anchor, touched, before in there:
            if called and sum("und" in (language, other) or other == language for other, *_ in there) == 1:
                found.setdefault(anchor, set()).add((touched, number, len(_standing(touched, number).findall(before + number)) - 1))
    return found


def _touched(before: str) -> str:
    return re.search(r"\S{1,12}\Z", before)[0]


def _standing(touched: str, number: str) -> re.Pattern:
    return re.compile(re.escape(touched) + f"(?={number}{_ENDS})")


def raise_calls(text: str, calls) -> str:
    """The text with its calls raised. All are found before any is written: one can stand in what the next one touches (".”8”9")."""
    found = {}
    for touched, number, nth in calls:
        places = [at.end() for at in _standing(touched, number).finditer(text)]
        if nth < len(places):
            found[places[nth]] = number
    for at in sorted(found, reverse=True):
        text = text[:at] + _JOINER + found[at].translate(_RAISED) + text[at + len(found[at]):]
    return text


def without_calls(text: str) -> str:
    return CALL.sub("", text)
