from django.test import SimpleTestCase

from legislation.diffing import compare, join_article_headings, join_continuations, normalise_paragraphs
from legislation.xmldoc import find_references
from reader.views import timeline_entries
from sources.importer import import_case
from sources.models import Dossier

from .test_import_and_reader import ImportBase
from .test_votes import case as vote_case


class TimelineTests(ImportBase):
    def test_one_dated_list_from_three_kinds_of_record(self):
        import_case(vote_case().manifest(), offline=True)
        dossier = Dossier.objects.get()
        entries = timeline_entries(dossier)
        self.assertEqual([e["on"] for e in entries], sorted(e["on"] for e in entries))
        kinds = {e["kind"] for e in entries}
        self.assertEqual(kinds, {"Milestone", "Document", "Procedure", "Plenary"})
        plenary = [e["text"] for e in entries if e["kind"] == "Plenary"]
        self.assertIn("Vote 1 on amendment 1 (document 003): 3 yes, 2 no, 1 abstained", plenary)
        self.assertTrue(any(t.endswith("(result of the previous vote applied)") for t in plenary))
        self.assertTrue(any("the whole text" in t for t in plenary))
        self.assertTrue(any(t.startswith("The chair states that amendment") for t in plenary))
        html = self.client.get("/d/55K9999/timeline/").content.decode()
        for part in ('<h2 class="view">Timeline</h2>', 'aria-current="page">Timeline</a>', "/d/55K9999/plenary/77/#p", "from the procedure calendar on the dossier page",
                     "not merged", f"{len(entries)} dated entries"):
            self.assertIn(part, html)
        self.assertEqual(html.count("<time "), len({e["on"] for e in entries}))  # one row per day
        self.assertEqual(html.count("<li><span class=\"tag lane-name\">"), len(entries))  # every entry once, none merged or lost

    def test_entries_stand_in_the_lane_of_their_place(self):
        from reader.views import stage_lane

        for label, lane in (("COMMISSIE KAMER", "committee"), ("COMMISSION CHAMBRE", "committee"), ("PLENAIRE VERGADERING KAMER", "plenary"),
                            ("SÉANCE PLÉNIÈRE CHAMBRE", "plenary"), ("PLENAIRE VERGADERING SENAAT", "senate"), ("COMMISSIE SENAAT", "senate"),
                            ("COMMISSION SÉNAT", "senate"), ("OVERLEGCOMMISSIE", "other"), ("", "other"), ("RAAD VAN STATE", "other")):
            with self.subTest(label=label):
                self.assertEqual(stage_lane(label), lane)
        import_case(vote_case().manifest(), offline=True)
        dossier = Dossier.objects.get()
        entries = timeline_entries(dossier)
        self.assertTrue(all(e["lane"] == "plenary" for e in entries if e["kind"] == "Plenary"))
        self.assertEqual({e["lane"] for e in entries if e["kind"] == "Procedure"}, {stage_lane(s.stage_label) for s in dossier.stage_events.all()})
        html = self.client.get("/d/55K9999/timeline/").content.decode()
        used = {e["lane"] for e in entries}
        self.assertEqual(html.count('<th scope="col" class="lane-'), len(used))  # only lanes that hold something
        self.assertIn('<th scope="row"><time datetime="', html)
        self.assertIn('<caption class="vh">', html)
        for lane in used:
            self.assertIn(f'<td class="lane-{lane}">', html)

    def test_empty_timeline_has_no_table(self):
        from sources.models import Dossier as D

        import_case(vote_case().manifest(), offline=True)
        dossier = D.objects.get()
        dossier.documents.all().delete(); dossier.stage_events.all().delete(); dossier.decisions.all().delete()
        D.objects.filter(pk=dossier.pk).update(submitted_on=None, chamber_vote_on=None, senate_vote_on=None, law_dated_on=None, gazette_published_on=None)
        html = self.client.get("/d/55K9999/timeline/").content.decode()
        self.assertIn("Nothing dated has been read", html)
        self.assertNotIn("<table", html)

    def test_same_day_records_stay_separate(self):
        import_case(vote_case().manifest(), offline=True)
        dossier = Dossier.objects.get()
        day = dossier.decisions.first().sitting.held_on
        Dossier.objects.filter(pk=dossier.pk).update(chamber_vote_on=day)
        dossier.refresh_from_db()
        same_day = [e["kind"] for e in timeline_entries(dossier) if e["on"] == day]
        self.assertIn("Milestone", same_day)
        self.assertGreaterEqual(same_day.count("Plenary"), 3)
        self.assertEqual(same_day, sorted(same_day, key=["Milestone", "Document", "Procedure", "Plenary"].index))

    def test_unknown_dossier(self):
        self.assertEqual(self.client.get("/d/55K1/timeline/").status_code, 404)


class ParagraphNormalisationTests(SimpleTestCase):
    def test_article_number_on_its_own_line_is_joined(self):
        paras = [("a", "Art. 2"), ("b", "In titel 2 wordt een artikel ingevoegd."), ("c", "Article 1er"), ("d", "La présente loi."), ("e", "Art. 15/1")]
        self.assertEqual(join_article_headings(paras),
                         [("a", "Art. 2 In titel 2 wordt een artikel ingevoegd."), ("c", "Article 1er La présente loi."), ("e", "Art. 15/1")])
        self.assertEqual(join_article_headings([("a", "Artikel 33 van de wet bepaalt iets."), ("b", "Tweede.")]),
                         [("a", "Artikel 33 van de wet bepaalt iets."), ("b", "Tweede.")])

    def test_paragraph_cut_by_a_page_break_is_joined(self):
        self.assertEqual(join_continuations([("a", "1° de diensten bevoegd inzake"), ("b", "defensie, op de gekozen plaatsen;"), ("c", "2° het directoraat.")]),
                         [("a", "1° de diensten bevoegd inzake defensie, op de gekozen plaatsen;"), ("c", "2° het directoraat.")])
        self.assertEqual(join_continuations([("a", "het ge-"), ("b", "bruik van het product.")]), [("a", "het ge-bruik van het product.")])
        unchanged = [("a", "Eerste zin."), ("b", "tweede begint klein maar de vorige was af."), ("c", "Titel zonder punt"), ("d", "Hoofdletter volgt")]
        self.assertEqual(join_continuations(unchanged), unchanged)

    def test_two_printings_of_one_text_compare_as_equal_apart_from_the_full_stop(self):
        bill = [("p1", "Art. 2. De minister beslist binnen dertig dagen na"), ("p2", "de aanvraag.")]
        adopted = [("q1", "Art. 2"), ("q2", "De minister beslist binnen dertig dagen na de aanvraag.")]
        result = compare(normalise_paragraphs(bill), normalise_paragraphs(adopted))
        self.assertEqual(result.counts, {"equal": 0, "changed": 1, "moved": 0, "inserted": 0, "deleted": 0})
        self.assertEqual([(s.op, s.text) for s in result.rows[0].segments if s.op != "equal"], [("delete", ".")])

    def test_reference_to_a_whole_document(self):
        self.assertEqual([r[2:] for r in find_references("is dezelfde als (DOC 55 3469/004). Zie ook (DOC 55 3469/001, blz. 29)")],
                         [(55, "3469", "004", None), (55, "3469", "001", 29)])
