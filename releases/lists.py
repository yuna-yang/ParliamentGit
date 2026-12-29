"""Paged lists of the read-only JSON interface.

Every list has one fixed order and takes `page` and `page_size`. The entries are made by the same functions as the
dossier export (releases.export), so a field means the same thing in a list and in a dossier's own answer.
A parameter that is unknown, repeated, malformed or larger than allowed is refused: nothing is silently capped.
Every refusal a list makes itself is JSON with an "error": a client reads one kind of answer.
"""
from __future__ import annotations

from functools import wraps
from urllib.parse import urlencode

from django.db.models import IntegerField
from django.db.models.functions import Cast
from django.http import Http404, JsonResponse
from django.views.decorators.http import require_GET

from legislation.discussion import numbering_of, passage_blocks
from legislation.models import Passage, VoteSentence
from people.roster import lookup
from proceedings.models import Ballot, RollCall, Sitting, VoteQuestion
from reader.discussion import require_shown, shown as discussion_shown
from reader.members import PROFILE_URL, signed, summaries
from reader.views import BadQuery, get_dossier, read_query
from sources.models import Dossier

from .export import _d, _source, amendment_entry, amendments_of, decision_entry, document_entry, documents_of, dossier_entry, roll_call_entry, stage_entry
from .models import Release

PAGE_SIZE = 50
MAX_PAGE_SIZE = 200
JSON = {"ensure_ascii": False, "indent": 1}


def _answer(data: dict, status: int = 200) -> JsonResponse:
    response = JsonResponse(data, json_dumps_params=JSON, status=status)
    response["Access-Control-Allow-Origin"] = "*"  # public, read-only, no credentials
    response["Cache-Control"] = "no-cache"  # a working copy: the current state, which may change
    return response


