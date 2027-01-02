"""The member register, the roster of a legislature and the join of printed names to its persons. Invented names;
the answers of the data service are built in tests/register_builder.py and nothing is fetched."""
import json
import re
from datetime import date, datetime, timezone
from io import StringIO
from unittest import mock

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from legislation.models import Amendment, AmendmentSponsor, DocumentText
from people import register
from people.models import NameUse, Person, PrintedName, RegisterLine, RosterName
from people.roster import RosterError, build_roster, groups_on, match_names, match_printed_name, read_register, roster_of
from sources import archive
from sources.fetch import Fetched, FetchError, FetchPolicy, site_key
from sources.models import Document, DocumentAuthor, Dossier, SourceSnapshot

from .register_builder import DISCLAIMER, body, group_listing, listing, plenary, plenary_listing, role
from .test_import_and_reader import ImportBase

GROUPS = {9201: "Groep A", 9202: "Groep B"}


def policy():
    return FetchPolicy(allowed_hosts=("data.dekamer.be",), max_bytes=10**7, timeout=5, min_interval=0.0, user_agent="test")


class Service:
    """Stands in for the Chamber's data service: an answer per address, the addresses asked for in order."""

    def __init__(self, answers: dict, broken=()):
        self.answers, self.broken, self.requested, self.policies = answers, set(broken), [], []

    def __call__(self, url, policy=None):
        self.requested.append(url)
        self.policies.append(policy)
        if url in self.broken or url not in self.answers:
            raise FetchError(f"{url}: HTTP 500 Internal Server Error", status=500)
        return Fetched(body=self.answers[url], content_type="application/json", charset=None, final_url=url)


def service(seats=None, groups=None, leg=56, **kw) -> Service:
    """Bea and Cor sit and are in Groep A, Dan sat until February 2025 and was in Groep B; a placeholder line names nobody."""
    seats = seats if seats is not None else [
        role(1, 7108, "Sample, Bea (A.B.)", "20240609"), role(2, 930, "Van Tester, Cor ()", "20240609"),
        role(3, 7109, "Sample, Dan (null)", "20240609", "20250203")]
    groups = groups if groups is not None else {
        9201: [role(11, 7108, "Sample, Bea (A.B.)", "20240710", body_id=9201, function="Lid-Kamer/Fractie lid"),
               role(12, 930, "Van Tester, Cor ()", "20240710", "20260119", body_id=9201, function="Lid-Kamer/Fractie lid"),
               role(14, 6471, "., N (null)", "20240609", body_id=9201, function="Lid-Kamer/Fractie lid")],
        9202: [role(13, 7109, "Sample, Dan (null)", "20240710", "20250203", body_id=9202, function="Lid-Kamer/Fractie lid"),
               role(15, 930, "Van Tester, Cor ()", "20260120", body_id=9202, function="Lid-Kamer/Fractie lid")]}
    answers = {register.groups_url(leg): group_listing(GROUPS, leg), register.plenary_url(leg): plenary_listing(leg=leg),
               register.body_url(9100): plenary(seats, leg=leg)}
    answers |= {register.body_url(i): body(i, GROUPS[i], roles, leg=leg) for i, roles in groups.items()}
    return Service(answers, **kw)


class RegisterReaderTests(SimpleTestCase):
    def test_list_gives_the_groups_and_not_their_parents(self):
        listed = register.parse_list(group_listing(GROUPS))
        self.assertEqual([(b.id, b.path_nl.rsplit("/", 1)[1]) for b in register.group_bodies(listed, 56)], [(9201, "Groep A"), (9202, "Groep B")])
        self.assertEqual(register.plenary_body(register.parse_list(plenary_listing()), 56).id, 9100)

    def test_list_in_parts_or_of_other_bodies_is_refused(self):
        with self.assertRaisesMessage(register.RegisterError, "2 of 40 bodies"):
            register.parse_list(listing((1, "x", "/a", "/a"), (2, "y", "/b", "/b"), total=40))
        with self.assertRaisesMessage(register.RegisterError, "not one"):
            register.group_bodies(register.parse_list(plenary_listing()), 56)  # another branch of the tree under the groups' address
        with self.assertRaisesMessage(register.RegisterError, "holds nothing"):
            register.group_bodies([], 56)
        with self.assertRaisesMessage(register.RegisterError, "0 bodies named"):
            register.plenary_body(register.parse_list(group_listing(GROUPS)), 56)
        for raw in (b"<html>Onderhoud</html>", b"[]", b'{"items": 3}', "{\"items\": [], \"total\": \"é\"}".encode("latin-1")):
            with self.subTest(raw=raw):
                with self.assertRaises(register.RegisterError):
                    register.parse_list(raw)

    def test_body_gives_names_numbers_dates_and_nothing_else_about_a_person(self):
        got = register.parse_body(body(9201, "Groep A", [
            role(11, 7108, "Sample,  Bea (A.B.)", "20240710", body_id=9201, function="Lid-Kamer/Fractie lid", birthDate="19800101", email="bea@example.org"),
            role(12, 930, "Van Tester, Cor ()", "20240710", "20260119", body_id=9201, function=None)]))
        self.assertEqual((got.id, got.label_nl, got.path_nl, got.disclaimer), (9201, "Groep A", "/Wetgevende macht/Kvvcr/Leg 56/Politieke fracties/Erkende/Groep A", DISCLAIMER))
        first, second = got.lines
        self.assertEqual((first.register_id, first.role_id, first.name_printed, first.family_name, first.given_name, first.begin, first.end, first.status, first.function),
                         (7108, 11, "Sample, Bea", "Sample", "Bea", date(2024, 7, 10), None, "active", "Lid-Kamer/Fractie lid"))
        self.assertEqual((second.end, second.status, second.function), (date(2026, 1, 19), "passive", ""))
        # The reader keeps what its record names; the initials of other given names, the language code and anything else in the answer are not read.
        self.assertEqual(set(vars(first)), {"role_id", "register_id", "name_printed", "family_name", "given_name", "begin", "end", "status", "function"})

    def test_line_that_names_nobody_is_set_apart_with_the_reason(self):
        got = register.parse_body(body(9201, "Groep A", [role(14, 6471, "., N (null)", "20240609", body_id=9201)]))
        self.assertEqual((got.lines, got.not_read), ((), ((14, "., N (null)", "the line names no person"),)))

    def test_unknown_layout_stops_the_reading(self):
        good = role(11, 7108, "Sample, Bea ()", "20240710", body_id=9201)
        cases = {"not a date printed as YYYYMMDD": {**good, "beginDate": "10/07/2024"}, "not a valid date": {**good, "endDate": "20241340"},
                 "about another body": {**good, "ouSummary": {"id": 9999}}, "'personSummary' is missing": {k: v for k, v in good.items() if k != "personSummary"},
                 "is not printed as 'family name, given name'": {**good, "personSummary": {"id": "7108", "shortName": "Bea Sample"}},
                 "is not a number of the register": {**good, "personSummary": {"id": "abc", "shortName": "Sample, Bea ()"}}}
        for message, record in cases.items():
            with self.subTest(message=message):
                with self.assertRaisesMessage(register.RegisterError, message):
                    register.parse_body(body(9201, "Groep A", [record]))
        with self.assertRaisesMessage(register.RegisterError, "holds 0 bodies"):
            register.parse_body(json.dumps({"items": []}).encode())
        with self.assertRaisesMessage(register.RegisterError, "'role' is missing"):
            register.parse_body(json.dumps({"items": [{"id": "9201", "NL": "x", "FR": "x", "fullNameNL": "/x"}]}).encode())


