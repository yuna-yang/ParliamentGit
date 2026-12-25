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
from django.db.models import Case, F, FloatField, IntegerField, Q, TextField, Value, When
from django.db.models.functions import Cast
from django.shortcuts import render
from django.urls import reverse

from legislation.bulktexts import adopted_text_q
from legislation.models import DocumentText, TextBlock, TextStage
from legislation.pdftext import flow
from legislation.searchindex import CONFIGS, backend, not_indexed, search_text
from sources.models import Dossier

from .changes import NONE, main_type, type_gloss
from .members import on_author
from .views import LANGUAGE_NAMES, BadQuery, read_query

QUERY_MAX = 100  # characters
TERMS_MAX = 12
WORD_MIN = 2  # characters of the longest word a query (each alternative of it) must hold
PER_PAGE = 20
RESULTS_MAX = 1000  # passages listed for one query; the page says when more match
PASSAGE_MAX = 700  # characters of a passage shown; a longer paragraph is cut around its first marked word
PARAMS = ("q", "lang", "type", "status", "in", "page")
PLACES = (("", "titles and texts"), ("title", "titles only"), ("text", "texts only"))
TITLE_LANGUAGE = "nl"  # the dossier page read is the Dutch one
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
        wanted = [word for term in terms if not term.negated for word in term.words]
        if not wanted:
            raise QueryError("A query cannot consist of excluded words only: name at least one word that must occur"
                             + (" on each side of OR." if len(alternatives) > 1 else "."))
        if max(len(word) for word in wanted) < WORD_MIN:
            raise QueryError(f"The query is too short: give at least one word of {WORD_MIN} or more characters.")
    return Query(tuple(tuple(terms) for terms in alternatives))


# ---------------------------------------------------------------- the two ways of matching


def like(query: Query, field: str) -> Q:
    """The simple search: every word somewhere in the field, upper or lower case alike. A phrase is all of its words."""
    def term_q(term: Term) -> Q:
        held = reduce(and_, (Q(**{f"{field}__icontains": word}) for word in term.words))
        return ~held if term.negated else held

    return reduce(or_, (reduce(and_, (term_q(term) for term in terms)) for terms in query.alternatives))


def tsquery(query: Query, config: str):
    """The query as PostgreSQL reads it in one text search configuration: each term a phrase of adjacent words in their
    word forms; a word the configuration drops (de, het, le, la) is ignored."""
    def term_q(term: Term):
        held = SearchQuery(term.text, config=config, search_type="phrase")
        return ~held if term.negated else held

    return reduce(or_, (reduce(and_, (term_q(term) for term in terms)) for terms in query.alternatives))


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


def title_hits(query: Query, filters: Filters, limit: int) -> list[int]:
    if filters.place == "text" or filters.language not in ("", TITLE_LANGUAGE):
        return []
    dossiers = Dossier.objects.annotate(n=Cast("number", IntegerField()))
    within = dossiers_within(filters)
    if within is not None:
        dossiers = dossiers.filter(pk__in=within)
    if backend() == "postgres":
        config = CONFIGS[TITLE_LANGUAGE]
        found = tsquery(query, config)
        dossiers = (dossiers.annotate(words=SearchVector("title", config=config)).filter(words=found)
                    .annotate(rank=SearchRank(F("words"), found)).order_by("-rank", "-legislature", "-n"))
    else:
        dossiers = dossiers.filter(like(query, "title")).order_by("-legislature", "-n")
    return list(dossiers.values_list("pk", flat=True)[:limit])


def block_hits(query: Query, filters: Filters, limit: int) -> list[int]:
    if filters.place == "title" or limit <= 0:
        return []
    blocks = TextBlock.objects.filter(role="body")
    if filters.language:
        blocks = blocks.filter(language=filters.language)
    within = dossiers_within(filters)
    if within is not None:
        blocks = blocks.filter(doc_text__document__dossier__in=within)
    if backend() == "postgres":
        configs = [CONFIGS[filters.language]] if filters.language else list(CONFIGS.values())
        found = {config: tsquery(query, config) for config in configs}
        # A paragraph is matched, ranked and marked in the configuration its vector was built with. The rank is the
        # database's own (how often the words occur); it is not divided by the length of the paragraph, which would put
        # headings of one or two words first.
        matched = reduce(or_, (Q(search__config=config, search__vector=found[config]) for config in configs))
        rank = Case(*[When(search__config=config, then=SearchRank(F("search__vector"), found[config])) for config in configs],
                    default=Value(0.0), output_field=FloatField())
        return list(blocks.filter(matched).annotate(rank=rank).order_by("-rank", "pk").values_list("pk", flat=True)[:limit])
    # One pass over the block table in the order of its index, stopped at the limit; what it finds is then put in the
    # order of the dossiers, newest first. shortcut: no ranking and no index, about a second per search on 1.2 million
    # blocks; local runs only.
    rows = list(blocks.filter(like(query, "text")).order_by("-doc_text_id", "-order")
                .values_list("pk", "doc_text__document__dossier__legislature", "doc_text__document__dossier__number",
                             "doc_text__document__number", "order")[:limit])
    rows.sort(key=lambda r: (-r[1], -int(r[2]) if r[2].isdigit() else 0, r[3], r[4]))
    return [row[0] for row in rows]


