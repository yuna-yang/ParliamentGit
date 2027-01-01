"""Search over the titles of dossiers and the stored paragraphs of document texts.

A result is a passage: a paragraph (or a title) with the reader's words marked, and where it stands. Nothing is
inferred: a passage is a piece of a stored text, shown with the language the extractor stored for it and with the
standing warning when the document's version of the text was located by software.

The query is read here, once, into words, phrases, excluded terms and alternatives; the same reading drives both ways
of searching (`legislation.searchindex.backend`): PostgreSQL full-text search with one configuration per language, or
a deliberately simple LIKE on the same tables for local runs on SQLite.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import reduce
from operator import and_, or_
from urllib.parse import urlencode

from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank, SearchVector
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Case, F, FloatField, IntegerField, Q, TextField, Value, When
from django.db.models.functions import Cast
from django.shortcuts import render
from django.urls import reverse

from legislation.bulktexts import adopted_text_q
from legislation.discussion import is_report, report_q
from legislation.handlers import amendment_sheet_q, is_amendment_sheet
from legislation.models import DocumentText, TextBlock, TextStage
from legislation.pdftext import TEXT_ROLES, flow
from legislation.searchindex import CONFIGS, backend, not_indexed, search_text
from sources.models import Document, Dossier

from .changes import NONE, main_type, type_gloss
from .members import on_author
from .views import LANGUAGE_NAMES, BadQuery, read_query

QUERY_MAX = 100  # characters
TERMS_MAX = 12
WORD_MIN = 2  # letters or digits together in the longest word a query (each alternative of it) must hold
PER_PAGE = 20
RESULTS_MAX = 1000  # passages listed for one query; the page says when more match
TITLES_FIRST = 10  # titles listed before the paragraphs when both are searched; "titles only" lists them all
PASSAGE_MAX = 700  # characters of a passage shown; a longer paragraph is cut around its first marked word
PARAMS = ("q", "lang", "type", "status", "in", "page")
PLACES = (("", "titles and texts"), ("title", "titles only"), ("text", "texts only"))
TITLE_LANGUAGE = "nl"  # the dossier page read is the Dutch one
# The places a search looks in, as the page names them: the titles, and the paragraphs by their stored language.
TITLES = "titles"
PARAGRAPHS = {"nl": "Dutch paragraphs", "fr": "French paragraphs", "de": "German paragraphs", "und": "paragraphs without a determined language"}
STATUS_SEPARATOR = "|"  # between the labels of one printed status, in the address
# Marks around a matched word in a passage made by the database. Private-use characters: they occur in no stored text
# (checked on the local database), and a passage is escaped piece by piece whatever it holds.
START, STOP = "\ue000", "\ue001"


class QueryError(ValueError):
    """The reader's query cannot be searched; the message is shown on the page."""


@dataclass(frozen=True)
class Term:
    """A word or a quoted phrase; `negated` when it must not occur."""

    words: tuple[str, ...]
    negated: bool = False

    @property
    def text(self) -> str:
        return " ".join(self.words)

    @property
    def runs(self) -> tuple[str, ...]:
        """The letters and digits that stand together in the term: what the full-text search reads as its words
        (a_b and a:b are the letters a and b to it, l'article is l and article)."""
        return tuple(run for word in self.words for run in _RUN.findall(word))

    def __str__(self) -> str:
        return ("-" if self.negated else "") + (f'"{self.text}"' if len(self.words) > 1 else self.text)


@dataclass(frozen=True)
class Query:
    """Alternatives (separated by OR in what the reader typed), each a list of terms that must all hold."""

    alternatives: tuple[tuple[Term, ...], ...]

    def __str__(self) -> str:
        return " OR ".join(" ".join(str(term) for term in terms) for terms in self.alternatives)

    @property
    def wanted(self) -> list[str]:
        """The words a passage is marked for: those of the terms that are not excluded."""
        return list(dict.fromkeys(word for terms in self.alternatives for term in terms if not term.negated for word in term.words))


