"""Reader of the Chamber's list of the integral reports of the plenary sittings of one legislature.

The page prints one table row per sitting: the number of the report ("0159"), the day and part of the day
("donderdag PM"), the date in Dutch ("17 december 2026"), links to the printed brochure and to the HTML text, and the
state of the report ("definitieve versie", "voorlopige versie", "nog niet beschikbaar"), all measured on the list of
legislature 56 on 2026-12-26 (159 rows).

Pure: bytes in, rows out. The list is refused whole when a row cannot be read: a list with holes would make the bulk
step skip sittings without saying so.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from lxml import html as lxml_html

from .report import _MONTHS_NL, _norm

LIST_URL = ("https://www.dekamer.be/kvvcr/showpage.cfm?section=/cricra&language=nl&cfm=dcricra.cfm?type=plen&cricra=cri&count=all"
            "&legislat={legislature}")
REPORT_URL = "https://www.dekamer.be/doc/PCRI/html/{legislature}/ip{number:03d}x.html"
LIST_READER = "sitting-list-0.1"
NOT_AVAILABLE = "nog niet beschikbaar"  # the state the list prints for a sitting whose report is not published yet
_DATE = re.compile(r"^(\d{1,2}) ([a-zé]+) (\d{4})$", re.I)
_HREF = re.compile(r"^/doc/PCRI/html/(\d{1,3})/ip(\d{3,4})x\.html$", re.I)


class SittingListError(ValueError):
    """The page is not the list of sittings, or a row of it cannot be read. The message names the row."""


@dataclass(frozen=True)
class ListedRow:
    number: int
    held_on: date
    day_printed: str  # "donderdag PM"
    status_printed: str  # "definitieve versie"
    report_url: str

    @property
    def available(self) -> bool:
        return not self.status_printed.lower().startswith(NOT_AVAILABLE)


def parse_sitting_list(raw: bytes, legislature: int, *, encoding: str = "iso-8859-1") -> list[ListedRow]:
    """The sittings the page lists, by ascending number."""
    try:
        doc = lxml_html.document_fromstring(raw.decode(encoding))
    except (LookupError, UnicodeDecodeError) as exc:
        raise SittingListError(f"cannot decode the list as {encoding!r}: {exc}") from exc
    except Exception as exc:  # lxml raises several types for empty or broken input
        raise SittingListError(f"cannot parse the list: {exc}") from exc
    tables = doc.xpath("//table[@id='lst']")
    if len(tables) != 1:
        raise SittingListError(f"{len(tables)} tables with the id “lst” where one is expected: not the list of sittings (blocked page or layout changed?)")
    rows: dict[int, ListedRow] = {}
    for position, tr in enumerate(tables[0].iter("tr"), start=1):
        cells = [c for c in tr if c.tag == "td"]
        if not cells:
            continue
        where = f"row {position} of the list"
        if len(cells) != 5:
            raise SittingListError(f"{where} has {len(cells)} cells where 5 are expected")
        printed = [_norm(c.text_content()) for c in cells]
        if not (printed[0].isascii() and printed[0].isdigit() and len(printed[0]) <= 4):
            raise SittingListError(f"{where}: {printed[0][:30]!r} is not the number of a sitting")
        number = int(printed[0])
        where = f"{where} (sitting {number})"
        m = _DATE.match(printed[2])
        month = _MONTHS_NL.get(m.group(2).lower()) if m else None
        if month is None:
            raise SittingListError(f"{where}: {printed[2][:40]!r} is not a date in Dutch")
        try:
            held_on = date(int(m.group(3)), month, int(m.group(1)))
        except ValueError as exc:
            raise SittingListError(f"{where}: {printed[2]!r} is not a valid date") from exc
        links = [m2 for a in cells[3].iter("a") for m2 in [_HREF.match((a.get("href") or "").strip())] if m2]
        if len(links) != 1:
            raise SittingListError(f"{where}: {len(links)} links to the HTML text of the report where one is expected")
        if (int(links[0].group(1)), int(links[0].group(2))) != (legislature, number):
            raise SittingListError(f"{where}: the link is to report {links[0].group(2)} of legislature {links[0].group(1)}")
        status = _norm(" ".join(t for i in cells[4].iter("i") for t in [i.text or ""]))
        if not status:
            raise SittingListError(f"{where}: no state of the report is printed")
        if len(status) > 80 or len(printed[1]) > 40:
            raise SittingListError(f"{where}: the day or the state of the report is longer than this list ever printed: {(printed[1] + ' / ' + status)[:80]!r}")
        if number in rows:
            raise SittingListError(f"{where}: the number is listed twice")
        rows[number] = ListedRow(number, held_on, printed[1], status, REPORT_URL.format(legislature=legislature, number=number))
    if not rows:
        raise SittingListError("the list holds no sitting: not the list of this legislature (blocked page or layout changed?)")
    return [rows[n] for n in sorted(rows)]
