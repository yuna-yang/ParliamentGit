"""The rules of the check "sheet-signatories": which persons put an amendment sheet forward?

The persons the signature lines of a sheet were joined to by `match_names` against the authors the dossier page lists
for the sheet (crosscheck.signatories, whose comparison also names the reason class of a sheet it does not compare).
Every name that differs is searched for again in all stored blocks of the sheet and in the stored dossier page: the
sources differ only when both searches confirm what each of them prints.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Iterator

from sources.models import Document, Dossier

from .. import outcome, signatories
from ..models import AGREE, CONFLICT, UNANSWERED
from ..outcome import Outcome, Unit, method, unit_key

RULES = "signatories-rules-0.3"  # 0.3: signatories-0.3; 0.2: the sources differ, when a second search of both confirms it; an amendment that prints no name leaves no hole
REASONS = {
    "no-signature-read": "no signature line was read on the sheet",
    "signature-not-joined": "a signature line could not be joined to exactly one person",
    "no-author-listed": "the dossier page lists no author for the sheet",
    "author-not-joined": "an author line of the dossier page could not be joined to exactly one person",
    "signatures-incomplete": "the names under an amendment of the sheet could not be read, and a person is named whom the lines read do not name",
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
    register = {c.key: sorted({f"{given} {family}".strip() for family, given in c.forms}) for c in roster}
    known = hashlib.sha256(repr((sorted(register.items()), sorted(words.items()))).encode()).hexdigest()
    by_member_key = dict(Person.objects.exclude(member_key="").filter(key__in=words).values_list("member_key", "key"))
    stored = {row["digest"]: row for row in PrintedName.objects.filter(legislature=legislature).values("digest", "status", "person__key", "reason")}
    rows = Amendment.objects.filter(document__dossier__legislature=legislature)
    authors = DocumentAuthor.objects.filter(document__dossier__legislature=legislature, document__amendments__isnull=False).distinct()
    if dossier is not None:
        rows, authors = rows.filter(document__dossier=dossier), authors.filter(document__dossier=dossier)
    signed, unread = defaultdict(list), defaultdict(int)  # document -> the signature lines of each of its amendments; those not read that have none
    for document_id, signatures, not_read in rows.order_by("number").values_list("document_id", "signatures", "not_read"):
        signed[document_id].append([line["text"] for line in signatures])
        unread[document_id] += bool(not_read and not signatures)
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

    for doc in Document.objects.filter(pk__in=list(signed)).select_related("dossier", "snapshot", "text__snapshot").order_by("dossier_id", "number"):
        lines = [[(text, stored.get(name_digest(text))) for text in texts] for texts in signed[doc.pk]]
        page = [(key, name, (MATCHED, by_member_key[key], "") if key in by_member_key else
                 ("unknown-key", "", f"member key {key} is no person of the stored roster") if key else named(name)) for key, name in listed[doc.pk]]
        text = getattr(doc, "text", None)
        inputs = [signatories.VERSION, signatories.SEARCH, METHOD_VERSION, known, unread[doc.pk], text and [text.snapshot.sha256, text.extractor_version], doc.snapshot_id,
                  [[(text, row and (row["status"], row["person__key"])) for text, row in texts] for texts in lines], [(key, name, found[:2]) for key, name, found in page]]
        yield Unit(doc.dossier, doc, unit_key(doc), inputs, lambda doc=doc, lines=lines, page=page: verdict(doc, lines, page, words, register, unread[doc.pk]))


def printed_apart(doc, flat: list, page: list, words: dict, register: dict, unread: int) -> tuple[str, int, dict] | None:
    """(summary, measure, detail) when the two sources print different names and a second search of each confirms every
    difference; None otherwise. flat, page: (printed, status, person key, reason) of the signature and the author lines.

    A printed name that nobody of the register has counts for the person whose name comes nearest, in this comparison
    only: nothing is joined. When no name comes near, it is a difference only if each source then has one name too many."""
    from people.names import GOVERNMENT, MATCHED, NONE, NOT_A_NAME

    text = getattr(doc, "text", None)
    if all(status == NOT_A_NAME for _, status, _, _ in flat) or not page:
        return None  # a side without a line gives no answer
    if text is None or doc.snapshot is None or any(status not in (MATCHED, NONE, GOVERNMENT, NOT_A_NAME) for _, status, _, _ in flat + page):
        return None
    if len({any(status == GOVERNMENT for _, status, _, _ in found) for found in (flat, page)}) == 2:
        return None
    known, strange = [], []
    alike = [{" ".join(sorted(signatories.plain(printed.split("(")[0]).split())) for printed, status, _, _ in found if status == NONE} for found in (flat, page)]
    both = alike[0] & alike[1]  # a name both print is no difference between them, whoever it is
    flat, page_names = ([row for row in found if row[1] != NONE or " ".join(sorted(signatories.plain(row[0].split("(")[0]).split())) not in both] for found in (flat, page))
    for found in (flat, page_names):
        known.append({key: printed for printed, status, key, _ in reversed(found) if status == MATCHED})
        odd = {signatories.plain(printed): printed for printed, status, _, _ in reversed(found) if status == NONE}
        strange.append({printed: signatories.nearest(printed.replace(",", " "), register) for printed in odd.values()})
    signed, listed = (set(a) | set(b.values()) - {""} for a, b in zip(known, strange))
    only_signed, only_listed = signed - listed, listed - signed
    nameless = [[printed for printed, near in found.items() if not near] for found in strange]
    if any(nameless) and [len(nameless[0]), len(only_listed), len(nameless[1]), len(only_signed)] not in ([1, 1, 0, 0], [0, 0, 1, 1]):
        return None
    if unread and only_listed:
        return None  # the missing name may stand under an amendment that was not read
    blocks = [(b.anchor, b.text) for b in text.blocks.all()]
    lines = signatories.author_lines(outcome.load_copy(doc.snapshot.sha256, f"the dossier page of {doc.code_raw[:-3]}").decode("latin-1"), doc.code_raw)
    if lines is None or len(lines) != len(page):
        return None

    said, on_sheet, on_page = [], [], []  # sentences; (value, reading, place) per source
    def sheet_prints(printed: str) -> bool:
        where, _ = signatories.places(blocks, [printed.split("(")[0]])
        on_sheet.append((printed, f"“{printed}”", ", ".join(where[:5]) + (" …" if len(where) > 5 else "")))
        return bool(where)

    def page_prints(printed: str) -> bool:
        where = signatories.on_page(lines, printed)
        on_page.append((printed, f"“{printed}”", "; ".join(f"“{line}”" for line in where)))
        return bool(where)

    for printed, near in strange[0].items():
        if not sheet_prints(printed):
            return None
        said.append(f"the sheet signs “{printed}”, a name nobody in the register has" + (f"; the nearest is {words[near]}" + (", whom the dossier page lists" if near in known[1] else "") + (" and who also signs under that name" if near in known[0] else "") if near else ""))
        if near in known[1] and not page_prints(known[1][near]):
            return None
    for printed, near in strange[1].items():
        if not page_prints(printed):
            return None
        said.append(f"the dossier page lists “{printed}”, a name nobody in the register has" + (f"; the nearest is {words[near]}" + (", who signs the sheet" if near in known[0] else "") if near else ""))
        if near in known[0] and not sheet_prints(known[0][near]):
            return None
    for key in sorted(only_signed & set(known[0]), key=words.get):
        if not sheet_prints(known[0][key]) or any(signatories.on_page(lines, name) for name in register[key]):
            return None
        said.append(f"{words[key]} signs and is not listed as author on the dossier page")
        on_page.append((f"no author line of {words[key]}",) * 2 + ("no such line",))
    for key in sorted(only_listed & set(known[1]), key=words.get):
        missed, named = signatories.places(blocks, register[key])
        dropped = any(status == NOT_A_NAME and signatories.shares_a_word(printed, register[key]) for printed, status, _, _ in flat)
        if missed or dropped or signatories.resembles(blocks, key, register) or not page_prints(known[1][key]):
            return None
        said.append(f"{words[key]} is listed as author on the dossier page and signs no amendment" + (f" (named elsewhere on the sheet: {', '.join(named[:5])})" if named else ""))
        on_sheet.append((f"no signature of {words[key]}", f"no signature line of {words[key]}", f"no signature of {words[key]}" + (f", only the name at {', '.join(named[:5])}" if named else "")))
    if not on_sheet or not on_page:
        return None

    def value(found: list) -> str:
        return "; ".join(dict.fromkeys(v for v, _, _ in found))

    printed = [{"source": "amendment sheet", "value": value(on_sheet), "place": "the signature lines of the amendments",
                "read_by": ["amendment reader: " + "; ".join(r for _, r, _ in on_sheet), "search of all stored blocks of the sheet: " + "; ".join(w for _, _, w in on_sheet)]},
               {"source": "dossier page", "value": value(on_page), "place": f"the authors of document {doc.number} on the dossier page of {doc.code_raw[:-3]}",
                "read_by": ["reader of the dossier page: " + "; ".join(r for _, r, _ in on_page), "search of the stored page: " + "; ".join(w for _, _, w in on_page)]}]
    summary = "; ".join(said)
    return (f"The sources differ. {summary[0].upper()}{summary[1:]}. Both were searched a second time; nothing is corrected.", len(said),
            {"only_signed": sorted(words[k] for k in only_signed), "only_listed": sorted(words[k] for k in only_listed), "search": signatories.SEARCH, "printed": printed})


def verdict(doc, lines: list, page: list, words: dict, register: dict, unread: int) -> Outcome:
    from people.names import GOVERNMENT, MATCHED, METHOD_VERSION, NOT_A_NAME

    def side(found: list, incomplete: int = 0) -> signatories.Side:  # found: (printed, status, person key, reason)
        return signatories.Side(persons=frozenset(key for _, status, key, _ in found if status == MATCHED),
                                government=any(status == GOVERNMENT for _, status, _, _ in found),
                                open=tuple(f"{printed}: {reason or status}" for printed, status, _, reason in found if status not in (MATCHED, GOVERNMENT, NOT_A_NAME)),
                                lines=sum(1 for _, status, _, _ in found if status != NOT_A_NAME), incomplete=incomplete)

    flat = [(text, *((row["status"], row["person__key"] or "", row["reason"]) if row else ("no outcome", "", "no outcome is stored for this text: run match_names")))
            for texts in lines for text, row in texts]
    flat = [(text, MATCHED, key, "") if status == NOT_A_NAME and (key := signatories.broken_bracket(text, register)) else (text, status, person, reason)
            for text, status, person, reason in flat]
    signed = side(flat, incomplete=unread)
    authors = [(name, status, key, reason) for _, name, (status, key, reason) in page]
    listed = side(authors)
    text = getattr(doc, "text", None)
    unsaid = signatories.signs([(b.anchor, b.text) for b in text.blocks.all()], register) - signed.persons - listed.persons if unread and text is not None else set()
    result, summary, measure, detail = signatories.compare(signed, listed, words, frozenset(unsaid))
    holes = result == UNANSWERED and signed.answers and listed.answers
    if result != AGREE and (apart := printed_apart(doc, flat, authors, words, register, unread)):
        result, (summary, measure, detail) = CONFLICT, apart

    def answer(one: signatories.Side, **more) -> dict | None:
        if not one.answers:
            return None
        return {"persons": sorted(({"key": key, "name": words.get(key, key)} for key in one.persons), key=lambda p: (p["name"], p["key"])),
                "government": one.government, "lines": one.lines, **more}

    def reason(one: signatories.Side, nothing: str) -> str:
        return "" if one.answers else nothing if not one.lines else "not joined to one person: " + "; ".join(one.open[:5]) + (" …" if len(one.open) > 5 else "")

    detail["not_names"] = sum(1 for _, status, _, _ in flat if status == NOT_A_NAME)
    # The signatures name fewer persons than the page and the names under an amendment could not be read: the lines read are
    # no answer to "who signed the sheet". Stored as a method that could not answer, with the names it did read.
    first = (method("signature lines of the sheet", METHOD_VERSION, None, f"the names under {unread} of {len(lines)} amendment(s) could not be read, and the lines read name "
                    f"{len(signed.persons)} person(s): " + ", ".join(sorted(words.get(key, key) for key in signed.persons)[:20]))
             if holes else
             method("signature lines of the sheet", METHOD_VERSION, answer(signed, amendments=len(lines), without_signature=sum(1 for texts in lines if not texts)),
                    reason(signed, "no signature line was read on the sheet")))
    first["shares"] = "the PDF of the sheet; the roster and the rules that join a name to a person"
    return Outcome([
        first,
        method("authors on the dossier page", signatories.VERSION, answer(listed), reason(listed, "the dossier page lists no author for the sheet"),
               shares="the dossier page; a member key on the line, and the roster only for a line without a key"),
    ], result, summary, measure, detail)
