"""Counts of changed paragraphs per dossier, the coverage figures of a legislature, and the sample for a human reading.

Nothing is compared here: every count is the one `reader.views.compare_context` gives for the dossier's first and last
version, so a reader who opens the comparison sees the paragraphs behind each number. The counts say that the text
changed in the Chamber between two documents. They never say who changed it: an amendment by the government and one
by members look the same in two texts.
"""
from __future__ import annotations

import hashlib
import re

from django.db.models import Exists, F, Max, Min, OuterRef, Subquery, Sum, TextField, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from legislation.bulktexts import adopted_text_q
from legislation.diffing import opens_with_article
from legislation.models import ChangeSummary, TextStage, code_versions
from sources.models import Document, Dossier

LANGUAGES = (("nl", "Dutch"), ("fr", "French"))
# The only two glosses: what the Chamber's own type label says about who tabled the text. Every other label is shown as printed.
TYPE_GLOSS = (("WETSONTWERP", "government bill"), ("WETSVOORSTEL", "member bill"))
NONE = "-"  # in an address: "none printed" (no status, no type label). The Chamber prints no label that is a lone hyphen.


# What the words of a printed status mean, for a reader who does not read Dutch. The printed label always stands beside it.
STATUS_GLOSS = (("KANDIDAAT AANGENOMEN", "candidate accepted"), ("AANGENOMEN", "adopted"), ("VERWORPEN", "rejected"), ("INGETROKKEN", "withdrawn"),
                ("ZONDER VOORWERP", "without object"), ("BEEINDIGD", "ended"), ("HANGEND", "pending"))


def printed_status(dossier: Dossier) -> list[dict]:
    """The status labels of the dossier page as printed, each with what its words mean ("" for words not known here)."""
    out = []
    for label in dossier.status_labels:
        words = next((english for dutch, english in STATUS_GLOSS if label.upper().startswith(dutch)), "")
        house = next((english for dutch, english in (("KAMER", "Chamber"), ("SENAAT", "Senate")) if label.upper().endswith(dutch)), "")
        out.append({"label": label, "gloss": f"{words}, {house}" if words and house else ""})
    return out


def pages_read() -> dict | None:
    """The first and the last day on which the stored dossier pages were last read from the Chamber's site (a later
    comparison that found a page unchanged counts as a reading). None when no page is stored."""
    days = Dossier.objects.aggregate(first=Min(Coalesce("page_checked_at", "latest_snapshot__retrieved_at")),
                                     last=Max(Coalesce("page_checked_at", "latest_snapshot__retrieved_at")))
    if days["first"] is None:
        return None
    first, last = (timezone.localtime(days[key]).date() for key in ("first", "last"))
    return {"first": first, "last": last}


def type_gloss(label: str) -> str:
    return next((gloss for prefix, gloss in TYPE_GLOSS if label.upper().startswith(prefix)), "")


def main_type(outer: str = "pk"):
    """Annotation: the type label printed for the dossier's main document, "" when none is listed. A dossier can list
    main documents of both houses; the Chamber's own comes first ("K" sorts before "S"), then the lowest number."""
    label = Document.objects.filter(dossier=OuterRef(outer), is_main=True).order_by("body", "number").values("type_label")[:1]
    return Coalesce(Subquery(label, output_field=TextField()), Value("", output_field=TextField()), output_field=TextField())


def first_and_last(stages: list) -> tuple | None:
    """The two versions counted: the earliest and the latest of the dossier, the comparison page's own default."""
    return (stages[0], stages[-1]) if len(stages) >= 2 else None


_ANNEX_WORD = re.compile(r"(?:bijlagen?|annexes?)\b", re.IGNORECASE)
ANNEX_HEADING_MAX = 200  # characters; a longer paragraph is text, not a heading


