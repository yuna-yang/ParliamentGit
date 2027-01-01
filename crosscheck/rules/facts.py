"""The rules of the check "document-facts": are the number and the date of a document, as read from the dossier page,
those the document itself prints?

The dossier page against the first page of the PDF and the properties of the file (crosscheck.facts). The numbers
must be the same. The date on the cover is the document's own date, a fact of its own beside the page's filing and
distribution dates (fix item FCT-1): it matches when it lies in facts.cover_window, and the row then agrees and names
the date it matches. Outside the window the Chamber prints two dates that cannot both be the document's: the row is
"the sources differ" when the Dutch and French covers print the same date and a plain text search of the stored
dossier page (facts.page_dates) finds the dates the page's parser stored; otherwise it disagrees. Nothing is corrected.
"""
from __future__ import annotations

from datetime import date
from typing import Iterator

from legislation.models import TEXT_ROLES, TextBlock
from sources.models import Dossier

from .. import facts, outcome
from ..models import AGREE, CONFLICT, DISAGREE
from ..outcome import SHARES_BLOCKS, Outcome, Unit, method, unanswered

# 0.2 was this change before review, never merged; 0.3 stores the text search with its version; 0.4 ends the window at most
# facts.COVER_AFTER_FILING days after filing, except for a replacement
RULES = "facts-rules-0.4"
REASONS = {
    "nothing-to-compare": "neither the first page nor the properties of the PDF give a number or a date to compare with the dossier page",
}
PAGE_READINGS = ["dossier page parser", "text search of the stored page"]
COVER_READINGS = ["first page, Dutch", "first page, French"]


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for text in outcome.texts(legislature, dossier):
        doc = text.document
        if doc.body != doc.dossier.chamber:
            continue
        yield Unit(doc.dossier, doc, doc.number, [facts.COVER, facts.PROPERTIES, facts.PAGE_SEARCH, text.snapshot.sha256, text.extractor_version,
                                                   doc.dossier.code, doc.code_raw, str(doc.filed_on), str(doc.distributed_on), doc.snapshot_id],
                   lambda text=text: verdict(text))


def _number(legislature: int, dossier, document: str) -> str:
    return f"{legislature}K{int(dossier):04d}/{document}"


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _days(n: int) -> str:
    return f"{n} day{'s' if n != 1 else ''}"


def _page_value(found: dict) -> str:
    return f"filing date {_iso(found['filed']) or 'not printed'}, distribution date {_iso(found['distributed']) or 'not printed'}"


