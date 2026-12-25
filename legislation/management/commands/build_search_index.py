from django.core.management.base import BaseCommand, CommandError

from legislation.models import DocumentText
from legislation.searchindex import INDEX_VERSION, backend, build, not_indexed


class Command(BaseCommand):
    help = ("Build the search index of the stored paragraphs (PostgreSQL only): one row per body paragraph with its words in "
            "the text search configuration of its language. One document per transaction; safe to stop and run again, it "
            "goes on with the documents not yet indexed. No request to any site. Texts stored later are indexed when they "
            "are stored, so this is needed once after the migration, and with --rebuild after a change of the indexing rule.")

    def add_arguments(self, parser):
        parser.add_argument("--rebuild", action="store_true", help="index every stored text again, not only those not yet in the index")
        parser.add_argument("--every", type=int, default=50, help="report progress after this many documents (default 50)")

    def handle(self, *args, rebuild, every, **options):
        if every < 1:
            raise CommandError("--every must be at least 1")
        if backend() != "postgres":
            self.stdout.write("This database is not PostgreSQL: the simple local search reads the stored text directly and has "
                              "no index to build. Nothing was changed.")
            return
        total = DocumentText.objects.count()
        waiting = total if rebuild else not_indexed().count()
        self.stdout.write(f"document texts stored: {total}; to index with {INDEX_VERSION}: {waiting}")

        def progress(done: int, of: int, paragraphs: int) -> None:
            if done % every == 0 or done == of:
                self.stdout.write(f"indexed {done} of {of} documents ({paragraphs} paragraphs)")
                self.stdout.flush()

        try:
            done, paragraphs = build(rebuild=rebuild, progress=progress)
        except KeyboardInterrupt:
            left = not_indexed().count()
            raise CommandError(f"interrupted; {left} document text(s) are not in the index yet; run again to continue") from None
        self.stdout.write(f"done: {done} documents, {paragraphs} paragraphs indexed; not in the index: {not_indexed().count()}")