def annex_heading(paragraphs: list[str]) -> str:
    """The heading of an annex that a version runs on into, "" when none is seen. The version finder ends a version
    where it recognises the start of an annex (`stagefinder.ANNEX`: the word alone, in capitals, numbered, or followed
    by "bij" or "au"); this catches what gets past it: the word followed by a title or a letter ("Bijlage Europees
    reparatie-informatieformulier", "Bijlage B bij de wet ..."), and any annex heading in a members' bill or a
    resolution, where the finder looks for the date and the signatures only.

    A heading here is a paragraph that opens with the word "Bijlage(n)" or "Annexe(s)", is not a sentence (it has no
    closing punctuation) and has no article after it. Before the last article the word heads an annex that the bill
    itself inserts or replaces, which is text of the bill. Not seen: an annex without such a heading, and an annex
    with articles of its own (an agreement, a code): those are still compared as text, and the pages say so."""
    last_article = max((i for i, text in enumerate(paragraphs) if opens_with_article(text)), default=-1)
    for text in paragraphs[last_article + 1:]:
        text = text.strip()
        if _ANNEX_WORD.match(text) and len(text) <= ANNEX_HEADING_MAX and text[-1] not in ".;:,!?":
            return text
    return ""


def summarise(dossier: Dossier) -> list[dict]:
    """Bring the stored counts of one dossier up to date; one entry per language: {language, written, not_counted}.
    A row is written only when none is current for the same two versions. Call inside a transaction."""
    from .views import compare_context

    pair = first_and_last(list(dossier.text_stages.all()))
    if pair is None:
        return []
    left, right = pair
    versions = code_versions()
    held = {row.language: row for row in ChangeSummary.objects.filter(dossier=dossier)}
    entries = []
    for lang, _ in LANGUAGES:
        row = held.get(lang)
        if row is not None and (row.from_stage_id, row.to_stage_id) == (left.pk, right.pk) and all(getattr(row, k) == v for k, v in versions.items()):
            entries.append({"language": lang, "written": False, "not_counted": row.not_counted})
            continue
        values = dict(from_stage=left, to_stage=right, unchanged=0, reworded=0, renumbered=0, moved=0, removed=0, added=0, line_ends=0, headings_cut=0, same_by_statement=False,
                      not_counted="", computed_at=timezone.now(), **versions)
        ctx = compare_context(dossier, {"from": left.key, "to": right.key, "lang": lang})
        if ctx["error"]:  # no text in this language in both versions, or a version that can no longer be located
            values["not_counted"] = ctx["error"]
        else:
            result = ctx["result"]
            same = bool(ctx["pointers"])  # the later version only points to the earlier: a true zero, whatever the text holds
            # The paragraphs of each side exactly as they were compared, in their own order.
            sides = (("earliest", left, [r.left_text for r in result.earlier]),
                     ("latest", right, [r.right_text for r in result.rows if r.kind != "deleted"]))
            annex = next(((which, heading) for which, stage, texts in sides
                          if not same and stage.source().origin == "detected" and (heading := annex_heading(texts))), None)
            unread = [u["stage"] for u in ctx["unread"]] if not same else []
            if unread:  # counts of what could be read would pass for counts of the text
                which = " and ".join(name for name, stage in (("earliest", left), ("latest", right)) if stage in unread) or "earliest"
                values["not_counted"] = (f"Not all of the {which} version could be read (the font of some passages gives no letters), so the paragraphs "
                                         "are not counted; the comparison shows what was read.")
            elif annex:  # an annex on one side would be counted as paragraphs added or removed in the Chamber
                values["not_counted"] = (f"The {annex[0]} version runs on into an annex: no article follows its heading “{annex[1][:80]}”. What stands after "
                                         "that heading is not the bill's text, so the paragraphs are not counted; the comparison shows them.")
            else:
                values.update(unchanged=result.counts["equal"], reworded=result.counts["changed"], renumbered=sum(1 for r in result.rows if r.renumbered and r.kind == "changed"),
                              moved=result.counts["moved"], removed=result.counts["deleted"], added=result.counts["inserted"], line_ends=result.line_ends,
                              headings_cut=ctx["headings_cut"], same_by_statement=same)
        ChangeSummary.objects.update_or_create(dossier=dossier, language=lang, defaults=values)
        entries.append({"language": lang, "written": True, "not_counted": values["not_counted"]})
    return entries


# As the table on a dossier's pages prints them, in the order of `cells`.
COUNT_LABELS = ("Unchanged", "Reworded", "of which only renumbered", "Moved", "Removed", "Added in the latest version")


def cells(row: ChangeSummary) -> list[tuple[int, str]]:
    """The counts of one row in the order the tables print them, each with the words a screen reader hears."""
    return [(row.unchanged, "unchanged"), (row.reworded, "reworded"), (row.renumbered, "of the reworded differ only in their article number"),
            (row.moved, "moved"), (row.removed, "removed"), (row.added, "added")]


