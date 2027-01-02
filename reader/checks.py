"""The page of the cross-checks of one legislature, and the line the dossier and comparison pages show about them.

A cross-check is what several program methods, written apart, answer to one question (see crosscheck.runner). The
pages show the answers side by side and say what agreement is: evidence, not proof, and not the reading of a person.
"""
from __future__ import annotations

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import IntegerField
from django.db.models.functions import Cast
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from crosscheck import sittings as sitting_checks
from crosscheck.about import ABOUT, NOT_COMPARABLE, SITTING_ABOUT, SOURCES_DIFFER
from crosscheck.models import AGREE, BROKEN, CONFLICT, DISAGREE, HOLDS, TOLERANCE, UNANSWERED, CrossCheck
from crosscheck.rules.bounds import FIRST_WAY, RESTS_ON
from crosscheck.runner import CHECKS, NO_CLASS, UNLISTED, totals
from sources.hosts import is_safe_link
from sources.models import Dossier

from .views import BadQuery, get_dossier, read_query

PER_PAGE = 25
PARAMS = ("check", "verdict", "dossier", "page")
VERDICT_WORDS = {AGREE: "all methods agree", TOLERANCE: "agree within the tolerance", DISAGREE: "methods disagree", CONFLICT: "the sources differ",
                 UNANSWERED: "not comparable", HOLDS: "no rule is broken", BROKEN: "a rule is broken"}
ORDER = {DISAGREE: 0, BROKEN: 0, CONFLICT: 1, TOLERANCE: 1, UNANSWERED: 2, AGREE: 3, HOLDS: 3}
# The verdicts a check can have, the one listed by default first. Rules on one source are never "agree".
METHOD_VERDICTS, RULE_VERDICTS = (DISAGREE, TOLERANCE, CONFLICT, AGREE, UNANSWERED), (BROKEN, HOLDS, UNANSWERED)


def printed_values(detail: dict) -> list[dict]:
    """The values each source prints, of a row whose sources differ: [{value, source, place, readings}] for the page."""
    return [{"value": entry["value"] if isinstance(entry["value"], str) else ", ".join(map(str, entry["value"])) if isinstance(entry["value"], list) else str(entry["value"]),
             "source": entry["source"], "place": entry["place"], "readings": ", ".join(entry["read_by"])} for entry in detail.get("printed", [])]


def reason_of(detail: dict, reasons: dict) -> dict:
    """The reason class of a row not comparable, with its words ({key, words})."""
    key = detail.get("reason_class") or ""
    return {"key": key, "words": reasons.get(key) or (UNLISTED if key else NO_CLASS)}


def verdicts_of(kind: str) -> tuple:
    return RULE_VERDICTS if kind in CrossCheck.ONE_SOURCE else METHOD_VERDICTS


def _quoted(text: str) -> str:
    return f"“{text}”" if text else ""


