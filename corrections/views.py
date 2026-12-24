from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from .forms import TRAP, ReportForm
from .models import Correction, ErrorReport, clean_local_path

BODY_MAX = 65536  # bytes; the largest valid report is well under 50,000


def _page_from_query(request) -> str:
    """The page the reader came from. A hint only: anything that is not a path of this site is dropped."""
    try:
        return clean_local_path(request.GET.get("page", ""))
    except ValidationError:
        return ""


def _context(form, **extra) -> dict:
    return {"form": form, "trap": TRAP, "contact": settings.SITE_CONTACT, "contact_days": settings.REPORT_CONTACT_DAYS,
            "keep_days": settings.REPORT_KEEP_DAYS, **extra}


def _declared_size(request) -> int:
    try:
        return int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        return 0  # Django reads no body without a valid length


@require_http_methods(["GET", "HEAD", "POST"])
def report(request):
    if not settings.SITE_CONTACT:
        # Without a named contact the reader cannot be told who receives the report, so none is collected.
        return render(request, "corrections/closed.html", status=503 if request.method == "POST" else 200)
    if request.method != "POST":
        return render(request, "corrections/report.html", _context(ReportForm(initial={"page": _page_from_query(request)})))
    if _declared_size(request) > BODY_MAX:
        # Refused before anything is parsed, cleaned or echoed back.
        return render(request, "corrections/report.html", _context(ReportForm(), too_large=True), status=413)
    if request.POST.get(TRAP):
        return redirect("report-sent")  # automated submission: nothing is stored and nothing is revealed
    form = ReportForm(request.POST)
    if not form.is_valid():
        return render(request, "corrections/report.html", _context(form), status=400)
    since = timezone.now() - timedelta(hours=1)
    if ErrorReport.objects.filter(status="new", created_at__gte=since).count() >= settings.REPORTS_PER_HOUR:
        # No reader is identified, so the limit is for the whole site and counts reports no editor has looked at yet:
        # settling them reopens the form. It is approximate (simultaneous requests can each pass the check).
        return render(request, "corrections/report.html", _context(form, busy=True), status=429)
    form.save()
    return redirect("report-sent")


@require_safe
def report_sent(request):
    return render(request, "corrections/sent.html")


@require_safe
def corrections(request):
    entries = list(Correction.objects.select_related("dossier"))
    return render(request, "corrections/list.html", {"entries": entries})
