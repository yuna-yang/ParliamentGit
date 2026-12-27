"""The bulk step for votes (proceedings.bulkvotes, `manage.py import_votes`) against a stand-in for the official
site: the list of sittings and one report per sitting, all built here. No request leaves the tests."""
import json
import re
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import CommandError, call_command
from django.db import OperationalError

from proceedings import bulkvotes
from proceedings.bulkvotes import ListUnavailable, import_votes, plan, stored_problems
from proceedings.models import Ballot, Decision, ListedSitting, Member, Passage, RollCall, Sitting, VoteQuestion, VoteReference
from proceedings.votereader import READER_VERSION
from sources.fetch import Fetched, FetchError
from sources.importer import import_case
from sources.models import SourceSnapshot

from . import report_builder as rb
from .report_builder import ABST, NO, YES, p
from .test_bulktexts import BulkTextBase, policy
from .test_votes import case
from .vote_fixtures import heading, names, report56, sitting_list, standard, taken

DEFINITIVE, PROVISIONAL = "definitieve versie", "voorlopige versie"
# Sitting 81 has no annex: vote 1 is read with the counts printed at the vote and no names (since vote-reader-0.4), and
# vote 2 is marked with neither counts nor the question whether an earlier result holds: not read.
NO_ANNEX = report56(heading(3, "Regeling van de werkzaamheden", "Ordre des travaux") + taken(1, 3, 0, 1) + p("(Stemming/vote 2)"), sitting=81, criv=False,
                    with_annex=False, date_line="Donderdag 11 december 2025")
BLOCKED = b"<html><body><p>Even geduld, de pagina wordt geladen</p></body></html>"
MAINTENANCE = ("<html><body>" + "".join(p(f"Onze website is tijdelijk niet beschikbaar wegens onderhoud ({n}).") for n in range(14))
               + "</body></html>").encode("windows-1252")
LATER = report56(heading(3, "Agenda", "Ordre du jour", anchor="_Toc3") + taken(1, 6, 0, 0), names(1, YES + NO + ABST), sitting=83,
                 date_line="Donderdag 18 december 2025")
ROWS = [(83, "donderdag PM", "18 december 2025", DEFINITIVE), (82, "woensdag PM", "17 december 2025", "nog niet beschikbaar"),
        (81, "donderdag AM", "11 december 2025", DEFINITIVE), (80, "donderdag PM", "4 december 2025", DEFINITIVE)]


class VoteSite:
    """Stands in for the official site: the list of sittings and the report of each sitting, with optional trouble."""

    def __init__(self, rows, reports, legislature=56, broken=(), interrupt=(), list_body=None):
        self.rows, self.reports, self.legislature, self.broken, self.interrupt = rows, reports, legislature, set(broken), set(interrupt)
        self.list_body, self.requested, self.policies = list_body, [], []

    def __call__(self, url, policy=None):
        self.policies.append(policy)
        if "showpage.cfm" in url:
            self.requested.append("list")
            if "list" in self.broken:
                raise FetchError(f"{url}: TimeoutError: timed out")
            body = self.list_body if self.list_body is not None else sitting_list(self.rows, self.legislature)
            return Fetched(body=body, content_type="text/html", charset="iso-8859-1", final_url=url)
        number = int(re.search(r"/ip(\d+)x\.html$", url).group(1))
        self.requested.append(number)
        if number in self.interrupt:
            raise KeyboardInterrupt
        if number in self.broken:
            raise FetchError(f"{url}: TimeoutError: timed out")
        if number not in self.reports:
            raise FetchError(f"{url}: HTTP 404 Not Found", status=404)
        return Fetched(body=self.reports[number], content_type="text/html", charset="windows-1252", final_url=url)


class BulkVoteBase(BulkTextBase):
    def run_votes(self, site, legislature=56, **kw):
        with mock.patch("sources.importer.fetch", site):
            return import_votes(legislature, **({"policy": policy()} | kw))

    def site(self, **kw):
        return VoteSite(ROWS, {80: standard(), 81: NO_ANNEX}, **kw)