def answer_cells(check: CrossCheck) -> list[dict]:
    """Each method's answer as words and links, in the stored order."""
    code = check.dossier.code
    number = check.document.number if check.document_id and check.document.body == check.dossier.chamber else ""
    cells = []
    for m in check.methods:
        answer, links, text = m["answer"], [], ""
        if answer is None:
            text = ""
        elif check.kind == "version-bounds":
            if "same_as" in answer:
                text = f"says its text is that of document {answer['same_as']}"
            elif "first_page" in answer:
                text = f"pages {answer['first_page']} to {answer['last_page']} of the file"
            else:
                text = (f"from {answer['from']} on page {answer['from_page']} {_quoted(answer['from_text'])} to {answer['to']} on page {answer['to_page']} "
                        f"{_quoted(answer['to_text'])}" + (f"; aligned with {answer['aligned_with']}" if "aligned_with" in answer else ""))
                if number:
                    base = reverse("document", args=[code, number])
                    links = [(f"first paragraph, {answer['from']}", f"{base}#{answer['from']}"), (f"last paragraph, {answer['to']}", f"{base}#{answer['to']}")]
        elif check.kind == "pdf-text":
            text = f"{answer['pages']} pages" + (f", {answer['characters']} letters and digits" if "characters" in answer else "") + (
                f", {answer['lines']} lines looked for" if "lines" in answer else "")
        elif check.kind == "document-facts":
            names = (("number", "number"), ("date", "date"), ("distributed", "distributed"), ("date_nl", "date in Dutch"), ("date_fr", "date in French"))
            text = (", ".join(f"{label} {answer[key]}" for key, label in names if answer.get(key))
                    + ("; marked as replacing the document distributed before" if answer.get("replacement") else "")) or "nothing found"
        elif check.kind == "page-rules":  # a rule that could not be tested has no answer: its reason is shown as "not tested"
            text = "holds" if answer["holds"] else f"does not hold: {answer['detail']}"
        elif check.kind == "change-counts":
            text = ", ".join(f"{name} {answer[name]}" for name in ("unchanged", "reworded", "moved", "removed", "added") if name in answer)
        elif check.kind == "amendment-numbers":
            shown = ", ".join(map(str, answer["numbers"][:40])) + (" …" if len(answer["numbers"]) > 40 else "")
            text = f"{answer['count']} amendment{'s' if answer['count'] != 1 else ''}" + (f": {shown}" if shown else "")
        elif check.kind == "document-parts":
            names = (("preliminary-draft", "preliminary draft"), ("opinion", "opinion of the Council of State"), ("bill", "bill"))
            text = "; ".join(f"{label} on page {', '.join(map(str, answer[key]))}" for key, label in names if answer.get(key)) or "none of the three parts found"
        elif check.kind == "sheet-signatories":
            people = answer["persons"]
            text = (f"{len(people)} person{'s' if len(people) != 1 else ''}" + (": " + ", ".join(p["name"] for p in people[:20]) + (" …" if len(people) > 20 else "") if people else "")
                    + ("; and the government" if answer["government"] else ""))
            if answer.get("without_signature"):
                text += f" ({answer['without_signature']} of {answer['amendments']} amendments have no signature line read)"
        cells.append({"name": m["name"], "version": m["version"], "text": text, "links": links, "reason": m["reason"], "shares": m["shares"], "answered": answer is not None})
    return cells


def row_links(check: CrossCheck) -> list[tuple[str, str]]:
    """Where to look: the pages of this site and the official source the row is about."""
    code, links = check.dossier.code, []
    doc = check.document if check.document_id else None
    if doc is not None and doc.body == check.dossier.chamber and hasattr(doc, "text"):
        links.append((f"text of {doc.code_raw} on this site", reverse("document", args=[code, doc.number])))
    if check.kind == "version-bounds":
        links.append(("comparison of the versions", reverse("compare", args=[code])))
    elif check.kind == "change-counts" and check.detail.get("from"):
        links.append(("the comparison counted", f"{reverse('compare', args=[code])}?from={check.detail['from']}&to={check.detail['to']}&lang={check.key}"))
    elif check.kind in ("amendment-numbers", "sheet-signatories"):
        links.append(("amendments of the dossier", reverse("amendments", args=[code])))
    elif check.kind == "document-parts" and settings.DISCUSSION_SHOWN:
        links.append(("discussion of the articles of the dossier", reverse("discussion", args=[code])))
    if doc is not None and is_safe_link(doc.pdf_url):
        links.append((f"official PDF of {doc.code_raw}", doc.pdf_url))
    elif doc is None:
        snapshot = check.dossier.latest_snapshot
        if snapshot is not None and is_safe_link(snapshot.url):
            links.append(("official dossier page", snapshot.url))
    return links


