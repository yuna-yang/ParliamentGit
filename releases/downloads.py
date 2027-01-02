"""The downloads page and its CSV files.

A file is streamed from the database when it is asked for: the public site has no write path and no directory a
command could fill, and a stream is always current. A download holds one thread of a web worker until the reader
has the whole file, however slow the line, so the web process must run threaded workers (see the Dockerfile and
docs/DEPLOYMENT.md, "Data for reuse"): a worker that answers one request at a time is stopped by gunicorn when one
answer takes longer than its time limit to send, and the reader is left with part of a file.

shortcut: streamed per request, so the paragraphs are offered per dossier (the whole collection is 411 MB); when
downloads keep the threads busy, write the files with a command and let the static file server send them instead.
"""
from __future__ import annotations

from django.conf import settings
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from reader.views import _CODE, BadQuery, get_dossier, read_query

from .datasets import BY_NAME, FORMULA_STARTS, TABLES, csv_lines


DISCUSSION_TABLES = ("passages", "committee_votes")  # offered only when the discussion of the articles is shown (settings.DISCUSSION_SHOWN)


def offered() -> list:
    """The files the downloads page offers."""
    return [t for t in TABLES if settings.DISCUSSION_SHOWN or t.name not in DISCUSSION_TABLES]


def _refused(message: str) -> HttpResponse:
    return HttpResponse(message + "\n", status=400, content_type="text/plain; charset=utf-8")


@require_GET
def downloads(request):
    try:
        read_query(request.GET, ())
    except BadQuery as exc:
        return _refused(str(exc))
    from reader.changes import pages_read

    return render(request, "releases/downloads.html", {
        "pages_read": pages_read(),
        "tables": [{"table": t, "count": t.count() if t.count else None} for t in offered()],
        "licence_name": settings.DATA_LICENCE_NAME, "licence_url": settings.DATA_LICENCE_URL,
        "formula_starts": ["tab" if c == "\t" else "carriage return" if c == "\r" else c for c in FORMULA_STARTS],
    })


@require_GET
def download_csv(request, name: str):
    table = BY_NAME.get(name)
    if table is None or table not in offered():
        raise Http404("There is no such file; the downloads page lists them.")
    scope, suffix = {}, ""
    try:
        params = read_query(request.GET, ("dossier",) if table.per_dossier else ())
        if table.per_dossier:
            code = params.get("dossier", "")
            if not _CODE.fullmatch(code):
                raise BadQuery(f"This file is made for one dossier at a time: add ?dossier= and its code, for example "
                               f"/downloads/{table.name}.csv?dossier=56K129.")
            dossier = get_dossier(code)
            scope, suffix = {"dossier": dossier}, f"-{dossier.code}"  # the file is named by the stored code, never by the address
    except BadQuery as exc:
        return _refused(str(exc))
    response = StreamingHttpResponse(csv_lines(table, **scope), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="belgianlawdiff-{table.name}{suffix}.csv"'
    response["Cache-Control"] = "no-cache"  # the current state, which may change
    response["Access-Control-Allow-Origin"] = "*"  # public, read-only, no credentials
    return response