def json_not_found(view):
    """A list of a dossier or legislature that is not stored answers 404 as JSON, like a page past the end."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except Http404 as exc:
            return _answer({"error": str(exc)}, 404)

    return wrapped


def _whole_number(params: dict, name: str, default: int, largest: int | None = None) -> int:
    value = params.get(name)
    if value is None:
        return default
    if not (value.isascii() and value.isdigit() and len(value) <= 9) or int(value) < 1:
        raise BadQuery(f"{name} must be a whole number from 1, got {value[:20]!r}.")
    if largest is not None and int(value) > largest:
        raise BadQuery(f"{name} is at most {largest}; got {value}. Ask for more entries by following 'next'.")
    return int(value)


def paged(request, rows, entry, order: str, after_slice=None) -> JsonResponse:
    """One page of `rows` (a queryset or a list, already in its fixed order), each made into JSON by `entry`.
    `after_slice(objects)` can load what the entries of this page need in one go."""
    try:
        params = read_query(request.GET, ("page", "page_size"))
        page = _whole_number(params, "page", 1)
        size = _whole_number(params, "page_size", PAGE_SIZE, MAX_PAGE_SIZE)
    except BadQuery as exc:
        return _answer({"error": str(exc)}, 400)
    count = len(rows) if isinstance(rows, list) else rows.count()
    pages = max(1, -(-count // size))
    if page > pages:
        return _answer({"error": f"This list has {pages} page{'s' if pages != 1 else ''} of {size}; page {page} does not exist."}, 404)
    objects = list(rows[(page - 1) * size : page * size])
    extra = after_slice(objects) if after_slice else None

    def address(n: int) -> str:
        return request.build_absolute_uri(request.path + "?" + urlencode({"page": n, "page_size": size}))

    return _answer({
        "count": count, "page": page, "pages": pages, "page_size": size, "max_page_size": MAX_PAGE_SIZE, "order": order,
        "next": address(page + 1) if page < pages else None, "previous": address(page - 1) if page > 1 else None,
        "results": [entry(o, extra) if after_slice else entry(o) for o in objects],
    })


def _links(code: str) -> dict:
    base = f"/api/v1/dossiers/{code}/"
    links = {"working_copy": base, "documents": base + "documents/", "text_versions": base + "text-versions/", "amendments": base + "amendments/",
             "roll_calls": base + "roll-calls/", "votes": base + "votes/", "passages": base + "passages/", "committee_votes": base + "committee-votes/",
             "page": f"/d/{code}/"}
    if not discussion_shown():
        del links["passages"], links["committee_votes"]
    return links


@require_GET
@json_not_found
def legislature_dossiers(request, legislature: str):
    rows = (Dossier.objects.filter(legislature=int(legislature)).select_related("latest_snapshot", "last_run")
            .annotate(n=Cast("number", IntegerField())).order_by("chamber", "n", "id"))
    if not rows.exists():
        raise Http404(f"No dossier of legislature {int(legislature)} is stored.")

    def releases(dossiers) -> dict:
        latest: dict = {}
        for code, number in Release.objects.filter(dossier_code__in=[d.code for d in dossiers]).order_by("number").values_list("dossier_code", "number"):
            latest[code] = number
        return latest

    return paged(request, rows, lambda d, latest: {**dossier_entry(d), "latest_release": latest.get(d.code), "links": _links(d.code)},
                 "chamber, then dossier number, ascending", after_slice=releases)


@require_GET
@json_not_found
def dossier_documents(request, code: str):
    dossier = get_dossier(code)
    # A dossier page can list several Senate documents under one number, so body and number do not order the list
    # fully; the printed code, unique within a dossier, does. Without it a database may return equal rows in another
    # order for the next page. The page that lists a document is the source of its type, dates and authors; the PDF
    # is the source of its text.
    rows = documents_of(dossier).select_related("snapshot").order_by("body", "number", "code_raw")
    return paged(request, rows, lambda doc: {**document_entry(doc), "listed_in": _source(doc.snapshot)},
                 "body (K before S), then document number, then document code, ascending")


@require_GET
@json_not_found
def dossier_text_versions(request, code: str):
    dossier = get_dossier(code)
    rows = dossier.text_stages.select_related("document", "same_as").order_by("order", "id")
    return paged(request, rows, lambda st: {**stage_entry(st), "source": _source(st.source().document.text.snapshot)},
                 "order of the versions in the procedure, as declared or found")


@require_GET
@json_not_found
def dossier_amendments(request, code: str):
    """Every amendment stored for the dossier, read or not. The PDF of its sheet is the source of each."""
    dossier = get_dossier(code)
    rows = amendments_of(dossier).select_related("document__text__snapshot")
    return paged(request, rows, lambda am, found: {**amendment_entry(am), "signatories": [{"text": line["text"], **name_entry(found.get(line["text"]))}
                                                                                         for line in am.signatures],
                                                   "document_code": am.document.code_raw,
                                                   "page": f"/d/{dossier.code}/amendments/#a-{am.document.number}-{am.number}",
                                                   "source": _source(am.document.text.snapshot)},
                 "document number of the sheet, then number of the amendment, ascending",
                 after_slice=lambda ams: lookup(dossier.legislature, {line["text"] for am in ams for line in am.signatures}))


def name_entry(found) -> dict:
    """What `match_names` stored for a printed name, as JSON; every field is null when the names were not matched yet."""
    if found is None:
        return {"status": None, "key": None, "method": None, "origin": None, "reason": None}
    return {"status": found.status, "key": found.person.key if found.matched else None, "method": found.method_version, "origin": found.origin, "reason": found.reason}


def _sentence_entry(vote) -> dict:
    return {"sentence": vote.sentence, "language": vote.language, "names_first": vote.kind, "page": vote.page, "anchor": vote.anchor}


@require_GET
@json_not_found
def dossier_passages(request, code: str):
    """Every passage the documents of a dossier print under an article heading, as printed, with the sentences in it
    that print a vote of the committee. Found by software from printed headings; the PDF is the source of each."""
    require_shown()
    dossier = get_dossier(code)
    rows = (Passage.objects.filter(section__reading__doc_text__document__dossier=dossier)
            .select_related("section__reading__doc_text__document", "section__reading__doc_text__snapshot", "section__basis_document")
            .prefetch_related("vote_sentences").order_by("section__reading__doc_text__document__number", "order", "id"))

    def entry(p) -> dict:
        section, document = p.section, p.section.reading.doc_text.document
        numbering, basis, note = numbering_of(section, p.articles)
        return {
            "document": document.number, "document_code": document.code_raw, "document_type": document.type_label, "part": section.kind,
            "part_heading": section.heading, "reading": section.reading.reading, "language": p.language, "heading": p.heading, "articles": p.articles,
            "range_ends_only": p.ends_only, "numbering": numbering,
            "numbering_document": basis.code_raw if basis else None, "numbering_note": note,
            "page_from": p.page, "page_to": p.to_page, "anchor": p.anchor, "line": p.line,
            "blocks": passage_blocks(p),  # {anchor, page, text}; a part that could not be read: text "" and not_read
            "vote_sentences": [_sentence_entry(v) for v in p.vote_sentences.all()],
            "page": f"/d/{dossier.code}/discussion/{document.number}/{p.ref}/", "reader_version": section.reading.reader_version, "origin": "software",
            "source": _source(section.reading.doc_text.snapshot),
        }

    return paged(request, rows, entry, "document number, then the order in which the headings are printed")


@require_GET
@json_not_found
def dossier_committee_votes(request, code: str):
    """Every sentence of the dossier's committee reports that prints a vote of the committee, as printed. No result
    is derived from a sentence, and none is joined to an amendment."""
    require_shown()
    dossier = get_dossier(code)
    rows = (VoteSentence.objects.filter(section__reading__doc_text__document__dossier=dossier)
            .select_related("section__reading__doc_text__document", "section__reading__doc_text__snapshot", "passage")
            .order_by("section__reading__doc_text__document__number", "order", "id"))

    def entry(v) -> dict:
        document = v.section.reading.doc_text.document
        return {"document": document.number, "document_code": document.code_raw, "reading": v.section.reading.reading, **_sentence_entry(v),
                "under_heading": v.passage.heading if v.passage_id else None, "under_articles": v.passage.articles if v.passage_id else [],
                "page_on_site": f"/d/{dossier.code}/doc/{document.number}/#{v.anchor}", "reader_version": v.section.reading.reader_version, "origin": "software",
                "source": _source(v.section.reading.doc_text.snapshot)}

    return paged(request, rows, entry, "document number, then the order in which the sentences are printed")


@require_GET
@json_not_found
def dossier_roll_calls(request, code: str):
    dossier = get_dossier(code)
    rows = (RollCall.objects.filter(pk__in=dossier.decisions.filter(roll_call__isnull=False).values("roll_call_id"))
            .select_related("sitting__snapshot").order_by("sitting__held_on", "sitting__number", "number", "id"))

    def entry(rc) -> dict:
        decisions = (rc.decisions.filter(dossier=dossier).select_related("sitting", "roll_call", "amendment__document").order_by("index"))
        return {"sitting": rc.sitting.number, "held_on": _d(rc.sitting.held_on), **roll_call_entry(rc), "source": _source(rc.sitting.snapshot),
                "decisions": [decision_entry(d) for d in decisions]}

    return paged(request, rows, entry, "date of the sitting, sitting number, then vote number, ascending")


@require_GET
@json_not_found
def legislature_members(request, legislature: str):
    """Members as the dossier pages of a legislature print them on author lines, by the Chamber's own key. No figure
    about a person is given: the documents a member signed are on the member's page and in each dossier's documents."""
    lines = signed().filter(document__dossier__legislature=int(legislature))
    members = sorted(summaries(lines), key=lambda m: m["key"])
    if not members and not Dossier.objects.filter(legislature=int(legislature)).exists():
        raise Http404(f"No dossier of legislature {int(legislature)} is stored.")
    return paged(request, members, lambda m: {
        "key": m["key"], "name": m["name"], "other_names": m["other_names"], "parties_printed": m["parties"], "page": f"/m/{m['key']}/",
        "chamber_profile": PROFILE_URL.format(key=m["key"]),
    }, "the Chamber's member key, ascending")


# ---------------------------------------------------------------- votes read in bulk


def _question_entry(q, known: dict) -> dict:
    return {
        "paragraph": q.index, "carried_over": q.carried_over, "question": {"nl": q.question_nl, "fr": q.question_fr},
        "heading": q.heading, "kind": q.kind or None, "kind_evidence": q.kind_evidence,
        "references": [{"printed": r.printed, "dossier_number": r.dossier_number, "documents": r.documents_printed, "source": r.source,
                        "dossier": known[r.dossier_number].code if r.dossier_number in known else None} for r in q.references.all()],
        "outcome": {"nl": q.outcome_nl, "fr": q.outcome_fr}, "report_anchor": q.anchor, "not_read": q.not_read or None,
    }


def _vote_entry(rc) -> dict:
    sitting = rc.sitting
    return {
        "legislature": sitting.legislature, "sitting": sitting.number, "held_on": _d(sitting.held_on), "vote": rc.number, "form": rc.form,
        "read": not rc.not_read and rc.status != "annulled", "not_read": rc.not_read, "status": rc.status or None,
        "names_not_printed": rc.names_not_printed or None, "conflicts": rc.conflicts, "yes": rc.yes, "no": rc.no, "abstain": rc.abstain,
        "at_vote": {"yes": rc.body_yes, "no": rc.body_no, "abstain": rc.body_abstain, "total": rc.body_total},
        "language_group_counts": rc.group_totals or None, "remarks_printed": [remark["text"] for remark in rc.remarks],
        "origin": rc.origin, "reader": rc.reader_version,
        "ballots": f"/api/v1/legislatures/{sitting.legislature}/votes/{sitting.number}/{rc.number}/ballots/",
        "page": f"/sittings/{sitting.legislature}/{sitting.number}/#v{rc.number}", "source": _source(sitting.snapshot),
    }


def _known(legislature: int, questions) -> dict:
    numbers = {r.dossier_number for q in questions for r in q.references.all()}
    return {d.number: d for d in Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number__in=numbers)}


@require_GET
@json_not_found
def legislature_votes(request, legislature: str):
    """Every vote read in bulk from the plenary reports of a legislature, read or not, each with the questions put
    to it as printed. The roll calls of case files are under a dossier's roll-calls."""
    legislature = int(legislature)
    if not Sitting.objects.filter(legislature=legislature).exists():
        raise Http404(f"No plenary sitting of legislature {legislature} is stored.")
    rows = (RollCall.objects.filter(sitting__legislature=legislature, origin="software").select_related("sitting__snapshot")
            .prefetch_related("questions__references").order_by("sitting__number", "number", "id"))

    def entry(rc, known) -> dict:
        return {**_vote_entry(rc), "questions": [_question_entry(q, known) for q in rc.questions.all()]}

    return paged(request, rows, entry, "sitting number, then vote number, ascending",
                 after_slice=lambda rolls: _known(legislature, [q for rc in rolls for q in rc.questions.all()]))


