"""A second and a third count of the amendments on an amendment sheet.

The first way (legislation.amendments) reads the stored blocks of the sheet with a state machine per language column.
Here the sheet's PDF is read again with PDFium (see crosscheck.pdfwords) and the amendment headings are counted in its
text, once by the Dutch headings ("Nr. 3 van ...") and once by the French ("N° 3 de ..."): two counts that share the
file and the second reader, and nothing with the first way but the file.

Pure: page texts in, numbers out.
"""
from __future__ import annotations

import re

COUNTER = "heading-count-0.2"  # 0.2: a line also ends at U+0002, PDFium's mark of a hyphen at a line end
# "Nr. 38 van 27 juli 1967" is the number of a royal decree: a heading names persons after "van" or "de", never a
# day. The sign after the N is printed as "N°", "No", "Nr°" or left out ("N 12 de M. ..."), so it is not required.
_DUTCH = re.compile(r"^\s*Nr\.?\s*(\d{1,4})\s+van\s+(?!\d)", re.IGNORECASE)
_FRENCH = re.compile(r"^\s*Nr?\.?\s?[°ºo]?\s*(\d{1,4})\s+(?:(?:de|du|des)\s+(?!\d)|d[’'])", re.IGNORECASE)


def heading_numbers(pages: list[str]) -> dict[str, list[int]]:
    """{"nl": [...], "fr": [...]}: the numbers of the amendment headings found in each language, in printed order."""
    found: dict[str, list[int]] = {"nl": [], "fr": []}
    for text in pages:
        # PDFium writes U+0002 for a hyphen at a line end and no line end after it, so a heading after such a line
        # ("supplémen\x02Nr. 7 van de heren ...") would stand mid-line; crosscheck.pdfwords writes it as a line end, and
        # the counter ends a line there too, for a text read otherwise.
        for line in re.split(r"[\r\n\x02]+", text):
            dutch, french = _DUTCH.match(line), _FRENCH.match(line)
            if dutch:
                found["nl"].append(int(dutch.group(1)))
            elif french:
                found["fr"].append(int(french.group(1)))
    return found
