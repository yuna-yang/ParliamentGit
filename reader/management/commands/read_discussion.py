from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from legislation import discussion
from legislation.models import TextStage
from reader.discussion import count_discussed, versions
from sources.bulk import jsonl_logger
from sources.models import Document, Dossier


class Command(BaseCommand):
    help = ("Read the stored texts of a legislature for the discussion of the articles, and count. First: every main document "
            "of a bill and every committee report whose text is stored and was not read by the running readers is read for its "
            "parts, the passages printed under an article heading and (reports) the sentences that print a vote. Then, for every "
            "dossier with two or more versions: how many reworded, moved or removed paragraphs have a passage shown beside them. Makes "
            "no request and fetches no report (import_reports does); safe to stop and run again. What a reader could not read "
            "is a result, printed and stored with its reason, not an error.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--no-counts", action="store_true", help="read the documents only; leave the counts per comparison as they are")

    def handle(self, *args, legislature, no_counts, **options):
        if not 1 <= legislature <= 999:
            raise CommandError("legislature must be 1-999")
        if not Dossier.objects.filter(legislature=legislature).exists():  # a mistyped number must not look like a finished run
            raise CommandError(f"no dossier of legislature {legislature} is stored")
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-discussion-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        log = jsonl_logger(log_path)
        documents = (Document.objects.filter(dossier__legislature=legislature, text__isnull=False).select_related("dossier", "text__discussion")
                     .order_by("dossier__number", "number"))
        tally: Counter = Counter()
        totals: Counter = Counter()
        for doc in documents.iterator(chunk_size=200):
            kind = discussion.kind_of(doc) if doc.body == doc.dossier.chamber else ""
            if not kind:
                continue
            held = getattr(doc.text, "discussion", None)
            if held is not None and held.kind == kind and held.reader_version == discussion.reader_version(kind):
                tally[f"{kind} current"] += 1
                found = discussion.state(held)
            else:
                with transaction.atomic():
                    # The lock puts this reading and a step that stores the document's text again one after the other.
                    Dossier.objects.select_for_update().filter(pk=doc.dossier_id).first()
                    current = Document.objects.filter(pk=doc.pk, text__isnull=False).select_related("text").first()
                    if current is None:
                        continue
                    found = discussion.state(discussion.read_stored(current))
                tally[f"{kind} read"] += 1
                log({"code": doc.code_raw, "kind": kind, **found})
            totals[f"{kind} {found['state']}"] += 1
            for key in ("passages", "listed_only", "votes"):
                totals[f"{kind} {key}"] += found[key]
        for kind, name in (("main", "main documents of bills"), ("report", "committee reports")):
            self.stdout.write(f"{name} ({discussion.reader_version(kind)}): {tally[f'{kind} read']} read in this run, {tally[f'{kind} current']} already current; "
                              + ", ".join(f"{state}: {totals[f'{kind} {state}']}" for state in discussion.STATES)
                              + f"; passages under an article heading: {totals[f'{kind} passages']} (of which {totals[f'{kind} listed_only']} with a numbering that is "
                                f"not established)" + (f"; vote sentences: {totals['report votes']}" if kind == "report" else ""))
        if not no_counts:
            ids = TextStage.objects.filter(dossier__legislature=legislature, order__gte=1).values_list("dossier", flat=True).distinct()
            dossiers = sorted(Dossier.objects.filter(pk__in=ids), key=lambda d: int(d.number) if d.number.isdigit() else 0)
            counted: Counter = Counter()
            for dossier in dossiers:
                with transaction.atomic():
                    locked = Dossier.objects.select_for_update().filter(pk=dossier.pk).first()
                    entries = count_discussed(locked) if locked is not None else []
                for entry in entries:
                    counted["written" if entry["written"] else "current"] += 1
                    counted["not counted"] += bool(entry["not_counted"])
                    counted[f"changed {entry['language']}"] += entry["changed"]
                    counted[f"with passage {entry['language']}"] += entry["with_passage"]
                if any(entry["written"] for entry in entries):
                    log({"code": dossier.code, "counts": entries})
            self.stdout.write(f"{versions()}: {len(dossiers)} dossier(s) with two or more versions: {counted['written']} count(s) written, {counted['current']} already "
                              f"current, {counted['not counted']} not counted")
            for lang, name in (("nl", "Dutch"), ("fr", "French")):
                self.stdout.write(f"  {name}: {counted[f'with passage {lang}']} of {counted[f'changed {lang}']} reworded, moved or removed paragraphs have a passage shown beside them")
        self.stdout.write(f"log: {log_path}")