class BulkVoteTests(BulkVoteBase):
    def test_a_run_stores_every_vote_with_its_questions_references_and_ballots(self):
        site, entries, mine = self.site(broken=[83]), [], policy()
        report = self.run_votes(site, log=entries.append, policy=mine)
        self.assertEqual(site.requested, ["list", 80, 81, 83], "sitting 82 is not available by the list: nothing is asked for it")
        self.assertTrue(all(p is mine for p in site.policies), "one fetch policy for the run, so the pause holds")
        self.assertEqual(report.counts, {"read": 2, "fresh": 0, "curated": 0, "not-available": 1, "refused": 0, "failed": 1})
        self.assertEqual((report.listed, report.requests, report.votes_read, report.votes_not_read, report.questions, report.ballots),
                         (4, 3, 6, 1, 8, 24))
        self.assertEqual([(n, o) for n, o, _ in report.problems], [(83, "failed")])
        sitting = Sitting.objects.get(number=80)
        self.assertEqual((sitting.legislature, str(sitting.held_on), sitting.part_printed, sitting.snapshot.kind, sitting.snapshot.origin),
                         (56, "2025-12-04", "Namiddag", "plenary-report", "live"))
        rolls = {r.number: r for r in sitting.roll_calls.all()}
        self.assertEqual({(r.origin, r.reader_version, r.not_read, r.totals_agree) for r in rolls.values()}, {("software", READER_VERSION, "", True)})
        self.assertEqual([(r.form, r.yes, r.no, r.abstain, r.total) for r in rolls.values()],
                         [("named", 3, 2, 1, 6), ("named", 5, 0, 1, 6), ("named", 4, 2, 0, 6), ("count", 4, None, None, None), ("named", 6, 0, 0, 6)])
        self.assertEqual(sorted(b.member.name_printed for b in rolls[1].ballots.filter(choice="no")), sorted(NO))
        self.assertEqual((Ballot.objects.count(), Member.objects.filter(legislature=56).count()), (24, 6))
        self.assertEqual(rolls[2].remarks[0]["text"], "(Mevrouw Bea De Smet heeft zoals haar fractie gestemd.)")
        first, second = rolls[1].questions.all()
        self.assertEqual((first.kind, first.carried_over, second.carried_over, first.anchor), ("amendment", False, True, "_Toc12"))
        self.assertEqual(list(VoteReference.objects.filter(question=first).values_list("dossier_number", "documents_printed", "printed", "source")),
                         [("1550", "8", "(1550/8)", "question")])
        self.assertEqual(sorted(VoteReference.objects.filter(question__roll_call=rolls[5]).values_list("dossier_number", flat=True)), ["1551", "1552"])
        # What reads a sitting for a case file is not created: no decision (which would make a dossier an editor's), no stored paragraphs.
        self.assertEqual((Decision.objects.count(), Passage.objects.count()), (0, 0))
        # The report without annex: its vote is read with the counts printed at the vote, the reason the names are not
        # printed, and no ballot (vote-reader-0.4); its vote 2, which prints no result, is stored as not read.
        once = RollCall.objects.get(sitting__number=81, number=1)
        self.assertEqual((once.body_yes, once.body_total, once.yes, once.annex_index, once.ballots.count(), once.totals_agree, once.not_read),
                         (3, 4, None, None, 0, False, ""))
        self.assertIn("has no annex", once.names_not_printed)
        self.assertIn("has neither a block of counts", RollCall.objects.get(sitting__number=81, number=2).not_read)
        listing = ListedSitting.objects.get(number=80)
        self.assertEqual((listing.sitting, listing.reader_version, listing.read_status_printed, listing.refused, listing.markers, listing.listed_in.kind),
                         (sitting, READER_VERSION, DEFINITIVE, "", 6, "plenary-list"))
        self.assertEqual(list(ListedSitting.objects.filter(sitting__isnull=True).values_list("number", "status_printed")),
                         [(82, "nog niet beschikbaar"), (83, DEFINITIVE)])
        self.assertEqual([e.get("sitting", "list") for e in entries], ["list", 80, 81, 83])
        self.assertEqual((entries[2]["votes"]["not_read"][0]["vote"], entries[2]["votes"]["names_not_printed"]), (2, 1))
        self.assertTrue(all(e["at"] for e in entries))

    def test_a_second_run_asks_for_the_list_and_for_what_failed_only(self):
        site = self.site(broken=[83])
        self.run_votes(site)
        before = (RollCall.objects.count(), Ballot.objects.count(), SourceSnapshot.objects.count())
        site.requested.clear()
        report = self.run_votes(site)
        self.assertEqual(site.requested, ["list", 83])
        self.assertEqual((report.counts["fresh"], report.counts["failed"], report.votes_read), (2, 1, 0))
        self.assertEqual((RollCall.objects.count(), Ballot.objects.count(), SourceSnapshot.objects.count()), before)

    def test_another_printed_state_of_the_report_is_asked_for_again(self):
        rows = [(80, "donderdag PM", "4 december 2025", PROVISIONAL)]
        self.run_votes(VoteSite(rows, {80: standard()}))
        later = report56(heading(3, "Agenda", "Ordre du jour", anchor="_Toc3") + taken(1, 6, 0, 0), names(1, YES + NO + ABST))
        site = VoteSite([(80, "donderdag PM", "4 december 2025", DEFINITIVE)], {80: later})
        report = self.run_votes(site)
        self.assertEqual((site.requested, report.counts["read"]), (["list", 80], 1))
        self.assertEqual(list(RollCall.objects.values_list("number", "yes")), [(1, 6)], "the votes of the earlier copy are replaced")
        self.assertEqual((Ballot.objects.count(), VoteQuestion.objects.count(), SourceSnapshot.objects.filter(kind="plenary-report").count()), (6, 1, 2))
        self.assertEqual(ListedSitting.objects.get().read_status_printed, DEFINITIVE)

    def test_a_newer_reader_reads_the_archived_copy_without_a_request(self):
        site = self.site()
        self.run_votes(site, last=80)
        site.requested.clear()
        with mock.patch.object(bulkvotes, "READER_VERSION", "vote-reader-9.9"):
            self.assertEqual(plan(56, 1, 80, policy=policy())["archive"], 1)
            report = self.run_votes(site, last=80)
        self.assertEqual((site.requested, report.requests, report.counts["read"]), (["list"], 0, 1))
        self.assertEqual(set(RollCall.objects.values_list("reader_version", flat=True)), {"vote-reader-9.9"})
        self.assertEqual(Ballot.objects.count(), 24)
        site.requested.clear()
        self.run_votes(site, last=80, refetch=True)
        self.assertEqual(site.requested, ["list", 80], "--refetch asks again although a copy is in the archive")

    def test_a_file_that_is_not_the_report_of_the_sitting_is_refused_whole(self):
        rows = [(80, "donderdag PM", "5 december 2025", DEFINITIVE), (79, "woensdag PM", "4 december 2025", DEFINITIVE),
                (78, "dinsdag PM", "2 december 2025", DEFINITIVE)]
        site = VoteSite(rows, {80: standard(), 79: standard(), 78: b"<html><body><p>Even geduld, de pagina wordt geladen</p></body></html>"})
        report = self.run_votes(site)
        self.assertEqual((report.counts["refused"], report.counts["read"], RollCall.objects.count()), (3, 0, 0))
        reasons = dict(ListedSitting.objects.values_list("number", "refused"))
        self.assertEqual(reasons[80], "the report is dated 2025-12-04, the list gives 2025-12-05 for sitting 80; no closing line of it prints a date")
        self.assertEqual(reasons[79], "the report names CRIV 56 PLEN 080, not sitting 79 of legislature 56")
        self.assertIn("almost no text", reasons[78])
        self.assertEqual(Sitting.objects.count(), 3, "the sitting is stored with the copy, so the page can say why it has no votes")
        self.assertIn("kept as evidence", report.problems[0][2])
        self.assertEqual(report.stored_refused, [(n, reasons[n]) for n in (78, 79, 80)])
        site.requested.clear()
        self.assertEqual({k: v for k, v in plan(56, policy=policy()).items() if k in ("fresh", "archive", "request", "refused")},
                         {"fresh": 0, "archive": 0, "request": 3, "refused": 3})
        again = self.run_votes(site)
        self.assertEqual((site.requested, again.counts["refused"]), (["list", 78, 79, 80], 3), "a refused file was not read: the next run asks for it again")

    def test_a_refused_file_is_asked_for_again_and_read_when_the_site_answers_with_the_report(self):
        site = VoteSite(ROWS, {80: BLOCKED, 81: NO_ANNEX, 83: BLOCKED})
        first = self.run_votes(site)
        self.assertEqual((first.counts["refused"], first.counts["read"], [n for n, _ in first.stored_refused]), (2, 1, [80, 83]))
        site.reports[80] = standard()
        site.requested.clear()
        second = self.run_votes(site)
        self.assertEqual(site.requested, ["list", 80, 83], "sitting 81 was read; the two refused ones are asked for again")
        self.assertEqual((second.counts["read"], second.counts["fresh"], second.counts["refused"], second.votes_read), (1, 1, 1, 5))
        self.assertEqual(([n for n, _ in second.stored_refused], ListedSitting.objects.get(number=80).refused), ([83], ""))
        self.assertEqual(RollCall.objects.filter(sitting__number=80, not_read="").count(), 5)

    def test_a_newer_reader_tries_the_stored_copy_of_a_refused_file_before_any_request(self):
        site = VoteSite(ROWS[:1], {83: BLOCKED})
        self.run_votes(site)
        site.requested.clear()
        with mock.patch.object(bulkvotes, "READER_VERSION", "vote-reader-9.9"):
            self.assertEqual((plan(56, policy=policy())["archive"], plan(56, policy=policy())["request"]), (1, 0))
            report = self.run_votes(site, archive_only=True)
            self.assertEqual((site.requested, report.counts["refused"], report.waiting), ([], 1, 0))
            self.assertEqual(plan(56, policy=policy())["request"], 1, "refused by this reader too: the site is asked next")

    def test_a_refused_answer_to_a_second_request_removes_the_votes_of_the_earlier_copy_until_the_report_is_read(self):
        rows = [(83, "donderdag PM", "18 december 2025", PROVISIONAL)]
        self.run_votes(VoteSite(rows, {83: LATER}))
        self.assertEqual(RollCall.objects.count(), 1)
        site = VoteSite([(83, "donderdag PM", "18 december 2025", DEFINITIVE)], {83: BLOCKED})
        report = self.run_votes(site)
        self.assertEqual((report.counts["refused"], RollCall.objects.count(), [n for n, _ in report.stored_refused]), (1, 0, [83]))
        site.reports[83] = LATER
        self.assertEqual((self.run_votes(site).counts["read"], RollCall.objects.count(), Ballot.objects.count()), (1, 1, 6))

    def test_a_page_without_the_date_line_of_a_sitting_is_not_a_report_without_votes(self):
        site = VoteSite(ROWS, {80: MAINTENANCE, 81: NO_ANNEX, 83: MAINTENANCE})
        report = self.run_votes(site)
        self.assertEqual((report.counts["refused"], report.counts["read"]), (2, 1), "14 paragraphs of an error page are no sitting without votes")
        listing = ListedSitting.objects.get(number=80)
        self.assertIn("prints no date line", listing.refused)
        self.assertEqual((listing.notes, Sitting.objects.get(number=80).roll_calls.count()), ([], 0))
        self.assertIn("the file stored was not taken for the report of this sitting", self.client.get("/sittings/56/80/").content.decode())

    def test_what_is_stored_as_not_read_or_refused_is_reported_by_every_run(self):
        site = VoteSite(ROWS, {80: standard(), 81: NO_ANNEX, 83: BLOCKED})
        first = self.run_votes(site)
        self.assertEqual((first.votes_not_read, [(s, v) for s, v, _ in first.stored_not_read], [n for n, _ in first.stored_refused]), (1, [(81, 2)], [83]))
        site.reports[83] = LATER
        second = self.run_votes(site)
        self.assertEqual((second.counts["fresh"], second.votes_not_read, second.problems), (2, 0, []), "this run met no trouble of its own")
        self.assertEqual(([(s, v) for s, v, _ in second.stored_not_read], second.stored_refused), ([(81, 2)], []))
        self.assertIn("has neither a block of counts", second.stored_not_read[0][2])
        self.assertEqual(self.run_votes(site, first=80, last=80).stored_not_read, [], "only the sittings of the range")
        self.assertEqual(stored_problems(56, 1, 9999), ([], second.stored_not_read))
        self.assertEqual(plan(56, policy=policy())["not-read"], 1)

    def test_limit_counts_requests_and_the_next_run_goes_on(self):
        site = self.site()
        report = self.run_votes(site, limit=1)
        self.assertEqual((site.requested, report.limit_reached, report.requests), (["list", 80], True, 1))
        self.assertIn("limit of 1 requests", report.stopped)
        site.requested.clear()
        self.assertEqual(plan(56, limit=1, policy=policy()) | {"list_read_at": None},
                         {"listed": 4, "list_read_at": None, "curated": 0, "not-available": 1, "fresh": 1, "archive": 0, "request": 1, "beyond-limit": 1,
                          "refused": 0, "not-read": 0, "pause": 0.0, "seconds": 2})
        self.run_votes(site, limit=1)
        self.assertEqual(site.requested, ["list", 81])

    def test_range_stop_rules_and_interruption(self):
        site = self.site()
        self.run_votes(site, first=81, last=81)
        self.assertEqual((site.requested, list(Sitting.objects.values_list("number", flat=True))), (["list", 81], [81]))
        rows = [(n, "donderdag PM", "4 december 2025", DEFINITIVE) for n in range(1, 9)]
        failing = VoteSite(rows, {}, broken=range(1, 9))
        report = self.run_votes(failing, stop_after_failures=3)
        self.assertEqual((failing.requested, report.counts["failed"]), (["list", 1, 2, 3], 3))
        self.assertIn("3 requests in a row failed", report.stopped)
        blocked = VoteSite(rows, {n: b"<html><body><p>Even geduld</p></body></html>" for n in range(1, 9)})
        report = self.run_votes(blocked, stop_after_refused=2)
        self.assertEqual(blocked.requested, ["list", 1, 2])
        self.assertIn("were not the report asked for", report.stopped)
        self.assertIn("a later run asks for those reports again (to go on past them now: --from 3)", report.stopped)
        stopped = self.run_votes(VoteSite(ROWS, {}, interrupt=[80]), first=80)
        self.assertIn("interrupted by the user at sitting 80", stopped.stopped)
        with mock.patch.object(bulkvotes, "store_sitting", side_effect=OperationalError("server closed the connection")):
            lost = self.run_votes(self.site(), first=80)
        self.assertIn("the database could not be reached at sitting 80", lost.stopped)

    def test_without_the_list_nothing_is_asked_for(self):
        for site, words in ((self.site(broken=["list"]), "could not be obtained"), (self.site(list_body=sitting_list(ROWS, table=False)), "0 tables"),
                            (self.site(list_body=sitting_list(ROWS, legislature=55)), "legislature 55")):
            with self.assertRaises(ListUnavailable) as caught:
                self.run_votes(site)
            self.assertIn(words, str(caught.exception))
            self.assertEqual((site.requested, ListedSitting.objects.count(), Sitting.objects.count()), (["list"], 0, 0))
        for bad in (dict(legislature=0), dict(first=5, last=4), dict(limit=-1), dict(stop_after_failures=-1)):
            with self.assertRaises(ValueError):
                self.run_votes(self.site(), **bad)

    def test_without_a_new_list_nothing_is_asked_for_even_when_a_list_is_stored(self):
        self.run_votes(self.site(broken=[83]))
        site = self.site(broken=["list"])
        with self.assertRaises(ListUnavailable):
            self.run_votes(site)
        self.assertEqual(site.requested, ["list"], "sitting 83 failed last time and is not asked for: the site did not give its list")
        report = self.run_votes(site, archive_only=True)
        self.assertEqual((site.requested, report.listed, report.counts["fresh"], report.waiting), (["list"], 4, 2, 1), "the stored list serves a run that asks nothing")
        for bad in (dict(legislature=1000), dict(first=0), dict(last=10000), dict(limit=-1)):
            with self.assertRaises(ValueError):
                plan(**({"legislature": 56} | bad))

    def test_a_sitting_of_a_case_file_is_left_alone_and_an_editor_takes_a_bulk_sitting_over(self):
        rows = [(77, "donderdag Avond", "2 mei 2024", DEFINITIVE)]
        site = VoteSite(rows, {77: rb.report()}, legislature=55)
        report = self.run_votes(site, legislature=55)
        self.assertEqual((report.votes_read, RollCall.objects.filter(origin="software").count(), Ballot.objects.count()), (3, 3, 13))
        result = import_case(case().manifest(), offline=True)
        self.assertTrue(any("had been read in bulk: its" in m for m in result.messages), result.messages)
        self.assertEqual((RollCall.objects.filter(origin="software").count(), VoteQuestion.objects.count()), (0, 0))
        self.assertEqual(sorted(RollCall.objects.values_list("number", "origin")), [(1, "editor"), (2, "editor")], "only the votes of the case file's dossier")
        listing = ListedSitting.objects.get()
        self.assertEqual((listing.sitting, listing.reader_version, listing.read_at), (None, "", None))
        site.requested.clear()
        again = self.run_votes(site, legislature=55, refetch=True)
        self.assertEqual((site.requested, again.counts["curated"], RollCall.objects.filter(origin="software").count()), (["list"], 1, 0))
        self.assertEqual(plan(55, policy=policy())["curated"], 1)