class FetchHostTests(SimpleTestCase):
    def test_data_service_is_on_the_allowlist_and_paced_with_the_chambers_site(self):
        self.assertIn("data.dekamer.be", settings.SOURCE_FETCH_HOSTS)
        allowed = FetchPolicy.from_settings()
        self.assertEqual(allowed.check(register.groups_url(56)), "data.dekamer.be")
        self.assertEqual(allowed.check(register.body_url(10516)), "data.dekamer.be")
        self.assertEqual(site_key("data.dekamer.be"), site_key("www.dekamer.be"))  # one pause for all requests to the Chamber
        for url in ("https://evil.data.dekamer.be/opda/orgn/1", "http://data.dekamer.be/opda/orgn/1", "https://data.dekamer.be:8443/opda/orgn/1",
                    "https://data.dekamer.be.example.org/opda/orgn/1"):
            with self.subTest(url=url):
                with self.assertRaises(FetchError):
                    allowed.check(url)


def snapshot(url="https://www.dekamer.be/flwb/html/56/N/56K0007.html", kind="dossier-fiche", at=datetime(2026, 12, 1, tzinfo=timezone.utc)) -> SourceSnapshot:
    digest = archive.sha256_hex(f"{url}{at}".encode())
    return SourceSnapshot.objects.create(url=url, kind=kind, sha256=digest, content_sha256=digest, retrieved_at=at, byte_length=1, origin="offline")


class People(ImportBase):
    """A dossier 56K7 with a bill and an amendment sheet; author lines and amendments are added by each test."""

    def setUp(self):
        super().setUp()
        self.page = snapshot()
        self.dossier = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="7", title="Wetsvoorstel over iets", latest_snapshot=self.page)
        self.bill = self.document("001", "WETSVOORSTEL", is_main=True)
        self.sheet = self.document("002", "AMENDEMENT")

    def document(self, number, label, dossier=None, **kw):
        dossier = dossier or self.dossier
        return Document.objects.create(dossier=dossier, code_raw=f"{dossier.legislature}K{int(dossier.number):04d}{number}", body="K", number=number, type_label=label,
                                       filed_on=date(2025, 4, 4), snapshot=dossier.latest_snapshot, **kw)

    def author(self, name, key="", party="", document=None, position=None):
        document = document or self.bill
        position = document.authors.count() if position is None else position
        return DocumentAuthor.objects.create(document=document, position=position, printed=f"{name} {party} (AUTEUR)", name_raw=name, party_raw=party,
                                             role_raw="AUTEUR", member_key=key)

    def amendment(self, number, heading=(), signed=(), document=None, **kw):
        am = Amendment.objects.create(document=document or self.sheet, number=number, origin="software", parser_version="amendments-test",
                                      sponsor_printed_nl="de heer " + " en ".join(heading), signatures=[{"text": text, "anchor": f"p2-{i}"} for i, text in enumerate(signed)], **kw)
        for position, name in enumerate(heading):
            AmendmentSponsor.objects.create(amendment=am, position=position, name_printed=name)
        return am

    def read(self, site=None, **kw):
        return read_register(56, policy=policy(), fetcher=site or service(), **kw)


class RegisterStoreTests(People):
    def test_answers_are_stored_as_snapshots_and_the_lines_kept_with_them(self):
        site = service()
        shared = policy()
        report = read_register(56, policy=shared, fetcher=site)
        self.assertEqual(site.requested, [register.groups_url(56), register.plenary_url(56), register.body_url(9100), register.body_url(9201), register.body_url(9202)])
        self.assertTrue(all(p is shared for p in site.policies), "one fetch policy for the run, so the pause holds")
        self.assertEqual((report.requests, report.snapshots_created, report.snapshots_reused, report.seats, report.groups, report.persons), (5, 5, 0, 3, 4, 3))
        self.assertEqual(report.bodies, [("PLENUMVERGADERING", 3), ("Groep A", 2), ("Groep B", 2)])
        self.assertEqual(report.not_read, [("Groep A", 14, "., N (null)", "the line names no person")])
        self.assertEqual(report.disclaimers, [DISCLAIMER])
        stored = SourceSnapshot.objects.filter(kind="member-register")
        self.assertEqual((stored.count(), {s.origin for s in stored}, {s.encoding for s in stored}), (5, {"live"}, {"utf-8"}))
        one = stored.get(url=register.body_url(9201))
        self.assertEqual(archive.load(one.sha256), site.answers[register.body_url(9201)])  # the exact bytes are the evidence
        self.assertIn("test data", one.rights_note)
        line = RegisterLine.objects.get(role_id=12)
        self.assertEqual((line.legislature, line.kind, line.register_id, line.name_printed, line.family_name, line.given_name, line.label_nl, line.begin, line.end,
                          line.status_printed, line.function, line.snapshot),
                         (56, "group", 930, "Van Tester, Cor", "Van Tester", "Cor", "Groep A", date(2024, 7, 10), date(2026, 1, 19), "passive", "Lid-Kamer/Fractie lid", one))
        self.assertEqual(RegisterLine.objects.filter(kind="seat").count(), 3)
        self.assertFalse(RegisterLine.objects.filter(register_id=6471).exists())  # the placeholder is no person

    def test_answers_are_stored_whole_and_their_other_fields_go_into_no_table(self):
        self.read()
        stored = [json.loads(archive.load(s.sha256)) for s in SourceSnapshot.objects.filter(kind="member-register", url=register.body_url(9100))]
        self.assertEqual({r["languageCode"] for r in stored[0]["items"][0]["role"]}, {"N"})  # the exact answer, with what the site does not read
        held = [field.name for model in (RegisterLine, Person, RosterName, PrintedName) for field in model._meta.get_fields()]
        self.assertFalse([name for name in held if "language" in name or "prestation" in name])

    def test_second_reading_of_the_same_answers_stores_no_second_copy_and_replaces_the_lines(self):
        self.read()
        report = self.read()
        self.assertEqual((report.snapshots_created, report.snapshots_reused, SourceSnapshot.objects.filter(kind="member-register").count()), (0, 5, 5))
        self.assertEqual(RegisterLine.objects.count(), 7)
        changed = service(seats=[role(1, 7108, "Sample, Bea ()", "20240609")], groups={9201: [], 9202: []})
        report = self.read(changed)
        self.assertEqual((report.snapshots_created, RegisterLine.objects.count()), (3, 1))  # the lists are the same; the three bodies changed
        self.assertEqual(SourceSnapshot.objects.filter(url=register.body_url(9100)).count(), 2)  # the earlier answer is kept

    def test_failure_or_unknown_layout_leaves_the_stored_lines(self):
        self.read()
        for site, message in ((service(broken=[register.body_url(9202)]), "could not be read"),
                              (service(groups={9201: [{"id": 11}], 9202: []}), "not in the layout this reader knows"),
                              (service(seats=[]), "lists nobody")):
            with self.subTest(message=message):
                with self.assertRaisesMessage(RosterError, message):
                    self.read(site)
                self.assertEqual(RegisterLine.objects.count(), 7)

    def test_request_limit_is_checked_before_the_bodies_are_asked_for(self):
        site = service()
        with self.assertRaisesMessage(RosterError, "takes 5 requests (2 political groups, the plenary assembly, two lists) and 4 are allowed"):
            self.read(site, max_requests=4)
        self.assertEqual((len(site.requested), RegisterLine.objects.count()), (2, 0))
        with self.assertRaisesMessage(RosterError, "at least 3 requests"):
            self.read(site, max_requests=2)

    def test_answer_about_another_body_than_asked_for_is_refused(self):
        site = service()
        site.answers[register.body_url(9201)] = body(9202, "Groep B", [])
        with self.assertRaisesMessage(RosterError, "the answer is about 9202"):
            self.read(site)

    def test_command_reports_what_was_read_and_what_the_service_says_of_itself(self):
        out = StringIO()
        with mock.patch("people.roster.fetch", service()), mock.patch("sources.fetch.FetchPolicy.wait_turn"):
            call_command("read_register", "56", stdout=out)
        text = out.getvalue()
        for part in ("5 request(s); 5 answer(s) stored", "3 bodies: PLENUMVERGADERING 3, Groep A 2, Groep B 2", "3 line(s) of seats and 4 of group membership, about 3 person(s)",
                     "not read: line 14 of Groep A", "test-gegevens", "manage.py match_names 56"):
            self.assertIn(part, text)
        with mock.patch("people.roster.fetch", service(broken=[register.groups_url(56)])), mock.patch("sources.fetch.FetchPolicy.wait_turn"):
            with self.assertRaisesMessage(CommandError, "could not be read"):
                call_command("read_register", "56", stdout=StringIO())
        for bad in (["0"], ["56", "--max-requests", "0"]):
            with self.assertRaises(CommandError):
                call_command("read_register", *bad, stdout=StringIO())


