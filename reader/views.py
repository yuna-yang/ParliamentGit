import re
from datetime import date
from urllib.parse import quote

from django.conf import settings
from django.db import connection
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.apps import apps
from django.shortcuts import render
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_GET
from legislation.pdftext import NOT_TEXT

from sources.hosts import is_safe_link
from sources.models import Dossier, ImportRun

# A dossier code as this site writes it. ASCII only and matched whole: "$" would also match before a line end, and
# \d alone also matches the digits of other scripts, which int() reads as the same number.
_CODE = re.compile(r"(\d{1,3})([A-Z])(\d{1,5})", re.ASCII)


def get_dossier(code: str) -> Dossier:
    m = _CODE.fullmatch(code)
    if not m:
        raise Http404("Unknown dossier")
    try:
        return Dossier.objects.select_related("latest_snapshot", "last_run").get(
            legislature=int(m.group(1)), chamber=m.group(2), number=m.group(3).lstrip("0") or "0"
        )
    except Dossier.DoesNotExist:
        raise Http404("This dossier has not been imported.") from None


def healthz(request):
    """Liveness for the container healthcheck: the process answers and the database is reachable."""
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")


def about(request):
    """What this site is, where its data comes from and who answers for it. The one page that says it is a trial."""
    from .changes import pages_read

    return render(request, "reader/about.html", {"contact": settings.SITE_CONTACT, "pages_read": pages_read()})


PER_PAGE = 50
QUERY_MAX = 100


class BadQuery(ValueError):
    """The query string of a request cannot be read as the view's parameters; answered with 400."""


# Marks that other sites and newsletter programs add to an address by themselves when a reader shares or opens it. They
# ask nothing of this site, so they are left aside: a shared comparison must not open as an error page.
TRACKING = {"fbclid", "gclid", "gbraid", "wbraid", "dclid", "msclkid", "twclid", "ttclid", "yclid", "igshid", "igsh", "mc_cid", "mc_eid"}


def is_tracking(name: str) -> bool:
    return name in TRACKING or name.startswith("utm_")


def read_query(params, allowed: tuple) -> dict:
    """The query string as a plain dict. A name the view does not know, or a name given twice, is refused: a mistyped
    parameter must never silently show something other than what the address asks for. Only the marks of other sites
    (see is_tracking) are left out without a word."""
    names = [name for name in params if not is_tracking(name)]
    unknown = sorted(set(names) - set(allowed))
    if unknown:
        raise BadQuery(f"Unknown parameter{'s' if len(unknown) > 1 else ''} {', '.join(repr(name[:40]) for name in unknown)}. "
                       f"This address takes: {', '.join(allowed)}.")
    out = {}
    for name in names:
        values = params.getlist(name)
        if len(values) != 1:
            raise BadQuery(f"Parameter {name!r} is given {len(values)} times; give it once.")
        if "\x00" in values[0] or len(values[0]) > QUERY_MAX:
            raise BadQuery(f"Parameter {name!r} has a value this address cannot take.")
        out[name] = values[0]
    return out
# Shown wherever a submission date is given that the dossier page prints in a row without a label (see sources.fiche).
UNLABELLED_SUBMISSION_NOTE = "printed without a label on the dossier page; it equals the filing date printed there for the main document"
# The dates of a dossier the list can ask for: key in the address, field, words on the page.
MILESTONES = (("submitted", "submitted_on", "a submission date"), ("chamber_vote", "chamber_vote_on", "a Chamber vote date"),
              ("law", "law_dated_on", "a law date"), ("gazette", "gazette_published_on", "a Gazette publication date"))
STATUS_LABELS_MAX = 5  # the Chamber prints one status per house; more labels than this is not a link this site wrote

# The bills the start page opens with: legislature and number in the Chamber, the keys of the two versions compared, name,
# and one fact that comparison shows. Each was looked up in the official PDFs of both versions, in Dutch and French, on
# 1 January 2027. The link names the two versions, so that a version stored later cannot make the fact untrue.
# A fact never says who made a change, or why.
EXAMPLES = [
    (56, "1333", "d001", "d008", "Voluntary overtime", "The part that changes the Social Criminal Code starts on 1 June 2026 instead of 1 April 2026."),
    (56, "1591", "d001", "d013", "Police entry into a home to remove a foreign national", "The investigating judge has seven working days to decide instead of five."),
    (56, "949", "d001", "d011", "The Ministry of Defence's letter to young people", "A new paragraph has the list of recipients destroyed once the letter is sent."),
]


def start_opening() -> dict:
    """What the start page opens with: the examples of which both versions are stored, and the newest legislature whose
    changed paragraphs are counted in Dutch, the language its overview opens in."""
    from legislation.models import ChangeSummary, TextStage

    stored = set(TextStage.objects.filter(dossier__jurisdiction="BE", dossier__chamber="K", dossier__number__in={e[1] for e in EXAMPLES})
                 .values_list("dossier__legislature", "dossier__number", "key"))
    return {
        "examples": [{"code": f"{leg}K{number}", "from": first, "to": last, "name": name, "fact": fact}
                     for leg, number, first, last, name, fact in EXAMPLES if {(leg, number, first), (leg, number, last)} <= stored],
        "counted": ChangeSummary.objects.counted().filter(language="nl").order_by("-dossier__legislature")
                   .values_list("dossier__legislature", flat=True).first(),
    }