_TOKEN = re.compile(r'(-?)"([^"]*)"|(\S+)')
_EDGES = re.compile(r"^[\W_]+|[\W_]+$")
_RUN = re.compile(r"[^\W_]+")  # letters and digits that stand together, see Term.runs


def _words(text: str) -> tuple[str, ...]:
    """The words of a term as typed, without the punctuation around each (a comma after a word, brackets, quotes)."""
    return tuple(word for word in (_EDGES.sub("", piece) for piece in text.split()) if word)


def parse(raw: str) -> Query | None:
    """Read what the reader typed. None for an empty query; QueryError for one that is not searched.

    words: all must occur · "a phrase" · -word or -"a phrase": must not occur · OR (in capitals) between groups of words."""
    raw = " ".join(raw.split())
    if not raw:
        return None
    if len(raw) > QUERY_MAX:
        raise QueryError(f"The query is {len(raw)} characters long; the longest query this page searches is {QUERY_MAX} characters.")
    alternatives: list[list[Term]] = [[]]
    for minus, phrase, word in _TOKEN.findall(raw):
        if word == "OR":
            alternatives.append([])
            continue
        negated = bool(minus) or (word.startswith("-") and len(word) > 1)
        words = _words(phrase if not word else word.lstrip("-") if negated else word)
        if words:
            alternatives[-1].append(Term(words, negated))
    if len(alternatives) > 1 and not all(alternatives):
        raise QueryError("OR stands between two groups of words; this query has nothing on one side of it.")
    if not alternatives[0]:
        raise QueryError("The query holds no letters or digits to look for.")
    if sum(len(terms) for terms in alternatives) > TERMS_MAX:
        raise QueryError(f"The query has more than {TERMS_MAX} words or phrases; search for fewer at a time.")
    for terms in alternatives:
        wanted = [run for term in terms if not term.negated for run in term.runs]
        if not wanted:
            raise QueryError("A query cannot consist of excluded words only: name at least one word that must occur"
                             + (" on each side of OR." if len(alternatives) > 1 else "."))
        if max(len(run) for run in wanted) < WORD_MIN:
            raise QueryError(f"The query is too short: give at least one word with {WORD_MIN} or more letters or digits together.")
    return Query(tuple(tuple(terms) for terms in alternatives))


# ---------------------------------------------------------------- the two ways of matching


def like(query: Query, field: str) -> Q:
    """The simple search: every word somewhere in the field, upper or lower case alike. A phrase is all of its words."""
    def term_q(term: Term) -> Q:
        held = reduce(and_, (Q(**{f"{field}__icontains": word}) for word in term.words))
        return ~held if term.negated else held

    return reduce(or_, (reduce(and_, (term_q(term) for term in terms)) for terms in query.alternatives))