class ImportVotesCommandTests(BulkVoteBase):
    def call(self, site, *args):
        out, err = StringIO(), StringIO()
        with mock.patch("sources.importer.fetch", site), mock.patch("proceedings.bulkvotes.FetchPolicy.from_settings", policy):
            try:
                call_command("import_votes", "56", *args, stdout=out, stderr=err)
            except CommandError as exc:
                return out.getvalue(), err.getvalue(), str(exc)
        return out.getvalue(), err.getvalue(), ""

    def test_dry_run_list_only_run_log_and_exit_status(self):
        site = self.site()
        out, _, error = self.call(site, "--dry-run")
        self.assertEqual((site.requested, error), ([], ""))
        self.assertIn("no list of the sittings of legislature 56 is stored", out)
        self.assertIn("dry run: nothing was requested and nothing was written", out)
        out, _, error = self.call(site, "--list-only")
        self.assertEqual((site.requested, error, Sitting.objects.count()), (["list"], "", 0))
        self.assertIn("sittings listed for legislature 56: 4", out)
        site.requested.clear()
        out, _, _ = self.call(site, "--dry-run")
        self.assertEqual(site.requested, [])
        self.assertIn("sittings listed in the range, by the list as stored on", out)
        self.assertIn("report not available yet by the list: 1", out)
        self.assertIn("to ask of the site: 1 list and 3 report(s), about 0 min 6 s at one request per 0 s", out)
        self.assertNotIn("stored as not read", out)
        out, err, error = self.call(site)
        self.assertEqual(site.requested, ["list", 80, 81, 83])
        self.assertIn("sittings in the range: read: 2, fresh: 0, curated: 0, not-available: 1, refused: 0, failed: 1", out)
        self.assertIn("reports asked of the site: 3; votes read: 6, not read: 1; questions: 8; ballots: 24; notes of the reader: 0", out)
        self.assertIn("sitting 81 vote 2: not read: the marker at paragraph", err)
        self.assertIn("sitting 83: failed:", err)
        self.assertIn("stored for the range, by this run or an earlier one: 1 vote(s) not read, in sitting(s) 81", out)
        self.assertEqual(error, "in this run 1 report(s) could not be obtained; stored for the range: 0 file(s) not taken for the report of their sitting, "
                                "1 vote(s) not read; see the log and the pages of the sittings")
        logs = sorted((Path(settings.BASE_DIR) / "var" / "bulk").glob("56K-votes-*.jsonl"))
        lines = [json.loads(line) for log in logs for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([entry.get("sitting") for entry in lines if "sitting" in entry], [80, 81, 83])
        self.assertEqual(lines[-1]["stored_for_the_range"]["refused"], [])
        self.assertEqual([(v["sitting"], v["vote"]) for v in lines[-1]["stored_for_the_range"]["not_read"]], [(81, 2)])

    def test_a_second_run_does_not_end_clean_while_a_vote_is_not_read_or_a_file_is_refused(self):
        site = VoteSite(ROWS, {80: standard(), 81: NO_ANNEX, 83: BLOCKED})
        self.assertIn("1 vote(s) not read", self.call(site)[2])
        site.requested.clear()
        out, _, _ = self.call(site, "--dry-run")
        self.assertIn("up to date: 2; to read from a copy in the archive, no request: 0", out)
        self.assertIn("to ask of the site: 1 list and 1 report(s)", out)
        self.assertIn("of those, refused by an earlier run and asked for again: 1", out)
        self.assertIn("votes stored as not read in the range: 1; a run ends with an error while a vote is not read or a file is refused", out)
        site.reports[83] = LATER
        out, err, error = self.call(site)
        self.assertEqual(site.requested, ["list", 83])
        self.assertIn("sittings in the range: read: 1, fresh: 2,", out)
        self.assertIn("votes read: 1, not read: 0;", out)
        self.assertIn("stored for the range, by this run or an earlier one: 1 vote(s) not read, in sitting(s) 81", out)
        self.assertEqual(error, "in this run 0 report(s) could not be obtained; stored for the range: 0 file(s) not taken for the report of their sitting, "
                                "1 vote(s) not read; see the log and the pages of the sittings")
        site.requested.clear()
        out, err, error = self.call(site, "--from", "83")
        self.assertEqual((site.requested, error, err), (["list"], "", ""), "the range holds no vote that was not read")
        out, err, error = self.call(VoteSite(ROWS, {}, broken=["list"]), "--archive-only")
        self.assertIn("1 vote(s) not read", error)

    def test_a_clean_run_and_a_limit_end_without_error(self):
        rows = [(80, "donderdag PM", "4 december 2025", DEFINITIVE), (79, "woensdag PM", "3 december 2025", DEFINITIVE)]
        site = VoteSite(rows, {80: standard(), 79: report56(heading(1, "Vragen", "Questions"), sitting=79, date_line="Woensdag 3 december 2025")})
        out, err, error = self.call(site, "--limit", "1")
        self.assertEqual((error, err), ("", ""))
        self.assertIn("stopped: the limit of 1 requests was reached", out)
        out, err, error = self.call(site)
        self.assertEqual((error, err, site.requested), ("", "", ["list", 79, "list", 80]))
        self.assertEqual(Sitting.objects.get(number=79).roll_calls.count(), 0, "a sitting without a vote is read and holds none")

    def test_bad_arguments_and_a_missing_list_are_errors(self):
        self.assertIn("legislature must be 1-999", self.call(self.site(), "--from", "9", "--to", "3")[2])
        self.assertIn("legislature must be 1-999", self.call(self.site(), "--dry-run", "--from", "9", "--to", "3")[2])
        site = self.site(broken=["list"])
        error = self.call(site)[2]
        self.assertIn("no report was asked for", error)
        self.assertIn("--archive-only", error)
        self.assertEqual(site.requested, ["list"])