def _decorate(check: CrossCheck) -> CrossCheck:
    check.cells = answer_cells(check)
    check.links = row_links(check)
    check.words = VERDICT_WORDS[check.verdict]
    check.printed = printed_values(check.detail) if check.verdict == CONFLICT else []
    check.reason = reason_of(check.detail, CHECKS[check.kind].REASONS) if check.verdict == UNANSWERED else None
    check.one_source = check.kind in CrossCheck.ONE_SOURCE
    if check.one_source:  # said beside the row in every view, not only in the list of methods at the foot of the page
        check.words = "no rule could be tested" if check.verdict == UNANSWERED else check.words
        check.note = ABOUT[check.kind]["shares"]
    elif check.detail.get("pages_only") and check.verdict == TOLERANCE:  # pages were compared, no paragraph: never worded as agreement
        check.words = "on the pages the PDF's bookmark gives; no paragraph compared"
    check.what = (f"document {check.document.code_raw}" if check.document_id else {"nl": "Dutch", "fr": "French"}.get(check.key, "the dossier page"))
    return check


@require_GET
def checks(request, legislature: str):
    legislature = int(legislature)
    if not Dossier.objects.filter(legislature=legislature).exists():
        raise Http404("No dossier of that legislature is stored.")
    kinds = dict(CrossCheck.KINDS)
    try:
        params = read_query(request.GET, PARAMS)
        kind = params.get("check", "version-bounds")
        if kind not in kinds:
            raise BadQuery(f"Unknown check. The checks are: {', '.join(kinds)}.")
        verdict = params.get("verdict", verdicts_of(kind)[0])
        if verdict not in verdicts_of(kind):
            raise BadQuery(f"Unknown verdict for the check {kind}. Its verdicts are: {', '.join(verdicts_of(kind))}.")
    except BadQuery as exc:
        return HttpResponseBadRequest(str(exc), content_type="text/plain; charset=utf-8")
    rows = (CrossCheck.objects.filter(dossier__legislature=legislature).select_related("dossier__latest_snapshot", "document__text")
            .annotate(n=Cast("dossier__number", IntegerField())))
    one = None
    if "dossier" in params:
        one = get_dossier(params["dossier"])
        if one.legislature != legislature:
            raise Http404("That dossier is not of this legislature.")
        position = {name: i for i, name in enumerate(kinds)}
        found = sorted(rows.filter(dossier=one), key=lambda c: (position[c.kind], ORDER[c.verdict], c.key))
    else:
        found = rows.filter(kind=kind, verdict=verdict).order_by("-measure", "-n", "key")
    page = Paginator(found, PER_PAGE).get_page(params.get("page"))
    for check in page:
        _decorate(check)
    counts = totals(legislature)
    return render(request, "reader/checks.html", {
        "legislature": legislature, "totals": counts, "stored": sum(row["total"] for row in counts), "page": page, "one": one,
        "sitting_totals": [{**row, **SITTING_ABOUT[row["kind"]]} for row in sitting_checks.totals(legislature) if row["total"]],
        "kind": kind, "kind_title": kinds[kind], "verdict": verdict, "about": ABOUT[kind], "one_source": kind in CrossCheck.ONE_SOURCE,
        "verdict_words": "no rule could be tested" if kind in CrossCheck.ONE_SOURCE and verdict == UNANSWERED else VERDICT_WORDS[verdict],
        "abouts": [{"kind": name, "title": title, "one_source": name in CrossCheck.ONE_SOURCE, **ABOUT[name]} for name, title in CrossCheck.KINDS],
        "keep": f"check={kind}&verdict={verdict}" if one is None else f"dossier={one.code}", "sources_differ": SOURCES_DIFFER, "not_comparable": NOT_COMPARABLE,
        "latest": CrossCheck.objects.filter(dossier__legislature=legislature).order_by("-computed_at").values_list("computed_at", flat=True).first(),
    })


def second_reading(doc) -> dict | None:
    """What a second program read differently in the PDF of a document. None when both read the same, within the
    tolerance of the check, or the check has no answer."""
    check = CrossCheck.objects.filter(document=doc, kind="pdf-text", verdict=DISAGREE).first()
    return None if check is None else {"pages": check.detail["pages_differing"], "only_second": check.detail["only_second"], "only_stored": check.detail["only_stored"]}