class RosterTests(People):
    def test_person_of_the_register_and_member_key_are_joined_by_name_never_by_number(self):
        self.read()
        self.author("Bea, Sample", "07108", "Groep A")  # the key equals the number of the register
        self.author("Cor, Van Tester", "00972", "Groep A")  # an older member: key 00972, number 930
        self.author("Regering")  # no key: no person
        report = build_roster(56)
        self.assertEqual((report.persons, report.both, report.key_only, report.register_only, report.numbers_equal, report.numbers_differ), (3, 2, 0, 1, 1, 1))
        self.assertEqual((report.not_joined, report.problems), ([], []))
        cor = Person.objects.get(member_key="00972")
        self.assertEqual((cor.key, cor.register_id, cor.family_name, cor.given_name, cor.name), ("00972", 930, "Van Tester", "Cor", "Cor Van Tester"))
        dan = Person.objects.get(register_id=7109)
        self.assertEqual((dan.key, dan.member_key), ("actr_7109", ""))  # the register knows him; no stored page prints a key for him
        forms = {(n.person.key, n.source, n.printed, n.family_name, n.given_name, n.lines) for n in RosterName.objects.filter(legislature=56)}
        self.assertEqual(forms, {("00972", "register", "Van Tester, Cor", "Van Tester", "Cor", 3), ("00972", "dossier-page", "Cor, Van Tester", "Van Tester", "Cor", 1),
                                 ("07108", "register", "Sample, Bea", "Sample", "Bea", 2), ("07108", "dossier-page", "Bea, Sample", "Sample", "Bea", 1),
                                 ("actr_7109", "register", "Sample, Dan", "Sample", "Dan", 2)})
        self.assertEqual(RosterName.objects.get(person=cor, source="dossier-page").snapshot, self.page)  # each form with a stored copy that prints it
        self.assertEqual(RosterName.objects.get(person=cor, source="register").snapshot.kind, "member-register")

    def test_person_listed_in_a_group_without_a_seat_is_not_on_the_roster(self):
        site = service()
        site.answers[register.body_url(9202)] = body(9202, "Groep B", [role(16, 7300, "Placeholder, Pat ()", "20250113", body_id=9202)])
        self.read(site)
        report = build_roster(56)
        self.assertEqual((report.persons, report.without_seat), (3, [("Placeholder, Pat", "Groep B")]))
        self.assertFalse(Person.objects.filter(register_id=7300).exists())
        self.assertTrue(RegisterLine.objects.filter(register_id=7300).exists())  # kept as read
        self.assertEqual(match_printed_name("Pat Placeholder", 56).status, "none")
        out = StringIO()
        call_command("match_names", "56", stdout=out)
        self.assertIn("not on the roster, listed by the register in a group and not in the plenary assembly: Placeholder, Pat (Groep B)", out.getvalue())

    def test_group_lines_of_the_register_on_a_day(self):
        self.read()
        self.author("Cor, Van Tester", "00972")
        self.author("Zed, Other", "07999")
        build_roster(56)
        cor = Person.objects.get(member_key="00972")
        labels = lambda day: [line.label_nl for line in groups_on(cor, 56, day)]  # noqa: E731
        self.assertEqual((labels(date(2024, 7, 9)), labels(date(2024, 7, 10)), labels(date(2026, 1, 19)), labels(date(2026, 1, 21))), ([], ["Groep A"], ["Groep A"], ["Groep B"]))
        self.assertEqual(labels(date(2026, 1, 20)), ["Groep B"])  # Groep A ended the day before
        self.assertEqual(groups_on(Person.objects.get(member_key="07999"), 56, date(2025, 1, 1)), [])  # no number of the register: nothing printed
        self.assertEqual(groups_on(cor, 55, date(2025, 1, 1)), [])

    def test_number_alone_joins_nobody(self):
        self.read()
        self.author("Zed, Other", "07109")  # the key is Dan's number in the register; the name is not his
        report = build_roster(56)
        self.assertEqual((report.both, report.key_only, report.register_only), (0, 1, 3))
        self.assertEqual((Person.objects.get(member_key="07109").register_id, Person.objects.get(register_id=7109).member_key), (None, ""))

    def test_name_borne_by_two_on_one_side_joins_nobody(self):
        self.read(service(seats=[role(1, 7108, "Sample, Bea ()", "20240609"), role(2, 7200, "Sample, Bea ()", "20240609")], groups={9201: [], 9202: []}))
        self.author("Bea, Sample", "07108")
        report = build_roster(56)
        self.assertEqual((report.both, report.key_only, report.register_only), (0, 1, 2))
        self.assertIn("member key 07108: its printed name is that of 2 person(s) of the register (7108, 7200)", report.not_joined[0])

    def test_without_the_register_the_roster_is_the_member_keys_of_the_dossier_pages(self):
        self.author("Bea, Sample", "07108", "Groep A")
        self.author("Bea, Sample-Dubois", "07108", "Groep A", document=self.sheet)  # another form printed with the same key
        self.author("Bea, Sample", "07108", "Groep A", document=self.document("003", "AMENDEMENT"))
        self.author("Gouvernement/Regering", "09999")  # a key on a line that is no 'given, family': not a name form
        report = build_roster(56)
        self.assertEqual((report.persons, report.key_only), (1, 1))
        self.assertIn("member key 09999: 1 author line(s) print the name as 'Gouvernement/Regering'", report.problems[0])
        bea = Person.objects.get()
        self.assertEqual((bea.key, bea.register_id, bea.family_name), ("07108", None, "Sample"))  # shown by the form most lines print
        self.assertEqual([c.forms for c in roster_of(56)], [(("Sample", "Bea"), ("Sample-Dubois", "Bea"))])
        self.assertEqual(roster_of(55), ())

    def test_register_read_later_joins_the_person_and_keeps_the_address_of_the_member_key(self):
        self.author("Cor, Van Tester", "00972")
        build_roster(56)
        self.read()
        build_roster(56)
        self.assertEqual((Person.objects.get(member_key="00972").register_id, Person.objects.filter(key="actr_930").count()), (930, 0))
        self.assertEqual(Person.objects.count(), 3)

    def test_join_is_undone_when_the_names_no_longer_make_it(self):
        def cor_as(*seats):  # the register read again: Cor's lines print another name, or a second person bears his
            return service(seats=[role(1, 7108, "Sample, Bea (A.B.)", "20240609"), *seats], groups={9201: [], 9202: []})

        for why, site in (("renamed", cor_as(role(2, 930, "Van Testerling, Corin ()", "20240609"))),
                          ("borne by two", cor_as(role(2, 930, "Van Tester, Cor ()", "20240609"), role(4, 7300, "Van Tester, Cor ()", "20240609")))):
            with self.subTest(why=why):
                Person.objects.all().delete()
                DocumentAuthor.objects.filter(member_key="00972").delete()
                self.read()
                self.author("Cor, Van Tester", "00972", position=0)
                self.assertEqual(build_roster(56).both, 1)
                self.assertEqual(Person.objects.get(member_key="00972").register_id, 930)
                self.read(site)
                report = build_roster(56)
                cor = Person.objects.get(member_key="00972")
                self.assertEqual((cor.register_id, cor.name), (None, "Cor Van Tester"))  # the name of the dossier pages, not the register's
                alone = Person.objects.get(register_id=930)
                self.assertEqual((alone.key, alone.member_key), ("actr_930", ""))
                self.assertEqual({n.source for n in RosterName.objects.filter(person=cor)}, {"dossier-page"})
                self.assertTrue(any("member key 00972 was joined to number 930 of the register" in line and "undone" in line for line in report.problems),
                                report.problems)
                self.assertEqual(report.both, 0)

    def test_command_ends_with_an_error_when_a_join_was_undone(self):
        self.read()
        self.author("Cor, Van Tester", "00972")
        call_command("match_names", "56", stdout=StringIO())
        self.read(service(seats=[role(1, 7108, "Sample, Bea (A.B.)", "20240609"), role(2, 930, "Van Testerling, Corin ()", "20240609")], groups={9201: [], 9202: []}))
        out = StringIO()
        with self.assertRaisesMessage(CommandError, "1 line(s) above need a person to look"):
            call_command("match_names", "56", stdout=out)
        self.assertIn("member key 00972 was joined to number 930 of the register; the names printed now do not make that join, so it was undone", out.getvalue())
        call_command("match_names", "56", stdout=StringIO())  # the next run finds nothing to undo

    def test_member_key_printed_later_takes_over_the_person_of_the_register(self):
        self.read()
        build_roster(56)
        self.assertEqual(Person.objects.get(register_id=930).key, "actr_930")
        self.author("Cor, Van Tester", "00972")
        build_roster(56)
        self.assertEqual((Person.objects.get(register_id=930).key, Person.objects.count()), ("00972", 3))
        answer = self.client.get("/m/actr_930/")
        self.assertEqual((answer.status_code, answer["Location"]), (302, "/m/00972/"))  # the earlier address still leads to the person
        self.assertEqual(self.client.get("/m/actr_999999/").status_code, 404)

    def test_rosters_are_kept_per_legislature(self):
        other = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=55, number="9", title="Ouder", latest_snapshot=self.page)
        self.author("Eva, Former", "01111", document=self.document("001", "WETSVOORSTEL", dossier=other))
        self.author("Bea, Sample", "07108")
        build_roster(55)
        build_roster(56)
        self.assertEqual(([c.key for c in roster_of(55)], [c.key for c in roster_of(56)]), (["01111"], ["07108"]))
        self.assertEqual(match_printed_name("Former", 56).status, "none")  # a member of another legislature is nobody here
        self.assertEqual(match_printed_name("Former", 55).person, "01111")