def index(request):
    """The list of dossiers: newest first, filtered by words of the title or a dossier number, fifty to a page. The
    counts of the legislature's overview open this list filtered by what the dossier page prints: its status (the
    exact list of labels), the type of its main document, and which dates it gives."""
    from urllib.parse import urlencode

    from django.core.paginator import Paginator
    from django.db.models import Exists, IntegerField, OuterRef, Q
    from django.db.models.functions import Cast

    from legislation.models import TextStage

    from .changes import NONE, main_type, pages_read

    status, kind, has = request.GET.getlist("status"), request.GET.get("type", ""), list(dict.fromkeys(request.GET.getlist("has")))
    fields = {key: field for key, field, _ in MILESTONES}
    if (len(status) > STATUS_LABELS_MAX or any(len(value) > QUERY_MAX or "\x00" in value for value in [*status, kind])
            or any(key not in fields for key in has)):
        # Refused, not ignored: a link with a filter this page does not apply would show a longer list than it claims.
        return HttpResponseBadRequest("Unknown or oversized filter value.", content_type="text/plain")
    query = " ".join(request.GET.get("q", "").replace("\x00", " ").split())[:QUERY_MAX]  # PostgreSQL refuses a NUL in a text value
    compared_only = request.GET.get("compared") == "1"
    dossiers = Dossier.objects.annotate(n=Cast("number", IntegerField()), compared=Exists(TextStage.objects.filter(dossier=OuterRef("pk"), order__gte=1)))  # a second version exists
    total = dossiers.count()
    legislatures = sorted(Dossier.objects.order_by().values_list("legislature", flat=True).distinct(), reverse=True)
    legislature = request.GET.get("legislature", "")
    legislature = int(legislature) if len(legislature) <= 3 and legislature.isascii() and legislature.isdigit() and int(legislature) in legislatures else None
    if legislature is not None:
        dossiers = dossiers.filter(legislature=legislature)
    for word in query.split():
        # A word is looked for in the title (accented letters match regardless of case on PostgreSQL only; SQLite folds
        # ASCII alone). A word that is a dossier number or a whole code such as 56K0456 also matches that dossier.
        match = Q(title__icontains=word)
        code = re.fullmatch(r"(?:(\d{1,3})K)?0*(\d{1,5})", word.upper(), re.ASCII)
        if code:
            by_number = Q(number=code.group(2))
            if code.group(1):
                by_number &= Q(legislature=int(code.group(1)), chamber="K")
            match |= by_number
        dossiers = dossiers.filter(match)
    if compared_only:
        dossiers = dossiers.filter(compared=True)
    applied = []
    if status:
        none = status == [NONE]
        dossiers = dossiers.filter(status_labels=[] if none else status)  # the whole printed list: a combined label is another status
        applied.append("no status printed on the dossier page" if none else f"status printed on the dossier page: {' + '.join(status)}")
    if kind:
        dossiers = dossiers.annotate(kind=main_type()).filter(kind="" if kind == NONE else kind)
        applied.append("no type printed for the main document" if kind == NONE else f"main document printed as {kind}")
    for key in has:
        dossiers = dossiers.filter(**{f"{fields[key]}__isnull": False})
    if has:
        applied.append(" and ".join(text for key, _, text in MILESTONES if key in has))
    paginator = Paginator(dossiers.order_by("-legislature", "-n"), PER_PAGE)
    page = paginator.get_page(request.GET.get("page"))  # an unknown or out-of-range page number gives the nearest page
    from .members import matching, others

    people = matching(query, limit=5) if query else []
    people += [{"key": p.key, "name": p.name} for p in others(query, limit=5 - len(people))] if query else []
    keep = "&".join(f"{k}={v}" for k, v in (("q", quote(query)), ("legislature", legislature or ""), ("compared", "1" if compared_only else "")) if v)
    printed = [("status", value) for value in status] + ([("type", kind)] if kind else []) + [("has", key) for key in has]
    keep = "&".join(part for part in (keep, urlencode(printed)) if part)
    filtered = bool(query or legislature is not None or compared_only or applied)
    return render(request, "reader/index.html", {
        "opening": start_opening() if not filtered and page.number == 1 else None,
        "page": page, "found": paginator.count, "total": total, "query": query, "legislatures": legislatures, "legislature": legislature,
        "compared_only": compared_only, "keep": keep, "filtered": filtered,
        "applied": applied, "printed": printed, "pages_read": pages_read(),
        "compared_total": TextStage.objects.filter(order__gte=1).values("dossier").distinct().count(), "people": people,
    })


LAW_AFTER_GAZETTE_NOTE = "as printed by the Chamber, although a law cannot be dated after its publication: one of the two dates is wrong there"


def law_after_gazette(dossier: Dossier) -> bool:
    return bool(dossier.law_dated_on and dossier.gazette_published_on and dossier.law_dated_on > dossier.gazette_published_on)


def dossier_overview(request, code: str):
    dossier = get_dossier(code)
    docs = sorted(
        dossier.documents.select_related("snapshot", "text", "text_part").prefetch_related("authors"),
        key=lambda d: (d.filed_on is None, d.filed_on or date.max, d.body, d.number),
    )
    rows = [
        {"label": d.code_raw if d.body == dossier.chamber else f"Senate document {d.code_raw}", "doc": d,
         "href": d.pdf_url if is_safe_link(d.pdf_url) else "", "has_text": hasattr(d, "text"), "own": d.body == dossier.chamber, "authors": list(d.authors.all())}
        for d in docs
    ]
    milestones = [
        ("Submitted", dossier.submitted_on, UNLABELLED_SUBMISSION_NOTE if dossier.submission_label_printed is False else ""),
        ("Chamber vote (date as listed)", dossier.chamber_vote_on, ""),
        ("Senate vote (date as listed)", dossier.senate_vote_on, ""),
        ("Law dated", dossier.law_dated_on, LAW_AFTER_GAZETTE_NOTE if law_after_gazette(dossier) else ""),
        ("Published in the Official Gazette", dossier.gazette_published_on, ""),
    ]
    snap = dossier.latest_snapshot
    site_read_at = None
    if dossier.last_run is not None and dossier.last_run.origin == "reparse":
        # The last run parsed the stored copy and read nothing from the site. A page whose content did not change
        # keeps its first snapshot, so the date of the last reading is on the last run that did read the site.
        site_read_at = (ImportRun.objects.filter(case_code=dossier.code, origin="live").order_by("-started_at")
                        .values_list("started_at", flat=True).first())
    # The scheduled refresh stores nothing for a page it finds unchanged but the time of the comparison; a write it
    # makes sets that time to the start of its import run, so only a later comparison is "found unchanged".
    last_live = dossier.last_run.started_at if dossier.last_run is not None and dossier.last_run.origin == "live" else site_read_at
    unchanged_at = dossier.page_checked_at if dossier.page_checked_at and (last_live is None or dossier.page_checked_at > last_live) else None
    from .changes import change_block, printed_status
    from .checks import bounds_line
    from .recent import for_dossier
    from .site import dossier_follow
    from .topics import printed_descriptors

    return render(request, "reader/dossier.html", {
        "dossier": dossier, "rows": rows, "milestones": [m for m in milestones if m[1]], "changes": change_block(dossier), "cross": bounds_line(dossier),
        "status": printed_status(dossier), "descriptors": printed_descriptors(dossier),
        "stages": dossier.stage_events.all(), "snapshot": snap, "site_read_at": site_read_at, "unchanged_at": unchanged_at,
        **for_dossier(dossier),
        "snapshot_href": snap.url if snap and is_safe_link(snap.url) else "",
        "releases": apps.get_model("releases", "Release").objects.filter(dossier_code=dossier.code),
        **dossier_follow(request, dossier),
    })


