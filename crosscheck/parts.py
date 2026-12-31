"""A second way to find the parts of a government bill's main document: the bookmarks of its PDF.

The first way (legislation.sections) reads the headings printed in the text. The Chamber's typesetting leaves a
bookmark on the first page of every source file a government bill is put together from, named after the part:
"56K1001001(W1001_AVP)" the preliminary draft, "..._RVS" the opinion of the Council of State, "..._PRJ" the bill. This
module reads those names and nothing of the text.

Three parts are compared: the preliminary draft, the opinion and the bill. The bookmark of the memorandum ("MEM") is
set on the first page of the file, the cover, and the heading of the memorandum stands some pages further: they cannot
be compared. Bookmarks do not tell the commentary on the articles from the rest of the memorandum, and the bookmarks of
impact analyses, coordinated texts and annexes are named in too many ways to be read.

A bookmark stands on the first page of a file, and one file can print two parts of a kind: "VOORONTWERP VAN WET (2)" under the
bookmark of the first draft. `further_parts` tells such a heading, by its printed number, from one that is a mistake.

Pure: bookmarks in, pages out.
"""
from __future__ import annotations

import re

from .bounds import NoAnswer

PARTS = "bookmark-parts-0.2"  # 0.2: the bookmarks of a second copy of the document are left out (PDF-8)
# The names the typesetting gives to the three parts, with the kind legislation.sections gives the same part.
NAMES = {"AVP": "preliminary-draft", "RVS": "opinion", "PRJ": "bill", "PJL": "bill"}
COMPARED = ("preliminary-draft", "opinion", "bill")
# The number a heading prints for its part: in brackets, or for a draft also bare behind its words ("VOORONTWERP VAN WET 2").
_NUMBER = re.compile(r"\((\d{1,2}|[ivx]{1,4})\)", re.IGNORECASE)
_DRAFT_NUMBER = re.compile(r"\b(?:van (?:bijzondere )?wet|de loi(?: spéciale)?) (\d{1,2}|[ivx]{1,4})(?= |$)", re.IGNORECASE)
_FILE = re.compile(r"\(\w+_\w")  # "56K1379001(W1379_RIA)": the first page of a source file; "_Hlk208829129" and "lt_pId008" are marks inside one


def bookmark_parts(bookmarks: list[tuple[str, int | None]]) -> dict[str, list[int]]:
    """{kind: pages (from 1) on which a part of that kind starts} from the bookmarks of a PDF, as (title, page index
    from 0). A part in several files ("AVP_1", "AVP_2", "RVS1") gives several pages. Raises NoAnswer when the file has
    no bookmark or none names one of the three parts."""
    if not bookmarks:
        raise NoAnswer("the PDF has no bookmarks")
    found: dict[str, set[int]] = {}
    for title, index in bookmarks:
        if index is None:
            continue
        names = [re.sub(r"\d+$", "", name) for name in re.split(r"[^A-Za-z0-9]+", title.upper()) if name]
        if any(name.startswith(("ANN", "BIJL")) for name in names):  # an annex of a part has a bookmark of its own
            continue
        for name in names:
            if name in NAMES:
                found.setdefault(NAMES[name], set()).add(index + 1)
    if not found:
        raise NoAnswer("no bookmark of the PDF names a preliminary draft (AVP), an opinion (RVS) or a bill (PRJ)")
    return {kind: sorted(pages) for kind, pages in found.items()}


def file_pages(bookmarks: list[tuple[str, int | None]]) -> set[int]:
    """The pages (from 1) on which a source file of any kind starts: also the impact analysis, the coordinated text, an annex."""
    return {index + 1 for title, index in bookmarks if index is not None and _FILE.search(title)}


def _printed_number(kind: str, heading: str) -> int:
    """The number a heading gives its part; 1 when it prints none."""
    match = _NUMBER.search(heading) or (_DRAFT_NUMBER.search(heading) if kind == "preliminary-draft" else None)
    if match is None:
        return 1
    if match[1].isdigit():
        return int(match[1])
    values = [{"i": 1, "v": 5, "x": 10}[letter] for letter in match[1].lower()]
    return sum(-value if value < after else value for value, after in zip(values, values[1:] + [0]))


def further_parts(headed: dict[str, list[tuple[int, str]]], marked: dict[str, list[int]], files: set[int]) -> dict[str, list[int]]:
    """{kind: pages} of the headings that number the next part of their kind ("(2)" after one with "(1)" or no number)
    and stand in a file that a bookmark of that kind opens, before any other file starts. headed: (page, heading as printed)."""
    opened = files | {page for pages in marked.values() for page in pages}
    found: dict[str, list[int]] = {}
    for kind, headings in headed.items():
        number = 0
        for page, heading in sorted(headings):
            before, number = number, _printed_number(kind, heading)
            file = max((p for p in opened if p < page), default=None)
            if page not in opened and before and number == before + 1 and file in marked.get(kind, ()):
                found.setdefault(kind, []).append(page)
    return found