def listing(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


@dataclass(frozen=True)
class Reading:
    """A query as the full-text search reads it: per text search configuration what PostgreSQL is asked (None where
    nothing of the query can be looked for), and what the page says about the words that are not looked for."""

    queries: dict
    notes: tuple = ()


def read_full_text(query: Query, places: list[tuple[str, str]]) -> Reading:
    """Read the query in the configuration of every place searched: (name on the page, configuration). Each term is a
    phrase of adjacent words in their word forms.

    A configuration keeps nothing of its language's very common words (de, het; le, la). PostgreSQL drops them from
    the query without a word, which turns "de -wet" into "everything without wet", "-het" into nothing and
    -"van de wet" into "without wet". So the database is asked first what it would drop: of every term whether anything
    is left of it, and of every word in it (Term.runs) whether it is looked for. Then: an excluded term with a word
    that is not looked for is refused (QueryError); a side of OR with no wanted term left finds nothing in that
    configuration; a query of which nothing is left anywhere is refused; and whatever was left out is said in the notes."""
    configs = list(dict.fromkeys(config for _, config in places))
    terms = list(dict.fromkeys(term for side in query.alternatives for term in side))
    pairs = [(config, text) for config in configs for text in dict.fromkeys(text for term in terms for text in (term.text, *term.runs))]
    if not pairs:  # no place to search: nothing is asked and nothing is found
        return Reading({})
    with connection.cursor() as cursor:
        cursor.execute("SELECT " + ", ".join(["numnode(phraseto_tsquery(%s::regconfig, %s))"] * len(pairs)), [value for pair in pairs for value in pair])
        dropped = {pair for pair, nodes in zip(pairs, cursor.fetchone()) if not nodes}

    def gone(term: Term, config: str) -> list[str]:
        """The words of the term the configuration does not look for; the whole term when nothing is left of it though
        each of its words is looked for alone."""
        return [run for run in term.runs if (config, run) in dropped] or ([term.text] if (config, term.text) in dropped else [])

    def is_are(words: list[str]) -> str:
        return f"{listing(words)} {'is' if len(words) == 1 else 'are'}"

    for term in (term for term in terms if term.negated):
        where = [name for name, config in places if gone(term, config)]
        if where:
            words = list(dict.fromkeys(word for _, config in places for word in gone(term, config)))
            raise QueryError(f"{term} cannot be applied: {is_are(words)} too common to be looked for in {listing(where)}, so this page cannot "
                             "tell which passages hold it. Take it out of the query, or search only a place where it is looked for.")

    def term_q(term: Term, config: str):
        held = SearchQuery(term.text, config=config, search_type="phrase")
        return ~held if term.negated else held

    queries = {}
    for config in configs:  # a term is left when the database keeps something of it
        sides = [[term for term in side if (config, term.text) not in dropped] for side in query.alternatives]
        sides = [reduce(and_, (term_q(term, config) for term in side)) for side in sides if any(not term.negated for term in side)]
        queries[config] = reduce(or_, sides) if sides else None
    wanted = [term for term in terms if not term.negated]
    skipped = [name for name, config in places if queries[config] is None]
    notes = []
    if skipped:
        common = list(dict.fromkeys(word for name, config in places if name in skipped for term in wanted for word in gone(term, config)))
        if len(skipped) == len(places):
            raise QueryError(f"This query is not searched: {is_are(common)} too common to be looked for in {listing(skipped)}. Add a less common word.")
        notes.append(f"Not searched for this query: {listing(skipped)}. {is_are(common)} too common to be looked for there.")
    left_out: dict[str, list[str]] = {}
    for name, config in places:
        if name not in skipped:
            for word in dict.fromkeys(word for term in wanted for word in gone(term, config)):
                left_out.setdefault(word, []).append(name)
    if left_out:
        notes.append("Too common to be looked for, and left out of the search there: "
                     + "; ".join(f"{word} ({', '.join(names)})" for word, names in left_out.items()) + ".")
    return Reading(queries, tuple(notes))


def pieces(marked: str) -> list[tuple[str, bool]]:
    """A passage marked by the database with START and STOP, as pieces of (text, marked or not)."""
    out = []
    for i, part in enumerate(re.split(f"{START}(.*?){STOP}", marked, flags=re.DOTALL)):
        if part:
            out.append((part, i % 2 == 1))
    return out


def mark(text: str, words: list[str]) -> list[tuple[str, bool]]:
    """The simple search's marking: every occurrence of a wanted word, as pieces of (text, marked or not)."""
    pattern = "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))
    return [(part, i % 2 == 1) for i, part in enumerate(re.split(f"({pattern})", text, flags=re.IGNORECASE)) if part]


def shorten(parts: list[tuple[str, bool]], limit: int = PASSAGE_MAX) -> list[tuple[str, bool]]:
    """A passage of at most `limit` characters: a longer one starts a little before its first marked word and is cut
    after the limit, with "…" where text was left out."""
    total = sum(len(text) for text, _ in parts)
    if total <= limit:
        return parts
    first = position = 0
    for text, hit in parts:
        if hit:
            first = position
            break
        position += len(text)
    start = max(0, first - limit // 4)
    end = min(total, start + limit)
    out, position = [], 0
    for text, hit in parts:
        low, high = max(start, position), min(end, position + len(text))
        if low < high:
            out.append((text[low - position:high - position], hit))
        position += len(text)
    return ([("… ", False)] if start else []) + out + ([(" …", False)] if end < total else [])


# ---------------------------------------------------------------- finding


@dataclass(frozen=True)
class Filters:
    language: str = ""  # "" = every language
    kind: str = ""  # type printed for the main document; NONE = none printed; "" = any
    status: tuple | None = None  # the whole printed list of status labels; () = none printed; None = any
    place: str = ""  # "", "title" or "text"


def searches_titles(filters: Filters) -> bool:
    return filters.place != "text" and filters.language in ("", TITLE_LANGUAGE)


def places(filters: Filters) -> list[tuple[str, str]]:
    """(name on the page, text search configuration) of every place the filters leave to search, titles first."""
    out = [(TITLES, CONFIGS[TITLE_LANGUAGE])] if searches_titles(filters) else []
    if filters.place != "title":
        out += [(PARAGRAPHS[language], CONFIGS[language]) for language in ([filters.language] if filters.language else CONFIGS)]
    return out


def dossiers_within(filters: Filters):
    """The dossiers the filters on type and status leave, as a query of ids; None when neither is set."""
    if not filters.kind and filters.status is None:
        return None
    dossiers = Dossier.objects.all()
    if filters.kind:
        dossiers = dossiers.annotate(kind=main_type()).filter(kind="" if filters.kind == NONE else filters.kind)
    if filters.status is not None:
        dossiers = dossiers.filter(status_labels=list(filters.status))
    return dossiers.values("pk")


def title_hits(query: Query, filters: Filters, limit: int, reading: Reading | None = None) -> list[int]:
    """reading: the query as the full-text search reads it; None for the simple search."""
    if not searches_titles(filters):
        return []
    dossiers = Dossier.objects.annotate(n=Cast("number", IntegerField()))
    within = dossiers_within(filters)
    if within is not None:
        dossiers = dossiers.filter(pk__in=within)
    if reading is not None:
        config = CONFIGS[TITLE_LANGUAGE]
        found = reading.queries[config]
        if found is None:
            return []
        dossiers = (dossiers.annotate(words=SearchVector("title", config=config)).filter(words=found)
                    .annotate(rank=SearchRank(F("words"), found)).order_by("-rank", "-legislature", "-n"))
    else:
        dossiers = dossiers.filter(like(query, "title")).order_by("-legislature", "-n")
    return list(dossiers.values_list("pk", flat=True)[:limit])


def block_hits(query: Query, filters: Filters, limit: int, reading: Reading | None = None) -> list[int]:
    if filters.place == "title" or limit <= 0:
        return []
    blocks = TextBlock.objects.filter(role__in=TEXT_ROLES)
    if filters.language:
        blocks = blocks.filter(language=filters.language)
    within = dossiers_within(filters)
    if reading is not None:
        if within is not None:
            # The filter on type or status is turned into the document texts it leaves (a few thousand numbers at most)
            # before the index is read. Given as a condition on the dossier, PostgreSQL walked every paragraph of those
            # dossiers and tested each one, without the index: 1.5 to 3.5 s for a common word against 0.04 to 0.24 s
            # this way (measured 2026-12-25, see README "Verified").
            blocks = blocks.filter(doc_text__in=list(DocumentText.objects.filter(document__dossier__in=within).values_list("pk", flat=True)))
        found = {config: reading.queries[config] for config in ([CONFIGS[filters.language]] if filters.language else CONFIGS.values())
                 if reading.queries[config] is not None}
        if not found:
            return []
        configs = list(found)
        # A paragraph is matched, ranked and marked in the configuration its vector was built with. The rank is the
        # database's own (how often the words occur); it is not divided by the length of the paragraph, which would put
        # headings of one or two words first.
        matched = reduce(or_, (Q(search__config=config, search__vector=found[config]) for config in configs))
        rank = Case(*[When(search__config=config, then=SearchRank(F("search__vector"), found[config])) for config in configs],
                    default=Value(0.0), output_field=FloatField())
        return list(blocks.filter(matched).annotate(rank=rank).order_by("-rank", "pk").values_list("pk", flat=True)[:limit])
    if within is not None:
        blocks = blocks.filter(doc_text__document__dossier__in=within)
    # One pass over the block table in the order of its index, stopped at the limit; what it finds is then put in the
    # order of the dossiers, newest first. shortcut: no ranking and no index, about a second per search on 1.2 million
    # blocks; local runs only.
    rows = list(blocks.filter(like(query, "text")).order_by("-doc_text_id", "-order")
                .values_list("pk", "doc_text__document__dossier__legislature", "doc_text__document__dossier__number",
                             "doc_text__document__number", "order")[:limit])
    rows.sort(key=lambda r: (-r[1], -int(r[2]) if r[2].isdigit() else 0, r[3], r[4]))
    return [row[0] for row in rows]


def passages(query: Query, hits: list[tuple[str, int]], reading: Reading | None = None) -> list[dict]:
    """The page's hits with everything the page shows about them, in the order given."""
    postgres = reading is not None
    wanted = query.wanted
    title_ids = [pk for kind, pk in hits if kind == "title"]
    block_ids = [pk for kind, pk in hits if kind == "block"]
    titles = Dossier.objects.filter(pk__in=title_ids)
    blocks = TextBlock.objects.filter(pk__in=block_ids).select_related("doc_text__document__dossier")
    if postgres:
        def marked(expression, config):
            return SearchHeadline(expression, reading.queries[config], config=config, start_sel=START, stop_sel=STOP, highlight_all=True)

        # A hit lies in a place whose configuration has a query: the others found nothing.
        if title_ids:
            titles = titles.annotate(marked=marked("title", CONFIGS[TITLE_LANGUAGE]))
        if block_ids:
            blocks = blocks.annotate(marked=Case(*[When(search__config=config, then=marked(search_text(), config))
                                                   for config in CONFIGS.values() if reading.queries.get(config) is not None],
                                                 default=Value(""), output_field=TextField()))
    titles = {d.pk: d for d in titles}
    blocks = {b.pk: b for b in blocks}
    documents = {b.doc_text.document_id for b in blocks.values()}
    origins: dict[int, set] = {}
    for document, origin in TextStage.objects.filter(document__in=documents).values_list("document_id", "origin"):
        origins.setdefault(document, set()).add(origin)
    out = []
    for kind, pk in hits:
        if kind == "title":
            dossier = titles.get(pk)
            if dossier is None:
                continue  # removed between the two queries
            out.append({"kind": "title", "dossier": dossier, "language": TITLE_LANGUAGE, "href": reverse("dossier", args=[dossier.code]),
                        "parts": pieces(dossier.marked) if postgres else mark(dossier.title, wanted)})
            continue
        block = blocks.get(pk)
        if block is None:
            continue
        document = block.doc_text.document
        dossier = document.dossier
        parts = pieces(" ".join(block.marked.split())) if postgres else mark(flow(block.text), wanted)
        out.append({"kind": "text", "dossier": dossier, "document": document, "block": block, "language": block.language,
                    "language_name": LANGUAGE_NAMES[block.language], "parts": shorten(parts),
                    "href": reverse("document", args=[dossier.code, document.number]) + f"#{block.anchor}",
                    # A sheet prints wording its authors propose and why: a reader must not take it for the text of the bill.
                    "sheet": is_amendment_sheet(document),
                    # A report prints what was said and voted in committee: labelled by its printed type, as a sheet is.
                    "report": is_report(document),
                    "by_software": "detected" in origins.get(document.pk, ()), "by_editor": "editor" in origins.get(document.pk, ())})
    return out


def find(query: Query, filters: Filters, page_number, reading: Reading | None = None) -> dict:
    """One page of results: {"page", "passages", "listed", "matched", "more", "titles"}. Titles come first, then
    paragraphs. Where both are searched only the first TITLES_FIRST titles are listed, so that a word of many titles
    (wet, voorstel) does not push every paragraph out of the list; "titles only" lists them all.

    more: over RESULTS_MAX passages match, and `matched` is then not known. titles: how many match (up to RESULTS_MAX,
    with its own `more`) and how many are listed."""
    title_ids = title_hits(query, filters, RESULTS_MAX + 1, reading)
    titles = {"matched": min(len(title_ids), RESULTS_MAX), "more": len(title_ids) > RESULTS_MAX}
    listed = title_ids[:RESULTS_MAX if filters.place == "title" else TITLES_FIRST]
    titles["listed"] = len(listed)
    block_ids = block_hits(query, filters, RESULTS_MAX + 1 - len(listed), reading)
    hits = [("title", pk) for pk in listed] + [("block", pk) for pk in block_ids]
    more = titles["more"] or len(hits) > RESULTS_MAX
    page = Paginator(hits[:RESULTS_MAX], PER_PAGE).get_page(page_number)  # an unknown or out-of-range page number gives the nearest page
    return {"page": page, "passages": passages(query, list(page.object_list), reading), "listed": min(len(hits), RESULTS_MAX),
            "matched": None if more else len(title_ids) + len(block_ids), "more": more, "titles": titles}


# ---------------------------------------------------------------- what is searched


def coverage() -> dict:
    """What the search covers, counted from the database for the statement at the top of the page."""
    texts = DocumentText.objects.all()
    listed = on_author(Q(is_main=True) | adopted_text_q())  # the same conditions, read from the text's document
    # Amendment sheets (legislation.handlers.is_amendment_sheet): their text is stored by the bulk amendment step
    # (import_amendments, the scheduled refresh) and for dossiers an editor prepared, and is searched like any stored text.
    sheet = amendment_sheet_q() & ~(Q(is_main=True) | adopted_text_q())
    # Committee reports (legislation.discussion.is_report): their text is stored by import_reports and for dossiers an
    # editor prepared, and is searched like any stored text.
    report = report_q()
    figures = {
        "dossiers": Dossier.objects.count(),
        "dossiers_with_text": texts.order_by().values("document__dossier").distinct().count(),
        "texts": texts.count(),
        "sheet_texts": texts.filter(on_author(sheet)).count(),
        "sheets_listed": Document.objects.filter(sheet, body=F("dossier__chamber")).count(),
        "report_texts": texts.filter(on_author(report)).count(),
        "reports_listed": Document.objects.filter(report, body=F("dossier__chamber")).count(),
        # documents an editor's case file names besides the versions of the text, the amendment sheets and the reports
        "other_texts": texts.exclude(listed).exclude(on_author(sheet)).exclude(on_author(report)).count(),
        "not_indexed": not_indexed().count() if backend() == "postgres" else 0,
    }
    figures["sheets_without_text"] = max(figures["sheets_listed"] - figures["sheet_texts"], 0)
    figures["reports_without_text"] = max(figures["reports_listed"] - figures["report_texts"], 0)
    figures["dossiers_without_text"] = figures["dossiers"] - figures["dossiers_with_text"]
    return figures


def options() -> dict:
    """The values the filters can take, read from the database: every type printed for a main document and every
    printed status."""
    kinds = sorted(set(Dossier.objects.annotate(kind=main_type()).values_list("kind", flat=True)))
    statuses = sorted({tuple(labels) for labels in Dossier.objects.values_list("status_labels", flat=True)})
    return {
        "languages": [(code, name) for code, name in LANGUAGE_NAMES.items()],
        "kinds": [{"value": kind or NONE, "label": kind or "no type printed", "gloss": type_gloss(kind)} for kind in kinds],
        "statuses": [{"value": STATUS_SEPARATOR.join(labels) or NONE, "label": " + ".join(labels) or "no status printed", "labels": labels} for labels in statuses],
        "places": PLACES,
    }


def read_filters(params: dict, choices: dict) -> Filters:
    """The filters of an address; BadQuery for a value this site does not know."""
    language, kind, status, place = params.get("lang", ""), params.get("type", ""), params.get("status", ""), params.get("in", "")
    if language and language not in LANGUAGE_NAMES:
        raise BadQuery("Unknown language. This page takes: " + ", ".join(LANGUAGE_NAMES) + ".")
    if place not in dict(PLACES):
        raise BadQuery("Unknown place to search. This page takes: title, text.")
    if kind and kind not in {o["value"] for o in choices["kinds"]}:
        raise BadQuery("No stored dossier prints that type for its main document.")
    labels = None
    if status:
        labels = next((o["labels"] for o in choices["statuses"] if o["value"] == status), None)
        if labels is None:
            raise BadQuery("No stored dossier prints that status.")
    return Filters(language=language, kind=kind, status=labels, place=place)


def search(request):
    """The search page. Without a query: the form and what is searched. A query that is not searched, a filter value
    the site does not know and a parameter it does not take are refused (400) with the reason on the page."""
    choices = options()
    ctx = {"coverage": coverage(), "choices": choices, "simple": backend() != "postgres", "query": "", "filters": Filters(),
           "status": "", "error": "", "results": None, "limits": {"query": QUERY_MAX, "terms": TERMS_MAX, "results": RESULTS_MAX}}
    status = 200
    typed = request.GET.getlist("q")
    try:
        if any(len(value) > QUERY_MAX for value in typed):
            # Said in the page's own words before the general check of parameters, which only says "cannot take".
            raise QueryError(f"The query is longer than {QUERY_MAX} characters; the longest query this page searches is {QUERY_MAX} characters.")
        params = read_query(request.GET, PARAMS)
        ctx["query"] = " ".join(params.get("q", "").split())
        ctx["filters"] = filters = read_filters(params, choices)
        ctx["status"] = params.get("status", "")
        query = parse(ctx["query"])
        if query is not None and not places(filters):
            raise QueryError("Titles are stored in Dutch only, so with “titles only” and a language other than Dutch there is nothing to "
                             "search. Choose “titles and texts” or “texts only”, or Dutch.")
        reading = read_full_text(query, places(filters)) if query is not None and backend() == "postgres" else None
    except (BadQuery, QueryError) as exc:
        ctx["error"], status, query = str(exc), 400, None
    if query is not None:
        ctx["understood"] = str(query)
        ctx["notes"] = reading.notes if reading is not None else ()
        ctx["results"] = results = find(query, filters, params.get("page"), reading)
        kept = [(name, params[name]) for name in ("q", "lang", "type", "status", "in") if params.get(name)]
        ctx["keep"] = urlencode(kept)
        ctx["all_titles"] = urlencode([pair for pair in kept if pair[0] != "in"] + [("in", "title")])
        ctx["applied"] = ([LANGUAGE_NAMES[filters.language] + " paragraphs only"] if filters.language else []) \
            + (["main document printed as " + filters.kind if filters.kind != NONE else "no type printed for the main document"] if filters.kind else []) \
            + ([("status printed on the dossier page: " + " + ".join(filters.status)) if filters.status else "no status printed on the dossier page"]
               if filters.status is not None else []) \
            + ([dict(PLACES)[filters.place]] if filters.place else [])
        ctx["titles_left_out"] = bool(filters.language not in ("", TITLE_LANGUAGE) and filters.place != "text")
        ctx["titles_held_back"] = filters.place != "title" and (results["titles"]["more"] or results["titles"]["listed"] < results["titles"]["matched"])
        ctx["no_results"] = not results["passages"]
    return render(request, "reader/search.html", ctx, status=status)