LANGUAGE_NAMES = {"fr": "French", "nl": "Dutch", "de": "German", "und": "language not determined"}


def get_document(dossier: Dossier, number: str):
    doc = dossier.documents.filter(body=dossier.chamber, number=number).select_related("snapshot").first()
    if doc is None:
        raise Http404("This dossier lists no such document.")
    return doc


# The anchor element exactly as legislation/xslt/document.xsl writes it. Text in the stored fragment is escaped by the
# transform, so this markup cannot occur inside a paragraph. shortcut: the link is added when the page is served,
# because the fragment was rendered at import time; move it into the stylesheet when stored documents are next rendered again.
_ANCHOR = re.compile(r'(<a class="anchor" href="#(p\d+-\d+)"[^>]*>[^<]*</a>)')
_BLOCK = re.compile(r"p\d{1,5}-\d{1,5}", re.ASCII)


def with_cite_links(fragment: str) -> str:
    return _ANCHOR.sub(r'\1<a class="cite" href="cite/?block=\2" aria-label="Cite paragraph \2">cite</a>', fragment)


def document_text(request, code: str, number: str):
    dossier = get_dossier(code)
    doc = get_document(dossier, number)
    text = getattr(doc, "text", None)
    xml = getattr(doc, "xml", None)
    from .checks import second_reading

    return render(request, "reader/document.html", {
        "dossier": dossier, "doc": doc, "text": text,
        # Produced at import time by the project's own XSLT from schema-valid XML; all text in it is escaped by the transform.
        "fragment": mark_safe(with_cite_links(xml.html)) if xml is not None else "",
        "unopened": [r for r in xml.references if r["status"] != "resolved"] if xml is not None else [],
        "pdf_href": doc.pdf_url if is_safe_link(doc.pdf_url) else "",
        "second_reading": second_reading(doc) if text is not None else None,
        "unread": text is not None and text.blocks.filter(role=NOT_TEXT).exists(),
    })


def release_holding(code: str, holds) -> tuple | None:
    """(number, address path) of the dossier's latest release when `holds(release)` says it contains the fact cited."""
    from django.urls import reverse
    from releases.frozen import latest_release

    release = latest_release(code)
    if release is None or not holds(release):
        return None
    return release.number, reverse("release", args=[release.number, release.dossier_code])


@require_GET
def document_cite(request, code: str, number: str):
    """The reference of one paragraph of a stored document text, in every form, as a page of its own."""
    from django.urls import reverse
    from releases.frozen import latest_release, version_holding_paragraph

    from .citation import for_paragraph, formats

    dossier = get_dossier(code)
    doc = get_document(dossier, number)
    try:
        anchor = read_query(request.GET, ("block",)).get("block", "")
        if not _BLOCK.fullmatch(anchor):
            raise BadQuery("Name the paragraph to cite by its anchor, for example ?block=p3-7.")
    except BadQuery as exc:
        return render(request, "reader/cite.html", {"dossier": dossier, "doc": doc, "error": str(exc)}, status=400)
    text = getattr(doc, "text", None)
    block = text.blocks.filter(anchor=anchor, role="body").first() if text is not None else None
    if block is None:
        raise Http404("The stored text of this document has no such paragraph, so there is nothing to cite.")
    shown = reverse("document", args=[dossier.code, doc.number]) + f"#{block.anchor}"
    # A release holds the words of a paragraph only inside one of its text versions; that it recorded the PDF is not enough.
    release = latest_release(dossier.code)
    version = version_holding_paragraph(release, doc.number, doc.body, text.snapshot.sha256, block.anchor, block.flow) if release else None
    frozen = None
    if version is not None:
        frozen = {"number": release.number, "version": version, "page": reverse("release", args=[release.number, release.dossier_code]),
                  "json": reverse("api-release", args=[release.number])}
    citation = for_paragraph(dossier, doc, text, block, request.build_absolute_uri(shown),
                             (frozen["number"], request.build_absolute_uri(frozen["page"])) if frozen else None)
    return render(request, "reader/cite.html", {
        "dossier": dossier, "doc": doc, "para": block, "shown": shown, "language": LANGUAGE_NAMES[block.language], "frozen": frozen,
        "cite": {"formats": formats(citation), "sources": citation.sources},
    })


def document_xml(request, code: str, number: str):
    dossier = get_dossier(code)
    doc = get_document(dossier, number)
    xml = getattr(doc, "xml", None)
    if xml is None:
        raise Http404("The text of this document has not been imported.")
    response = HttpResponse(xml.xml, content_type="application/xml; charset=utf-8")
    response["Content-Disposition"] = f'inline; filename="{doc.code_raw}.xml"'
    return response

def amendment_cards(dossier: Dossier) -> list[dict]:
    """One card per amendment stored for the dossier, read or not: everything as printed, each part with its anchor."""
    from legislation.models import Amendment
    from legislation.pdftext import flow

    cards = []
    for am in (Amendment.objects.filter(document__dossier=dossier)
               .select_related("document__sheet_reading").prefetch_related("parts", "sponsors__listed_author")):
        sides = {}
        for lang in ("fr", "nl"):
            parts = [p for p in am.parts.all() if p.language == lang]
            sides[lang] = {role: [{"text": flow(p.text), "anchor": p.anchor} for p in parts if p.role == role]
                           for role in ("heading", "marker", "annex", "justification", "footnote")}
            # In printed order: an amendment in parts prints each instruction under the article it is about.
            sides[lang]["text"] = [{"role": p.role, "text": flow(p.text), "anchor": p.anchor} for p in parts if p.role in ("target", "instruction", "proposed")]
        doc = am.document
        cards.append({
            "am": am, "doc": doc, "sides": [("fr", "French", sides["fr"]), ("nl", "Dutch", sides["nl"])],
            "sponsors": list(am.sponsors.all()), "pdf_href": doc.pdf_url if is_safe_link(doc.pdf_url) else "",
            "heading_anchor": next((p.anchor for p in am.parts.all() if p.role == "heading"), ""),
            "withdrawn": " / ".join(x for x in (am.withdrawn_printed_fr, am.withdrawn_printed_nl) if x),
        })
    return cards