class MatchNamesTests(People):
    def setUp(self):
        super().setUp()
        self.read()
        self.author("Bea, Sample", "07108", "Groep A")
        self.author("Cor, Van Tester", "00972", "Groep A")
        build_roster(56)

    def test_every_printed_name_gets_an_outcome_and_only_a_single_fit_is_a_match(self):
        first = self.amendment(1, heading=["Van Tester", "Sample"], signed=["Cor Van Tester (Groep A)", "Bea Sample (Groep A)"])
        self.amendment(2, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", "De minister van Justitie, Dan Sample", "Bea Sampel (Groep A)",
                                                          "het bedrag “13.000” vervangen door het bedrag “0”."])
        report = match_names(56)
        self.assertEqual((report.roster, report.distinct, report.amendments, report.removed), (3, 7, 2, 0))
        self.assertEqual(dict(report.uses["signature"]), {"matched": 3, "government": 1, "none": 1, "not-a-name": 1})
        self.assertEqual(dict(report.forms["signature"]), {"matched": 2, "government": 1, "none": 1, "not-a-name": 1})
        self.assertEqual((dict(report.uses["heading"]), dict(report.forms["heading"])), ({"matched": 2, "ambiguous": 1}, {"matched": 1, "ambiguous": 1}))
        cor = PrintedName.objects.get(legislature=56, printed="Cor Van Tester (Groep A)")
        self.assertEqual((cor.status, cor.person.key, cor.how, cor.name, cor.label_printed, cor.uses, cor.method_version, cor.origin, cor.matched),
                         ("matched", "00972", "full-name", "Cor Van Tester", "Groep A", {"signature": 2}, "namematch-0.1", "software", True))
        family = PrintedName.objects.get(printed="Sample")
        self.assertEqual((family.status, family.person, family.candidates), ("ambiguous", None, [{"key": "07108", "name": "Bea Sample"}, {"key": "actr_7109", "name": "Dan Sample"}]))
        minister = PrintedName.objects.get(printed="De minister van Justitie, Dan Sample")
        self.assertEqual((minister.status, minister.person, minister.candidates), ("government", None, []))  # Dan sat in this legislature; a minister is not joined to him
        self.assertEqual(PrintedName.objects.get(printed="Bea Sampel (Groep A)").status, "none")
        self.assertEqual([(u.place, u.position, u.printed_name.printed) for u in NameUse.objects.filter(amendment=first)],
                         [("heading", 0, "Van Tester"), ("heading", 1, "Sample"), ("signature", 0, "Cor Van Tester (Groep A)"), ("signature", 1, "Bea Sample (Groep A)")])
        self.assertEqual(NameUse.objects.count(), 9)

    def test_second_run_changes_nothing_and_a_text_no_longer_printed_is_removed(self):
        first = self.amendment(1, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)"])
        match_names(56)
        held = set(PrintedName.objects.values_list("pk", "status", "person__key"))
        match_names(56)
        self.assertEqual(set(PrintedName.objects.values_list("pk", "status", "person__key")), held)
        first.delete()  # the sheet is read again: its amendments are made anew
        self.assertEqual(NameUse.objects.count(), 0)
        self.amendment(1, signed=["Bea Sample (Groep A)"])
        report = match_names(56)
        self.assertEqual((report.removed, list(PrintedName.objects.values_list("printed", flat=True))), (2, ["Bea Sample (Groep A)"]))

    def test_roster_that_changes_changes_the_outcome(self):
        self.amendment(1, heading=["Sample"])
        match_names(56)
        self.assertEqual(PrintedName.objects.get().status, "ambiguous")
        self.read(service(seats=[role(1, 7108, "Sample, Bea ()", "20240609")], groups={9201: [], 9202: []}))  # the register no longer lists Dan
        build_roster(56)
        match_names(56)
        self.assertEqual((PrintedName.objects.get().status, PrintedName.objects.get().person.key), ("matched", "07108"))

    def test_same_function_serves_the_names_of_a_vote_annex(self):
        roster = roster_of(56)
        for printed, expected in (("Van Tester Cor", ("matched", "00972")), ("Sample Bea", ("matched", "07108")), ("Sample Dan", ("matched", "actr_7109")),
                                  ("Sample", ("ambiguous", "")), ("Vantester Cor", ("matched", "00972")), ("Tester Cor", ("none", ""))):
            with self.subTest(printed=printed):
                outcome = match_printed_name(printed, 56, roster)
                self.assertEqual((outcome.status, outcome.person), expected)
        self.assertEqual(match_printed_name("Van Tester Cor", 56).person, "00972")  # the roster is read when none is passed
        self.assertEqual(match_printed_name("Van Tester Cor", 57).status, "none")  # no roster, no match

    def test_command_builds_the_roster_matches_and_prints_the_rates(self):
        self.amendment(1, heading=["Van Tester", "Sample"], signed=["Cor Van Tester (Groep A)", "Bea Sampel (Groep A)"])
        out = StringIO()
        call_command("match_names", "56", stdout=out)
        text = out.getvalue()
        for part in ("Roster of legislature 56: 3 person(s). 2 have a member key of the dossier pages and a number of the register, joined by name "
                     "(1 where the two numbers are equal, 1 where they differ); 0 a member key only; 1 a number of the register only.",
                     "namematch-0.1; matched by software, not checked by an editor", "4 distinct text(s) in 1 amendment(s)",
                     "signature lines under amendments: 2 distinct, printed 2 time(s)", "matched: 1 distinct, 1 time(s) (50.0%)",
                     "names in the headings of amendments: 2 distinct, printed 2 time(s)", "ambiguous: 1 distinct, 1 time(s) (50.0%)"):
            self.assertIn(part, text)
        with self.assertRaisesMessage(CommandError, "no dossier of legislature 57"):
            call_command("match_names", "57", stdout=StringIO())

    def test_command_refuses_an_empty_roster(self):
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=54, number="1", title="Oud", latest_snapshot=self.page)
        with self.assertRaisesMessage(CommandError, "the roster is empty"):
            call_command("match_names", "54", stdout=StringIO())