def main_text_stored(dossier: Dossier) -> bool:
    """Is the text of a main document stored? Without it nobody looked for a version there."""
    return dossier.documents.filter(is_main=True, text__isnull=False).exists()


def change_block(dossier: Dossier, stages: list | None = None) -> dict | None:
    """What a dossier's pages say about its counts; None when it has fewer than two versions. Only rows made by the
    running code for the current first and last version are shown."""
    stages = list(dossier.text_stages.select_related("document")) if stages is None else stages
    pair = first_and_last(stages)
    if pair is None:
        return None
    left, right = pair
    held = {row.language: row for row in ChangeSummary.objects.current().filter(dossier=dossier, from_stage=left, to_stage=right)}
    rows = []
    for lang, name in LANGUAGES:
        row = held.get(lang)
        rows.append({"lang": lang, "name": name, "summary": row, "cells": [] if row is None or row.not_counted else cells(row)})
    # The table prints one line per count and one column per language, so that it fits a phone.
    lines = [{"label": label, "cells": [{"row": row, "n": row["cells"][i][0], "what": row["cells"][i][1]} if row["cells"] else {"row": row} for row in rows]}
             for i, label in enumerate(COUNT_LABELS)]
    return {"left": left, "right": right, "rows": rows, "lines": lines, "stored": bool(held), "versions": code_versions(),
            "detected": any(s.origin == "detected" for s in stages),
            "from_main": left.document.is_main,  # False: no version was located in the main document, the counts start later
            "main_stored": left.document.is_main or main_text_stored(dossier),
            "same_by_statement": any(row.same_by_statement for row in held.values()),
            "computed_at": max((row.computed_at for row in held.values()), default=None)}


# The figures of the discussion of the articles (work item 28): on the overview page only when it is shown
# (settings.DISCUSSION_SHOWN); the `coverage` command prints them always.
DISCUSSION_FIGURES = ("commentary_read", "opinion_read", "reports", "reports_stored", "reports_refused", "report_read", "passages", "passages_listed_only",
                      "vote_sentences", "discussed_changed_nl", "discussed_nl", "discussed_changed_fr", "discussed_fr", "discussed_waiting")