def join_names(dossier: Dossier, cards: list[dict]) -> bool:
    """Put on each card what `match_names` stored for its printed names: per signature line and, for an amendment
    read by software, per name in the heading. A text without a stored outcome is shown as printed and nothing more.
    The outcome is looked up by the printed text, so it is the same wherever the text is printed in the legislature.
    Returns whether any outcome is stored for the page."""
    from people.roster import lookup

    texts = {sig["text"] for card in cards for sig in card["am"].signatures}
    texts |= {s.name_printed for card in cards if card["am"].origin == "software" for s in card["sponsors"]}
    found = lookup(dossier.legislature, texts) if texts else {}
    for card in cards:
        card["signed"] = [{"text": sig["text"], "anchor": sig["anchor"], "match": found.get(sig["text"])} for sig in card["am"].signatures]
        card["named"] = ([{"printed": s.name_printed, "match": found[s.name_printed]} for s in card["sponsors"] if s.name_printed in found]
                         if card["am"].origin == "software" else [])
    return bool(found)


def amendments(request, code: str):
    from legislation.handlers import is_amendment_sheet
    from people.names import METHOD_VERSION, ORIGIN_WORDS

    dossier = get_dossier(code)
    sheets = [d for d in dossier.documents.filter(body=dossier.chamber).select_related("text", "sheet_reading") if is_amendment_sheet(d)]
    for d in sheets:
        d.pdf_href = d.pdf_url if is_safe_link(d.pdf_url) else ""
    cards = amendment_cards(dossier)
    read = [c for c in cards if not c["am"].not_read]
    readings = [d.sheet_reading for d in sheets if hasattr(d, "sheet_reading")]
    return render(request, "reader/amendments.html", {
        "matched": join_names(dossier, read), "match_method": METHOD_VERSION, "match_origin": ORIGIN_WORDS,
        "dossier": dossier, "cards": read, "not_read": [c for c in cards if c["am"].not_read],
        "unread": [d for d in sheets if not hasattr(d, "text")],
        # No amendment at all could be read from the sheet's text (the reason is the reading's, when it has one).
        "unparsed": [d for d in sheets if hasattr(d, "text") and not any(c["doc"].pk == d.pk for c in cards)],
        "noted": [d for d in sheets if hasattr(d, "sheet_reading") and d.sheet_reading.open_notes],
        "sheets": sheets, "by_software": any(r.origin == "software" for r in readings),
        "reader_version": next((r.reader_version for r in readings if r.origin == "software"), ""),
        "open_reviews": dossier.review_items.filter(status="open", kind__startswith="amendment").count(),
    })


CHOICE_WORDS = {"yes": "voted yes", "no": "voted no", "abstain": "abstained"}


def decision_cards(dossier: Dossier) -> list[dict]:
    from legislation.models import AmendmentSponsor
    from proceedings.models import Decision
    from proceedings.names import name_key

    sponsors = list(AmendmentSponsor.objects.filter(amendment__document__dossier=dossier, listed_author__isnull=False)
                    .select_related("amendment", "listed_author"))
    cards = []
    decisions = (Decision.objects.filter(dossier=dossier)
                 .select_related("sitting", "roll_call", "amendment__document").order_by("sitting__held_on", "sitting__number", "index"))
    for d in decisions:
        card = {"d": d, "sitting": d.sitting, "roll": d.roll_call, "tablers": [], "groups": [], "speakers": []}
        if d.roll_call is not None:
            ballots = list(d.roll_call.ballots.select_related("member"))
            by_key: dict = {}
            for b in ballots:
                by_key.setdefault(name_key(b.member.name_printed), []).append(b)
            seen = set()
            for s in sponsors:
                author = s.listed_author
                if author.pk in seen and not (d.amendment_id and s.amendment_id == d.amendment_id):
                    continue
                seen.add(author.pk)
                hits = by_key.get(name_key(author.name_raw), [])
                card["tablers"].append({
                    "author": author, "amendment": s.amendment, "of_this": bool(d.amendment_id and s.amendment_id == d.amendment_id),
                    "ballot": hits[0] if len(hits) == 1 else None, "matches": len(hits),
                    "words": CHOICE_WORDS[hits[0].choice] if len(hits) == 1 else "",
                })
            card["tablers"].sort(key=lambda t: (not t["of_this"], t["author"].name_raw))
            # one row per person per decision: a sponsor of several amendments is listed once, for the linked one first
            unique, out = set(), []
            for t in card["tablers"]:
                if t["author"].pk not in unique:
                    unique.add(t["author"].pk)
                    out.append(t)
            card["tablers"] = out
            for choice, label in (("yes", "Yes"), ("no", "No"), ("abstain", "Abstained")):
                names = sorted(b.member.name_printed for b in ballots if b.choice == choice)
                card["groups"].append({"label": label, "count": len(names), "names": names})
            item = d.sitting.passages.filter(index=d.index).values_list("item_number", flat=True).first()
            if item:
                idx = set(d.sitting.passages.filter(item_number=item).values_list("index", flat=True))
                card["speakers"] = [i for i in dossier.interventions.filter(sitting=d.sitting) if i.index in idx]
        cards.append(card)
    return cards


def votes(request, code: str):
    from django.urls import reverse
    from releases.frozen import holds_roll_call

    from .citation import for_vote, formats

    dossier = get_dossier(code)
    cards = decision_cards(dossier)
    for card in cards:
        if card["roll"] is None:
            continue
        roll, sitting = card["roll"], card["sitting"]
        shown = reverse("votes", args=[dossier.code]) + f"#s{sitting.number}-p{card['d'].index}"
        release = release_holding(dossier.code, lambda r: holds_roll_call(r, roll))
        citation = for_vote(dossier, roll, request.build_absolute_uri(shown), (release[0], request.build_absolute_uri(release[1])) if release else None)
        card["cite"] = {"formats": formats(citation), "sources": citation.sources, "summary": "Cite this vote"}
    from .sittings import dossier_vote_cards  # imported here: reader.sittings imports reader.checks, which imports this module

    return render(request, "reader/votes.html", {
        "dossier": dossier, "cards": cards, "bulk": dossier_vote_cards(dossier),
        "open_reviews": dossier.review_items.filter(status="open", kind__in=["decision-link", "vote-totals", "vote-outcome", "vote-subject", "report-changed"]).count(),
        "report_changed": dossier.review_items.filter(status="open", kind="report-changed").first(),
    })


