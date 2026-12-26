"""The rules of the check "sheet-signatories": which persons put an amendment sheet forward?

The persons the signature lines of a sheet were joined to by `match_names` against the authors the dossier page lists
for the sheet (crosscheck.signatories, whose comparison also names the reason class of a sheet it does not compare).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterator

from sources.models import Document, Dossier

from .. import signatories
from ..models import UNANSWERED
from ..outcome import Outcome, Unit, method, unit_key

RULES = "signatories-rules-0.1"
REASONS = {
    "no-signature-read": "no signature line was read on the sheet",
    "signature-not-joined": "a signature line could not be joined to exactly one person",
    "no-author-listed": "the dossier page lists no author for the sheet",
    "author-not-joined": "an author line of the dossier page could not be joined to exactly one person",
    "signatures-incomplete": "the dossier page lists persons no signature line names, and an amendment of the sheet has no signature line read",
}


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    """One unit per sheet that holds amendments. The joins of the printed names are those `match_names` stored; a
    signature line without a stored outcome keeps its side from answering, so a sheet read after the last run of
    `match_names` shows as not compared until it is run again."""
    from people.models import Person, PrintedName  # the roster is the other app's; imported here so that this module loads without it
    from people.names import METHOD_VERSION, MATCHED, GOVERNMENT, NOT_A_NAME, split_listed
    from people.roster import match_printed_name, name_digest, roster_of
    from legislation.models import Amendment
    from sources.models import DocumentAuthor

    roster = roster_of(legislature)
    words = {c.key: c.display for c in roster}
    by_member_key = dict(Person.objects.exclude(member_key="").filter(key__in=words).values_list("member_key", "key"))
    stored = {row["digest"]: row for row in PrintedName.objects.filter(legislature=legislature).values("digest", "status", "person__key", "reason")}
    rows = Amendment.objects.filter(document__dossier__legislature=legislature)
    authors = DocumentAuthor.objects.filter(document__dossier__legislature=legislature, document__amendments__isnull=False).distinct()
    if dossier is not None:
        rows, authors = rows.filter(document__dossier=dossier), authors.filter(document__dossier=dossier)
    signed = defaultdict(list)  # document -> the signature lines of each of its amendments
    for document_id, signatures in rows.order_by("number").values_list("document_id", "signatures"):
        signed[document_id].append([line["text"] for line in signatures])
    listed = defaultdict(list)
    for document_id, key, name in authors.order_by("position").values_list("document_id", "member_key", "name_raw"):
        listed[document_id].append((key, name))
    by_name: dict[str, tuple] = {}

    def named(name: str) -> tuple:  # a keyless author line: (status, person key, reason)
        if name not in by_name:
            try:
                family, given = split_listed(name)
            except ValueError:
                by_name[name] = (GOVERNMENT if any(word in name.casefold() for word in ("regering", "gouvernement")) else NOT_A_NAME, "", "")
            else:
                outcome = match_printed_name(f"{given} {family}", legislature, roster)
                by_name[name] = (outcome.status, outcome.person, outcome.reason)
        return by_name[name]

    for doc in Document.objects.filter(pk__in=list(signed)).select_related("dossier").order_by("dossier_id", "number"):
        lines = [[(text, stored.get(name_digest(text))) for text in texts] for texts in signed[doc.pk]]
        page = [(key, name, (MATCHED, by_member_key[key], "") if key in by_member_key else
                 ("none", "", f"member key {key} is no person of the stored roster") if key else named(name)) for key, name in listed[doc.pk]]
        inputs = [signatories.VERSION, METHOD_VERSION,
                  [[(text, row and (row["status"], row["person__key"])) for text, row in texts] for texts in lines], [(key, name, found[:2]) for key, name, found in page]]
        yield Unit(doc.dossier, doc, unit_key(doc), inputs, lambda lines=lines, page=page: verdict(lines, page, words))


def verdict(lines: list, page: list, words: dict) -> Outcome:
    from people.names import GOVERNMENT, MATCHED, METHOD_VERSION, NOT_A_NAME

    def side(found: list, incomplete: int = 0) -> signatories.Side:  # found: (printed, status, person key, reason)
        return signatories.Side(persons=frozenset(key for _, status, key, _ in found if status == MATCHED),
                                government=any(status == GOVERNMENT for _, status, _, _ in found),
                                open=tuple(f"{printed}: {reason or status}" for printed, status, _, reason in found if status not in (MATCHED, GOVERNMENT, NOT_A_NAME)),
                                lines=sum(1 for _, status, _, _ in found if status != NOT_A_NAME), incomplete=incomplete)

    flat = [(text, *((row["status"], row["person__key"] or "", row["reason"]) if row else ("no outcome", "", "no outcome is stored for this text: run match_names")))
            for texts in lines for text, row in texts]
    signed = side(flat, incomplete=sum(1 for texts in lines if not texts))
    listed = side([(name, status, key, reason) for _, name, (status, key, reason) in page])
    result, summary, measure, detail = signatories.compare(signed, listed, words)

    def answer(one: signatories.Side, **more) -> dict | None:
        if not one.answers:
            return None
        return {"persons": sorted(({"key": key, "name": words.get(key, key)} for key in one.persons), key=lambda p: (p["name"], p["key"])),
                "government": one.government, "lines": one.lines, **more}

    def reason(one: signatories.Side, nothing: str) -> str:
        return "" if one.answers else nothing if not one.lines else "not joined to one person: " + "; ".join(one.open[:5]) + (" …" if len(one.open) > 5 else "")

    detail["not_names"] = sum(1 for _, status, _, _ in flat if status == NOT_A_NAME)
    # The signatures name fewer persons than the page and some amendments have no signature line: the lines read are
    # no answer to "who signed the sheet". Stored as a method that could not answer, with the names it did read.
    holes = result == UNANSWERED and signed.answers and listed.answers
    first = (method("signature lines of the sheet", METHOD_VERSION, None, f"{signed.incomplete} of {len(lines)} amendment(s) have no signature line read, and the lines read name "
                    f"{len(signed.persons)} person(s): " + ", ".join(sorted(words.get(key, key) for key in signed.persons)[:20]))
             if holes else
             method("signature lines of the sheet", METHOD_VERSION, answer(signed, amendments=len(lines), without_signature=signed.incomplete),
                    reason(signed, "no signature line was read on the sheet")))
    first["shares"] = "the PDF of the sheet; the roster and the rules that join a name to a person"
    return Outcome([
        first,
        method("authors on the dossier page", signatories.VERSION, answer(listed), reason(listed, "the dossier page lists no author for the sheet"),
               shares="the dossier page; a member key on the line, and the roster only for a line without a key"),
    ], result, summary, measure, detail)