def coverage(legislature: int) -> list[dict]:
    """How much of a legislature the counts cover, computed from the database: [{key, text, value}]. The overview page
    and the `coverage` command print exactly this list."""
    dossiers = Dossier.objects.filter(legislature=legislature)
    stages = TextStage.objects.filter(dossier=OuterRef("pk"))
    compared = dossiers.filter(Exists(stages.filter(order__gte=1)))  # a second version exists
    n_compared = compared.count()
    by_software = compared.filter(Exists(stages.filter(origin="detected"))).count()
    rows = ChangeSummary.objects.current().filter(dossier__legislature=legislature)
    documents = Document.objects.filter(dossier__legislature=legislature, body=F("dossier__chamber"))
    without_text = documents.filter(text__isnull=True)
    figures = [
        ("dossiers", f"Dossiers of legislature {legislature} stored, each read from the Chamber's dossier page", dossiers.count()),
        ("adopted", "Dossiers that list an adopted text (without one there is nothing to compare the first text with)",
         dossiers.filter(Exists(Document.objects.filter(adopted_text_q(), dossier=OuterRef("pk"), body=OuterRef("chamber")))).count()),
        ("compared", "Dossiers with two or more versions of their text located, so with a comparison", n_compared),
        ("by_software", "Comparisons whose versions were found by software and not checked by an editor", by_software),
        ("by_editor", "Comparisons whose versions an editor declared", n_compared - by_software),
        ("from_main", "Comparisons that start from the main document (the others start from a later document)",
         compared.filter(Exists(stages.filter(order=0, document__is_main=True))).count()),
        ("main_not_stored", "Of the comparisons that start from a later document, those whose main document has no text stored here (in the others the text is stored and no version was found in it)",
         compared.exclude(Exists(stages.filter(order=0, document__is_main=True)))
         .exclude(Exists(Document.objects.filter(dossier=OuterRef("pk"), is_main=True, text__isnull=False))).count()),
        ("documents", "Documents of the Chamber listed on these dossiers' pages", documents.count()),
        ("documents_without_text", "Of those, documents whose text is not stored here, so neither compared nor searched: open the official PDF", without_text.count()),
        ("documents_too_large", "Of those without a text, documents the Chamber lists as larger than 8,192 kB (files that large are not read; budget bills are among them)",
         without_text.filter(size_kb__gt=8192).count()),
    ]
    figures += [(f"counted_{lang}", f"Comparisons with stored paragraph counts in {name}", rows.filter(language=lang, not_counted="").count())
                for lang, name in LANGUAGES]
    figures += [
        ("not_counted", "Counts that were not made (per dossier and language; the reason is on the dossier's page and under the table of compared dossiers)",
         rows.exclude(not_counted="").count()),
        ("waiting", "Comparisons whose paragraphs are not counted yet (their versions were stored again, or the code changed, since the last count)",
         compared.exclude(Exists(rows.filter(dossier=OuterRef("pk")))).count()),
    ]
    # Read from the stored line ends and kept out of the counts of changes (comparison engine diff-0.3).
    counted = rows.filter(not_counted="").aggregate(line_ends=Sum("line_ends"), headings_cut=Sum("headings_cut"))
    figures += [
        ("line_ends", "Words broken at the end of a printed line that the counts do not take for a change (Dutch and French together)", counted["line_ends"] or 0),
        ("headings_cut", "Places where a stored block was divided at a heading printed inside it before counting (Dutch and French together)", counted["headings_cut"] or 0),
    ]
    # Amendment sheets (work item 24). "Read" is what the reader placed; what it could not place is counted apart.
    from legislation.handlers import amendment_sheet_q
    from legislation.models import Amendment, SheetReading

    sheets = Document.objects.filter(amendment_sheet_q(), dossier__legislature=legislature, body=F("dossier__chamber"))
    amendments = Amendment.objects.filter(document__dossier__legislature=legislature)
    read = amendments.filter(not_read="")
    figures += [
        ("sheets", "Amendment sheets the Chamber lists for these dossiers", sheets.count()),
        ("sheets_read", "Amendment sheets whose text is stored and was read for amendments (the others have no text stored here, or are not read yet)",
         SheetReading.objects.filter(document__dossier__legislature=legislature).count()),
        ("amendments_read", "Amendments read from those sheets", read.count()),
        ("amendments_by_software", "Of those, amendments read by software and not checked by an editor (a paragraph may stand under the wrong heading; the sheet is the authority)",
         read.filter(origin="software").count()),
        ("amendments_not_read", "Amendments found on those sheets but not read, because part of them could not be placed (each is listed with its reason on the dossier's amendments page)",
         amendments.exclude(not_read="").count()),
        ("compared_with_amendments", "Dossiers that have both a comparison and at least one amendment read, so where the comparison can show which amendment proposed a wording",
         compared.filter(Exists(read.filter(document__dossier=OuterRef("pk")))).count()),
    ]
    # Discussion of the articles (work item 28): parts, passages and vote sentences, all read by software from printed
    # headings. "Read" means a passage under an article heading is stored; what a reader refused is counted apart.
    from legislation.discussion import report_q
    from legislation.models import DiscussedCount, DiscussionReading, Passage, VoteSentence
    from legislation.passages import in_comparison

    in_dossier = Passage.objects.filter(section__reading__doc_text__document__dossier=OuterRef("pk"))
    reports = Document.objects.filter(report_q(), dossier__legislature=legislature, body=F("dossier__chamber"))
    report_readings = DiscussionReading.objects.filter(kind="report", doc_text__document__dossier__legislature=legislature)
    passages = Passage.objects.filter(section__reading__doc_text__document__dossier__legislature=legislature)
    from .discussion import versions as discussed_versions

    # Only counts made by the running code and after the last reading of the dossier's documents: the same test as
    # read_discussion's (reader.discussion.count_discussed). Stored again, a dossier's versions take its counts with them.
    later = DiscussionReading.objects.filter(doc_text__document__dossier=OuterRef("dossier"), read_at__gt=OuterRef("computed_at"))
    current = DiscussedCount.objects.filter(dossier__legislature=legislature, versions=discussed_versions()).exclude(Exists(later))
    discussed = current.filter(not_counted="")
    figures += [
        ("commentary_read", "Dossiers with at least one passage read from the commentary on the articles of their main document (read by software from the printed "
                            "article headings, as every figure below; not checked by an editor)",
         dossiers.filter(Exists(in_dossier.filter(section__kind="commentary"))).count()),
        ("opinion_read", "Dossiers with at least one passage read from the opinion of the Council of State printed in their main document (its article numbers are "
                         "those of the preliminary draft)",
         dossiers.filter(Exists(in_dossier.filter(section__kind="opinion"))).count()),
        ("reports", "Committee reports the Chamber lists for the dossiers that have a comparison", reports.filter(Exists(TextStage.objects.filter(dossier=OuterRef("dossier"), order__gte=1))).count()),
        ("reports_stored", "Committee reports whose text is stored and was read (the others wait for import_reports)", report_readings.count()),
        ("reports_refused", "Of those, reports in which article headings were found and could not be read as the discussion of the articles",
         report_readings.exclude(refused="").count()),
        ("report_read", "Dossiers with at least one passage read from a committee report",
         dossiers.filter(Exists(in_dossier.filter(section__reading__kind="report"))).count()),
        ("passages", "Passages printed under an article heading, in Dutch and French together (commentary, opinion and reports)", passages.count()),
        ("passages_listed_only", "Of those, passages listed on the dossier's Discussion page and shown beside no change, because the text whose article numbers "
                                 "they follow is not established or their heading prints numbers with dots only",
         passages.filter(section__basis_document__isnull=True).count()
         + sum(not in_comparison(keys) for keys in passages.filter(section__basis_document__isnull=False).values_list("articles", flat=True))),
        ("vote_sentences", "Sentences of committee reports that print a vote of the committee, kept as printed (no result is derived from them)",
         VoteSentence.objects.filter(section__reading__doc_text__document__dossier__legislature=legislature).count()),
    ]
    for lang, name in LANGUAGES:
        row = discussed.filter(language=lang).aggregate(changed=Sum("changed"), with_passage=Sum("with_passage"))
        figures += [
            (f"discussed_changed_{lang}", f"Paragraphs reworded, moved or removed between the earliest and the latest version, in {name}, in the comparisons counted by read_discussion",
             row["changed"] or 0),
            (f"discussed_{lang}", f"Of those, paragraphs with at least one passage shown beside them (the passage printed under the number of their article), in {name}",
             row["with_passage"] or 0),
        ]
    figures.append(("discussed_waiting", "Comparisons waiting for read_discussion (not counted yet, the code changed, or a document was read again since the last count)",
                    compared.exclude(Exists(current.filter(dossier=OuterRef("pk")))).count()))
    return [{"key": key, "text": text, "value": value} for key, text, value in figures]