@require_GET
@json_not_found
def vote_ballots(request, legislature: str, sitting: str, vote: str):
    """The names printed under one vote, each with the answer it is printed under. Empty for an electronic count and
    for a vote that was not read."""
    rc = RollCall.objects.filter(sitting__jurisdiction="BE", sitting__chamber="K", sitting__legislature=int(legislature), sitting__number=int(sitting),
                                 number=int(vote)).first()
    if rc is None:
        raise Http404(f"No vote {int(vote)} of plenary sitting {int(sitting)} of legislature {int(legislature)} is stored.")
    rows = Ballot.objects.filter(roll_call=rc).select_related("member").order_by("member__name_printed", "id")
    legislature = rc.sitting.legislature

    def entry(b, found) -> dict:
        match = found.get(b.member.name_printed)
        return {"name_printed": b.member.name_printed, "choice": b.choice, "person": None if match is None else name_entry(match)}

    return paged(request, rows, entry, "name as printed, ascending",
                 after_slice=lambda ballots: lookup(legislature, {b.member.name_printed for b in ballots}))


@require_GET
@json_not_found
def dossier_votes(request, code: str):
    """The questions put to a vote read in bulk for which the report prints this dossier's number, each with its vote."""
    from reader.sittings import dossier_questions

    dossier = get_dossier(code)
    rows = dossier_questions(dossier)
    return paged(request, rows, lambda q, known: {**_question_entry(q, known), "vote": _vote_entry(q.roll_call)},
                 "date of the sitting, sitting number, then position in the report, ascending",
                 after_slice=lambda questions: _known(dossier.legislature, questions))