def passages(query: Query, hits: list[tuple[str, int]]) -> list[dict]:
    """The page's hits with everything the page shows about them, in the order given."""
    postgres = backend() == "postgres"
    wanted = query.wanted
    title_ids = [pk for kind, pk in hits if kind == "title"]
    block_ids = [pk for kind, pk in hits if kind == "block"]
    titles = Dossier.objects.filter(pk__in=title_ids)
    blocks = TextBlock.objects.filter(pk__in=block_ids).select_related("doc_text__document__dossier")
    if postgres:
        def marked(expression, config):
            return SearchHeadline(expression, tsquery(query, config), config=config, start_sel=START, stop_sel=STOP, highlight_all=True)

        titles = titles.annotate(marked=marked("title", CONFIGS[TITLE_LANGUAGE]))
        blocks = blocks.annotate(marked=Case(*[When(search__config=config, then=marked(search_text(), config)) for config in CONFIGS.values()],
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
                    "by_software": "detected" in origins.get(document.pk, ()), "by_editor": "editor" in origins.get(document.pk, ())})
    return out


def find(query: Query, filters: Filters, page_number) -> dict:
    """One page of results: {"page", "passages", "found", "more"}. Titles come first, then paragraphs."""
    hits = [("title", pk) for pk in title_hits(query, filters, RESULTS_MAX + 1)]
    hits += [("block", pk) for pk in block_hits(query, filters, RESULTS_MAX + 1 - len(hits))]
    more = len(hits) > RESULTS_MAX
    page = Paginator(hits[:RESULTS_MAX], PER_PAGE).get_page(page_number)  # an unknown or out-of-range page number gives the nearest page
    return {"page": page, "passages": passages(query, list(page.object_list)), "found": min(len(hits), RESULTS_MAX), "more": more}


# ---------------------------------------------------------------- what is searched


def coverage() -> dict:
    """What the search covers, counted from the database for the statement at the top of the page."""
    texts = DocumentText.objects.all()
    listed = on_author(Q(is_main=True) | adopted_text_q())  # the same conditions, read from the text's document
    figures = {
        "dossiers": Dossier.objects.count(),
        "dossiers_with_text": texts.order_by().values("document__dossier").distinct().count(),
        "texts": texts.count(),
        "other_texts": texts.exclude(listed).count(),  # documents an editor's case file names besides the versions of the text
        "not_indexed": not_indexed().count() if backend() == "postgres" else 0,
    }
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
    except (BadQuery, QueryError) as exc:
        ctx["error"], status, query = str(exc), 400, None
    if query is not None:
        ctx["understood"] = str(query)
        ctx["results"] = results = find(query, filters, params.get("page"))
        kept = [(name, params[name]) for name in ("q", "lang", "type", "status", "in") if params.get(name)]
        ctx["keep"] = urlencode(kept)
        ctx["applied"] = ([LANGUAGE_NAMES[filters.language] + " paragraphs only"] if filters.language else []) \
            + (["main document printed as " + filters.kind if filters.kind != NONE else "no type printed for the main document"] if filters.kind else []) \
            + ([("status printed on the dossier page: " + " + ".join(filters.status)) if filters.status else "no status printed on the dossier page"]
               if filters.status is not None else []) \
            + ([dict(PLACES)[filters.place]] if filters.place else [])
        ctx["titles_left_out"] = bool(filters.language not in ("", TITLE_LANGUAGE) and filters.place != "text")
        ctx["no_results"] = not results["passages"]
    return render(request, "reader/search.html", ctx, status=status)