def bounds_line(dossier, stages=None) -> dict | None:
    """For the versions of a dossier that software located: what the other program methods say about where each starts
    and ends. None when no version was located by software. A check made for other first and last paragraphs than the
    version has now is not shown as its check."""
    if stages is None:
        stages = list(dossier.text_stages.select_related("document"))
    stages = [s for s in stages if s.origin == "detected" and not s.same_as_id]
    if not stages:
        return None
    held = {c.document_id: c for c in CrossCheck.objects.filter(dossier=dossier, kind="version-bounds")}
    misread = {c.document_id: c for c in CrossCheck.objects.filter(dossier=dossier, kind="pdf-text", verdict=DISAGREE)}
    rows = []
    for stage in stages:
        check = held.get(stage.document_id)
        first = next((m["answer"] for m in check.methods if m["name"] == FIRST_WAY), None) if check else None
        if not first or (first.get("from"), first.get("to")) != (stage.from_anchor, stage.to_anchor):
            text, verdict = "not cross-checked since this version was last stored", ""
        elif check.verdict in (AGREE, TOLERANCE):
            # A bookmark gives pages, not paragraphs: it is named apart and never added to the methods that agree.
            gave = sum(1 for m in check.methods if m["answer"] and "from" in m["answer"])
            marked = "the text lies on the pages the PDF's bookmark gives" if any(m["answer"] and "first_page" in m["answer"] for m in check.methods) else ""
            # Shared wording that stops at an amended article allows the version and does not confirm it: not counted as agreeing.
            left_open = bool(check.detail.get("unconfirmed_blocks"))
            agreed = gave - left_open
            if left_open:
                marked = "the wording shared with another document stops before an edge of the text and leaves that open" + (f"; {marked}" if marked else "")
            if gave < 2:
                text = f"no second program method gives paragraphs; {marked}"
            elif check.verdict == AGREE:
                text = f"{agreed} of {gave} program methods agree on the first and the last paragraph" + (f"; {marked}" if marked else "")
                if check.detail.get("annex_counts_once"):
                    text += "; for the last paragraph two of them count as one, because they stop before the annex by one rule"
                if rests := RESTS_ON.get(check.detail.get("last_paragraph_rests_on")):
                    text += f"; no second method confirms the last paragraph: {rests}"
                elif like := check.detail.get("ends_like"):
                    text += f"; document {like} ends with the same paragraph"
            else:
                text = f"{agreed} program methods agree within the tolerance of an earlier form of the check" + (f"; {marked}" if marked else "")  # a row not made again yet
            verdict = check.verdict
        elif check.verdict == DISAGREE:
            alone = check.detail.get("alone")  # the one method without which the others agree, when there is exactly one
            text, verdict = f"the {check.answered} program methods disagree{f' (only the {alone} differs)' if alone else ''}: see the check", DISAGREE
        elif check.verdict == CONFLICT:
            text, verdict = "the program methods agree on what each source prints, and the sources print different values: see the check", CONFLICT
        else:
            open_edge = check.detail.get("reason_class") == "amended-edge"
            text, verdict = ("no other program method confirms the first and the last paragraph: the wording shared with another document stops before one of them" if open_edge else
                             "no second program method could answer"), UNANSWERED
        other = misread.get(stage.document_id)
        if other:
            text += f"; a second program read the PDF of this document differently on {other.detail['pages_differing']} of its pages, so words may be missing or wrong"
        rows.append({"number": stage.document.number, "label": stage.label, "text": text, "verdict": verdict, "misread": bool(other)})
    return {"rows": rows, "href": f"{reverse('checks', args=[dossier.legislature])}?dossier={dossier.code}",
            "disagree": any(row["verdict"] == DISAGREE for row in rows),
            "agreed": all(row["verdict"] == AGREE and not row["misread"] for row in rows)}  # anything less is said above the compared text