def plenary_record(request, code: str, number: str):
    from proceedings.models import Sitting

    dossier = get_dossier(code)
    sitting = Sitting.objects.filter(jurisdiction=dossier.jurisdiction, chamber=dossier.chamber, legislature=dossier.legislature,
                                     number=int(number), decisions__dossier=dossier).select_related("snapshot").distinct().first()
    if sitting is None:
        raise Http404("No report of that sitting is stored for this dossier.")
    snap = sitting.snapshot
    # A sitting can hold paragraphs kept for several dossiers; show only this dossier's items and the annexes of its votes.
    mine = set(dossier.decisions.filter(sitting=sitting).values_list("index", flat=True)) | set(
        dossier.interventions.filter(sitting=sitting).values_list("index", flat=True))
    stored = list(sitting.passages.all())
    items = {p.item_number for p in stored if p.index in mine and p.item_number}
    starts = sorted(sitting.roll_calls.values_list("annex_index", flat=True))
    own_starts = set(sitting.roll_calls.filter(decisions__dossier=dossier).values_list("annex_index", flat=True))

    def in_own_annex(index: int) -> bool:
        before = [s for s in starts if s <= index]
        return bool(before) and before[-1] in own_starts

    passages = [p for p in stored if (p.kind == "annex" and in_own_annex(p.index)) or (p.kind != "annex" and p.item_number in items)]
    return render(request, "reader/plenary.html", {
        "dossier": dossier, "sitting": sitting, "passages": passages, "snapshot": snap,
        "report_href": snap.url if is_safe_link(snap.url) else "",
    })


COMPARE_PARAMS = ("from", "to", "lang", "row", "change", "engine")


def position(value: str) -> int | None:
    """A row or change number exactly as this site writes it: ASCII digits, no sign, space, separator or leading
    zero. None for anything else: int() alone also reads "+2", " 2", "0_2" and the digits of other scripts, and would
    show the change of another address."""
    if value.isascii() and value.isdigit() and len(value) <= 9 and (value == "0" or value[0] != "0"):
        return int(value)
    return None


def statements(stage) -> list:
    """The pointers between a version and the version whose paragraphs are its text, nearest first. Each is one
    document's own sentence that its text is identical to another's. Empty for a version with its own text."""
    out, seen = [], set()
    while stage.same_as is not None and stage.key not in seen:
        seen.add(stage.key)
        out.append(stage)
        stage = stage.same_as
    return out


def cited_documents(left, right) -> list:
    """Every document a comparison of two versions rests on: the two whose paragraphs are compared, then each document
    whose statement makes those paragraphs the text of a version."""
    documents = [left.source().document, right.source().document] + [p.document for side in (left, right) for p in statements(side)]
    return list({d.code_raw: d for d in documents}.values())


def unread_passages(left, right, language: str) -> list[dict]:
    """Per version that holds passages of the compared language that could not be read: {stage, document, pages: [(page, anchor of its first such
    passage)]}. Two versions that are one document's same text are listed once."""
    sides = [left] if left.source().pk == right.source().pk else [left, right]
    out = []
    for stage in sides:
        pages: dict[int, str] = {}
        for anchor, page, _ in stage.unread(language):
            pages.setdefault(page, anchor)
        if pages:
            out.append({"stage": stage, "document": stage.source().document, "pages": sorted(pages.items())})
    return out


