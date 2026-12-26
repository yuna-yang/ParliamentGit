"""The member register, the roster of a legislature and the join of printed names to its persons. Invented names;
the answers of the data service are built in tests/register_builder.py and nothing is fetched."""
import json
from datetime import date, datetime, timezone
from io import StringIO
from unittest import mock

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from legislation.models import Amendment, AmendmentSponsor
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

    def test_member_key_printed_later_takes_over_the_person_of_the_register(self):
        self.read()
        build_roster(56)
        self.assertEqual(Person.objects.get(register_id=930).key, "actr_930")
        self.author("Cor, Van Tester", "00972")
        build_roster(56)
        self.assertEqual((Person.objects.get(register_id=930).key, Person.objects.count()), ("00972", 3))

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