class NoOtherPersonalDataTests(SimpleTestCase):
    def test_tables_hold_names_keys_dates_and_labels_only(self):
        """A guard: a field added to these tables must be added here on purpose, after reading people/models.py."""
        fields = {model.__name__: sorted(f.name for f in model._meta.concrete_fields) for model in (Person, RosterName, RegisterLine)}
        self.assertEqual(fields, {
            "Person": ["chamber", "family_name", "given_name", "id", "jurisdiction", "key", "member_key", "register_id"],
            "RosterName": ["family_name", "given_name", "id", "legislature", "lines", "person", "printed", "snapshot", "source"],
            "RegisterLine": ["begin", "body_path", "end", "family_name", "function", "given_name", "id", "kind", "label_fr", "label_nl", "legislature",
                             "name_printed", "register_id", "role_id", "snapshot", "status_printed"],
        })


class SignatoryCompareTests(SimpleTestCase):
    """The pure comparison of the two sides (crosscheck.signatories)."""
    NAMES = {"1": "Bea Sample", "2": "Cor Van Tester", "3": "Dan Sample"}

    def side(self, persons="", government=False, open=(), lines=None, incomplete=0):
        from crosscheck.signatories import Side
        return Side(frozenset(persons), government, tuple(open), len(persons) + government + len(open) if lines is None else lines, incomplete)

    def verdict(self, signed, listed):
        from crosscheck.signatories import compare
        return compare(signed, listed, self.NAMES)

    def test_same_persons_agree_and_the_government_must_be_named_by_both(self):
        self.assertEqual(self.verdict(self.side("12"), self.side("21"))[:3], ("agree", "Both name the same 2 person(s).", 0))
        self.assertEqual(self.verdict(self.side("", True), self.side("", True))[:3], ("agree", "Both name no member and the government.", 0))
        verdict, summary, measure, _ = self.verdict(self.side("1", True), self.side("1"))
        self.assertEqual((verdict, measure), ("disagree", 1))
        self.assertEqual(summary, "The government is named by the signature lines only.")

    def test_person_on_one_side_only_is_a_disagreement_with_the_names(self):
        verdict, summary, measure, detail = self.verdict(self.side("12"), self.side("13"))
        self.assertEqual((verdict, measure), ("disagree", 2))
        self.assertEqual(summary, "Signed and not listed as author on the dossier page: Cor Van Tester; listed as author on the dossier page and on no signature line: Dan Sample.")
        self.assertEqual(detail, {"only_signed": ["Cor Van Tester"], "only_listed": ["Dan Sample"]})
        self.assertEqual(self.verdict(self.side("1"), self.side("12"))[0], "disagree")  # every amendment has signature lines: nothing explains the missing person

    def test_side_with_a_name_not_joined_or_without_lines_does_not_answer(self):
        verdict, summary, measure, _ = self.verdict(self.side("1", open=["Bea Sampel: no person of the legislature has this name"]), self.side("1"))
        self.assertEqual((verdict, measure), ("unanswered", 0))
        self.assertIn("1 signature line(s) could not be joined to one person (Bea Sampel", summary)
        self.assertIn("no signature line was read on the sheet", self.verdict(self.side(""), self.side("1"))[1])
        self.assertIn("the dossier page lists no author for the sheet", self.verdict(self.side("1"), self.side(""))[1])
        self.assertIn("1 author line(s) of the dossier page", self.verdict(self.side("1"), self.side("1", open=["Zed, Other: none"]))[1])

    def test_fewer_signatories_than_authors_is_not_compared_when_signatures_are_missing(self):
        verdict, summary, _, detail = self.verdict(self.side("1", incomplete=2), self.side("12"))
        self.assertEqual(verdict, "unanswered")
        self.assertIn("lists 1 author(s) no signature line names (Cor Van Tester), and the names under 2 amendment(s) of the sheet could not be read", summary)
        self.assertEqual(detail["only_listed"], ["Cor Van Tester"])
        self.assertEqual(self.verdict(self.side("13", incomplete=2), self.side("12"))[0], "disagree")  # a signatory the page does not list is a difference whatever is missing
        self.assertEqual(self.verdict(self.side("1", incomplete=2), self.side("1"))[0], "agree")