def compare_context(dossier, params: dict, *, stages=None, urls: dict | None = None, proposed: str = "", discussed: bool = False) -> dict:
    """Everything the comparison shows, for the page, the HTMX fragment and the release-pinned page alike.
    `stages` are the versions to compare when they are not the dossier's stored ones (a release's frozen versions);
    `urls` are the addresses of the comparison and of one change, which differ for a release. `proposed`: "rows" also looks,
    for every changed paragraph, for the amendments read for the dossier that propose its wording; "index" only
    prepares that wording, for the one change the inspector asks about (never for a release, whose page says so; not
    for the counts of reader.changes, which do not use it). `discussed`: every reworded, moved or removed paragraph also gets
    the passages the dossier's documents print under its article number (reader.discussion; never for a release)."""
    from django.urls import reverse

    from legislation.diffing import ENGINE_VERSION

    from .compared import compared

    frozen = stages is not None
    if not frozen:
        stages = list(dossier.text_stages.select_related("document", "same_as"))
    ctx = {"dossier": dossier, "stages": stages, "error": "", "result": None, "engine": ENGINE_VERSION, "frozen": frozen,
           "detected": any(s.origin == "detected" for s in stages),
           "urls": urls or {"compare": reverse("compare", args=[dossier.code]), "change": reverse("compare-change", args=[dossier.code])}}
    if proposed and not frozen:
        from legislation.models import Amendment

        # Known before anything can go wrong below: the page says whether amendments were read whatever it can show.
        ctx["amendments_read"] = Amendment.objects.filter(document__dossier=dossier, not_read="").exists()
        from .sittings import vote_days

        ctx["vote_days"] = vote_days(dossier)  # only dates and a link: a vote is never given as the cause of a change
    if len(stages) < 2:
        ctx["only"] = stages[0] if stages else None
        ctx["error"] = ("Software could mark out only one version of this text in the stored documents, so there is nothing to compare it with."
                        if ctx["detected"] else "No two versions of this text have been identified, so nothing is compared.")
        from .changes import main_text_stored

        if not frozen and not main_text_stored(dossier):
            ctx["error"] += " The text of the main document is not stored here."
        return ctx
    by_key = {s.key: s for s in stages}
    left = by_key.get(params["from"]) if "from" in params else stages[0]
    right = by_key.get(params["to"]) if "to" in params else stages[-1]
    if left is None or right is None:
        ctx["error"] = "That version is not known for this dossier."
        return ctx
    try:
        common = [lang for lang in left.languages() if lang in right.languages()]
    except ValueError:  # a version's first or last block is no longer among the stored blocks
        ctx["error"] = "One of these versions can no longer be located in the stored documents; the dossier has to be imported again."
        return ctx
    lang = params["lang"] if "lang" in params else (common[0] if common else "")
    ctx.update(left=left, right=right, languages=[(c, LANGUAGE_NAMES[c]) for c in common], lang=lang)
    if lang not in common:
        ctx["error"] = "The two versions have no text in that language."
        return ctx
    ctx["unread"] = unread_passages(left, right, lang)
    # With their stored line ends where the versions have them (a release holds each paragraph on one line): from the
    # lines the comparison reads a word broken at a line end and a heading that stands inside a block.
    left_printed, right_printed = left.printed(lang), right.printed(lang)
    result, ctx["headings_cut"] = compared(left_printed, right_printed)
    # Same text by statement: every pointer on either side is one document's own sentence, and each is cited.
    pointers = [s for s in (left, right) if s.same_as_id] if left.pk != right.pk and left.source().pk == right.source().pk else []
    # A paragraph moved without another word has no marked word to select.
    ctx["marked"] = not pointers and any(part["change"] is not None for row in result.rows for part in row.parts)
    ctx.update(result=result, pointers=pointers, lang_name=LANGUAGE_NAMES[lang], q=f"from={left.key}&to={right.key}&lang={lang}",
               left_doc=left.source().document, right_doc=right.source().document)
    if proposed and not frozen:
        from legislation.matching import MATCHER_VERSION, ProposedIndex
        from legislation.models import Amendment

        # An amendment that was not read has no proposed wording stored, so only what was read can match.
        index = ProposedIndex(Amendment.objects.filter(document__dossier=dossier, not_read="").select_related("document").prefetch_related("parts"), lang)
        matched = 0
        if index and proposed == "rows":
            for row in result.rows:
                added = [part["added"] for part in row.parts if part["change"] is not None and part["added"]] if row.kind in ("changed", "moved", "inserted") else []
                row.proposed = index.for_paragraph(added, row.right_text) if added else []
                matched += bool(row.proposed)
        ctx.update(proposed_index=index, matched_rows=matched, matcher=MATCHER_VERSION)
    if discussed and not frozen:
        from .discussion import attach

        from legislation.discussion import MAIN_VERSION, REPORT_VERSION

        ctx.update(discussed_rows=attach(result.rows, dossier, ctx["left_doc"], lang), discussion_versions=f"{MAIN_VERSION}, {REPORT_VERSION}")
    if not frozen:
        # The permanent form of this view exists only when the latest release froze exactly the paragraphs compared
        # here, read from the same copies of the PDFs: a reference prints the digests of the copies stored now.
        # A release holds no line ends, so a comparison that read anything from them is not the release's comparison.
        from releases.frozen import holds_paragraphs, holds_pdf

        left_paragraphs, right_paragraphs = ([(p[0], p[1]) for p in side] for side in (left_printed, right_printed))
        release = None if result.line_ends or ctx["headings_cut"] else release_holding(
            dossier.code, lambda r: holds_paragraphs(r, left.key, lang, left_paragraphs) and holds_paragraphs(r, right.key, lang, right_paragraphs)
            and all(holds_pdf(r, d.number, d.body, d.text.snapshot.sha256) for d in cited_documents(left, right)))
        if release:
            ctx["pinned"] = {"number": release[0], "compare": reverse("release-compare", args=[release[0], dossier.code]),
                             "change": reverse("release-change", args=[release[0], dossier.code])}
    return ctx


def refused(dossier, message: str, plain: str) -> dict:
    """The context of a comparison that is not made because the address cannot be read; `plain` is the address of
    the comparison without parameters, offered as the way on."""
    return {"dossier": dossier, "stages": [], "error": message, "result": None, "plain": plain}


def wants_fragment(request) -> bool:
    """HTMX asks for a fragment, except when it restores a page from its history: then it needs the whole page."""
    return bool(request.headers.get("HX-Request")) and not request.headers.get("HX-History-Restore-Request")


def compare_response(request, dossier, *, page: str = "reader/compare.html", pin: dict | None = None):
    """The comparison page or its HTMX fragment. `pin` makes it the comparison of a release: {"stages", "urls",
    "sources", "release_number"} for the contexts and "extra" for the page (see releases.views)."""
    from django.urls import reverse

    hx = wants_fragment(request)
    frozen = {k: pin[k] for k in ("stages", "urls")} if pin else {}
    plain = pin["urls"]["compare"] if pin else reverse("compare", args=[dossier.code])
    try:
        params = read_query(request.GET, COMPARE_PARAMS)
        if "change" in params and "row" not in params:
            raise BadQuery("A change is named by row and change together; this address gives change without row.")
    except BadQuery as exc:
        ctx, status = refused(dossier, str(exc), plain), 400
    else:
        # With a row, the page restores the selected change beside the comparison (a copied link reopens the same view).
        selected = "row" in params
        if selected:
            ctx = with_change_citation(request, change_context(dossier, params, rows=True, **frozen,
                                                               **({k: pin[k] for k in ("sources", "release_number")} if pin else {})))
        else:
            ctx = compare_context(dossier, params, proposed="rows", discussed=settings.DISCUSSION_SHOWN, **frozen)
            if not ctx["error"] and params.get("engine", ctx["engine"]) != ctx["engine"]:
                ctx["change_error"] = (f"This address names comparison software {params['engine'][:40]}; this site now runs {ctx['engine']}. "
                                       "The comparison shown is made by the running software, and no change is selected.")
        ctx["selected"] = selected
        if selected and ctx["error"] and ctx.get("result") is not None:
            # The comparison itself is fine; only the change named is not part of it. Show both, and answer "not found".
            ctx["change_error"], ctx["error"] = ctx["error"], ""
        if ctx["error"] and len(ctx["stages"]) < 2 and params and not pin:
            ctx["error"] += " The address asks for particular versions, a language or a change, and this dossier has no comparison to show them in."
        # Only the plain address of a dossier without two versions is a page that says so (200). Anything an address
        # names and the site cannot show is "not found"; a release without two versions has no comparison to address.
        status = 404 if ctx.get("change_error") or (ctx["error"] and (len(ctx["stages"]) >= 2 or pin or params)) else 200
    ctx["hx"] = hx
    ctx.update(pin["extra"] if pin else {})
    if not hx and not pin:
        # The block stands outside the part HTMX replaces: it is about the first and last version, whatever is selected.
        # A release's comparison shows none: the stored counts are of the working copy, not of the frozen texts.
        from .changes import change_block

        ctx["changes"] = change_block(dossier, ctx["stages"] or None)
        from .checks import bounds_line

        ctx["cross"] = bounds_line(dossier, ctx["stages"] or None)  # outside the fragment and not in a release, like the block above
    # HTMX does not show the body of an error answer, so a fragment always goes out as 200 and carries the explanation.
    response = render(request, "reader/_compare_result.html" if hx else page, ctx, status=200 if hx else status)
    response["Vary"] = "HX-Request"
    return response


