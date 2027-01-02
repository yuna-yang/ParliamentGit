"""Sentences that must not say more than the software knows (launch review, 2 January 2027)."""
from datetime import date

from django.template.loader import render_to_string

from people.models import Person
from proceedings.models import RollCall
from sources.models import Dossier

from .test_vote_pages import Base


class StatementTests(Base):
    def test_no_match_is_not_called_no_amendment(self):
        def detail(**more):
            return render_to_string("reader/_change_detail.html", {"dossier": Dossier.objects.get(number="1550"), "cards": [], "change": {"added": "1 juni 2026"},
                                                                   "shortest": 24, **more})

        text = detail(has_amendments=True)
        self.assertNotIn("No amendment tabled", text)
        self.assertIn("fewer than 24 letters and digits", text)
        self.assertIn('<a href="/d/56K1550/amendments/">the amendments of this dossier</a>', text)
        self.assertIn("No amendment has been read for this dossier.", detail(has_amendments=False))

    def test_the_timeline_gives_the_day_of_votes_read_by_software(self):
        text = self.html("/d/56K1550/timeline/")
        self.assertEqual(text.count("One or more votes that print this dossier&#x27;s number"), 1)
        self.assertIn('<time datetime="2025-12-04">', text)
        self.assertIn('<a href="/d/56K1550/votes/">One or more votes', text)
        self.assertNotIn("One or more votes", self.html("/d/56K1553/timeline/"))

    def test_a_law_dated_after_its_publication_is_marked(self):
        rows = Dossier.objects.filter(number="1550")
        rows.update(law_dated_on=date(2028, 7, 31), gazette_published_on=date(2026, 7, 22))
        for address in ("/d/56K1550/", "/d/56K1550/timeline/"):
            self.assertIn("one of the two dates is wrong there", self.html(address), address)
        rows.update(law_dated_on=date(2026, 7, 22))  # the same day is possible
        for address in ("/d/56K1550/", "/d/56K1550/timeline/"):
            self.assertNotIn("one of the two dates is wrong there", self.html(address), address)

    def test_a_person_on_no_author_line_is_found(self):
        Person.objects.create(key="actr_7109", register_id=7109, family_name="Sample", given_name="Dan")
        self.assertIn('<a href="/m/actr_7109/">Dan Sample</a>', self.html("/members/"))
        found = self.html("/members/?q=sample+dan")
        self.assertIn('<a href="/m/actr_7109/">Dan Sample</a>', found)
        self.assertNotIn("has no page here", found)
        self.assertNotIn("actr_7109", self.html("/members/?q=sample+nobody"))
        self.assertIn('<a href="/m/actr_7109/">Dan Sample</a>', self.html("/?q=sample"))

    def test_sitting_pages_link_no_report_that_is_not_published_and_skip_no_heading_level(self):
        from proceedings.models import ListedSitting

        ListedSitting.objects.filter(number=83).update(status_printed="nog niet beschikbaar", reader_version="", refused="")
        self.assertNotIn("<dt>Official report</dt>", self.html("/sittings/56/83/"))
        self.assertIn("<dt>Official report</dt>", self.html("/sittings/56/80/"))
        row = self.html("/sittings/56/").split('<tr id="s83">')[1].split("</tr>")[0]
        self.assertNotIn("official report", row)
        text = self.html("/sittings/56/80/")
        self.assertIn("<h3>Yes (", text)
        self.assertNotIn("<h4", text)
        self.assertIn("<h4>Yes (", self.html("/d/56K1550/votes/"))
        self.assertTrue(RollCall.objects.exists())
