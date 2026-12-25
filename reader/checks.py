"""The page of the cross-checks of one legislature, and the line the dossier and comparison pages show about them.

A cross-check is what several program methods, written apart, answer to one question (see crosscheck.runner). The
pages show the answers side by side and say what agreement is: evidence, not proof, and not the reading of a person.
"""
from __future__ import annotations

from django.core.paginator import Paginator
from django.db.models import IntegerField
from django.db.models.functions import Cast
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from crosscheck.about import ABOUT
from crosscheck.models import AGREE, DISAGREE, TOLERANCE, UNANSWERED, CrossCheck
from crosscheck.runner import BOUNDS_BLOCKS, FIRST_WAY, totals
from sources.hosts import is_safe_link
from sources.models import Dossier

from .views import BadQuery, get_dossier, read_query

PER_PAGE = 25
PARAMS = ("check", "verdict", "dossier", "page")
VERDICT_WORDS = {AGREE: "all methods agree", TOLERANCE: "agree within the tolerance", DISAGREE: "methods disagree", UNANSWERED: "not comparable"}
ORDER = {DISAGREE: 0, TOLERANCE: 1, UNANSWERED: 2, AGREE: 3}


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
            names = (("number", "number"), ("date", "date"), ("date_nl", "date in Dutch"), ("date_fr", "date in French"))
            text = ", ".join(f"{label} {answer[key]}" for key, label in names if answer.get(key)) or "nothing found"
        elif check.kind == "page-rules":
            text = "holds" if answer["holds"] else f"does not hold: {answer['detail']}"
        elif check.kind == "change-counts":
            text = ", ".join(f"{name} {answer[name]}" for name in ("unchanged", "reworded", "removed", "added"))
        elif check.kind == "amendment-numbers":
            shown = ", ".join(map(str, answer["numbers"][:40])) + (" …" if len(answer["numbers"]) > 40 else "")
            text = f"{answer['count']} amendment{'s' if answer['count'] != 1 else ''}" + (f": {shown}" if shown else "")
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
    elif check.kind == "amendment-numbers":
        links.append(("amendments of the dossier", reverse("amendments", args=[code])))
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
        kind, verdict = params.get("check", "version-bounds"), params.get("verdict", DISAGREE)
        if kind not in kinds:
            raise BadQuery(f"Unknown check. The checks are: {', '.join(kinds)}.")
        if verdict not in VERDICT_WORDS:
            raise BadQuery(f"Unknown verdict. The verdicts are: {', '.join(VERDICT_WORDS)}.")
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
        "kind": kind, "kind_title": kinds[kind], "verdict": verdict, "verdict_words": VERDICT_WORDS[verdict], "about": ABOUT[kind],
        "abouts": [{"kind": name, "title": title, **ABOUT[name]} for name, title in CrossCheck.KINDS],
        "keep": f"check={kind}&verdict={verdict}" if one is None else f"dossier={one.code}",
        "latest": CrossCheck.objects.filter(dossier__legislature=legislature).order_by("-computed_at").values_list("computed_at", flat=True).first(),
    })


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
    rows = []
    for stage in stages:
        check = held.get(stage.document_id)
        first = next((m["answer"] for m in check.methods if m["name"] == FIRST_WAY), None) if check else None
        if not first or (first.get("from"), first.get("to")) != (stage.from_anchor, stage.to_anchor):
            text, verdict = "not cross-checked since this version was last stored", ""
        elif check.verdict == AGREE:
            text, verdict = f"{check.answered} of {check.answered} program methods agree", AGREE
        elif check.verdict == TOLERANCE:
            text, verdict = f"{check.answered} program methods agree within {BOUNDS_BLOCKS} blocks", TOLERANCE
        elif check.verdict == DISAGREE:
            text, verdict = f"the {check.answered} program methods disagree: see the check", DISAGREE
        else:
            text, verdict = "no second program method could answer", UNANSWERED
        rows.append({"number": stage.document.number, "label": stage.label, "text": text, "verdict": verdict})
    return {"rows": rows, "href": f"{reverse('checks', args=[dossier.legislature])}?dossier={dossier.code}",
            "disagree": any(row["verdict"] == DISAGREE for row in rows)}
