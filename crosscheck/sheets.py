"""A second and a third count of the amendments on an amendment sheet.

The first way (legislation.amendments) reads the stored blocks of the sheet with a state machine per language column.
Here the sheet's PDF is read again with PDFium (see crosscheck.pdfwords) and the amendment headings are counted in its
text, once by the Dutch headings ("Nr. 3 van ...") and once by the French ("N° 3 de ..."): two counts that share the
file and the second reader, and nothing with the first way but the file.

Pure: page texts in, numbers out.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .pdfwords import SIGN

# 0.2: a line also ends at U+0002, PDFium's mark of a hyphen at a line end.
# 0.3: signs without a width are left out ("N° 86\u200a\u200cde M. Depoortere" on 56K1342012); a capital N is required, and
#      after the number somebody who tables an amendment, with or without "van" or "de"; both columns of a sheet may
#      print a heading in one language.
# 0.4: the sign that the second reading writes for a glyph that draws nothing is left out too ("Nr. 12\ufffc van de
#      regering" on 56K0963005), or read as a space where the line is no heading without it.
COUNTER = "heading-count-0.4"
# "Nr. 3", "N° 3", "Nr° 3", "No 3", "N 3" and "Nr. 6." In lower case it is a reference: "nr. 6 van mevrouw ..., dat".
_NUMBER = re.compile(r"^\s*N(?:[rR]\.?)?\s?[°ºo]?\s*(\d{1,4})(\.?)\s*(\S.*)$")
_DUTCH_TITLE = r"(?:de\s+)?(?:heer|heren|dames|regering|minister)\b|mevrouw\b|mevr\.|meneer\b|dhr\."
_FRENCH_TITLE = r"(?-i:MM?\.|MM?\s+(?=[A-ZÀ-Ý]))|Mmes?\b|madame\b|monsieur\b|(?:le\s+)?gouvernement\b"
_SOMEBODY = rf"(?:(?i:{_DUTCH_TITLE}|{_FRENCH_TITLE})|[A-ZÀ-Ý][a-zà-ÿ’'])"  # a title, or a word with a capital; never a day
# In this order: "Nr. 10 de heren Vereeck en Vermeersch" is Dutch, though it holds a "de".
_TABLED_BY = (
    ("nl", re.compile(rf"(?i:{_DUTCH_TITLE})")),
    ("fr", re.compile(rf"(?i:{_FRENCH_TITLE})")),
    ("nl", re.compile(rf"(?i:van)\s+(?:van\s+)?{_SOMEBODY}")),
    ("fr", re.compile(rf"(?i:de|du|des)\s+{_SOMEBODY}|[dD][’'][A-ZÀ-Ý]")),
    ("nl", re.compile(r"[A-ZÀ-Ý][a-zà-ÿ].*\s(?:c\.s\.|en consorten)\s*$")),
    ("fr", re.compile(r"[A-ZÀ-Ý][a-zà-ÿ].*\set consorts\s*$")),
)
_PREPOSITIONS = _TABLED_BY[2:4]


@dataclass(frozen=True, eq=False)  # two headings with the same words are two headings
class Heading:
    language: str  # of its wording: "nl" | "fr"
    number: int
    page: int  # from 1
    text: str


def _heading(line: str, page: int) -> Heading | None:
    m = _NUMBER.match(line)
    # Behind "Nr. 2." only a preposition makes a heading: "Nr. 2. Mevrouw Tester meent dat ..." is a numbered sentence.
    forms = [f for f in _TABLED_BY if not m[2] or f in _PREPOSITIONS] if m else []
    language = next((language for language, pattern in forms if pattern.match(m[3])), None)
    return Heading(language, int(m[1]), page, " ".join(line.split())) if language else None


def headings(pages: list[str]) -> list[Heading]:
    """The amendment headings found in the text of the pages, in printed order."""
    found = []
    for page, text in enumerate(pages, start=1):
        # PDFium writes U+0002 for a hyphen at a line end and no line end after it, so a heading after such a line
        # ("supplémen\x02Nr. 7 van de heren ...") would stand mid-line; crosscheck.pdfwords writes it as a line end, and
        # the counter ends a line there too, for a text read otherwise.
        for line in re.split(r"[\r\n\x02]+", text):
            line = "".join(ch for ch in line if unicodedata.category(ch) != "Cf")
            # The glyph that draws nothing may also be the space between two words ("mevrouw\ufffcTester").
            heading = _heading(line.replace(SIGN, ""), page) or (_heading(line.replace(SIGN, " "), page) if SIGN in line else None)
            if heading:
                found.append(heading)
    return found


def one_language(found: list[Heading]) -> list[Heading]:
    """The headings that stand in the column of the other language: of a number printed twice on one page in one
    language, and nowhere in the other, the second (56K1405010 prints "N° 99 de M. De Witte" in both columns)."""
    out = []
    for number in sorted({h.number for h in found}):
        same = [h for h in found if h.number == number]
        if len(same) == 2 and same[0].language == same[1].language and same[0].page == same[1].page:
            out.append(same[1])
    return out


def numbers(found: list[Heading]) -> dict[str, list[int]]:
    """{"nl": [...], "fr": [...]}: the numbers of the headings per language, in printed order."""
    return {language: [h.number for h in found if h.language == language] for language in ("nl", "fr")}


def heading_numbers(pages: list[str]) -> dict[str, list[int]]:
    return numbers(headings(pages))