def compare(request, code: str):
    return compare_response(request, get_dossier(code))


LANES = [("dossier", "Dossier and documents"), ("committee", "Committee"), ("plenary", "Plenary"), ("senate", "Senate"), ("other", "Other procedure")]


def stage_lane(stage_label: str) -> str:
    """The lane of a procedure-calendar line, read from the stage name the dossier page prints (Dutch or French).
    A name that says none of the three goes to "other": nothing is guessed."""
    label = stage_label.upper()
    if "SENAAT" in label or "SÉNAT" in label or "SENAT" in label:
        return "senate"
    if label.startswith(("COMMISSIE", "COMMISSION")):
        return "committee"
    if label.startswith(("PLENAIRE", "PLENUM", "SÉANCE PLÉNIÈRE", "SEANCE PLENIERE")):
        return "plenary"
    return "other"


def timeline_entries(dossier: Dossier) -> list[dict]:
    """One dated list from two kinds of record, the dossier page and the plenary reports. Entries are never merged: two sources giving the same day stay two lines."""
    from django.urls import reverse

    entries = []
    page = "the dossier page"
    submitted = "Submitted" if dossier.submission_label_printed is not False else "Submitted (date printed without a label on the dossier page)"
    for label, value in ((submitted, dossier.submitted_on), ("Chamber vote, date as listed on the dossier page", dossier.chamber_vote_on),
                         ("Senate vote, date as listed on the dossier page", dossier.senate_vote_on), ("Date of the law" + (f" ({LAW_AFTER_GAZETTE_NOTE})" if law_after_gazette(dossier) else ""), dossier.law_dated_on),
                         ("Published in the Official Gazette", dossier.gazette_published_on)):
        if value:
            entries.append({"on": value, "rank": 0, "kind": "Milestone", "text": label, "lang": "", "href": "", "source": page,
                            "lane": "senate" if label.startswith("Senate vote") else "plenary" if label.startswith("Chamber vote") else "dossier"})
    for doc in dossier.documents.all():
        if doc.filed_on:
            own = doc.body == dossier.chamber
            entries.append({"on": doc.filed_on, "rank": 1, "kind": "Document", "lang": "nl", "lane": "dossier" if own else "senate",
                            "text": f"{doc.code_raw if own else 'Senate document ' + doc.code_raw}: {doc.type_label}",
                            "href": reverse("document", args=[dossier.code, doc.number]) if own else "", "source": page})
    for e in dossier.stage_events.all():
        entries.append({"on": e.on, "rank": 2, "kind": "Procedure", "lang": "nl", "lane": stage_lane(e.stage_label), "text": f"{e.stage_label} · {e.organ}: {e.label}" if e.organ else f"{e.stage_label}: {e.label}",
                        "href": "", "source": "the procedure calendar on the dossier page"})
    for d in dossier.decisions.select_related("sitting", "roll_call", "amendment__document").order_by("sitting__held_on", "sitting__number", "index"):
        if d.kind == "statement":
            what = f"The chair states that amendment {d.amendment.number} is withdrawn" if d.amendment else "Statement by the chair"
        else:
            rc = d.roll_call
            target = (f"amendment {d.amendment.number} (document {d.amendment.document.number})" if d.amendment
                      else "the whole text" if d.whole_text else "a question not linked to an amendment")
            what = (f"Vote {rc.number} on {target}: {rc.yes} yes, {rc.no} no, {rc.abstain} abstained"
                    + (" (result of the previous vote applied)" if d.kind == "carried-over" else ""))
        entries.append({"on": d.sitting.held_on, "rank": 3, "kind": "Plenary", "lane": "plenary", "lang": "", "text": what, "seq": (d.sitting.number, d.index),
                        "href": reverse("plenary", args=[dossier.code, d.sitting.number]) + f"#p{d.index}",
                        "source": f"the report of plenary sitting {d.sitting.number}, paragraph {d.index}; the link to an amendment or to the whole text is an editor's"})
    from .sittings import vote_days

    for day in vote_days(dossier):
        entries.append({"on": day, "rank": 3, "kind": "Plenary", "lane": "plenary", "lang": "", "text": "One or more votes that print this dossier's number",
                        "href": reverse("votes", args=[dossier.code]), "source": "the plenary report, read by software and not checked by an editor"})
    entries.sort(key=lambda e: (e["on"], e["rank"], e.get("seq", (0, 0))))
    return entries


def timeline(request, code: str):
    dossier = get_dossier(code)
    entries = timeline_entries(dossier)
    used = {e["lane"] for e in entries}
    lanes = [(key, name) for key, name in LANES if key in used]
    names = dict(LANES)
    days = []
    for e in entries:
        if not days or days[-1]["on"] != e["on"]:
            days.append({"on": e["on"], "cells": [{"lane": key, "name": name, "entries": []} for key, name in lanes]})
        e["lane_name"] = names[e["lane"]]
        next(c for c in days[-1]["cells"] if c["lane"] == e["lane"])["entries"].append(e)
    return render(request, "reader/timeline.html", {"dossier": dossier, "days": days, "lanes": lanes, "count": len(entries)})