def verdict(text) -> Outcome:
    doc, dossier = text.document, text.document.dossier
    listed = {"number": _number(dossier.legislature, dossier.number, doc.number), "date": _iso(doc.filed_on), "distributed": _iso(doc.distributed_on)}
    methods = [method("dossier page", "as stored", listed, shares="nothing with the two below")]
    first_page = list(TextBlock.objects.filter(doc_text=text, page=1).order_by("order").values_list("role", "text"))
    cover = facts.cover_facts([line for role, block in first_page if role == "running" for line in block.split("\n")],
                              [line for role, block in first_page if role in TEXT_ROLES for line in block.split("\n")])
    printed = {"number": _number(*cover["numbers"][0]) if len(cover["numbers"]) == 1 else None,
               "date_nl": cover["dates"]["nl"][0].isoformat() if len(cover["dates"]["nl"]) == 1 else None,
               "date_fr": cover["dates"]["fr"][0].isoformat() if len(cover["dates"]["fr"]) == 1 else None}
    why = []
    if printed["number"] is None:
        why.append(f"the first page prints {len(cover['numbers'])} document numbers in its header")
    for language, name in (("nl", "Dutch"), ("fr", "French")):
        if printed[f"date_{language}"] is None:
            why.append(f"the first page prints {len(cover['dates'][language])} dates in {name} on a line of their own")
    replacement = bool(cover["replaces"])
    if replacement and any(printed.values()):
        printed["replacement"] = True
    methods.append(method("first page of the PDF", facts.COVER, printed if any(printed.values()) else None, "; ".join(why), shares=SHARES_BLOCKS))
    raw = outcome.load_copy(text.snapshot.sha256, doc.code_raw)
    try:
        keyword = facts.keyword_number(facts.read_keywords(raw))
        unread = "" if keyword else "the file's properties hold no keyword that reads as one document number"
    except Exception as exc:  # PDFium raises its own error type on a file it cannot open
        if type(exc).__name__ != "PdfiumError":
            raise
        keyword, unread = None, f"PDFium cannot open the file: {exc}"  # the file was not read: do not say it holds no keyword
    methods.append(method("properties of the PDF file", facts.PROPERTIES, {"number": _number(*keyword)} if keyword else None, unread, shares="the stored PDF file"))
    numbers = {m["name"]: m["answer"]["number"] for m in methods if m["answer"] and m["answer"].get("number")}
    covers = {name: value for name, value in (("first page, Dutch", printed["date_nl"]), ("first page, French", printed["date_fr"])) if value}
    if len(numbers) < 2 and len(covers) + bool(doc.filed_on) < 2:
        return unanswered(methods, "nothing-to-compare", "Neither the first page nor the properties of the PDF give a number or a date to compare with the dossier page.")
    differing = []
    if len(set(numbers.values())) > 1:
        differing.append("number: " + ", ".join(f"{name} {value}" for name, value in numbers.items()))
    if len(set(covers.values())) > 1:
        differing.append("date: " + ", ".join(f"{name} {value}" for name, value in sorted(covers.items())))
    if differing:
        return Outcome(methods, DISAGREE, "; ".join(differing) + ".", len(differing))
    same_number = f"The number of the document is the same in {len(numbers)} places" if len(numbers) >= 2 else ""
    if not covers or not doc.filed_on:  # one side prints no date: only the number, or the two languages of the cover, are compared
        compared = [what for what, ok in (("number", len(numbers) >= 2), ("date", len(covers) >= 2)) if ok]
        return Outcome(methods, AGREE, f"The {' and the '.join(compared)} of the document {'are' if len(compared) > 1 else 'is'} the same in "
                                       f"{max(len(numbers), len(covers))} places.")
    on_cover = next(iter(covers.values()))
    cover_date = date.fromisoformat(on_cover)
    latest = facts.latest_page_date(doc.filed_on, doc.distributed_on)
    lead = (same_number + "; t" if same_number else "T")
    relation = facts.cover_relation(cover_date, doc.filed_on, doc.distributed_on, replacement)
    page_dates = f"filing date {doc.filed_on}" + (f", distribution date {doc.distributed_on}" if doc.distributed_on else ", no distribution date")
    if relation:
        # Say how a replacement was compared only where that changed the comparison: a cover past the ordinary limit.
        replaced = (" The cover says the document replaces the one distributed before" + (
            f": a replacement may be dated up to the latest date the page prints, {_iso(latest)}, more than {facts.COVER_AFTER_FILING} days after filing."
            if cover_date > facts.cover_window(doc.filed_on, doc.distributed_on)[1] else ".")) if replacement else ""
        return Outcome(methods, AGREE, f"{lead}he cover prints the document's own date, {on_cover}: {relation} the dossier page prints ({page_dates}).{replaced}",
                       detail={"cover_matches": relation, **({"replacement": True} if replacement else {})})
    replaced = (" The cover says the document replaces the one distributed before: a replacement, compared with the latest date the page prints "
                f"for it, {_iso(latest)}.") if replacement else ""
    first, last = facts.cover_window(doc.filed_on, doc.distributed_on, replacement)
    if cover_date < first:
        apart = f"{_days((doc.filed_on - cover_date).days)} before the filing date"
    elif cover_date > latest:
        apart = f"{_days((cover_date - latest).days)} after the {'distribution' if doc.distributed_on and doc.distributed_on >= doc.filed_on else 'filing'} date"
    else:  # within the page's dates, but further after filing than an ordinary cover may be
        apart = f"{_days((cover_date - doc.filed_on).days)} after the filing date"
    limit = "" if replacement else f", at most {facts.COVER_AFTER_FILING} days after filing"
    outside = (f"The cover prints {on_cover}, {apart}, outside the window from {facts.COVER_BEFORE_FILING} days before filing to the latest date the page prints"
               f"{limit} ({_iso(first)} to {_iso(last)}); the dossier page prints {page_dates}.")
    detail = {"window": [_iso(first), _iso(last)], **({"replacement": True} if replacement else {})}
    if len(covers) < 2:
        only = "Dutch" if printed["date_nl"] else "French"
        return Outcome(methods, DISAGREE, f"{outside} The cover's date is read only in {only}, so the cover has one reading and the sources cannot be "
                                          f"said to differ.{replaced}", 1, detail)
    found = facts.page_dates(outcome.load_copy(doc.snapshot.sha256, f"the dossier page of {doc.code_raw[:-3]}").decode("latin-1"), doc.code_raw)
    if found is not None:
        detail["page_search"] = {"version": facts.PAGE_SEARCH, **{key: _iso(value) for key, value in found.items()}}
    if found is None or (found["filed"], found["distributed"]) != (doc.filed_on, doc.distributed_on):
        seen = "does not find the document's code" if found is None else f"finds {_page_value(found)}"
        return Outcome(methods, DISAGREE, f"{outside} The dossier page's dates are not confirmed: the text search of the stored dossier page {seen}.{replaced}",
                       1, detail)
    detail["printed"] = [
        {"source": "dossier page", "value": _page_value(found),
         "place": f"the row of document {doc.number} on the dossier page of {doc.code_raw[:-3]} (its date and “Datum ronddeling”)", "read_by": PAGE_READINGS},
        {"source": "cover of the PDF", "value": on_cover, "place": "page 1, the date under the name of the house, in Dutch and in French",
         "read_by": COVER_READINGS},
    ]
    return Outcome(methods, CONFLICT, f"The sources differ. {outside}{replaced} Both dates are printed by the Chamber, each read twice; nothing is corrected.",
                   1, detail)
