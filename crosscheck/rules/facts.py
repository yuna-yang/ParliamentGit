"""The rules of the check "document-facts": are the number and the date of a document, as read from the dossier page,
those the document itself prints?

The dossier page against the first page of the PDF and the properties of the file (crosscheck.facts).
"""
from __future__ import annotations

from typing import Iterator

from legislation.models import TextBlock
from sources.models import Dossier

from .. import facts, outcome
from ..models import AGREE, DISAGREE
from ..outcome import SHARES_BLOCKS, Outcome, Unit, method, unanswered

RULES = "facts-rules-0.1"
REASONS = {
    "nothing-to-compare": "neither the first page nor the properties of the PDF give a number or a date to compare with the dossier page",
}


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for text in outcome.texts(legislature, dossier):
        doc = text.document
        if doc.body != doc.dossier.chamber:
            continue
        yield Unit(doc.dossier, doc, doc.number, [facts.COVER, facts.PROPERTIES, text.snapshot.sha256, text.extractor_version, doc.dossier.code, doc.code_raw,
                                                   str(doc.filed_on), doc.snapshot_id],
                   lambda text=text: verdict(text))


def _number(legislature: int, dossier, document: str) -> str:
    return f"{legislature}K{int(dossier):04d}/{document}"


def verdict(text) -> Outcome:
    doc, dossier = text.document, text.document.dossier
    listed = {"number": _number(dossier.legislature, dossier.number, doc.number), "date": doc.filed_on.isoformat() if doc.filed_on else None}
    methods = [method("dossier page", "as stored", listed, shares="nothing with the two below")]
    first_page = list(TextBlock.objects.filter(doc_text=text, page=1).order_by("order").values_list("role", "text"))
    cover = facts.cover_facts([line for role, block in first_page if role == "running" for line in block.split("\n")],
                              [line for role, block in first_page if role == "body" for line in block.split("\n")])
    printed = {"number": _number(*cover["numbers"][0]) if len(cover["numbers"]) == 1 else None,
               "date_nl": cover["dates"]["nl"][0].isoformat() if len(cover["dates"]["nl"]) == 1 else None,
               "date_fr": cover["dates"]["fr"][0].isoformat() if len(cover["dates"]["fr"]) == 1 else None}
    why = []
    if printed["number"] is None:
        why.append(f"the first page prints {len(cover['numbers'])} document numbers in its header")
    for language, name in (("nl", "Dutch"), ("fr", "French")):
        if printed[f"date_{language}"] is None:
            why.append(f"the first page prints {len(cover['dates'][language])} dates in {name} on a line of their own")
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
    dates = {name: value for name, value in (("dossier page", listed["date"]), ("first page, Dutch", printed["date_nl"]), ("first page, French", printed["date_fr"])) if value}
    if len(numbers) < 2 and len(dates) < 2:
        return unanswered(methods, "nothing-to-compare", "Neither the first page nor the properties of the PDF give a number or a date to compare with the dossier page.")
    differing = []
    if len(set(numbers.values())) > 1:
        differing.append("number: " + ", ".join(f"{name} {value}" for name, value in numbers.items()))
    if len(set(dates.values())) > 1:
        differing.append("date: " + ", ".join(f"{name} {value}" for name, value in dates.items()))
    if differing:
        return Outcome(methods, DISAGREE, "; ".join(differing) + ".", len(differing))
    compared = [what for what, values in (("number", numbers), ("date", dates)) if len(values) >= 2]
    return Outcome(methods, AGREE, f"The {' and the '.join(compared)} of the document {'are' if len(compared) > 1 else 'is'} the same in {max(len(numbers), len(dates))} places.")