def change_context(dossier, params: dict, *, stages=None, urls: dict | None = None, sources=None, release_number: int | None = None,
                   rows: bool = False) -> dict:
    """One change of a comparison, with everything the records say about it: the words before and after, where
    they are printed, which tabled amendment proposes them, what was decided on that amendment, and the same
    paragraph in every version, and the passages the documents print under the number of its article. For a release (`stages`, `urls`, `sources` and `release_number` given) only what its
    frozen texts say: amendments are not matched. `sources(document)` gives the stored copy a document's text was read
    from, for the reference; the reference itself is added by with_change_citation, which knows the host."""
    from legislation.diffing import normalise_paragraphs
    from legislation.matching import MATCHER_VERSION, MIN_CONTAINED, trace

    from .citation import Source

    frozen = stages is not None
    # `rows`: the comparison is shown with the change, so its paragraphs get their amendment lines too.
    ctx = compare_context(dossier, params, stages=stages, urls=urls, proposed="rows" if rows else "index", discussed=settings.DISCUSSION_SHOWN)
    ctx["matcher"] = MATCHER_VERSION
    if ctx["error"]:
        return ctx
    if "engine" in params and params["engine"] != ctx["engine"]:
        # A row number means something only for the comparison software that counted it.
        ctx["error"] = (f"This address selects a change as numbered by comparison software {params['engine'][:40]}; this site now runs "
                        f"{ctx['engine']}, which may number the changes differently. Pick the change again in the comparison.")
        return ctx
    # A row or change that is not a number as this site writes it names no change: "not found", as the change
    # detail has answered since it exists (change-detail specification), never the change of another spelling.
    index, change_index = position(params.get("row", "")), position(params.get("change", "0"))
    row = change = None
    if index is not None and change_index is not None and index < len(ctx["result"].rows):
        row = ctx["result"].rows[index]
        change = row.change(change_index)
    if row is None or change is None or row.kind == "equal":
        ctx["error"] = "That change is not part of this comparison. The versions may have been imported again; pick the change on the comparison page."
        return ctx
    lang = ctx["lang"]
    cards, reports = [], []
    proposed = ctx.get("proposed_index")  # the wording the dossier's read amendments propose; None for a release
    if not frozen:
        added = change["added"]
        for m in proposed.matches(added, row.right_text) if added else []:
            decisions = sorted(m.amendment.decisions.select_related("roll_call", "sitting"), key=lambda d: (d.sitting.held_on, d.sitting.number, d.index))
            cards.append({"match": m, "amendment": m.amendment, "sponsors": list(m.amendment.sponsors.select_related("listed_author")), "decisions": decisions,
                          "withdrawn": bool(m.amendment.withdrawn_printed_fr or m.amendment.withdrawn_printed_nl),
                          "percent": round(m.similarity * 100)})
        reports = [d for d in dossier.documents.filter(body="K") if "VERSLAG" in d.type_label.upper() or "RAPPORT" in d.type_label.upper()]
        from .discussion import preview

        # The passages printed under the number of the article this paragraph stands under in the earlier version.
        ctx["discussed"] = [{**found, **preview(found["passage"])} for found in getattr(row, "discussed", [])]
        ctx["article"] = getattr(row, "article", "")
    ctx.update(
        row=row, change=change, row_index=index, change_index=change_index, cards=cards, has_amendments=ctx.get("amendments_read", False), shortest=MIN_CONTAINED, committee_reports=reports,
        history=trace(ctx["stages"], lang, row.right_text or row.left_text, lambda st, lg: [(p[0], p[1]) for p in normalise_paragraphs(st.printed(lg))],
                      known={ctx["left"].key: (row.left_ref, row.left_text), ctx["right"].key: (row.right_ref, row.right_text)}),
        reference=ctx["right"].label if row.right_text else ctx["left"].label,
        back=f"?from={ctx['left'].key}&to={ctx['right'].key}&lang={lang}",
    )
    # The reference of this change. Its address is the release-pinned one when a release holds the texts compared.
    here = f"{ctx['q']}&row={index}&change={change_index}&engine={ctx['engine']}"
    pinned = ctx.get("pinned")
    ctx["restore"] = f"{ctx['urls']['compare']}?{here}"
    left_doc, right_doc = ctx["left_doc"], ctx["right_doc"]
    sources = sources or (lambda document: Source.of(document.text.snapshot, document.code_raw))

    def stated(stage) -> tuple:  # (document that makes the statement, its paragraph, document it names), one per pointer
        return tuple((p.document.code_raw, p.evidence_anchor, p.same_as.document.code_raw) for p in statements(stage))

    ctx["cite_values"] = dict(
        code=dossier.code, title=dossier.title, left_label=ctx["left"].label, right_label=ctx["right"].label, left_code=left_doc.code_raw,
        right_code=right_doc.code_raw, left_ref=row.left_ref, right_ref=row.right_ref, lang=lang, engine=ctx["engine"], row=index,
        change=change_index, left_key=ctx["left"].key, right_key=ctx["right"].key, left_stated=stated(ctx["left"]), right_stated=stated(ctx["right"]),
        sources=tuple(sources(d) for d in cited_documents(ctx["left"], ctx["right"])), software_found=ctx["detected"],
        site_path=f"{pinned['compare']}?{here}" if pinned else ctx["restore"],
        release=(pinned["number"], f"{pinned['compare']}?{here}") if pinned else (release_number, ctx["restore"]) if frozen else None,
    )
    return ctx


def with_change_citation(request, ctx: dict) -> dict:
    """Adds the reference of the selected change to a context made by change_context, with absolute addresses."""
    from .citation import for_change, formats

    values = ctx.pop("cite_values", None)
    if values is None:
        return ctx
    release = values.pop("release")
    citation = for_change(site_url=request.build_absolute_uri(values.pop("site_path")),
                          release=(release[0], request.build_absolute_uri(release[1])) if release else None, **values)
    ctx["cite"] = {"formats": formats(citation), "sources": citation.sources, "summary": "Cite this change"}
    return ctx


def change_response(request, dossier, *, page: str = "reader/change.html", pin: dict | None = None):
    """The detail of one change, as a page or as the HTMX fragment shown beside the comparison."""
    from django.urls import reverse

    hx = wants_fragment(request)
    try:
        params = read_query(request.GET, COMPARE_PARAMS)
    except BadQuery as exc:
        ctx, status = refused(dossier, str(exc), pin["urls"]["compare"] if pin else reverse("compare", args=[dossier.code])), 400
    else:
        ctx, status = with_change_citation(request, change_context(dossier, params, **({k: pin[k] for k in ("stages", "urls", "sources", "release_number")} if pin else {}))), 404
    ctx["hx"] = hx
    ctx.update(pin["extra"] if pin else {})
    response = render(request, "reader/_change_detail.html" if hx else page, ctx, status=status if ctx["error"] and not hx else 200)
    response["Vary"] = "HX-Request"
    return response


def compare_change(request, code: str):
    return change_response(request, get_dossier(code))
