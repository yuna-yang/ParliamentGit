"""A bill that approves an agreement can print a commentary on the agreement's articles. Its article numbers are the
agreement's: the passages are listed and shown beside no change. The documents are built; nothing is fetched."""
from types import SimpleNamespace

from django.test import SimpleTestCase

from legislation import discussion
from legislation.models import DiscussedCount, Passage

from .discussion_builder import COMMENTARY, bill
from .test_discussion import DiscussionBase

APPROVES = ("portant assentiment à l'Accord de coopération du 10 janvier 2024", "houdende instemming met het Samenwerkingsakkoord van 10 januari 2024")
OF_THE_AGREEMENT = ("COMMENTAIRE DES ARTICLES DE L’ACCORD DE COOPÉRATION", "TOELICHTING BIJ DE ARTIKELEN VAN HET SAMENWERKINGSAKKOORD")
OF_THE_BILL = ("COMMENTAIRE DES ARTICLES DU PROJET DE LOI", "TOELICHTING BIJ DE ARTIKELEN VAN HET WETSONTWERP")
# The built bill has four articles.
FIFTH = (("Art. 5", "Art. 5"), ("Cet article règle le rapport annuel des parties.", "Dit artikel regelt het jaarverslag van de partijen."))
ANNEX = (("Article 1er", "Artikel 1"), ("Les parties coopèrent.", "De partijen werken samen."),
         ("Art. 2", "Art. 2"), ("Elles se concertent.", "Zij plegen overleg."),
         ("Art. 3", "Art. 3"), ("Elles font rapport.", "Zij brengen verslag uit."),
         ("Art. 4", "Art. 4"), ("L'accord est publié.", "Het akkoord wordt bekendgemaakt."),
         ("Art. 5", "Art. 5"), ("L'accord entre en vigueur.", "Het akkoord treedt in werking."))


class AgreementCommentaryTests(DiscussionBase):
    def stored(self, **kw):
        self.load(self.site(main=bill(**kw)), reports=False)
        section = self.section("commentary")
        return section, {(p.language, tuple(p.articles)) for p in Passage.objects.filter(section=section)}

    def assert_listed_only(self, section, *words):
        self.assertEqual((section.numbering, section.basis_document), ("uncertain", None))
        for word in words:
            self.assertIn(word, section.basis_note)
        self.assertEqual(sum(DiscussedCount.objects.values_list("with_passage", flat=True)), 0)

    def assert_beside(self, section):
        self.assertEqual((section.numbering, section.basis_document.number), ("document", "001"))
        self.assertGreater(sum(DiscussedCount.objects.values_list("with_passage", flat=True)), 0)

    def test_a_commentary_headed_as_the_agreements_is_listed_only(self):
        section, found = self.stored(commentary_heading=OF_THE_AGREEMENT)
        self.assert_listed_only(section, "heading", "agreement")
        self.assertIn(("nl", ("2",)), found)  # still stored and listed

    def test_a_general_heading_over_more_articles_than_an_approving_bill_has_is_listed_only(self):
        # The agreement printed behind the signature has its own "Art. 5": the bill's own articles end at the signature.
        section, _ = self.stored(title=APPROVES, commentary=(*COMMENTARY, *FIFTH), annex=ANNEX)
        self.assert_listed_only(section, "article 5", "ends at article 4")

    def test_an_approving_bill_whose_own_end_is_not_found_is_listed_only(self):
        section, _ = self.stored(title=APPROVES, given=("Le ministre,", "De minister,"))
        self.assert_listed_only(section, "was not found")

    def test_an_approving_bills_commentary_within_its_own_articles_keeps_the_bills_numbers(self):
        section, _ = self.stored(title=APPROVES, annex=ANNEX)
        self.assert_beside(section)

    def test_a_heading_that_names_the_bill_keeps_the_bills_numbers(self):
        section, _ = self.stored(title=APPROVES, commentary_heading=OF_THE_BILL, commentary=(*COMMENTARY, *FIFTH))
        self.assert_beside(section)

    def test_a_higher_number_in_a_bill_that_approves_nothing_changes_nothing(self):
        section, _ = self.stored(commentary=(*COMMENTARY, *FIFTH))
        self.assert_beside(section)


def blocks(*texts, language="nl"):
    return [SimpleNamespace(language=language, text=text) for text in texts]


class OwnArticlesTests(SimpleTestCase):
    """The last article of the bill's own text: what is printed before the line it is given on."""

    def test_the_count_stops_at_a_signature_run_into_the_last_article(self):
        rows = blocks("Artikel 1\nDeze wet regelt een aangelegenheid.",
                      "Art. 2\nInstemming wordt verleend met het akkoord.\nGegeven te Brussel, 3 mei 2026.",
                      "Art. 9\nDe partijen werken samen.")
        self.assertEqual(discussion.last_own_article(rows), 2)

    def test_no_signature_line_gives_no_count(self):
        self.assertEqual(discussion.last_own_article(blocks("Artikel 1\nTekst.", "Art. 2\nTekst.")), 0)

    def test_both_languages_must_reach_their_own_signature(self):
        rows = blocks("Art. 2\nTekst.\nGegeven te Brussel, 3 mei 2026.") + blocks("Art. 2\nTexte.", language="fr")
        self.assertEqual(discussion.last_own_article(rows), 0)