def draw_sample(legislature: int, size: int, seed: str) -> list[dict]:
    """A reproducible sample of comparisons found by software that have stored counts, spread over the types of main
    document in proportion to their number (largest remainders; a tie goes to the smaller type). No random generator:
    dossiers are ordered by the SHA-256 of "seed:code", so the draw is the same on every machine."""
    if size < 1:
        raise ValueError("the sample size must be at least 1")
    rows = (ChangeSummary.objects.counted().filter(dossier__legislature=legislature, to_stage__origin="detected")
            .select_related("dossier", "from_stage", "to_stage").annotate(kind=main_type("dossier")))
    population: dict[str, dict] = {}
    for row in rows:
        entry = population.setdefault(row.dossier.code, {"code": row.dossier.code, "title": row.dossier.title, "type": row.kind,
                                                         "from": row.from_stage, "to": row.to_stage})
        entry[row.language] = row
    groups: dict[str, list[dict]] = {}
    for entry in sorted(population.values(), key=lambda e: hashlib.sha256(f"{seed}:{e['code']}".encode()).hexdigest()):
        groups.setdefault(entry["type"], []).append(entry)
    total = len(population)
    if size >= total:
        take = {kind: len(members) for kind, members in groups.items()}
    else:
        take = {kind: size * len(members) // total for kind, members in groups.items()}
        by_remainder = sorted(groups, key=lambda kind: (-(size * len(groups[kind]) % total), len(groups[kind]), kind))
        for kind in by_remainder[:size - sum(take.values())]:
            take[kind] += 1
    return [entry for kind in sorted(groups, key=lambda k: (-len(groups[k]), k)) for entry in groups[kind][:take[kind]]]
