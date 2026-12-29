"""A second way to find the parts of a government bill's main document: the bookmarks of its PDF.

The first way (legislation.sections) reads the headings printed in the text. The Chamber's typesetting leaves a
bookmark on the first page of every source file a government bill is put together from, named after the part:
"56K1001001(W1001_AVP)" the preliminary draft, "..._RVS" the opinion of the Council of State, "..._PRJ" the bill. This
module reads those names and nothing of the text.

Three parts are compared: the preliminary draft, the opinion and the bill. The bookmark of the memorandum ("MEM") is
set on the first page of the file, the cover, and the heading of the memorandum stands some pages further: they cannot
be compared. Bookmarks do not tell the commentary on the articles from the rest of the memorandum, and the bookmarks of
impact analyses, coordinated texts and annexes are named in too many ways to be read.

Pure: bookmarks in, pages out.
"""
from __future__ import annotations

import re

from .bounds import NoAnswer

PARTS = "bookmark-parts-0.2"  # 0.2: the bookmarks of a second copy of the document are left out (PDF-8)
# The names the typesetting gives to the three parts, with the kind legislation.sections gives the same part.
NAMES = {"AVP": "preliminary-draft", "RVS": "opinion", "PRJ": "bill", "PJL": "bill"}
COMPARED = ("preliminary-draft", "opinion", "bill")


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