class SignatoryCheckTests(People):
    def setUp(self):
        super().setUp()
        self.read()
        self.author("Bea, Sample", "07108", "Groep A")
        self.author("Cor, Van Tester", "00972", "Groep A")

    def run_check(self):
        out = StringIO()
        call_command("match_names", "56", stdout=StringIO())
        call_command("cross_check", "56", "--check", "sheet-signatories", stdout=out)
        return out.getvalue()

    def row(self, document=None):
        from crosscheck.models import CrossCheck
        return CrossCheck.objects.get(kind="sheet-signatories", document=document or self.sheet)

    def test_signatures_and_the_authors_of_the_dossier_page_name_the_same_persons(self):
        self.author("Cor, Van Tester", "00972", "Groep A", document=self.sheet)
        self.author("Dan, Sample", document=self.sheet)  # a line without a member key, joined by name to the person of the register
        self.amendment(1, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", "Dan Sample (Groep B)"])
        self.amendment(2, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", "het bedrag “13.000” vervangen door het bedrag “0”."])
        out = self.run_check()
        self.assertIn("sheet-signatories: 1 computed, 0 already current", out)
        self.assertIn("sheet-signatories: 1 compared; all methods agree 1, within tolerance 0, disagree 0, not comparable 0", out)
        row = self.row()
        self.assertEqual((row.verdict, row.summary, row.measure, row.key, row.detail["not_names"]), ("agree", "Both name the same 2 person(s).", 0, "002", 1))
        first, second = row.methods
        people = [{"key": "00972", "name": "Cor Van Tester"}, {"key": "actr_7109", "name": "Dan Sample"}]
        self.assertEqual((first["name"], first["version"], first["answer"]), ("signature lines of the sheet", "namematch-0.1",
                         {"persons": people, "government": False, "lines": 3, "amendments": 2, "without_signature": 0}))
        self.assertEqual((second["name"], second["answer"]), ("authors on the dossier page", {"persons": people, "government": False, "lines": 2}))
        self.assertIn("already current", self.run_check().replace("0 computed, 1 already current", "already current"))
        html = self.client.get("/checks/56/", {"check": "sheet-signatories", "verdict": "agree"}).content.decode()
        self.assertIn("2 persons: Cor Van Tester, Dan Sample", html)
        self.assertIn("Which persons put an amendment sheet forward?", html)
        self.assertIn("program methods", html)
        self.assertNotIn("verified", html.lower())

    def test_difference_government_and_sides_that_cannot_answer(self):
        self.author("Bea, Sample", "07108", "Groep A", document=self.sheet)
        self.amendment(1, signed=["Cor Van Tester (Groep A)"])
        government = self.document("003", "AMENDEMENT")
        self.author("Gouvernement/Regering", document=government)
        self.amendment(1, signed=["De minister van Justitie, Dan Sample"], document=government)
        unknown = self.document("004", "AMENDEMENT")
        self.author("Bea, Sample", "07108", document=unknown)
        self.amendment(1, signed=["Bea Sampel (Groep A)"], document=unknown)
        partly = self.document("005", "AMENDEMENT")
        self.author("Bea, Sample", "07108", document=partly)
        self.author("Cor, Van Tester", "00972", document=partly)
        self.amendment(1, signed=["Bea Sample"], document=partly)
        self.amendment(2, document=partly, not_read="amendment 2: not read")
        unlisted = self.document("006", "AMENDEMENT")
        self.amendment(1, signed=["Bea Sample"], document=unlisted)
        out = self.run_check()
        self.assertIn("sheet-signatories: 5 compared; all methods agree 1, within tolerance 0, disagree 1, not comparable 3", out)
        differ = self.row()
        self.assertEqual((differ.verdict, differ.measure), ("disagree", 2))
        self.assertEqual(differ.summary, "Signed and not listed as author on the dossier page: Cor Van Tester; listed as author on the dossier page and on no signature line: Bea Sample.")
        agree = self.row(government)
        self.assertEqual((agree.verdict, agree.summary), ("agree", "Both name no member and the government."))
        self.assertEqual(agree.methods[0]["answer"]["persons"], [])  # the minister is joined to no member, although a Dan Sample sat in this legislature
        open_name = self.row(unknown)
        self.assertEqual((open_name.verdict, open_name.methods[0]["answer"], open_name.answered), ("unanswered", None, 1))
        self.assertIn("not joined to one person: Bea Sampel (Groep A)", open_name.methods[0]["reason"])
        holes = self.row(partly)
        self.assertEqual((holes.verdict, holes.methods[0]["answer"], holes.answered), ("unanswered", None, 1))
        self.assertEqual(holes.methods[0]["reason"], "the names under 1 of 2 amendment(s) could not be read, and the lines read name 1 person(s): Bea Sample")
        self.assertIn("the dossier page lists no author for the sheet", self.row(unlisted).summary)
        html = self.client.get("/checks/56/", {"check": "sheet-signatories", "verdict": "disagree"}).content.decode()
        self.assertIn("1 person: Cor Van Tester", html)
        self.assertIn("/d/56K7/amendments/", html)

    def test_name_without_a_stored_outcome_is_not_guessed_and_a_later_match_changes_the_row(self):
        self.author("Bea, Sample", "07108", document=self.sheet)
        self.amendment(1, signed=["Bea Sample"])
        out = StringIO()
        call_command("cross_check", "56", "--check", "sheet-signatories", stdout=out)  # match_names was not run
        row = self.row()
        self.assertEqual(row.verdict, "unanswered")
        self.assertIn("no outcome is stored for this text: run match_names", row.methods[0]["reason"])
        self.run_check()
        self.assertEqual(self.row().verdict, "agree")  # the stored outcome is part of what the row was made from


class PageTests(People):
    """The amendments page and the member page after the names were matched."""

    def setUp(self):
        super().setUp()
        self.read()
        self.author("Bea, Sample", "07108", "Groep A")
        self.author("Cor, Van Tester", "00972", "Groep A")
        self.author("Cor, Van Tester", "00972", "Groep B", document=self.sheet)
        self.first = self.amendment(1, heading=["Van Tester", "Sample"], signed=["Cor Van Tester (Groep A)", "Dan Sample (Groep B)", "Kor Van Tester (Groep A)"])
        self.amendment(2, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", "De minister van Justitie, Dan Sample"])

    def html(self, path, **query):
        answer = self.client.get(path, query)
        self.assertEqual(answer.status_code, 200, path)
        return answer.content.decode()

    def test_before_the_names_are_matched_the_amendments_page_is_as_it_was(self):
        html = self.html("/d/56K7/amendments/")
        self.assertIn("no name is joined to a person or to a political group", html)
        self.assertIn("Signed as printed: Cor Van Tester (Groep A)", html)
        self.assertNotIn("matched", html)
        self.assertNotIn("Names in the heading", html)

    def test_amendments_page_links_a_matched_name_and_gives_the_reason_for_every_other(self):
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/d/56K7/amendments/")
        self.assertIn("namematch-0.1; matched by software, not checked by an editor", html)
        self.assertIn("A misspelt name is not matched: nothing is guessed.", html)
        self.assertNotIn("no name is joined to a person or to a political group", html)
        signed = re.findall(r"<p class=\"small\">Signed as printed: (.*?)</p>", html)
        self.assertEqual(len(signed), 5)
        self.assertIn('Cor Van Tester (Groep A) <a class="anchor"', signed[0])  # the line as printed comes first, whatever was matched
        self.assertIn('<a href="/m/00972/">Cor Van Tester</a> <span class="tag">matched by software, not checked by an editor</span>', signed[0])
        self.assertIn('<a href="/m/actr_7109/">Dan Sample</a>', signed[1])  # a person only the register lists has a page too
        self.assertIn('<span class="tag">not matched</span>', signed[2])
        self.assertIn("No person of legislature 56 has this name in the stored sources. The family name is that of Cor Van Tester, printed here with another given name.", signed[2])
        self.assertIn('Pages of the persons named: <a href="/m/00972/">Cor Van Tester</a>.', signed[2])
        self.assertIn("Printed with a title of the government.", signed[4])
        self.assertNotIn("/m/actr_7109/", signed[4])  # the minister is joined to no member
        named = re.findall(r"Names in the heading: (.*?)</p>", html)
        self.assertEqual(len(named), 2)
        self.assertIn('Van Tester <a href="/m/00972/">Cor Van Tester</a>', named[0])
        self.assertIn("Sample <span class=\"tag\">not matched</span>", named[0])
        self.assertIn("The printed name fits 2 persons of legislature 56 (Bea Sample, Dan Sample); it is joined to none of them.", named[0])
        self.assertNotIn("Tabled by", html)

    def test_amendments_page_takes_few_queries_whatever_the_number_of_names(self):
        call_command("match_names", "56", stdout=StringIO())
        few = self.queries("/d/56K7/amendments/")
        for n in range(3, 9):
            self.amendment(n, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", f"Bea Sample (Groep {n})"])
        call_command("match_names", "56", stdout=StringIO())
        self.assertEqual(self.queries("/d/56K7/amendments/"), few)  # one lookup for all the names of the page

    def queries(self, path) -> int:
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as seen:
            self.client.get(path)
        return len(seen)

    def test_member_page_lists_signed_amendments_and_says_what_the_lists_are(self):
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/m/00972/")
        self.assertIn("The lists on this page show only what the stored documents print, joined to this person by software (namematch-0.1; matched by software, not checked by an editor).", html)
        self.assertIn("They are lists, not a measure of anyone's work", html)
        self.assertIn("In legislature 56, 5 signature lines are printed under the stored amendments; 3 were joined to one person and 2 were not", html)
        self.assertIn('<h2 id="signed">Amendments signed, as read by software</h2>', html)
        self.assertIn("2 signature lines under stored amendments were joined to this person by name", html)
        rows = re.findall(r"<tr>\s*<td>.*?</tr>", html[html.index('id="signed"'):], re.S)
        self.assertEqual(len(rows), 2)
        self.assertIn('<a href="/d/56K7/">56K7</a> <span lang="nl">Wetsvoorstel over iets</span>', rows[0])
        self.assertIn('<a href="/d/56K7/amendments/#a-002-1">Amendment 1</a> <span class="small">on sheet 56K0007002</span>', rows[0])
        self.assertIn("<td>Cor Van Tester (Groep A)</td>", rows[0])
        self.assertIn("not how anyone voted", html)
        for word in ("rank", "most active", "score", "per cent", "average"):
            self.assertNotIn(word, html.lower())

    def test_names_of_an_amendment_that_was_not_read_are_shown_as_such(self):
        self.amendment(3, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", "Kor <b>Tester</b> (Groep A)"], not_read="a table")
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/d/56K7/amendments/")
        self.assertIn("2 amendments read, 1 not read", html)
        self.assertNotRegex(html, r'<article[^>]*id="a-002-3"')  # no card: it is not shown as read
        listed = html[html.index('id="not-read"'):]
        self.assertRegex(listed, r'Signed, as printed: Cor Van Tester \(Groep A\) <a class="anchor" href="/d/56K7/doc/002/#p2-0">p2-0</a> · <a href="/m/00972/">Cor Van Tester</a>')
        self.assertIn("Kor &lt;b&gt;Tester&lt;/b&gt; (Groep A)", listed)
        self.assertIn('<span class="tag">not matched</span>', listed)
        self.assertIn("Not read: a table.", listed)
        member = self.html("/m/00972/")
        self.assertIn('Amendment 3</a> <span class="small">on sheet 56K0007002 (its text was not read by the software)</span>', member)
        self.assertEqual(member.count("its text was not read"), 1)

    def test_group_is_shown_as_printed_with_where_and_when_never_as_a_fact(self):
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/m/00972/")
        party = html[html.index("Party as printed"):html.index('id="register"')]
        self.assertIn('printed as Groep A on the dossier page of <a href="/d/56K7/">56K7</a>, read on 1 December 2026', party)
        self.assertIn("printed as Groep B on the dossier page of", party)
        self.assertIn("does not say which party the member belongs to", party)
        register = html[html.index('id="register"'):html.index('id="documents"')]
        self.assertIn('Listed in the plenary assembly of legislature 56 from <time datetime="2024-06-09">9 June 2024</time>, no end printed', register)
        self.assertIn('Listed in the group <span lang="nl">Groep A</span> in legislature 56 from <time datetime="2024-07-10">10 July 2024</time> to <time datetime="2026-01-19">19 January 2026</time>', register)
        self.assertIn('Listed in the group <span lang="nl">Groep B</span> in legislature 56 from <time datetime="2026-01-20">20 January 2026</time>, no end printed', register)
        self.assertIn("The service says of its own data that they are test data, not necessarily complete or up to date.", register)
        self.assertIn("The site does not say which group the person belongs to today.", register)
        self.assertRegex(register, r"printed when it was read on \d{1,2} \w+ \d{4}")

    def test_members_page_publishes_the_rates_of_the_matching(self):
        self.assertNotIn('id="lookup"', self.html("/members/"))  # nothing is matched yet: no figure
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/members/")
        part = html[html.index('id="lookup"'):]
        self.assertIn("Legislature 56: printed names and how software read them (namematch-0.1)", part)
        row = re.search(r"Signature lines under amendments</th>(.*?)</tr>", part, re.S).group(1)
        cells = re.findall(r'<td class="num">(.*?)</td>', row)
        self.assertEqual(cells[0], "5 (4)")  # five lines printed, four distinct texts
        self.assertTrue(cells[1].startswith("3 (2)") and "60.0" in cells[1], cells[1])  # matched
        self.assertIn("test data", part)
        self.assertIn("no date of birth, address, e-mail, photograph or language group", part)
        self.assertIn("kept whole as stored copies, which also carry fields the site never reads, such as a language code per line", part)
        self.assertIn("not anyone's work", part)

    def test_person_only_the_register_lists_has_a_page_without_documents(self):
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/m/actr_7109/")
        self.assertIn("<h1>Dan Sample</h1>", html)
        self.assertIn("No dossier page in this collection prints a member key for this person: the name comes from the Chamber's member register (number 7109)", html)
        self.assertNotIn("cvview.cfm", html)  # no profile link without a member key
        self.assertNotIn("Party as printed", html)
        self.assertIn("1 signature line under stored amendments was joined to this person by name", html)
        self.assertIn("<td>Dan Sample (Groep B)</td>", html)
        self.assertNotIn("De minister van Justitie", html)  # the line with a government title is on nobody's list
        self.assertIn("None in this collection.", html)

    def test_member_without_a_joined_signature_and_member_before_any_matching(self):
        html = self.html("/m/07108/")  # match_names was not run: the page is the page of the author lines
        self.assertNotIn('id="signed"', html)
        self.assertNotIn("joined to this person", html)
        call_command("match_names", "56", stdout=StringIO())
        html = self.html("/m/07108/")
        self.assertIn("No signature line under a stored amendment was joined to this person.", html)

    def test_list_of_signed_amendments_is_paged_and_keeps_the_kind(self):
        for n in range(3, 56):
            self.amendment(n, signed=["Cor Van Tester (Groep A)"])
        call_command("match_names", "56", stdout=StringIO())
        first = self.client.get("/m/00972/")
        self.assertEqual((first.context["signed_page"].paginator.count, len(first.context["signed_page"])), (55, 50))
        self.assertIn('href="?kind=main&amp;signed=2#signed" rel="next"', first.content.decode())
        second = self.client.get("/m/00972/", {"signed": "2", "kind": "amendments"})
        self.assertEqual(len(second.context["signed_page"]), 5)
        self.assertIn('href="?kind=amendments&amp;signed=1#signed" rel="prev"', second.content.decode())
        for odd in ("0", "999", "x", ""):
            self.assertEqual(self.client.get("/m/00972/", {"signed": odd}).status_code, 200)
        with self.assertNumQueries(self.queries("/m/00972/")):
            self.client.get("/m/00972/", {"signed": "2"})


class BallotTests(People):
    """The names printed under a plenary vote are matched by the same run and the same function as the signatures."""

    def setUp(self):
        super().setUp()
        from proceedings.models import Ballot, ListedSitting, Member, RollCall, Sitting

        self.read()
        self.author("Bea, Sample", "07108", "Groep A")
        self.author("Cor, Van Tester", "00972", "Groep A")
        report = snapshot("https://www.dekamer.be/doc/PCRI/html/56/ip080x.html", kind="plenary-report")
        self.sitting = Sitting.objects.create(jurisdiction="BE", chamber="K", legislature=56, number=80, held_on=date(2025, 12, 4), snapshot=report)
        ListedSitting.objects.create(jurisdiction="BE", chamber="K", legislature=56, number=80, held_on=date(2025, 12, 4), status_printed="definitieve versie",
                                     report_url=report.url, listed_in=snapshot("https://www.dekamer.be/kvvcr/showpage.cfm?list", kind="plenary-report"),
                                     sitting=self.sitting, reader_version="votes-test", read_status_printed="definitieve versie")
        self.roll = RollCall.objects.create(sitting=self.sitting, number=2, yes=2, no=1, abstain=0, body_yes=2, body_no=1, body_abstain=0, body_total=3,
                                            totals_agree=True, origin="software", reader_version="votes-test")
        for name, choice in (("Van Tester Cor", "yes"), ("Sample Bea", "yes"), ("Sample", "no")):
            member = Member.objects.create(jurisdiction="BE", chamber="K", legislature=56, name_printed=name)
            Ballot.objects.create(roll_call=self.roll, member=member, choice=choice)
        self.amendment(1, signed=["Cor Van Tester (Groep A)"])

    def test_names_of_the_votes_are_matched_with_the_signatures(self):
        out = StringIO()
        call_command("match_names", "56", stdout=out)
        text = out.getvalue()
        self.assertIn("4 distinct text(s) in 1 amendment(s) and 3 ballot(s)", text)
        self.assertIn("names printed under plenary votes (ballots): 3 distinct, printed 3 time(s)", text)
        self.assertIn("ambiguous: 1 distinct, 1 time(s) (33.3%)", text)
        cor = PrintedName.objects.get(legislature=56, printed="Van Tester Cor")
        self.assertEqual((cor.status, cor.person.key, cor.how, cor.uses, cor.origin), ("matched", "00972", "full-name", {"ballot": 1}, "software"))
        self.assertEqual(PrintedName.objects.get(printed="Sample").status, "ambiguous")
        self.assertEqual(NameUse.objects.count(), 1)  # a ballot is linked through its printed name; no table of the votes is changed

    def test_member_page_lists_the_ballots_and_counts_nothing_per_answer(self):
        call_command("match_names", "56", stdout=StringIO())
        html = self.client.get("/m/00972/").content.decode()
        part = html[html.index('id="ballots"'):]
        self.assertIn("Ballots, as read by software", part)
        self.assertIn("1 name printed under a stored vote was joined to this person by name", part)
        self.assertIn('<a href="/sittings/56/80/">sitting 80</a>', part)
        self.assertIn("<td>Van Tester Cor</td>", part)
        self.assertIn("<td>yes</td>", part)
        self.assertIn("In legislature 56, 3 ballots are stored under the votes read; 2 were joined to one person and 1 was not.", html)
        for word in ("rank", "score", "per cent", "average", "loyal", "attendance"):
            self.assertNotIn(word, html.lower())
        bea = self.client.get("/m/07108/").content.decode()
        self.assertIn("<td>Sample Bea</td>", bea)

    def test_the_ballot_note_names_only_a_difference_in_the_figures(self):
        """s146 v26: its only conflict is the document numbers of the two languages; its counts agree, so a ballot in it
        gets no note about the figures. A conflict of counts does."""
        call_command("match_names", "56", stdout=StringIO())
        references = {"unit": "references", "words": "the Dutch question prints (1696/5), the French (1695/5)", "values": [], "questions": [4172]}
        self.roll.conflicts = [references]
        self.roll.save()
        figures = "the report prints this vote's figures twice, differently"
        self.assertNotIn(figures, self.client.get("/m/00972/").content.decode())
        self.roll.conflicts = [references, {"unit": "counts", "words": "the body prints 2/1/0, the annex 2/0/1", "values": []}]
        self.roll.save()
        self.assertIn(figures, self.client.get("/m/00972/").content.decode())

    def test_sitting_page_links_a_matched_name_and_leaves_the_others_as_printed(self):
        before = self.client.get("/sittings/56/80/").content.decode()
        self.assertIn("No name is joined to a person's record", before)
        call_command("match_names", "56", stdout=StringIO())
        html = self.client.get("/sittings/56/80/").content.decode()
        self.assertIn('<a href="/m/00972/">Van Tester Cor</a>', html)
        self.assertIn('<a href="/m/07108/">Sample Bea</a>', html)
        self.assertRegex(html, r"<p>Sample</p>|, Sample<|>Sample</p>")
        self.assertIn("matched by software, not checked by an editor", html)
        self.assertIn("nothing is counted per person or per group", html)

    def test_data_of_the_ballots_give_the_person_and_the_outcome(self):
        call_command("match_names", "56", stdout=StringIO())
        from .test_downloads import rows_of
        rows = {r["name_printed"]: r for r in rows_of(self.client.get("/downloads/ballots.csv"))}
        self.assertEqual((rows["Van Tester Cor"]["person_key"], rows["Van Tester Cor"]["name_match"]), ("00972", "matched"))
        self.assertEqual((rows["Sample"]["person_key"], rows["Sample"]["name_match"]), ("", "ambiguous"))
        self.assertIn("Bea Sample, Dan Sample", rows["Sample"]["name_match_reason"])
        listed = json.loads(self.client.get("/api/v1/legislatures/56/votes/80/2/ballots/").content)["results"]
        self.assertEqual(listed[0], {"name_printed": "Sample", "choice": "no",
                                     "person": {"status": "ambiguous", "key": None, "method": "namematch-0.1", "origin": "software",
                                                "reason": "The printed name fits 2 persons of legislature 56 (Bea Sample, Dan Sample); it is joined to none of them."}})
        self.assertEqual(listed[2]["person"]["key"], "00972")

    def test_before_matching_the_data_say_nothing_was_matched(self):
        from .test_downloads import rows_of
        rows = rows_of(self.client.get("/downloads/ballots.csv"))
        self.assertEqual({(r["person_key"], r["name_match"]) for r in rows}, {("", "")})
        listed = json.loads(self.client.get("/api/v1/legislatures/56/votes/80/2/ballots/").content)["results"]
        self.assertIsNone(listed[0]["person"])


class DataFileTests(People):
    """The amendments and the roster in the CSV files and the JSON lists."""

    def setUp(self):
        super().setUp()
        self.read()
        self.author("Bea, Sample", "07108", "Groep A")
        self.author("Cor, Van Tester", "00972", "Groep A")
        pdf = snapshot("https://www.dekamer.be/FLWB/PDF/56/0007/56K0007002.pdf", kind="pdf")
        DocumentText.objects.create(document=self.sheet, snapshot=pdf, page_count=1, extractor_version="test")
        self.amendment(1, heading=["Van Tester"], signed=["Cor Van Tester (Groep A)", "Bea Sampel (Groep A)", "De minister van Justitie, Dan Sample"])

    def test_amendments_file_gives_a_key_and_an_outcome_per_signature_line_in_printed_order(self):
        from .test_downloads import rows_of
        (before,) = rows_of(self.client.get("/downloads/amendments.csv"))
        self.assertEqual((before["signed_person_keys"], before["signed_name_match"]), ("; ; ", "; ; "))
        call_command("match_names", "56", stdout=StringIO())
        (row,) = rows_of(self.client.get("/downloads/amendments.csv"))
        self.assertEqual(row["signed_printed"], "Cor Van Tester (Groep A); Bea Sampel (Groep A); De minister van Justitie, Dan Sample")
        self.assertEqual(row["signed_person_keys"], "00972; ; ")
        self.assertEqual(row["signed_name_match"], "matched; none; government")
        self.assertEqual(row["name_match_method"], "namematch-0.1")

    def test_amendments_list_gives_the_outcome_beside_each_signature_line(self):
        call_command("match_names", "56", stdout=StringIO())
        (entry,) = json.loads(self.client.get("/api/v1/dossiers/56K7/amendments/").content)["results"]
        self.assertEqual(entry["signed_printed"], [{"text": "Cor Van Tester (Groep A)", "anchor": "p2-0"}, {"text": "Bea Sampel (Groep A)", "anchor": "p2-1"},
                                                   {"text": "De minister van Justitie, Dan Sample", "anchor": "p2-2"}])  # unchanged
        matched, misspelt, minister = entry["signatories"]
        self.assertEqual(matched, {"text": "Cor Van Tester (Groep A)", "status": "matched", "key": "00972", "method": "namematch-0.1", "origin": "software",
                                   "reason": "The printed name is the full name of exactly one person of legislature 56."})
        self.assertEqual((misspelt["status"], misspelt["key"], minister["status"], minister["key"]), ("none", None, "government", None))

    def test_roster_and_register_files(self):
        from .test_downloads import rows_of
        call_command("match_names", "56", stdout=StringIO())
        roster = rows_of(self.client.get("/downloads/roster.csv"))
        cor = [r for r in roster if r["person_key"] == "00972"]
        self.assertEqual({(r["source"], r["name_printed"], r["register_number"], r["member_key"]) for r in cor},
                         {("register", "Van Tester, Cor", "930", "00972"), ("dossier-page", "Cor, Van Tester", "930", "00972")})
        self.assertTrue(all(r["origin"] == "software" and len(r["source_sha256"]) == 64 for r in roster))
        lines = rows_of(self.client.get("/downloads/register_lines.csv"))
        group = next(r for r in lines if r["person_key"] == "00972" and r["kind"] == "group" and r["begin"] == "2024-07-10")
        self.assertEqual((group["label_nl"], group["end"], group["status_printed"], group["source_url"]), ("Groep A", "2026-01-19", "passive", register.body_url(9201)))
        from releases.datasets import TABLES
        self.assertIn("test data", next(t for t in TABLES if t.name == "register_lines").row_is)
        for row in roster + lines:
            self.assertFalse(set(row) & {"birth_date", "email", "address", "photo", "gender"})
            self.assertFalse([column for column in row if "language" in column or "prestation" in column])  # in the stored answers, never in a file
